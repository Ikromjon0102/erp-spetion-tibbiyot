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
