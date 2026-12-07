"""Davomat nazorati: tanlangan davrda qaysi ustoz qaysi darslarda davomat olmagan.

Qoidalar:
  * Dars shu kuni jadvalda bo'lgan bo'lishi kerak (`Lesson.on_date_q`: jadvalga kirgan/chiqqan sana) va guruhida o'quvchi bo'lsin.
  * Yakshanba va belgilangan dam olish kunlari (`org.Holiday`) hisobga olinmaydi. Sinov (demo) ustozlarning darslari hisobga olinmaydi.
  * Filialda bu kuni BIRORTA darsda davomat olinmagan o'tgan kun — dam olish/bayram deb hisoblanadi va o'tkazib yuboriladi
    (ro'yxatda alohida ko'rsatiladi). Filialda tizimdan foydalanish boshlanmagan kunlar (birinchi davomatdan oldin) ham.
  * Bugungi kun: boshlangan darslar (yoki «faqat tugaganlar»).
"""
from collections import defaultdict
from datetime import timedelta

from django.db.models import Min, Q

from academics.models import Lesson
from journal.models import Attendance
from org.holidays import off_orgs
from org.scope import scope_via_group

MAX_DAYS = 92
WEEKDAYS = ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba']


def _lessons(user, branch_id=None, teacher_id=None):
    qs = (Lesson.objects.filter(Q(teaching__group__students__isnull=False) |
                                Q(teaching__group__enrollments__left_on__isnull=True, teaching__group__enrollments__isnull=False))
          .exclude(teaching__teacher__is_demo=True)
          .select_related('teaching__group__branch__organization', 'teaching__subject', 'teaching__teacher').distinct())
    if user is not None:
        qs = scope_via_group(qs, user, 'teaching__group')
    if branch_id:
        qs = qs.filter(teaching__group__branch_id=branch_id)
    if teacher_id:
        qs = qs.filter(teaching__teacher_id=teacher_id)
    return qs


def lessons_on(day, user=None, branch_id=None, teacher_id=None):
    if day.weekday() > 5:
        return Lesson.objects.none()
    qs = _lessons(user, branch_id, teacher_id).filter(Lesson.on_date_q(day), weekday=day.weekday())
    off = off_orgs(day)                      # belgilangan dam olish kuni (org.Holiday)
    return qs.exclude(teaching__group__branch__organization__in=off) if off else qs


def build(user, start, end, now, branch_id=None, teacher_id=None, finished_only=False):
    """{'teachers': [...], 'total', 'taken', 'missing', 'skipped': [(sana, filial)], 'rows': [olinmagan darslar]}."""
    today = now.date()
    end = min(end, today)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)] if start <= end else []
    days = [d for d in days if d.weekday() <= 5]

    taken = set(Attendance.objects.filter(date__range=(start, end)).values_list('lesson_id', 'date').distinct()) if days else set()
    branch_days = set(Attendance.objects.filter(date__range=(start, end))
                      .values_list('lesson__teaching__group__branch_id', 'date').distinct()) if days else set()
    first_use = dict(Attendance.objects.values('lesson__teaching__group__branch_id').annotate(d=Min('date'))
                     .values_list('lesson__teaching__group__branch_id', 'd'))

    by_teacher = defaultdict(lambda: {'missing': [], 'total': 0})
    total = done = 0
    skipped = set()
    for day in days:
        for lesson in lessons_on(day, user, branch_id, teacher_id):
            branch = lesson.teaching.group.branch_id
            if day < today:
                if first_use.get(branch) is None or day < first_use[branch]:
                    continue                                   # filial hali tizimdan foydalanmagan
                if (branch, day) not in branch_days:
                    skipped.add((day, lesson.teaching.group.branch))
                    continue                                   # butun filialda davomat yo'q — dam olish kuni
            elif (lesson.end if finished_only else lesson.start) > now.time():
                continue                                       # bugungi dars hali boshlanmagan (tugamagan)
            teacher = lesson.teaching.teacher
            entry = by_teacher[teacher.pk if teacher else None]
            entry['teacher'] = teacher
            entry['total'] += 1
            total += 1
            if (lesson.id, day) in taken:
                done += 1
            else:
                entry['missing'].append({'date': day, 'weekday': WEEKDAYS[day.weekday()], 'lesson': lesson,
                                         'group': lesson.teaching.group, 'subject': lesson.teaching.subject})

    teachers = []
    for entry in by_teacher.values():
        if not entry['missing']:
            continue
        entry['missing'].sort(key=lambda r: (r['date'], r['lesson'].start), reverse=True)
        entry['count'] = len(entry['missing'])
        entry['pct'] = round(100 * (entry['total'] - entry['count']) / entry['total']) if entry['total'] else 100
        teachers.append(entry)
    teachers.sort(key=lambda e: (-e['count'], e['pct'], str(e['teacher'] or '')))
    rows = [dict(r, teacher=e['teacher']) for e in teachers for r in e['missing']]
    return {'teachers': teachers, 'total': total, 'taken': done, 'missing': total - done, 'rows': rows,
            'pct': round(100 * done / total) if total else None,
            'skipped': sorted(skipped, key=lambda x: (x[0], str(x[1]))), 'start': start, 'end': end}
