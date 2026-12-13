"""O'quv markaz: noto'g'ri kiritilgan guruhni butunlay o'chirish (founder 2026-12-13 — markazlar ishga tushguncha).

Guruh o'chirilganda:
- shu guruhning oylik hisoblari (qarzlari) o'chadi: qo'shimcha guruh bo'lsa — shu guruh hisoblari (`Charge.group`),
  asosiy guruhi shu bo'lsa — asosiy hisoblari (`Charge.group` bo'sh);
- o'quvchilar o'chmaydi: boshqa guruhi bo'lmasa «Kutayotganlar»ga tushadi (keyin to'g'ri guruhga joylanadi);
- to'lovlar o'chmaydi — o'quvchi hisobida avans bo'lib qoladi va yangi guruh hisobini yopadi;
- jadval, davomat, baho, bosqich yakunlash va guruh e'lonlari guruh bilan birga o'chadi.
Faqat o'quv markaz guruhlari (maktab sinfi va bog'cha guruhi o'chirilmaydi).
"""
from django.db import transaction
from django.db.models import Sum

from accounts.models import Student

from .enrollment import members
from .models import Enrollment, Lesson

CENTER = 'center'


class GroupDeleteError(Exception):
    pass


def can_delete(group):
    return bool(group.branch_id and group.branch.organization.kind == CENTER)


def _charges(group):
    from billing.models import Charge
    main_ids = list(Student.objects.filter(group=group).values_list('pk', flat=True))
    return Charge.objects.filter(group=group) | Charge.objects.filter(group__isnull=True, student_id__in=main_ids)


def preview(group):
    """O'chirishdan oldin ko'rsatiladigan raqamlar."""
    from billing.models import Payment
    from journal.models import Attendance, Grade
    students = list(members(group).select_related('user').order_by('user__last_name', 'user__first_name'))
    other = set(Enrollment.objects.filter(student__in=students, left_on__isnull=True).exclude(group=group)
                .values_list('student_id', flat=True))
    other |= {s.pk for s in students if s.group_id and s.group_id != group.pk}
    charges = _charges(group).filter(cancelled=False)
    lessons = Lesson.objects.filter(teaching__group=group)
    return {
        'students': students, 'to_waiting': [s for s in students if s.pk not in other],
        'charges_count': charges.count(), 'charges_sum': charges.aggregate(s=Sum('amount'))['s'] or 0,
        'paid_sum': Payment.objects.filter(student__in=students, voided=False).aggregate(s=Sum('amount'))['s'] or 0,
        'lessons': lessons.count(), 'attendance': Attendance.objects.filter(lesson__in=lessons).count(),
        'grades': Grade.objects.filter(teaching__group=group).count(),
    }


@transaction.atomic
def delete_group(group):
    """Guruhni o'chiradi. Qaytaradi: {'students', 'to_waiting', 'charges', 'charges_sum'} (audit uchun)."""
    if not can_delete(group):
        raise GroupDeleteError("Faqat o'quv markaz guruhini o'chirish mumkin")
    info = preview(group)
    charges = _charges(group)
    n_charges = charges.count()
    charges.delete()
    ids = [s.pk for s in info['students']]
    Student.objects.filter(group=group).update(group=None)
    Enrollment.objects.filter(group=group).delete()
    group.delete()
    from billing.services import rebuild_charges
    for s in Student.objects.filter(pk__in=ids):
        rebuild_charges(s)               # qolgan guruhlari hisobini moslaydi (yangi hisob yozmaydi — guruhsiz bo'lsa kutishda)
    return {'students': len(ids), 'to_waiting': len(info['to_waiting']), 'charges': n_charges,
            'charges_sum': int(info['charges_sum'])}
