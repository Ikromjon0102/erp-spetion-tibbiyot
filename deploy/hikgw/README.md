# Hik DeviceGateway — my.spetion.uz da sinov (2026-12-06)

Batafsil: `docs/isup-server.md`, 0.3-bo'lim.

- Joy: `/opt/hikgw` (arxiv `/opt/hikgw-src/gw.tar.gz`). Xizmat: `hikgw.service` (shu papkadagi nusxa).
- Hikvision `install.sh` / `-install` **ishlatilmagan**: ular `/etc/ld.so.conf` ga o'z libcrypto/libssl'ini, 20 ta
  sysctl, `system.conf` limitlari, ufw'da 443/554/7091/15000–17000 ni qo'shadi va nomida «pss» bo'lgan har jarayonni o'ldiradi.
  Faqat `ConfigUpgrade.sh` (konfiglar), `/etc/sfrzcfg` nusxasi, web port 8088 va ISUP manzili public IP qilingan.
- Tashqariga **7661/tcp+udp**, va **7091/tcp** (terminal rasmni shu yerdan oladi) — faqat ulangan terminallar IP'siga, `hikgw_fw.py` har daqiqada yangilaydi (maktab IP'lari dinamik; 2026-12-18), hamda provayder tarmoqlariga doimiy — `isp_ranges.txt` + `hikgw_isp.sh` (serverda `/usr/local/share/hikgw/`, `/usr/local/sbin/`) (ufw). Web/API — faqat SSH tunnel:
  `ssh -i ~/.ssh/spetion_deploy_ed25519 -N -L 18088:127.0.0.1:8088 root@46.101.207.23` → http://127.0.0.1:18088
- Sirlar (repoda yo'q): gateway admin — serverda `/root/.hikgw-pass`, noutbukda `E:\VM\hikgw-prod-pass.txt`;
  ISUP kalitlari va devIndex — serverda `/root/.hikgw-isup.json`, noutbukda `E:\VM\hikgw-isup-keys.json`.
- Gateway'dagi qurilmalar: `spetion13`…`spetion16` = panel qurilmalari 13–16 (Asosiy maktab kirish1/2, chiqish1/2).

## Sinov tartibi

1. **Maktabda** (noutbuk `Uztelecom_5G_47FA` Wi-Fi'da):
   `python deploy/hikgw/point_terminals.py 13 --dry` → keyin `python deploy/hikgw/point_terminals.py 13`
   (bitta terminal bilan boshlash; eski ISUP sozlamasi `E:\VM\ehome-backup-13.xml` ga saqlanadi).
2. **Istalgan joydan** (avval `pg_dump` zaxira — FaceSync yoziladi):
   ```sh
   (sed 's/from \.hikvision/from access.hikvision/' access/gateway.py; cat deploy/hikgw/gateway_sync.py) | \
     ssh -i ~/.ssh/spetion_deploy_ed25519 root@46.101.207.23 'cd /var/www/erp/app && set -a && . /var/www/erp/.env && set +a && \
     export HIKGW_PASS="$(cat /root/.hikgw-pass)" HIKGW_ISUP="$(tr -d "\r\n" < /root/.hikgw-isup.json)" HIKGW_COMMIT=0 && \
     sudo -E -u erp /var/www/erp/venv/bin/python manage.py shell'
   ```
   `HIKGW_COMMIT=0` — faqat holat; `1` — yuklanmagan rasmlarni yuboradi.

## Paneldan yuborish — deploy (2026-12-07)

Kod: `access/face_queue.py` (navbat), panel «Qurilmalar» va «Yuz rasmlari». Kerak bo'ladigan bir martalik sozlama:

1. Odatdagi deploy: `pg_dump` → kod → `migrate` (`access.0009`) → `collectstatic`.
2. Gateway parolini `.env` ga qo'shish (ekranga chiqarmasdan; fayl egasi `erp`, 600 qoladi), keyin `systemctl restart erp`:
   `grep -q '^HIKGW_PASS=' /var/www/erp/.env || printf "HIKGW_PASS='%s'\n" "$(tr -d '\r\n' < /root/.hikgw-pass)" >> /var/www/erp/.env`
   (avval tekshirish: `.env` oxirgi qatori yangi qator bilan tugasin; parolda `'` bo'lmasin.)
3. `manage.py gateway_link` (ko'rsatadi) → `manage.py gateway_link --commit` (13–16 ga devIndex yoziladi).
4. Cron (`/etc/cron.d/spetion`), navbat server qayta yuklanganda ham davom etsin:
   `*/3 * * * * erp cd /var/www/erp/app && set -a && . /var/www/erp/.env && set +a && /var/www/erp/venv/bin/python manage.py face_queue >> /var/www/erp/cron.log 2>&1`
5. Tekshirish: «Qurilmalar»da 4 terminal «onlayn»; bitta odamni belgilab yuborish → «Terminallarda bor».

Orqaga qaytarish: `.env` dan `HIKGW_PASS` ni olib tashlab, `systemctl restart erp` — panel avvalgidek ishlaydi (cron ham navbatga tegmaydi).

## Olib tashlash

`systemctl disable --now hikgw && rm /etc/systemd/system/hikgw.service /etc/sfrzcfg && rm -rf /opt/hikgw /opt/hikgw-src /var/lock/subsys/DeviceGatewayService && ufw delete allow 7661/tcp && ufw delete allow 7661/udp && systemctl daemon-reload`
(`/var/backups/system.conf.before-hikgw-20261206` — tegilmagan, faqat ehtiyot nusxa.)

- **Nazorat (18.12):** `hikgw_watch.sh` — cron har 5 daqiqada 7091 ni tekshiradi; javob bo'lmasa `hikgw` qayta ishga tushadi va Telegram'ga xabar (`/root/.spetion-alert`).
