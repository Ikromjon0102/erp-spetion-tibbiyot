"""O'quv markaz: bosh sahifada davomat dars kunlari bo'yicha (founder, 2026-12-18).

Markazda terminal yo'q — «Face ID bo'yicha kelgan / kelmagan» ma'nosiz. Guruhlar haftaning ma'lum kunlarida o'qiydi (Du-Ch-Ju yoki
Se-Pa-Sh), shuning uchun bugun faqat bugun darsi bor guruhlar va ularning o'quvchilari sanaladi: nechta guruhda ustoz davomat
olgan, nechta o'quvchi keldi / kelmadi. Hafta jadvalida — har kun uchun xuddi shu raqamlar (kelajak kunlar — faqat reja)."""
from datetime import timedelta

from academics.enrollment import member_q
from accounts.models import Student
from journal.models import Attendance

from .attendance_control import WEEKDAYS, lessons_on

DAY_ABBR = ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh']
CAME = (Attendance.Status.PRESENT, Attendance.Status.LATE)


def day_summary(user, day, today):
    lessons = list(lessons_on(day, user).filter(teaching__group__branch__organization__kind='center')
                   .values_list('pk', 'teaching__group_id'))
    group_ids = {g for _, g in lessons}
    out = {'day': day, 'label': WEEKDAYS[day.weekday()], 'abbr': DAY_ABBR[day.weekday()] if day.weekday() < 6 else '',
           'groups': len(group_ids), 'future': day > today, 'today': day == today}
    out['students'] = (Student.objects.filter(member_q(group_ids), user__is_active=True).exclude(user__username__startswith='sinov_')
                       .distinct().count()) if group_ids else 0
    if out['future'] or not lessons:
        out.update(marked_groups=0, came=0, absent=0, excused=0, unmarked_groups=len(group_ids) if not out['future'] else 0)
        return out
    marks = Attendance.objects.filter(date=day, lesson_id__in=[pk for pk, _ in lessons])
    out['marked_groups'] = marks.values('lesson__teaching__group').distinct().count()
    out['unmarked_groups'] = out['groups'] - out['marked_groups']
    out['came'] = marks.filter(status__in=CAME).values('student').distinct().count()
    out['absent'] = marks.filter(status=Attendance.Status.ABSENT).values('student').distinct().count()
    out['excused'] = marks.filter(status=Attendance.Status.EXCUSED).values('student').distinct().count()
    return out


def week(user, today):
    monday = today - timedelta(days=today.weekday())
    return [day_summary(user, monday + timedelta(days=i), today) for i in range(6)]
