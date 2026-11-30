"""O'quv markaz ma'lumotlarini kiritish (datalar/o'quv markaz, 2026-11-30): xodimlar, guruhlar, o'quvchilar, ota-onalar.

Fayllar 15 xil ko'rinishda (har ustoz o'zicha yuritgan). Har varaq/jadval «blok»larga bo'linadi: sarlavha qatori(lar)i
(«Beginner 2-4 Monday», «IELTS 3-5 M») + ustun nomlari + o'quvchi qatorlari. Qaysi fayl qaysi filial, ustoz va fanga
tegishli — `SPEC` da (fayl nomidan yoki ichidagi yozuvdan aniqlangan). Guruh nomi sarlavhadan: «Daraja vaqt kunlar (ustoz)».

Qoidalar:
- «(out)», «kemadi», «topshirdi», «...ga o'tdi», «muzlatilgan» belgili qatorlar kiritilmaydi (hisobotda).
- Telefon: ota-ona raqami birinchi (bo'lmasa — o'quvchining o'zi), 9 yoki 12 xonali; noto'g'rilari hisobotda.
- Bir bola bir nechta guruhda (ism + telefon bir xil) — bitta o'quvchi, qo'shimcha guruh (Enrollment).
- Ustozlar telefon bo'yicha mavjud hisobga (maktabda ham ishlasa) qo'shiladi; yangi hisob — birinchi parol oxirgi 4 raqam.
- Narx: daraja bo'yicha (founder, 2026-11-30); SAT — hali belgilanmagan (umumiy narx), hisobotda.
"""
import datetime
import re
import zipfile
from collections import defaultdict
from pathlib import Path

import openpyxl

from accounts.student_import import clean_text

# ------------------------------------------------------------------ fayllar xaritasi

M, J, I, Q = 'Markaz', 'Junior', 'IELTS zone', "Qo'g'ay"
ENG, MATH, ONA, SAT = 'Ingliz tili', 'Matematika', 'Ona tili', 'SAT'

# fayl -> (filial, ustoz [xodimlar ro'yxatidagi ismi], fan, qo'shimcha)
SPEC = {
    '01 Markaz/ABSENCE 5.xlsx': (M, None, ENG, {'first_block': True, 'sheet_titles': {
        'MONDAY 2-4 ELEMENTARY': 'Elementary 2-4 M', 'TUESDAY 2-4 ELEMENTARY': 'Elementary 2-4 T', 'TUESDAY 4-6 ADVANCED': 'Advanced 4-6 T'}}),
    '01 Markaz/Beginner_2-4_M_oquvchilar_yakuniy_v2.xlsx': (M, 'Durdona Mamatxonova', ENG, {}),
    '01 Markaz/Bilolhuja Student List.xlsx': (M, 'Biloldinxoja Abdullayev', ENG, {}),
    "01 Markaz/O'quvchilar.davron.14-15.30.xlsx": (M, 'Davron Sodiqjanov', ENG, {'title': 'Elementary 14-15:30'}),
    '01 Markaz/Teacher_Munisa_Student_Groups_Formatted.xlsx': (M, 'Raxmonjanova Munisa', ENG, {'skip_sheets': {'Overview'}}),
    '01 Markaz/Umidjon.xlsx': (M, 'Umidjon Muxtorjonov', ENG, {}),
    '01 Markaz/barcha_beginner_guruhlar.xlsx': (M, 'Durdona Mamatxonova', ENG, {}),
    '01 Markaz/elementary.xlsx': (M, None, ENG, {'title': 'Elementary'}),
    '01 Markaz/intermediate M2-4.xlsx': (M, None, ENG, {'title': 'Intermediate 2-4 M'}),
    '01 Markaz/intermediate m4-6.xlsx': (M, None, ENG, {'title': 'Intermediate 4-6 M'}),
    '01 Markaz/pre intermediate t2-4.xlsx': (M, None, ENG, {'title': 'Pre-intermediate 2-4 T'}),
    '01 Markaz/pre-intermediate t4-6.xlsx': (M, None, ENG, {'title': 'Pre-intermediate 4-6 T'}),
    '01 Markaz/royhat speshion markaz.xlsx': (M, None, ENG, {'title_prefix': 'Guruh'}),     # ustozi va darajasi yozilmagan
    '03 IELTS zone/Asila 2-4 M (2).xlsx': (I, 'Jorayeva Asila', ENG, {}),
    '03 IELTS zone/Asila 2-4 T.xlsx': (I, 'Jorayeva Asila', ENG, {'title': 'IELTS 2-4 T'}),
    '03 IELTS zone/Asila 4-6 M.xlsx': (I, 'Jorayeva Asila', ENG, {}),
    '03 IELTS zone/Asila 4-6 T.xlsx': (I, 'Jorayeva Asila', ENG, {'title': 'IELTS 4-6 T'}),
    '03 IELTS zone/Azizbek 2-4 M.xlsx': (I, 'Yunusboyev Azizbek', ENG, {}),
    '03 IELTS zone/Azizbek 2-4 T.xlsx': (I, 'Yunusboyev Azizbek', ENG, {}),
    '03 IELTS zone/Azizbek 4-6 M.xlsx': (I, 'Yunusboyev Azizbek', ENG, {}),
    '03 IELTS zone/Bilolhuja Student List.xlsx': (I, "Abdullayev Biloldinxo'ja", ENG, {}),
    '03 IELTS zone/Gulyora 3-5 mondays.xlsx': (I, 'Gulyora Ergashbayeva', ENG, {}),
    '03 IELTS zone/Muhtasar 2-4 M.xlsx': (I, 'Muhtasar Abdugaffarova', ENG, {'title': 'IELTS 2-4 M'}),
    '03 IELTS zone/SAT DCHJ 13-15.xlsx': (I, 'Bexruz Abdullajanov', SAT, {'sheet_titles': {
        'sat': 'SAT 13-15 M', '15-17': 'SAT 15-17 M', '17-19': 'SAT 17-19 M',
        '13-15 spsh': 'SAT 13-15 T', '15-17 spsh': 'SAT 15-17 T', '17-19spsh': 'SAT 17-19 T'}}),
    '03 IELTS zone/Samandar 1-3 M.xlsx': (I, 'Abdullayev Samandar', ENG, {}),
    '03 IELTS zone/samandar 1-3 T.xlsx': (I, 'Abdullayev Samandar', ENG, {}),
    '03 IELTS zone/Samandar 10-12 M.xlsx': (I, 'Abdullayev Samandar', ENG, {'title': 'IELTS 10-12 M'}),
    '03 IELTS zone/samandar 10-12 T.xlsx': (I, 'Abdullayev Samandar', ENG, {}),
    '03 IELTS zone/Samandar 3-5 M.xlsx': (I, 'Abdullayev Samandar', ENG, {}),
    '03 IELTS zone/Samandar 3-5 T.xlsx': (Q, 'Abdullayev Samandar', ENG, {'title': 'IELTS 3-5 T'}),
    '03 IELTS zone/Sardor 4-6 M.xlsx': (I, 'Xakimjanov Sardorbek', ENG, {'title': 'IELTS Standart 4-6 M'}),
    '03 IELTS zone/Sardor 4-6 T.xlsx': (I, 'Xakimjanov Sardorbek', SAT, {'title': 'SAT 3-5 T'}),
    '03 IELTS zone/Shohjohon 1-3 M.xlsx': (I, 'Shohjahon Sharifjanov', ENG, {}),
    '03 IELTS zone/shohjohon 1-3.xlsx T.xlsx': (I, 'Shohjahon Sharifjanov', ENG, {}),
    '03 IELTS zone/Shohjohon 3-5 T.xlsx TT.xlsx': (I, 'Shohjahon Sharifjanov', ENG, {'title': 'IELTS Standart 3-5 T'}),
    '03 IELTS zone/Shohjohon 3-5.xlsx': (I, 'Shohjahon Sharifjanov', ENG, {'title': 'IELTS 3-5 M'}),
    "04 Qo'g'ay/1.Sarvinoz ona tili.docx": (Q, 'Sarvinoz Yolchiyeva', ONA, {'title': 'Ona tili'}),
    "04 Qo'g'ay/2.Shaxnoza ona tili1.xlsx": (Q, "Soxibabonu Turg`unova", ONA, {'title': 'Ona tili'}),
    "04 Qo'g'ay/3.Shaxnoza matem.docx": (Q, 'Shahnoza Tursunova', MATH, {'title_prefix': 'Matematika'}),
    "04 Qo'g'ay/4. Ibroxim.xlsx": (Q, 'MuhammadIbrohim Ibragimov', ENG, {'from_sheet': True}),
    "04 Qo'g'ay/5. Abror .docx": (Q, 'Abduxalil Abdujabborov', ENG, {}),
    "04 Qo'g'ay/6.Shoxrux.docx": (Q, 'Shoxruxbek Xoshimjanov', ENG, {'title': 'Beginner 8-10 M'}),
}
# Takror fayllar (boshqasi ichida bor): barcha_beginner_guruhlar ichida; IELTS'dagi Bilolhuja bilan bir xil
SKIP_FILES = {'01 Markaz/beginner_1-3_T.xlsx', '01 Markaz/beginner_3-5_T.xlsx', "03 IELTS zone/Bilolidxo'ja students.xlsx"}
JUNIOR_FILE = "02 Junior/jami o'quvchilar.xlsx"
STAFF_FILES = {'01 Markaz/01 Hodimlar.xlsx': M, '02 Junior/01 Hodimlar.xlsx': J, '03 IELTS zone/01 Hodimlar.xlsx': I,
               "04 Qo'g'ay/01 hodimlar.xlsx": Q}

# Narxlar (founder, 2026-11-30). SAT — hali yo'q (None: tashkilotning umumiy narxi, hisobotda ko'rsatiladi)
PRICES = [('ielts max', 545_000), ('ielts', 495_000), ('cefr', 495_000), ('upper', 345_000), ('advanced', 395_000), ('sat', None)]
DEFAULT_PRICE = 295_000

LEFT = re.compile(r"\(\s*out|\bout\b|kemay|kelmay|kemadi|topshirdi|o'?tdi\b|otkan|ketgan|ketdi|muzlat", re.I)
NAME_HDR = re.compile(r"name|ism|f\.?\s*i\.?\s*o|f\.?\s*sh|o.?quvchi|student", re.I)
PARENT_HDR = re.compile(r'parent|ota|ona|father|mother', re.I)
PHONE_HDR = re.compile(r'phone|phopne|raqam|nomer|number|telefon|telfon', re.I)
PERSONAL_HDR = re.compile(r'personal|shaxsiy', re.I)
TITLE_HINT = re.compile(r"beginn|beginer|element|intermed|advanc|ielts|cefr|\bsat\b|junior|kids|logist|ona tili|matem|"
                        r"\d{1,2}\s*[-:'’–]\s*\d{1,2}|monday|tues|tueday|dushanba|seshanba|teacher|o.qituvchi|active|students|guruh|"
                        r"informations|^\s*[MT]\s*$", re.I)
SURNAME = re.compile(r"(ov|ova|ev|eva|yev|yeva|iy|aya|skaya|ovna|janov|janova|jonov|jonova)$", re.I)


# ------------------------------------------------------------------ yordamchilar

def phones_in(value):
    """Katakdagi telefon raqamlar: 9 xonali yoki 998 bilan 12 xonali. Qaytaradi: (yaroqlilar, yaroqsizlar)."""
    if value is None or isinstance(value, (datetime.date, datetime.datetime)):
        return [], []
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value)
    good, bad = [], []
    for chunk in re.findall(r'\+?\(?\+?\)?\d[\d\s\-()]{6,}\d', text):
        digits = re.sub(r'\D', '', chunk)
        if len(digits) == 9:
            digits = '998' + digits
        if len(digits) == 12 and digits.startswith('998'):
            good.append(digits)
        elif len(digits) >= 7:
            bad.append(chunk.strip())
    return good, bad


def fmt_phone(d):
    return f'+{d[:3]} {d[3:5]} {d[5:8]}-{d[8:10]}-{d[10:]}'


def person(raw):
    """Ismni tozalaydi va «Familiya Ism» tartibiga keltiradi. Qaytaradi (familiya, ism) yoki None."""
    text = str(raw or '')
    text = re.sub(r'\(.*?\)|\(.*$|®️|®|\(\+\)|\+?\d[\d\s.\-:/,]*', ' ', text)
    text = re.sub(r'\b(teacher|p)\b', ' ', text, flags=re.I)
    text = clean_text(text).replace('`', "'").strip(" .,-")
    words = [w for w in re.split(r'\s+', text) if re.search(r'[^\W\d_]', w)]
    if not words:
        return None
    words = [w.capitalize() if (w.islower() or w.isupper()) else w for w in words]
    words = [w[0].upper() + w[1:] for w in words]
    if len(words) >= 2 and not SURNAME.search(words[0]) and SURNAME.search(words[-1]):
        words = [words[-1]] + words[:-1]               # «Madina Kamoldinova» -> «Kamoldinova Madina»
    return words[0], ' '.join(words[1:])


def key_of(last, first):
    return ' '.join(sorted(re.sub(r"[^a-z ]", '', f'{last} {first}'.lower().replace("'", '')).split()))


def level_price(title):
    t = title.lower()
    for word, price in PRICES:
        if word in t:
            return price
    return DEFAULT_PRICE


def group_name(title, teacher):
    """«IELTS 2-4 M (Asila)»: sarlavhadan daraja/vaqt/kun, oxirida ustozning ismi (bir xil nomli guruhlar ajralsin)."""
    t = clean_text(title.replace('|', ' '))
    t = re.sub(r'dushanba,?\s*chorshanba,?\s*juma', 'M', t, flags=re.I)
    t = re.sub(r'seshanba,?\s*payshanba,?\s*shanba', 'T', t, flags=re.I)
    t = re.sub(r'\b(mondays?|dushanba)\b', 'M', t, flags=re.I)
    t = re.sub(r'\b(tuesday|tueday|seshanba)\b', 'T', t, flags=re.I)
    t = re.sub(r"\b(active students|o'qituvchi|june|july|new|yangi|evro|qo'g'ay)\b", ' ', t, flags=re.I)
    t = re.sub(r'\((\d{1,2}-\d{1,2})\)', r'\1', t)       # «Elementary (3-5) M» -> «Elementary 3-5 M»
    t = re.sub(r'\bbeginer\b', 'Beginner', t, flags=re.I)
    t = re.sub(r'(\d{1,2}):00\s*[-–]\s*(\d{1,2}):00', r'\1-\2', t)
    t = re.sub(r"(\d{1,2})'(\d{1,2})", r'\1-\2', t)
    t = re.sub(r'^\d+\s+', '', t)                      # «01 IELTS» -> «IELTS»
    t = re.sub(r'\s+', ' ', t).strip(' |-')
    words = t.split(' ')
    t = ' '.join(w.title() if len(w) > 3 and w.isupper() and w not in ('IELTS', 'CEFR') else w for w in words)
    m = re.match(r'^([MT])\s+(.*)$', t)                  # «M Intermediate 4-6» -> «Intermediate 4-6 M»
    if m:
        t = f'{m.group(2)} {m.group(1)}'
    cm = re.search(r'\((CEFR|IELTS)\)', t, re.I)
    if cm:                                              # «2-4 (CEFR) T» -> «CEFR 2-4 T»
        t = f"{cm.group(1).upper()} {re.sub(r'\s*\((CEFR|IELTS)\)', '', t, flags=re.I)}".strip()
    who = ''
    if teacher:
        parts = teacher.split()
        who = next((p for p in parts if not SURNAME.search(p)), parts[0])
    name = f'{t} ({who})' if who else t
    return name[:50]


# ------------------------------------------------------------------ o'qish

class Block:
    def __init__(self, source, title):
        self.source, self.title, self.header, self.rows = source, title, [], []


def _cells(row):
    return ['' if v is None else v for v in row]


def _is_header(cells):
    texts = [str(c) for c in cells if c not in ('', None)]
    if len(texts) < 2:
        return False
    return any(NAME_HDR.search(t) and len(t) < 40 for t in texts) and not any(phones_in(c)[0] for c in cells)


def _row_kind(cells, in_table=False):
    texts = [str(c).strip() for c in cells if str(c).strip()]
    if not texts:
        return 'empty'
    if _is_header(cells):
        return 'header'
    has_phone = any(phones_in(c)[0] or phones_in(c)[1] for c in cells)
    has_index = any(isinstance(c, (int, float)) or re.fullmatch(r'\d{1,3}\.?', str(c).strip() or 'x') is not None for c in cells[:2])
    named = [t for t in texts if re.search(r'[^\W\d_]{2,}', t) and person(t)]
    if (has_phone or has_index) and named:
        return 'data'
    if in_table and named and not TITLE_HINT.search(' '.join(texts)):
        return 'data'                                      # jadval ichida telefonsiz o'quvchi qatori
    return 'title'


def best_title(titles):
    """Sarlavha qatorlaridan guruhni bildiradigani (daraja/vaqt/kun bor) — jadvalga eng yaqini."""
    good = [t for t in titles if re.search(r"beginn|beginer|element|intermed|advanc|ielts|cefr|\bsat\b|junior|kids|logist|matem|ona tili|"
                                           r"\d{1,2}\s*[-:'’–]\s*\d{1,2}|monday|tues|tueday|dushanba|seshanba", t, re.I)]
    return (good or titles or [''])[-1]


def blocks_from_rows(source, rows, base_title=''):
    out, cur, titles = [], None, []
    for raw in rows:
        cells = _cells(raw)
        kind = _row_kind(cells, in_table=cur is not None and bool(cur.header))
        if kind == 'empty':
            continue
        if kind == 'title':
            if cur is not None and cur.rows:
                out.append(cur)
                cur = None
            titles.append(' '.join(str(c).strip() for c in cells if str(c).strip()))
            continue
        if cur is None:
            cur = Block(source, best_title(titles) if titles else base_title)
            titles = []
        if kind == 'header':
            if cur.rows:                                   # yangi jadval sarlavhasiz boshlandi
                out.append(cur)
                cur = Block(source, best_title(titles) if titles else base_title)
            elif titles:
                cur.title = best_title(titles)
            titles = []
            cur.header = [str(c).strip() for c in cells]
            continue
        if not cur.header and titles:
            cur.title = best_title(titles)
        cur.rows.append(cells)
    if cur is not None and cur.rows:
        out.append(cur)
    return out


def read_xlsx(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        yield ws.title, blocks_from_rows(f'{path.name} / {ws.title}', rows, ws.title)


def read_docx(path):
    xml = zipfile.ZipFile(path).read('word/document.xml').decode('utf-8')
    body = re.search(r'<w:body>(.*)</w:body>', xml, re.S).group(1)

    def text(x):
        return ''.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>', x)).strip()
    rows = []
    for m in re.finditer(r'<w:tbl>.*?</w:tbl>|<w:p[ >].*?</w:p>', body, re.S):
        chunk = m.group(0)
        if chunk.startswith('<w:tbl>'):
            for r in re.findall(r'<w:tr[ >].*?</w:tr>', chunk, re.S):
                rows.append([text(c) for c in re.findall(r'<w:tc>.*?</w:tc>', r, re.S)])
        else:
            t = text(chunk)
            if t and not t.lower().startswith('jami'):
                rows.append([t])
    yield '', blocks_from_rows(path.name, rows, '')


# ------------------------------------------------------------------ qatordan o'quvchi

def parse_row(block, cells):
    """-> dict(last, first, phones, parent_name, bad_phones, left, raw) yoki None (ism yo'q)."""
    hdr = block.header + [''] * max(0, len(cells) - len(block.header))
    name_col = next((i for i, h in enumerate(hdr) if NAME_HDR.search(h) and not PARENT_HDR.search(h)
                     and not re.search(r'teacher', h, re.I)), None)
    if name_col is None or name_col >= len(cells) or not str(cells[name_col]).strip():
        name_col = next((i for i, c in enumerate(cells) if not isinstance(c, (int, float)) and re.search(r'[^\W\d_]{2,}', str(c))
                         and not re.fullmatch(r'\d{1,3}\.?', str(c).strip())), None)
    if name_col is None:
        return None
    raw_name = cells[name_col]
    name = person(raw_name)
    if not name:
        return None
    parent, personal, bad, parent_name = [], [], [], ''
    after_parent = False
    for i, c in enumerate(cells):
        h = hdr[i] if i < len(hdr) else ''
        good, wrong = phones_in(c)
        bad += wrong
        if i == name_col:
            personal += good
            continue
        is_parent = bool(PARENT_HDR.search(h)) or (after_parent and bool(PHONE_HDR.search(h)))
        if PARENT_HDR.search(h):
            after_parent = True
        if good:
            (personal if PERSONAL_HDR.search(h) or (not is_parent and PHONE_HDR.search(h) and not PARENT_HDR.search(h)
                                                     and block_has_parent_phone(hdr)) else parent).extend(good)
        elif is_parent and not PHONE_HDR.search(h) and str(c).strip() and str(c).strip().lower() not in ('ona', 'ota', 'no'):
            parent_name = clean_text(re.sub(r'(?i)^on\w*\s*:|^ota\w*\s*:', '', str(c))).strip()
        elif str(c).strip().lower().startswith(('onasi', 'otasi', 'onmasi')):
            parent_name = clean_text(str(c).split(':', 1)[-1])
    phones = list(dict.fromkeys(parent or personal))[:2]
    row_text = ' '.join(str(c) for c in cells)
    return {'last': name[0], 'first': name[1], 'phones': phones, 'parent_name': parent_name[:60], 'bad': bad,
            'left': bool(LEFT.search(row_text)), 'raw': clean_text(row_text)[:120]}


def block_has_parent_phone(hdr):
    """Ota-ona telefoni alohida ustunda bormi (unda «Phone number» — o'quvchining o'zi)."""
    seen_parent = False
    for h in hdr:
        if PARENT_HDR.search(h):
            seen_parent = True
            if PHONE_HDR.search(h):
                return True
        elif seen_parent and PHONE_HDR.search(h):
            return True
    return False


# ------------------------------------------------------------------ butun papka

def collect(root):
    """-> (guruhlar ro'yxati, ogohlantirishlar). Guruh: dict(branch, name, teacher, subject, price, source, students[])."""
    root = Path(root)
    groups, notes, by_name = [], defaultdict(list), {}
    for rel, (branch, teacher, subject, opt) in SPEC.items():
        path = root / rel
        if not path.exists():
            notes['fayl topilmadi'].append(rel)
            continue
        reader = read_docx if path.suffix == '.docx' else read_xlsx
        for sheet, blocks in reader(path):
            if sheet in opt.get('skip_sheets', ()):
                continue
            if opt.get('first_block'):
                blocks = blocks[:1]
            for n, b in enumerate(blocks, 1):
                if opt.get('sheet_titles'):
                    title = opt['sheet_titles'].get(sheet, sheet)
                elif opt.get('from_sheet'):
                    title = sheet
                elif opt.get('title_prefix'):
                    title = f"{opt['title_prefix']} {b.title}"
                elif opt.get('title'):
                    title = opt['title']                   # fayl — bitta guruh
                else:
                    title = b.title or sheet or path.stem
                name = group_name(title, teacher)
                g = by_name.get((branch, name.lower()))
                if g is None:                              # bir xil nom (filial ichida) — bitta guruh
                    g = {'branch': branch, 'teacher': teacher, 'subject': subject, 'title': title, 'name': name, 'source': [],
                         'students': [], 'price': level_price(title if subject != SAT else 'sat')}
                    by_name[(branch, name.lower())] = g
                    groups.append(g)
                g['source'].append(f'{rel} [{sheet or "-"}] #{n}')
                for cells in b.rows:
                    r = parse_row(b, cells)
                    if r:
                        g['students'].append(r)
    groups += collect_junior(root / JUNIOR_FILE, notes)
    for g in groups:
        if isinstance(g['source'], list):
            g['source'] = '; '.join(g['source'])
    return groups, notes


def collect_junior(path, notes):
    if not path.exists():
        notes['fayl topilmadi'].append(JUNIOR_FILE)
        return []
    ws = openpyxl.load_workbook(path, data_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(h or '').strip().lower() for h in rows[0]]
    col = {k: hdr.index(k) for k in ('student name', 'phone number', 'created date', 'groups', 'teachers', 'courses') if k in hdr}
    by_group = {}
    for r in rows[1:]:
        name = person(r[col['student name']])
        gname = re.sub(r'\s+', ' ', str(r[col['groups']] or '')).strip()
        if not name or not gname:
            continue
        teacher = clean_text(r[col['teachers']] or '') or None
        course = clean_text(r[col['courses']] or '') or ENG
        g = by_group.setdefault(gname, {'branch': J, 'teacher': teacher, 'subject': 'Ingliz tili' if 'ingiliz' in course.lower() else course,
                                        'title': gname, 'name': gname[:50], 'source': f'{JUNIOR_FILE} [{gname}]', 'students': [],
                                        'price': DEFAULT_PRICE})
        good, bad = phones_in(r[col['phone number']])
        joined = r[col['created date']] if 'created date' in col else None
        if isinstance(joined, str):
            try:
                joined = datetime.datetime.strptime(joined.strip(), '%d.%m.%Y').date()
            except ValueError:
                joined = None
        g['students'].append({'last': name[0], 'first': name[1], 'phones': good[:1], 'parent_name': '', 'bad': bad, 'left': False,
                              'raw': clean_text(' '.join(str(c or '') for c in r[:3]))[:120],
                              'joined': joined.date() if isinstance(joined, datetime.datetime) else joined})
    return list(by_group.values())



# ------------------------------------------------------------------ xodimlar

STAFF_ROLES = [('rahbar', 'Filial rahbari'), ('raxbar', 'Filial rahbari'), ('resep', 'Reception'), ('recep', 'Reception'),
               ('farrosh', 'Tozalovchi'), ('tozalov', 'Tozalovchi')]


def read_staff(root):
    """-> [(familiya, ism, telefon raqamlari, rol: 'teacher'|lavozim|'skip', filial, fanlar)]"""
    out = []
    for rel, branch in STAFF_FILES.items():
        ws = openpyxl.load_workbook(Path(root) / rel, data_only=True).active
        for r in list(ws.iter_rows(values_only=True))[1:]:
            cells = [c for c in r if c not in (None, '')]
            if len(cells) < 2:
                continue
            name = person(cells[0])
            good, _ = phones_in(cells[1])
            if not name or not good:
                continue
            rest = ' '.join(str(c) for c in cells[2:]).lower()
            if 'moderator' in rest:
                role = 'skip'                               # Abdurasul — markaz rahbari (alohida sozlangan)
            elif 'teacher' in rest or 'ustoz' in rest:
                role = 'teacher'
            else:
                role = next((v for k, v in STAFF_ROLES if k in rest), 'Xodim')
            subjects = str(cells[2]) if len(cells) > 4 else ''
            out.append((name[0], name[1], good[0], role, branch, subjects))
    return out


# ------------------------------------------------------------------ bazaga yozish

class _Rollback(Exception):
    pass


def _position(name):
    from panel.models import Position
    from panel.perms import PRESETS
    pos = Position.objects.filter(name=name).first()
    if pos is None:
        preset = next((p for p in PRESETS if p[0] == name), None)
        pos = Position.objects.create(name=name, default_perms=list(preset[2]) if preset else [])
    return pos


def _staff(rows, branches, report):
    """Xodimlar: telefon bo'yicha mavjud hisob (maktabda ham ishlasa) — faqat filial qo'shiladi; yo'q bo'lsa yangi hisob
    (login — telefon, birinchi parol — oxirgi 4 raqam). Qaytaradi {ism kaliti: user} — guruhlarga ustoz biriktirish uchun."""
    from accounts.face_ids import next_staff_id, next_teacher_id
    from accounts.models import User
    from accounts.student_import import _unique_username
    from panel.models import StaffProfile
    people = {}
    for last, first, digits, role, branch_name, _subjects in rows:
        branch = branches[branch_name]
        existing = User.objects.filter(phone_digits=digits).order_by('id')
        user = (existing.filter(role__in=[User.Role.TEACHER, User.Role.STAFF, User.Role.ADMIN]).first()
                or existing.filter(staff_profile__isnull=False).first() or existing.first())
        if role == 'skip':
            if user:
                people[key_of(last, first)] = user
            continue
        if user is not None and (user.role in (User.Role.TEACHER, User.Role.STAFF, User.Role.ADMIN) or hasattr(user, 'staff_profile')):
            if not user.branches.filter(pk=branch.pk).exists():
                user.branches.add(branch)
                report['staff_branch_added'].append(f'{user.get_full_name()} → {branch_name}')
            people[key_of(last, first)] = user
            continue
        is_new = user is None
        if is_new:
            user = User(username=_unique_username(digits), phone=fmt_phone(digits))
        else:
            report['parent_to_staff'].append(f'{last} {first} ({digits})')
        user.last_name, user.first_name = last, first
        keep_password = not is_new and user.has_usable_password() and not user.must_change_password
        if not keep_password:                              # ota-ona o'zgartirgan parolini buzmaymiz
            user.set_password(digits[-4:])
            user.must_change_password = True
        if role == 'teacher':
            user.role = User.Role.TEACHER
            user.access_id = user.access_id or next_teacher_id()
            user.save()
            report['teachers_new'] += 1
        else:
            user.role = User.Role.STAFF
            user.access_id = user.access_id or next_staff_id()
            user.save()
            pos = _position(role)
            panel = role in ('Filial rahbari', 'Reception')
            StaffProfile.objects.update_or_create(user=user, defaults={'position': pos, 'is_active': panel,
                                                                       'perms': list(pos.default_perms) if panel else []})
            report['staff_new'].append(f'{last} {first} — {role} ({branch_name})')
        if is_new:
            user.branches.set([branch])                    # signal «asosiy filial»ni ham qo'shadi — faqat shu filial
        else:
            user.branches.add(branch)
        people[key_of(last, first)] = user
    return people


def _teacher(name, people):
    if not name:
        return None
    p = person(name)
    if not p:
        return None
    k = key_of(*p)
    return people.get(k)


def apply(root, commit=False):
    """Hammasini kiritadi. commit=False — sinov: hisobot chiqadi, bazaga hech narsa yozilmaydi."""
    from django.db import transaction

    from academics.models import Group, Subject, Teaching
    from accounts.models import User
    from journal import roster
    from org.models import Organization
    report = defaultdict(list)
    for k in ('teachers_new', 'groups_new', 'students_new', 'students_enrolled', 'students_dup', 'parents_new'):
        report[k] = 0
    org = Organization.objects.get(kind='center')
    branches = {b.name: b for b in org.branches.all()}
    groups, notes = collect(root)
    report['notes'] = dict(notes)
    from contextlib import nullcontext

    from django.test.utils import override_settings
    # Sinovda (hammasi bekor qilinadi) parollar tez usulda: ~1100 ta PBKDF2 serverni 10 daqiqa band qiladi
    fast = nullcontext() if commit else override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
    try:
        with fast, transaction.atomic():
            parents_before = User.objects.filter(role=User.Role.PARENT).count()
            people = _staff(read_staff(root), branches, report)
            for g in groups:
                branch = branches[g['branch']]
                group, created = Group.objects.get_or_create(branch=branch, name=g['name'],
                                                             defaults={'monthly_price': g['price']})
                report['groups_new'] += created
                teacher = _teacher(g['teacher'], people)
                if g['teacher'] and teacher is None:
                    report['teacher_not_found'].append(f"{g['name']}: {g['teacher']}")
                if teacher is not None:
                    subject, _ = Subject.objects.get_or_create(name=g['subject'])
                    Teaching.objects.get_or_create(teacher=teacher, subject=subject, group=group)
                    if not teacher.branches.filter(pk=branch.pk).exists():
                        teacher.branches.add(branch)
                else:
                    report['no_teacher'].append(f"{g['branch']} · {g['name']} ({len(g['students'])})")
                if g['price'] is None:
                    report['price_pending'].append(f"{g['branch']} · {g['name']}")
                for s in g['students']:
                    if s['left']:
                        report['left_skipped'].append(f"{g['name']}: {s['raw']}")
                        continue
                    for b in s['bad']:
                        report['bad_phone'].append(f"{g['name']}: {s['last']} {s['first']} — {b}")
                    if not s['phones']:
                        report['no_phone'].append(f"{g['name']}: {s['last']} {s['first']}")
                    student, state = roster.add_student(group, s['last'], s['first'], [fmt_phone(d) for d in s['phones']],
                                                        None, s.get('parent_name', ''))
                    report[{'new': 'students_new', 'enrolled': 'students_enrolled', 'already': 'students_dup'}[state]] += 1
            report['parents_new'] = User.objects.filter(role=User.Role.PARENT).count() - parents_before
            if not commit:
                raise _Rollback
    except _Rollback:
        pass
    return report
