"""Davomat jurnali (rahbariyat uchun, 2026-12-10): bir sinf/guruhning bir oylik davomati — qatorlarda o'quvchilar, ustunlarda kunlar.

Maktabda bir kunda bir necha dars bo'ladi, shuning uchun katakda kun xulosasi:
  ✓ hamma darsda bor · K kelgan, lekin kamida bittasida kechikkan · ✗ hech birida yo'q · S hammasi sababli · 4/6 qisman
  (6 tadan 4 tasida bor). Bo'sh katak — o'sha kuni bu o'quvchiga davomat yozilmagan.
Fan tanlansa — faqat shu fan darslari. Ustunlar: guruhning jadvalda darsi bo'lgan yoki davomat yozilgan kunlari
(yakshanba va tashkilot dam olish kunlari — davomat bo'lmasa — chiqmaydi). Qatorlar: guruhning hozirgi o'quvchilari va shu oyda
davomati yozilgan, keyin chiqib ketganlar."""
import calendar
import re
from collections import defaultdict
from datetime import date

from academics.enrollment import member_ids
from academics.models import Lesson, Teaching
from accounts.models import Student
from journal.models import Attendance
from org.holidays import between

DAY_ABBR = ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya']
LEGEND = [('✓', "hamma darsda bor"), ('K', "kechikkan"), ('✗', "kelmagan"), ('S', "sababli"), ('4/6', "qisman: 6 darsdan 4 tasida bor")]
P, L, E, A = (Attendance.Status.PRESENT, Attendance.Status.LATE, Attendance.Status.EXCUSED, Attendance.Status.ABSENT)


def natural(name):
    m = re.match(r'\s*(\d+)', name)
    return (int(m.group(1)) if m else 999, name)


def parse_month(value, today):
    """'2026-12' → date(2026, 12, 1); noto'g'ri yoki kelajak oy — joriy oy."""
    try:
        y, m = (int(x) for x in (value or '').split('-'))
        month = date(y, m, 1)
    except (TypeError, ValueError):
        return today.replace(day=1)
    return min(month, today.replace(day=1))


def _scheduled(lesson, day):
    """Dars shu kuni jadvalda bo'lganmi (`Lesson.on_date_q` ning Python ko'rinishi, hafta kuni bilan)."""
    if lesson.weekday != day.weekday():
        return False
    if lesson.valid_from and lesson.valid_from > day:
        return False
    if lesson.active:
        return lesson.valid_to is None or lesson.valid_to >= day
    return lesson.valid_to is not None and lesson.valid_to >= day


def cell(counts):
    """Bir kunlik holatlar soni → (belgi, css klassi)."""
    counts = defaultdict(int, counts)
    n = sum(counts.values())
    if not n:
        return '', ''
    came = counts[P] + counts[L]
    if came == n:
        return ('K', 'late') if counts[L] else ('✓', 'ok')
    if counts[E] == n:
        return 'S', 'exc'
    if counts[A] + counts[E] == n:
        return ('✗', 'bad') if counts[A] else ('S', 'exc')
    return f'{came}/{n}', 'part'


def build(group, month, today, subject_id=None):
    end = month.replace(day=calendar.monthrange(month.year, month.month)[1])
    last = min(end, today)
    teachings = Teaching.objects.filter(group=group)
    if subject_id:
        teachings = teachings.filter(subject_id=subject_id)
    lessons = list(Lesson.objects.filter(teaching__in=teachings))
    records = list(Attendance.objects.filter(lesson__teaching__in=teachings, date__gte=month, date__lte=last)
                   .values_list('student_id', 'date', 'status'))
    off = set()
    org_id = group.branch.organization_id if group.branch_id else None
    if org_id:
        for h in between([org_id], month, last):
            d = max(h.start, month)
            while d <= min(h.end, last):
                off.add(d)
                d = date.fromordinal(d.toordinal() + 1)
    marked = {d for _, d, _ in records}
    days = []
    for i in range(1, last.day + 1):
        d = month.replace(day=i)
        planned = sum(1 for les in lessons if _scheduled(les, d))
        if d in marked or (planned and d.weekday() != 6 and d not in off):
            days.append({'date': d, 'day': d.day, 'wd': DAY_ABBR[d.weekday()], 'planned': planned, 'taken': d in marked})

    by_student = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    for sid, d, status in records:
        by_student[sid][d][status] += 1
    current = member_ids(group)
    students = (Student.objects.filter(pk__in=current | set(by_student)).select_related('user')
                .order_by('user__last_name', 'user__first_name'))
    rows = []
    for s in students:
        per_day = by_student.get(s.pk, {})
        tot = defaultdict(int)
        for counts in per_day.values():
            for k, v in counts.items():
                tot[k] += v
        n = sum(tot.values())
        rows.append({
            'student': s, 'name': f'{s.user.last_name} {s.user.first_name}'.strip(), 'gone': s.pk not in current,
            'cells': [cell(per_day.get(d['date'], {})) for d in days],
            'present': tot[P], 'late': tot[L], 'excused': tot[E], 'absent': tot[A], 'total': n,
            'pct': round(100 * (tot[P] + tot[L]) / n) if n else None,
        })
    all_n = sum(r['total'] for r in rows)
    came = sum(r['present'] + r['late'] for r in rows)
    return {'group': group, 'month': month, 'days': days, 'rows': rows, 'subject_id': subject_id,
            'pct': round(100 * came / all_n) if all_n else None, 'records': all_n,
            'not_taken': sum(1 for d in days if not d['taken'])}


def xlsx(data, subject_name=''):
    from io import BytesIO

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    fills = {'ok': 'DCFCE7', 'late': 'FEF3C7', 'bad': 'FEE2E2', 'exc': 'E0E7FF', 'part': 'FFEDD5'}
    wb = Workbook()
    ws = wb.active
    ws.title = 'Davomat'
    title = f"{data['group'].name} — {data['month']:%m.%Y} davomati" + (f' ({subject_name})' if subject_name else '')
    ws.append([title])
    ws['A1'].font = Font(size=14, bold=True)
    ws.append(['Belgilar: ' + '; '.join(f'{a} — {b}' for a, b in LEGEND)])
    ws.append([])
    head = ['№', "O'quvchi"] + [f"{d['day']} {d['wd']}" for d in data['days']] + ['Keldi', 'Kechikdi', 'Sababli', 'Kelmadi', '%']
    ws.append(head)
    for i, r in enumerate(data['rows'], 1):
        ws.append([i, r['name'] + (' (chiqqan)' if r['gone'] else '')] + [c[0] for c in r['cells']]
                  + [r['present'], r['late'], r['excused'], r['absent'], r['pct'] if r['pct'] is not None else ''])
        for j, (_, cls) in enumerate(r['cells']):
            if cls:
                ws.cell(row=ws.max_row, column=3 + j).fill = PatternFill('solid', fgColor=fills[cls])
    bold = Font(bold=True)
    for c in ws[4]:
        c.font, c.alignment = bold, Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.fill = PatternFill('solid', fgColor='E8ECF2')
    ws.column_dimensions['A'].width = 5
    ws.column_dimensions['B'].width = 32
    for col in range(3, len(head) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 6 if col < 3 + len(data['days']) else 9
        for row in ws.iter_rows(min_row=5, min_col=col, max_col=col):
            row[0].alignment = Alignment(horizontal='center')
    ws.freeze_panes = 'C5'
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
