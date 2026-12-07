from datetime import timedelta

from django.utils import timezone

from .models import AccessEvent, Device, effective_direction, leave_from, org_of_student


def day_summaries(student, days=14):
    """So'nggi `days` kun uchun (founder qoidasi, 2026-11-30):
    - `arrived` — kunning birinchi skani, qaysi terminal bo'lmasin (chiqish terminali kirib kelayotganni ham ushlaydi);
    - `left` — uyga ketdi: chiqish xabarlari vaqtidan (masalan 16:00) keyingi oxirgi chiqish skani; undan keyin qaytib kirsa — bekor;
    - `out` — oxirgi skan chiqish bo'lsa o'sha vaqt (faqat xodimlar uchun: panelda «Tashqarida» / «erta chiqqan bo'lishi mumkin»).
    Ota-onaga 16:00 gacha chiqish ko'rsatilmaydi — holat «Maktabda»."""
    since = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    leave_at = leave_from(org_of_student(student))
    result = {}
    for e in student.access_events.filter(occurred_at__gte=since).order_by('occurred_at'):
        local = timezone.localtime(e.occurred_at)
        row = result.setdefault(local.date(), {'date': local.date(), 'arrived': None, 'out': None, 'left': None})
        row['arrived'] = row['arrived'] or local                      # birinchi skan — keldi
        if effective_direction(e.direction, local) == Device.Direction.IN:
            row['out'] = row['left'] = None   # qaytib kirdi — maktabda (oxirgi skan hal qiladi)
        else:
            row['out'] = local
            row['left'] = local if local.time() >= leave_at else None
    return [result[d] for d in sorted(result, reverse=True)]


def today_summary(student):
    today = timezone.localdate()
    return next((r for r in day_summaries(student, days=1) if r['date'] == today), None)


def scans_on(day):
    """Shu kuni kelgan o'quvchilarning skanlari: istalgan terminal, istalgan vaqt. Ertalab skan qilmay kirib, faqat chiqishda
    skan qilgan bola ham maktabda bo'lgan — «kelmagan» emas (2026-12-07)."""
    return AccessEvent.objects.filter(occurred_at__date=day, student__isnull=False)


def is_break_time(now=None, org=None):
    """Hozir chiqish xabarlari boshlanadigan vaqtdan oldinmi (u holda chiqib ketgan o'quvchi «tashqarida» hisoblanadi)."""
    now = now or timezone.localtime()
    return now.time() < leave_from(org)
