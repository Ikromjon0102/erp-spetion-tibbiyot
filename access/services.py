from datetime import timedelta

from django.utils import timezone

from .models import Device, effective_direction, leave_from, org_of_student


def day_summaries(student, days=14):
    """So'nggi `days` kun uchun: kelgan (birinchi kirish), `out` — oxirgi skan chiqish bo'lsa o'sha vaqt (tanaffus ham),
    `left` — uyga ketgan vaqt: faqat chiqish xabarlari vaqtidan (masalan 16:00) keyingi chiqish skani. Tanaffusdagi chiqish
    «ketdi» bo'lib ko'rinmasin (founder, 2026-11-29)."""
    since = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    leave_at = leave_from(org_of_student(student))
    result = {}
    for e in student.access_events.filter(occurred_at__gte=since).order_by('occurred_at'):
        local = timezone.localtime(e.occurred_at)
        row = result.setdefault(local.date(), {'date': local.date(), 'arrived': None, 'out': None, 'left': None})
        if effective_direction(e.direction, local) == Device.Direction.IN:
            row['arrived'] = row['arrived'] or local
            row['out'] = row['left'] = None   # chiqqandan keyin yana kirish skani — o'quvchi maktabda (oxirgi skan hal qiladi)
        else:
            row['out'] = local
            row['left'] = local if local.time() >= leave_at else None
    return [result[d] for d in sorted(result, reverse=True)]


def today_summary(student):
    today = timezone.localdate()
    return next((r for r in day_summaries(student, days=1) if r['date'] == today), None)


def is_break_time(now=None, org=None):
    """Hozir chiqish xabarlari boshlanadigan vaqtdan oldinmi (u holda chiqib ketgan o'quvchi «tashqarida» hisoblanadi)."""
    now = now or timezone.localtime()
    return now.time() < leave_from(org)
