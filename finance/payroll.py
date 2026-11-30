"""Oylik hisoblash.

- Qat'iy oylik: qoidadagi summa.
- Foiz: xodimning (ustozning) o'quvchilari shu oy qilgan haqiqiy to'lovlaridan foiz. Bekor qilingan to'lov hisobga olinmaydi.
  Guruhda bir nechta ustoz dars bersa, o'quvchining to'lovi ustozlar o'rtasida teng bo'linadi (markazda odatda bitta ustoz).
"""
from collections import defaultdict
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from academics.models import Teaching
from billing.models import Payment

from .models import (SALARY_CATEGORY, STAFF_SALARY_CATEGORY, TEACHER_ADVANCE_CATEGORY, Expense, ExpenseCategory, Payslip,
                     SalaryPayment, SalaryRule)

ZERO = Decimal(0)


def percent_base(employee, branch, month):
    """(ustozga tegishli to'lovlar yig'indisi, o'quvchi to'lovlari soni) — shu filial va oy bo'yicha."""
    month = month.replace(day=1)
    group_ids = set(Teaching.objects.filter(teacher=employee, group__branch=branch).values_list('group_id', flat=True))
    if not group_ids:
        return ZERO, 0
    teachers_per_group = {row['group_id']: row['n'] for row in
                          Teaching.objects.filter(group_id__in=group_ids, teacher__isnull=False).values('group_id')
                          .annotate(n=Count('teacher', distinct=True))}
    from academics.enrollment import member_q
    payments = list(Payment.objects.filter(member_q(group_ids, 'student__'), voided=False, paid_on__year=month.year,
                                           paid_on__month=month.month, student__branch=branch).distinct().select_related('student'))
    shares = _group_shares({p.student_id for p in payments}, month)
    total, count = ZERO, 0
    for p in payments:
        # bir o'quvchi bir nechta guruhda (o'quv markaz): to'lov guruhlar o'rtasida o'sha oy hisoblari ulushida bo'linadi
        for gid, share in shares.get(p.student_id, {p.student.group_id: Decimal(1)}).items():
            if gid in group_ids:
                total += Decimal(p.amount) * share / max(teachers_per_group.get(gid, 1), 1)
        count += 1
    return total, count


def _group_shares(student_ids, month):
    """{o'quvchi: {guruh: ulush}} — oy hisoblari bo'yicha (asosiy hisob — asosiy guruhniki). Hisob yo'q bo'lsa — teng."""
    from academics.enrollment import student_group_ids
    from accounts.models import Student
    from billing.models import Charge
    out = {}
    charges = defaultdict(dict)
    for sid, gid, main_gid, amount in Charge.objects.filter(student_id__in=student_ids, month=month, cancelled=False)             .values_list('student_id', 'group_id', 'student__group_id', 'amount'):
        g = gid or main_gid
        charges[sid][g] = charges[sid].get(g, ZERO) + Decimal(amount)
    for s in Student.objects.filter(pk__in=student_ids):
        c = charges.get(s.pk)
        if c and sum(c.values()) > 0:
            tot = sum(c.values())
            out[s.pk] = {g: v / tot for g, v in c.items()}
        else:
            gids = student_group_ids(s) or {s.group_id}
            out[s.pk] = {g: Decimal(1) / len(gids) for g in gids}
    return out


def calculate(employee, branch, month):
    """(qoida, hisoblangan summa, izoh) yoki qoida bo'lmasa (None, 0, '')."""
    rule = SalaryRule.current(employee, branch, month)
    if rule is None:
        return None, ZERO, ''
    if rule.kind == SalaryRule.Kind.FIXED:
        return rule, Decimal(rule.amount), "Qat'iy oylik"
    base, count = percent_base(employee, branch, month)
    amount = (base * rule.percent / Decimal(100)).quantize(Decimal(1), ROUND_HALF_UP)
    note = f"To'lovlar {base:,.0f} so'm ({count} ta) × {rule.percent:g}%".replace(',', ' ')
    return rule, amount, note


@transaction.atomic
def ensure_payslips(branch, month):
    """Filialdagi qoidasi bor xodimlar uchun oy oyligini yaratadi yoki hisoblangan summani yangilaydi
    (mukofot, ushlanma va to'lovlarga tegmaydi). Yaratilgan/yangilangan sonini qaytaradi."""
    month = month.replace(day=1)
    employees = {r.employee for r in SalaryRule.objects.filter(branch=branch).select_related('employee')}
    done = 0
    for employee in sorted(employees, key=lambda e: (e.last_name, e.first_name)):
        rule, amount, note = calculate(employee, branch, month)
        if rule is None:
            continue
        slip, created = Payslip.objects.get_or_create(employee=employee, branch=branch, month=month,
                                                      defaults={'kind': rule.kind, 'base_amount': amount, 'calc_note': note})
        if not created and (slip.kind, slip.base_amount, slip.calc_note) != (rule.kind, amount, note):
            slip.kind, slip.base_amount, slip.calc_note = rule.kind, amount, note
            slip.save(update_fields=['kind', 'base_amount', 'calc_note'])
        done += 1
    return done


def salary_category(employee=None, kind=None):
    """Ustoz: avans — «Ustozlarga avans», oylik — «Ustozlarga oylik»; boshqa xodimlar — «Texnik xodimlar oyligi»."""
    if employee is not None and not employee.is_teacher:
        name = STAFF_SALARY_CATEGORY
    elif kind == SalaryPayment.Kind.ADVANCE:
        name = TEACHER_ADVANCE_CATEGORY
    else:
        name = SALARY_CATEGORY
    return ExpenseCategory.objects.get_or_create(name=name, defaults={'order': 5, 'is_system': True})[0]


@transaction.atomic
def pay(payslip, amount, kind, paid_on, method, user):
    """Oylikdan to'lov yozadi va avtomatik oylik xarajatini yaratadi (ustoz avansi/oyligi yoki texnik xodimlar oyligi).
    Aynan shu to'lov 30 soniya ichida qayta kelsa (tugma ikki marta bosilgan) — yangisi yozilmaydi, avvalgisi qaytadi."""
    Payslip.objects.select_for_update().filter(pk=payslip.pk).first()
    dup = SalaryPayment.objects.filter(payslip=payslip, amount=amount, kind=kind, paid_on=paid_on, method=method, created_by=user,
                                       created_at__gte=timezone.now() - timedelta(seconds=30)).first()
    if dup:
        return dup
    name = payslip.employee.get_full_name() or payslip.employee.username
    label = 'Avans' if kind == SalaryPayment.Kind.ADVANCE else 'Oylik'
    expense = Expense.objects.create(branch=payslip.branch, category=salary_category(payslip.employee, kind), date=paid_on, amount=amount, payee=name,
                                     method=method, created_by=user, note=f'{label} · {payslip.month:%m.%Y}')
    return SalaryPayment.objects.create(payslip=payslip, amount=amount, kind=kind, paid_on=paid_on, method=method,
                                        expense=expense, created_by=user)


@transaction.atomic
def delete_payment(payment):
    """To'lovni bekor qiladi: bog'langan oylik xarajati ham o'chadi."""
    expense = payment.expense
    payment.delete()
    if expense is not None:
        expense.delete()
