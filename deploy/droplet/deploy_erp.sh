#!/bin/bash
# my.spetion.uz: ERP kodini yangilash (serverda, root). Arxiv oldindan /root/erp-<H>.tgz ga yuklangan bo'lishi kerak.
# Ishlatish (noutbukdan) — docs/runbook.md «Production: my.spetion.uz». push.sh ishlatilmaydi (exam ham ketadi).
#   bash deploy_erp.sh <commit qisqa hash> [tekshiriladigan fayl...]
set -e -o pipefail
H=${1:?commit hash kerak}; shift || true
set -a; . /var/www/erp/.env; set +a
F=/var/backups/erp/erp-before-deploy-$H-$(date -u +%Y%m%d-%H%M).sql.gz; umask 077
PGPASSWORD="$DB_PASSWORD" pg_dump -h "${DB_HOST:-localhost}" -U "$DB_USER" "$DB_NAME" | gzip > "$F"; gzip -t "$F"; ls -l "$F"
tar -C /var/www/erp -czf /var/backups/erp/app-code-before-$H.tgz --exclude=app/media --exclude=app/.cache --exclude=app/staticfiles app
umask 022
cd /var/www/erp/app
REQ_OLD=$(sha256sum requirements.txt 2>/dev/null || true)
tar -xzf /root/erp-$H.tgz -C . --no-same-owner
tar -tzf /root/erp-$H.tgz | sed 's#/$##' | tr '\n' '\0' | xargs -0 chown -h erp:erp
if [ "$REQ_OLD" != "$(sha256sum requirements.txt)" ]; then      # yangi paket qo'shilgan bo'lsa
  sudo -u erp /var/www/erp/venv/bin/pip install -q -r requirements.txt 2>&1 | tail -3
fi
M="sudo -E -u erp /var/www/erp/venv/bin/python manage.py"
$M check 2>&1 | tail -1; $M migrate --noinput 2>&1 | tail -3
$M collectstatic --noinput 2>&1 | tail -1
systemctl restart erp; sleep 4; systemctl is-active erp
for i in 1 2 3; do curl -s -o /dev/null -w 'login %{http_code} %{time_total}\n' https://my.spetion.uz/login/; done
[ $# -gt 0 ] && ls -l "$@"
journalctl -u erp --since '-1min' --no-pager | grep -iE 'error|traceback|exception' | grep -v DisallowedHost | head -5 || true
rm -f /root/erp-$H.tgz
