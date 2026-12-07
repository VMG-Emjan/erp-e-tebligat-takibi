# Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by
[SignPath Foundation](https://signpath.org/).

> Status: application submitted to the SignPath Foundation (December 2026). Until it is approved, release
> files are unsigned.

## What is signed

Only `eTebligatTakibi.exe`, the single-file Windows executable built from this repository by the GitHub Actions
workflow [`.github/workflows/release.yml`](.github/workflows/release.yml) (PyInstaller via
[`exe_derle.py`](exe_derle.py)) when a tag `v<version>` is pushed. Every signed file comes from a tagged commit of
<https://github.com/VMG-Emjan/erp-e-tebligat-takibi>; nothing built on a developer's own computer is signed.
Third-party components bundled in the executable (Python runtime, openpyxl, pywin32, pypdf) are not signed with
our certificate unless they are part of our own executable.

## Team roles

| Role | Members |
|---|---|
| Committers and reviewers | [Emircan (VMG-Emjan)](https://github.com/VMG-Emjan) |
| Approvers (approve each signing request) | [Emircan (VMG-Emjan)](https://github.com/VMG-Emjan) |

Multi-factor authentication is required for all team members on GitHub and SignPath.

## Release process

1. Changes are committed to `main` on GitHub; no force pushes.
2. A maintainer pushes a tag `v<version>`; the version is written into the executable's version resource by
   [`tools/version_info.py`](tools/version_info.py).
3. GitHub Actions builds `eTebligatTakibi.exe` from that commit on `windows-latest` and attaches it to the
   release.
4. After the SignPath application is accepted, the workflow will submit the unsigned executable to SignPath
   (the step is prepared but disabled in the workflow); an approver reviews and approves each signing request,
   and the signed file is published on the [Releases](https://github.com/VMG-Emjan/erp-e-tebligat-takibi/releases)
   page.

## Privacy policy

This program will not transfer any information to other networked systems unless specifically requested by the user or
the person installing or operating it. There is no telemetry, no update check and no automatic background scan.
For transparency, every connection it can make:

| Connection | When | What is sent |
|---|---|---|
| Local web panel on `127.0.0.1:8765` (demo: `8766`) | while the program runs | nothing leaves the computer; the panel only listens on the loopback address |
| `https://dijital.gib.gov.tr` (GİB Digital Tax Office) | only when the user logs in, starts a scan or downloads documents | the user's GİB user code, password and captcha answer typed by the user; then list / document requests for the user's own account and the taxpayers who authorized them (see [gib.gov.tr](https://www.gib.gov.tr) for GİB's own privacy notice) |
| The user's own SMTP server | only if the user enables e-mail notifications | notification text: counts by default; taxpayer names and document types only if the user turns that option on |
| `https://api.telegram.org` | only if the user enables Telegram notifications | the same notification text to the user's bot and chat ([Telegram privacy policy](https://telegram.org/privacy)) |

Demo mode (`--demo`) never contacts GİB. Data stays on the local computer: SQLite database and DPAPI-encrypted
secrets (`kasa.bin`, `bildirim.bin`) in `veri/`, downloaded documents in `indirilen-tebligatlar/`.

---

**Türkçe özet.** Ücretsiz kod imzalama SignPath.io'dan, sertifika SignPath Foundation'dan (başvuru
beklemede; şimdilik dosyalar imzasız). Yalnız bu depodaki etiketli (`v<sürüm>`) commit'ten GitHub Actions'ın
derlediği `eTebligatTakibi.exe` imzalanır; geliştiricinin kendi bilgisayarında derlenen hiçbir dosya imzalanmaz.
Her imza isteğini onaylayıcı (Emircan) onaylar. Program kullanıcı istemedikçe hiçbir yere veri göndermez: panel
yalnız `127.0.0.1` üzerinde çalışır; GİB'e (dijital.gib.gov.tr) yalnız kullanıcı giriş yaptığında, tarama ya da
indirme başlattığında bağlanır; e-posta ve Telegram bildirimleri yalnız kullanıcı açarsa gider ve varsayılan olarak
yalnız sayı içerir. Demo modu GİB'e hiç bağlanmaz.
