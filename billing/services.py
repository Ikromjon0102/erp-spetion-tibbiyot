"""Moliya hisob-kitobi.

Qoidalar:
- O'quv yili sentabrdan iyungacha (10 oy). Har oy uchun o'quvchiga hisob (Charge) yoziladi: asosiy narx − chegirma.
- Chegirma standart holatda yo'q; o'quvchiga qo'lda biriktiriladi. Bir necha bo'lsa, eng kattasi qo'llanadi.
- To'lovlar eng eski oydan boshlab taqsimlanadi (qisman to'lov mumkin). Ortiqcha summa (avans) keyingi oylar hisobiga o'tadi.
  Oyi ko'rsatilgan to'lov (`Payment.for_month`, 2026-12-10) avval shu oyni, keyin keyingi oylarni yopadi; ortgani umumiy
  qoldiqqa qo'shiladi (`allocate`). Jami qarz va avans bundan o'zgarmaydi — faqat qaysi oy yopilgani.
- Muddati o'tgan qarz: to'lov muddati (oyning X-kuni) o'tgan, lekin to'lanmagan summa. Jarima yo'q.
- Kelgan sana (founder qarori 2026-12-01): hisob o'quvchi kelgan oydan yoziladi; kelgan oy kalendar kunlari bo'yicha bo'linadi
  (narx x qolgan kunlar / oydagi kunlar, 1000 so'mga yaxlitlanadi). Chiqqan oy to'liq, keyingi oylar yozilmaydi.
  Muzlatilgan kunlar (o'quv markaz va maktablar, eng uzog'i 14 kun) ham hisobdan chiqadi.
"""
import calendar
import hashlib
import sys
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from accounts.models import Student

from .models import BillingSettings, Charge, Freeze, Payment, StudentDiscount, Waiting

ZERO = Decimal(0)
CHUNK = 400   # SQLite parametrlar cheklovidan qochish uchun
ROUND_TO = Decimal(1000)                            # chala oy summasi shu songa yaxlitlanadi
JOIN_REASON = "O'qish boshlanishidan oldingi oy"
LEFT_REASON = "Chiqib ketgandan keyingi oy"
PLACEMENT_REASON = "Joylashtirish: bu guruhda o'qimadi"
NO_GROUP_REASON = "Asosiy guruhi yo'q"
WAIT_REASON = "Kutish ro'yxatida (guruhsiz)"
# shu sabab bilan bekor qilingan oylar sana / guruh o'zgarsa o'zi tiklanadi
MANUAL_PREFIX = "Qo'lda bekor qilindi: "
MANUAL_PREFIXES = (MANUAL_PREFIX, 'Takroriy hisob')     # rahbar tiklay oladigan (avtomatik emas) bekor qilishlar
DUP_MAIN_REASON = "Takroriy hisob: guruh asosiy qilindi, shu oy asosiy hisobda"   # academics.enrollment.absorb_main


def is_manual_cancel(charge):
    return charge.cancelled and charge.cancel_reason.startswith(MANUAL_PREFIXES)


AUTO_REASONS = (JOIN_REASON, LEFT_REASON, PLACEMENT_REASON, NO_GROUP_REASON, WAIT_REASON)


def first_of_month(d):
    return d.replace(day=1)


def month_end(m):
    return m.replace(day=calendar.monthrange(m.year, m.month)[1])


def billable_days(month, joined=None, freezes=()):
    """(hisoblanadigan kunlar, oydagi kunlar): kelgan kundan oy oxirigacha, muzlatilgan kunlar chiqarib tashlanadi."""
    total = calendar.monthrange(month.year, month.month)[1]
    start, end = month, month_end(month)
    if joined and joined > start:
        if joined > end:
            return 0, total
        start = joined
    days = (end - start).days + 1
    for f in freezes:
        a, b = max(f.start, start), min(f.end, end)
        if a <= b:
            days -= (b - a).days + 1
    return max(days, 0), total


def day_fields(days, total):
    """Charge.days / month_days: to'liq oyda ikkalasi bo'sh."""
    return (None, None) if days >= total else (days, total)


def prorate(amount, days, total):
    """Chala oy summasi: summa x kunlar / oydagi kunlar, 1000 so'mga yaxlitlab. To'liq oy (yoki kunlar yo'q) - o'zgarmaydi."""
    if days is None or total is None or days >= total:
        return Decimal(amount)
    value = Decimal(amount) * days / total
    return (value / ROUND_TO).quantize(Decimal(1), ROUND_HALF_UP) * ROUND_TO


def in_period(month, joined=None, left=None):
    """Shu oy uchun hisob yozilishi kerakmi: kelgan oydan chiqqan oygacha (ikkalasi ham kiradi)."""
    return not ((joined and month < first_of_month(joined)) or (left and month > first_of_month(left)))


def academic_year_start(d):
    return d.year if d.month >= 9 else d.year - 1


def academic_months(year_start):
    """Sentabr–iyun: [date(Y,9,1), ..., date(Y+1,6,1)]"""
    return [date(year_start, m, 1) for m in range(9, 13)] + [date(year_start + 1, m, 1) for m in range(1, 7)]


def org_of(student):
    """O'quvchining tashkiloti (filial orqali); filiali bo'lmasa asosiy tashkilot."""
    from org.models import default_branch
    branch = student.branch or default_branch()
    return branch.organization


def stage_prices(group_ids=None):
    """Bosqichdan o'tgan guruhlar (o'quv markaz): {guruh_id: [(yangi narx oyi, undan oldingi narx), ...]} — oy bo'yicha tartibda."""
    from academics.models import StageFinish
    qs = StageFinish.objects.filter(status=StageFinish.Status.APPROVED, price_from__isnull=False, old_price__isnull=False)
    if group_ids is not None:
        qs = qs.filter(group_id__in=group_ids)
    out = defaultdict(list)
    for gid, start, old in qs.order_by('price_from', 'pk').values_list('group_id', 'price_from', 'old_price'):
        out[gid].append((start, old))
    return out


def group_price(group, cfg, month=None, stages=None):
    """Guruh oylik narxi: guruhning o'z narxi → (o'quv markazda) bosqich narxi → tashkilotning umumiy narxi.
    Bosqich faqat markaz guruhlarida bo'ladi, maktab/bog'chada natija avvalgidek.
    `month` berilsa — o'sha oydagi narx: guruh keyingi bosqichga o'tgan bo'lsa, yangi narx belgilangan oydan (undan oldin — eskisi).
    `stages` — `stage_prices()` natijasi (ko'p o'quvchi uchun bir marta olinadi)."""
    if group is None:
        return cfg.monthly_price
    if group.monthly_price:
        return group.monthly_price
    if month is not None and group.level_id:
        for start, old in (stages if stages is not None else stage_prices([group.pk])).get(group.pk, ()):
            if month < start:
                return old
    if group.level_id and group.level.monthly_price:
        return group.level.monthly_price
    return cfg.monthly_price


def is_center(student):
    return org_of(student).kind == 'center'


def placement_only(enrollment, month):
    """O'quv markaz: yangi o'quvchi daraja aniqlanguncha (kichik exam) vaqtincha qo'yilgan guruh — shu oyda qo'shilib shu oyda
    chiqarilgan va bu guruhda birorta darsga kelmagan. Bunday guruh uchun o'sha oy hisobi yozilmaydi: o'quvchi faqat o'qiyotgan
    bosqichi uchun to'laydi. Guruhda o'qigan bo'lsa (davomatda «keldi»/«kechikdi») — hisob qoladi (founder, 2026-12-06)."""
    joined, left = enrollment.joined_on, enrollment.left_on
    if not joined or not left or first_of_month(joined) != month or first_of_month(left) != month:
        return False
    from journal.models import Attendance
    return not Attendance.objects.filter(student_id=enrollment.student_id, lesson__teaching__group_id=enrollment.group_id,
                                         date__gte=joined, date__lte=left,
                                         status__in=(Attendance.Status.PRESENT, Attendance.Status.LATE)).exists()


def price_for(student, cfg, month=None, stages=None):
    """O'quvchining asosiy guruhi bo'yicha oylik narx (qarang `group_price`)."""
    return group_price(student.group, cfg, month, stages)


def _cfg_by_org(students):
    """{tashkilot_id: BillingSettings} — berilgan o'quvchilar tashkilotlari uchun."""
    result = {}
    for s in students:
        org = org_of(s)
        if org.pk not in result:
            result[org.pk] = BillingSettings.get(org)
    return result


def _students(ids):
    from accounts.models import Student
    out = []
    for chunk in _chunks(ids):
        out += list(Student.objects.filter(pk__in=chunk).select_related('group__level', 'branch__organization'))
    return out


def billed_months(today=None, cfg=None):
    """Joriy o'quv yilida hisob yoziladigan oylar: hisob boshlanish oyidan bugungi oygacha."""
    today = today or timezone.localdate()
    cfg = cfg or BillingSettings.get()
    start = cfg.billing_start or first_of_month(today)
    return [m for m in academic_months(academic_year_start(today)) if start <= m <= first_of_month(today)]


def due_date(month, cfg=None):
    cfg = cfg or BillingSettings.get()
    return month.replace(day=min(cfg.due_day, 28))


def pct_text(value):
    return f'{Decimal(value).normalize():f}'


def best_discount(assignments, month):
    best = None
    for a in assignments:
        if a.discount.is_active and a.covers(month) and (best is None or a.discount.percent > best.discount.percent):
            best = a
    return best


def price_after(base, percent):
    return (Decimal(base) * (Decimal(100) - Decimal(percent)) / Decimal(100)).quantize(Decimal(1), ROUND_HALF_UP)


def _label(assignment):
    return f'{assignment.discount.name} −{pct_text(assignment.discount.percent)}%' if assignment else ''


def discount_sums(month, user=None):
    """{chegirma_id: shu oy berilgan chegirma summasi (so'm)} — shu oyning bekor qilinmagan hisoblari bo'yicha; hisobda chegirma
    nomi va foizi yozilgan (`_label`), shu bo'yicha tashkilot chegirmasiga bog'lanadi. Oy o'rtasida qo'shilgan bo'lsa — kunlarga
    mutanosib (taxminiy: to'liq oylik narx × foiz × to'langan ulush)."""
    from billing.models import Discount
    from billing.reports import real_students
    students = real_students(user) if user is not None else Student.objects.all()
    by_label = {}
    for d in Discount.objects.all():
        by_label[(d.organization_id, _label_of(d))] = d.pk
    out = defaultdict(lambda: ZERO)
    for label, base, pct, amount, org_id in (Charge.objects.filter(month=month, cancelled=False, discount_percent__gt=0, student__in=students)
                                             .values_list('discount_label', 'base_price', 'discount_percent', 'amount',
                                                          'student__branch__organization_id')):
        pk = by_label.get((org_id, label)) or by_label.get((None, label))
        if pk is None:
            continue
        if pct >= 100:
            out[pk] += base
        else:
            full = amount / (1 - pct / 100)            # chegirmasiz (shu kunlar uchun) summa
            out[pk] += min(full - amount, base * pct / 100)
    return {k: int(v) for k, v in out.items()}


def _label_of(discount):
    return f'{discount.name} −{pct_text(discount.percent)}%'


def _chunks(items, size=CHUNK):
    items = list(items)
    for i in range(0, len(items), size):
        yield items[i:i + size]


class _Pause:
    """Kutish davri `billable_days` uchun muzlatishdek: ochiq davr (end bo'sh) — cheksiz."""
    def __init__(self, w):
        self.start, self.end = w.start, w.end or date.max


def _waits(student_ids):
    result = defaultdict(list)
    for chunk in _chunks(student_ids):
        for w in Waiting.objects.filter(student_id__in=chunk):
            result[w.student_id].append(w)
    return result


def waited(month, waits):
    """Oy butunlay kutish davrida o'tganmi (hisob yozilmaydi / bekor)."""
    return any(w.covers(month, month_end(month)) for w in waits)


def _freezes(student_ids):
    """Hisobdan chiqadigan kunlar: muzlatishlar va kutish davrlari."""
    result = defaultdict(list)
    for chunk in _chunks(student_ids):
        for f in Freeze.objects.filter(student_id__in=chunk):
            result[f.student_id].append(f)
    for sid, ws in _waits(student_ids).items():
        result[sid] += [_Pause(w) for w in ws]
    return result


def _assignments(student_ids):
    result = defaultdict(list)
    for chunk in _chunks(student_ids):
        for a in StudentDiscount.objects.filter(student_id__in=chunk).select_related('discount'):
            result[a.student_id].append(a)
    return result


ENSURE_TTL = 600     # katta ro'yxatlarda (50+ o'quvchi) bir xil to'plam uchun 10 daqiqada bir marta tekshiriladi


def ensure_charges(student_ids, today=None):
    """Yetishmayotgan oylik hisoblarni yaratadi (narx belgilangan bo'lsa). Qayta chaqirish xavfsiz.
    Katta to'plam (ro'yxat, hisobot) uchun natija 10 daqiqa eslab qolinadi: har sahifa ochilganda minglab o'quvchini qayta tekshirmaslik uchun.
    Yangi o'quvchi qo'shilsa to'plam o'zgaradi va tekshiruv qaytadan bajariladi."""
    ids = sorted({int(i) for i in student_ids})
    if not ids:
        return 0
    memo = None
    if len(ids) > 50 and 'test' not in sys.argv:
        memo = 'billing:ensure:' + hashlib.md5(f'{(today or timezone.localdate()).isoformat()}:{ids}'.encode()).hexdigest()
        if cache.get(memo):
            return 0
    created = _ensure_charges(ids, today)
    if memo:
        cache.set(memo, 1, ENSURE_TTL)
    return created


def _ensure_charges(ids, today=None):
    students = _students(ids)
    cfgs = _cfg_by_org(students)
    months_by_org = {oid: billed_months(today, c) for oid, c in cfgs.items()}
    all_months = sorted({m for ms in months_by_org.values() for m in ms})
    if not all_months:
        return 0
    existing = set()
    for chunk in _chunks(ids):
        existing |= set(Charge.objects.filter(student_id__in=chunk, month__in=all_months, group__isnull=True).values_list('student_id', 'month'))
    missing = []     # (o'quvchi, oy, narx, qo'shimcha guruh|None, kelgan sana)
    stages = stage_prices()
    waits = _waits(ids)
    for s in students:
        cfg = cfgs[org_of(s).pk]
        if price_for(s, cfg) <= 0 or (s.group_id is None and s.left_at is None and org_of(s).kind == 'center'):    # markazda hisob guruh bo'yicha
            continue
        missing += [(s, m, price_for(s, cfg, m, stages), None, s.joined_on) for m in months_by_org[org_of(s).pk]
                    if (s.pk, m) not in existing and in_period(m, s.joined_on, s.left_at) and not waited(m, waits[s.pk])]
    missing += [row for row in _missing_extra(students, cfgs, months_by_org, all_months, stages) if not waited(row[1], waits[row[0].pk])]
    if not missing:
        return 0
    assignments = _assignments({row[0].pk for row in missing})
    freezes = _freezes({row[0].pk for row in missing})
    created = []
    for s, m, price, group, joined in missing:
        a = best_discount(assignments[s.pk], m)
        pct = a.discount.percent if a else ZERO
        days, total = day_fields(*billable_days(m, joined, freezes[s.pk]))
        created.append(Charge(student_id=s.pk, month=m, base_price=price, discount_percent=pct, group=group,
                              discount_label=_label(a), amount=prorate(price_after(price, pct), days, total),
                              days=days, month_days=total))
    Charge.objects.bulk_create(created, ignore_conflicts=True)
    return len(created)


def _missing_extra(students, cfgs, months_by_org, all_months, stages):
    """Qo'shimcha guruhlar (o'quv markaz: bir o'quvchi bir nechta kursda) hisoblari: guruh narxi (bo'lmasa tashkilotniki),
    qo'shilgan oydan chiqqan oygacha. Har guruh alohida hisob."""
    from academics.models import Enrollment
    by_id = {s.pk: s for s in students}
    enrolls = []
    for chunk in _chunks(by_id):
        enrolls += list(Enrollment.objects.filter(student_id__in=chunk).select_related('group__level'))
    if not enrolls:
        return []
    existing = set()
    for chunk in _chunks(by_id):
        existing |= set(Charge.objects.filter(student_id__in=chunk, month__in=all_months, group__isnull=False)
                        .values_list('student_id', 'month', 'group_id'))
    out = []
    for e in enrolls:
        s = by_id[e.student_id]
        org_id = org_of(s).pk
        price = group_price(e.group, cfgs[org_id])
        if not price or price <= 0:
            continue
        joined = e.joined_on or s.joined_on
        center = org_of(s).kind == 'center'
        for m in months_by_org[org_id]:
            if (s.pk, m, e.group_id) in existing or not in_period(m, joined, e.left_on) or not in_period(m, None, s.left_at):
                continue
            if center and placement_only(e, m):
                continue
            out.append((s, m, group_price(e.group, cfgs[org_id], m, stages), e.group, joined))
    return out


def recalc_charges(student, from_month=None):
    """Chegirma biriktirilganda/o'zgarganda: berilgan oydan boshlab hisoblarni qayta yozadi (narx — hisoblangan paytdagi asosiy narx)."""
    assignments = _assignments([student.pk])[student.pk]
    qs = student.charges.filter(cancelled=False)
    if from_month:
        qs = qs.filter(month__gte=from_month)
    changed = 0
    for charge in qs:
        a = best_discount(assignments, charge.month)
        pct = a.discount.percent if a else ZERO
        amount = prorate(price_after(charge.base_price, pct), charge.days, charge.month_days)
        if (charge.discount_percent, charge.amount, charge.discount_label) != (pct, amount, _label(a)):
            charge.discount_percent, charge.amount, charge.discount_label = pct, amount, _label(a)
            charge.save(update_fields=['discount_percent', 'amount', 'discount_label'])
            changed += 1
    return changed


def recalc_current_month(today=None, organization=None, group=None):
    """Narx o'zgargandan keyin joriy oy hisoblarini yangi narx bilan qayta yozadi (o'tgan oylar o'zgarmaydi).
    `organization` — shu tashkilot o'quvchilari, `group` — shu guruh o'quvchilari; ikkalasi ham bo'lmasa hammasi."""
    today = today or timezone.localdate()
    month = first_of_month(today)
    qs = Charge.objects.filter(month=month, cancelled=False).select_related('student__group__level', 'group__level',
                                                                         'student__branch__organization')
    if group is not None:       # asosiy guruh hisoblari (group bo'sh) + shu guruhning qo'shimcha yozilish hisoblari
        qs = qs.filter(Q(student__group=group, group__isnull=True) | Q(group=group))
    if organization is not None:
        qs = qs.filter(student__branch__organization=organization)
    cfgs, count, stages = {}, 0, stage_prices()
    for charge in qs:
        org = org_of(charge.student)
        cfg = cfgs.setdefault(org.pk, BillingSettings.get(org))
        # qo'shimcha guruh hisobi — o'sha guruh narxi (oldin asosiy guruh narxi yozilib qolardi)
        price = (group_price(charge.group, cfg, month, stages) if charge.group_id
                 else price_for(charge.student, cfg, month, stages))
        if price <= 0:
            continue
        amount = prorate(price_after(price, charge.discount_percent), charge.days, charge.month_days)
        if (charge.base_price, charge.amount) != (price, amount):
            charge.base_price, charge.amount = price, amount
            charge.save(update_fields=['base_price', 'amount'])
            count += 1
    return count


def reprice_main(student, today=None):
    """Asosiy guruh almashtirilganda joriy oy asosiy hisobini yangi guruh narxiga moslaydi (oy bitta — o'quvchi o'tgan guruh narxini
    to'laydi; o'tgan oylar o'zgarmaydi)."""
    month = first_of_month(today or timezone.localdate())
    main = student.charges.filter(month=month, group__isnull=True, cancelled=False).first()
    if main is None:
        return False
    price = price_for(student, BillingSettings.get(org_of(student)), month)
    if price <= 0 or main.base_price == price:
        return False
    main.base_price, main.amount = price, prorate(price_after(price, main.discount_percent), main.days, main.month_days)
    main.save(update_fields=['base_price', 'amount'])
    return True


def rebuild_charges(student, today=None, create=True):
    """Kelgan/chiqqan sana yoki muzlatish o'zgarganda o'quvchining hisoblarini moslaydi: oraliqdan tashqaridagi oylar bekor
    (avtomatik sabab bilan), oraliqqa qaytgan oylar tiklanadi, kelgan oy va muzlatilgan oylar kunlarga bo'linadi, yetishmayotgani
    yoziladi. Kunlari o'zgarmagan oyning summasiga tegilmaydi (qo'lda tuzatilgan bo'lsa ham saqlanadi). Qaytaradi: o'zgarishlar soni."""
    from academics.models import Enrollment
    student.refresh_from_db(fields=['joined_on', 'left_at', 'group'])
    waits = list(student.waits.all())
    freezes = list(student.freezes.all()) + [_Pause(w) for w in waits]
    enrolls = {e.group_id: e for e in Enrollment.objects.filter(student=student)}
    center = is_center(student)
    changed = 0
    for c in student.charges.all():
        e = enrolls.get(c.group_id) if c.group_id else None
        joined = (e.joined_on if e and e.joined_on else None) or student.joined_on
        reason = JOIN_REASON if not in_period(c.month, joined) else LEFT_REASON if not in_period(c.month, None, student.left_at) else ''
        if not reason and center:
            if waited(c.month, waits):
                reason = WAIT_REASON
            elif c.group_id is None and student.group_id is None and student.left_at is None and not waits:
                # chiqqanda guruh bo'shaydi — chiqqan oy to'liq qoladi; kutish ro'yxatidagilarda chiqarilgan oy va undan oldingilar qoladi
                reason = NO_GROUP_REASON
            elif e is not None and placement_only(e, c.month):
                reason = PLACEMENT_REASON
        if reason:
            if not c.cancelled:
                c.cancelled, c.cancel_reason = True, reason
                c.save(update_fields=['cancelled', 'cancel_reason'])
                changed += 1
            continue
        fields = []
        if c.cancelled:
            if c.cancel_reason not in AUTO_REASONS:          # qo'lda yoki guruhdan chiqqani uchun bekor qilingan - tegilmaydi
                continue
            c.cancelled, c.cancel_reason = False, ''
            fields += ['cancelled', 'cancel_reason']
        days, total = day_fields(*billable_days(c.month, joined, freezes))
        if (c.days, c.month_days) != (days, total):
            full = price_after(c.base_price, c.discount_percent)
            c.days, c.month_days, c.amount = days, total, prorate(full, days, total)
            fields += ['days', 'month_days', 'amount']
        if fields:
            c.save(update_fields=fields)
            changed += 1
    return changed + (ensure_charges([student.pk], today) if create else 0)


def allocate(charges, payments):
    """To'lovlarni oylarga taqsimlash. charges — (oy, summa) ketma-ketligi, oy bo'yicha tartiblangan;
    payments — (summa, for_month yoki None). Qaytaradi: (har hisobga tushgan summa ro'yxati, ortgan avans).
    1) Oyi ko'rsatilgan to'lov shu oy va keyingi oylarning qolgan qarzini yopadi, ortgani umumiy qoldiqqa o'tadi.
    2) Umumiy qoldiq (oyisiz to'lovlar + ortganlar) eng eski qarzdan boshlab taqsimlanadi."""
    charges = list(charges)
    applied = [ZERO] * len(charges)
    pool = ZERO
    targeted = []
    for amount, month in payments:
        if month is None:
            pool += amount
        else:
            targeted.append((month, amount))
    for month, amount in sorted(targeted, key=lambda t: t[0]):
        left = amount
        for i, (m, total) in enumerate(charges):
            if left <= 0:
                break
            if m >= month:
                take = min(left, total - applied[i])
                if take > 0:
                    applied[i] += take
                    left -= take
        pool += left
    for i, (_, total) in enumerate(charges):
        if pool <= 0:
            break
        take = min(pool, total - applied[i])
        if take > 0:
            applied[i] += take
            pool -= take
    return applied, pool


def allocate_by_branch(charges, payments, own=None):
    """`allocate` har filial kassasi uchun alohida (founder 2026-12-13): A filialda qabul qilingan to'lov faqat A filial
    guruhlari hisobini yopadi. charges — (oy, summa, filial_id), payments — (summa, for_month, filial_id).
    Hisobi yo'q filialdagi to'lov (o'quvchi boshqa filialga ko'chgan) — o'quvchining hozirgi filiali (`own`) hisobiga.
    Qaytaradi: (har hisobga tushgan summa ro'yxati, {filial_id: ortgan avans})."""
    charges = list(charges)
    applied = [ZERO] * len(charges)
    advance = {}
    billed = {b for _, _, b in charges}
    payments = [(a, m, pb if pb in billed or own is None else own) for a, m, pb in payments]
    branches = billed | {b for _, _, b in payments}
    for b in branches:
        idx = [i for i, c in enumerate(charges) if c[2] == b]
        shares, left = allocate([(charges[i][0], charges[i][1]) for i in idx], [(a, m) for a, m, pb in payments if pb == b])
        for i, v in zip(idx, shares):
            applied[i] = v
        if left:
            advance[b] = left
    return applied, advance


def charge_branch_id(charge, student_branch_id):
    """Hisob qaysi filialniki: qo'shimcha guruh — guruh filiali, asosiy hisob — o'quvchining filiali."""
    if charge.group_id and charge.group is not None and charge.group.branch_id:
        return charge.group.branch_id
    return student_branch_id


def pay_months(rows, today=None):
    """To'lov formasidagi «Qaysi oy uchun» tanlovi: [(oy, qolgan qarz)] — o'quv yilining qarzi qolgan o'tgan oylari, bugungi oy
    va iyungacha keyingi oylar (founder 2026-12-10). Yozda (iyul–avgust) — keyingi o'quv yili oylari."""
    today = today or timezone.localdate()
    current = first_of_month(today)
    debt = defaultdict(lambda: ZERO)
    for r in rows:
        debt[r['charge'].month] += r['debt']
    year = today.year if today.month in (7, 8) else academic_year_start(today)
    months = [m for m in academic_months(year) if m >= current or debt[m] > 0]
    months += sorted(m for m in debt if debt[m] > 0 and m not in months)     # oldingi o'quv yilidan qolgan qarz
    return [(m, debt[m]) for m in sorted(months)]


def account(student, today=None):
    """Bitta o'quvchining to'liq hisobi: oylar bo'yicha taqsimot, qarz, avans, to'lovlar tarixi."""
    today = today or timezone.localdate()
    cfg = BillingSettings.get(org_of(student))
    ensure_charges([student.pk], today)
    charges = list(student.charges.filter(cancelled=False).select_related('group__branch').order_by('month', 'group_id'))
    payments = list(student.fee_payments.select_related('received_by', 'branch').order_by('-paid_on', '-id'))
    paid_total = sum((p.amount for p in payments if not p.voided), ZERO)
    own = student.branch_id
    shares, advance = allocate_by_branch(
        [(c.month, c.amount, charge_branch_id(c, own)) for c in charges],
        [(p.amount, p.for_month, p.branch_id or own) for p in sorted(payments, key=lambda p: (p.paid_on, p.pk)) if not p.voided], own)
    remaining = sum(advance.values(), ZERO)
    rows = []
    for c, applied in zip(charges, shares):
        debt = c.amount - applied
        due = due_date(c.month, cfg)
        rows.append({'charge': c, 'branch_id': charge_branch_id(c, own), 'paid': applied, 'debt': debt, 'due': due,
                     'status': 'paid' if debt <= 0 else 'partial' if applied > 0 else 'unpaid',
                     'overdue': debt > 0 and today > due,
                     'pct': min(100, round(100 * applied / c.amount)) if c.amount else 100})
    return {
        'rows': rows, 'payments': payments, 'charged': sum((c.amount for c in charges), ZERO), 'paid': paid_total,
        'debt': sum((r['debt'] for r in rows), ZERO), 'advance': remaining, 'advance_by_branch': advance,
        'overdue': sum((r['debt'] for r in rows if r['overdue']), ZERO),
        'discounts': list(student.discounts.select_related('discount', 'assigned_by')),
        'price': price_for(student, cfg, first_of_month(today)), 'pay_info': cfg.pay_info.strip(),
    }


def summaries(student_ids, today=None):
    """Ko'p o'quvchi uchun qisqa hisob: {id: {charged, paid, debt, advance, overdue}} (ro'yxatlar va hisobotlar uchun)."""
    today = today or timezone.localdate()
    ids = sorted({int(i) for i in student_ids})
    ensure_charges(ids, today)
    from org.models import Organization, default_branch
    default_org = default_branch().organization_id
    org_of_student = {}
    for chunk in _chunks(ids):
        for sid, oid in Student.objects.filter(pk__in=chunk).values_list('pk', 'branch__organization_id'):
            org_of_student[sid] = oid or default_org
    orgs = {o.pk: o for o in Organization.objects.filter(pk__in=set(org_of_student.values()))}
    cfg_by_org = {oid: BillingSettings.get(o) for oid, o in orgs.items()}
    due_cfg = {sid: cfg_by_org[oid] for sid, oid in org_of_student.items()}      # har o'quvchining o'z tashkiloti to'lov muddati
    charges, pays = defaultdict(list), defaultdict(list)       # `account` bilan bir xil taqsimot (qarang `allocate_by_branch`)
    own = {}
    for chunk in _chunks(ids):
        own.update(Student.objects.filter(pk__in=chunk).values_list('pk', 'branch_id'))
        for sid, month, amount, gid, gbranch in (Charge.objects.filter(student_id__in=chunk, cancelled=False)
                                                 .order_by('month', 'group_id')
                                                 .values_list('student_id', 'month', 'amount', 'group_id', 'group__branch_id')):
            charges[sid].append((month, amount, gbranch if gid and gbranch else own.get(sid)))
        for sid, amount, month, branch in (Payment.objects.filter(student_id__in=chunk, voided=False)
                                           .order_by('paid_on', 'pk').values_list('student_id', 'amount', 'for_month', 'branch_id')):
            pays[sid].append((amount, month, branch or own.get(sid)))
    result = {}
    for sid in ids:
        shares, adv = allocate_by_branch(charges[sid], pays[sid], own.get(sid))
        advance = sum(adv.values(), ZERO)
        debt = overdue = ZERO
        by_branch = defaultdict(lambda: {'debt': ZERO, 'overdue': ZERO})
        for (month, amount, branch), applied in zip(charges[sid], shares):
            left = amount - applied
            late = left if today > due_date(month, due_cfg[sid]) else ZERO
            debt += left
            overdue += late
            by_branch[branch]['debt'] += left
            by_branch[branch]['overdue'] += late
        result[sid] = {'charged': sum((a for _, a, _ in charges[sid]), ZERO), 'paid': sum((a for a, _, _ in pays[sid]), ZERO),
                       'debt': debt, 'advance': advance, 'overdue': overdue, 'by_branch': dict(by_branch)}
    return result


def for_branches(summary, branch_ids):
    """`summaries` natijasi xodim filiallari bo'yicha: ikki filialda o'qiydigan o'quvchining faqat shu filial(lar) guruhi qarzi
    (founder 2026-12-13: har filial o'z qarzini ko'radi, qo'shilib ikki marta sanalmaydi). `branch_ids` None — hammasi."""
    if branch_ids is None:
        return summary
    ids = set(branch_ids)
    parts = [v for b, v in summary.get('by_branch', {}).items() if b in ids]
    return {**summary, 'debt': sum((p['debt'] for p in parts), ZERO), 'overdue': sum((p['overdue'] for p in parts), ZERO)}


def summaries_for(user, student_ids, today=None):
    """`summaries`, qarz — xodim ishlaydigan filial(lar) guruhlari bo'yicha (`for_branches`). `user` None — hammasi."""
    sums = summaries(student_ids, today)
    if user is None:
        return sums
    from org.scope import branch_ids
    mine = branch_ids(user)
    return sums if mine is None else {k: for_branches(v, mine) for k, v in sums.items()}


def add_test_payment(student, month, amount, paid):
    """Sinov/demo ma'lumot: bir oy uchun hisob va (paid > 0 bo'lsa) to'lov yozadi. Haqiqiy ishda ishlatilmaydi."""
    month = first_of_month(month)
    Charge.objects.get_or_create(student=student, month=month, group=None, defaults={'base_price': amount, 'amount': amount})
    if paid:
        if not Payment.objects.filter(student=student, paid_on__year=month.year, paid_on__month=month.month, note='Sinov').exists():
            Payment.objects.create(student=student, amount=paid, paid_on=month.replace(day=min(5, 28)), note='Sinov')
