"""O'quv markaz ustozi o'z guruhlari o'quvchilarini o'zi kiritadi (vaqtinchalik: ma'lumot shakllantirish haftasi, founder 2026-11-30).

Qoidalar:
- Faqat o'quv markaz (Organization.kind='center') guruhlari, ustoz shu guruhda dars beradigan bo'lsa (Teaching).
- Bo'lim `settings.TEACHER_ROSTER_UNTIL` kunigacha (shu kun ham) ochiq, keyin o'zi yopiladi.
- Qo'shish: shu tashkilotda ism-familiyasi va ota-ona telefoni bir xil o'quvchi bo'lsa — yangi o'quvchi ochilmaydi, shu guruhga
  qo'shimcha guruh sifatida yoziladi (bir bola — ingliz tili ham, matematika ham).
- O'chirish — shu guruhdan chiqarish: boshqa guruhi bo'lsa o'sha qoladi, bo'lmasa o'quvchi «Kutayotganlar»ga o'tadi (2026-12-10 gacha
  «Chiqqanlar»ga o'tardi): faol qoladi, chiqarilgan oy to'liq, keyingi oydan joylanguncha hisob yo'q (`academics/waiting.py`).
- O'tkazish — shu tashkilotdagi boshqa guruhga.
- Har o'zgarish faoliyat jurnaliga yoziladi (rahbar kim nima qilganini ko'radi).
"""
import re
from datetime import date

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from academics.models import Enrollment, Group
from accounts.models import Student, User
from accounts.student_import import _unique_username, clean_text, normalize_phone

CENTER = 'center'


def roster_until():
    raw = (getattr(settings, 'TEACHER_ROSTER_UNTIL', '') or '').strip()
    try:
        return date.fromisoformat(raw) if raw else None
    except ValueError:
        return None


def roster_open(today=None):
    until = roster_until()
    return until is not None and (today or timezone.localdate()) <= until


def teacher_groups(user):
    """Ustoz dars beradigan o'quv markaz guruhlari."""
    return (Group.objects.filter(teachings__teacher=user, branch__organization__kind=CENTER)
            .select_related('branch__organization').distinct().order_by('branch__order', 'name'))


def org_groups(group):
    """O'tkazish mumkin bo'lgan guruhlar: shu tashkilotning barcha guruhlari."""
    return (Group.objects.filter(branch__organization_id=group.branch.organization_id)
            .select_related('branch').order_by('branch__order', 'branch__name', 'name'))


def name_key(last, first):
    text = clean_text(f'{last} {first}').lower().replace("'", '')
    return re.sub(r'[^a-zа-яёўқғҳ0-9 ]', '', text).split()


def parent_digits(student):
    return {p.phone_digits for p in student.parents.all() if p.phone_digits}


def find_same(org, last, first, digits, exclude=None):
    """Shu tashkilotda shu ism-familiya va shu ota-ona telefoni bilan o'quvchi (takror ochmaslik uchun)."""
    if not digits:
        return None
    key = name_key(last, first)
    qs = (Student.objects.filter(branch__organization=org, parents__phone_digits__in=digits, user__is_active=True)
          .select_related('user').distinct())
    if exclude is not None:
        qs = qs.exclude(pk=exclude.pk)
    for s in qs:
        if name_key(s.user.last_name, s.user.first_name) == key:
            return s
    return None


def link_parent(student, phone, name=''):
    """Telefon bo'yicha ota-ona hisobini biriktiradi (bor bo'lsa o'sha; ustoz ham ota-ona bo'lishi mumkin).
    Yangi hisob: login — telefon, birinchi parol — oxirgi 4 raqam (founder qoidasi)."""
    digits = re.sub(r'\D', '', phone)
    existing = User.objects.filter(phone_digits=digits).order_by('id')
    parent = existing.filter(role=User.Role.TEACHER).first() or existing.first()
    created = parent is None
    if created:
        u = student.user
        parent = User(username=_unique_username(digits), role=User.Role.PARENT, phone=phone,
                      first_name=(name or f'{u.last_name} {u.first_name} ota-onasi').strip())
        parent.set_password(digits[-4:])
        parent.must_change_password = True
        parent.save()
    student.parents.add(parent)
    return parent, created


def set_parents(student, phones):
    """Ota-ona telefonlari ro'yxatiga moslash: yangi raqamlar biriktiriladi, ro'yxatda yo'qlari ajratiladi (hisobi o'chmaydi)."""
    want = {re.sub(r'\D', '', p): p for p in phones if p}
    for p in list(student.parents.all()):
        if p.phone_digits not in want:
            student.parents.remove(p)
    have = parent_digits(student)
    for digits, phone in want.items():
        if digits not in have:
            link_parent(student, phone)


def memberships(student):
    """O'quvchining hozirgi guruhlari: [(guruh, enrollment|None)] — None — asosiy guruh."""
    out = [(student.group, None)] if student.group_id else []
    out += [(e.group, e) for e in student.enrollments.filter(left_on__isnull=True).select_related('group')]
    return out


def refresh_month(student, reason):
    """Joriy oy hisobini guruhlarga moslash (hisob boshlangan bo'lsa): asosiy hisob — asosiy guruh narxi; chiqilgan qo'shimcha
    guruh hisobi bekor; qaytgan guruh hisobi tiklanadi; yetishmayotgani yoziladi."""
    from billing.models import BillingSettings, Charge
    from billing.services import first_of_month, org_of, price_after, price_for, prorate
    month = first_of_month(timezone.localdate())
    student.refresh_from_db()
    active = {e.group_id for e in student.enrollments.filter(left_on__isnull=True)}
    if student.has_left:
        # Ustoz ro'yxatini tozalash (xato kiritilgan / guruhda yo'q): joriy oy ham bekor. Haqiqiy «chiqib ketdi» panel orqali —
        # u yerda chiqqan oy to'liq qoladi (Student.leave -> rebuild_charges).
        student.charges.filter(month__gte=month, cancelled=False).update(cancelled=True, cancel_reason=reason)
        return
    main = student.charges.filter(month=month, group__isnull=True).first()
    if main is not None:
        price = price_for(student, BillingSettings.get(org_of(student)), month)
        if main.cancelled and price > 0:
            main.cancelled, main.cancel_reason = False, ''
        if price > 0 and main.base_price != price:
            main.base_price, main.amount = price, prorate(price_after(price, main.discount_percent), main.days, main.month_days)
        main.save()
    for c in student.charges.filter(month=month, group__isnull=False):
        keep = c.group_id in active
        if c.cancelled == keep:
            c.cancelled, c.cancel_reason = (not keep), ('' if keep else reason)
            c.save(update_fields=['cancelled', 'cancel_reason'])
    from billing.services import rebuild_charges
    rebuild_charges(student)          # markaz: guruhsiz asosiy hisob, joylashtirishda vaqtincha qo'yilgan guruh (+ yetishmayotganlar)


@transaction.atomic
def add_student(group, last, first, phones, birth_date=None, parent_name=''):
    """Guruhga o'quvchi qo'shish. Qaytaradi: (student, holat) — 'new' | 'enrolled' (bor o'quvchi bu guruhga yozildi) | 'already'."""
    digits = {re.sub(r'\D', '', p) for p in phones if p}
    same = find_same(group.branch.organization, last, first, digits)
    if same is not None:
        if any(g.pk == group.pk for g, _ in memberships(same)):
            return same, 'already'
        enroll(same, group)
        return same, 'enrolled'
    user = User(username=_unique_username(f'{last}-{first}'), first_name=first, last_name=last, role=User.Role.STUDENT)
    user.set_unusable_password()
    user.save()
    student = Student.objects.create(user=user, group=group, branch=group.branch, birth_date=birth_date, joined_on=timezone.localdate())
    for i, p in enumerate(phones):
        if p:
            link_parent(student, p, parent_name if i == 0 else '')
    refresh_month(student, '')
    return student, 'new'


def enroll(student, group):
    """Qo'shimcha guruhga yozish (asosiy guruhi bo'lmasa — asosiy qilib)."""
    if student.group_id == group.pk:          # asosiy guruhi — qo'shimcha yozuv ochilmaydi (takroriy hisob bo'lardi)
        return
    if not student.group_id:
        student.group = group
        student.save(update_fields=['group'])
    else:
        e, created = Enrollment.objects.get_or_create(student=student, group=group, defaults={'joined_on': timezone.localdate()})
        if not created and e.left_on:
            e.left_on = None
            e.save(update_fields=['left_on'])
    refresh_month(student, '')


@transaction.atomic
def remove_from_group(student, group, reason):
    """Shu guruhdan chiqarish. Qaytaradi: 'waiting' (boshqa guruhi yo'q — kutayotganlarga o'tdi) | 'removed'."""
    today = timezone.localdate()
    if student.group_id == group.pk:
        rest = [e for _, e in memberships(student) if e is not None]
        if not rest:
            from academics.waiting import send_to_waiting
            from journal.models import Attendance
            month = today.replace(day=1)
            studied = Attendance.objects.filter(student=student, lesson__teaching__group=group, date__gte=month,
                                                status__in=(Attendance.Status.PRESENT, Attendance.Status.LATE)).exists()
            if student.joined_on and student.joined_on >= month and not studied:
                # shu oy qo'shilgan va bir marta ham kelmagan — xato kiritilgan: joriy oy hisobi ham bekor (oldingidek)
                student.charges.filter(month__gte=month, cancelled=False).update(cancelled=True, cancel_reason=reason)
            student.group = None
            student.save(update_fields=['group'])
            send_to_waiting(student, from_group=group.name, today=today)
            return 'waiting'
        first = rest[0]                    # qolgan guruhlardan biri asosiy bo'ladi
        student.group = first.group
        student.save(update_fields=['group'])
        _end(first, today)
    else:
        e = student.enrollments.filter(group=group, left_on__isnull=True).first()
        if e is None:
            return 'removed'
        _end(e, today)
    refresh_month(student, reason)
    return 'removed'


def _end(enrollment, today):
    """Qo'shimcha guruh yozuvini yopish: hisob yozilmagan bo'lsa — o'chiriladi (xato kiritilgan), bo'lsa — chiqqan sana."""
    if not enrollment.student.charges.filter(group=enrollment.group).exists():
        enrollment.delete()
    else:
        enrollment.left_on = today
        enrollment.save(update_fields=['left_on'])


@transaction.atomic
def move(student, from_group, to_group, reason):
    """Bir guruhdan boshqasiga o'tkazish (shu tashkilot ichida)."""
    groups = [g.pk for g, _ in memberships(student)]
    if to_group.pk in groups:                 # u guruhda allaqachon bor — faqat bu guruhdan chiqadi
        return remove_from_group(student, from_group, reason)
    if student.group_id == from_group.pk:
        student.group = to_group
        if to_group.branch_id != student.branch_id:
            student.branch = to_group.branch
        student.save(update_fields=['group', 'branch'])
    else:
        e = student.enrollments.filter(group=from_group, left_on__isnull=True).first()
        if e is not None:
            _end(e, timezone.localdate())
        e2, created = Enrollment.objects.get_or_create(student=student, group=to_group, defaults={'joined_on': timezone.localdate()})
        if not created and e2.left_on:
            e2.left_on = None
            e2.save(update_fields=['left_on'])
    refresh_month(student, reason)
    return 'moved'


def clean_phone(raw):
    """Telefonni tekshiradi: yaroqli bo'lsa '+998 ..' ko'rinishi, bo'sh bo'lsa '', yaroqsiz bo'lsa None."""
    raw = (raw or '').strip()
    if not raw:
        return ''
    return normalize_phone(raw)
