"""e-Tebligat Paneli — DEMO / TEST modu (sahte verilerle).

Gerçek GİB'e hiç bağlanmaz. Gerçek `veri/` klasörüne dokunmaz:
  - veritabanı ve kasa:  veri-demo/
  - indirilen belgeler:  indirilen-demo/
  - adres:               http://127.0.0.1:8766  (asıl panel 8765'te, çakışmaz)

Giriş ekranında kullanıcı kodu / şifre / doğrulama kodu olarak HERHANGİ bir şey yazılabilir.
Kullanıcı kodu "sms" ile başlarsa iki adımlı doğrulama (SMS kodu) ekranı da denenir; kod: 123456.
Her yeni taramada 1-2 müşteriye yeni tebligat "gelir" (yeni belge bildirimi denensin diye).
Bir müşteri her taramada hata verir (kontrol hatası kartı denensin diye).

Çalıştırma:   python demo.py            (veri yoksa önce sahte veriyle doldurur)
Sıfırlama:    python demo.py --sifirla
"""
from __future__ import annotations

import base64
import random
import shutil
import struct
import sys
import threading
import time
import webbrowser
import zlib
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path

KOK = (Path(sys.executable) if getattr(sys, "frozen", False) else Path(__file__)).resolve().parent
DEMO_VERI = KOK / "veri-demo"
DEMO_INDIRILEN = KOK / "indirilen-demo"
DEMO_PORT = 8766

if "--sifirla" in sys.argv:
    for k in (DEMO_VERI, DEMO_INDIRILEN):
        shutil.rmtree(k, ignore_errors=True)

# ---- asıl modülleri demo yollarına yönlendir (app import edilmeden ÖNCE) ----
import depo as _depo  # noqa: E402
import gib as _gib  # noqa: E402
import kasa as _kasa  # noqa: E402

_AsilDepo, _AsilKasa = _depo.Depo, _kasa.Kasa
_depo.Depo = lambda yol: _AsilDepo(DEMO_VERI / yol.name)
_kasa.Kasa = lambda yol: _AsilKasa(DEMO_VERI / yol.name)
GibHata = _gib.GibHata

# ---- sahte veri -------------------------------------------------------------
KENDI = {"name": "Kullanıcı", "surname": "(DEMO)", "vkn": "DEMO000000"}

MUSTERILER = [  # (vkn, unvan, onaylı)
    ("DEMO000011", "Mükellef 01", True),
    ("DEMO000022", "Mükellef 02", True),
    ("DEMO000033", "Mükellef 03", True),
    ("DEMO000044", "Mükellef 04", True),
    ("DEMO000055", "Mükellef 05", True),
    ("DEMO000066", "Mükellef 06", True),
    ("DEMO000077", "Mükellef 07", True),
    ("DEMO000088", "Mükellef 08", True),
    ("DEMO000099", "Mükellef 09", True),
    ("DEMO000100", "Mükellef 10", True),
    ("DEMO000111", "Mükellef 11", True),
    ("DEMO000122", "Mükellef 12", True),
    ("DEMO000133", "Mükellef 13", True),   # her taramada HATA verir
    ("DEMO000144", "Mükellef 14", False),   # yetki onayı bekliyor
]
HATALI_VKN = "DEMO000133"

VERGI_DAIRELERI = ["Vergi Dairesi 1", "Vergi Dairesi 2",
                   "Vergi Dairesi 3", "Vergi Dairesi 4",
                   "Vergi Dairesi 5", "Vergi Dairesi 6"]
TURLER = [  # (kurum, alt kurum seçici, belge türü, ağırlık)
    ("Gelir İdaresi Başkanlığı", "vd", "Ödeme Emri", 3),
    ("Gelir İdaresi Başkanlığı", "vd", "Vergi/Ceza İhbarnamesi", 3),
    ("Gelir İdaresi Başkanlığı", "vd", "KEYS Bilgilendirme Yazısı", 4),
    ("Gelir İdaresi Başkanlığı", "vd", "İzaha Davet Yazısı", 2),
    ("Gelir İdaresi Başkanlığı", "vd", "Haciz Bildirimi", 1),
    ("Gelir İdaresi Başkanlığı", "uz", "Uzlaşma Daveti", 1),
    ("Gelir İdaresi Başkanlığı", "vd", "Yoklama Fişi Bilgilendirmesi", 1),
    ("Sosyal Güvenlik Kurumu", "sgk", "İdari Para Cezası Karar Tutanağı", 2),
    ("Ticaret Bakanlığı", "tb", "İdari Para Cezası Kararı", 1),
    ("Gelir İdaresi Başkanlığı", "vd", "Genel Yazı", 2),
]
ALT = {"uz": ["Uzlaşma Komisyonu 1", "Uzlaşma Komisyonu 2"],
       "sgk": ["SGK İl Müdürlüğü", "SGK İl Müdürlüğü", "SGK İl Müdürlüğü"],
       "tb": ["Ticaret İl Müdürlüğü", "Ticaret İl Müdürlüğü"]}


def _z(d: datetime | None) -> str | None:
    return d.strftime("%d/%m/%Y %H:%M:%S") if d else None


def _satir(tid: str, kurum: str, alt: str, tur: str, gonderim: datetime,
           okuma: datetime | None, simdi: datetime) -> dict:
    """GİB tebligat-listele satırı biçiminde sahte kayıt."""
    oto = gonderim + timedelta(days=5)          # 5. günün sonunda tebliğ edilmiş sayılır
    if okuma and okuma > simdi:
        okuma = None
    if okuma and okuma < oto:
        teblig = okuma
    elif oto <= simdi:
        teblig = oto
    else:
        teblig = None
    return {"tebligId": tid, "tarafId": tid, "tarafSecureId": "s" + tid, "tebligSecureId": "t" + tid,
            "kurumAciklama": kurum, "altKurum": alt, "belgeTuruAciklama": tur,
            "belgeNo": f"{gonderim:%Y}-{tid[-6:].upper()}",
            "gonderimZamani": _z(gonderim), "tebligZamani": _z(teblig),
            "mukellefOkumaZamani": _z(okuma),
            "gerceklesenOtomatikOkunmaZamani": _z(oto) if (oto <= simdi and not okuma) else None}


def _uret(vkn: str, simdi: datetime) -> list[dict]:
    r = random.Random(vkn)
    vd = r.choice(VERGI_DAIRELERI)
    agirlik = [t[3] for t in TURLER]
    n = 2 if vkn == KENDI["vkn"] else r.randint(1, 9)
    out = []
    for i in range(n):
        kurum, sec, tur, _ = r.choices(TURLER, agirlik)[0]
        alt = vd if sec == "vd" else r.choice(ALT[sec])
        gun = r.choice([r.uniform(0, 6), r.uniform(6, 40), r.uniform(40, 180)])
        g = (simdi - timedelta(days=gun)).replace(hour=r.randint(8, 17), minute=r.randint(0, 59), second=0)
        okuma = None if r.random() < 0.35 else g + timedelta(days=r.uniform(0.1, 4.5))
        out.append(_satir(f"{vkn}{i:03d}", kurum, alt, tur, g, okuma, simdi))
    return out


def _ozel(simdi: datetime) -> dict[str, list[dict]]:
    """Kartlar ve süre hesabı kesin denensin diye elle kurulmuş kayıtlar."""
    gun = lambda d, s=10: (simdi - timedelta(days=d)).replace(hour=s, minute=15, second=0)  # noqa: E731
    vd = "Vergi Dairesi 7"
    return {
        # açılmış ödeme emri, son güne ~4 gün
        "DEMO000011": [_satir("DEMO000011901", "Gelir İdaresi Başkanlığı", vd, "Ödeme Emri", gun(13), gun(11, 14), simdi)],
        # haciz bildirimi, son güne 1-2 gün (çok acil)
        "DEMO000022": [_satir("DEMO000022901", "Gelir İdaresi Başkanlığı", vd, "Haciz Bildirimi", gun(8), gun(6, 9), simdi)],
        # açılmamış ihbarname: 5. günde otomatik tebliğ olmuş, son güne ~5 gün
        "DEMO000044": [_satir("DEMO000044901", "Gelir İdaresi Başkanlığı", vd, "Vergi/Ceza İhbarnamesi", gun(30), None, simdi)],
        # dün gelen, açılmamış: tebliğ tarihi henüz oluşmadı
        "DEMO000055": [_satir("DEMO000055901", "Sosyal Güvenlik Kurumu", "SGK İl Müdürlüğü",
                              "İdari Para Cezası Karar Tutanağı", gun(1, 15), None, simdi)],
        # süresi geçmiş ödeme emri
        "DEMO000077": [_satir("DEMO000077901", "Gelir İdaresi Başkanlığı", vd, "Ödeme Emri", gun(26), gun(25), simdi)],
        # bugün gelen uzlaşma daveti
        "DEMO000100": [_satir("DEMO000100901", "Gelir İdaresi Başkanlığı", ALT["uz"][0], "Uzlaşma Daveti",
                              simdi - timedelta(hours=2), None, simdi)],
    }


def _pdf(baslik: str, satirlar: list[str]) -> bytes:
    tr = str.maketrans("İıŞşĞğÜüÖöÇç", "IiSsGgUuOoCc")
    kac = lambda s: s.translate(tr).encode("latin-1", "replace").decode("latin-1") \
        .replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")  # noqa: E731
    akis = ["BT", "/F1 16 Tf", "60 780 Td", f"({kac(baslik)}) Tj", "/F1 11 Tf", "18 TL", "T*", "T*"]
    for s in satirlar:
        akis += [f"({kac(s)}) Tj", "T*"]
    akis.append("ET")
    icerik = "\n".join(akis).encode("latin-1")
    nesneler = [b"<< /Type /Catalog /Pages 2 0 R >>",
                b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
                b"<< /Length %d >>\nstream\n" % len(icerik) + icerik + b"\nendstream"]
    b = bytearray(b"%PDF-1.4\n")
    ofs = []
    for i, n in enumerate(nesneler, 1):
        ofs.append(len(b))
        b += b"%d 0 obj\n" % i + n + b"\nendobj\n"
    x = len(b)
    b += b"xref\n0 %d\n0000000000 65535 f \n" % (len(nesneler) + 1)
    for o in ofs:
        b += b"%010d 00000 n \n" % o
    b += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(nesneler) + 1, x)
    return bytes(b)


def _captcha_png(w: int = 160, h: int = 50) -> str:
    """Gürültülü sahte doğrulama resmi (herhangi bir kod kabul edilir)."""
    r = random.Random()
    satirlar = b""
    for y in range(h):
        satir = bytearray([0])
        for x in range(w):
            bant = 200 + int(40 * ((x // 20 + y // 10) % 2))
            v = max(0, min(255, bant + r.randint(-35, 35)))
            satir += bytes([v, v, min(255, v + 20)])
        satirlar += bytes(satir)
    parca = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)  # noqa: E731
    png = (b"\x89PNG\r\n\x1a\n" + parca(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + parca(b"IDAT", zlib.compress(satirlar)) + parca(b"IEND", b""))
    return base64.b64encode(png).decode()


class SahteGib:
    """GibOturum ile aynı arayüz; ağ yerine bellekteki sahte veriyi kullanır."""

    def __init__(self) -> None:
        self.token: str | None = None
        self.aktif_vkn: str | None = None
        self.kullanici: dict | None = None
        self.kilit = threading.RLock()
        self.tarama_sayisi = 0
        simdi = datetime.now()
        self.veri: dict[str, list[dict]] = {KENDI["vkn"]: _uret(KENDI["vkn"], simdi)}
        ozel = _ozel(simdi)
        for vkn, _, _ in MUSTERILER:
            self.veri[vkn] = _uret(vkn, simdi) + ozel.get(vkn, [])

    @property
    def acik(self) -> bool:
        return bool(self.token)

    def captcha(self) -> dict:
        return {"cid": "demo-captcha", "img": _captcha_png()}

    def giris(self, userid: str, sifre: str, dk: str, cid: str) -> dict:
        time.sleep(0.6)
        if not dk:
            raise GibHata("Doğrulama kodu boş olamaz (demo: herhangi bir şey yazın)")
        if userid.lower().startswith("sms"):
            return {"iki_adim": {"uuid": "demo-uuid", "tip": "SMS", "gecici_token": None}}
        self._oturum_ac()
        return {"tamam": True}

    def otp_gonder(self, uuid, tip, gecici_token) -> None:
        pass

    def otp_onay(self, uuid: str, kod: str) -> None:
        if kod != "123456":
            raise GibHata("Onay kodu kabul edilmedi (demo kodu: 123456)")
        self._oturum_ac()

    def _oturum_ac(self) -> None:
        self.token, self.aktif_vkn, self.kullanici = "demo-token", None, dict(KENDI)

    def cikis(self) -> None:
        self.token = self.aktif_vkn = self.kullanici = None

    def _oturum(self) -> None:
        if not self.token:
            raise _gib.OturumKapandi("GİB oturumu kapandı, yeniden giriş gerekiyor")

    def musteriler(self) -> list[dict]:
        self._oturum()
        self.kendi_hesaba_don()
        self.tarama_sayisi += 1
        if self.tarama_sayisi > 1:   # sonraki taramalarda yeni tebligat "gelsin"
            simdi = datetime.now()
            r = random.Random()
            for vkn, _, onayli in r.sample(MUSTERILER, 2):
                if not onayli or vkn == HATALI_VKN:
                    continue
                kurum, sec, tur, _ = r.choice(TURLER)
                alt = VERGI_DAIRELERI[0] if sec == "vd" else r.choice(ALT[sec])
                tid = f"{vkn}Y{int(time.time() * 1000) % 10**9}"
                self.veri[vkn].append(_satir(tid, kurum, alt, tur, simdi - timedelta(minutes=r.randint(5, 300)),
                                             None, simdi))
        return [{"yetkiVerenVkn": v, "yetkiVerenUnvan": u, "onayDurumu": o} for v, u, o in MUSTERILER]

    def gec(self, vkn: str) -> None:
        self._oturum()
        time.sleep(0.25)
        if vkn == HATALI_VKN:
            raise GibHata("Alt kullanıcı yetkisi bulunamadı veya süresi dolmuş")
        self.aktif_vkn = vkn

    def kendi_hesaba_don(self) -> None:
        self.aktif_vkn = None

    def tebligatlar(self) -> list[dict]:
        self._oturum()
        time.sleep(0.25)
        return [dict(s) for s in self.veri.get(self.aktif_vkn or KENDI["vkn"], [])]

    def belgeleri_getir(self, satir: dict, zarf_ac: bool = False) -> list[tuple[str, bytes]]:
        if not satir.get("mukellefOkumaZamani") and not zarf_ac:
            raise GibHata("Tebligat okunmamış: zarfı açmak için açık onay gerekiyor")
        time.sleep(0.5)
        simdi = datetime.now()
        for s in self.veri.get(self.aktif_vkn or KENDI["vkn"], []):   # zarf açılınca GİB'de okundu olur
            if s["tebligId"] == satir["tebligId"] and not s["mukellefOkumaZamani"]:
                s["mukellefOkumaZamani"] = _z(simdi)
                if not s["tebligZamani"]:
                    s["tebligZamani"] = _z(simdi)
        unvan = dict((v, u) for v, u, _ in MUSTERILER).get(self.aktif_vkn, "Kullanıcı (DEMO)")
        ana = _pdf(f"DEMO - {satir['belgeTuruAciklama']}", [
            "Bu belge e-Tebligat Paneli test modu icin uretilmis SAHTE bir belgedir.", "",
            f"Mukellef     : {unvan}", f"VKN          : {self.aktif_vkn or KENDI['vkn']}",
            f"Gonderen     : {satir['kurumAciklama']}", f"Birim        : {satir['altKurum']}",
            f"Belge no     : {satir['belgeNo']}", f"Gonderim     : {satir['gonderimZamani']}",
            f"Teblig       : {satir['tebligZamani'] or '-'}"])
        belgeler = [(f"{satir['belgeTuruAciklama']}.pdf", ana)]
        if int(satir["tebligId"][-1:] or 0, 36) % 2 == 0:
            belgeler.append(("Ek-1 Hesap Ozeti.pdf", _pdf("DEMO - Ek-1 Hesap Ozeti", ["Sahte ek belge."])))
        return belgeler


_gib.GibOturum = SahteGib

import app  # noqa: E402  (yönlendirmelerden sonra)

app.VERI, app.INDIRILEN = DEMO_VERI, DEMO_INDIRILEN


def tohumla() -> None:
    """Boş demo veritabanını sahte veriyle doldurur (bildirim göndermeden)."""
    if app.depo.son_tarama():
        return
    app.log("Demo veritabanı sahte verilerle dolduruluyor...")
    asil_bildir = app.bildir
    app.bildir = lambda yeniler: []
    eski_uyku = time.sleep
    time.sleep = lambda s: None
    try:
        app.gib._oturum_ac()
        app.tarama["calisiyor"] = True
        app.tara()
    finally:
        time.sleep = eski_uyku
        app.bildir = asil_bildir
        app.gib.cikis()
    db = app.depo.db
    with app.depo.kilit, db:
        dun = (datetime.now() - timedelta(days=4, hours=3)).isoformat(timespec="seconds")
        # bir müşteri 4 gündür kontrol edilmemiş görünsün (eski kontrol uyarısı)
        db.execute("UPDATE musteri SET son_basarili=?, son_deneme=? WHERE vkn='DEMO000111'", (dun, dun))
        # birkaç eski kayıt incelenmemiş kalsın, bir yeni kayıt incelenmiş olsun
        db.execute("UPDATE tebligat SET incelendi=0 WHERE teblig_id IN "
                   "(SELECT teblig_id FROM tebligat WHERE yeni=0 ORDER BY gonderim LIMIT 4)")
        db.execute("UPDATE tebligat SET incelendi=1, incelenme=?, yeni=0 WHERE teblig_id='DEMO000077901'",
                   (datetime.now().isoformat(timespec="seconds"),))
    app.tarama.update(mesaj="")
    app.log("Demo verisi hazır:", app.depo.son_tarama()["ozet"])


def main() -> None:
    tohumla()
    url = f"http://127.0.0.1:{DEMO_PORT}/"
    try:
        sunucu = ThreadingHTTPServer(("127.0.0.1", DEMO_PORT), app.Isleyici)
    except OSError:
        app.log(f"Demo panel zaten çalışıyor: {url}")
        webbrowser.open(url)
        return
    app.log(f"e-Tebligat Paneli DEMO çalışıyor: {url}  (sahte veri, GİB'e bağlanmaz)")
    if "--tarayici-acma" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
