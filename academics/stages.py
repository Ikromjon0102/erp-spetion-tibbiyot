"""O'quv markaz: guruh bosqichini yakunlash va keyingisiga o'tkazish (docs/markaz-bosqichlar.md, 4-bosqich).

Oqim: ustoz har o'quvchiga «o'tdi / qayta o'qiydi / ketdi» belgilaydi → rahbarga yuboradi → rahbar tuzatadi va tasdiqlaydi.
Tasdiqlanguncha hech narsa o'zgarmaydi. Tasdiqlanganda (`approve`, bitta tranzaksiya):
- guruh: keyingi bosqichga / shu bosqichda davom (Junior, Matematika — bitta bosqichli kurslar) / kurs tugadi (IELTS Max);
- yangi narx KEYINGI oyning 1-sanasidan: joriy oy hisobi o'zgarmaydi (founder, 2026-12-03), chegirmalar saqlanadi;
- «qayta o'qiydi» — shu bosqichdagi boshqa guruhga (joriy oy ikkinchi marta hisoblanmaydi), «ketdi» — guruhdan chiqadi,
  boshqa guruhi bo'lmasa «Chiqqanlar»ga o'tadi; joriy oy to'liq qoladi.
"""
import calendar
import re
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from .enrollment import members
from .models import Enrollment, Group, StageFinish, StageResult

CENTER = 'center'
SOON_DAYS = 14          # tugashiga shuncha kun qolganda eslatma va ustozda «Yakunlash» tugmasi
Result, After, Status = StageResult.Result, StageFinish.After, StageFinish.Status


class StageError(Exception):
    """Tasdiqlab bo'lmaydi — matni foydalanuvchiga ko'rsatiladi."""


# ---------------------------------------------------------------- muddat va holat

def add_months(day, n):
    y, m = divmod(day.year * 12 + day.month - 1 + n, 12)
    return date(y, m + 1, min(day.day, calendar.monthrange(y, m + 1)[1]))


def next_month(day):
    return add_months(day.replace(day=1), 1)


def months_of(group):
    return group.stage_months or (group.level.duration_months if group.level_id else 0) or 3


def ends_on(group):
    """Bosqichning rejadagi oxirgi kuni (boshlangan sana kiritilmagan bo'lsa None)."""
    return add_months(group.stage_started_on, months_of(group)) - timedelta(days=1) if group.stage_started_on and group.level_id else None


STATES = {'nolevel': 'Bosqich tanlanmagan', 'nodate': 'Sana kiritilmagan', 'going': "O'qiyapti", 'soon': 'Tugayapti',
          'over': "Muddati o'tgan", 'draft': "Ustoz to'ldiryapti", 'sent': 'Tasdiqlash kerak'}


def state_of(group, finish=None, today=None):
    """Guruh holati (STATES kaliti). `finish` — ochiq yakunlash."""
    today = today or timezone.localdate()
    if not group.level_id:
        return 'nolevel'
    if finish is not None and finish.status == Status.SENT:
        return 'sent'
    end = ends_on(group)
    if end is not None and today > end:
        return 'over'
    if end is not None and (end - today).days <= SOON_DAYS:
        return 'soon'
    if finish is not None and finish.results.exists():
        return 'draft'
    return 'nodate' if end is None else 'going'


def progress(group, today=None):
    """«2-oy / 3» yoki ''."""
    end = ends_on(group)
    if end is None:
        return ''
    today, total = today or timezone.localdate(), months_of(group)
    n = next((i for i in range(1, total + 1) if today < add_months(group.stage_started_on, i)), total)
    return f'{n}-oy / {total}'


def center_groups(qs=None):
    return ((Group.objects.all() if qs is None else qs).filter(branch__organization__kind=CENTER)
            .select_related('branch__organization', 'level__course'))


def open_map(groups):
    """{guruh_id: ochiq yakunlash}"""
    return {f.group_id: f for f in StageFinish.objects.filter(group__in=groups).exclude(status=Status.APPROVED)}


def reminders(groups, today=None):
    """Panel eslatmasi: {'sent': n, 'over': n, 'soon': n} — hammasi nol bo'lsa None."""
    groups = list(groups)
    opened, out = open_map(groups), {'sent': 0, 'over': 0, 'soon': 0}
    for g in groups:
        st = state_of(g, opened.get(g.pk), today)
        if st in out:
            out[st] += 1
    return out if any(out.values()) else None


# ---------------------------------------------------------------- natijalarni belgilash

def students_of(group):
    return list(members(group).filter(user__is_active=True).select_related('user', 'group').order_by('user__last_name', 'user__first_name'))


def open_finish(group, create=False):
    """Guruhning ochiq (tasdiqlanmagan) yakunlashi. Guruh bosqichi qo'lda o'zgartirilgan bo'lsa, eskisi yaroqsiz — o'chiriladi."""
    f = StageFinish.objects.filter(group=group).exclude(status=Status.APPROVED).first()
    if f is not None and f.level_id != group.level_id:
        f.delete()
        f = None
    if f is None and create:
        f, _ = StageFinish.objects.exclude(status=Status.APPROVED).get_or_create(
            group=group, defaults={'level': group.level, 'group_name': group.name, 'started_on': group.stage_started_on})
    return f


def parse_score(raw):
    """Ball: bo'sh yoki 0–100 (6.5 va 6,5 ham). Noto'g'ri bo'lsa StageError."""
    from decimal import Decimal, InvalidOperation
    raw = (raw or '').strip().replace(',', '.')
    if not raw:
        return None
    try:
        value = Decimal(raw)
        ok = value.is_finite() and 0 <= value <= 100
    except InvalidOperation:
        ok = False
    if not ok:
        raise StageError(f"Ball noto'g'ri: «{raw[:10]}» (0 dan 100 gacha son yozing)")
    return value.quantize(Decimal('0.1'))


def read_marks(post, students):
    """POST → {o'quvchi_id: {'result', 'score', ['target', 'target_new']}}: r_<id>, b_<id>, g_<id> maydonlari."""
    out = {}
    for s in students:
        result = post.get(f'r_{s.pk}', '')
        row = {'result': result if result in Result.values else '', 'score': parse_score(post.get(f'b_{s.pk}'))}
        if f'g_{s.pk}' in post:
            raw = post[f'g_{s.pk}']
            row['target_id'] = int(raw) if raw.isdigit() else None
            row['target_new'] = raw == 'new'
        out[s.pk] = row
    return out


@transaction.atomic
def save_marks(finish, marks):
    for sid, row in marks.items():
        StageResult.objects.update_or_create(finish=finish, student_id=sid, defaults=row)


def results_map(finish):
    return {r.student_id: r for r in finish.results.all()} if finish is not None else {}


def unmarked(finish, students):
    done = {sid for sid, r in results_map(finish).items() if r.result}
    return [s for s in students if s.pk not in done]


def send(finish, user):
    """Ustoz → rahbar. Hamma o'quvchi belgilangan bo'lishi kerak."""
    students = students_of(finish.group)
    if not students:
        raise StageError("Guruhda o'quvchi yo'q")
    left = unmarked(finish, students)
    if left:
        raise StageError(f"{len(left)} ta o'quvchi belgilanmagan")
    finish.status, finish.sent_by, finish.sent_at, finish.note = Status.SENT, user, timezone.now(), ''
    finish.save(update_fields=['status', 'sent_by', 'sent_at', 'note'])


def send_back(finish, note=''):
    finish.status, finish.note = Status.DRAFT, note[:300]
    finish.save(update_fields=['status', 'note'])


# ---------------------------------------------------------------- tasdiqlash

def default_after(group):
    """Standart tanlov: keyingi bosqich bo'lsa — o'tadi; bitta bosqichli kurs (Junior, Matematika) — davom etadi; zanjir oxiri — tugadi."""
    if group.level.next_level():
        return After.NEXT
    return After.SAME if group.level.course.levels.filter(is_active=True).count() <= 1 else After.FINISH


def suggest_name(group, level):
    """Guruh nomida eski bosqich nomi bo'lsa — yangisiga almashtiradi («Beginner 4-6 M» → «Elementary 4-6 M»)."""
    if level is None or not group.level_id:
        return group.name
    return re.sub(r'(?<!\w)' + re.escape(group.level.name) + r'(?!\w)', lambda m: level.name, group.name, flags=re.I)[:50]


def repeat_targets(group, qs):
    """Qayta o'qiydiganlar uchun guruhlar: shu tashkilotda shu bosqichdagi boshqa guruhlar (`qs` — rahbarga ochiq guruhlar)."""
    return list(center_groups(qs).filter(branch__organization_id=group.branch.organization_id, level_id=group.level_id)
                .exclude(pk=group.pk).order_by('branch__order', 'name'))


def _name_taken(group, name, exclude=None):
    qs = Group.objects.filter(branch_id=group.branch_id, name__iexact=name)
    return (qs.exclude(pk=exclude) if exclude else qs).exists()


def _end_enrollment(e, today):
    e.left_on = today
    e.save(update_fields=['left_on'])
    e.student.charges.filter(group_id=e.group_id, month__gte=next_month(today), cancelled=False) \
        .update(cancelled=True, cancel_reason='Guruhdan chiqdi')


def _leave(student, group, today, graduated=False):
    """Guruhdan chiqadi. Boshqa guruhi bo'lmasa o'quvchi «Chiqqanlar»ga o'tadi (True); kursni tugatgan bo'lsa — «Bitirgan» belgisi
    bilan. Joriy oy hisobi qoladi."""
    extra = student.enrollments.filter(left_on__isnull=True).select_related('group__branch', 'student')
    if student.group_id != group.pk:
        for e in extra.filter(group=group):
            _end_enrollment(e, today)
        return False
    other = extra.exclude(group=group).order_by('pk').first()
    if other is None:
        student.leave(reason=student.GRADUATED if graduated else '')
        return True
    student.group = other.group                # qolgan guruhi asosiy bo'ladi: keyingi oydan asosiy hisob shu guruhniki
    student.save(update_fields=['group'])
    _end_enrollment(other, today)
    return False


def _move(student, group, target, today):
    """Shu bosqichni boshqa guruhda qayta o'qiydi. Joriy oy hisobi o'zgarmaydi, yangi guruh keyingi oydan hisoblanadi."""
    there = student.enrollments.filter(group=target).select_related('student').first()
    if student.group_id == group.pk:
        student.group = target
        student.save(update_fields=['group'])
        if there is not None and there.active:
            _end_enrollment(there, today)
        return
    for e in student.enrollments.filter(group=group, left_on__isnull=True).select_related('student'):
        _end_enrollment(e, today)
    if student.group_id == target.pk or (there is not None and there.active):
        return
    if there is None:
        Enrollment.objects.create(student=student, group=target, joined_on=next_month(today))
        return
    if student.charges.filter(group=target).exists():      # eski oylik hisoblari buzilmasin
        raise StageError(f"{student.user.get_full_name()} «{target.name}» guruhida avval o'qigan — boshqa guruhni tanlang")
    there.joined_on, there.left_on = next_month(today), None
    there.save(update_fields=['joined_on', 'left_on'])


@transaction.atomic
def approve(finish_id, user, *, after, allowed_targets, name='', new_group='', started_on=None, own_price_off=False, today=None):
    """Rahbar tasdiqlaydi. `allowed_targets` — qayta o'qiydiganlar uchun ruxsat etilgan guruhlar. Natija: jurnal uchun xulosa (dict)."""
    from billing.models import BillingSettings
    from billing.services import ensure_charges, group_price
    today = today or timezone.localdate()
    finish = StageFinish.objects.select_for_update().get(pk=finish_id)
    if finish.status == Status.APPROVED:
        raise StageError('Bu bosqich allaqachon tasdiqlangan')
    group = Group.objects.select_for_update().get(pk=finish.group_id)
    if group.level_id != finish.level_id:
        raise StageError("Guruh bosqichi shu orada o'zgargan — sahifani yangilang")
    level, nxt = group.level, group.level.next_level()
    if after not in After.values or (after == After.NEXT and nxt is None):
        raise StageError("Guruh keyin nima qilishini tanlang")
    students = students_of(group)
    left_out = unmarked(finish, students)
    if left_out:
        raise StageError(f"{len(left_out)} ta o'quvchi belgilanmagan: " + ', '.join(s.user.get_full_name() for s in left_out[:3]))
    results = results_map(finish)
    repeats = [s for s in students if results[s.pk].result == Result.REPEAT] if after != After.SAME else []
    name, new_group = ' '.join(name.split())[:50] or group.name, ' '.join(new_group.split())[:50]
    allowed = {g.pk: g for g in allowed_targets if g.pk != group.pk and g.level_id == level.pk}
    for s in repeats:
        if not results[s.pk].target_new and results[s.pk].target_id not in allowed:
            raise StageError(f"{s.user.get_full_name()} qaysi guruhda qayta o'qishini tanlang")
    if name.lower() != group.name.lower() and _name_taken(group, name, group.pk):
        raise StageError(f"Bu filialda «{name}» nomli guruh bor — boshqa nom yozing")
    fresh = None
    if any(results[s.pk].target_new for s in repeats):
        if not new_group:
            raise StageError("Qayta o'qiydiganlar uchun yangi guruh nomini yozing")
        if new_group.lower() == name.lower() or _name_taken(group, new_group, group.pk):
            raise StageError(f"Bu filialda «{new_group}» nomli guruh bor — boshqa nom yozing")

    # Joriy oy hisoblari hali yozilmagan bo'lsa — eski narx va eski guruh bilan oldin yoziladi
    for s in students:
        ensure_charges([s.pk], today)
    cfg = BillingSettings.get(group.branch.organization)
    finish.started_on = group.stage_started_on
    old_name, old_price = group.name, group_price(group, cfg, today.replace(day=1))

    group.name = name
    if after == After.NEXT:
        group.level = nxt
        if own_price_off:
            group.monthly_price = None
    group.stage_started_on = None if after == After.FINISH else (started_on or today)
    group.save()
    if any(results[s.pk].target_new for s in repeats):
        fresh = Group.objects.create(name=new_group, year=group.year, branch=group.branch, level=level,
                                     monthly_price=None if level.monthly_price == old_price else old_price)

    gone = moved = 0
    for s in students:
        r = results[s.pk]
        if r.result == Result.LEFT or (r.result == Result.PASSED and after == After.FINISH):
            gone += _leave(s, group, today, graduated=r.result == Result.PASSED and after == After.FINISH)
        elif r.result == Result.REPEAT and after != After.SAME:
            target = fresh if r.target_new else allowed[r.target_id]
            _move(s, group, target, today)
            r.target = target
            r.save(update_fields=['target'])
            moved += 1
    StageResult.objects.filter(finish=finish).exclude(student__in=students).delete()     # shu orada guruhdan chiqib ketganlar

    finish.status, finish.approved_by, finish.approved_at = Status.APPROVED, user, timezone.now()
    finish.after, finish.group_name = after, old_name
    if after == After.NEXT:
        finish.next_level, finish.old_price, finish.price_from = nxt, old_price, next_month(today)
    finish.save()
    counts = {v: sum(1 for s in students if results[s.pk].result == v) for v in Result.values}
    return {'group': group, 'old_name': old_name, 'level': level, 'next_level': group.level if after == After.NEXT else None,
            'counts': counts, 'gone': gone, 'moved': moved, 'new_group': fresh, 'price_from': finish.price_from,
            'old_price': old_price, 'new_price': group_price(group, cfg)}
