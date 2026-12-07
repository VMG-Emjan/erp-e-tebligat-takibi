"""e-Tebligat Paneli: yalnız bu bilgisayarda çalışan yerel sunucu.

Çalıştırma:  python app.py      (tarayıcıda http://127.0.0.1:8765 açılır)
"""
from __future__ import annotations

import io
import json
import os
import re
import secrets
import sys
import threading
import traceback
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import bildirim
import cms
from depo import Depo
from gib import GibHata, GibOturum, OturumKapandi
from kasa import Kasa

# Tek exe (PyInstaller) olarak çalışırken veri exe'nin yanında durur; static/ paketin içindedir.
DONDURULMUS = getattr(sys, "frozen", False)
KOK = Path(sys.executable).resolve().parent if DONDURULMUS else Path(__file__).resolve().parent
PAKET = Path(getattr(sys, "_MEIPASS", KOK))
VERI = KOK / "veri"
INDIRILEN = KOK / "indirilen-tebligatlar"
PORT = 8765
PANEL_ANAHTARI = secrets.token_urlsafe(24)  # CSRF koruması: her açılışta yeni

depo = Depo(VERI / "tebligat.db")
kasa = Kasa(VERI / "kasa.bin")
bildirim_kasa = Kasa(VERI / "bildirim.bin")
gib = GibOturum()


def bildirim_ayar() -> dict:
    return bildirim.birlestir(bildirim_kasa.oku() if bildirim_kasa.var else None, {})


def bildir(yeniler: dict[str, int]) -> list[str]:
    """Taramadan sonra: yeni tebligatlar + son günü yaklaşanlar (günde bir kez)."""
    ayar = bildirim_ayar()
    bugun = datetime.now().date().isoformat()
    sinir = int(ayar.get("yaklasan_gun") or 3)
    yaklasanlar = []
    if depo.ayar("yaklasan_bildirim_tarihi") != bugun:
        yaklasanlar = [t for t in depo.tebligatlar()
                       if t["kalan_gun"] is not None and 0 <= t["kalan_gun"] <= sinir]
    kanallar = bildirim.gonder(ayar, yeniler, yaklasanlar)
    if yaklasanlar and any("HATA" not in k for k in kanallar):
        depo.ayar_yaz("yaklasan_bildirim_tarihi", bugun)
    if kanallar:
        log("Bildirim:", ", ".join(kanallar))
    return kanallar
bekleyen_iki_adim: dict = {}
tarama = {"calisiyor": False, "toplam": 0, "sira": 0, "mesaj": "", "hata": None}


def log(*a):
    print(datetime.now().strftime("%H:%M:%S"), *a, flush=True)


# ---- tarama -------------------------------------------------------------
def _kendi_bilgi() -> dict:
    k = gib.kullanici or {}
    ad = " ".join(x for x in (k.get("name"), k.get("surname")) if x) or "Kendi hesabım"
    return {"vkn": k.get("vkn") or k.get("tckn") or "KENDI", "unvan": ad}


def tara() -> None:
    tid = depo.tarama_baslat()
    yeni_toplam, hatali = 0, 0
    yeniler: dict[str, int] = {}
    try:
        with gib.kilit:
            tarama.update(mesaj="Müşteri listesi alınıyor", sira=0, toplam=0, hata=None)
            liste = gib.musteriler()
            kendi = _kendi_bilgi()
            depo.musterileri_guncelle(liste, kendi)
            hedefler = [(kendi["vkn"], kendi["unvan"], True)] + [
                (m["yetkiVerenVkn"], m.get("yetkiVerenUnvan") or m["yetkiVerenVkn"], False)
                for m in liste if m.get("onayDurumu")]
            tarama["toplam"] = len(hedefler)
            for i, (vkn, unvan, kendisi) in enumerate(hedefler, 1):
                tarama.update(sira=i, mesaj=f"{unvan} taranıyor")
                try:
                    if kendisi:
                        gib.kendi_hesaba_don()
                    else:
                        gib.gec(vkn)
                    satirlar = gib.tebligatlar()
                    yeni = depo.tebligatlari_kaydet(vkn, satirlar)
                    yeni_toplam += yeni
                    if yeni:
                        yeniler[unvan] = yeni
                    depo.kontrol_sonucu(vkn, None)
                    log(f"{unvan}: {len(satirlar)} tebligat, {yeni} yeni")
                except OturumKapandi:
                    raise
                except GibHata as e:
                    hatali += 1
                    depo.kontrol_sonucu(vkn, str(e))
                    log(f"{unvan}: HATA {e}")
                    try:
                        gib.kendi_hesaba_don()
                    except GibHata:
                        gib.aktif_vkn = None
            gib.kendi_hesaba_don()
        ozet = f"{len(hedefler)} hesap, {yeni_toplam} yeni tebligat, {hatali} hata"
        depo.tarama_bitir(tid, "tamam" if not hatali else "kismi", ozet)
        tarama.update(mesaj="Tarama bitti: " + ozet)
        try:
            kanallar = bildir(yeniler)
            if kanallar:
                tarama["mesaj"] += " · Bildirim: " + ", ".join(kanallar)
        except Exception as e:
            log("Bildirim gönderilemedi:", e)
    except OturumKapandi as e:
        tarama.update(hata=str(e), mesaj=str(e))
        depo.tarama_bitir(tid, "oturum_kapandi", str(e))
    except Exception as e:  # beklenmeyen
        traceback.print_exc()
        tarama.update(hata=str(e), mesaj="Tarama yarıda kaldı: " + str(e))
        depo.tarama_bitir(tid, "hata", str(e))
    finally:
        tarama["calisiyor"] = False


# ---- PDF ----------------------------------------------------------------
def _dosya_adi(s: str, uzunluk: int = 60) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", s or "").strip()
    return re.sub(r"\s+", "_", s)[:uzunluk].strip("_.") or "belge"


def _uzun(p: Path) -> str:
    """Windows'ta 260 karakter yol sınırını aşmak için \\\\?\\ öneki."""
    s = str(p.resolve())
    return "\\\\?\\" + s if sys.platform == "win32" and not s.startswith("\\\\?\\") else s


def pdf_indir(teblig_id: str, zarf_ac: bool) -> list[str]:
    t = depo.tebligat(teblig_id)
    if not t:
        raise GibHata("Tebligat bulunamadı")
    if not t["mukellef_okuma"] and not zarf_ac:
        raise GibHata("Bu tebligat okunmamış. İndirmek zarfı açar; onay vermeniz gerekiyor.")
    with gib.kilit:
        if t["kendi"]:
            gib.kendi_hesaba_don()
        else:
            gib.gec(t["vkn"])
        try:
            satir = next((s for s in gib.tebligatlar() if str(s.get("tebligId")) == teblig_id), None)
            if not satir:
                raise GibHata("Tebligat GİB listesinde bulunamadı (arşive kaldırılmış olabilir)")
            belgeler = gib.belgeleri_getir(satir, zarf_ac=zarf_ac)
        finally:
            gib.kendi_hesaba_don()
    if not belgeler:
        raise GibHata("GİB belge döndürmedi")
    klasor = INDIRILEN / _dosya_adi(f"{t['vkn']}_{t['unvan']}", 40)
    os.makedirs(_uzun(klasor), exist_ok=True)
    tarih = (t["gonderim"] or "")[:10].replace("/", "-")
    tarih = "-".join(reversed(tarih.split("-"))) if tarih else "tarihsiz"
    taban = _dosya_adi(f"{tarih}_{t['kurum']}_{t['belge_turu']}", 70) + "_" + _dosya_adi(t["belge_no"] or "", 24)
    yollar = []
    for i, (ad, ham) in enumerate(belgeler):
        icerik = cms.icerik_cikar(ham)
        uzanti = Path(ad).suffix or (".pdf" if icerik[:4] == b"%PDF" else ".bin")
        ek = "" if i == 0 else f"_ek{i}_{_dosya_adi(Path(ad).stem, 30)}"
        hedef = klasor / f"{taban}{ek}{uzanti}"
        with open(_uzun(hedef), "wb") as f:
            f.write(icerik)
        if icerik is not ham:
            with open(_uzun(hedef.with_suffix(hedef.suffix + ".p7s")), "wb") as f:
                f.write(ham)
        yollar.append(hedef.relative_to(KOK).as_posix())
    depo.pdf_kaydet(teblig_id, yollar)
    if zarf_ac:
        log(f"ZARF AÇILDI: {teblig_id}")
    return yollar


# ---- dosyalar / toplu işlem ---------------------------------------------
def _yerel(yol: str) -> Path | None:
    """Kayıtlı göreli yolu, yalnız indirme klasörünün içindeyse ve dosya duruyorsa döner."""
    hedef = (KOK / yol).resolve()
    if INDIRILEN.resolve() not in hedef.parents or not os.path.isfile(_uzun(hedef)):
        return None
    return hedef


def dosyalari_bul(t: dict) -> list[str]:
    """Diskte duran dosyalar: asıl belge + ekler. Eski kayıtlarda ekler klasörden bulunur."""
    yollar = [y for y in t.get("dosyalar") or [] if _yerel(y)]
    if len(yollar) == 1:  # eski kayıt olabilir: ekleri aynı adla başlayan dosyalardan bul
        ana = _yerel(yollar[0])
        ekler = sorted(p for p in ana.parent.glob(ana.stem + "_ek*") if p.suffix.lower() != ".p7s")
        yollar += [p.relative_to(KOK).as_posix() for p in ekler]
    return yollar


def _tebligat(tid: str) -> dict | None:
    t = depo.tebligat(tid)
    if t:
        t["dosyalar"] = dosyalari_bul(t)
    return t


toplu = {"calisiyor": False, "islem": None, "toplam": 0, "sira": 0, "mesaj": "", "sonuc": None}


def toplu_hazirla(idler: list[str], islem: str) -> None:
    """Seçilen belgeleri diske indirir (eksik olanları). Okunmamış zarf ASLA açılmaz."""
    hazir, atlanan, hatali = [], [], []
    try:
        for i, tid in enumerate(idler, 1):
            t = _tebligat(tid)
            if not t:
                continue
            toplu.update(sira=i, mesaj=f"{t['unvan']} · {t['belge_turu']}")
            if t["dosyalar"]:
                hazir.append(tid)
            elif not t["mukellef_okuma"]:
                atlanan.append({"id": tid, "unvan": t["unvan"], "belge_turu": t["belge_turu"]})
            elif not gib.acik:
                hatali.append({"id": tid, "unvan": t["unvan"], "belge_turu": t["belge_turu"],
                               "hata": "İndirmek için GİB'e bağlanın"})
            else:
                try:
                    pdf_indir(tid, zarf_ac=False)
                    hazir.append(tid)
                except GibHata as e:
                    hatali.append({"id": tid, "unvan": t["unvan"], "belge_turu": t["belge_turu"], "hata": str(e)})
                    if isinstance(e, OturumKapandi):
                        raise
    except OturumKapandi:
        pass
    except Exception as e:  # beklenmeyen
        traceback.print_exc()
        hatali.append({"id": "", "unvan": "", "belge_turu": "", "hata": str(e)})
    finally:
        toplu.update(calisiyor=False, mesaj="",
                     sonuc={"islem": islem, "hazir": hazir, "atlanan": atlanan, "hatali": hatali})
        log(f"Toplu {islem}: {len(hazir)} hazır, {len(atlanan)} atlandı (açılmamış), {len(hatali)} hata")


def _secilenler(q: dict) -> list[dict]:
    idler = [i for i in ((q.get("idler") or [""])[0]).split(",") if i]
    return [t for t in map(_tebligat, idler) if t and t["dosyalar"]]


def zip_olustur(liste: list[dict]) -> bytes:
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for t in liste:
            for yol in t["dosyalar"]:
                p = _yerel(yol)
                if p:
                    with open(_uzun(p), "rb") as f:
                        z.writestr(p.relative_to(INDIRILEN.resolve()).as_posix(), f.read())
    return buf.getvalue()


def yazdirma_pdf(liste: list[dict]) -> tuple[bytes, int]:
    """Seçilen belgeleri (ekleriyle) tek PDF'te birleştirir; açılınca yazdırma penceresi gelir.
    PDF olmayan dosyaları atlar ve sayısını döner."""
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        raise GibHata("Yazdırma için pypdf gerekli: pip install pypdf") from None
    w, atlanan = PdfWriter(), 0
    for t in liste:
        for yol in t["dosyalar"]:
            p = _yerel(yol)
            if not p or p.suffix.lower() != ".pdf":
                atlanan += 1
                continue
            try:
                with open(_uzun(p), "rb") as f:
                    w.append(PdfReader(io.BytesIO(f.read())))
            except Exception:
                atlanan += 1
    if not len(w.pages):
        raise GibHata("Yazdırılacak PDF yok")
    w.add_js("this.print({bUI:true,bSilent:false,bShrinkToFit:true});")
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue(), atlanan


# ---- Excel ------------------------------------------------------------------
def excel() -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Tebligatlar"
    basliklar = ["Müşteri", "VKN", "Gönderen kurum", "Alt birim", "Belge türü", "Belge no",
                 "Gönderim", "Tebliğ tarihi", "Tahmini son işlem tarihi", "Kalan gün", "GİB'deki durum", "Takip durumu"]
    ws.append(basliklar)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0A5E6B")
    for t in depo.tebligatlar():
        ws.append([t["unvan"], t["vkn"], t["kurum"], t["alt_kurum"], t["belge_turu"], t["belge_no"],
                   t["gonderim"], t["teblig"], t["son_gun"], t["kalan_gun"],
                   ("GİB'de açıldı " + t["mukellef_okuma"]) if t["mukellef_okuma"] else "GİB'de açılmamış",
                   "Yeni" if t["yeni"] else ("İncelendi" if t["incelendi"] else "İncelenmedi")])
    for kol, gen in zip("ABCDEFGHIJKL", (34, 13, 28, 28, 30, 22, 20, 20, 14, 10, 28, 14)):
        ws.column_dimensions[kol].width = gen
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    m = wb.create_sheet("Kontrol durumu")
    m.append(["Müşteri", "VKN", "Son başarılı kontrol", "Son hata", "Tebligat", "Okunmamış"])
    for r in depo.musteriler():
        m.append([r["unvan"], r["vkn"], r["son_basarili"], r["son_hata"], r["toplam"], r["okunmamis"]])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---- HTTP ---------------------------------------------------------------
def durum() -> dict:
    return {
        "oturum": gib.acik,
        "kullanici": _kendi_bilgi()["unvan"] if gib.acik else None,
        "kasa": kasa.var,
        "kasa_kullanici": kasa.kullanici_kodu() if kasa.var else None,
        "tarama": tarama,
        "toplu": toplu,
        "son_tarama": depo.son_tarama(),
    }


class Isleyici(BaseHTTPRequestHandler):
    server_version = "eTebligatPaneli"

    def log_message(self, *a):
        pass

    def _json(self, veri, kod=200):
        b = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _dosya(self, b: bytes, tur: str, ad: str | None = None, satir_ici=False):
        self.send_response(200)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        if ad:
            yon = "inline" if satir_ici else "attachment"
            self.send_header("Content-Disposition", f"{yon}; filename*=UTF-8''{_url(ad)}")
        self.end_headers()
        self.wfile.write(b)

    def _guvenli(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        if host not in ("127.0.0.1", "localhost"):
            return False
        yol = urlparse(self.path).path
        if yol.startswith("/api/"):
            q = parse_qs(urlparse(self.path).query)
            anahtar = self.headers.get("X-Panel") or (q.get("k") or [""])[0]
            return secrets.compare_digest(anahtar, PANEL_ANAHTARI)
        return True

    def _govde(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def do_GET(self):
        if not self._guvenli():
            return self._json({"hata": "yetkisiz"}, 403)
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/":
                html = (PAKET / "static" / "index.html").read_text("utf-8").replace("__PANEL__", PANEL_ANAHTARI)
                return self._dosya(html.encode("utf-8"), "text/html; charset=utf-8")
            if u.path == "/api/durum":
                return self._json(durum())
            if u.path == "/api/captcha":
                return self._json(gib.captcha())
            if u.path == "/api/musteriler":
                return self._json(depo.musteriler())
            if u.path == "/api/tebligatlar":
                liste = depo.tebligatlar()
                for t in liste:
                    t["dosyalar"] = dosyalari_bul(t) if t["dosyalar"] else []
                return self._json(liste)
            if u.path == "/api/zip":
                liste = _secilenler(q)
                if not liste:
                    return self._json({"hata": "İndirilmiş belge yok"}, 404)
                ad = f"e-tebligat_{datetime.now():%Y-%m-%d_%H%M}_{len(liste)}-belge.zip"
                return self._dosya(zip_olustur(liste), "application/zip", ad)
            if u.path == "/api/yazdir":
                liste = _secilenler(q)
                if not liste:
                    return self._json({"hata": "İndirilmiş belge yok"}, 404)
                pdf, _ = yazdirma_pdf(liste)
                return self._dosya(pdf, "application/pdf", f"yazdir_{len(liste)}-belge.pdf", satir_ici=True)
            if u.path == "/api/bildirim":
                return self._json(bildirim.maskele(bildirim_ayar()))
            if u.path == "/api/excel":
                ad = f"e-tebligat_{datetime.now():%Y-%m-%d}.xlsx"
                return self._dosya(excel(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ad)
            if u.path == "/api/dosya":
                hedef = (KOK / (q.get("yol") or [""])[0]).resolve()
                if INDIRILEN.resolve() not in hedef.parents or not os.path.isfile(_uzun(hedef)):
                    return self._json({"hata": "dosya yok"}, 404)
                tur = "application/pdf" if hedef.suffix.lower() == ".pdf" else "application/octet-stream"
                with open(_uzun(hedef), "rb") as f:
                    return self._dosya(f.read(), tur, hedef.name, satir_ici=True)
            return self._json({"hata": "bulunamadı"}, 404)
        except GibHata as e:
            return self._json({"hata": str(e), "oturum": gib.acik}, 400)
        except Exception as e:
            traceback.print_exc()
            return self._json({"hata": str(e)}, 500)

    def do_POST(self):
        if not self._guvenli():
            return self._json({"hata": "yetkisiz"}, 403)
        yol = urlparse(self.path).path
        try:
            g = self._govde()
            if yol == "/api/giris":
                userid, sifre = (g.get("userid") or "").strip(), g.get("sifre") or ""
                if not userid and not sifre and kasa.var:
                    b = kasa.oku()
                    userid, sifre = b["userid"], b["sifre"]
                if not userid and not sifre:  # isteğe bağlı: ortam değişkenleri (.env.example)
                    userid = os.environ.get("GIB_KULLANICI_KODU", "").strip()
                    sifre = os.environ.get("GIB_SIFRE", "")
                if not userid or not sifre:
                    raise GibHata("Kullanıcı kodu ve şifre gerekli")
                with gib.kilit:
                    sonuc = gib.giris(userid, sifre, (g.get("dk") or "").strip(), g.get("cid") or "")
                if g.get("hatirla"):
                    kasa.kaydet(userid, sifre)
                if "iki_adim" in sonuc:
                    bekleyen_iki_adim.clear()
                    bekleyen_iki_adim.update(sonuc["iki_adim"])
                    gib.otp_gonder(bekleyen_iki_adim["uuid"], bekleyen_iki_adim["tip"],
                                   bekleyen_iki_adim.get("gecici_token"))
                    return self._json({"iki_adim": bekleyen_iki_adim["tip"]})
                log("Giriş yapıldı")
                return self._json({"tamam": True})
            if yol == "/api/otp":
                if not bekleyen_iki_adim:
                    raise GibHata("Bekleyen doğrulama yok, yeniden giriş yapın")
                gib.otp_onay(bekleyen_iki_adim["uuid"], (g.get("kod") or "").strip())
                bekleyen_iki_adim.clear()
                return self._json({"tamam": True})
            if yol == "/api/tara":
                if not gib.acik:
                    raise GibHata("Önce GİB'e giriş yapın")
                if tarama["calisiyor"]:
                    return self._json({"tamam": True})
                if toplu["calisiyor"]:
                    raise GibHata("Toplu indirme sürüyor, bitince tekrar deneyin")
                tarama["calisiyor"] = True
                threading.Thread(target=tara, daemon=True).start()
                return self._json({"tamam": True})
            if yol == "/api/goruldu":
                depo.goruldu(g.get("idler"))
                return self._json({"tamam": True})
            if yol == "/api/incele":
                depo.incele(g.get("idler"), bool(g.get("deger", True)))
                return self._json({"tamam": True})
            if yol == "/api/pdf":
                if not gib.acik:
                    raise GibHata("Önce GİB'e giriş yapın")
                if tarama["calisiyor"]:
                    raise GibHata("Tarama sürüyor, bitince tekrar deneyin")
                yollar = pdf_indir(str(g.get("teblig_id")), bool(g.get("zarf_ac")))
                return self._json({"dosyalar": yollar})
            if yol == "/api/toplu":
                idler = [str(i) for i in (g.get("idler") or []) if i]
                islem = g.get("islem") if g.get("islem") in ("indir", "yazdir") else "indir"
                if not idler:
                    raise GibHata("Belge seçilmedi")
                if tarama["calisiyor"]:
                    raise GibHata("Tarama sürüyor, bitince tekrar deneyin")
                if toplu["calisiyor"]:
                    raise GibHata("Önceki toplu işlem sürüyor")
                toplu.update(calisiyor=True, islem=islem, toplam=len(idler), sira=0, mesaj="Hazırlanıyor", sonuc=None)
                threading.Thread(target=toplu_hazirla, args=(idler, islem), daemon=True).start()
                return self._json({"tamam": True})
            if yol == "/api/cikis":
                with gib.kilit:
                    gib.kendi_hesaba_don() if gib.acik else None
                    gib.cikis()
                return self._json({"tamam": True})
            if yol == "/api/bildirim":
                yeni = bildirim.birlestir(bildirim_ayar(), g)
                bildirim_kasa.yaz(yeni)
                return self._json(bildirim.maskele(yeni))
            if yol == "/api/bildirim-test":
                ayar = bildirim_ayar()
                kanallar = bildirim.gonder(ayar, {"Deneme Müşterisi": 1}, [])
                return self._json({"kanallar": kanallar or ["Açık kanal yok"]})
            if yol == "/api/kasa-sil":
                kasa.sil()
                return self._json({"tamam": True})
            return self._json({"hata": "bulunamadı"}, 404)
        except GibHata as e:
            return self._json({"hata": str(e), "oturum": gib.acik}, 400)
        except Exception as e:
            traceback.print_exc()
            return self._json({"hata": str(e)}, 500)


def _url(s: str) -> str:
    from urllib.parse import quote
    return quote(s)


def main():
    acik = "--tarayici-acma" not in sys.argv
    url = f"http://127.0.0.1:{PORT}/"
    ThreadingHTTPServer.allow_reuse_address = False  # Windows'ta ikinci kopya aynı portu paylaşmasın
    try:
        sunucu = ThreadingHTTPServer(("127.0.0.1", PORT), Isleyici)
    except OSError:
        log(f"Panel zaten çalışıyor: {url} adresi açılıyor. (Yeni sürüm için önce açık panel penceresini kapatın.)")
        if acik:
            webbrowser.open(url)
        return
    log(f"e-Tebligat Paneli çalışıyor: {url}  (kapatmak için bu pencereyi kapatın)")
    if acik:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            gib.cikis()
        except Exception:
            pass


if __name__ == "__main__":
    main()
