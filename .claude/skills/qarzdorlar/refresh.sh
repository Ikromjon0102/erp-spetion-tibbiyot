#!/bin/bash
# refresh.sh [eski.xlsx] [chiqish.xlsx] — yangi ma'lumot + eski fayldagi holatlar. Eski fayl o'zgartirilmaydi.
set -e -o pipefail
source "$(dirname "$0")/../lib.sh"; cd "$ROOT"
S=.claude/skills/qarzdorlar; D=datalar/qarzdorlar; mkdir -p $D
DESK="$(cygpath -u "$(powershell -NoProfile -Command '[Environment]::GetFolderPath("Desktop")' | tr -d '\r')")"
OLD="${1:-$(ls -t "$DESK"/Qarzdorlar\ boshqaruvi*.xlsx 2>/dev/null | head -1 || true)}"
OUT="${2:-$DESK/Qarzdorlar boshqaruvi $(date +%d.%m.%Y).xlsx}"
[ -e "$OUT" ] && OUT="${OUT%.xlsx} $(date +%H-%M).xlsx"
rm -f $D/holat.json $D/stage1.xlsx
if [ -n "$OLD" ]; then
  echo "Eski fayl: $OLD"
  [ -e "$(dirname "$OLD")/~\$$(basename "$OLD")" ] && echo "DIQQAT: eski fayl Excel'da ochiq — oxirgi saqlangan holati olinadi"
  python $S/holat.py "$OLD" $D/holat.json
fi
prod_py $S/dump.py > $D/raw.txt
python -c "import json;t=open('$D/raw.txt',encoding='utf-8').read();i=t.rindex('@@');d=json.loads(t[i+2:]);json.dump(d,open('$D/data.json','w',encoding='utf-8'),ensure_ascii=False);print('server vaqti',d['at'][:16])"
python $S/build.py $D/stage1.xlsx
pwsh -NoProfile -ExecutionPolicy Bypass -File $S/finish.ps1 -Src "$(cygpath -w "$ROOT/$D/stage1.xlsx")" -Out "$(cygpath -w "$OUT")"
ls -l "$OUT"
