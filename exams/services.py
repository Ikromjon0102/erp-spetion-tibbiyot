"""Maktab imtihonlari: imtihon kunlari (har 2 haftada shanba), ustoz varaqlari, tasdiqlash, ota-ona dinamikasi va hisobot."""
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import MAX_QUESTIONS, ExamDay, ExamResult, ExamSheet

FIRST_DAY = date(2026, 12, 12)       # birinchi imtihon kuni (shanba); keyingilari har 14 kunda
EVERY = 14
DEADLINE_AFTER = timedelta(days=2)   # shanba → dushanba
DEADLINE_TIME = time(17, 0)
SCHOOL = 'school'
QUARTER_DEADLINE = time(19, 0)       # chorak imtihoni: odatda oxirgi kuni 19:00 gacha (2026-12-25), zavuch o'zgartiradi
QUARTER_GAP = timedelta(days=7)      # chorak imtihoniga shuncha yaqin rejali oddiy imtihon ochilmaydi
ONLINE_GRADES = (8, 9, 10)


class ExamError(Exception):
    pass


def default_deadline(day):
    return timezone.make_aware(datetime.combine(day + DEADLINE_AFTER, DEADLINE_TIME))


def last_scheduled(today):
    """Bugungi yoki undan oldingi eng yaqin rejali imtihon kuni (birinchi kundan oldin — None)."""
    if today < FIRST_DAY:
        return None
    return FIRST_DAY + timedelta(days=(today - FIRST_DAY).days // EVERY * EVERY)


def ensure_day(org, today=None):
    """Rejali imtihon kunini yaratib qo'yadi (faqat eng yaqini; o'tganlari to'ldirilmaydi). Zavuch bekor qilgan kun qayta tiklanmaydi."""
    if org is None or org.kind != SCHOOL:
        return None
    d = last_scheduled(today or timezone.localdate())
    if d is None:
        return None
    if ExamDay.objects.filter(organization=org, quarter__isnull=False, cancelled=False,
                              date__lte=d + QUARTER_GAP, end_date__gte=d - QUARTER_GAP).exists():
        return ExamDay.objects.filter(organization=org, date=d).first()      # chorak imtihoni yaqin — oddiysi yangidan ochilmaydi
    day, _ = ExamDay.objects.get_or_create(organization=org, date=d, defaults={'deadline': default_deadline(d)})
    return day


def grades_of(name):
    """Sinf nomidagi raqamlar: «10-Huquq» → [10], «8-9-Huquq» → [8, 9], «7-Red» → [7]."""
    import re
    m = re.match(r'\s*(\d+(?:\s*-\s*\d+)*)', name)
    return [int(x) for x in re.findall(r'\d+', m.group(1))] if m else []


def takes_online(name):
    """8–10-sinfmi — formadagi «8–10-sinflarni belgilash» tugmasi uchun (Asosiyda ular platformada, Tibbiyotda hamma qog'ozda; 2026-12-25)."""
    return any(g in ONLINE_GRADES for g in grades_of(name))


def school_groups(org):
    from academics.models import Group
    qs = Group.objects.filter(branch__organization=org, branch__is_active=True, teachings__isnull=False).distinct()
    return sorted(qs, key=lambda g: _natural(g.name))


def quarter_now(today):
    return {9: 1, 10: 1, 11: 2, 12: 2, 1: 3, 2: 3, 3: 3}.get(today.month, 4)


def quarter_deadline(end):
    return timezone.make_aware(datetime.combine(end, QUARTER_DEADLINE))


@transaction.atomic
def save_quarter(org, quarter, start, end, online_ids, deadline=None, day=None):
    """Chorak imtihonini ochadi (day=None) yoki tahrirlaydi. Oraliqdagi natijasiz oddiy imtihon kunlari olib tashlanadi."""
    if quarter not in (1, 2, 3, 4):
        raise ExamError('Chorakni tanlang')
    if end < start:
        raise ExamError("Oxirgi kun boshlanishidan oldin bo'lmasin")
    if (end - start).days > 31:
        raise ExamError("Chorak imtihoni 31 kundan uzun bo'lmaydi — sanalarni tekshiring")
    others = ExamDay.objects.filter(organization=org).exclude(pk=day.pk if day else None)
    if others.filter(quarter__isnull=False, cancelled=False, date__lte=end, end_date__gte=start).exists():
        raise ExamError('Shu kunlarda chorak imtihoni allaqachon ochilgan')
    # natijasi yo'q kunlar (oddiy yoki bekor qilingan chorak) o'rnini chorak oladi
    others.filter(Q(quarter__isnull=True) | Q(cancelled=True), date__range=(start, end), sheets__isnull=True, approved_at__isnull=True).delete()
    # yaqin orada o'zi ochilgan rejali kun (natijasiz) ham kerak emas
    for d in others.filter(quarter__isnull=True, cancelled=False, date__range=(start - QUARTER_GAP, end + QUARTER_GAP), sheets__isnull=True, approved_at__isnull=True):
        if (d.date - FIRST_DAY).days % EVERY == 0:
            d.delete()
    if others.filter(date=start).exists():
        raise ExamError(f'{start:%d.%m.%Y} da natijasi kiritilgan boshqa imtihon bor — boshqa boshlanish kunini tanlang')
    online = [g for g in school_groups(org) if g.pk in online_ids]
    if day is not None:
        busy = day.sheets.filter(group__in=online).select_related('group').first()
        if busy:
            raise ExamError(f"{busy.group.name} uchun qog'oz natija kiritilgan — uni platformaga belgilab bo'lmaydi")
    else:
        day = ExamDay(organization=org)
    day.quarter, day.date, day.end_date = quarter, start, end
    day.deadline = deadline or quarter_deadline(end)
    day.save()
    day.online_groups.set(online)
    return day


def is_open(day, now=None):
    """Ustoz kirita oladimi: tasdiqlanmagan, bekor qilinmagan, imtihon kuni kelgan va muddat o'tmagan."""
    now = now or timezone.now()
    return not day.approved and not day.cancelled and day.date <= timezone.localtime(now).date() and now <= day.deadline


def teacher_school_orgs(user):
    from org.models import Organization
    return Organization.objects.filter(kind=SCHOOL, branches__groups__teachings__teacher=user, branches__is_active=True).distinct()


def open_days_for(user, now=None):
    days = []
    for org in teacher_school_orgs(user):
        ensure_day(org, timezone.localtime(now).date() if now else None)
        days += [d for d in ExamDay.objects.filter(organization=org, cancelled=False, approved_at__isnull=True) if is_open(d, now)]
    return sorted(days, key=lambda d: d.date)


def teacher_pairs(user, day):
    """Ustoz shu imtihon kunida kiritadigan (sinf, fan) juftlari — o'zi dars beradiganlari."""
    from academics.models import Teaching
    seen, out = set(), []
    qs = (Teaching.objects.filter(teacher=user, group__branch__organization=day.organization, group__branch__is_active=True)
          .exclude(group__in=day.online_groups.all())
          .select_related('group', 'subject').order_by('group__name', 'subject__name'))
    for t in qs:
        key = (t.group_id, t.subject_id)
        if key not in seen:
            seen.add(key)
            out.append((t.group, t.subject))
    return sorted(out, key=lambda p: (_natural(p[0].name), p[1].name))


def _natural(name):
    import re
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', name)]


def can_enter(user, day, group, subject):
    from academics.models import Teaching
    if day.online_groups.filter(pk=group.pk).exists():
        return False
    return Teaching.objects.filter(teacher=user, group=group, subject=subject, group__branch__organization=day.organization).exists()


def students_of(group):
    from academics.enrollment import members
    return list(members(group).filter(user__is_active=True).select_related('user').order_by('user__last_name', 'user__first_name'))


def read_marks(post, students):
    """Formadan: {'questions': n, 'rows': {student_id: (correct|None, absent)}}. Xato bo'lsa ExamError."""
    try:
        questions = int((post.get('questions') or '').strip())
    except ValueError:
        raise ExamError('Savollar sonini kiriting')
    if not 1 <= questions <= MAX_QUESTIONS:
        raise ExamError(f'Savollar soni 1 dan {MAX_QUESTIONS} gacha bo\'lishi kerak')
    rows = {}
    for s in students:
        absent = bool(post.get(f'a_{s.pk}'))
        raw = (post.get(f'c_{s.pk}') or '').strip()
        if absent:
            rows[s.pk] = (None, True)
            continue
        if not raw:
            continue
        if not raw.isdigit():
            raise ExamError(f"{s.user.last_name} {s.user.first_name}: son kiriting")
        correct = int(raw)
        if correct > questions:
            raise ExamError(f"{s.user.last_name} {s.user.first_name}: {correct} ta — savollar sonidan ({questions}) ko'p")
        rows[s.pk] = (correct, False)
    return {'questions': questions, 'rows': rows}


@transaction.atomic
def save_sheet(day, group, subject, marks, user):
    sheet, _ = ExamSheet.objects.get_or_create(day=day, group=group, subject=subject,
                                               defaults={'questions': marks['questions'], 'entered_by': user})
    sheet.questions, sheet.entered_by = marks['questions'], user
    sheet.save()
    sheet.results.exclude(student_id__in=marks['rows'].keys()).delete()
    for sid, (correct, absent) in marks['rows'].items():
        ExamResult.objects.update_or_create(sheet=sheet, student_id=sid, defaults={'correct': correct, 'absent': absent})
    return sheet


def sheet_stats(sheet, results=None):
    results = list(sheet.results.all()) if results is None else results
    pcts = [round(100 * r.correct / sheet.questions) for r in results if not r.absent and r.correct is not None]
    return {'entered': len(results), 'absent': sum(1 for r in results if r.absent),
            'avg': round(sum(pcts) / len(pcts)) if pcts else None}


def day_report(day):
    """Panel: sinflar bo'yicha varaqlar va kiritilmagan fanlar (sinfdagi dars biriktirishlaridan)."""
    from academics.models import Teaching
    sheets = list(day.sheets.select_related('group', 'subject', 'entered_by').prefetch_related('results'))
    by_group = defaultdict(list)
    for sh in sheets:
        by_group[sh.group_id].append(sh)
    online = set(day.online_groups.values_list('pk', flat=True))
    out = []
    for g in school_groups(day.organization):
        if g.pk in online:
            continue
        rows = []
        for sh in by_group.get(g.pk, []):
            st = sheet_stats(sh, list(sh.results.all()))
            rows.append({'sheet': sh, 'total': None, **st})
        done = {sh.subject_id for sh in by_group.get(g.pk, [])}
        missing = sorted({(t.subject.name, t.teacher.get_full_name() if t.teacher else '')
                          for t in Teaching.objects.filter(group=g).select_related('subject', 'teacher') if t.subject_id not in done})
        n = len(students_of(g))
        for r in rows:
            r['total'] = n
        out.append({'group': g, 'rows': rows, 'missing': missing, 'students': n})
    return out


def approve(day, user):
    if day.cancelled:
        raise ExamError("Bu kun imtihon bo'lmagan deb belgilangan")
    if not day.sheets.exists():
        raise ExamError('Hali hech qanday natija kiritilmagan')
    day.approved_at, day.approved_by = timezone.now(), user
    day.save(update_fields=['approved_at', 'approved_by'])


def unapprove(day):
    day.approved_at, day.approved_by = None, None
    day.save(update_fields=['approved_at', 'approved_by'])


# ---------------------------------------------------------------- ota-ona

def _class_avgs(sheet_ids):
    avgs = {}
    for sh in ExamSheet.objects.filter(pk__in=sheet_ids).prefetch_related('results'):
        avgs[sh.pk] = sheet_stats(sh, list(sh.results.all()))['avg']
    return avgs


def student_points(student):
    """Tasdiqlangan imtihonlardagi natijalari (kelmaganlari tashlanadi), sana bo'yicha."""
    results = list(ExamResult.objects.filter(student=student, sheet__day__approved_at__isnull=False, sheet__day__cancelled=False,
                                             absent=False, correct__isnull=False)
                   .select_related('sheet__day', 'sheet__subject').order_by('sheet__day__date', 'sheet__subject__name'))
    avgs = _class_avgs({r.sheet_id for r in results})
    return [{'date': r.sheet.day.date.isoformat(), 'subject_name': r.sheet.subject.name, 'quarter': r.sheet.day.quarter,
             'exam_title': f"{f'{r.sheet.day.quarter}-chorak imtihoni' if r.sheet.day.quarter else 'Imtihon'} (qog'ozda) — {r.correct}/{r.sheet.questions}",
             'percent': r.percent, 'class_percent': avgs.get(r.sheet_id), 'provisional': False,
             'correct': r.correct, 'questions': r.sheet.questions} for r in results]


def latest_for_student(student):
    """Oxirgi tasdiqlangan imtihon kuni natijalari: {'title', 'date', 'rows': [{subject, correct, questions, percent, absent}], 'correct', 'questions'}."""
    last = (ExamDay.objects.filter(sheets__results__student=student, approved_at__isnull=False, cancelled=False)
            .order_by('-date').first())
    if last is None:
        return None
    results = list(ExamResult.objects.filter(student=student, sheet__day=last)
                   .select_related('sheet__subject').order_by('sheet__subject__name'))
    rows = [{'subject': r.sheet.subject.name, 'correct': r.correct, 'questions': r.sheet.questions, 'percent': r.percent, 'absent': r.absent}
            for r in results]
    done = [r for r in rows if not r['absent'] and r['correct'] is not None]
    total_q = sum(r['questions'] for r in done)
    total_c = sum(r['correct'] for r in done)
    return {'title': last.title, 'date': last.date, 'rows': rows, 'correct': total_c, 'questions': total_q,
            'percent': round(100 * total_c / total_q) if total_q else None}


def dynamics(points, base=None):
    """Exam platformasi dinamikasi formatida (`templates/app/child.html` grafigi): platforma ma'lumoti bo'lsa unga qo'shiladi."""
    if not points:
        return base
    pts = sorted(list((base or {}).get('points') or []) + points, key=lambda p: p['date'])
    by_subject = defaultdict(list)
    for p in pts:
        by_subject[p['subject_name']].append(p['percent'])
    subjects = [{'subject_name': name, 'current_percent': v[-1], 'delta': (v[-1] - v[-2]) if len(v) > 1 else None}
                for name, v in sorted(by_subject.items())]
    dates = sorted({p['date'] for p in pts})

    def avg(day, key):
        vals = [p[key] for p in pts if p['date'] == day and p.get(key) is not None]
        return sum(vals) / len(vals) if vals else None
    cur = avg(dates[-1], 'percent')
    prev = avg(dates[-2], 'percent') if len(dates) > 1 else None
    out = dict(base or {})
    out.update({'points': pts, 'subjects': subjects,
                'overall': {'current_percent': cur, 'delta': (cur - prev) if prev is not None else None,
                            'class_percent': avg(dates[-1], 'class_percent'), 'exams_count': len(dates)}})
    out['quarters'] = _quarters(points, (base or {}).get('quarters') or [])
    return out


def _quarters(points, base):
    """«Choraklar bo'yicha» ustunlari: qog'ozdagi chorak imtihoni o'sha chorak uchun platforma foizi o'rniga olinadi (faqat oxirgi o'quv yili)."""
    last = date.fromisoformat(max(p['date'] for p in points))
    year_start = date(last.year if last.month >= 9 else last.year - 1, 9, 1).isoformat()
    paper = defaultdict(list)
    for p in points:
        if p.get('quarter') and p['date'] >= year_start:
            paper[p['quarter']].append(p['percent'])
    if not paper:
        return base
    by_number = {q['number']: q for q in base}
    for n, v in paper.items():
        by_number[n] = {**by_number.get(n, {}), 'number': n, 'percent': sum(v) / len(v)}
    return [by_number[n] for n in sorted(by_number)]


# ---------------------------------------------------------------- Excel

def xlsx(day):
    """Imtihon kuni natijalari: har sinf — alohida varaq (o'quvchi × fan: to'g'ri/savol va foiz, jami)."""
    from io import BytesIO

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    wb.remove(wb.active)
    sheets = list(day.sheets.select_related('group', 'subject').prefetch_related('results'))
    by_group = defaultdict(list)
    for sh in sheets:
        by_group[sh.group].append(sh)
    head_fill, bold = PatternFill('solid', fgColor='E8ECF2'), Font(bold=True)
    for group in sorted(by_group, key=lambda g: _natural(g.name)):
        subs = sorted(by_group[group], key=lambda s: s.subject.name)
        ws = wb.create_sheet(group.name[:31].replace('/', '-'))
        ws.append([f"{day.organization.name} — {group.name}, {day.title}"])
        ws['A1'].font = Font(size=13, bold=True)
        ws.append([])
        ws.append(['№', "O'quvchi"] + [f'{s.subject.name} ({s.questions})' for s in subs] + ['Jami', '%'])
        for c in ws[3]:
            c.font, c.fill, c.alignment = bold, head_fill, Alignment(horizontal='center', wrap_text=True)
        res = {s.pk: {r.student_id: r for r in s.results.all()} for s in subs}
        for i, st in enumerate(students_of(group), 1):
            cells, tc, tq = [], 0, 0
            for s in subs:
                r = res[s.pk].get(st.pk)
                if r is None:
                    cells.append('')
                elif r.absent:
                    cells.append('kelmadi')
                else:
                    cells.append(r.correct)
                    tc, tq = tc + r.correct, tq + s.questions
            ws.append([i, f'{st.user.last_name} {st.user.first_name}'.strip()] + cells + [tc if tq else '', round(100 * tc / tq) if tq else ''])
        ws.append([])
        ws.append(['', "Sinf o'rtachasi, %"] + [sheet_stats(s, list(s.results.all()))['avg'] or '' for s in subs])
        ws.column_dimensions['A'].width = 5
        ws.column_dimensions['B'].width = 32
    if not wb.sheetnames:
        wb.create_sheet('Natija yo\'q')
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
