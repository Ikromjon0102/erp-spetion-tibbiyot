"""O'quv markaz: «Kutayotganlar» — guruhsiz faol o'quvchilar (founder 2026-12-10).

- Yangi kelgan o'quvchi guruhsiz qo'shiladi va shu ro'yxatda turadi; undan hisob yozilmaydi.
- Guruhdan chiqarilgan (boshqa guruhi yo'q) o'quvchi endi «chiqqanlar»ga emas, shu ro'yxatga tushadi: faol qoladi, chiqarilgan oy
  to'liq hisoblanadi, keyingi oydan joylanguncha hisob yozilmaydi (`billing.Waiting`). O'qishni butunlay tashlagan —
  kartadagi «Markazdan chiqarish» tugmasi bilan (`Student.leave`).
- Ro'yxatdan bir nechtasi belgilanib, guruhga joylanadi: boshlanish sanasi (standart — keyingi oyning 1-kuni) dan hisob boshlanadi.
Maktab va bog'chada o'zgarish yo'q."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from accounts.models import Student

from .models import Enrollment

CENTER = 'center'


def next_month_start(today=None):
    today = today or timezone.localdate()
    return (today.replace(day=28) + timedelta(days=4)).replace(day=1)


def is_center(student):
    return bool(student.branch_id and student.branch.organization.kind == CENTER)


def waiting_qs(base=None):
    """Kutayotganlar: o'quv markazning faol, asosiy guruhi ham, chiqmagan qo'shimcha guruhi ham yo'q o'quvchilari."""
    qs = base if base is not None else Student.objects.all()
    active_extra = Enrollment.objects.filter(student=OuterRef('pk'), left_on__isnull=True)
    return (qs.filter(branch__organization__kind=CENTER, group__isnull=True, left_at__isnull=True, user__is_active=True)
            .exclude(user__username__startswith='sinov_').exclude(Exists(active_extra)))


@transaction.atomic
def send_to_waiting(student, from_group='', today=None):
    """Guruhsiz qolgan markaz o'quvchisini kutishga o'tkazish (guruh allaqachon olib tashlangan bo'lishi kerak).
    Hisob olingan bo'lsa — keyingi oydan ochiq kutish davri. Hali o'qimagan (hisobi yo'q) o'quvchiga yozuv kerak emas."""
    from billing.models import Waiting
    from billing.services import rebuild_charges
    today = today or timezone.localdate()
    open_wait = student.waits.filter(end__isnull=True).first()
    if open_wait is None and student.charges.filter(cancelled=False).exists():
        Waiting.objects.create(student=student, start=next_month_start(today), from_group=(from_group or '')[:60])
    rebuild_charges(student)


@transaction.atomic
def place(student, group, start):
    """Kutayotgan o'quvchini guruhga joylash; hisob `start` kunidan. Qaytaradi: 'new' (birinchi marta) | 'back' (qaytgan)."""
    from billing.services import NO_GROUP_REASON, first_of_month, rebuild_charges
    student.refresh_from_db()
    wait = student.waits.filter(end__isnull=True).first()
    billed = student.charges.exclude(cancelled=True, cancel_reason=NO_GROUP_REASON).exists()
    if wait is None and billed:
        # eski guruhsizlar (kutish yozuvisiz): guruhsizligi uchun bekor qilingan oylardan boshlab kutishda deb olinadi
        old = student.charges.filter(cancelled=True, cancel_reason=NO_GROUP_REASON).order_by('month').first()
        from billing.models import Waiting
        wait = Waiting.objects.create(student=student, start=old.month if old else first_of_month(start))
    if wait is not None:
        wait.end = start - timedelta(days=1)
        if wait.end < wait.start:
            wait.delete()
        else:
            wait.save(update_fields=['end'])
        kind = 'back'
    else:
        student.joined_on = start
        kind = 'new'
    student.group = group
    if group.branch_id != student.branch_id:
        student.branch = group.branch
    student.save()
    rebuild_charges(student)
    return kind
