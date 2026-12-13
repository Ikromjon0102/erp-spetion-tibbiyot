"""Moliya hisobotlari: ma'lumotlarni tayyorlaydi (ekranda ko'rsatish, Excel va PDF uchun bir xil shakl).

Hisobot: {'key', 'title', 'subtitle', 'headers', 'kinds', 'rows', 'totals', 'summary'}
  kinds  — ustun turi: text | money | date | int | pct
  totals — oxirgi "Jami" qatori (yoki None); summary — [(nom, summa)] qo'shimcha jamlanma.
"""
import re
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from academics.models import Group
from accounts.models import Student

from .models import BillingSettings, Payment, StudentDiscount
from .services import summaries, summaries_for, ZERO

REPORTS = [
    ('oylik', "Oylik kutilayotgan tushum", "Tanlangan oy: har o'quvchining to'liq narxi, chegirma/grant, chala oy va kutilayotgan summa. "
                                          "Chegirma turi, sinf, tashkilot bo'yicha filtr"),
    ('qarzdorlar', "Qarzdorlar ro'yxati", "Kim qancha qarz va qaysi qismi muddati o'tgan"),
    ('tushum', 'Tushum (kassa)', "Tanlangan davrdagi to'lovlar: sana, usul, qabul qilgan xodim. Bir kunni tanlasangiz — kunlik kassa"),
    ('sinflar', "Sinflar bo'yicha hisob", "Har bir sinf: hisoblangan, to'langan, qarz va yig'ilish foizi"),
    ('chegirmalar', "Chegirmalar ro'yxati", "Kimda qanday chegirma bor va oyiga qancha tejaydi"),
]
TITLES = {k: t for k, t, _ in REPORTS}


def real_students(user=None):
    """Haqiqiy o'quvchilar (sinov hisobining namunaviy o'quvchilari — `sinov_...` — chiqarib tashlanadi).
    `user` berilsa, faqat shu xodim ko'ra oladigan filiallar o'quvchilari qaytadi."""
    qs = Student.objects.exclude(user__username__startswith='sinov_').filter(user__is_active=True)
    if user is not None:
        from org.scope import scope_students
        qs = scope_students(qs, user)
    return qs


def _natural(name):
    m = re.match(r'\s*(\d+)', name or '')
    return (int(m.group(1)) if m else 999, name or '')


def _fio(student):
    return f'{student.user.last_name} {student.user.first_name}'.strip() or student.user.username


def _parent(student, with_phone):
    p = next(iter(student.parents.all()), None)
    if not p:
        return ''
    name = p.get_full_name() or p.username
    return f'{name} {p.phone}'.strip() if with_phone and p.phone else name


def _base(key, subtitle=''):
    return {'key': key, 'title': TITLES[key], 'subtitle': subtitle, 'headers': [], 'kinds': [], 'rows': [], 'totals': None, 'summary': []}


def _sum_cols(rows, indexes, label_idx=0):
    totals = [''] * len(rows[0]) if rows else []
    if not rows:
        return None
    totals[label_idx] = 'JAMI'
    for i in indexes:
        totals[i] = sum((r[i] for r in rows), ZERO)
    return totals


def qarzdorlar(group_id=None, with_phone=False, today=None, user=None):
    today = today or timezone.localdate()
    qs = real_students(user).select_related('user', 'group').prefetch_related('parents')
    group = Group.objects.filter(pk=group_id).first() if group_id else None
    if group and user is not None:
        from org.scope import scope_groups
        group = scope_groups(Group.objects.filter(pk=group.pk), user).first()
    if group:
        from academics.enrollment import member_q
        qs = qs.filter(member_q([group.pk])).distinct()
    students = list(qs)
    sums = summaries_for(user, [s.pk for s in students], today)
    rep = _base('qarzdorlar', f"{today:%d.%m.%Y} holatiga" + (f' · {group.name}' if group else ' · barcha sinflar'))
    rep['headers'] = ["O'quvchi", 'Sinf', 'Ota-ona'] + (['Hisoblangan', "To'langan", 'Qarz', "Muddati o'tgan"])
    rep['kinds'] = ['text', 'text', 'text', 'money', 'money', 'money', 'money']
    rows = []
    for s in students:
        x = sums[s.pk]
        if x['debt'] > 0:
            rows.append([_fio(s), s.group.name if s.group else '—', _parent(s, with_phone), x['charged'], x['paid'], x['debt'], x['overdue']])
    rows.sort(key=lambda r: (-r[5], r[0]))
    rep['rows'], rep['totals'] = rows, _sum_cols(rows, [3, 4, 5, 6])
    return rep


def tushum(date_from=None, date_to=None, today=None, user=None):
    today = today or timezone.localdate()
    date_to = date_to or today
    date_from = date_from or date_to.replace(day=1)
    if date_from > date_to:
        date_from, date_to = date_to, date_from
    pay_qs = Payment.objects.filter(voided=False, paid_on__range=(date_from, date_to))
    if user is not None:
        from org.scope import scope_payments
        pay_qs = scope_payments(pay_qs, user)
    pays = list(pay_qs.exclude(student__user__username__startswith='sinov_')
                .select_related('student__user', 'student__group', 'received_by').order_by('paid_on', 'id'))
    period = f'{date_from:%d.%m.%Y}' if date_from == date_to else f'{date_from:%d.%m.%Y} — {date_to:%d.%m.%Y}'
    rep = _base('tushum', period)
    rep['headers'] = ['Sana', 'Chek', "O'quvchi", 'Sinf', 'Usul', 'Summa', 'Qabul qilgan', 'Izoh']
    rep['kinds'] = ['date', 'text', 'text', 'text', 'text', 'money', 'text', 'text']
    rows, by_method = [], defaultdict(lambda: ZERO)
    for p in pays:
        rows.append([p.paid_on, p.receipt_no, _fio(p.student), p.student.group.name if p.student.group else '—', p.get_method_display(),
                     p.amount, (p.received_by.get_full_name() or p.received_by.username) if p.received_by else '—', p.note])
        by_method[p.get_method_display()] += p.amount
    rep['rows'], rep['totals'] = rows, _sum_cols(rows, [5], label_idx=0)
    rep['summary'] = [(f'{k} bo\'yicha', v) for k, v in by_method.items()]
    rep['params'] = {'date_from': date_from, 'date_to': date_to}
    return rep


def sinflar(today=None, user=None):
    today = today or timezone.localdate()
    by_group = defaultdict(list)
    for s in real_students(user).select_related('group'):
        by_group[s.group].append(s.pk)
    sums = summaries([pk for ids in by_group.values() for pk in ids], today)
    rep = _base('sinflar', f'{today:%d.%m.%Y} holatiga')
    rep['headers'] = ['Sinf', "O'quvchilar", 'Hisoblangan', "To'langan", 'Qarz', 'Avans', "Yig'ilish (%)"]
    rep['kinds'] = ['text', 'int', 'money', 'money', 'money', 'money', 'pct']
    rows = []
    for group in sorted(by_group, key=lambda g: _natural(g.name if g else '')):
        ids = by_group[group]
        charged = sum((sums[i]['charged'] for i in ids), ZERO)
        paid = sum((min(sums[i]['paid'], sums[i]['charged']) for i in ids), ZERO)   # avans hisobga olinmaydi
        rows.append([group.name if group else 'Sinfsiz', len(ids), charged, sum((sums[i]['paid'] for i in ids), ZERO),
                     sum((sums[i]['debt'] for i in ids), ZERO), sum((sums[i]['advance'] for i in ids), ZERO),
                     round(100 * paid / charged) if charged else 0])
    rep['rows'] = rows
    if rows:
        totals = _sum_cols(rows, [1, 2, 3, 4, 5])
        charged_all = totals[2]
        totals[6] = round(100 * (totals[3] - totals[5]) / charged_all) if charged_all else 0
        rep['totals'] = totals
    return rep


def chegirmalar(today=None, user=None):
    today = today or timezone.localdate()
    rep = _base('chegirmalar', f'{today:%d.%m.%Y} holatiga')
    rep['headers'] = ["O'quvchi", 'Sinf', 'Chegirma', 'Foiz', 'Qaysi oydan', 'Qaysi oygacha', 'Sabab', 'Oyiga tejaydi']
    rep['kinds'] = ['text', 'text', 'text', 'pct', 'text', 'text', 'text', 'money']
    rows = []
    qs = (StudentDiscount.objects.select_related('student__user', 'student__group', 'discount')
          .exclude(student__user__username__startswith='sinov_'))
    if user is not None:
        from org.scope import scope_via_student
        qs = scope_via_student(qs, user)
    from .services import org_of, price_for
    cfgs = {}
    for sd in qs.select_related('student__group', 'student__branch__organization'):
        org = org_of(sd.student)
        price = price_for(sd.student, cfgs.setdefault(org.pk, BillingSettings.get(org)))
        saving = (price * sd.discount.percent / Decimal(100)).quantize(Decimal(1))
        rows.append([_fio(sd.student), sd.student.group.name if sd.student.group else '—', sd.discount.name, sd.discount.percent,
                     f'{sd.valid_from:%m.%Y}' if sd.valid_from else 'boshidan', f'{sd.valid_to:%m.%Y}' if sd.valid_to else 'muddatsiz',
                     sd.note, saving])
    rows.sort(key=lambda r: (-r[3], r[0]))
    rep['rows'], rep['totals'] = rows, _sum_cols(rows, [7])
    return rep


def oylik(month=None, discount=None, group_id=None, org_id=None, today=None, user=None):
    """Oyning kutilayotgan tushumi - shu oyning haqiqiy hisoblaridan (Charge): to'liq narx - chegirma - chala oy = kutilayotgan.
    discount: '' hammasi | 'none' chegirmasiz | 'any' chegirmali | 'partial' chala oy | '<id>' shu chegirma."""
    from .models import Charge, Discount
    from .services import _assignments, best_discount, ensure_charges, first_of_month, price_after
    today = today or timezone.localdate()
    month = first_of_month(month or today)
    st = Student.objects.exclude(user__username__startswith='sinov_')
    if user is not None:
        from org.scope import scope_students
        st = scope_students(st, user)
    if org_id:
        st = st.filter(branch__organization_id=org_id)
    group = Group.objects.filter(pk=group_id).first() if group_id else None
    if group:
        from academics.enrollment import member_q
        st = st.filter(member_q([group.pk])).distinct()
    ids = list(st.values_list('pk', flat=True))
    if month <= first_of_month(today):
        ensure_charges(ids, today)
    charges = []
    for i in range(0, len(ids), 400):
        charges += list(Charge.objects.filter(student_id__in=ids[i:i + 400], month=month, cancelled=False)
                        .select_related('student__user', 'student__group', 'group'))
    assign = _assignments({c.student_id for c in charges})
    wanted = Discount.objects.filter(pk=discount).first() if discount and str(discount).isdigit() else None
    title = {'none': 'chegirmasiz', 'any': 'chegirmalilar', 'partial': 'chala oy'}.get(discount) or (wanted.name if wanted else '')
    rep = _base('oylik', f"{month:%m.%Y}" + (f' · {title}' if title else '') + (f' · {group.name}' if group else ''))
    rep['headers'] = ["O'quvchi", 'Sinf / guruh', "To'liq narx", 'Chegirma', 'Chegirma (−)', 'Chala oy', 'Chala oy (−)', 'Kutilayotgan']
    rep['kinds'] = ['text', 'text', 'money', 'text', 'money', 'text', 'money', 'money']
    rows, by_disc, partial_n = [], defaultdict(lambda: [0, ZERO]), 0
    for c in charges:
        if discount == 'none' and c.discount_percent:
            continue
        if discount == 'any' and not c.discount_percent:
            continue
        if discount == 'partial' and not c.partial:
            continue
        a = best_discount(assign[c.student_id], month) if c.discount_percent else None
        if wanted and (a is None or a.discount_id != wanted.pk):
            continue
        after_disc = price_after(c.base_price, c.discount_percent)
        disc_cut, part_cut = c.base_price - after_disc, (after_disc - c.amount) if c.partial else ZERO
        pct = f'{Decimal(c.discount_percent).normalize():f}'
        label = f'{a.discount.name} −{pct}%' if a else (c.discount_label or f'−{pct}%') if c.discount_percent else '—'
        where = c.group.name if c.group_id else (c.student.group.name if c.student.group_id else (c.student.left_group_name or '—'))
        rows.append([_fio(c.student), where, c.base_price, label, disc_cut, c.days_label or '—', part_cut, c.amount])
        key = label if c.discount_percent else 'Chegirmasiz'
        by_disc[key][0] += 1
        by_disc[key][1] += c.amount
        partial_n += bool(c.partial)
    rows.sort(key=lambda r: (_natural(r[1]), r[0]))
    rep['rows'], rep['totals'] = rows, _sum_cols(rows, [2, 4, 6, 7])
    order = sorted(by_disc.items(), key=lambda kv: (kv[0] == 'Chegirmasiz', kv[0]))
    rep['summary'] = [(f"{k}: {n} ta, kutilayotgan", amt) for k, (n, amt) in order]
    if rows:
        rep['summary'].append((f"Chala oy: {partial_n} ta, kamaygan summa", rep['totals'][6]))
    rep['params'] = {'month': month}
    return rep


def build(key, params, with_phone=False, user=None):
    if key == 'oylik':
        from datetime import date
        raw = (params.get('oy') or '').strip()
        try:
            month = date.fromisoformat(f'{raw}-01') if raw else None
        except ValueError:
            month = None
        gid, oid = params.get('sinf'), params.get('tashkilot')
        return oylik(month, params.get('chegirma') or '', int(gid) if gid and str(gid).isdigit() else None,
                     int(oid) if oid and str(oid).isdigit() else None, user=user)
    if key == 'qarzdorlar':
        gid = params.get('sinf')
        return qarzdorlar(int(gid) if gid and str(gid).isdigit() else None, with_phone, user=user)
    if key == 'tushum':
        from datetime import date
        parse = lambda v: date.fromisoformat(v) if v else None
        try:
            return tushum(parse(params.get('dan')), parse(params.get('gacha')), user=user)
        except ValueError:
            return tushum(user=user)
    if key == 'sinflar':
        return sinflar(user=user)
    if key == 'chegirmalar':
        return chegirmalar(user=user)
    raise KeyError(key)
