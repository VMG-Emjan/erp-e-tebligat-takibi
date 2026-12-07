<div align="center">

<img src="docs/assets/logo.svg" alt="e-Tebligat Takibi logo" width="120">

# e-Tebligat Takibi

**Every client's tax-office e-notifications on one local screen, with deadlines.**

A Python panel that runs only on the local computer (127.0.0.1) and lists the electronic notifications (e-tebligat)<br />
in the GİB (Turkish Revenue Administration) Digital Tax Office for the accountant and every authorized client.

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white)](BENIOKU.md)
[![Local only](https://img.shields.io/badge/server-127.0.0.1%20only-f4c430?style=flat-square)](BENIOKU.md)
[![Demo mode](https://img.shields.io/badge/demo-fictitious%20data-2ea44f?style=flat-square)](#get-started)
[![DPAPI](https://img.shields.io/badge/secrets-Windows%20DPAPI-24292f?style=flat-square)](BENIOKU.md#usage)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f?style=flat-square)](LICENSE)

<sub>**English** · [Türkçe sürüm (Releases)](https://github.com/VMG-Emjan/erp-e-tebligat-takibi/releases/tag/turkce)</sub>

<a href="#get-started"><img alt="Get started" src="https://img.shields.io/badge/Get%20started-4493F8?style=for-the-badge" height="40"></a> <a href="BENIOKU.md"><img alt="User guide" src="https://img.shields.io/badge/User%20guide-24292f?style=for-the-badge" height="40"></a> <a href="#code-signing-policy"><img alt="Code signing policy" src="https://img.shields.io/badge/Code%20signing%20%26%20privacy-24292f?style=for-the-badge" height="40"></a>

<br />

<img src="docs/assets/hero.svg" alt="The accountant logs in to GİB, every authorized client is scanned in turn, the local panel shows priorities and coverage, and notifications send counts only." width="1000" />

<sub>One login, every client scanned, one screen. Listing never opens an envelope.</sub>

<img src="docs/assets/readme/screen-dashboard.jpg" alt="The panel: 12 of 15 accounts checked, warning for 3 unchecked accounts, four cards (urgent 11, new 27, errors 3, not reviewed 31) and the priority list." width="1000" />

<sub>Real screen of <code>demo.py</code>: fictitious taxpayers ("Mükellef 01" …, VKN DEMO…), no connection to GİB.</sub>

</div>

## What e-Tebligat Takibi does

- The accountant (müşavir) logs in with their own account; the notifications of every taxpayer (mükellef) who has granted sub-user authorization are scanned in turn.
- An estimated deadline is calculated based on the document type, PDFs/attachments are downloaded, bulk ZIP export and printing are available, and data can be exported to Excel.
- Windows / e-mail / Telegram notifications (by default only counts are sent to remote channels).
- Captchas are not solved automatically and scanning does not open envelopes; passwords are stored encrypted with Windows DPAPI.

| Screen part | What it shows |
|---|---|
| Coverage bar | "N/M hesap kontrol edildi" and a warning when accounts could not be checked |
| Four cards | Urgent action, new documents, check errors, not reviewed |
| Tabs | Priority, all notifications, accounts |
| Detail panel | Estimated deadline, status in GİB, office review status, documents |

## Get started

```
pip install -r requirements.txt
python demo.py      # demo mode with fake data (does not connect to GİB)
python app.py       # real panel
```

Windows exe (built by GitHub Actions, see [Code signing policy](#code-signing-policy)): `eTebligatTakibi.exe` runs the real
panel, `eTebligatTakibi.exe --demo` the demo, `eTebligatTakibi.exe --help` lists the options. Data folders are created
next to the exe.

The demo opens at `http://127.0.0.1:8766` with its own `veri-demo/` folder; `demo-baslat.bat --sifirla` regenerates it.
If requested, login credentials are read from environment variables (`.env.example`).

Detailed usage: [BENIOKU.md](BENIOKU.md). All company names and tax IDs (VKN) in the demo data are fictitious.

## Showcases

### See what is urgent before it is too late

<img src="docs/assets/readme/priority.svg" alt="Cards for urgent, new, error and unreviewed counts, with deadlines like '1 gün kaldı' and 'Bugün son gün'." width="800" />

<img src="docs/assets/readme/screen-detail.jpg" alt="Detail panel of an administrative fine record: estimated deadline today, opened in GİB, reviewed in the office, documents not downloaded yet." width="800" />

<sub>Real screen of the demo panel, detail panel opened with "İncele"; fictitious data.</sub>

### Know which accounts were not checked

<img src="docs/assets/readme/coverage.svg" alt="12 of 15 accounts checked; accounts that are stale, failed or never checked are flagged." width="800" />

<img src="docs/assets/readme/screen-accounts.jpg" alt="The Hesaplar tab: Mükellef 11 last checked 4 days ago, Mükellef 13 failed, Mükellef 14 never checked, the rest checked today." width="800" />

<sub>Real screen of the demo panel, accounts tab; fictitious data.</sub>

## How it works

1. `gib.py` holds the GİB session; `app.py` scans your own account, then switches to each authorized client, lists, and switches back.
2. `depo.py` stores results in SQLite under `veri/`; `sureler.py` estimates the deadline from the document type.
3. `kasa.py` encrypts the password, SMTP password and Telegram token with Windows DPAPI.
4. `bildirim.py` sends Windows / e-mail / Telegram messages. Document content, document numbers and tax IDs are never sent. E-mail / Telegram messages carry counts only, unless the user turns on "names in remote notifications" (`uzakta_adlar`, off by default); then taxpayer names and document types are included.
5. `demo.py` swaps the GİB session for a fake one and redirects storage to `veri-demo/`.

## Quality

- The screenshots above come from the real panel code running in demo mode; no GİB connection was made.
- The repository has no automated test suite.

## Known limitations

- Windows only (DPAPI, `pywin32`).
- The estimated deadline is guidance; legal deadlines must be checked on the official document.
- Bulk actions skip documents whose envelope has not been opened in GİB.

## Code signing policy

Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org)
(application pending — current releases are unsigned).

- Committers and reviewers: [VMG-Emjan](https://github.com/VMG-Emjan)
- Approvers: [VMG-Emjan](https://github.com/VMG-Emjan)
- Build: every release binary is built from this repository's source by GitHub Actions
  ([`.github/workflows/release.yml`](.github/workflows/release.yml), PyInstaller via [`exe_derle.py`](exe_derle.py)) and each release is approved manually.

**Download:** [github.com/VMG-Emjan/erp-e-tebligat-takibi/releases](https://github.com/VMG-Emjan/erp-e-tebligat-takibi/releases).
This project uses SignPath Foundation for code signing once its application is accepted; until then the exe is unsigned.

### Privacy policy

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

## Documentation

| Page | Contents |
|---|---|
| [User guide (BENIOKU.md)](BENIOKU.md) | Running, usage, notifications, screen design |
| [Setup](docs/setup.md) | The original running notes |
| [Design sources](tasarim/stitch-aciklama.md) | Stitch prompt and design system |
| [Code signing policy](#code-signing-policy) | Signing, release process, privacy policy |
| [License](LICENSE) | MIT |
