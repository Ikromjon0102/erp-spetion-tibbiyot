# Runbook: server, joylash, zaxira

Bu hujjat parol yoki token saqlamaydi. Maxfiy qiymatlar serverdagi `.env` faylida turadi.

## Production: my.spetion.uz (2026-12-02 dan; quyidagi «med.spetion.uz» bo'limi — arxiv)

- Droplet `root@46.101.207.23` (2 CPU / 2 GB), kalit `~/.ssh/spetion_deploy_ed25519`. Ilova `/var/www/erp/app`, venv `/var/www/erp/venv`,
  `.env` `/var/www/erp/.env`, xizmat `erp` (gunicorn 127.0.0.1:8010), PostgreSQL, zaxiralar `/var/backups/erp/`. Server soati UTC.
  Hik DeviceGateway `/opt/hikgw` (`deploy/hikgw/README.md`). med.spetion.uz eski serverda faqat yo'naltiradi.
- **Deploy faqat foydalanuvchining shu deploy uchun aniq roziligi bilan.** `push.sh` ishlatilmaydi.
- Tartib (noutbukdan, Git Bash):
  ```bash
  python manage.py test                                    # ~9 daqiqa: DEBUG=1 SECRET_KEY=local-test
  git push; H=$(git rev-parse --short HEAD); git archive --format=tar.gz -o /tmp/erp-$H.tgz $H
  K="ssh -i ~/.ssh/spetion_deploy_ed25519 -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 root@46.101.207.23"
  $K "cat > /root/erp-$H.tgz" < /tmp/erp-$H.tgz            # keyin sha256 ni ikkala tomonda solishtiring
  tr -d '\r' < deploy/droplet/deploy_erp.sh | $K "cat > /root/deploy_erp.sh"   # Windows nusxasida CRLF bo'lsa — 22.12 da to'xtagan
  $K "systemd-run --unit=dep-$H --collect bash -c 'bash /root/deploy_erp.sh $H > /root/dep-$H.log 2>&1; echo EXIT \$? >> /root/dep-$H.log'"
  $K "cat /root/dep-$H.log"                                # EXIT 0 chiqquncha qayta o'qing
  ```
  `systemd-run` — internet uzilsa ham deploy serverda oxirigacha boradi (to'g'ridan-to'g'ri `ssh 'bash -s'` 08.12 da osilib qolgan).
  Skript: pg_dump, kod zaxirasi, arxivni ochish, chown, check, migrate, collectstatic, restart, login tekshiruvi.
- Keyin: CHANGELOG'da «deploy qilindi HH:MM, prod `<hash>`», commit, push.
- Prodda ma'lumot o'zgartirish: avval `pg_dump`; skriptni `/tmp/q.py` ga yozib
  `cd /var/www/erp/app; set -a; . /var/www/erp/.env; set +a; sudo -E -u erp /var/www/erp/venv/bin/python manage.py shell -v0 -c "exec(open('/tmp/q.py').read())"`.
- Yangi paket (`requirements.txt` o'zgarsa) — `deploy_erp.sh` o'zi `pip install` qiladi.
- Brauzer bildirishnomalari (`push/`): `.env` da `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` (bir marta `manage.py vapid_keys >> .env`,
  ekranga chiqarmasdan; kalit almashsa hamma qayta yoqishi kerak). Bosqich eslatmasi — `/etc/cron.d/spetion` da har kuni
  `0 4 * * *` (09:00 Toshkent) `send_stage_reminders`; qo'lda sinash: `manage.py send_stage_reminders --dry`.
- Prodda test client bilan `excel=1` sinamang (audit jurnaliga yozadi). Sahifani tekshirish — RequestFactory + `render_to_string`.

## Server (med.spetion.uz) — arxiv

- **VPS:** DigitalOcean, Ubuntu 24.04, **1 CPU / ~1 GB RAM**, SSH kalit bilan (`root@164.90.162.22`). Server vaqti **UTC** (Toshkent = UTC+5).
- **Server umumiy:** boshqa loyihalar ham ishlaydi (spetion.uz, exam.spetion.uz, ishonch.spetion.uz, qarzdaptar.uz, norin.kodyoz.uz, tunl.uz, te_report_bot). **Ularga tegmang.**
  `nginx` ni faqat `nginx -t` dan keyin `reload` qiling. `certbot` ni faqat o'z domenimiz uchun (`-d med.spetion.uz` yoki `--cert-name`) ishlating.
- **Joylashuv:** `/var/www/med-spetion/`

  | Yo'l | Nima |
  |---|---|
  | `app/` | loyiha kodi (`git archive` bilan yangilanadi) |
  | `app/media/faces/` | yuz rasmlari (o'quvchi/ustoz/xodim), `media/faces_thumbs/` — 96 px kichik nusxalar (qayta yaratiladi) |
  | `venv/` | Python muhiti |
  | `data/db.sqlite3` | **baza (SQLite)** |
  | `.env` | maxfiy sozlamalar (git da yo'q) |
  | `leave.log` | chiqish xabarlari cron jurnali |

- **Xizmat:** `med-spetion.service` (foydalanuvchi `medspetion`, gunicorn `127.0.0.1:8010`, **1 worker, 2 thread**, `MemoryMax=260M`). Nginx: `sites-enabled/med.spetion.uz`.
  Namunalar repoda: `deploy/med-spetion.service`, `deploy/nginx-med.spetion.uz.conf`.
- **`.env` kalitlari** (qiymatlari serverda): `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SQLITE_PATH`, `BOT_TOKEN` (Telegram bot),
  `ACCESS_IGNORE_EVENTS_BEFORE` (shu vaqtdan eski terminal voqealari hisobga olinmaydi; terminal xotirasidagi eski jurnal qayta kelganda himoya).

## Joylash (yangilash)

Mahalliy kompyuterdan, `main` commit qilingan bo'lishi kerak:

```bash
# 1) testlar
python manage.py test

# 2) bazaning zaxirasi + kodni yuborish + migratsiya + qayta ishga tushirish
git archive HEAD | ssh root@164.90.162.22 'tar -x -C /var/www/med-spetion/app \
  && chown -R medspetion:medspetion /var/www/med-spetion/app \
  && cp /var/www/med-spetion/data/db.sqlite3 /var/www/med-spetion/data/db.sqlite3.before-<nom> \
  && cd /var/www/med-spetion/app && set -a && . ../.env && set +a \
  && sudo -u medspetion -E ../venv/bin/python manage.py migrate --noinput \
  && systemctl restart med-spetion && sleep 3 && systemctl is-active med-spetion'

# 3) tekshirish
curl -s -o /dev/null -w "%{http_code}\n" https://med.spetion.uz/login/      # 200 bo'lishi kerak
```

- Yangi paket qo'shilgan bo'lsa (`requirements.txt`), `migrate` dan oldin `../venv/bin/pip install -r requirements.txt` ni `medspetion` nomidan ishga tushiring.
- Statik fayllar o'zgargan bo'lsa: `manage.py collectstatic --noinput` (`medspetion` nomidan, `.env` yuklangan holda).
- `manage.py` ni doim `.env` yuklab va `medspetion` foydalanuvchisi nomidan ishga tushiring: `sudo -u medspetion -E ../venv/bin/python manage.py ...`.
- Restartdan keyin 1–3 soniya sayt javob bermasligi mumkin; `is-active` va 200 ni kuting.
- **Xotira:** 1 GB serverda og'ir amallar (katta import, ko'p worker) qilmang; `free -m` bilan qarab turing.

## Zaxira

- Joylashdan oldin `data/db.sqlite3.before-<nom>` nusxasi olinadi (migratsiya bor-yo'qligidan qat'i nazar). Eski nusxalarni vaqti-vaqti bilan o'chirib turing.
- Asosiy baza zaxirasi avtomatik emas. Tavsiya: kamida haftada bir mahalliy kompyuterga nusxa olish:
  ```bash
  scp root@164.90.162.22:/var/www/med-spetion/data/db.sqlite3 ./zaxira-$(date +%F).sqlite3
  scp -r root@164.90.162.22:/var/www/med-spetion/app/media/faces ./zaxira-faces-$(date +%F)
  ```
- Bazada o'quvchilarning shaxsiy ma'lumoti bor: zaxira fayllarini repoga qo'ymang va ochiq joyda saqlamang (`.gitignore` da `*.sqlite3` bor).
- Eski zaxiralar serverda: `/root/backups/` (eski demo bazasi, eski `smartschool`). Kerak bo'lmasa o'chirish mumkin.

## Cron

`/etc/cron.d/med-spetion-leave` — har 5 daqiqada **12:00–21:00 Toshkent (UTC 07–16)**:

```
*/5 7-16 * * * medspetion cd /var/www/med-spetion/app && set -a && . ../.env && set +a && ../venv/bin/python manage.py send_leave_notices >> /var/www/med-spetion/leave.log 2>&1
```
U «chiqdi» xabarlarini yuboradi (qoidalar: `docs/kirish-chiqish-qoidalari.md`). Vaqt `leave.log` da ko'rinadi. Chiqish vaqti paneldan 21:00 dan keyinga o'zgartirilsa, cron soatlarini ham kengaytiring.

## Telegram bot

- Bot: **@spetion_robot**. Webhook: `https://med.spetion.uz/tg/webhook/` (`manage.py tg_webhook` o'rnatadi). Tekshirish (token serverda, ekranga chiqarmang):
  ```bash
  ssh root@164.90.162.22 'set -a; . /var/www/med-spetion/.env; set +a; curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getWebhookInfo"'
  ```
  `pending_update_count` ~0 va `last_error_message` yo'q bo'lsa sog'lom.
- Ota-onani ulash: botga `/start` → «Raqamni yuborish» (raqam maktab ro'yxatida bo'lishi kerak). Qo'lda havola: `manage.py tg_link +998XXXXXXXXX` (3 kun amal qiladi).
- `BOT_TOKEN` bo'lmasa xabar yuborish jim o'tkazib yuboriladi.

## Nosozlikda

| Belgi | Tekshirish |
|---|---|
| Sayt ochilmayapti | `systemctl status med-spetion`, `journalctl -u med-spetion -n 50`, `nginx -t`, `free -m` (xotira) |
| Terminaldan voqea kelmayapti | Panel → Qurilmalar → «Oxirgi signal»; terminalning HTTP Listening manzili/tokeni; `docs/terminallar.md` |
| Xabar bormayapti | `BOT_TOKEN`, `getWebhookInfo`, ota-ona botga ulanganmi (`TelegramLink`), `leave.log` |
| Migratsiya xatosi | zaxiradan qaytaring: `cp data/db.sqlite3.before-<nom> data/db.sqlite3` va servisni qayta ishga tushiring |
| Qo'lda tekshirish | `manage.py check`, `manage.py send_leave_notices` (xavfsiz, faqat kutilayotganini yuboradi) |

## Yangi server (droplet: med-new / exam-new) — zaxira, tiklash sinovi, monitoring

Skriptlar `deploy/droplet/` da, serverda `/usr/local/bin/` ga o'rnatilgan (`setup.sh` qiladi). Server soati **UTC** (Toshkent = UTC+5).

| Nima | Qachon | Qayerda |
|---|---|---|
| `spetion-backup` — ikkala baza + fayllar (ERP media, exam storage), 14 kun | har kecha 02:30 (Toshkent) | `/var/backups/spetion/`, `LAST_OK` |
| `spetion-restore-test` — oxirgi ERP nusxasini vaqtinchalik bazaga tiklab sanaydi | yakshanba 04:00 | `/var/backups/spetion/RESTORE_TEST` |
| `spetion-healthcheck` — ERP/exam javobi, disk, xotira, zaxira yangiligi, tiklash sinovi | har 5 daqiqa | `/var/lib/spetion-health/log` |

**Telegram ogohlantirish** (server holati): `/root/.spetion-alert` ga `ALERT_BOT_TOKEN=` va `ALERT_CHAT_ID=` yozing. Xabar faqat holat o'zgarganda keladi (muammo / tuzaldi).
**Ilova xatolari (500)** Telegramga: `/var/www/erp/.env` ga `ALERT_CHAT_ID=` (token bo'lmasa `BOT_TOKEN` ishlatiladi), keyin `systemctl restart erp`.
Chat ID ni bilish: botga yozing va `https://api.telegram.org/bot<TOKEN>/getUpdates` dan `chat.id` ni oling.

**Tashqi nusxa — Telegram (2026-11-23 dan yoqilgan):** `spetion-backup` tugagach `spetion-tg-backup` nusxalarni @spetion_robot orqali **«Spetion DB backup»** guruhiga (`BACKUP_CHAT_ID`) yuboradi. Server ogohlantirishlari va ilova xatolari — **«Spetion logs»** guruhiga (`ALERT_CHAT_ID`). Bot ikkala guruhda admin. Guruh ID si manfiy va `-100` bilan boshlanadi (supergroup); tekshirish: `getChat?chat_id=...`.
- Har kuni: ERP va exam bazalari; fayllar (rasmlar, cheklar) — yakshanba to'liq, boshqa kunlari oxirgi 2 kunda o'zgarganlari.
- Fayllar **GPG (AES-256) bilan shifrlangan**: ichida bolalarning shaxsiy ma'lumoti va yuz rasmlari bor. Parol: serverdagi `/root/.spetion-secrets` → `BACKUP_PASSPHRASE`. **Uni server tashqarisida (parol menejerida) saqlang** — server yo'qolsa, parolsiz nusxani ochib bo'lmaydi. Parolni Telegramning o'sha chatiga yozmang.
- 50 MB dan katta fayl 45 MB lik qismlarga bo'linadi (`.part01`, `.part02` ...).
- Qidirish: Telegramda `#zaxira`, `#erp`, `#exam`, `#fayllar`, sana `#d2026_11_23`.
- Healthcheck: Telegram nusxasi 26 soatdan eski bo'lsa ogohlantiradi.
- Muqobil: rclone'da `spetion-offsite` remote sozlansa, u yerga ham ko'chiriladi.

**Telegram nusxasidan tiklash:**
```bash
cat erp-2026-11-23.dump.gpg.part* > erp.dump.gpg        # qismlarga bo'lingan bo'lsa (aks holda bu qadam kerak emas)
gpg -d erp.dump.gpg > erp.dump                           # parol so'raladi (BACKUP_PASSPHRASE)
sudo -u postgres pg_restore -d erp --clean --no-owner erp.dump
gpg -d files-2026-11-23.tgz.gpg | tar -xz -C /var/www    # fayllar: avval oxirgi to'liq, keyin undan keyingi «o'zgarganlar»
```

**Qo'lda tiklash:** `sudo -u postgres pg_restore -d erp --clean --no-owner /var/backups/spetion/erp-YYYY-MM-DD.dump`; fayllar: `tar -xzf files-YYYY-MM-DD.tgz -C /var/www`.

## Founder yordamchisi (`assistant/`)
Birinchi marta yoqish (serverda, `/var/www/erp/app`, `.env` yuklangan holda, `erp` foydalanuvchisi bilan):
1. `manage.py assistant_access <login>` — ochish (`--off` — yopish, `--no-digest` — xulosasiz; argumentsiz — ro'yxat va xarajat). Bot ulanmagan bo'lsa: `manage.py tg_link <telefon>`.
2. `manage.py send_digest --dry` — xulosani yubormasdan ko'rish.
3. `/etc/cron.d/spetion` ga (UTC, Toshkent 08:00): `0 3 * * * erp cd /var/www/erp/app && set -a && . /var/www/erp/.env && set +a && /var/www/erp/venv/bin/python manage.py send_digest >> /var/www/erp/cron.log 2>&1`
4. AI: `.env` ga `ANTHROPIC_API_KEY=...` (ekranga chiqarmasdan), `systemctl restart erp`. Kalit bo'sh — faqat tugmalar va xulosa. Chegara: `AI_DAY_USD`, `AI_MONTH_USD`; model: `AI_MODEL` (narxi `assistant/ai.py` `PRICES` da bo'lsin).
