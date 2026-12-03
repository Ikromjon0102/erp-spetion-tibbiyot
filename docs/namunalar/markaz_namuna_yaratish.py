"""O'quv markaz ma'lumot to'plash namunasini yaratadi: python docs/namunalar/markaz_namuna_yaratish.py docs/namunalar/Markaz_malumot_namunasi.xlsx
Ustun tartibi kelgusidagi import buyrug'i bilan bir xil bo'lishi shart — o'zgartirsangiz importni ham moslang."""
import sys
from datetime import date, time
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.comments import Comment

OUT = sys.argv[1]
F = 'Arial'
REQ = PatternFill('solid', fgColor='FFE699')      # majburiy ustun sarlavhasi
OPT = PatternFill('solid', fgColor='D9E1F2')      # ixtiyoriy
AUTO = PatternFill('solid', fgColor='E2EFDA')     # avtomatik (formula)
EX = PatternFill('solid', fgColor='F2F2F2')       # namuna qatori
thin = Side(style='thin', color='BFBFBF')
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
BRANCHES = ['Junior', 'IELTS zone', 'Markaz', "Qo'g'ay"]
DAYS = ['Toq kunlar (Du, Chor, Ju)', 'Juft kunlar (Se, Pay, Sha)', 'Har kuni (Du–Sha)', 'Boshqa (yonidagi ustunga yozing)']

wb = Workbook()

def sheet(ws, cols, example, rows, widths):
    """cols: [(sarlavha, turi 'req'|'opt'|'auto', izoh)]"""
    for i, (title, kind, note) in enumerate(cols, 1):
        c = ws.cell(row=1, column=i, value=title)
        c.font = Font(name=F, bold=True, size=10)
        c.fill = {'req': REQ, 'opt': OPT, 'auto': AUTO}[kind]
        c.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center')
        c.border = BOX
        if note:
            c.comment = Comment(note, 'Spetion')
        ws.column_dimensions[c.column_letter].width = widths[i - 1]
    ws.row_dimensions[1].height = 42
    for i, v in enumerate(example, 1):
        c = ws.cell(row=2, column=i, value=v)
        c.font = Font(name=F, italic=True, color='7F7F7F', size=10)
        c.fill = EX
        c.border = BOX
    for r in range(3, rows + 3):
        for i in range(1, len(cols) + 1):
            c = ws.cell(row=r, column=i)
            c.font = Font(name=F, size=10)
            c.border = BOX
    ws.freeze_panes = 'B2'

def dv(ws, rng, **kw):
    d = DataValidation(allow_blank=True, showErrorMessage=True, **kw)
    ws.add_data_validation(d)
    d.add(rng)

# ------------------------------------------------------------------ Yo'riqnoma
ws = wb.active
ws.title = "Yo'riqnoma"
ws.sheet_view.showGridLines = False
ws.column_dimensions['A'].width = 3
ws.column_dimensions['B'].width = 110
lines = [
    ('h1', "O'quv markaz — ma'lumot to'plash namunasi (Spetion)"),
    ('p', "Maqsad: har bir filial o'z ustozlari, guruhlari, dars vaqtlari va o'quvchilarini to'liq yozib beradi. Biz shu faylni tizimga to'g'ridan-to'g'ri kiritamiz — shunda ustozlar jadvalini, davomatni, to'lov va cheklarni darhol to'g'ri ko'radi."),
    ('h2', "Tartib"),
    ('p', "1. «Ustozlar» varag'i — filialdagi barcha ustozlar."),
    ('p', "2. «Guruhlar» varag'i — har bir guruh: filial, nomi, fan, ustozi, dars kunlari va soati, oylik narxi. Ustoz ro'yxatdan tanlanadi (avval 1-qadamni to'ldiring)."),
    ('p', "3. «O'quvchilar» varag'i — har bir o'quvchi bir qatorda. Guruh ro'yxatdan tanlanadi (avval 2-qadamni to'ldiring)."),
    ('p', "4. To'ldirilgan faylni qaytaring. Biz tekshirib, savollar bo'lsa qaytaramiz, keyin kiritamiz."),
    ('h2', "Ranglar"),
    ('req', "Sariq sarlavha — majburiy ustun (bo'sh qolmasin)."),
    ('opt', "Ko'k sarlavha — ixtiyoriy (bilsangiz yozing)."),
    ('auto', "Yashil sarlavha — avtomatik hisoblanadi, yozmang."),
    ('ex', "Kulrang 2-qator — NAMUNA. Unga tegmang, o'z ma'lumotingizni 3-qatordan boshlab yozing."),
    ('h2', "Qoidalar"),
    ('p', "• Varaq va ustun nomlarini o'zgartirmang, ustun qo'shmang/o'chirmang (kerakli gapni «Izoh» ustuniga yozing)."),
    ('p', "• Ism-familiya lotin yozuvida: Familiya alohida, Ism alohida (masalan: Valiyev | Aziz)."),
    ('p', "• Telefon: 9 ta raqam, masalan 90 123 45 67 (yoki +998 90 123 45 67). Ota-ona shu raqam bilan ilovaga kiradi."),
    ('p', "• Sana: kun.oy.yil, masalan 01.12.2026. Vaqt: soat:daqiqa, masalan 14:00."),
    ('p', "• Guruh nomi filial ichida takrorlanmasin (bir xil bo'lsa «Tekshiruv» ustunida ogohlantirish chiqadi)."),
    ('p', "• Bir o'quvchi ikki guruhda o'qisa (masalan ingliz tili + matematika) — bitta qator: asosiy guruh + «Qo'shimcha guruh». Ikki marta yozmang."),
    ('p', "• Aka-uka / opa-singil — har biri alohida qator, ota-ona telefoni bir xil bo'lishi mumkin (bitta ilovada ikkalasini ko'radi)."),
    ('p', "• Chegirma — foizda (masalan 50). Sababini yozing (aka-uka, a'lochi, xodim farzandi va h.k.)."),
    ('p', "• Markazdan chiqib ketgan o'quvchilarni yozmang."),
    ('h2', "Savol bo'lsa"),
    ('p', "Shu faylni bergan mas'ulga murojaat qiling."),
]
r = 2
for kind, text in lines:
    c = ws.cell(row=r, column=2, value=text)
    c.alignment = Alignment(wrap_text=True, vertical='top')
    if kind == 'h1':
        c.font = Font(name=F, bold=True, size=15); ws.row_dimensions[r].height = 26
    elif kind == 'h2':
        c.font = Font(name=F, bold=True, size=12); r += 0
    else:
        c.font = Font(name=F, size=10.5)
        if kind in ('req', 'opt', 'auto', 'ex'):
            c.fill = {'req': REQ, 'opt': OPT, 'auto': AUTO, 'ex': EX}[kind]
        if len(text) > 110:
            ws.row_dimensions[r].height = 28
    if kind == 'h2':
        ws.row_dimensions[r].height = 22
    r += 1

# ------------------------------------------------------------------ Ro'yxatlar (yashirin)
L = wb.create_sheet('Royxatlar')
L['A1'], L['B1'] = 'Filiallar', 'Dars kunlari'
for i, b in enumerate(BRANCHES, 2):
    L.cell(row=i, column=1, value=b)
for i, d in enumerate(DAYS, 2):
    L.cell(row=i, column=2, value=d)
L.sheet_state = 'hidden'
wb.defined_names['Filiallar'] = DefinedName('Filiallar', attr_text=f'Royxatlar!$A$2:$A${len(BRANCHES) + 1}')
wb.defined_names['DarsKunlari'] = DefinedName('DarsKunlari', attr_text=f'Royxatlar!$B$2:$B${len(DAYS) + 1}')

# ------------------------------------------------------------------ Ustozlar
NT = 150
U = wb.create_sheet('Ustozlar')
sheet(U, [
    ('№', 'opt', ''),
    ('Familiya', 'req', ''),
    ('Ism', 'req', ''),
    ('Telefon', 'req', "Ustoz shu raqam bilan tizimga kiradi. 9 raqam: 90 123 45 67"),
    ('Filial', 'req', "Ro'yxatdan tanlang. Ikki filialda ishlasa — asosiysini tanlang, ikkinchisini Izohga yozing"),
    ('Fan(lar)i', 'req', 'Masalan: IELTS, General English'),
    ('Izoh', 'opt', ''),
    ('Ro\'yxatdagi ismi', 'auto', "Guruhlar varag'ida ustoz tanlash uchun — avtomatik"),
], ['Namuna', 'Karimov', 'Jasur', '90 123 45 67', 'IELTS zone', 'IELTS', '', '=IF(B2="","",TRIM(B2&" "&C2))'],
   NT, [8, 18, 16, 16, 14, 24, 28, 24])
for rr in range(3, NT + 3):
    U.cell(row=rr, column=8, value=f'=IF(B{rr}="","",TRIM(B{rr}&" "&C{rr}))').fill = PatternFill('solid', fgColor='F7FBF4')
    U.cell(row=rr, column=4).number_format = '@'
U['D2'].number_format = '@'
dv(U, f'E2:E{NT + 2}', type='list', formula1='=Filiallar', error="Filialni ro'yxatdan tanlang")
wb.defined_names['UstozIsmlari'] = DefinedName('UstozIsmlari', attr_text=f'Ustozlar!$H$3:$H${NT + 2}')

# ------------------------------------------------------------------ Guruhlar
NG = 300
G = wb.create_sheet('Guruhlar')
sheet(G, [
    ('№', 'opt', ''),
    ('Filial', 'req', "Ro'yxatdan tanlang"),
    ('Guruh nomi', 'req', "Filial ichida takrorlanmasin. Masalan: IELTS 4-6 M"),
    ('Fan / kurs', 'req', 'Masalan: IELTS, General English, SAT, Matematika'),
    ('Ustoz', 'req', "«Ustozlar» varag'idan tanlang (ro'yxatda bo'lmasa — avval u yerga qo'shing)"),
    ('2-ustoz (bo\'lsa)', 'opt', "Guruhda ikkinchi ustoz ham dars bersa"),
    ('Dars kunlari', 'req', "Ro'yxatdan tanlang"),
    ('Boshqa kunlar', 'opt', "Faqat «Boshqa» tanlansa: masalan Du, Se, Pay"),
    ('Boshlanishi', 'req', 'Soat:daqiqa, masalan 14:00'),
    ('Tugashi', 'req', 'Soat:daqiqa, masalan 15:30'),
    ('Xona', 'opt', ''),
    ("Oylik narx (so'm)", 'req', "Shu guruhning bir oylik to'lovi, chegirmasiz. Masalan 495000"),
    ('Izoh', 'opt', ''),
    ("O'quvchilar soni", 'auto', "«O'quvchilar» varag'idan avtomatik sanaladi (asosiy + qo'shimcha guruh)"),
    ('Tekshiruv', 'auto', 'Xato bo\'lsa shu yerda yoziladi'),
], ['Namuna', 'IELTS zone', 'IELTS 4-6 M', 'IELTS', 'Karimov Jasur', '', DAYS[0], '', time(14, 0), time(15, 30), '12-xona', 495000, '', None, None],
   NG, [8, 14, 22, 18, 22, 18, 26, 16, 12, 12, 10, 16, 24, 14, 30])

def chk(rr):
    return (f'=IF(C{rr}="","",IF(COUNTIFS($B$3:$B${NG + 2},B{rr},$C$3:$C${NG + 2},C{rr})>1,"Nom shu filialda takrorlangan",'
            f'IF(OR(B{rr}="",D{rr}="",E{rr}="",G{rr}="",I{rr}="",J{rr}="",L{rr}=""),"Majburiy ustun to\'ldirilmagan",'
            f'IF(AND(LEFT(G{rr},6)="Boshqa",H{rr}=""),"Boshqa kunlarni yozing",IF(AND(I{rr}<>"",J{rr}<>"",J{rr}<=I{rr}),"Tugash vaqti boshlanishdan keyin bo\'lsin","")))))')

for rr in range(2, NG + 3):
    G.cell(row=rr, column=9).number_format = 'hh:mm'
    G.cell(row=rr, column=10).number_format = 'hh:mm'
    G.cell(row=rr, column=12).number_format = '#,##0'
    if rr >= 3:
        G.cell(row=rr, column=14, value=f"=IF(C{rr}=\"\",\"\",COUNTIF('O''quvchilar'!$E$3:$E$3002,C{rr})+COUNTIF('O''quvchilar'!$F$3:$F$3002,C{rr}))").fill = PatternFill('solid', fgColor='F7FBF4')
        c = G.cell(row=rr, column=15, value=chk(rr))
        c.fill = PatternFill('solid', fgColor='F7FBF4'); c.font = Font(name=F, size=10, color='C00000', bold=True)
G['N2'], G['O2'] = '(avtomatik)', ''
dv(G, f'B2:B{NG + 2}', type='list', formula1='=Filiallar', error="Filialni ro'yxatdan tanlang")
dv(G, f'E2:F{NG + 2}', type='list', formula1='=UstozIsmlari', error="Ustozni «Ustozlar» varag'idan tanlang")
dv(G, f'G2:G{NG + 2}', type='list', formula1='=DarsKunlari', error="Kunlarni ro'yxatdan tanlang")
dv(G, f'I2:J{NG + 2}', type='time', operator='between', formula1='0.25', formula2='0.9375', error="Vaqt 06:00–22:30 oralig'ida, masalan 14:00")
dv(G, f'L2:L{NG + 2}', type='whole', operator='between', formula1='0', formula2='10000000', error="Narx — so'mda butun son, masalan 495000")
wb.defined_names['GuruhNomlari'] = DefinedName('GuruhNomlari', attr_text=f'Guruhlar!$C$3:$C${NG + 2}')

# ------------------------------------------------------------------ O'quvchilar
NS = 3000
S = wb.create_sheet("O'quvchilar")
sheet(S, [
    ('№', 'opt', ''),
    ('Familiya', 'req', ''),
    ('Ism', 'req', ''),
    ("Tug'ilgan sana", 'opt', 'kun.oy.yil, masalan 15.03.2012'),
    ('Guruh', 'req', "«Guruhlar» varag'idan tanlang"),
    ("Qo'shimcha guruh", 'opt', "Ikkinchi guruhda ham o'qisa (masalan matematika). Alohida qator ochmang"),
    ('Ota-ona (F.I.)', 'opt', 'Masalan: Valiyev Akmal (otasi)'),
    ('Ota-ona telefoni', 'req', "Ota-ona shu raqam bilan ilovaga kiradi. 9 raqam: 90 123 45 67"),
    ('2-telefon', 'opt', 'Ikkinchi ota-ona yoki qo\'shimcha raqam'),
    ("O'qishni boshlagan sana", 'req', "Markazga kelgan kun (to'lov shu kundan hisoblanadi). kun.oy.yil"),
    ('Chegirma (%)', 'opt', 'Masalan 50. Chegirma bo\'lmasa bo\'sh qoldiring'),
    ('Chegirma sababi', 'opt', "Aka-uka, a'lochi, xodim farzandi va h.k."),
    ('Izoh', 'opt', ''),
    ('Tekshiruv', 'auto', 'Xato bo\'lsa shu yerda yoziladi'),
], ['Namuna', 'Valiyev', 'Aziz', date(2012, 3, 15), 'IELTS 4-6 M', '', 'Valiyev Akmal (otasi)', '90 123 45 67', '', date(2026, 9, 1), 50, "Aka-uka (ikkinchi farzand)", '', None],
   NS, [8, 18, 16, 14, 22, 20, 24, 17, 16, 15, 11, 24, 24, 30])

def schk(rr):
    return (f'=IF(AND(B{rr}="",C{rr}=""),"",IF(OR(B{rr}="",C{rr}="",E{rr}="",H{rr}="",J{rr}=""),"Majburiy ustun to\'ldirilmagan",'
            f'IF(COUNTIF(GuruhNomlari,E{rr})=0,"Guruh «Guruhlar» varag\'ida yo\'q",'
            f'IF(AND(F{rr}<>"",COUNTIF(GuruhNomlari,F{rr})=0),"Qo\'shimcha guruh topilmadi",'
            f'IF(COUNTIFS($B$3:$B${NS + 2},B{rr},$C$3:$C${NS + 2},C{rr},$H$3:$H${NS + 2},H{rr})>1,"Ikki marta yozilgan bo\'lishi mumkin","")))))')

for rr in range(2, NS + 3):
    S.cell(row=rr, column=4).number_format = 'dd.mm.yyyy'
    S.cell(row=rr, column=10).number_format = 'dd.mm.yyyy'
    S.cell(row=rr, column=8).number_format = '@'
    S.cell(row=rr, column=9).number_format = '@'
    if rr >= 3:
        c = S.cell(row=rr, column=14, value=schk(rr))
        c.fill = PatternFill('solid', fgColor='F7FBF4'); c.font = Font(name=F, size=10, color='C00000', bold=True)
dv(S, f'E2:F{NS + 2}', type='list', formula1='=GuruhNomlari', error="Guruhni «Guruhlar» varag'idan tanlang")
dv(S, f'D2:D{NS + 2}', type='date', operator='between', formula1='DATE(1990,1,1)', formula2='DATE(2026,12,31)', error="Sana: kun.oy.yil, masalan 15.03.2012")
dv(S, f'J2:J{NS + 2}', type='date', operator='between', formula1='DATE(2015,1,1)', formula2='DATE(2027,12,31)', error="Sana: kun.oy.yil, masalan 01.12.2026")
dv(S, f'K2:K{NS + 2}', type='whole', operator='between', formula1='0', formula2='100', error="Chegirma 0 dan 100 gacha butun son (foiz)")

# Varaqlar tartibi
wb.move_sheet('Royxatlar', offset=10)
wb.active = 0
wb.save(OUT)
print('saved', OUT)
