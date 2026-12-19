"""Guruh a'zoligi: asosiy guruh (`Student.group`) + qo'shimcha guruhlar (`Enrollment`, chiqmaganlari).

Guruh o'quvchilari, o'quvchining guruhlari kerak bo'lgan har joy shu funksiyalardan foydalanadi — maktabda (faqat asosiy sinf)
natija avvalgidek, o'quv markazda bir o'quvchi bir nechta guruhda ko'rinadi.
"""
from django.db.models import Q


def member_q(group_ids, prefix=''):
    """Student so'rovi uchun: shu guruh(lar)ning a'zosi (asosiy yoki chiqmagan qo'shimcha). `prefix` — 'student__' kabi."""
    ids = list(group_ids)
    return (Q(**{f'{prefix}group_id__in': ids}) |
            Q(**{f'{prefix}enrollments__group_id__in': ids, f'{prefix}enrollments__left_on__isnull': True}))


def members(group):
    """Guruh o'quvchilari (asosiy + qo'shimcha), takrorsiz."""
    from accounts.models import Student
    return Student.objects.filter(member_q([group.pk])).distinct()


def member_ids(group):
    return set(members(group).values_list('pk', flat=True))


def student_group_ids(student):
    """O'quvchining barcha guruhlari: asosiy + chiqmagan qo'shimchalar."""
    ids = set(student.enrollments.filter(left_on__isnull=True).values_list('group_id', flat=True)) if student.pk else set()
    if student.group_id:
        ids.add(student.group_id)
    return ids


def group_ids_of(students_qs):
    """Bir nechta o'quvchining barcha guruhlari (ota-onaning farzandlari kabi)."""
    from .models import Enrollment
    ids = set(students_qs.exclude(group__isnull=True).values_list('group_id', flat=True))
    ids |= set(Enrollment.objects.filter(student__in=students_qs, left_on__isnull=True).values_list('group_id', flat=True))
    return ids


def seats_by_branch(students_qs, default_branch_id=None):
    """Kurs o'rinlari (guruhdagi joylar): asosiy guruh + chiqmagan qo'shimcha guruhlar, guruh filiali bo'yicha.
    Ikki kursda o'qiydigan o'quvchi — 1 o'quvchi, 2 o'rin (founder, 2026-12-06). Guruhsiz o'quvchi — o'z filialida 1 o'rin."""
    from collections import Counter
    from .models import Enrollment
    out = Counter()
    for gb, sb in students_qs.values_list('group__branch_id', 'branch_id'):
        out[gb or sb or default_branch_id] += 1
    for gb in Enrollment.objects.filter(student__in=students_qs.values('pk'), left_on__isnull=True).values_list('group__branch_id', flat=True):
        out[gb] += 1
    return out


def absorb_main(student, today=None):
    """Asosiy guruh qilib o'quvchining qo'shimcha guruhi tanlanganda («Tahrirlash», import) — takroriy hisob qolmasin (2026-12-19):
    shu guruhning ochiq qo'shimcha yozuvi yopiladi, joriy va keyingi oylardagi shu guruh qo'shimcha hisobi bekor qilinadi
    (asosiy hisob shu oy faol bo'lsagina — o'quvchi hisobsiz qolmaydi). Asosiy hisob yangi guruh narxida bo'lishi kerak
    (`reprice_main`). Sabab «Takroriy hisob…» — rahbar «Bekor qilingan hisoblar»da ko'radi va kerak bo'lsa tiklaydi."""
    from django.utils import timezone

    from billing.services import DUP_MAIN_REASON, first_of_month
    if not student.group_id:
        return 0
    today = today or timezone.localdate()
    student.enrollments.filter(group_id=student.group_id, left_on__isnull=True).update(left_on=today)
    mains = set(student.charges.filter(group__isnull=True, cancelled=False, month__gte=first_of_month(today))
                .values_list('month', flat=True))
    return student.charges.filter(group_id=student.group_id, cancelled=False, month__in=mains) \
        .update(cancelled=True, cancel_reason=DUP_MAIN_REASON)


def promote(student, enrollment, today=None):
    """Asosiy guruhdan chiqqan, lekin boshqa guruhda o'qishda davom etadigan o'quvchi (2026-12-18): qo'shimcha guruh asosiy bo'ladi,
    filiali — shu guruh filiali. Shu oyning ikkala hisobi (eski asosiy va shu guruh) qoladi — shu oy ikkalasida o'qigan;
    keyingi oylar — faqat yangi asosiy guruh. Qo'shimcha yozuv yopiladi (tarix uchun)."""
    from django.db import transaction
    from django.utils import timezone

    from billing.services import first_of_month, rebuild_charges
    today = today or timezone.localdate()
    with transaction.atomic():
        student.charges.filter(group=enrollment.group, month__gt=first_of_month(today), cancelled=False) \
            .update(cancelled=True, cancel_reason="Asosiy guruh bo'ldi")
        enrollment.left_on = today
        enrollment.save(update_fields=['left_on'])
        student.group = enrollment.group
        student.branch = enrollment.group.branch
        student.save(update_fields=['group', 'branch'])
        rebuild_charges(student)
    return enrollment.group
