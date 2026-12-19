"""O'quv markaz: rahbarlar to'ldirib qaytargan Excel bo'yicha mavjud ma'lumotni YANGILASH (3-bosqich, 2026-12-05).

O'chirib qayta kiritilmaydi (to'lovlar, cheklar, ota-ona hisoblari, Telegram, tarix saqlanadi) — har yozuv tizimdagisiga
moslanadi, farqi tuzatiladi, yo'g'i ochiladi, faylda yo'g'i «Chiqqanlar»ga o'tadi (tarixi bilan, qaytarsa bo'ladi).

Manba (shaxsiy ma'lumot, `datalar/o'quv markaz/datalar/`, repoga kirmaydi):
- Namuna fayllari (`docs/namunalar/markaz_namuna_yaratish.py`): «Ustozlar», «Guruhlar», «O'quvchilar» varaqlari, yashirin
  «ID (tizim)» ustuni. `parse_template(path)`.
- Junior fayli (o'z formatida): varaq — bosqich («Junior 1 Mondays», «Matematika Mondays»), guruh sarlavhasi «Nigora 8-10 M»,
  qatorlar: Ism Familiya | telefon | ota-ona | ota-ona telefoni. `parse_junior(path)`.

Qoidalar (foydalanuvchi, 2026-12-05 — hammasi tavsiya bo'yicha):
1. «ID (tizim)» faqat ism mos kelsa ishonchli (rahbarlar eski qatorlar ustiga boshqa o'quvchini yozgan) — mos kelmasa
   o'quvchi telefon + ism o'xshashligi bo'yicha, guruh nomi bo'yicha topiladi; topilmasa yangisi ochiladi.
2. Faylda yo'q faol o'quvchi «Chiqqanlar»ga (dekabr hisobi bekor — u guruhda o'qimagan). To'lovi bor bo'lsa — tegilmaydi.
3. Namuna tarqatilgandan keyin (03.12 19:00) ustoz/rahbar tizimda qilgan o'zgarish kuchda: o'sha o'quvchi(lar)ga
   tegilmaydi (qo'shgani qoladi, chiqargani chiqqanicha) — hisobotda ro'yxat.
4. «IELTS 3-5 T Qo'g'ay (Samandar)» — Qo'g'ay'dagi «IELTS 3-5 T (Samandar)» guruhi IELTS zone'ga o'tadi (fayl bo'yicha).
5. Vaqt yozilmagan guruh — nomidan: 8-10 → 08:00, 1-3 → 13:00, 3-5 → 15:00, davomiyligi 2 soat.
6. 1% chegirma yozilmaydi (xato bo'lishi mumkin) — hisobotda, founderga.
7. Junior: guruh ustoz + vaqt + kunlar bo'yicha mavjudiga moslanadi, nomi «Junior 1 8-10 M (Nigora)»; Matematika — alohida
   kurs; kelgan sana 01.12.2026; telefonlar faqat qo'shiladi (ustun kimniki ekani aniq emas).
8. Narx bosqichdan: guruhga bosqich qo'yiladi, guruhning o'z narxi bo'shatiladi (fayldagi narx bosqichnikidan farq qilsa —
   guruh narxi saqlanadi, hisobotda).

Ishlatish: `parse_*` → oddiy dict (JSON), `apply([data, ...], commit=False)` → hisobot. commit=False — hammasi bekor qilinadi.
"""
import datetime
import difflib
import re
from collections import defaultdict

from org.centre_import import fmt_phone, key_of, person, phones_in

START = datetime.date(2026, 12, 1)
CUTOFF = datetime.datetime(2026, 12, 3, 19, 0)          # namunalar tarqatilgan payt (Toshkent vaqti)
REASON = "Markaz ro'yxatida yo'q (Excel, 05.12)"
DEFAULT_MINUTES = 120
GROUP_ALIASES = {("IELTS zone", "IELTS 3-5 T Qo'g'ay (Samandar)"): ("Qo'g'ay", "IELTS 3-5 T (Samandar)")}
TEACHER_ALIASES = {'nigira': 'nigora', 'kamron': 'kamronbek', 'doniyor': 'donyorbek'}
SKIP_DISCOUNTS = {1}
DAY_SETS = [('toq', '024'), ('juft', '135'), ('har kuni', '012345')]
DAY_WORDS = [('chor', 2), ('cho', 2), ('sha', 5), ('pay', 3), ('du', 0), ('se', 1), ('ju', 4)]
# (naqsh, kurs, bosqich) — tartib muhim: «pre-intermediate» «intermediate»dan oldin, «beginner junior» — Beginner
LEVEL_RULES = [(r'ielts\s*max', 'Ingliz tili', 'IELTS Max'), (r'ielts', 'Ingliz tili', 'IELTS Standard'), (r'cefr', 'CEFR', 'CEFR'),
               (r'upper', 'Ingliz tili', 'Upper-Intermediate'), (r'advanc', 'Ingliz tili', 'Advanced'),
               (r'pre[\s-]*int', 'Ingliz tili', 'Pre-Intermediate'), (r'intermed', 'Ingliz tili', 'Intermediate'),
               (r'element', 'Ingliz tili', 'Elementary'), (r'beginn', 'Ingliz tili', 'Beginner'), (r'\bsat\b', 'SAT', 'SAT'),
               (r'matem', 'Matematika', 'Matematika'), (r'ona tili', 'Ona tili', 'Ona tili'), (r'\brus', 'Rus tili', 'Rus tili'),
               (r'junior', 'Junior', 'Junior'), (r'biolog', 'Biologiya', 'Biologiya'), (r'kimyo|kislorod|kislarod', 'Kimyo', 'Kimyo'),
               (r'tarix', 'Tarix', 'Tarix')]
SUBJECT_OF_COURSE = {'Ingliz tili': 'Ingliz tili', 'CEFR': 'Ingliz tili', 'Junior': 'Ingliz tili', 'SAT': 'SAT',
                     'Matematika': 'Matematika', 'Ona tili': 'Ona tili', 'Rus tili': 'Rus tili', 'Biologiya': 'Biologiya',
                     'Kimyo': 'Kimyo', 'Tarix': 'Tarix'}
# edutizim'da yangi kurslar (Markaz filiali, 2026-12-10): bitta bosqich, narx edutizim'dagidek (dars narxi × 12)
NEW_COURSES = {'Biologiya', 'Kimyo', 'Tarix'}


# ------------------------------------------------------------------ yordamchilar

def _s(v):
    return re.sub(r'\s+', ' ', str(v)).strip() if v not in (None, '') else ''


def _iso(v):
    if isinstance(v, datetime.datetime):
        return v.date().isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    return None


def _hm(v):
    if isinstance(v, datetime.datetime):
        v = v.time()
    return f'{v:%H:%M}' if isinstance(v, datetime.time) else None


def _int(v):
    try:
        return int(v) if v not in (None, '') else None
    except (TypeError, ValueError):
        return None


def norm(text):
    """Ism solishtirish uchun: o'zbek lotinidagi yozuv farqlari (x/h, kh, q/k, dj/j, yo/o …) bir xil."""
    t = str(text or '').lower().replace("'", '').replace('`', '').replace('’', '').replace('‘', '')
    t = re.sub(r'[^a-zа-яё ]', ' ', t)
    for a, b in (('kh', 'x'), ('h', 'x'), ('dj', 'j'), ('q', 'k'), ('yu', 'u'), ('ya', 'a'), ('yo', 'o'), ('w', 'v'), ('ii', 'i'),
                 ('iy', 'i'), ('th', 't'), ('dh', 'd')):
        t = t.replace(a, b)
    return ' '.join(sorted(t.split()))


def similar(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def pair_similar(last1, first1, last2, first2):
    """Familiya va ism alohida o'xshashmi (yozilish farqi: Hashimova/Xoshimova, Abubakr/Abubakir). Opa-singil (bir familiya,
    boshqa ism) o'xshash emas. Qaytaradi: eng kichik o'xshashlik (ikki tartibda — familiya/ism joyi almashgan bo'lishi mumkin)."""
    def one(a, b):
        a, b = norm(a).replace(' ', ''), norm(b).replace(' ', '')
        if not a or not b or a[0] != b[0]:                   # birinchi harf bir xil (Axmadjanova ≠ Maxmudjanova)
            return 0.0
        if a.startswith(b) or b.startswith(a):               # Muhammad / Muhammadyusuf, Abdullo / Abdullox
            return 0.9
        return difflib.SequenceMatcher(None, a, b).ratio()
    straight = min(one(last1, last2), one(first1, first2))
    swapped = min(one(last1, first2), one(first1, last2))
    return max(straight, swapped)


def gnorm(name):
    return re.sub(r'\s+', ' ', str(name or '').lower().replace('standart', 'standard')).strip()


def days_of_text(value, other=''):
    t = _s(value).lower()
    for word, days in DAY_SETS:
        if t.startswith(word):
            return days
    if t.startswith('boshqa') or (not t and other):
        found = set()
        for part in re.split(r'[,;\s]+', _s(other).lower()):
            for word, d in DAY_WORDS:
                if part.startswith(word):
                    found.add(d)
                    break
        return ''.join(str(d) for d in sorted(found))
    return ''


def days_from_name(name):
    m = re.search(r'(?:^|[\s\d(])([MT])(?=$|[\s)])', name or '')
    return '' if not m else ('024' if m.group(1) == 'M' else '135')


def time_from_name(name):
    """«IELTS 1-3 M» → ('13:00', 120); «Matematika M (08-10)» → ('08:00', 120). Topilmasa (None, None)."""
    m = re.search(r'(?<![\d.])(\d{1,2})(?::(\d{2}))?\s*-\s*(\d{1,2})(?::(\d{2}))?(?![\d])', name or '')
    if not m:
        return None, None
    h1, m1, h2, m2 = int(m.group(1)), int(m.group(2) or 0), int(m.group(3)), int(m.group(4) or 0)
    h1, h2 = (h1 + 12 if h1 < 7 else h1), (h2 + 12 if h2 < 8 else h2)
    minutes = (h2 * 60 + m2) - (h1 * 60 + m1)
    if not (0 < minutes <= 240) or h1 > 21:
        return None, None
    return f'{h1:02d}:{m1:02d}', DEFAULT_MINUTES


def level_of(name, subject=''):
    text = f'{name} {subject}'.lower()
    for pattern, course, level in LEVEL_RULES:
        if re.search(pattern, name.lower()):
            return course, level
    for pattern, course, level in LEVEL_RULES:
        if re.search(pattern, text):
            return course, level
    return None, None


def junior_person(raw):
    """Junior faylida «Ism Familiya» tartibi: familiya — oxirgi so'z (birinchi so'z familiyaga o'xshab, oxirgisi o'xshamasa — teskari)."""
    p = person(raw)
    if not p:
        return None
    words = [p[0]] + p[1].split()
    if len(words) < 2:
        return '', words[0]
    sur = re.compile(r'(ov|ova|ev|eva|yev|yeva)$', re.I)
    if sur.search(words[0]) and not sur.search(words[-1]):
        return words[0], ' '.join(words[1:])
    return words[-1], ' '.join(words[:-1])


# ------------------------------------------------------------------ o'qish

def parse_template(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)

    def rows(sheet):
        out = []
        for n, r in enumerate(wb[sheet].iter_rows(min_row=3, values_only=True), 3):
            r = list(r) + [None] * 20
            if any(v not in (None, '') for v in r[1:4]):
                out.append((n, r))
        return out

    teachers = []
    for n, r in rows('Ustozlar'):
        good, _ = phones_in(r[3])
        teachers.append({'id': _int(r[8]), 'last': _s(r[1]), 'first': _s(r[2]), 'phone': good[0] if good else None,
                         'branch': _s(r[4]), 'label': _s(f'{_s(r[1])} {_s(r[2])}'), 'note': _s(r[6])})
    groups = []
    for n, r in rows('Guruhlar'):
        if not _s(r[2]):
            continue
        start, end = _hm(r[8]), _hm(r[9])
        minutes = None
        if start and end:
            a, b = (int(x) for x in start.split(':')), (int(x) for x in end.split(':'))
            a, b = list(a), list(b)
            minutes = (b[0] * 60 + b[1]) - (a[0] * 60 + a[1])
        groups.append({'id': _int(r[15]), 'branch': _s(r[1]), 'name': _s(r[2]), 'subject': _s(r[3]), 'teacher': _s(r[4]),
                       'teacher2': _s(r[5]), 'days': days_of_text(r[6], r[7]), 'start': start, 'minutes': minutes,
                       'room': _s(r[10]), 'price': _int(r[11]), 'row': n})
    students = []
    for n, r in rows("O'quvchilar"):
        phones = []
        for cell in (r[7], r[8]):
            good, _ = phones_in(cell)
            phones += [p for p in good if p not in phones]
        bad = [b for cell in (r[7], r[8]) for b in phones_in(cell)[1]]
        students.append({'id': _int(r[14]), 'last': _s(r[1]), 'first': _s(r[2]), 'birth': _iso(r[3]), 'group': _s(r[4]),
                         'extra': [_s(r[5])] if _s(r[5]) else [], 'parent': _s(r[6]), 'phones': phones, 'bad_phones': bad,
                         'joined': _iso(r[9]), 'discount': _int(r[10]) or 0, 'discount_reason': _s(r[11]), 'note': _s(r[12]),
                         'row': n})
    branch = groups[0]['branch'] if groups else (teachers[0]['branch'] if teachers else '')
    return {'kind': 'template', 'branch': branch, 'source': str(path).replace('\\', '/').split('/')[-1],
            'teachers': teachers, 'groups': groups, 'students': students}


def parse_junior(path, branch='Junior'):
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    groups, students, skipped = [], [], []
    for ws in wb.worksheets:
        level = re.sub(r'\s*mondays?\s*$', '', ws.title.strip(), flags=re.I).strip()
        current = None
        for n, r in enumerate(ws.iter_rows(min_row=4, values_only=True), 4):
            r = list(r) + [None] * 4
            a = _s(r[0])
            if not a:
                continue
            if not any(r[1:4]) and re.search(r'\d', a):            # guruh sarlavhasi: «Nigora 8-10 M»
                m = re.match(r"([A-Za-z'`’]+)\s*(.*)$", a)
                teacher = m.group(1) if m else a
                rest = re.sub(r'\s+', ' ', m.group(2) if m else '').strip()
                rest = re.sub(r'(\d)\s*([MT])\b', r'\1 \2', rest)
                start, minutes = time_from_name(rest)
                tfirst = teacher.capitalize()
                tfirst = TEACHER_ALIASES.get(tfirst.lower(), tfirst.lower()).capitalize()
                current = {'id': None, 'branch': branch, 'name': f'{level} {rest} ({tfirst})'[:50], 'subject': level,
                           'teacher_first': tfirst, 'teacher': '', 'teacher2': '', 'days': days_from_name(rest), 'start': start,
                           'minutes': minutes, 'room': '', 'price': None, 'row': n, 'sheet': ws.title}
                groups.append(current)
                continue
            if current is None:
                skipped.append(f'{ws.title}: {n}-qator — guruhdan oldin')
                continue
            name = junior_person(a)
            if not name:
                continue
            phones, bad = [], []
            for cell in (r[3], r[1]):                               # ota-ona telefoni birinchi
                good, b = phones_in(cell)
                phones += [p for p in good if p not in phones]
                bad += b
            students.append({'id': None, 'last': name[0], 'first': name[1], 'birth': None, 'group': current['name'],
                             'extra': [], 'parent': _s(r[2]), 'phones': phones, 'bad_phones': bad, 'joined': START.isoformat(),
                             'discount': 0, 'discount_reason': '', 'note': '', 'row': n, 'raw': a})
    # bir bola ikki varaqda (Junior + Matematika) — bitta qator, ikkinchisi qo'shimcha guruh
    merged, seen = [], {}
    for s in students:
        k = (norm(f"{s['last']} {s['first']}"), tuple(sorted(p[-9:] for p in s['phones'])))
        if s['phones'] and k in seen:
            first = seen[k]
            if s['group'] != first['group'] and s['group'] not in first['extra']:
                first['extra'].append(s['group'])
            continue
        seen[k] = s
        merged.append(s)
    return {'kind': 'junior', 'branch': branch, 'source': str(path).replace('\\', '/').split('/')[-1], 'teachers': [],
            'groups': groups, 'students': merged, 'skipped': skipped}


def parse_edutizim(path, branch='Markaz'):
    """edutizim.uz eksporti (2026-12-10, Markaz filiali: brauzerdagi sessiya orqali API'dan olingan JSON).

    Guruh: kurs, ustoz, kunlar (1=Yak … 7=Sha: «246» — Du/Ch/Ju, «357» — Se/Pa/Sh), vaqt, xona. Guruh nomi takrorlanadi
    (to'rtta «Pre-intermediate 2-4 T») — nomga ustoz ismi qo'shiladi: «Pre-intermediate 2-4 T (Sarvar)».
    O'quvchi: guruhdagi faol + muzlatilgan yozuvlar (chiqqanlar — yo'q); bir nechta guruhda bo'lsa — birinchisi asosiy.
    Balans o'tkazilmaydi (founder, 2026-12-10). Guruhsiz «yangi» o'quvchilar — `waiting` (Kutayotganlar, alohida)."""
    import json
    raw = json.load(open(path, encoding='utf-8'))

    def digits(*values):
        out = []
        for v in values:
            for p in phones_in(v)[0]:
                if p not in out:
                    out.append(p)
        return out

    def first_word(t):
        return (t.get('firstName') or '').strip().split(' ')[0].capitalize()

    teachers, tlabel = [], {}
    for t in raw['teachers']:
        p = person(f"{t.get('lastName') or ''} {t.get('firstName') or ''}")
        if not p:
            continue
        ph = digits(t.get('phoneNumber'))
        teachers.append({'id': None, 'last': p[0], 'first': p[1], 'phone': ph[0] if ph else None, 'branch': branch,
                         'label': f'{p[0]} {p[1]}', 'note': ''})
        tlabel[t['_id']] = (f'{p[0]} {p[1]}', p[1].split(' ')[0])
    groups, gname = [], {}
    for g in raw['groups']:
        base = re.sub(r'\s+', ' ', g['name']).strip().replace('Elemantary', 'Elementary')
        tid = (g.get('teacher') or {}).get('_id') or g.get('teacherId')
        label, tfirst = tlabel.get(tid, ('', ''))
        name = (f'{base} ({tfirst})' if tfirst else base)[:50]
        days = ''.join(str(d - 2) for d in sorted((g.get('courseDay') or {}).get('days') or []) if 2 <= d <= 7)
        shift = g.get('courseShift') or {}
        start, minutes = shift.get('startHour'), None
        if start and shift.get('endHour'):
            a, b = [list(map(int, x.split(':'))) for x in (start, shift['endHour'])]
            minutes = (b[0] * 60 + b[1]) - (a[0] * 60 + a[1])
        prices = [r.get('price') for r in raw['groupStudents'].get(g['_id'], []) if r.get('price')]
        price = int(round(max(set(prices), key=prices.count) * 12, -3)) if prices else None
        gname[g['_id']] = name
        groups.append({'id': None, 'branch': branch, 'name': name, 'subject': (g.get('course') or {}).get('name') or '',
                       'teacher': label, 'teacher2': '', 'days': days, 'start': start, 'minutes': minutes,
                       'room': ((g.get('room') or {}).get('name') or '').strip(), 'price': price, 'row': g['name'], 'ext': g['_id'],
                       'starts': (g.get('startsAt') or '')[:10] or None, 'ends': (g.get('endsAt') or '')[:10] or None})
    info = {s['_id']: s for s in raw['active'] + raw['newStudents'] + raw['archive']}
    by_student = defaultdict(list)
    for gid, rows in raw['groupStudents'].items():
        for r in rows:
            if r.get('q') in ('active', 'frozen'):
                by_student[r['studentId']].append((r.get('joinedAt') or '', gid, r))
    students, frozen = [], []
    for sid, items in by_student.items():
        items.sort(key=lambda x: (x[0], gname[x[1]]))
        r0 = items[0][2]
        p = person(f"{r0.get('firstName') or ''} {r0.get('lastName') or ''}")       # edutizim'da familiya ko'pincha «firstName»da
        if not p:
            continue
        par = (info.get(sid) or {}).get('parent') or {}
        phones = digits(r0.get('phoneNumber'), par.get('motherPhoneNumber'), par.get('fatherPhoneNumber'))
        joined = min(x[0] for x in items)[:10] or None
        students.append({'id': None, 'last': p[0], 'first': p[1], 'birth': None, 'group': gname[items[0][1]],
                         'extra': [gname[x[1]] for x in items[1:] if gname[x[1]] != gname[items[0][1]]],
                         'parent': _s(par.get('motherName') or par.get('fatherName')), 'phones': phones, 'bad_phones': [],
                         'joined': joined, 'joined_by_group': {gname[x[1]]: (x[0][:10] or None) for x in items},
                         'discount': 0, 'discount_reason': '', 'note': '', 'row': sid})
        frozen += [f"{p[0]} {p[1]} — {gname[x[1]]}" for x in items if x[2].get('q') == 'frozen']
    waiting = []
    for s in raw['newStudents']:
        p = person(f"{s.get('firstName') or ''} {s.get('lastName') or ''}")
        if p:
            par = s.get('parent') or {}
            waiting.append({'last': p[0], 'first': p[1], 'phones': digits(s.get('phoneNumber'), par.get('motherPhoneNumber'),
                                                                           par.get('fatherPhoneNumber')),
                            'since': (s.get('newDate') or s.get('createdAt') or '')[:10]})
    return {'kind': 'edutizim', 'branch': branch, 'source': str(path).replace('\\', '/').split('/')[-1], 'teachers': teachers,
            'groups': groups, 'students': students, 'frozen': frozen, 'waiting': waiting}


def match_groups(data, branch):
    """edutizim: fayldagi guruhni tizimdagi (shu filial) guruhga o'quvchilari bo'yicha moslash — nomlar boshqacha
    («Guruh M 13-15» ↔ «Matematika MM 1-3 M»). Eng ko'p umumiy o'quvchi; kamida 2 ta va kichigining yarmi. g['id'] ga yoziladi."""
    from academics.models import Enrollment, Group
    from accounts.models import Student
    members = defaultdict(set)
    for s in Student.objects.filter(group__branch=branch, user__is_active=True).select_related('user'):
        members[s.group_id].add(norm(f'{s.user.last_name} {s.user.first_name}'))
    for e in Enrollment.objects.filter(group__branch=branch, left_on__isnull=True, student__user__is_active=True).select_related('student__user'):
        members[e.group_id].add(norm(f'{e.student.user.last_name} {e.student.user.first_name}'))
    file_members = defaultdict(set)
    for r in data['students']:
        for gname in [r['group']] + r['extra']:
            file_members[gname].add(norm(f"{r['last']} {r['first']}"))
    pairs = []
    for g in data['groups']:
        fm = file_members[g['name']]
        for gid, mm in members.items():
            common = len(fm & mm)
            if common >= 2 and common * 2 >= min(len(fm), len(mm)):
                pairs.append((common, g['name'], gid))
    pairs.sort(reverse=True)
    taken_f, taken_g, out = set(), set(), {}
    for common, fname, gid in pairs:
        if fname in taken_f or gid in taken_g:
            continue
        taken_f.add(fname)
        taken_g.add(gid)
        out[fname] = gid
    for g in data['groups']:
        g['id'] = out.get(g['name'])
    names = dict(Group.objects.filter(pk__in=out.values()).values_list('pk', 'name'))
    return {f: names[gid] for f, gid in out.items()}


# ------------------------------------------------------------------ bazaga yozish

class _Rollback(Exception):
    pass


def _deletable(group):
    """Guruhni o'chirish xavfsizmi: faqat guruh, uning darslari (Teaching/Lesson) o'chadi, boshqa hech narsa bog'lanmagan."""
    from django.db.models.deletion import Collector

    from academics.models import Group, Lesson, Teaching
    allowed = (Group, Teaching, Lesson)
    c = Collector(using='default')
    try:
        c.collect([group])
    except Exception:                                        # noqa: BLE001 — PROTECT
        return False
    for batches in c.field_updates.values():                 # SET_NULL: o'quvchi, hisob, albom … bog'langan bo'lsa — yo'q
        if any(_exists(objs) for objs in batches):
            return False
    if any(qs.model not in allowed and qs.exists() for qs in c.fast_deletes):
        return False
    return all(model in allowed for model, objs in c.data.items() if objs)


def _exists(objs):
    return objs.exists() if hasattr(objs, 'exists') else bool(objs)


def _teacher_actions(org, cutoff, group_names):
    """3-qoida: namuna tarqatilgandan keyingi ustoz/rahbar amallari (faoliyat jurnalidan), o'quvchi bo'yicha:
    {'added': {guruh}, 'removed': {guruh}, 'fields': {maydon}, 'admin_left': bool, 'admin_added': bool, 'log': [matn]}.
    Guruh nomi jurnal yozuvidagi (o'sha paytdagi) nom bo'yicha topiladi."""
    from django.utils import timezone

    from accounts.models import Student
    from panel.models import AuditLog
    branch_of = dict(Student.objects.filter(branch__organization=org).values_list('pk', 'branch_id'))
    out = {}

    def gid(name, sid):
        options = group_names.get(name.strip(), [])
        same = [g for g, b in options if b == branch_of.get(sid)]
        return (same or [g for g, _b in options] or [None])[0]

    for a in AuditLog.objects.filter(created_at__gte=cutoff, target_type='student', target_id__in=list(branch_of)).order_by('created_at', 'pk'):
        v, label = a.verb, a.target_label or ''
        st = out.setdefault(a.target_id, {'added': set(), 'removed': set(), 'fields': set(), 'admin_left': False,
                                          'admin_added': False, 'log': []})
        when = f"{timezone.localtime(a.created_at):%d.%m %H:%M} {a.actor_name}: {v}"
        if "qo'shdi (ustoz)" in v or 'Qo\'shimcha guruhga yozdi' in v:
            g = gid(label.rsplit(' → ', 1)[-1], a.target_id) if ' → ' in label else None
            if g:
                st['added'].add(g)
                st['removed'].discard(g)
        elif 'guruhdan chiqardi (ustoz)' in v:
            g = gid(label.rsplit(' ← ', 1)[-1], a.target_id) if ' ← ' in label else None
            if g:
                st['removed'].add(g)
                st['added'].discard(g)
        elif "o'tkazdi (ustoz)" in v:
            body = label.split(': ', 1)[-1]
            if ' → ' in body:
                old, new = body.rsplit(' → ', 1)
                g1, g2 = gid(old, a.target_id), gid(new, a.target_id)
                if g1:
                    st['removed'].add(g1)
                    st['added'].discard(g1)
                if g2:
                    st['added'].add(g2)
                    st['removed'].discard(g2)
        elif "o'zgartirdi (ustoz)" in v:
            st['fields'] |= set((a.details or {}).keys())
        elif 'maktabdan chiqardi' in v:
            st['admin_left'] = True
        elif "O'quvchini qaytardi" in v or 'qaytardi' in v:
            st['admin_left'] = False
        elif v.startswith("O'quvchi qo'shdi"):
            st['admin_added'] = True
        else:
            continue
        st['log'].append(when)
    return {k: v for k, v in out.items() if v['log']}


def apply(files, commit=False):
    from contextlib import nullcontext

    from django.db import transaction
    from django.db.models import Count, Sum
    from django.test.utils import override_settings
    from django.utils import timezone

    from academics import center_schedule as cs
    from academics.models import Enrollment, Group, Level, Subject, Teaching
    from accounts.models import Student, User
    from billing.models import Charge, Discount, Payment, StudentDiscount
    from billing.services import ensure_charges, recalc_charges, recalc_current_month, rebuild_charges
    from journal import roster
    from org.models import Organization

    report = defaultdict(list)
    counts = defaultdict(int)
    org = Organization.objects.get(kind='center')
    branches = {b.name: b for b in org.branches.all()}
    levels = {(l.course.name, l.name): l for l in Level.objects.filter(course__organization=org).select_related('course')}
    cutoff = timezone.make_aware(CUTOFF)
    today = timezone.localdate()
    fast = nullcontext() if commit else override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])

    def money(v):
        return f'{int(v or 0):,}'.replace(',', ' ')

    try:
        with fast, transaction.atomic():
            group_names = defaultdict(list)
            for g in Group.objects.filter(branch__organization=org):
                group_names[g.name].append((g.pk, g.branch_id))
            actions = _teacher_actions(org, cutoff, group_names)
            students = {s.pk: s for s in Student.objects.filter(branch__organization=org)
                        .select_related('user', 'branch').prefetch_related('parents')}
            by_phone = defaultdict(set)
            for s in students.values():
                for p in s.parents.all():
                    if p.phone_digits:
                        by_phone[p.phone_digits[-9:]].add(s.pk)
            nname = {pk: norm(f'{s.user.last_name} {s.user.first_name}') for pk, s in students.items()}
            claimed = {}                                       # student pk -> (fayl, qator)
            left_now = set()                                   # shu importda chiqarilganlar — ularga qayta bog'lanmaydi
            covered = {branches[d['branch']].pk for d in files}      # fayli kelgan filiallar (Markaz — hali yo'q)
            touched_groups, affected = set(), set()

            def gbranch(ids):
                return dict(Group.objects.filter(pk__in=ids).values_list('pk', 'branch_id'))
            parents_before = User.objects.filter(role=User.Role.PARENT).count()

            def groups_of(s):
                ids = [s.group_id] if s.group_id else []
                return ids + list(s.enrollments.filter(left_on__isnull=True).exclude(group_id__in=ids).values_list('group_id', flat=True))

            def gnames(ids):
                names = dict(Group.objects.filter(pk__in=ids).values_list('pk', 'name'))
                return ', '.join(names.get(i, '?') for i in ids) or '—'

            for fi, data in enumerate(files):
                bname = data['branch']
                branch = branches[bname]
                tag = f'[{bname}]'

                # ---------------- ustozlar
                people = {}
                for t in data['teachers']:
                    user = None
                    if t['id']:
                        u = User.objects.filter(pk=t['id']).first()
                        if u and (key_of(u.last_name, u.first_name) == key_of(t['last'], t['first'])
                                  or (t['phone'] and u.phone_digits == t['phone'])):
                            user = u
                    if user is None and data['kind'] == 'edutizim':      # telefoni boshqa — ism bo'yicha (bitta bo'lsa)
                        hits = [u for u in User.objects.filter(role=User.Role.TEACHER, is_active=True)
                                if similar(f'{u.last_name} {u.first_name}', t['label']) >= 0.85]
                        if t['phone']:
                            hits = [u for u in User.objects.filter(phone_digits=t['phone'], role__in=[User.Role.TEACHER, User.Role.STAFF,
                                                                                                    User.Role.ADMIN])] or hits
                        if len(hits) == 1:
                            user = hits[0]
                            if user.phone_digits != t['phone']:
                                report['teacher_by_name'].append(f"{tag} {t['label']} — tizimdagi raqami boshqa")
                    if user is None and t['phone']:
                        user = (User.objects.filter(phone_digits=t['phone'], role__in=[User.Role.TEACHER, User.Role.STAFF, User.Role.ADMIN])
                                .order_by('pk').first())
                    if user is None:
                        report['teacher_not_found'].append(f"{tag} {t['label']} ({t['phone'] or 'telefonsiz'})")
                        continue
                    if not user.branches.filter(pk=branch.pk).exists():
                        user.branches.add(branch)
                        report['teacher_branch_added'].append(f'{tag} {t["label"]}')
                    if t['note']:
                        report['teacher_notes'].append(f"{tag} {t['label']}: {t['note']}")
                    people[t['label'].lower()] = user
                if data['kind'] == 'junior':
                    pool = {u.pk: u for u in User.objects.filter(role=User.Role.TEACHER, is_active=True, teachings__group__branch=branch)}
                    pool.update({u.pk: u for u in User.objects.filter(role=User.Role.TEACHER, is_active=True, branches=branch)})
                    for want in sorted({g['teacher_first'].lower() for g in data['groups']}):
                        hit = [u for u in pool.values() if (u.first_name or '').lower()[:5] == want[:5]]
                        if len(hit) == 1:
                            people[want] = hit[0]
                        elif not hit:
                            report['teacher_not_found'].append(f'{tag} {want.capitalize()}')
                        else:
                            report['teacher_ambiguous'].append(f'{tag} {want.capitalize()}: ' + ', '.join(u.get_full_name() for u in hit))

                # ---------------- guruhlar
                if data['kind'] == 'edutizim':
                    for f, old in sorted(match_groups(data, branch).items()):
                        report['group_matched'].append(f'{tag} {f} ← {old}')
                    for x in data.get('frozen', []):
                        report['frozen'].append(f'{tag} {x}')
                    report['waiting_later'].append(f"{tag} {len(data.get('waiting', []))} ta guruhsiz yangi o'quvchi — "
                                                   "«Kutayotganlar» deploydan keyin alohida")
                existing = list(Group.objects.filter(branch__organization=org).select_related('branch', 'level'))
                prim = {}
                for t in Teaching.objects.filter(group__in=existing).order_by('-pk'):
                    prim[t.group_id] = t
                used, gmap = set(), {}
                for g in data['groups']:
                    group = None
                    alias = GROUP_ALIASES.get((bname, g['name']))
                    if alias:
                        group = next((x for x in existing if x.branch.name == alias[0] and x.name == alias[1]), None)
                    if group is None and g['id']:
                        x = next((x for x in existing if x.pk == g['id']), None)
                        if x is not None and (gnorm(x.name) == gnorm(g['name']) or data['kind'] == 'edutizim') and x.pk not in used:
                            group = x
                    if group is None:
                        group = next((x for x in existing if x.branch_id == branch.pk and gnorm(x.name) == gnorm(g['name'])
                                      and x.pk not in used), None)
                    teacher = people.get(g['teacher'].lower()) if g['teacher'] else people.get(g.get('teacher_first', '').lower())
                    if group is None and data['kind'] == 'junior' and teacher is not None:
                        for x in existing:                     # Junior: ustoz + vaqt + kunlar bir xil — o'sha guruh
                            t = prim.get(x.pk)
                            xs, _m = time_from_name(x.name)
                            if (x.branch_id == branch.pk and x.pk not in used and t is not None and t.teacher_id == teacher.pk
                                    and xs == g['start'] and days_from_name(x.name) == g['days']):
                                group = x
                                break
                    created = group is None
                    if created:
                        group = Group(branch=branch, name=g['name'], year=START.year)
                        counts['groups_new'] += 1
                        report['groups_new'].append(f"{tag} {g['name']}")
                        old_eff = None
                    else:
                        used.add(group.pk)
                        if group.name != g['name'] or group.branch_id != branch.pk:
                            report['groups_renamed'].append(f"{tag} {group.branch.name} · {group.name} → {g['name']}")
                        old_eff = group.monthly_price or (group.level.monthly_price if group.level_id else None)
                    clash = Group.objects.filter(branch=branch, name=g['name']).exclude(pk=group.pk).first()
                    if clash is not None:                      # nom band — fayldagi bo'lmagan eski guruh «(eski)» bo'ladi
                        clash.name = f'{clash.name[:43]} (eski)'
                        clash.save(update_fields=['name'])
                    moved_branch = group.pk is not None and group.branch_id != branch.pk
                    group.branch, group.name = branch, g['name']
                    course, lname = level_of(g['name'], g['subject'])
                    level = levels.get((course, lname))
                    if level is None and course in NEW_COURSES and data['kind'] == 'edutizim' and g['price']:
                        from academics.models import Course
                        c, _ = Course.objects.get_or_create(organization=org, name=course, defaults={'order': 50})
                        level, made = Level.objects.get_or_create(course=c, name=lname, defaults={'monthly_price': g['price'], 'order': 1})
                        levels[(course, lname)] = level
                        if made:
                            report['levels_new'].append(f'{course}: {money(g["price"])}')
                    group.level = level
                    if level is not None and g['price'] in (None, int(level.monthly_price or 0)):
                        group.monthly_price = None
                    elif g['price']:
                        group.monthly_price = g['price']
                        if level is not None:
                            report['price_differs'].append(f"{tag} {g['name']}: faylda {money(g['price'])}, bosqich «{level}» "
                                                           f"{money(level.monthly_price)} — guruh narxi qoldi")
                    if level is None:
                        report['no_level'].append(f"{tag} {g['name']} — narx {money(group.monthly_price)}")
                    new_eff = group.monthly_price or (level.monthly_price if level else None)
                    if not created and int(old_eff or 0) != int(new_eff or 0):
                        report['price_changed'].append(f"{tag} {g['name']}: {money(old_eff)} → {money(new_eff)}")
                    start, minutes = g['start'], g['minutes']
                    if not start:
                        start, minutes = time_from_name(g['name'])
                        if start:
                            report['time_from_name'].append(f"{tag} {g['name']}: {start}, {minutes // 60} soat")
                    days = g['days'] or (days_from_name(g['name']) if data['kind'] == 'junior' else '')
                    if not days or not start:
                        report['no_schedule'].append(f"{tag} {g['name']}: " + ', '.join(x for x, ok in (('kunlar', days), ('vaqt', start)) if not ok))
                    group.weekdays = days
                    group.start_time = datetime.time(*map(int, start.split(':'))) if start else None
                    group.lesson_minutes = (minutes or DEFAULT_MINUTES) if start else None
                    from academics.rooms import normalize as room_name
                    group.room = room_name(g['room'])[:30]
                    if group.room:
                        from academics.models import Room
                        Room.objects.get_or_create(branch=branch, name=group.room)
                    group.save()
                    touched_groups.add(group.pk)
                    if moved_branch:                           # guruh boshqa filialga o'tdi — o'quvchilari ham
                        for s in students.values():
                            if s.group_id == group.pk and s.branch_id != branch.pk:
                                s.branch = branch
                                s.save(update_fields=['branch'])
                    # ustoz(lar)
                    if g['teacher'] and teacher is None:
                        report['group_teacher_missing'].append(f"{tag} {g['name']}: {g['teacher']}")
                    if teacher is not None:
                        subject_name = SUBJECT_OF_COURSE.get(course, 'Ingliz tili')
                        if cs.primary_teaching(group) is None:
                            subject, _ = Subject.objects.get_or_create(name=subject_name)
                            Teaching.objects.create(group=group, subject=subject, teacher=teacher)
                        else:
                            change = cs.assign_teacher(group, teacher)
                            if change:
                                before = change[0].get_full_name() if change[0] else '—'
                                report['teacher_changed'].append(f"{tag} {g['name']}: {before} → {teacher.get_full_name()}")
                        if not teacher.branches.filter(pk=branch.pk).exists():
                            teacher.branches.add(branch)
                    elif not g['teacher'] and data['kind'] == 'template':
                        report['group_no_teacher'].append(f"{tag} {g['name']}")
                    t2 = people.get(g['teacher2'].lower()) if g['teacher2'] else None
                    if t2 is not None:
                        Teaching.objects.get_or_create(group=group, teacher=t2, defaults={'subject': cs.primary_teaching(group).subject})
                    for o in Teaching.objects.filter(group=group, teacher__isnull=False).exclude(teacher__in=[u for u in (teacher, t2) if u]):
                        report['extra_teaching_kept'].append(f"{tag} {g['name']}: {o.teacher.get_full_name()} ({o.subject}) — tizimda bor, faylda yo'q")
                    counts['lessons_created'] += cs.sync_lessons(group)['created']
                    gmap[g['name']] = group

                # ---------------- o'quvchilarni moslash: 1) ID + ism  2) telefon + ism o'xshashligi  3) aniq ism
                rows = data['students']
                resolved = {}

                def ok_candidate(pk):
                    return pk not in left_now

                def take(i, s, how):
                    resolved[i] = (s, how)
                    claimed[s.pk] = (fi, i)

                for i, r in enumerate(rows):
                    s = students.get(r['id']) if r['id'] else None
                    if s is None or s.pk in claimed or not ok_candidate(s.pk):
                        continue
                    sim = similar(f'{s.user.last_name} {s.user.first_name}', f"{r['last']} {r['first']}")
                    same_phone = bool({p[-9:] for p in r['phones']} & {p.phone_digits[-9:] for p in s.parents.all() if p.phone_digits})
                    if sim >= 0.8 or (same_phone and sim >= 0.6):
                        take(i, s, 'id')
                    else:
                        report['id_reused'].append(f"{tag} {r['row']}-qator: ID {s.pk} ({s.user.last_name} {s.user.first_name}) — "
                                                   f"faylda {r['last']} {r['first']}")

                def claimed_name(pk):
                    f, j = claimed[pk]
                    rr = files[f]['students'][j]
                    return f"{rr['last']} {rr['first']}", f, j

                for i, r in enumerate(rows):
                    if i in resolved:
                        continue
                    name = f"{r['last']} {r['first']}"
                    cands = set()
                    for p in r['phones']:
                        cands |= by_phone.get(p[-9:], set())
                    scored = []
                    for pk in cands:
                        if not ok_candidate(pk):
                            continue
                        s = students[pk]
                        sim = similar(f'{s.user.last_name} {s.user.first_name}', name)
                        scored.append((sim + (0.05 if s.branch_id == branch.pk else 0) + (0.1 if not s.has_left else 0), sim, s))
                    scored.sort(key=lambda x: -x[0])
                    done = False
                    for score, sim, s in scored:
                        if sim < 0.78:
                            break
                        if s.pk in claimed:
                            other, f, j = claimed_name(s.pk)
                            if f == fi and similar(other, name) >= 0.9:   # shu bola faylda ikkinchi marta — qo'shimcha guruh
                                rows[j]['extra'] = rows[j]['extra'] + [x for x in [r['group']] + r['extra']
                                                                       if x != rows[j]['group'] and x not in rows[j]['extra']]
                                report['merged_rows'].append(f"{tag} {name}: {r['group']} — qo'shimcha guruh")
                                resolved[i] = (None, 'merged')
                                done = True
                                break
                            continue
                        take(i, s, 'phone')
                        done = True
                        break
                    if done:
                        continue
                    key = norm(name)
                    exact = [students[pk] for pk, n in nname.items() if n == key and pk not in claimed and ok_candidate(pk)]
                    exact.sort(key=lambda s: (s.has_left, s.branch_id != branch.pk))
                    if exact:
                        s = exact[0]
                        has_phone = any(p.phone_digits for p in s.parents.all())
                        if not r['phones'] or not has_phone:
                            take(i, s, 'name')
                        elif s.branch_id == branch.pk and not s.has_left and len([x for x in exact if x.branch_id == branch.pk]) == 1:
                            take(i, s, 'name')
                            report['name_only_match'].append(f"{tag} {name} — telefoni boshqa: faylda {', '.join(r['phones'])}")
                        continue
                    if data['kind'] == 'edutizim':              # yozilishi biroz boshqa (Hashimova/Xoshimova): shu filialda bitta o'xshash
                        near = sorted(((pair_similar(x.user.last_name, x.user.first_name, r['last'], r['first']), x) for x in students.values()
                                       if x.branch_id == branch.pk and x.pk not in claimed and ok_candidate(x.pk)),
                                      key=lambda t: -t[0])
                        if near and near[0][0] >= 0.8 and (len(near) == 1 or near[1][0] < near[0][0] - 0.05):
                            x = near[0][1]
                            take(i, x, 'fuzzy')
                            report['fuzzy_match'].append(f"{tag} {name} ← {x.user.last_name} {x.user.first_name}")

                # ---------------- o'quvchilarni yozish
                for i, r in enumerate(rows):
                    s, how = resolved.get(i, (None, None))
                    if how == 'merged':
                        continue
                    name = f"{r['last']} {r['first']}"
                    label = f'{tag} {name}'
                    main = gmap.get(r['group'])
                    if main is None:
                        report['row_group_unknown'].append(f"{label}: «{r['group']}»")
                        continue
                    want = [main.pk] + [gmap[x].pk for x in r['extra'] if x in gmap and gmap[x].pk != main.pk]
                    for x in r['extra']:
                        if x not in gmap:
                            report['row_group_unknown'].append(f"{label}: qo'shimcha «{x}»")
                    for b in r['bad_phones']:
                        report['bad_phone'].append(f'{label}: {b}')
                    if not r['phones']:
                        report['no_phone'].append(f"{label} ({r['group']})")
                    if s is None:                               # yangi o'quvchi
                        st, state = roster.add_student(main, r['last'], r['first'], [fmt_phone(p) for p in r['phones']],
                                                       datetime.date.fromisoformat(r['birth']) if r['birth'] else None, r['parent'])
                        claimed[st.pk] = (fi, i)
                        affected.add(st.pk)
                        if state != 'new':                      # ism + telefon bo'yicha bor ekan
                            report['dup_found_late'].append(f'{label} — {state}')
                            continue
                        joined = datetime.date.fromisoformat(r['joined']) if r['joined'] else START
                        Student.objects.filter(pk=st.pk).update(joined_on=max(joined, START))
                        rebuild_charges(st)
                        for gid_ in want[1:]:
                            roster.enroll(st, Group.objects.get(pk=gid_))
                        # qo'shimcha guruh: roster.enroll bugungi sanani qo'yadi — fayldagi kelgan sana (kamida 01.12) bo'lishi kerak
                        # (10.12 xatosi: 51 ta ikkinchi fan hisobi 10.12 dan bo'lingan edi)
                        by_group = r.get('joined_by_group') or {}
                        for x in r['extra']:
                            if x in gmap and gmap[x].pk in want[1:]:
                                j = by_group.get(x) or r['joined']
                                j = max(datetime.date.fromisoformat(j), START) if j else START
                                Enrollment.objects.filter(student=st, group=gmap[x], left_on__isnull=True).update(joined_on=j)
                        if want[1:]:
                            rebuild_charges(st)
                        students[st.pk] = st
                        nname[st.pk] = norm(name)
                        counts['students_new'] += 1
                        report['students_new'].append(f"{label} → {gnames(want)}")
                        s = st
                    else:
                        counts['students_matched'] += 1
                        counts[f'match_{how}'] += 1
                        act = actions.get(s.pk)
                        if act:
                            want = [g for g in want if g not in act['removed']]
                            want += [g for g in act['added'] if g not in want and Group.objects.filter(pk=g).exists()]
                            report['teacher_actions_kept'].append(f"{label}: {act['log'][-1]} → guruh(lar): {gnames(want)}")
                        if act and act['admin_left'] and s.has_left:
                            report['admin_left_kept'].append(f"{label} — {act['log'][-1]}; faylda bor, chiqqanicha qoldi")
                            continue
                        before = groups_of(s)
                        if data['kind'] == 'edutizim' and s.group_id in want:        # asosiy guruhi o'zgarmaydi (hisobi shu guruhda)
                            want = [s.group_id] + [g_ for g_ in want if g_ != s.group_id]
                        if not want:
                            if not s.has_left:
                                for e in s.enrollments.filter(left_on__isnull=True):
                                    roster._end(e, today)
                                s.leave()
                                roster.refresh_month(s, REASON)
                            report['teacher_removed_all'].append(f"{label} — ustoz hamma guruhidan chiqargan, chiqqanlarda qoldi")
                            continue
                        if s.has_left:
                            report['restored'].append(f"{label} (chiqqan {s.left_at:%d.%m}) → {gnames(want)}")
                            counts['restored'] += 1
                            s.restore()
                            s.refresh_from_db()
                        u = s.user
                        fields = act['fields'] if act else set()
                        if (u.last_name, u.first_name) != (r['last'], r['first']) and r['last'] and r['first'] \
                                and not fields & {'Familiya', 'Ism'} and data['kind'] != 'edutizim':   # edutizim: bizdagi yozilish qoladi
                            report['renamed'].append(f"{tag} {u.last_name} {u.first_name} → {name}")
                            u.last_name, u.first_name = r['last'][:150], r['first'][:150]
                            u.save(update_fields=['last_name', 'first_name'])
                        if r['birth'] and str(s.birth_date or '') != r['birth'] and "Tug'ilgan sana" not in fields:
                            s.birth_date = datetime.date.fromisoformat(r['birth'])
                            s.save(update_fields=['birth_date'])
                        have = {p.phone_digits[-9:] for p in s.parents.all() if p.phone_digits}
                        wantp = {p[-9:] for p in r['phones']}
                        if wantp and wantp != have and 'Telefon' not in fields:
                            if data['kind'] == 'template':
                                roster.set_parents(s, [fmt_phone(p) for p in r['phones']])
                                counts['phones_set'] += 1
                                report['phones_set'].append(f"{label}: {len(have)} → {len(wantp)} raqam")
                            elif wantp - have:
                                for p in r['phones']:
                                    if p[-9:] not in have:
                                        roster.link_parent(s, fmt_phone(p), r['parent'])
                                counts['phones_added'] += 1
                        cur = groups_of(s)
                        gb = gbranch(cur)
                        keep = [g_ for g_ in cur if gb.get(g_) not in covered]          # masalan Markaz filialidagi guruh
                        if s.group_id and s.group_id in keep:
                            want = [s.group_id] + [g_ for g_ in want if g_ != s.group_id] + [g_ for g_ in keep if g_ not in want and g_ != s.group_id]
                        else:
                            want = want + [g_ for g_ in keep if g_ not in want]
                        maing = Group.objects.get(pk=want[0])
                        promoted = s.group_id != maing.pk and s.enrollments.filter(group=maing, left_on__isnull=True).exists()
                        if s.group_id != maing.pk or s.branch_id != maing.branch_id:
                            s.group, s.branch = maing, maing.branch
                            s.save(update_fields=['group', 'branch'])
                        if promoted:          # qo'shimcha guruhi asosiy bo'ldi: shu oy asosiy hisob shu guruh narxida, ikkinchi hisob bekor
                            from academics.enrollment import absorb_main
                            from billing.services import reprice_main
                            reprice_main(s, today)
                            absorb_main(s, today)
                        open_e = {e.group_id: e for e in s.enrollments.filter(left_on__isnull=True)}
                        for g_, e in open_e.items():
                            if g_ not in want[1:]:
                                roster._end(e, today)
                        for g_ in want[1:]:
                            if g_ not in open_e:
                                e, made = Enrollment.objects.get_or_create(student=s, group_id=g_, defaults={'joined_on': START})
                                if not made and e.left_on:
                                    e.left_on = None
                                    e.save(update_fields=['left_on'])
                        after = groups_of(s)
                        if sorted(before) != sorted(after):
                            counts['groups_changed'] += 1
                            report['moved'].append(f"{label}: {gnames(before)} → {gnames(after)}")
                        joined = datetime.date.fromisoformat(r['joined']) if (r['joined'] and data['kind'] == 'template') else None
                        if data['kind'] == 'edutizim' and r['joined'] and r['joined'] > START.isoformat():
                            joined = datetime.date.fromisoformat(r['joined'])        # dekabrda kelgan — shu kundan
                        if joined and s.joined_on != joined:
                            s.joined_on = joined
                            s.save(update_fields=['joined_on'])
                            rebuild_charges(s)
                            report['joined_changed'].append(f'{label}: {joined:%d.%m.%Y}')
                        roster.refresh_month(s, '')
                    affected.add(s.pk)
                    if data['kind'] == 'template':              # chegirma
                        pct = r['discount'] or 0
                        if pct in SKIP_DISCOUNTS:
                            report['discount_skipped'].append(f"{label}: {pct}% «{r['discount_reason']}» — yozilmadi")
                            continue
                        current = list(StudentDiscount.objects.filter(student=s).select_related('discount'))
                        cur = [a.discount.percent for a in current if a.covers(START)]
                        if (pct and cur != [pct]) or (not pct and cur):
                            StudentDiscount.objects.filter(pk__in=[a.pk for a in current]).delete()
                            if pct:
                                discount, _ = Discount.objects.get_or_create(organization=org, name=f'Chegirma {pct}%',
                                                                             defaults={'percent': pct})
                                StudentDiscount.objects.create(student=s, discount=discount, valid_from=START,
                                                               note=(r['discount_reason'] or 'Markaz Excel')[:200])
                                report['discount_set'].append(f"{label}: {pct}% «{r['discount_reason']}»")
                            else:
                                report['discount_removed'].append(f'{label}: {cur}')
                            recalc_charges(s, START)

            # ---------------- faylda yo'q faol o'quvchilar (fayli kelgan filiallardagi guruhlari bo'yicha) — hamma fayldan keyin
            file_keys = defaultdict(list)
            for pk in claimed:
                file_keys[nname.get(pk)].append(pk)
            for s in list(students.values()):
                if s.pk in claimed or s.has_left:
                    continue
                cur = groups_of(s)
                gb = gbranch(cur)
                mine_cov = [g_ for g_ in cur if gb.get(g_) in covered]
                if not mine_cov and s.branch_id not in covered:
                    continue                                   # Markaz filiali — fayli kelmagan
                tag = f'[{s.branch.name if s.branch_id else "—"}]'
                label = f"{tag} {s.user.last_name} {s.user.first_name} ({gnames(cur)})"
                act = actions.get(s.pk)
                if (act and (act['added'] or act['admin_added'])) or s.user.date_joined >= cutoff:
                    twins = [pk for pk in file_keys.get(nname[s.pk], []) if pk != s.pk]
                    twin = next((pk for pk in twins if set(cur) <= set(groups_of(students[pk]))), None)
                    if twin and not Payment.objects.filter(student=s, voided=False).exists():
                        for e in s.enrollments.filter(left_on__isnull=True):
                            roster._end(e, today)
                        s.leave()
                        roster.refresh_month(s, 'Takror yozuv (Excel bilan birlashtirildi)')
                        left_now.add(s.pk)
                        counts['duplicates_left'] += 1
                        report['duplicates_left'].append(f"{label} — ustoz qayta qo'shgan takror; asosiy yozuv #{twin} qoldi")
                        continue
                    counts['absent_kept'] += 1
                    report['absent_kept_teacher'].append(f"{label} — {(act['log'][-1] if act else 'tizimga keyin qo`shilgan')}")
                    continue
                if Payment.objects.filter(student=s, voided=False).exists():
                    counts['absent_kept'] += 1
                    report['absent_kept_paid'].append(f"{label} — to'lovi bor")
                    continue
                rest = [g_ for g_ in cur if gb.get(g_) not in covered]
                if rest:                                       # boshqa (fayli kelmagan) filialda ham o'qiydi — o'sha qoladi
                    for e in s.enrollments.filter(left_on__isnull=True):
                        if e.group_id in mine_cov or e.group_id == rest[0]:
                            roster._end(e, today)
                    newmain = Group.objects.get(pk=rest[0])
                    s.group, s.branch = newmain, newmain.branch
                    s.save(update_fields=['group', 'branch'])
                    roster.refresh_month(s, REASON)
                    counts['absent_partial'] += 1
                    report['absent_partial'].append(f"{label} → faqat {gnames(rest)}")
                    continue
                for e in s.enrollments.filter(left_on__isnull=True):
                    roster._end(e, today)
                s.leave()
                roster.refresh_month(s, REASON)
                left_now.add(s.pk)
                counts['absent_left'] += 1
                report['absent_left'].append(label)

            # ---------------- faylda yo'q guruhlar: bo'sh va tarixi yo'q — o'chiriladi
            for group in Group.objects.filter(branch_id__in=covered).exclude(pk__in=touched_groups).select_related('branch').order_by('branch__name', 'name'):
                busy = list(Student.objects.filter(group=group, user__is_active=True).select_related('user')) + \
                    [e.student for e in Enrollment.objects.filter(group=group, left_on__isnull=True).select_related('student__user')]
                label = f'[{group.branch.name}] {group.name}'
                if busy:
                    report['groups_not_in_file_busy'].append(label + ': ' + ', '.join(f'{x.user.last_name} {x.user.first_name}' for x in busy[:8]))
                elif _deletable(group):
                    group.delete()
                    report['groups_deleted'].append(label)
                else:
                    report['groups_not_in_file_kept'].append(label + " (bo'sh, tarixi bor)")

            for group in Group.objects.filter(pk__in=touched_groups):
                counts['charges_repriced'] += recalc_current_month(group=group)
            counts['charges_created'] = ensure_charges(sorted(affected))
            counts['parents_new'] = User.objects.filter(role=User.Role.PARENT).count() - parents_before
            for b in branches.values():
                if b.pk in covered:
                    agg = Charge.objects.filter(student__branch=b, month=START, cancelled=False).aggregate(n=Count('id'), amount=Sum('amount'))
                    act = Student.objects.filter(branch=b, user__is_active=True).count()
                    report['summary'].append(f"{b.name}: {act} faol o'quvchi, {Group.objects.filter(branch=b).count()} guruh; "
                                             f"dekabr: {agg['n']} hisob, {money(agg['amount'])} so'm")
            if not commit:
                raise _Rollback
    except _Rollback:
        pass
    report['counts'] = dict(counts)
    return dict(report)


def add_waiting(data, commit=False):
    """edutizim'dagi guruhsiz «yangi» o'quvchilarni «Kutayotganlar»ga qo'shish (deploydan keyin, 2026-12-10).
    Guruhsiz faol o'quvchi ochiladi (hisob yozilmaydi — guruhga joylanganda boshlanadi), ota-ona telefoni biriktiriladi.
    Tashkilotda bor bo'lsa (ism + telefon yoki shu filialda juda o'xshash ism) — ochilmaydi, hisobotda."""
    from django.db import transaction

    from accounts.models import Student, User
    from accounts.student_import import _unique_username
    from billing.services import rebuild_charges
    from journal import roster
    from org.models import Organization
    org = Organization.objects.get(kind='center')
    branch = org.branches.get(name=data['branch'])
    report = defaultdict(list)
    try:
        with transaction.atomic():
            pool = list(Student.objects.filter(branch__organization=org, user__is_active=True, left_at__isnull=True).select_related('user', 'branch'))
            for w in data.get('waiting', []):
                name = f"{w['last']} {w['first']}"
                same = roster.find_same(org, w['last'], w['first'], set(w['phones']))
                if same is None:
                    near = [s for s in pool if pair_similar(s.user.last_name, s.user.first_name, w['last'], w['first']) >= 0.9]
                    same = near[0] if len(near) == 1 else None
                if same is not None:
                    report['exists'].append(f"{name} — tizimda bor: {same.user.last_name} {same.user.first_name} "
                                            f"({same.group.name if same.group_id else 'guruhsiz'}, {same.branch.name if same.branch_id else '—'})")
                    continue
                user = User(username=_unique_username(f"{w['last']}-{w['first']}"), first_name=w['first'][:150], last_name=w['last'][:150],
                            role=User.Role.STUDENT)
                user.set_unusable_password()
                user.save()
                since = datetime.date.fromisoformat(w['since']) if w.get('since') else START
                student = Student.objects.create(user=user, group=None, branch=branch, joined_on=max(since, START))
                for p in w['phones']:
                    roster.link_parent(student, fmt_phone(p))
                rebuild_charges(student)
                pool.append(student)
                report['added'].append(f"{name} ({', '.join(fmt_phone(p) for p in w['phones']) or 'telefonsiz'})")
            if not commit:
                raise _Rollback
    except _Rollback:
        pass
    return dict(report)


def stage_months_between(starts, ends):
    """edutizim bosqich muddati (startsAt..endsAt) → oylar soni (01.10–30.12 → 3)."""
    days = (ends - starts).days + 1
    return max(1, round(days / 30.4))


def set_stage_dates(data, commit=False):
    """edutizim guruhining bosqich sanalarini (startsAt/endsAt) tizimdagi guruhga yozish (2026-12-10).
    Guruh nomi bo'yicha (import nomlarni moslagan), topilmasa — o'quvchilari bo'yicha. Sana allaqachon kiritilgan guruhga tegilmaydi.
    7 oydan uzun muddat — boshlanish yili xato kiritilgan (prodda 4 guruh: 01.10.2025, ochilgan 2026-10): tugash sanasi saqlanadi,
    bosqich darajaning odatdagi muddati (3 oy) deb olinadi. Bunday va tugashi edutizim'dan 7 kundan ko'p farq qilganlar — «check»."""
    from django.db import transaction

    from academics.models import Group
    from academics.stages import add_months
    from org.models import Organization
    org = Organization.objects.get(kind='center')
    branch = org.branches.get(name=data['branch'])
    by_name = {g.name: g for g in Group.objects.filter(branch=branch)}
    match_groups(data, branch)
    report = defaultdict(list)
    try:
        with transaction.atomic():
            for g in data['groups']:
                grp = by_name.get(g['name']) or (Group.objects.filter(pk=g['id'], branch=branch).first() if g.get('id') else None)
                if grp is None:
                    report['not_found'].append(g['name'])
                    continue
                if not (g.get('starts') and g.get('ends')):
                    report['no_dates'].append(grp.name)
                    continue
                starts, ends = datetime.date.fromisoformat(g['starts']), datetime.date.fromisoformat(g['ends'])
                months, fixed = stage_months_between(starts, ends), False
                if months > 7:
                    months = grp.level.duration_months if grp.level_id else 3
                    starts, fixed = add_months(ends.replace(day=1), 1 - months), True       # 30.12 → 01.10
                if grp.stage_started_on:
                    report['kept'].append(f'{grp.name}: {grp.stage_started_on:%d.%m.%Y} (o\'zgarmadi)')
                    continue
                grp.stage_started_on, grp.stage_months = starts, months
                grp.save(update_fields=['stage_started_on', 'stage_months'])
                end = add_months(starts, months) - datetime.timedelta(days=1)
                line = f'{grp.name}: {starts:%d.%m.%Y} – {end:%d.%m.%Y} ({months} oy)'
                if fixed:
                    line += f" — edutizim'da {g['starts']} dan (yili xato?)"
                elif abs((end - ends).days) > 7:
                    line += f" — edutizim'da tugashi {ends:%d.%m.%Y}"
                report['check' if fixed or abs((end - ends).days) > 7 else 'set'].append(line)
            if not commit:
                raise _Rollback
    except _Rollback:
        pass
    return dict(report)
