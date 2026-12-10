# Privacy policy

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

**Türkçe özet.** Program kullanıcı istemedikçe hiçbir yere veri göndermez: panel yalnız `127.0.0.1` üzerinde
çalışır; GİB'e (dijital.gib.gov.tr) yalnız kullanıcı giriş yaptığında, tarama ya da indirme başlattığında bağlanır;
e-posta ve Telegram bildirimleri yalnız kullanıcı açarsa gider ve varsayılan olarak yalnız sayı içerir. Demo modu
GİB'e hiç bağlanmaz.
