"""O'quv markaz: guruh jadvali naqshidan darslar (docs/markaz-bosqichlar.md, 2-bosqich).

Guruhda kunlar (toq / juft / har kuni / qo'lda), boshlanish vaqti, davomiylik va xona saqlanadi; `sync_lessons` shundan
guruhning asosiy darsiga (birinchi `Teaching`) `Lesson` yozuvlarini yaratadi. Jadval o'zgarsa eski darslar o'chirilmaydi —
`Lesson.retire_fields()` bilan yashiriladi (davomat tarixi saqlanadi). Faqat kind='center' guruhlar; maktab jadvaliga tegmaydi.
"""
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from .models import Lesson, Teaching

CENTER = 'center'
DAY_SHORT = ['Du', 'Se', 'Chor', 'Pay', 'Ju', 'Sha']
PATTERNS = {'odd': '024', 'even': '135', 'daily': '012345'}
PATTERN_CHOICES = [('', '— kiritilmagan —'), ('odd', 'Toq kunlar (Du, Chor, Ju)'), ('even', 'Juft kunlar (Se, Pay, Sha)'),
                   ('daily', 'Har kuni (Du–Sha)'), ('custom', 'Boshqa kunlar (pastdan belgilang)')]
MINUTES_CHOICES = [(90, '1,5 soat'), (120, '2 soat'), (60, '1 soat'), (150, '2,5 soat'), (180, '3 soat')]
DEFAULT_MINUTES = 90


def is_center(group):
    return bool(group.branch_id) and group.branch.organization.kind == CENTER


def days_of(weekdays):
    """«024» → [0, 2, 4] (takrorsiz, tartibli, faqat 0–5)."""
    return sorted({int(c) for c in (weekdays or '') if c.isdigit() and int(c) <= 5})


def pattern_of(weekdays):
    """Saqlangan kunlardan forma tanlovi: odd / even / daily / custom / ''."""
    key = ''.join(str(d) for d in days_of(weekdays))
    if not key:
        return ''
    return next((k for k, v in PATTERNS.items() if v == key), 'custom')


def days_label(weekdays):
    p = pattern_of(weekdays)
    if p == 'odd':
        return 'Toq kunlar'
    if p == 'even':
        return 'Juft kunlar'
    if p == 'daily':
        return 'Har kuni'
    return ', '.join(DAY_SHORT[d] for d in days_of(weekdays))


def end_time(start, minutes):
    return (datetime.combine(timezone.localdate(), start) + timedelta(minutes=minutes or DEFAULT_MINUTES)).time()


def schedule_label(group):
    """«Toq kunlar · 14:00–15:30 · 12-xona» — ro'yxatlar uchun; jadval yo'q bo'lsa ''."""
    if not (group.weekdays and group.start_time):
        return ''
    parts = [days_label(group.weekdays), f'{group.start_time:%H:%M}–{end_time(group.start_time, group.lesson_minutes):%H:%M}']
    if group.room:
        from .rooms import label
        parts.append(label(group.room))
    return ' · '.join(parts)


def primary_teaching(group):
    return Teaching.objects.filter(group=group).order_by('pk').first()


def clashes(group, weekdays, start, minutes, room, teacher=None):
    """(ustoz_bandligi, xona_bandligi) — matnli ro'yxatlar. Shu guruhning o'z darslari hisobga olinmaydi.
    Ustoz bandligi hamma joyda tekshiriladi (ustoz maktabda ham dars berishi mumkin), xona — shu filialda."""
    days = days_of(weekdays)
    if not (days and start):
        return [], []
    end = end_time(start, minutes)
    base = (Lesson.objects.filter(active=True, weekday__in=days, start__lt=end, end__gt=start)
            .select_related('teaching__group', 'teaching__subject'))
    if group.pk:
        base = base.exclude(teaching__group=group)
    teacher_busy, room_busy = [], []
    if teacher is not None:
        for l in base.filter(teaching__teacher=teacher).order_by('weekday', 'start'):
            teacher_busy.append(f"{DAY_SHORT[l.weekday]} {l.start:%H:%M}–{l.end:%H:%M}: {l.teaching.group} ({l.teaching.subject})")
    if room and group.branch_id:
        for l in base.filter(room__iexact=room.strip(), teaching__group__branch_id=group.branch_id).order_by('weekday', 'start'):
            room_busy.append(f"{DAY_SHORT[l.weekday]} {l.start:%H:%M}–{l.end:%H:%M}: {l.teaching.group}")
    return teacher_busy, room_busy


def assign_teacher(group, teacher):
    """Guruhning asosiy ustozi. Asosiy dars (Teaching) bo'lmasa — bosqich kursi nomidagi fan bilan yaratiladi.
    Natija: (eski_ustoz, yangi_ustoz) yoki o'zgarmasa None."""
    from .models import Subject
    teaching = primary_teaching(group)
    if teaching is not None:
        if teaching.teacher_id == (teacher.pk if teacher else None):
            return None
        before = teaching.teacher
        teaching.teacher = teacher
        teaching.save(update_fields=['teacher'])
        return before, teacher
    if teacher is None or group.level_id is None:
        return None
    subject, _ = Subject.objects.get_or_create(name=group.level.course.name)
    Teaching.objects.create(group=group, subject=subject, teacher=teacher)
    return None, teacher


@transaction.atomic
def sync_lessons(group, old_room=None):
    """Guruh naqshi bo'yicha asosiy darsning jadvalini moslaydi. Natija: {'created', 'retired', 'kept', 'no_teaching'}.
    Boshqa (2-ustoz) darslarga tegmaydi. Faqat o'quv markaz guruhi.
    `old_room` berilsa — guruhning oldingi xonasi: faqat shu (yoki bo'sh) xonali darslar yangi xonaga o'tadi, alohida kun uchun
    «Dars jadvali»da qo'yilgan boshqa xona saqlanadi."""
    out = {'created': 0, 'retired': 0, 'kept': 0, 'no_teaching': False}
    if not is_center(group):
        return out
    teaching = primary_teaching(group)
    if teaching is None:
        out['no_teaching'] = bool(group.weekdays and group.start_time)
        return out
    want = {}
    if group.start_time:
        end = end_time(group.start_time, group.lesson_minutes)
        want = {d: (group.start_time, end) for d in days_of(group.weekdays)}
    room = (group.room or '').strip()
    for lesson in Lesson.objects.filter(teaching=teaching, active=True).order_by('pk'):
        slot = want.get(lesson.weekday)
        if slot and (lesson.start, lesson.end) == slot:
            want.pop(lesson.weekday)
            if lesson.room != room and (old_room is None or lesson.room in ('', old_room)):
                lesson.room = room
                lesson.save(update_fields=['room'])
            out['kept'] += 1
        else:
            for k, v in Lesson.retire_fields().items():
                setattr(lesson, k, v)
            lesson.save(update_fields=['active', 'valid_to'])
            out['retired'] += 1
    for day, (start, end) in sorted(want.items()):
        Lesson.objects.create(teaching=teaching, weekday=day, period=1, start=start, end=end, room=room)
        out['created'] += 1
    return out
