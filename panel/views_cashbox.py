"""Kassa — kirim va chiqim tranzaksiyalari bitta ro'yxatda (founder, 2026-12-06: eduschool'dagi «Moliya → Kassa» ko'rinishi).

Kirim — o'quvchi to'lovlari (`Payment`), chiqim — xarajatlar va oyliklar (`Expense`; oylik to'langanda o'zi yoziladi).
Tepada to'lov turlari bo'yicha summalar, filtrlar: sana oralig'i, kirim/chiqim, to'lov turi, xodim (kim qabul qilgan/yozgan),
o'quvchi yoki kimga. Chiqim faqat `expenses.view` ruxsati borlarga ko'rinadi. Bekor qilingan to'lov ro'yxatda turadi,
lekin summaga qo'shilmaydi.

2026-12-21: kassa harakatlari (`finance.CashMove`: boshlang'ich qoldiq, ko'chirish, qo'lda topshirish) ham ro'yxatda
(«⇄ ko'chirish», kirim/chiqim summalariga qo'shilmaydi) va tepada filial bo'yicha hozirgi qoldiq (`finance.cashbox`).
Yozish — `views_cashmove`."""
from datetime import date, timedelta
from decimal import Decimal

from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from billing import exports
from billing.models import Payment
from finance.cashbox import balances
from finance.models import CashMove, Expense
from org.scope import branches_for, scope_by_branch, scope_payments

from . import audit
from .access import panel_required, perms_of
from .views_cashmove import can_void, describe, scope_moves
from .views_expenses import _branch_filter

ZERO = Decimal(0)
MAX_DAYS = 366
# To'lov turlari (plitkalar tartibi). Xarajatlarda «to'lov tizimi» yo'q — u yerda 0 bo'ladi.
METHODS = [('cash', 'Naqd'), ('terminal', "To'lov tizimi"), ('card', 'Plastik karta'), ('transfer', "Bank o'tkazmasi")]
METHOD_NAMES = dict(METHODS)


def _date(raw):
    try:
        return date.fromisoformat(raw) if raw else None
    except ValueError:
        return None


def _period(params, today):
    """`dan`/`gacha` (YYYY-MM-DD). Ikkalasi bo'sh — bugun; faqat `dan` — o'sha kundan bugungacha.
    Teskari bo'lsa almashtiriladi, ko'pi bilan 1 yil."""
    d1, d2 = _date(params.get('dan')), _date(params.get('gacha'))
    d2 = min(d2 or today, today)
    d1 = d1 or d2
    if d1 > d2:
        d1, d2 = d2, d1
    if (d2 - d1).days > MAX_DAYS:
        d1 = d2 - timedelta(days=MAX_DAYS)
    return d1, d2


def _when(day, created_at):
    """Sana + vaqt: yozuv o'sha kuni kiritilgan bo'lsa soati ham (eduschool'dagidek «03.10.2026 | 18:14»)."""
    if created_at:
        local = timezone.localtime(created_at)
        if local.date() == day:
            return local
    return None


def _person(user):
    if not user:
        return '—'
    return user.get_full_name() or user.username


def transactions(request, d1, d2, show_out):
    """Davr ichidagi kirim (+ ruxsat bo'lsa chiqim) va kassa harakatlari qatorlari — yangisi tepada."""
    user = request.user
    granted = perms_of(user)
    branches = list(branches_for(user))
    branch = _branch_filter(request, branches)
    pays = scope_payments(Payment.objects.filter(paid_on__range=(d1, d2)), user) \
        .exclude(student__user__username__startswith='sinov_').select_related('student__user', 'student__group', 'received_by')
    if branch:
        pays = pays.filter(branch=branch)
    rows = []
    for p in pays:
        rows.append({'kind': 'in', 'day': p.paid_on, 'at': _when(p.paid_on, p.created_at), 'sort': (p.paid_on, p.created_at),
                     'who': f'{p.student.user.last_name} {p.student.user.first_name}'.strip() or p.student.user.username,
                     'student_id': p.student_id, 'group': p.student.group.name if p.student.group else '',
                     'title': "O'quvchi to'lovi", 'note': p.void_reason if p.voided else p.note, 'amount': p.amount,
                     'method': p.method, 'method_name': METHOD_NAMES.get(p.method, p.get_method_display()),
                     'staff_id': p.received_by_id, 'staff': _person(p.received_by), 'voided': p.voided,
                     'receipt': p.receipt_no, 'pk': p.pk})
    if show_out:
        exps = scope_by_branch(Expense.objects.filter(date__range=(d1, d2)), user).select_related('category', 'created_by', 'branch')
        if branch:
            exps = exps.filter(branch=branch)
        for e in exps:
            rows.append({'kind': 'out', 'day': e.date, 'at': _when(e.date, e.created_at), 'sort': (e.date, e.created_at),
                         'who': e.payee or '—', 'student_id': None, 'group': '', 'title': e.category.name, 'note': e.note,
                         'amount': e.amount, 'method': e.method, 'method_name': METHOD_NAMES.get(e.method, e.get_method_display()),
                         'staff_id': e.created_by_id, 'staff': _person(e.created_by), 'voided': False,
                         'receipt': bool(e.receipt), 'pk': e.pk})
    moves = scope_moves(CashMove.objects.filter(date__range=(d1, d2)), user).select_related('branch', 'to_branch', 'created_by')
    if branch:
        moves = moves.filter(Q(branch=branch) | Q(to_branch=branch))
    for m in moves:
        rows.append({'kind': 'move', 'move_kind': m.kind, 'day': m.date, 'at': _when(m.date, m.created_at), 'sort': (m.date, m.created_at),
                     'who': describe(m), 'student_id': None, 'group': '', 'title': m.get_kind_display(),
                     'note': m.void_reason if m.voided else m.note, 'amount': m.amount,
                     'method': m.from_method, 'to_method': m.to_method, 'method_name': METHOD_NAMES.get(m.from_method, m.from_method),
                     'staff_id': m.created_by_id, 'staff': _person(m.created_by), 'voided': m.voided,
                     'receipt': bool(m.receipt), 'pk': m.pk, 'can_void': can_void(user, m, granted)})
    rows.sort(key=lambda r: r['sort'], reverse=True)
    return rows, branches, branch


def _filtered(rows, params, by_method=True):
    tur, usul, xodim, q = params.get('tur', ''), params.get('usul', ''), params.get('xodim', ''), params.get('q', '').strip().lower()
    if tur in ('in', 'out', 'move'):
        rows = [r for r in rows if r['kind'] == tur]
    if by_method and usul in METHOD_NAMES:
        rows = [r for r in rows if usul in (r['method'], r.get('to_method'))]
    if xodim.isdigit():
        rows = [r for r in rows if r['staff_id'] == int(xodim)]
    if q:
        rows = [r for r in rows if q in r['who'].lower() or q in r['group'].lower() or q in (r['note'] or '').lower()]
    return rows


def _totals(rows):
    live = [r for r in rows if not r['voided']]
    tiles = []
    for key, name in METHODS:
        inc = sum((r['amount'] for r in live if r['kind'] == 'in' and r['method'] == key), ZERO)
        out = sum((r['amount'] for r in live if r['kind'] == 'out' and r['method'] == key), ZERO)
        tiles.append({'key': key, 'name': name, 'in': inc, 'out': out, 'net': inc - out})
    income = sum((r['amount'] for r in live if r['kind'] == 'in'), ZERO)
    spent = sum((r['amount'] for r in live if r['kind'] == 'out'), ZERO)
    return {'tiles': tiles, 'income': income, 'spent': spent, 'net': income - spent,
            'n_in': sum(1 for r in live if r['kind'] == 'in'), 'n_out': sum(1 for r in live if r['kind'] == 'out')}


KIND_NAMES = {'in': 'Kirim', 'out': 'Chiqim', 'move': "Ko'chirish"}


def _report(rows, d1, d2, show_out):
    period = f'{d1:%d.%m.%Y}' if d1 == d2 else f'{d1:%d.%m.%Y} — {d2:%d.%m.%Y}'
    t = _totals(rows)
    rep = {'key': 'kassa', 'title': 'Kassa', 'subtitle': period,
           'headers': ['Sana', 'Vaqt', 'Turi', 'Kim', 'Sinf', 'Tranzaksiya', "To'lov turi", 'Summa', 'Holati', 'Qabul qilgan / yozgan', 'Chek', 'Izoh'],
           'kinds': ['date', 'text', 'text', 'text', 'text', 'text', 'text', 'money', 'text', 'text', 'text', 'text'], 'rows': [],
           'totals': None, 'summary': [('Kirim', t['income'])] + ([('Chiqim', t['spent']), ('Qoldiq', t['net'])] if show_out else [])}
    for r in rows:
        rep['rows'].append([r['day'], f"{r['at']:%H:%M}" if r['at'] else '', KIND_NAMES[r['kind']], r['who'], r['group'],
                            r['title'], r['method_name'], r['amount'], 'Bekor qilingan' if r['voided'] else '', r['staff'],
                            r['receipt'] if r['kind'] == 'in' else '', r['note'] or ''])
    rep['summary'] += [(f"{x['name']} (kirim)", x['in']) for x in t['tiles'] if x['in']]
    return rep


@panel_required('payments.view')
def cashbox(request):
    granted = perms_of(request.user)
    show_out = 'expenses.view' in granted
    today = timezone.localdate()
    d1, d2 = _period(request.GET, today)
    rows, branches, branch = transactions(request, d1, d2, show_out)
    staff = sorted({(r['staff_id'], r['staff']) for r in rows if r['staff_id']}, key=lambda x: x[1])
    tile_params = request.GET.copy()
    if tile_params.get('tur') == 'move':
        tile_params.pop('tur')          # «Faqat ko'chirish»da plitkalar kirim-chiqimni ko'rsatib turadi (0 emas)
    tiles = _totals(_filtered(rows, tile_params, by_method=False))['tiles']   # plitkalar to'lov turi tanlanganda ham hammasini ko'rsatadi
    rows = _filtered(rows, request.GET)
    if request.GET.get('excel') == '1' and 'payments.reports' in granted:
        rep = _report(rows, d1, d2, show_out)
        audit.log(request, 'Hisobot yukladi', label='Kassa', details={'format': 'XLSX', 'davr': rep['subtitle']}, target_type='report')
        resp = HttpResponse(exports.xlsx_bytes(rep), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        resp['Content-Disposition'] = f'attachment; filename="kassa-{d1:%Y-%m-%d}_{d2:%Y-%m-%d}.xlsx"'
        return resp
    params = request.GET.copy()
    params.pop('page', None)
    params.pop('excel', None)
    quick = [('Bugun', today, today), ('Kecha', today - timedelta(days=1), today - timedelta(days=1)),
             ('Shu hafta', today - timedelta(days=today.weekday()), today), ('Shu oy', today.replace(day=1), today)]
    can_cashbox = 'payments.cashbox' in granted
    bal = balances([branch] if branch else branches)
    show_bal = can_cashbox or any(b['total'] is not None for b in bal)
    return render(request, 'panel/cashbox.html', {
        'nav': 'finance', 'd1': d1, 'd2': d2, 'today': today, 'quick': quick, 'show_out': show_out,
        'page': Paginator(rows, 50).get_page(request.GET.get('page')), 'count': len(rows), **_totals(rows), 'tiles': tiles,
        'staff': staff, 'branches': branches, 'branch': branch,
        'p': request.GET, 'qs': params.urlencode(), 'can_excel': 'payments.reports' in granted,
        'can_expense': 'expenses.add' in granted, 'can_cashbox': can_cashbox, 'balances': bal if show_bal else [],
        'next': request.get_full_path()})
