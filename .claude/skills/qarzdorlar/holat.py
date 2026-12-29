"""Oldingi «Qarzdorlar boshqaruvi» faylidan foydalanuvchi yozgan holat, sana, izohni ID bo'yicha oladi → holat.json."""
import json, sys
from openpyxl import load_workbook
src, out = sys.argv[1:3]
wb = load_workbook(src, data_only=True, read_only=True)
got = {}
for name in ('Asosiy maktab', 'Tibbiyot maktabi', 'Markaz', 'Bogcha', 'Chiqib ketganlar'):
    rows = wb[name].iter_rows(min_row=5, values_only=True)
    head = list(next(rows)); col = {h: head.index(h) for h in ('ID', "Qarzi (so'm)", 'Holati', "Va'da sanasi", 'Izoh')}
    for r in rows:
        if r[col['ID']] is None:
            continue
        v = r[col["Va'da sanasi"]]
        got[str(int(r[col['ID']]))] = dict(debt=r[col["Qarzi (so'm)"]], st=r[col['Holati']], sana=v.strftime('%Y-%m-%d') if hasattr(v, 'strftime') else None, izoh=r[col['Izoh']])
assert got, 'ID ustuni topilmadi'
json.dump(got, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
print('eski faylda', len(got), 'kishi; belgilangan', sum(x['st'] != "Qo'ng'iroq qilinmagan" or bool(x['sana'] or x['izoh']) for x in got.values()))
