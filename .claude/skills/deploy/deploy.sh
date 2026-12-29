#!/bin/bash
# deploy.sh test  — hamma testlar 4 qismda parallel (~5 daqiqa)
# deploy.sh ship [--dry] — testdan o'tgan commitni serverga chiqaradi (--dry: serverda hech narsa o'zgarmaydi)
set -e -o pipefail
source "$(dirname "$0")/../lib.sh"; cd "$ROOT"
D="$ROOT/datalar/deploy"; mkdir -p "$D"
clean() { [ -z "$(git status --porcelain)" ] || { echo "TO'XTADI: commit qilinmagan o'zgarish bor"; git status --short; exit 1; }
          [ "$(git branch --show-current)" = main ] || { echo "TO'XTADI: main emas"; exit 1; }; }
case "$1" in
test)
  clean; H=$(git rev-parse HEAD); rm -f "$D"/t?.log "$D/tested"
  export DEBUG=1 SECRET_KEY=local-test; unset SQLITE_PATH
  python manage.py makemigrations --check --dry-run >/dev/null || { echo "TO'XTADI: migratsiya yozilmagan"; exit 1; }
  G=("panel" "billing finance org accounts" "academics access examlink exams gallery")
  ALL=$(git ls-files | grep -E '(^|/)tests?(_[^/]*)?\.py$' | cut -d/ -f1 | grep -v '^\.' | sort -u)
  REST=""; for a in $ALL; do [[ " ${G[*]} " == *" $a "* ]] || REST="$REST $a"; done; G+=("$REST")
  P=(); for i in 0 1 2 3; do python manage.py test ${G[$i]} > "$D/t$i.log" 2>&1 & P+=($!); done
  BAD=0; for i in 0 1 2 3; do wait ${P[$i]} || BAD=1; echo "[${G[$i]}] $(grep -E '^(Ran|OK|FAILED)' "$D/t$i.log" | tr '\n' ' ')"; done
  if [ $BAD = 1 ]; then grep -hE '^(FAIL|ERROR|ModuleNotFoundError)' "$D"/t?.log | sort -u; echo "TESTLAR O'TMADI"; exit 1; fi
  clean; [ "$H" = "$(git rev-parse HEAD)" ] || { echo "TO'XTADI: test paytida kod o'zgargan"; exit 1; }
  echo "$H" > "$D/tested"; echo "HAMMASI O'TDI $(git rev-parse --short HEAD)" ;;
ship)
  clean; T=$(cat "$D/tested" 2>/dev/null) || { echo "TO'XTADI: avval testlar"; exit 1; }
  git diff --quiet "$T" HEAD -- ':!*.md' || { echo "TO'XTADI: testdan keyin kod o'zgargan"; exit 1; }
  git fetch -q; [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || { echo "TO'XTADI: GitHub'ga push qilinmagan (yoki u yerda yangiroq kod bor)"; exit 1; }
  H=$(git rev-parse --short HEAD); A="$D/erp-$H.tgz"; git archive --format=tar.gz -o "$A" "$H"
  if [ "$2" = --dry ]; then prod 'systemctl is-active erp; df -h / | tail -1'; echo "SINOV: $H tayyor, serverga hech narsa yuborilmadi"; rm -f "$A"; exit 0; fi
  prod "cat > /root/erp-$H.tgz" < "$A"
  [ "$(sha256sum < "$A" | cut -d' ' -f1)" = "$(prod "sha256sum < /root/erp-$H.tgz" | cut -d' ' -f1)" ] || { echo "TO'XTADI: fayl buzilib yetgan"; exit 1; }
  rm -f "$A"; tr -d '\r' < deploy/droplet/deploy_erp.sh | prod "cat > /root/deploy_erp.sh"
  prod "systemd-run --unit=dep-$H --collect bash -c 'bash /root/deploy_erp.sh $H > /root/dep-$H.log 2>&1; echo EXIT \$? >> /root/dep-$H.log'"
  for i in $(seq 15); do sleep 4; prod "grep -q ^EXIT /root/dep-$H.log" && break; done
  prod "cat /root/dep-$H.log; TZ=Asia/Tashkent date '+Toshkent %d.%m %H:%M'" | tee "$D/last.log"
  grep -q '^EXIT 0' "$D/last.log" && grep -q '^login 200' "$D/last.log" && echo "DEPLOY O'TDI $H" || { echo "DEPLOY XATO yoki hali tugamagan — /root/dep-$H.log"; exit 1; } ;;
*) echo "deploy.sh test | ship [--dry]"; exit 2 ;;
esac
