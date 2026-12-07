# Hik DeviceGateway — my.spetion.uz da sinov (2026-12-06)

Batafsil: `docs/isup-server.md`, 0.3-bo'lim.

- Joy: `/opt/hikgw` (arxiv `/opt/hikgw-src/gw.tar.gz`). Xizmat: `hikgw.service` (shu papkadagi nusxa).
- Hikvision `install.sh` / `-install` **ishlatilmagan**: ular `/etc/ld.so.conf` ga o'z libcrypto/libssl'ini, 20 ta
  sysctl, `system.conf` limitlari, ufw'da 443/554/7091/15000–17000 ni qo'shadi va nomida «pss» bo'lgan har jarayonni o'ldiradi.
  Faqat `ConfigUpgrade.sh` (konfiglar), `/etc/sfrzcfg` nusxasi, web port 8088 va ISUP manzili public IP qilingan.
- Tashqariga **7661/tcp+udp**, va faqat Asosiy maktab IP'siga **7091/tcp** (terminal rasmni shu yerdan oladi) (ufw). Web/API — faqat SSH tunnel:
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

## Olib tashlash

`systemctl disable --now hikgw && rm /etc/systemd/system/hikgw.service /etc/sfrzcfg && rm -rf /opt/hikgw /opt/hikgw-src /var/lock/subsys/DeviceGatewayService && ufw delete allow 7661/tcp && ufw delete allow 7661/udp && systemctl daemon-reload`
(`/var/backups/system.conf.before-hikgw-20261206` — tegilmagan, faqat ehtiyot nusxa.)
