"""Kassa qoldig'i (2026-12-21, `docs/qarorlar.md`): filial bo'yicha, har to'lov turida.

qoldiq = boshlang'ich qoldiq + kirim (to'lovlar) − chiqim (xarajat, oylik) − ketgan ko'chirish/topshirish + kelgan ko'chirish,
boshlang'ich qoldiq kiritilgan kundan (shu kun ham) bugungacha. Boshlang'ich qoldig'i kiritilmagan tur — noma'lum (None)."""
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

from billing.models import Payment

from .models import CashMove, Expense

ZERO = Decimal(0)
METHODS = CashMove.METHODS
METHOD_NAMES = dict(METHODS)


def _sum(qs, field='amount'):
    return qs.aggregate(t=Sum(field))['t'] or ZERO


def openings(branch, day=None):
    """{to'lov turi: amaldagi boshlang'ich qoldiq yozuvi} — har turda eng oxirgisi (sana, keyin kiritilgan tartibi)."""
    day = day or timezone.localdate()
    out = {}
    for m in CashMove.objects.filter(kind=CashMove.Kind.OPENING, branch=branch, voided=False, date__lte=day).order_by('-date', '-id'):
        out.setdefault(m.from_method, m)
    return out


def balance(branch, method, opening, day):
    start = opening.date
    pays = Payment.objects.filter(voided=False, method=method, paid_on__range=(start, day)) \
        .filter(Q(branch=branch) | Q(branch__isnull=True, student__branch=branch)) \
        .exclude(student__user__username__startswith='sinov_')
    spent = Expense.objects.filter(branch=branch, method=method, date__range=(start, day))
    live = CashMove.objects.filter(voided=False, date__range=(start, day))
    out = live.filter(kind__in=(CashMove.Kind.MOVE, CashMove.Kind.HANDOVER), branch=branch, from_method=method)
    inc = live.filter(kind=CashMove.Kind.MOVE, to_method=method).filter(Q(to_branch=branch) | Q(to_branch__isnull=True, branch=branch))
    return opening.amount + _sum(pays) - _sum(spent) - _sum(out) + _sum(inc)


def branch_balances(branch, day=None):
    """[{key, name, value (None — boshlang'ich qoldiq yo'q), since}], jami (faqat ma'lumlari)."""
    day = day or timezone.localdate()
    opened = openings(branch, day)
    cells = []
    for key, name in METHODS:
        o = opened.get(key)
        cells.append({'key': key, 'name': name, 'value': balance(branch, key, o, day) if o else None, 'since': o.date if o else None})
    known = [c['value'] for c in cells if c['value'] is not None]
    return {'branch': branch, 'cells': cells, 'total': sum(known, ZERO) if known else None}


def balances(branches, day=None):
    return [branch_balances(b, day) for b in branches]
