#!/bin/bash
# Saytning kunlik ko'rigi. Faqat o'qiydi, hech narsa o'zgartirmaydi.
source "$(dirname "$0")/../lib.sh"; cd "$ROOT"
echo "## Sayt"; curl -s -o /dev/null -m 20 -w 'login %{http_code} %{time_total}s, sertifikat xatosi: %{ssl_verify_result}\n' https://my.spetion.uz/login/
prod 'echo "## Xizmatlar"; for s in erp hikgw postgresql nginx; do echo "$s $(systemctl is-active $s)"; done
echo "## Disk va xotira"; df -h / | tail -1; free -m | sed -n 2p
echo "## Oxirgi baza nusxalari (kunlik 02:30 Toshkent; vaqt UTC)"; ls -lt --time-style="+%d.%m %H:%M" /var/backups/spetion/erp-*.dump | head -2 | awk "{print \$5,\$6,\$7,\$8}"
echo "## Sertifikat"; echo | openssl s_client -servername my.spetion.uz -connect 127.0.0.1:443 2>/dev/null | openssl x509 -noout -enddate
echo "## Dastur xatolari, 24 soat"; journalctl -u erp --since -24h --no-pager -o cat | grep -E "^[A-Za-z_.]*(Error|Exception)\b|Internal Server Error" | grep -v DisallowedHost | sort | uniq -c | sort -rn | head -8'
prod_py .claude/skills/tekshir/check.py
