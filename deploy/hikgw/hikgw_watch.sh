#!/bin/bash
# Gateway rasm serveri (dg_pss, 7091) nazorati — har 5 daqiqada (2026-12-18, founder ruxsati).
# 17.12 da dg_pss qotib qoldi: 7091 ulanishlarni qabul qilmadi, terminallar rasm ololmadi (davomat esa ishlayverdi — sezilmadi).
# Javob bo'lmasa (20 s oraliq bilan 2 marta) — hikgw qayta ishga tushadi (davomatga ta'sir yo'q, terminallar ~1 daqiqada qayta ulanadi)
# va Telegram'ga xabar (/root/.spetion-alert: ALERT_BOT_TOKEN, ALERT_CHAT_ID). 30 daqiqada ko'pi bilan bir marta qayta ishga tushiradi.
# O'rnatish: /usr/local/sbin/hikgw_watch.sh, /etc/cron.d/hikgw-watch: */5 * * * * root /usr/local/sbin/hikgw_watch.sh
URL="http://46.101.207.23:7091/"
LOG=/var/log/hikgw-watch.log
STAMP=/var/lib/hikgw-fw/watch-restart
log(){ echo "$(date '+%F %T') $*" >> "$LOG"; }
probe(){ [ "$(curl -s -m 10 -o /dev/null -w '%{http_code}' "$URL")" != "000" ]; }
alert(){
  [ -r /root/.spetion-alert ] || return 0
  # shellcheck disable=SC1091
  . /root/.spetion-alert
  [ -n "$ALERT_BOT_TOKEN" ] && [ -n "$ALERT_CHAT_ID" ] || return 0
  curl -s -m 10 -o /dev/null "https://api.telegram.org/bot${ALERT_BOT_TOKEN}/sendMessage" \
       --data-urlencode "chat_id=${ALERT_CHAT_ID}" --data-urlencode "text=$1"
}

systemctl is-active --quiet hikgw && probe && exit 0
sleep 20
systemctl is-active --quiet hikgw && probe && exit 0

if [ -f "$STAMP" ] && [ $(( $(date +%s) - $(stat -c %Y "$STAMP") )) -lt 1800 ]; then
  log "javob yo'q, lekin 30 daqiqada qayta ishga tushirilgan — kutiladi"
  exit 0
fi
mkdir -p "$(dirname "$STAMP")"; touch "$STAMP"
log "7091 javob bermadi — hikgw qayta ishga tushirilmoqda"
systemctl restart hikgw
sleep 60
if probe; then
  log "tiklandi"
  alert "⚠️ Gateway rasm xizmati (terminallarga yuz yuborish) javob bermay qoldi — avtomatik qayta ishga tushirildi, hozir ishlayapti. Davomatga ta'sir qilmadi."
else
  log "qayta ishga tushirish yordam bermadi"
  alert "🔴 Gateway rasm xizmati qayta ishga tushirilsa ham javob bermayapti — terminallarga yangi rasmlar o'tmaydi. Texnik tekshiruv kerak (hikgw)."
fi
