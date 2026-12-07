"""Dam olish kunlari (bayram, ta'til) — tashkilot bo'yicha (`org.models.Holiday`, panel «Dam olish kunlari»).

Shu kunlari: ustoz va ota-ona sahifasida tabrik chiqadi va darslar ko'rinmaydi, o'quvchi «kelmagan» hisoblanmaydi, davomat
nazorati o'tkazib yuboradi, taomnoma sikli to'xtab turadi. Oylik hisobga ta'sir qilmaydi.
"""
from datetime import timedelta

from django.utils import timezone

from .models import Holiday


def holiday_on(org, day=None):
    """Tashkilotda shu kun dam olish kuni bo'lsa — Holiday, bo'lmasa None."""
    if org is None:
        return None
    day = day or timezone.localdate()
    return Holiday.objects.filter(organization=org, start__lte=day, end__gte=day).first()


def off_orgs(day=None):
    """Shu kun dam oladigan tashkilotlar id lari."""
    day = day or timezone.localdate()
    return set(Holiday.objects.filter(start__lte=day, end__gte=day).values_list('organization_id', flat=True))


def between(org_ids, start, end):
    """Davrga tushadigan dam olish kunlari ro'yxati."""
    return list(Holiday.objects.filter(organization_id__in=list(org_ids), start__lte=end, end__gte=start).order_by('start'))


def notices(orgs, today=None):
    """Ota-ona sahifasi uchun tabrik/eslatma: bugun yoki ertaga dam olish kuni bo'lsa.
    [{'today': bool, 'title', 'name', 'html', 'orgs': 'Tibbiyot, Asosiy' (bir nechta tashkilotda farzandi bo'lsa)}]"""
    today = today or timezone.localdate()
    orgs = {o.pk: o for o in orgs if o is not None}
    out = {}
    for h in between(orgs, today, today + timedelta(days=1)):
        is_today = h.start <= today
        row = out.setdefault((is_today, h.name, h.title, h.message), {'today': is_today, 'title': h.headline, 'name': h.name, 'html': h.html, 'orgs': []})
        row['orgs'].append(orgs[h.organization_id].label)
    for row in out.values():
        row['orgs'] = ', '.join(row['orgs']) if len(orgs) > 1 else ''
    return sorted(out.values(), key=lambda r: not r['today'])
