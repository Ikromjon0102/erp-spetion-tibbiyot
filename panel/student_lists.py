"""O'quvchilar ro'yxatining qo'shimcha filtrlari va ustunlari (founder 13.12, 2026-12-19).

Markaz bosh sahifasidagi kartalar shu filtrlar soni; karta bosilsa — «O'quvchilar» ro'yxati shu `holat` bilan ochiladi.
Ustunlar: ketma-ket kelmagan kunlar va oxirgi to'lov sanasi (faqat sahifadagi 25 o'quvchi uchun hisoblanadi).
"""
from datetime import timedelta

from django.db.models import Max, Min

NEW_DAYS = 30            # «yangi o'quvchi» — shuncha kun ichida kelgan
STREAK_DAYS = 60         # ketma-ket kelmaganlik shu kunlar ichida sanaladi
PRESENT = ('present', 'late')


def first_absent(qs, today):
    """Yangi kelgan (oxirgi 30 kun), davomati olingan, lekin bir marta ham kelmagan («keldi»/«kechikdi» yo'q) o'quvchilar.
    Sababli/kelmadi belgilari bor, «keldi» yo'q — qo'ng'iroq qilish kerak bo'lganlar."""
    from journal.models import Attendance
    since = today - timedelta(days=NEW_DAYS)
    att = Attendance.objects.filter(date__gte=since, date__lte=today)
    return (qs.filter(joined_on__gte=since, joined_on__lte=today, pk__in=att.values('student_id'))
            .exclude(pk__in=att.filter(status__in=PRESENT).values('student_id')))


def first_paid(qs, today):
    """Birinchi to'lovi shu oyda bo'lganlar (bekor qilingan to'lovlar hisobga olinmaydi)."""
    from billing.models import Payment
    first = (Payment.objects.filter(voided=False).values('student_id').annotate(first=Min('paid_on'))
             .filter(first__gte=today.replace(day=1)).values('student_id'))
    return qs.filter(pk__in=first)


def frozen(qs, today):
    """Bugun muzlatilganlar."""
    return qs.filter(freezes__start__lte=today, freezes__end__gte=today).distinct()


def left_this_month(qs, today):
    """Shu oy chiqib ketganlar (arxiv so'rovi ustidan)."""
    return qs.filter(left_at__gte=today.replace(day=1), left_at__lte=today)


def no_telegram(qs, today):
    """Ota-onasi Telegram botga ulanmagan — «keldi/ketdi», baho va e'lon xabarlari bormaydi (2026-12-20)."""
    from tgbot.services import without_telegram
    return without_telegram(qs)


# holat kodi -> (filtr, kerakli ruxsat); «ketgan» — arxivdan (views_students._filtered)
FILTERS = {
    'birinchi_dars': (first_absent, 'students.view'),
    'birinchi_tolov': (first_paid, 'payments.view'),
    'muzlatilgan': (frozen, 'students.view'),
    'telegramsiz': (no_telegram, 'students.view'),
}


def telegram_card(user):
    """Bosh sahifa kartasi: nechta o'quvchining ota-onasi botga ulangan."""
    from tgbot.services import with_telegram
    from .views_core import real_students
    active = real_students(user)
    total = active.count()
    return {'linked': with_telegram(active).count(), 'total': total} if total else None


def center_cards(user, granted, today):
    """Markaz bosh sahifasi kartalari: [{holat, k (sarlavha), v (son), s (izoh), warn}]."""
    from accounts.models import Student
    from org.scope import scope_students
    from .views_core import real_students
    active = real_students(user)
    cards = [{'holat': 'birinchi_dars', 'k': "Birinchi darsga kelmagan", 'v': first_absent(active, today).count(),
              's': f"oxirgi {NEW_DAYS} kunda kelgan, bir marta ham kelmagan", 'warn': True}]
    if 'payments.view' in granted:
        cards.append({'holat': 'birinchi_tolov', 'k': "Birinchi to'lovni qilgan", 'v': first_paid(active, today).count(),
                      's': f"{today:%m.%Y} — shu oy birinchi marta to'lagan", 'warn': False})
    if 'students.change' in granted:            # chiqqanlar arxivi — tahrirlash ruxsati bilan (ro'yxatdagidek)
        gone = scope_students(Student.objects.exclude(user__username__startswith='sinov_')
                              .filter(user__is_active=False, left_at__isnull=False), user)
        cards.append({'holat': 'ketgan', 'k': "Shu oy ketganlar", 'v': left_this_month(gone, today).count(),
                      's': "aktivdan chiqqanlar (arxiv)", 'warn': True})
    cards.append({'holat': 'muzlatilgan', 'k': "Muzlatilgan", 'v': frozen(active, today).count(),
                  's': "bugun muzlatish davrida", 'warn': False})
    return cards


def absence_streaks(student_ids, today):
    """Ketma-ket kelmagan kunlar: oxirgi davomat kunidan orqaga — kunda bir marta ham kelmagan (faqat «kelmadi») kunlar soni.
    Sababli kunlar sanalmaydi va zanjirni uzmaydi; «keldi»/«kechikdi» — uzadi. Maktabda kunda bir necha dars — kun bo'yicha."""
    from journal.models import Attendance
    days = {}                                # student -> {sana: kelganmi}
    rows = (Attendance.objects.filter(student_id__in=student_ids, date__gte=today - timedelta(days=STREAK_DAYS), date__lte=today)
            .exclude(status='excused').values_list('student_id', 'date', 'status'))
    for sid, d, status in rows:
        day = days.setdefault(sid, {})
        day[d] = day.get(d, False) or status in PRESENT
    out = {}
    for sid, day in days.items():
        n = 0
        for d in sorted(day, reverse=True):
            if day[d]:
                break
            n += 1
        out[sid] = n
    return out


def last_payments(student_ids):
    """Oxirgi (bekor qilinmagan) to'lov sanasi."""
    from billing.models import Payment
    return dict(Payment.objects.filter(student_id__in=student_ids, voided=False).values('student_id')
                .annotate(last=Max('paid_on')).values_list('student_id', 'last'))
