"""Ustoz ilovasi: «Mening sinfim» (2026-12-18, founder).

- Maktab: sinf rahbari (`Group.class_teacher`) o'z sinfining umumiy ko'rsatkichlarini ko'radi — bugun kim keldi (Face ID), shu oy
  davomati (barcha darslar), baholar (fanlar bo'yicha o'rtacha), ko'p kelmagan / bahosi past o'quvchilar, ota-ona telefonlari.
- O'quv markaz va bog'cha: guruhda dars beradigan ustoz o'z guruhi o'quvchilarini telefonlari bilan ko'radi (founder: «ustozlar
  darsga kiradigan o'quvchilarining nomerini ko'rishi kerak»)."""
from collections import Counter, defaultdict

from django.db.models import Q
from django.http import Http404
from django.shortcuts import render
from django.utils import timezone

from academics.enrollment import members
from academics.models import Group, Lesson
from accounts.permissions import role_required
from journal.models import Attendance, Grade

LOW_GRADE = 3.5
MANY_ABSENT = 3          # butun kun kelmagan kunlar (maktabda bir kunda bir necha dars — darslar emas, kunlar sanaladi)
LOW_RATE = 85            # oylik davomat foizi shundan past bo'lsa — belgi


def my_class_groups(user):
    """Ustoz ko'ra oladigan sinf/guruhlar: sinf rahbari bo'lganlari + markaz/bog'chada dars beradiganlari."""
    return (Group.objects.filter(Q(class_teacher=user) |
                                 Q(teachings__teacher=user, branch__organization__kind__in=['center', 'kindergarten']))
            .select_related('branch__organization').distinct())


def _phones(student):
    out = []
    for p in student.parents.all():
        if p.phone and p.phone not in out:
            out.append(p.phone)
    if not out and student.user.phone:
        out.append(student.user.phone)
    return out


@role_required('teacher')
def class_page(request, gid):
    group = my_class_groups(request.user).filter(pk=gid).first()
    if group is None:
        raise Http404
    today = timezone.localdate()
    month = today.replace(day=1)
    school = group.branch.organization.kind == 'school' if group.branch_id else True
    students = list(members(group).filter(user__is_active=True).select_related('user').prefetch_related('parents')
                    .order_by('user__last_name', 'user__first_name'))
    ids = [s.pk for s in students]
    att = defaultdict(Counter)
    days = defaultdict(lambda: defaultdict(set))         # {o'quvchi: {sana: {holatlar}}}
    for sid, st, d in Attendance.objects.filter(student_id__in=ids, lesson__teaching__group=group, date__gte=month, date__lte=today) \
            .values_list('student_id', 'status', 'date'):
        att[sid][st] += 1
        days[sid][d].add(st)
    today_marks = dict(Attendance.objects.filter(student_id__in=ids, lesson__teaching__group=group, date=today)
                       .values_list('student_id', 'status'))
    grades, subj = defaultdict(list), defaultdict(list)
    if school:
        for sid, score, name in Grade.objects.filter(student_id__in=ids, teaching__group=group, date__gte=month, date__lte=today) \
                .values_list('student_id', 'score', 'teaching__subject__name'):
            grades[sid].append(score)
            subj[name].append(score)
    came_today = set()
    terminal = False
    if school and group.branch_id:
        from access.models import Device
        from access.services import scans_on
        terminal = Device.objects.filter(branch_id=group.branch_id, is_active=True).exists()
        if terminal:
            came_today = set(scans_on(today).filter(student_id__in=ids).values_list('student_id', flat=True))
    from accounts.models import Student
    from tgbot.services import bot_url, linked_parent_ids, parent_guide
    tg = set(Student.objects.filter(pk__in=ids, parents__in=linked_parent_ids()).values_list('pk', flat=True))
    rows = []
    for s in students:
        c = att[s.pk]
        total = sum(c.values())
        absent = c[Attendance.Status.ABSENT]
        absent_days = sum(1 for sts in days[s.pk].values() if sts == {Attendance.Status.ABSENT})
        g = grades.get(s.pk, [])
        avg = round(sum(g) / len(g), 1) if g else None
        if terminal:
            state = 'in' if s.pk in came_today else 'out'
        else:
            st = today_marks.get(s.pk)
            state = '' if st is None else 'in' if st in (Attendance.Status.PRESENT, Attendance.Status.LATE) else 'out'
        rate = round(100 * (total - absent) / total) if total else None
        rows.append({'s': s, 'name': f'{s.user.last_name} {s.user.first_name}'.strip(), 'phones': _phones(s),
                     'rate': rate, 'absent': absent, 'absent_days': absent_days, 'late': c[Attendance.Status.LATE],
                     'avg': avg, 'n_grades': len(g), 'today': state, 'tg': s.pk in tg,
                     'flag': absent_days >= MANY_ABSENT or (rate is not None and rate < LOW_RATE) or (avg is not None and avg < LOW_GRADE)})
    lesson_today = today.weekday() < 6 and Lesson.objects.filter(Lesson.on_date_q(today), teaching__group=group, weekday=today.weekday()).exists()
    all_marks = sum((att[i] for i in ids), Counter())
    total = sum(all_marks.values())
    summary = {
        'students': len(rows),
        'came_today': sum(1 for r in rows if r['today'] == 'in'), 'marked_today': sum(1 for r in rows if r['today']),
        'rate': round(100 * (total - all_marks[Attendance.Status.ABSENT]) / total) if total else None,
        'avg': round(sum(sum(v) for v in grades.values()) / sum(len(v) for v in grades.values()), 1) if any(grades.values()) else None,
        'flags': sum(1 for r in rows if r['flag']),
        'tg': sum(1 for r in rows if r['tg']),
    }
    only_tg = request.GET.get('tg') == '0'              # faqat ota-onasi botga ulanmaganlar (sinf rahbari qo'ng'iroq qiladi)
    shown = [r for r in rows if not r['tg']] if only_tg else rows
    subjects = sorted(({'name': k, 'avg': round(sum(v) / len(v), 1), 'n': len(v)} for k, v in subj.items()), key=lambda x: x['avg'])
    return render(request, 'teacher/class.html', {
        'group': group, 'rows': shown, 'summary': summary, 'only_tg': only_tg, 'tg_guide': parent_guide(school), 'tg_url': bot_url(), 'lesson_today': lesson_today, 'subjects': subjects, 'school': school, 'terminal': terminal,
        'month': month, 'today': today, 'homeroom': group.class_teacher_id == request.user.pk,
        'others': list(my_class_groups(request.user).exclude(pk=group.pk).order_by('name'))})
