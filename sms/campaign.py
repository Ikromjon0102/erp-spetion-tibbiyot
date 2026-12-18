"""Qarzdorlarga SMS: kimga va qanday matn (yuborishdan oldin panelda ko'rsatiladi, xodim tasdiqlaydi)."""
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from billing.reports import real_students
from billing.services import for_branches, summaries, summaries_for

from .models import SmsMessage
from .services import money, normalize_phone, placeholders, render

MONTHS = ['', 'yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']
REPEAT_HOURS = 20       # bir telefonga bir matn shu vaqt ichida qayta yuborilmaydi


def _phones(student):
    out = []
    for p in student.parents.all():
        n = normalize_phone(p.phone)
        if n and n not in out:
            out.append(n)
    if not out:
        n = normalize_phone(student.user.phone)
        if n:
            out.append(n)
    return out[:2]


def debtors(user, template, branch_id=None, min_debt=1):
    """-> {'rows': [(telefon, matn, o'quvchi, filial)], 'students': n, 'no_phone': [...], 'repeat': n, 'parts': n}"""
    qs = real_students(user).select_related('user', 'branch__organization').prefetch_related('parents')
    if template.organization_id:
        qs = qs.filter(branch__organization_id=template.organization_id)
    if branch_id:
        qs = qs.filter(Q(branch_id=branch_id) | Q(enrollments__group__branch_id=branch_id, enrollments__left_on__isnull=True)).distinct()
    students = {s.pk: s for s in qs}
    sums = summaries_for(user, list(students))
    if branch_id:
        raw = summaries(list(students))
        sums = {k: for_branches(v, [branch_id]) for k, v in raw.items() if k in sums}
    per_child = bool(placeholders(template.text) & {'ism', 'summa'})
    since = timezone.now() - timedelta(hours=REPEAT_HOURS)
    recent = set(SmsMessage.objects.filter(template=template, created_at__gte=since).exclude(status=SmsMessage.Status.FAILED)
                 .values_list('phone', 'student_id' if per_child else 'phone'))
    month = MONTHS[timezone.localdate().month]
    rows, no_phone, repeat, seen, count = [], [], 0, set(), 0
    for pk, s in sorted(students.items(), key=lambda kv: (kv[1].user.last_name, kv[1].user.first_name)):
        debt = (sums.get(pk) or {}).get('debt') or 0
        if debt < max(min_debt, 1):
            continue
        count += 1
        phones = _phones(s)
        if not phones:
            no_phone.append(s)
            continue
        name = f'{s.user.last_name} {s.user.first_name}'.strip()
        text = render(template, ism=name, summa=money(debt), oy=month, tashkilot=s.branch.organization.name if s.branch_id else '')
        for phone in phones:
            key = (phone, pk if per_child else phone)
            if key in seen:
                continue
            seen.add(key)
            if key in recent:
                repeat += 1
                continue
            rows.append((phone, text, s, s.branch))
    from .services import parts
    return {'rows': rows, 'students': count, 'no_phone': no_phone, 'repeat': repeat, 'parts': sum(parts(t) for _, t, _, _ in rows),
            'per_child': per_child}
