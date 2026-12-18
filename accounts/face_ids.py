"""Hikvision Face ID (Employee ID) larni avtomatik berish.

O'quvchilar 9001 dan, ustozlar 7001 dan, xodimlar (direktor va b.) 8001 dan boshlanadi. Raqam har doim diapazondagi eng kattasidan keyingisi bo'ladi
(bo'shab qolgan raqamlar qayta berilmaydi), shuning uchun qurilmada qolgan eski odam bilan adashib ketmaydi.
"""
STUDENT_BASE = 9001
TEACHER_BASE = 7001
STAFF_BASE = 8001
VIP_BASE = 6001      # founder va oilasi — hamma tashkilot terminallarida (2026-12-18)
BAND = 1000      # 9001..9999, 7001..7999


def _used():
    from accounts.models import Student, User
    taken = set(Student.objects.exclude(access_id__isnull=True).values_list('access_id', flat=True))
    taken |= set(User.objects.exclude(access_id__isnull=True).values_list('access_id', flat=True))
    return {t for t in taken if t}


def _next(base, taken):
    nums = [int(t) for t in taken if t.isdigit() and base <= int(t) < base + BAND - 1]
    n = max(nums) + 1 if nums else base
    while str(n) in taken:      # (ehtiyot uchun)
        n += 1
    return str(n)


def next_student_id(taken=None):
    return _next(STUDENT_BASE, _used() if taken is None else taken)


def next_teacher_id(taken=None):
    return _unscanned(_next(TEACHER_BASE, _used())) if taken is None else _next(TEACHER_BASE, taken)


def next_staff_id(taken=None):
    return _unscanned(_next(STAFF_BASE, _used())) if taken is None else _next(STAFF_BASE, taken)


def next_vip_id():
    return _unscanned(_next(VIP_BASE, _used()))


def _unscanned(number):
    """O'chirilgan xodimning raqami yangi odamga berilmasin: aks holda eski skanlari yangi odamniki bo'lib ko'rinadi."""
    from access.models import AccessEvent
    taken = _used()
    while number in taken or AccessEvent.objects.filter(employee_no=number).exists():
        number = str(int(number) + 1)
    return number


# ---- Tibbiyot maktabi: eski med.spetion.uz raqamlari -> umumiy tizimdagi raqam (founder 2026-12-01) --------------------------
# Eski tizim ham 9001/7001/8001 dan boshlagan — Asosiy maktab bilan to'qnashadi. Shuning uchun alohida oraliq:
# o'quvchi 9xxx -> 2xxxx (+11000: 9001 -> 20001), ustoz 7xxx -> 27xxx, xodim 8xxx -> 28xxx (+20000).
# Bir xil qoida uch joyda ishlatiladi: terminallar (tools/renumber_terminal.py), eski baza (tools/renumber_old_med.py)
# va ko'chirish (import_old_med) — shuning uchun terminalda yuz qayta yuklanmasdan ishlayveradi.
TIB_STUDENT_SHIFT = 11000
TIB_STAFF_SHIFT = 20000


def tibbiyot_id(old):
    """Eski Tibbiyot Face ID -> yangi; qoida tegishli bo'lmasa (allaqachon yangi yoki raqam emas) None."""
    s = str(old or '').strip()
    if len(s) != 4 or not s.isdigit():
        return None
    n = int(s)
    if 9001 <= n <= 9999:
        return str(n + TIB_STUDENT_SHIFT)
    if 7001 <= n <= 8999:
        return str(n + TIB_STAFF_SHIFT)
    return None
