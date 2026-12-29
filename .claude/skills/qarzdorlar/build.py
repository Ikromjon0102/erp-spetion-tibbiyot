"""Qarzdorlar — boshqaruv fayli (dashboard, holat belgilash, sinflar kesimi). 1-bosqich openpyxl; tugma va kesgichlar finish.ps1 da.
build.py <chiqish.xlsx>; ma'lumot — datalar/qarzdorlar/data.json, eski holatlar — holat.json (bo'lsa)."""
import json, os, re, sys
from collections import Counter, defaultdict
from datetime import date
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.formatting.rule import DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

OUT = sys.argv[1]
d = json.load(open('datalar/qarzdorlar/data.json', encoding='utf-8'))
NOW = date.fromisoformat(d['at'][:10])
STAMP = f"{NOW:%d.%m.%Y}, soat {d['at'][11:16]} holatiga"
OLD = json.load(open('datalar/qarzdorlar/holat.json', encoding='utf-8')) if os.path.exists('datalar/qarzdorlar/holat.json') else {}
OY = ['', 'yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']
ORGS = [('2', 'Asosiy maktab', 'Asosiy maktab', 'Sinf'), ('1', 'Tibbiyot maktabi', 'Tibbiyot maktabi', 'Sinf'),
        ('4', "O'quv markaz", 'Markaz', 'Guruh'), ('3', "Bog'cha", 'Bogcha', 'Guruh')]
ONAME = {o: n for o, n, _, _ in ORGS}
SHEET = {o: s for o, _, s, _ in ORGS}
NEW, CALLED, PROM, NOANS, PAID = "Qo'ng'iroq qilinmagan", "Qo'ng'iroq qilindi", "Va'da berdi", "Ko'tarmadi", "To'ladi"
STAT = [NEW, CALLED, PROM, NOANS, PAID]

# ---------------------------------------------------------------- ma'lumot
norm = lambda s: re.sub(r"[^a-z]", '', s.lower().replace('x', 'h').replace('q', 'k')) or s.lower()
digits = lambda s: re.sub(r'\D', '', s)
people = []
for s in d['st']:
    owe = [r for r in s['rows'] if r['debt'] > 0]
    orgs = {str(d['branches'][str(r['b'])][1]) for r in owe}
    assert len(orgs) == 1
    par = [p for p in s['parents'] if p[1]] or s['parents']
    phones = list(dict.fromkeys(p[1] for p in par if p[1]))
    people.append(dict(id=s['id'], active=s['active'], org=orgs.pop(), name=s['name'], debt=s['debt'],
        group=', '.join(dict.fromkeys(r['g'] or s['group'] or '—' for r in owe)),
        parts=[(d['branches'][str(r['b'])][0], r['g'] or s['group'] or '—', r['debt']) for r in owe],
        branch=', '.join(sorted({d['branches'][str(r['b'])][0] for r in owe})), parent=', '.join(dict.fromkeys(p[0] for p in par)),
        phones=phones, months=', '.join(OY[int(m[5:7])] for m in sorted({r['m'] for r in owe})),
        amount=sum(r['amount'] for r in owe), paid=sum(r['paid'] for r in owe), leftd=s['left']))
same = defaultdict(list)
for p in people:
    same[norm(p['name'])].append(p)
for p in people:
    f = []
    tw = [x for x in same[norm(p['name'])] if x is not p]
    shared = [x for x in tw if set(map(digits, x['phones'])) & set(map(digits, p['phones']))]
    if shared:
        f.append("Ikki marta yozilgan bo'lishi mumkin" if any(x['active'] == p['active'] for x in shared) else
                 "Chiqib ketganlarda ham bor" if p['active'] else "Qarzdorlarda ham bor (hozir o'qiydi)")
    elif tw:
        f.append('Shu ismli yana biri bor')
    if not p['phones']:
        f.append("Telefon yo'q")
    if any(len(digits(t)) != 12 for t in p['phones']):
        f.append("Telefon raqami xato")
    if len(p['phones']) > 2:
        f.append('Yana telefon: ' + ', '.join(p['phones'][2:]))
    if not p['active'] and p['leftd'][:7] == f'{NOW:%Y-%m}' and int(p['leftd'][8:]) <= 10:
        f.append('Oy boshida ketgan')
    o = OLD.get(str(p['id'])) or {}
    p['st'], p['izoh'] = o.get('st') if o.get('st') in STAT else NEW, o.get('izoh')
    p['sana'] = date.fromisoformat(o['sana']) if o.get('sana') else None
    if p['st'] == PAID:             # «To'ladi» deyilgan, lekin tizimda hali ham qarzdor
        if int(o['debt'] or 0) == p['debt']:
            f.insert(0, "«To'ladi» belgilangan, lekin tizimda to'lov yo'q")
        else:
            p['st'] = CALLED
            f.insert(0, f"Avval «To'ladi» edi, qarzi o'zgargan (oldin {format(int(o['debt'] or 0), ',').replace(',', ' ')})")
    p['flag'] = '; '.join(f)
people.sort(key=lambda p: (-p['debt'], p['name']))
act, gone = [p for p in people if p['active']], [p for p in people if not p['active']]

# ---------------------------------------------------------------- uslub
NAVY, INK, MUTE, LINE, PLANE = '0F2A4A', '191919', '666666', 'D9DEE6', 'F4F6F9'
BLUE, GREEN, RED = '257DE0', '008A17', 'C0282A'
F = lambda **k: Font(name='Segoe UI', **{'size': 10, 'color': INK, **k})
fill = lambda c: PatternFill('solid', fgColor=c, bgColor=c)      # bgColor — shartli formatda shu ishlatiladi
side = Side(style='thin', color=LINE)
BOX = Border(left=side, right=side, top=side, bottom=side)
MONEY = '#,##0'
wb = Workbook()
q = lambda s: "'" + s + "'"
phone_cell = lambda t: f'=HYPERLINK("tel:+{digits(t)}","{t}")' if t else None
HR = 5     # jadval sarlavhasi qatori


def base(ws, title, sub, tab, cols):
    """1–2-qator sarlavha, 3-qator kesgichlar joyi (finish.ps1), 5-qator jadval sarlavhasi."""
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.tabColor = tab
    for c in range(1, cols + 1):
        for r in (1, 2):
            ws.cell(r, c).fill = fill(NAVY)
        for r in (3, 4):
            ws.cell(r, c).fill = fill(PLANE)
    ws['B1'] = title; ws['B1'].font = F(bold=True, size=15, color='FFFFFF')
    ws['B2'] = sub; ws['B2'].font = F(size=9, color='C9D6E8')
    ws.row_dimensions[1].height, ws.row_dimensions[2].height = 27, 18
    ws.row_dimensions[3].height, ws.row_dimensions[4].height = 90, 20


def table(ws, name, cols, rows, editable=(), tall=False):
    """cols: (sarlavha, kenglik, turi). turi: n|t|w|m|d|p. Jadval HR-qatordan."""
    for c, (h, w, _) in enumerate(cols, 1):
        x = ws.cell(HR, c, h)
        x.font = F(bold=True, color='FFFFFF'); x.fill = fill('2F6B2F' if h in editable else '27496D'); x.border = BOX
        x.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        ws.column_dimensions[L(c)].width = w
    ws.row_dimensions[HR].height = 32
    for i, row in enumerate(rows, HR + 1):
        for c, ((h, _, k), v) in enumerate(zip(cols, row), 1):
            x = ws.cell(i, c, v); x.border = BOX
            x.font = F(bold=True, color=RED) if h == "Qarzi (so'm)" else F(color=BLUE) if k == 'p' else F(size=9, color=MUTE) if k == 'w' else F()
            x.alignment = Alignment(vertical='center', wrap_text=k == 'w' and tall, shrink_to_fit=(k == 'w' and not tall) or h == "O'quvchi" or None, horizontal='center' if k in 'nd' else None)
            x.number_format = {'m': MONEY, 'd': 'dd.mm.yyyy'}.get(k, 'General')
            if h in editable:
                x.fill = fill('F3FAF3')
    for i in range(HR + 1, HR + 1 + len(rows)): ws.row_dimensions[i].height = 28 if tall else 19
    last = HR + len(rows)
    t = Table(displayName=name, ref=f'A{HR}:{L(len(cols))}{last}')
    t.tableStyleInfo = TableStyleInfo(name='TableStyleLight1', showRowStripes=False)
    ws.add_table(t)
    ws.freeze_panes = ws.cell(HR + 1, 4)
    ws.print_title_rows = f'{HR}:{HR}'
    ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToHeight = 'landscape', 9, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = ws.page_margins.right = 0.3
    return HR + 1, last


def status_colors(ws, a, b, last_col, st='D', dt='E'):
    cf = ws.conditional_formatting
    cf.add(f'{dt}{a}:{dt}{b}', FormulaRule(formula=[f'AND(ISNUMBER(${dt}{a}),${dt}{a}>0,${dt}{a}<TODAY(),${st}{a}<>"{PAID}")'],
                                           fill=fill('DC3C3D'), font=Font(color='FFFFFF', bold=True)))
    for s, c in ((PROM, 'FFF0C2'), (NOANS, 'FBDDCB'), (CALLED, 'D6E8FC')):
        cf.add(f'{st}{a}:{st}{b}', FormulaRule(formula=[f'${st}{a}="{s}"'], fill=fill(c)))
    cf.add(f'A{a}:{L(last_col)}{b}', FormulaRule(formula=[f'${st}{a}="{PAID}"'], fill=fill('CDEFD2')))


EDIT = ('Holati', "Va'da sanasi", 'Izoh')


def org_sheet(ws, tname, rows, gname, branch=False, left=False):
    cols = [('№', 5, 'n'), ("O'quvchi", 30, 't'), ("Qarzi (so'm)", 14, 'm'), ('Holati', 24, 't'), ("Va'da sanasi", 13, 'd'), ('Izoh', 26, 'w')]
    cols += [('Tashkilot', 17, 't')] if left else []
    cols += [(gname, 46 if branch or left else 22, 'w')] + ([('Filial', 13, 'w')] if branch else []) + ([('Chiqqan sanasi', 13, 't')] if left else [])
    cols += [('Telefon', 19, 'p'), ('2-telefon', 19, 'p'), ('Ota-onasi', 30, 'w'), ('Qaysi oy uchun', 15, 't'),
             ('Hisoblangan', 13, 'm'), ("To'langan", 13, 'm'), ('Tekshiruv', 30, 'w'), ('ID', 8, 'n')]
    out = []
    for i, p in enumerate(rows, 1):
        r = [i, p['name'], p['debt'], p['st'], p['sana'], p['izoh']] + ([ONAME[p['org']]] if left else []) + [p['group']] + ([p['branch']] if branch else [])
        r += (['.'.join(reversed(p['leftd'].split('-')))] if left else [])
        ph = p['phones'] + ['', '']
        out.append(r + [phone_cell(ph[0]), phone_cell(ph[1]), p['parent'], p['months'], p['amount'], p['paid'], p['flag'] or None, p['id']])
    a, b = table(ws, tname, cols, out, EDIT, tall=branch or left)
    dv = DataValidation(type='list', formula1='Royxat!$A$2:$A$6', allow_blank=False, showErrorMessage=True,
                        errorTitle='Holat', error="Ro'yxatdan tanlang")
    dd = DataValidation(type='date', operator='greaterThan', formula1='46000', allow_blank=True, showErrorMessage=True,
                        errorTitle='Sana', error='Sanani 05.01.2027 kabi yozing')
    ws.add_data_validation(dv); ws.add_data_validation(dd)
    dv.add(f'D{a}:D{b}'); dd.add(f'E{a}:E{b}')
    idc, fc = L(len(cols)), L(len(cols) - 1)
    ws.conditional_formatting.add(f'{fc}{a}:{fc}{b}', FormulaRule(formula=[f'LEN({fc}{a})>0'], font=Font(color='8A5A00'), fill=fill('FFF6DC')))
    status_colors(ws, a, b, len(cols))
    ws.column_dimensions[idc].hidden = True
    ws['B4'] = f"=\"Ko'rinayotgani: \"&SUBTOTAL(103,B{a}:B{b})&\" kishi\""
    ws['C4'] = f'=SUBTOTAL(109,C{a}:C{b})'; ws['C4'].number_format = MONEY
    ws['B4'].font = F(bold=True); ws['C4'].font = F(bold=True, color=RED)
    ws['D4'] = "▼ Yashil sarlavhali 3 ustunni siz to'ldirasiz"; ws['D4'].font = F(size=9, color='2F6B2F', italic=True)
    return a, b, idc


# ---------------------------------------------------------------- varaqlar
dash = wb.active; dash.title = 'Dashboard'
uw = wb.create_sheet('Umumiy')
info = {}
for o, n, s, g in ORGS:
    ws = wb.create_sheet(s)
    base(ws, f'{n} — qarzdorlar', f"{STAMP} · hozir o'qiyotganlar", BLUE, 16 if o == '4' else 15)
    info[o] = org_sheet(ws, 'T_' + s.replace(' ', '_'), [p for p in act if p['org'] == o], g, branch=o == '4')
sw = wb.create_sheet('Sinflar')
gw = wb.create_sheet('Chiqib ketganlar')
base(gw, 'Chiqib ketgan qarzdorlar', f"{STAMP} · umumiy jamiga qo'shilmagan · avval hisobchi bilan tekshiring", '8A8A8A', 17)
ga, gb, _ = org_sheet(gw, 'T_Ketgan', gone, 'Oxirgi sinf / guruh', left=True)
rw = wb.create_sheet('Royxat')
hw = wb.create_sheet('Hisob')

rw['A1'] = 'Holatlar'
for i, s in enumerate(STAT, 2): rw.cell(i, 1, s)
rw['C1'] = 'Tashkilotlar'
for i, s in enumerate(['Barchasi'] + [n for _, n, _, _ in ORGS], 2): rw.cell(i, 3, s)


# Umumiy: holat tashkilot varag'idan o'qiladi (ID bo'yicha — saralash buzmaydi)
def look(p, i, col):
    a, b, idc = info[p['org']]; s = q(SHEET[p['org']])
    return f"INDEX({s}!${col}${a}:${col}${b},MATCH($L{i},{s}!${idc}${a}:${idc}${b},0))"


base(uw, "Umumiy ro'yxat — barcha tashkilotlar", f"{STAMP} · hozir o'qiyotganlar", NAVY, 12)
rows = []
for k, p in enumerate(act):
    i = HR + 1 + k; ph = p['phones'] + ['', '']
    rows.append([k + 1, p['name'], p['debt'], '=' + look(p, i, 'D'), f'=IF({look(p, i, "E")}="","",{look(p, i, "E")})', f'=IF({look(p, i, "F")}="","",{look(p, i, "F")})',
                 ONAME[p['org']], p['group'], phone_cell(ph[0]), phone_cell(ph[1]), p['flag'] or None, p['id']])
ua, ub = table(uw, 'T_Umumiy', [('№', 5, 'n'), ("O'quvchi", 30, 't'), ("Qarzi (so'm)", 14, 'm'), ('Holati', 24, 't'), ("Va'da sanasi", 13, 'd'), ('Izoh', 26, 'w'),
    ('Tashkilot', 17, 't'), ('Sinf / guruh', 46, 'w'), ('Telefon', 19, 'p'), ('2-telefon', 19, 'p'), ('Tekshiruv', 30, 'w'), ('ID', 8, 'n')], rows, tall=True)
uw.column_dimensions['L'].hidden = True
status_colors(uw, ua, ub, 12)
uw['B4'] = f"=\"Ko'rinayotgani: \"&SUBTOTAL(103,B{ua}:B{ub})&\" kishi\""; uw['C4'] = f'=SUBTOTAL(109,C{ua}:C{ub})'; uw['C4'].number_format = MONEY
uw['B4'].font = F(bold=True); uw['C4'].font = F(bold=True, color=RED)
uw['D4'] = "Holat bu yerda emas, tashkilotning o'z varag'ida belgilanadi — bu yerga o'zi keladi"; uw['D4'].font = F(size=9, color=MUTE, italic=True)
block = DataValidation(type='custom', formula1='FALSE', showErrorMessage=True, errorTitle='Bu yerda yozilmaydi',
                       error="Holat, sana va izohni o'quvchining tashkiloti varag'ida belgilang. Bu yerga o'zi keladi.")
uw.add_data_validation(block); block.add(f'D{ua}:F{ub}')

# Hisob (yashirin): har odam — dashboard uchun; o'ngda har guruh qarzi — Sinflar uchun
U = lambda c: f'Umumiy!${c}${ua}:${c}${ub}'
hw.append(['ID', 'Tashkilot', 'Qarz', 'Holat', "Va'da", 'Kalit qarz', "Kalit va'da", None, 'ID', 'Tashkilot', 'Filial', 'Guruh', 'Qarz', "To'ladi"])
N = len(act) + 1
for k, p in enumerate(act):
    i = k + 2
    hw.cell(i, 1, p['id']); hw.cell(i, 2, ONAME[p['org']]); hw.cell(i, 3, p['debt'])
    hw.cell(i, 4, f"=INDEX({U('D')},MATCH(A{i},{U('L')},0))")
    hw.cell(i, 5, f"=INDEX({U('E')},MATCH(A{i},{U('L')},0))")
    sel = f'OR(Dashboard!$D$4="Barchasi",Dashboard!$D$4=B{i})'
    hw.cell(i, 6, f'=IF(AND({sel},D{i}<>"{PAID}"),C{i}+1-{i}/10000,0)')
    hw.cell(i, 7, f'=IF(AND({sel},D{i}<>"{PAID}",ISNUMBER(E{i})),IF(E{i}<=TODAY(),100000-E{i}+1-{i}/10000,0),0)')
j = 2
groups = defaultdict(lambda: [set(), 0])
for p in act:
    for br, g, debt in p['parts']:
        hw.cell(j, 9, p['id']); hw.cell(j, 10, ONAME[p['org']]); hw.cell(j, 11, br); hw.cell(j, 12, g); hw.cell(j, 13, debt)
        hw.cell(j, 14, f'=IF(INDEX($D$2:$D${N},MATCH(I{j},$A$2:$A${N},0))="{PAID}",M{j},0)')
        x = groups[(p['org'], br, g)]; x[0].add(p['id']); x[1] += debt
        j += 1
M = j - 1

# Sinflar
order = {o: i for i, (o, *_) in enumerate(ORGS)}
nat = lambda s: (int(re.match(r'\d+', s).group()) if re.match(r'\d+', s) else 999, s)
gl = sorted(groups.items(), key=lambda kv: (order[kv[0][0]], kv[0][1] if kv[0][0] == '4' else '', nat(kv[0][2])))
base(sw, "Sinf va guruhlar bo'yicha", f"{STAMP} · ikki guruhda o'qiydigan o'quvchi ikkalasida ham sanaladi, puli esa guruhlarga bo'lingan", '6A4CE2', 9)
rows = []
for k, ((o, br, g), (ids, debt)) in enumerate(gl):
    i = HR + 1 + k
    rows.append([k + 1, ONAME[o], br, g, len(ids), debt,
                 f'=SUMPRODUCT((Hisob!$J$2:$J${M}=B{i})*(Hisob!$K$2:$K${M}=C{i})*(Hisob!$L$2:$L${M}=D{i})*Hisob!$N$2:$N${M})', f'=F{i}-G{i}', f'=IF(F{i}=0,0,G{i}/F{i})'])
sa, sb = table(sw, 'T_Sinflar', [('№', 5, 'n'), ('Tashkilot', 20, 't'), ('Filial', 15, 't'), ('Sinf / guruh', 40, 't'), ('Qarzdorlar', 12, 'n'),
    ("Qarzi (so'm)", 16, 'm'), ('Undirildi', 16, 'm'), ('Qoldi', 16, 'm'), ('Undirish foizi', 18, 't')], rows)
for i in range(sa, sb + 1): sw.cell(i, 9).number_format = '0%'
sw.conditional_formatting.add(f'H{sa}:H{sb}', DataBarRule('num', 0, 'max', color='9DC8F7'))
sw.freeze_panes = f'E{HR + 1}'
sw['D4'] = "Ko'rinayotgani jami:"; sw['D4'].font = F(bold=True); sw['D4'].alignment = Alignment(horizontal='right')
for c in 'FGH':
    sw[f'{c}4'] = f'=SUBTOTAL(109,{c}{sa}:{c}{sb})'; sw[f'{c}4'].number_format = MONEY; sw[f'{c}4'].font = F(bold=True, color=RED if c != 'G' else GREEN)

# ---------------------------------------------------------------- Dashboard (A chekka, B..M)
dash.sheet_view.showGridLines = False; dash.sheet_properties.tabColor = NAVY; dash.sheet_view.zoomScale = 90
dash.column_dimensions['A'].width = 2
for c in range(2, 14): dash.column_dimensions[L(c)].width = 14.5
dash.column_dimensions['I'].width = 19
dash.column_dimensions['N'].width = 2
T0 = 35
for r in range(1, T0 + 29):
    for c in range(1, 15): dash.cell(r, c).fill = fill(NAVY if r <= 2 else PLANE)
dash['B1'] = 'Qarzdorlar boshqaruvi'; dash['B1'].font = F(bold=True, size=20, color='FFFFFF')
dash['B2'] = f"{STAMP} · hozir o'qiyotgan o'quvchilar"; dash['B2'].font = F(color='C9D6E8')
dash.row_dimensions[1].height, dash.row_dimensions[2].height, dash.row_dimensions[3].height = 34, 20, 44   # 3 — tugmalar
dash['B4'] = 'Tashkilotni tanlang:'; dash['B4'].font = F(bold=True, size=11); dash['B4'].alignment = Alignment(vertical='center')
dash.merge_cells('D4:F4'); dash['D4'] = 'Barchasi'
med = Side(style='medium', color='F2A600')
for c in 'DEF':
    dash[f'{c}4'].fill = fill('FFF6DC'); dash[f'{c}4'].border = Border(top=med, bottom=med, left=med if c == 'D' else None, right=med if c == 'F' else None)
dash['D4'].font = F(bold=True, size=12); dash['D4'].alignment = Alignment(horizontal='center', vertical='center')
dash['G4'] = "◄ sariq katakni bosing va ▼ dan tanlang — raqamlar o'zgaradi"; dash['G4'].font = F(size=9, color=MUTE, italic=True); dash['G4'].alignment = Alignment(vertical='center')
dash.row_dimensions[4].height = 28; dash.row_dimensions[5].height = 8
dv = DataValidation(type='list', formula1='Royxat!$C$2:$C$6', allow_blank=False, showErrorMessage=True, error="Ro'yxatdan tanlang"); dash.add_data_validation(dv); dv.add('D4')
S = 'IF($D$4="Barchasi","*",$D$4)'
H = lambda c: f'Hisob!${c}$2:${c}${N}'
KPI = [("Jami qarz, so'm", f'=SUMIFS({H("C")},{H("B")},{S})', MONEY, INK),
       ("Undirildi, so'm", f'=SUMIFS({H("C")},{H("B")},{S},{H("D")},"{PAID}")', MONEY, GREEN),
       ("Qoldi, so'm", '=B7-D7', MONEY, RED),
       ('Qarzdorlar', f'=COUNTIFS({H("B")},{S})', '#,##0" kishi"', INK),
       ("Hali qo'ng'iroq qilinmagan", f'=COUNTIFS({H("B")},{S},{H("D")},"{NEW}")', '#,##0" kishi"', INK),
       ("Va'da sanasi o'tib ketgan", f'=COUNTIFS({H("B")},{S},{H("D")},"<>{PAID}",{H("E")},">0",{H("E")},"<"&TODAY())', '#,##0" kishi"', RED)]
for k, (lab, f, nf, col) in enumerate(KPI):
    c = 2 + 2 * k
    for r in (6, 7):
        dash.merge_cells(start_row=r, start_column=c, end_row=r, end_column=c + 1)
        for cc in (c, c + 1):
            dash.cell(r, cc).fill = fill('FFFFFF')
            dash.cell(r, cc).border = Border(left=side if cc == c else None, right=side if cc > c else None, top=side if r == 6 else None, bottom=side if r == 7 else None)
    x = dash.cell(6, c, lab); x.font = F(size=9, color=MUTE); x.alignment = Alignment(horizontal='center', vertical='center')
    x = dash.cell(7, c, f); x.font = F(bold=True, size=17, color=col); x.number_format = nf; x.alignment = Alignment(horizontal='center', vertical='center')
dash.row_dimensions[6].height, dash.row_dimensions[7].height, dash.row_dimensions[8].height = 22, 36, 10


def hdr(r, c, names, spans):
    for n, sp in zip(names, spans):
        if sp > 1: dash.merge_cells(start_row=r, start_column=c, end_row=r, end_column=c + sp - 1)
        for cc in range(c, c + sp):
            dash.cell(r, cc).fill = fill('27496D'); dash.cell(r, cc).border = BOX
        x = dash.cell(r, c, n); x.font = F(bold=True, size=9, color='FFFFFF'); x.alignment = Alignment(horizontal='center', vertical='center')
        c += sp


def put(r, c, sp, v, nf='General', al=None, **fk):
    if sp > 1: dash.merge_cells(start_row=r, start_column=c, end_row=r, end_column=c + sp - 1)
    for cc in range(c, c + sp):
        dash.cell(r, cc).fill = fill('FFFFFF'); dash.cell(r, cc).border = BOX
    x = dash.cell(r, c, v); x.number_format = nf; x.font = F(**fk); x.alignment = Alignment(horizontal=al, vertical='center')


def sec(r, c, t):
    dash.cell(r, c, t).font = F(bold=True, size=12, color=NAVY); dash.row_dimensions[r].height = 22


# tashkilotlar jadvali
sec(9, 2, "Tashkilotlar bo'yicha")
hdr(10, 2, ['Tashkilot', "O'quvchi", 'Qarzdor', "Qarzdor ulushi", "Qarz, so'm", "Undirildi, so'm", "Qoldi, so'm", 'Undirish foizi'], [2, 1, 1, 1, 2, 2, 2, 1])
for k, (o, n, s, g) in enumerate(ORGS):
    r = 11 + k
    put(r, 2, 2, n, bold=True); put(r, 4, 1, d['act_by_org'][o], MONEY, 'center'); put(r, 5, 1, f'=COUNTIFS({H("B")},B{r})', MONEY, 'center'); put(r, 6, 1, f'=E{r}/D{r}', '0%', 'center')
    put(r, 7, 2, f'=SUMIFS({H("C")},{H("B")},B{r})', MONEY); put(r, 9, 2, f'=SUMIFS({H("C")},{H("B")},B{r},{H("D")},"{PAID}")', MONEY); put(r, 11, 2, f'=G{r}-I{r}', MONEY, bold=True)
    put(r, 13, 1, f'=IF(G{r}=0,0,I{r}/G{r})', '0%', 'center')
r = 15
put(r, 2, 2, 'JAMI', bold=True)
for c, sp, f, nf, al in ((4, 1, '=SUM(D11:D14)', MONEY, 'center'), (5, 1, '=SUM(E11:E14)', MONEY, 'center'), (6, 1, '=E15/D15', '0%', 'center'), (7, 2, '=SUM(G11:G14)', MONEY, None),
                         (9, 2, '=SUM(I11:I14)', MONEY, None), (11, 2, '=G15-I15', MONEY, None), (13, 1, '=IF(G15=0,0,I15/G15)', '0%', 'center')):
    put(r, c, sp, f, nf, al, bold=True)
for c in range(2, 14): dash.cell(15, c).fill = fill('FFF2CC')
G = lambda c: f"'Chiqib ketganlar'!{c}{ga}:{c}{gb}"
put(16, 2, 2, 'Chiqib ketganlar', italic=True, color=MUTE); put(16, 4, 1, None); put(16, 5, 1, f"=COUNTA({G('B')})", MONEY, 'center', color=MUTE); put(16, 6, 1, None)
put(16, 7, 2, f'=SUM({G("C")})', MONEY, color=MUTE); put(16, 9, 2, f'=SUMIFS({G("C")},{G("D")},"{PAID}")', MONEY, color=MUTE); put(16, 11, 2, '=G16-I16', MONEY, color=MUTE); put(16, 13, 1, '=IF(G16=0,0,I16/G16)', '0%', 'center', color=MUTE)
dash['B17'] = "Chiqib ketganlar «JAMI»ga qo'shilmagan: bu qarzlarni avval tekshirish kerak."; dash['B17'].font = F(size=9, italic=True, color=MUTE)

# grafik ma'lumoti (Hisob P..R)
hw['P1'], hw['Q1'], hw['R1'] = 'Tashkilot', "Qoldi", "Undirildi"
for k in range(4):
    r = 11 + k; hw.cell(2 + k, 16, f'=Dashboard!B{r}'); hw.cell(2 + k, 17, f'=Dashboard!K{r}/1000000'); hw.cell(2 + k, 18, f'=Dashboard!I{r}/1000000')
hw['P8'], hw['Q8'] = 'Holat', 'Odam'
for k, s in enumerate(STAT):
    hw.cell(9 + k, 16, s); hw.cell(9 + k, 17, f'=COUNTIFS({H("B")},IF(Dashboard!$D$4="Barchasi","*",Dashboard!$D$4),{H("D")},P{9 + k})')


def bar(title, cats, series, stacked, nf):
    ch = BarChart(); ch.type = 'bar'; ch.title = title; ch.style = 2
    ch.grouping = 'stacked' if stacked else 'clustered'; ch.overlap = 100 if stacked else 0; ch.gapWidth = 60
    for ref, color in series:
        ch.add_data(ref, titles_from_data=True); s = ch.series[-1]
        s.graphicalProperties = GraphicalProperties(solidFill=color); s.graphicalProperties.line.solidFill = 'FFFFFF'
        s.dLbls = DataLabelList(); s.dLbls.showVal = True; s.dLbls.numFmt = nf
        for a in ('showSerName', 'showCatName', 'showLegendKey', 'showPercent'): setattr(s.dLbls, a, False)
    ch.set_categories(cats); ch.x_axis.scaling.orientation = 'maxMin'; ch.y_axis.delete = True; ch.x_axis.delete = False
    ch.y_axis.majorGridlines = None; ch.y_axis.scaling.min = 0
    if stacked: ch.legend.position = 'b'
    else: ch.legend = None
    ch.width, ch.height = 17.3, 7.4
    return ch


R = lambda c, a, b: Reference(hw, min_col=c, min_row=a, max_row=b)
dash.add_chart(bar("Qarz, million so'm", R(16, 2, 5), [(R(17, 1, 5), BLUE), (R(18, 1, 5), GREEN)], True, '#,##0.0;;'), 'B19')
dash.add_chart(bar("Ish holati, kishi (tanlangan tashkilot)", R(16, 9, 13), [(R(17, 8, 13), BLUE)], False, '#,##0'), 'H19')

# ro'yxatlar
sec(T0, 2, "Eng katta 10 qarz (hali to'lamaganlar)"); sec(T0 + 13, 2, "Bugun aloqaga chiqing: va'da kuni kelgan yoki o'tib ketgan")
for t0, key in ((T0, 'F'), (T0 + 13, 'G')):
    hdr(t0 + 1, 2, ["O'quvchi", 'Tashkilot', 'Sinf / guruh', 'Telefon', "Qarz, so'm", 'Holati', "Va'da sanasi"], [2, 2, 3, 1, 1, 2, 1])
    for k in range(10):
        r = t0 + 2 + k
        lg = f'LARGE({H(key)},{k + 1})'
        idx = f'MATCH(INDEX({H("A")},MATCH({lg},{H(key)},0)),{U("L")},0)'
        g = lambda c: f'=IF({lg}=0,"",INDEX({U(c)},{idx}))'
        put(r, 2, 2, g('B'), bold=True); put(r, 4, 2, g('G')); put(r, 6, 3, g('H'), size=9)
        put(r, 9, 1, f'=IF({lg}=0,"",INDEX({U("I")},{idx})&"")', size=9); put(r, 10, 1, g('C'), MONEY, bold=True, color=RED)
        put(r, 11, 2, g('D'), size=9); put(r, 13, 1, g('E'), 'dd.mm.yyyy', 'center', size=9)
        dash.row_dimensions[r].height = 18
dash.cell(T0 + 26, 2, "Qanday ishlatiladi:  1) tugma bilan tashkilotni oching   2) qo'ng'iroq qiling   3) «Holati»ni tanlang, kerak bo'lsa sana va izoh yozing   4) bu sahifa o'zi yangilanadi").font = F(size=9, color=MUTE)
dash.page_setup.orientation, dash.page_setup.paperSize, dash.page_setup.fitToHeight = 'portrait', 9, 1
dash.sheet_properties.pageSetUpPr.fitToPage = True
dash.print_area = f'A1:N{T0 + 27}'
rw.sheet_state = hw.sheet_state = 'hidden'
wb.save(OUT)
print('holati ko\'chgan', sum(p['st'] != NEW or bool(p['sana'] or p['izoh']) for p in people), '; ro\'yxatdan chiqqan (endi qarzi yo\'q)', len(set(OLD) - {str(p['id']) for p in people}), '; yangi qarzdor', len({str(p['id']) for p in people} - set(OLD)) if OLD else '-')
print(OUT, len(act), sum(p['debt'] for p in act), len(gone), sum(p['debt'] for p in gone), 'guruhlar', len(gl), 'guruh jami', sum(v[1] for v in groups.values()))
print(Counter(f for p in act for f in p['flag'].split('; ') if f and 'Yana' not in f)); print(Counter(f for p in gone for f in p['flag'].split('; ') if f))
print('3+ telefon', sum(len(p['phones']) > 2 for p in people), 'takror guruh nomi', len(gl) - len({(o, g) for (o, _, g), _ in gl}))
