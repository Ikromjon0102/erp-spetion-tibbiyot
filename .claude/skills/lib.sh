# Skillar uchun umumiy: serverga ulanish. `source .claude/skills/lib.sh`
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export PYTHONIOENCODING=utf-8
PROD_IP="$(python -c "import socket;print(socket.gethostbyname('my.spetion.uz'))")"
prod() { ssh -i "$HOME/.ssh/spetion_deploy_ed25519" -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 "root@$PROD_IP" "$@"; }
# prod_py fayl.py — serverda Django ichida ishlatadi; baza sessiyasi faqat o'qish rejimida
prod_py() {
  { printf "from django.db import connection\nconnection.cursor().execute('SET default_transaction_read_only = on')\n"; cat "$1"; } |
    prod 'f=$(mktemp /tmp/skill-XXXXXX.py); cat > $f; chmod 644 $f; cd /var/www/erp/app; set -a; . /var/www/erp/.env; set +a
      sudo -E -u erp /var/www/erp/venv/bin/python manage.py shell -v0 -c "exec(open(\"$f\").read())"; rc=$?; rm -f $f; exit $rc'
}
