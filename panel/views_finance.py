from datetime import date, timedelta
from decimal import Decimal

from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from academics.models import Group
from accounts.models import Student
from billing import exports, reports
from billing.models import BillingSettings, Discount, Payment, StudentDiscount
from billing.services import account, first_of_month, pay_months, recalc_charges, recalc_current_month, summaries, summaries_for

from org.scope import current_org, orgs_for, pick_branch, scope_discounts, scope_groups, scope_payments, scope_via_student

from . import audit
from .hubs import org_hub
from .access import panel_required, perms_of


def real_students(user):
    return reports.real_students(user).select_related('user', 'group')


def debtor_ids(user):
    ids = list(reports.real_students(user).values_list('pk', flat=True))
    return [pk for pk, x in summaries_for(user, ids).items() if x['debt'] > 0]


def totals(user):
    """Bosh sahifa va to'lovlar bo'limi uchun umumiy raqamlar."""
    ids = list(reports.real_students(user).values_list('pk', flat=True))
    sums = summaries_for(user, ids)
    debt = [x for x in sums.values() if x['debt'] > 0]
    return {'debtors': len(debt), 'debt_total': sum((x['debt'] for x in debt), Decimal(0)),
            'overdue_total': sum((x['overdue'] for x in debt), Decimal(0))}


def _paid_sum(qs):
    return qs.filter(voided=False).exclude(student__user__username__startswith='sinov_').aggregate(t=Sum('amount'))['t'] or 0


class MoneyField(forms.IntegerField):
    """Summa: "1 500 000" ko'rinishida yoziladi (bo'shliqlar tashlab yuboriladi)."""
    widget = forms.TextInput(attrs={'inputmode': 'numeric', 'autocomplete': 'off', 'data-money': ''})

    def to_python(self, value):
        if isinstance(value, str):
            value = ''.join(value.split()).replace('\xa0', '')
        return super().to_python(value)


METHOD_TILES = [   # (qiymat, nom, izoh, ikonka) — to'lov formasidagi tanlov plitkalari
    ('cash', 'Naqd', 'kassaga', 'p-coins'), ('terminal', "To'lov tizimi", 'Payme, Click…', 'p-phone'),
    ('card', 'Plastik karta', 'terminal orqali', 'p-wallet'), ('transfer', "Bank o'tkazmasi", 'hisob raqamga', 'p-sheet')]


def _month_label(month, debt):
    from django.utils.dateformat import format as dformat
    label = dformat(month, 'F Y')
    return f"{label} — qarz {int(debt):,} so'm".replace(',', ' ') if debt else label


class PaymentForm(forms.Form):
    amount = MoneyField(label="Summa (so'm)", min_value=1)
    method = forms.ChoiceField(label="To'lov usuli", choices=Payment.Method.choices)
    paid_on = forms.DateField(label="Sana", widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    note = forms.CharField(label='Izoh', max_length=200, required=False)
    for_month = forms.ChoiceField(label='Qaysi oy uchun', required=False)     # yuborilmasa — joriy oy

    def __init__(self, *args, months=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['for_month'].choices = [(m.isoformat(), _month_label(m, debt)) for m, debt in months.items()]

    def clean_for_month(self):
        value = self.cleaned_data['for_month']
        return date.fromisoformat(value) if value else first_of_month(timezone.localdate())

    def clean_paid_on(self):
        d = self.cleaned_data['paid_on']
        if d > timezone.localdate():
            raise forms.ValidationError("Kelajak sanasi bo'lishi mumkin emas")
        return d


class DiscountForm(forms.ModelForm):
    class Meta:
        model = Discount
        fields = ['name', 'percent', 'description', 'is_active']

    def __init__(self, *args, organization=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.organization = organization or (self.instance.organization if self.instance.pk else None)

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        clash = Discount.objects.filter(organization=self.organization, name=name).exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError('Bu nomdagi chegirma allaqachon bor')
        return name


class SettingsForm(forms.Form):
    monthly_price = forms.IntegerField(label="Oylik narx (so'm)", min_value=0)
    due_day = forms.IntegerField(label="To'lov muddati (oyning nechanchi kuni)", min_value=1, max_value=28,
                                 help_text="Shu kundan keyin to'lanmagan summa «muddati o'tgan» deb belgilanadi (jarima yo'q)")
    billing_start = forms.DateField(label="Hisob boshlanadigan oy", widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
                                    help_text="Shu oydan boshlab o'quvchilarga hisob yoziladi. O'quv yili: sentabr–iyun")
    pay_info = forms.CharField(label="To'lov yo'riqnomasi (rekvizitlar)", required=False, max_length=1500,
                               widget=forms.Textarea(attrs={'rows': 8}),
                               help_text="Ota-ona ilovasida «To'lov» bo'limida ko'rsatiladi: hisob raqam, bank, kassa ish vaqti. Bo'sh qoldirilsa ko'rinmaydi")


METHOD_ORDER = [v for v, _ in Payment.Method.choices]


def daily_income(user, month):
    """Oy kunlari bo'yicha kassa: har kun — to'lov turlari bo'yicha summa va jami (faqat to'lov bo'lgan kunlar, yangisi tepada).
    Xodim faqat o'z filiallari (tanlangan ish maydoni) to'lovlarini ko'radi."""
    end = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    qs = scope_payments(Payment.objects.filter(voided=False, paid_on__gte=month, paid_on__lt=end), user) \
        .exclude(student__user__username__startswith='sinov_').values('paid_on', 'method').annotate(s=Sum('amount'), n=Count('id'))
    days = {}
    for r in qs:
        d = days.setdefault(r['paid_on'], {'date': r['paid_on'], 'by': dict.fromkeys(METHOD_ORDER, 0), 'total': 0, 'n': 0})
        d['by'][r['method']] = r['s']
        d['total'] += r['s']
        d['n'] += r['n']
    rows = sorted(days.values(), key=lambda d: d['date'], reverse=True)
    for d in rows:
        d['cells'] = [d['by'][m] for m in METHOD_ORDER]
    totals = [sum(d['by'][m] for d in rows) for m in METHOD_ORDER]
    return {'rows': rows, 'totals': totals, 'total': sum(totals), 'n': sum(d['n'] for d in rows),
            'methods': [n for _, n in Payment.Method.choices]}


def _month_param(raw, today):
    try:
        m = date.fromisoformat(f'{raw}-01') if raw else None
    except ValueError:
        m = None
    return m if m and m <= today else first_of_month(today)


@panel_required('payments.view')
@org_hub('finance')
def finance(request):
    today = timezone.localdate()
    q = request.GET.get('q', '').strip()
    found = []
    if q:
        qs = real_students(request.user).filter(Q(user__last_name__icontains=q) | Q(user__first_name__icontains=q) | Q(group__name__icontains=q))
        found = list(qs.order_by('user__last_name', 'user__first_name')[:15])
    recent = scope_payments(Payment.objects.exclude(student__user__username__startswith='sinov_'), request.user).select_related('student__user', 'student__group', 'received_by')[:15]
    month_start = first_of_month(today)
    ctx = {'nav': 'finance', 'cfg': BillingSettings.get(current_org(request)), 'q': q, 'found': found, 'recent': recent, 'granted': perms_of(request.user),
           'today_sum': _paid_sum(scope_payments(Payment.objects.filter(paid_on=today), request.user)),
           'month_sum': _paid_sum(scope_payments(Payment.objects.filter(paid_on__gte=month_start), request.user))}
    month = _month_param(request.GET.get('oy', ''), today)
    ctx['daily'] = daily_income(request.user, month)
    ctx['daily_month'] = month
    ctx['daily_prev'] = first_of_month(month - timedelta(days=1))
    ctx['daily_next'] = (month.replace(day=28) + timedelta(days=4)).replace(day=1) if month < month_start else None
    ctx.update(totals(request.user))
    return render(request, 'panel/finance.html', ctx)


@panel_required('payments.view')
def debtors(request):
    """Qarzdorlar ro'yxati: avval muddati o'tgan qarzi kattalar. Har qatordan to'lov qabul qilishga o'tiladi."""
    granted = perms_of(request.user)
    q, sinf, holat = request.GET.get('q', '').strip(), request.GET.get('sinf', ''), request.GET.get('holat', '')
    sums = summaries_for(request.user, list(reports.real_students(request.user).values_list('pk', flat=True)))
    owing = {pk: x for pk, x in sums.items() if x['debt'] > 0 and (holat != 'muddati' or x['overdue'] > 0)}
    cand = reports.real_students(request.user).filter(pk__in=owing)
    if q:
        # «Rahimov Sardor» kabi familiya va ism birga yozilsa ham topilsin — har so'z ism yoki familiyada (19.12)
        for token in q.split():
            cand = cand.filter(Q(user__last_name__icontains=token) | Q(user__first_name__icontains=token))
    if sinf.isdigit():
        cand = cand.filter(group_id=int(sinf))
    ids = sorted(set(cand.values_list('pk', flat=True)), key=lambda pk: (-owing[pk]['overdue'], -owing[pk]['debt'], pk))
    page_ids = Paginator(ids, 50).get_page(request.GET.get('page'))
    loaded = {s.pk: s for s in real_students(request.user).filter(pk__in=list(page_ids)).prefetch_related('parents')}
    page_rows = [{'s': loaded[pk], 'debt': owing[pk]['debt'], 'overdue': owing[pk]['overdue'], 'parent': next(iter(loaded[pk].parents.all()), None)}
                 for pk in page_ids if pk in loaded]
    page_ids.object_list = page_rows         # shablon `page` ni qatorlar ro'yxati sifatida ishlatadi (faqat joriy sahifa yuklanadi)
    page = page_ids
    rows = [{'debt': owing[pk]['debt'], 'overdue': owing[pk]['overdue']} for pk in ids]
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'panel/debtors.html', {
        'nav': 'finance', 'page': page, 'groups': scope_groups(Group.objects.all(), request.user), 'q': q, 'sinf': sinf, 'holat': holat, 'qs': params.urlencode(),
        'count': len(rows), 'debt_total': sum((r['debt'] for r in rows), Decimal(0)),
        'overdue_total': sum((r['overdue'] for r in rows), Decimal(0)),
        'show_phone': 'sensitive.phones' in granted, 'can_accept': 'payments.accept' in granted, 'can_reports': 'payments.reports' in granted})


def pay_branch(student, bill, user, raw=None):
    """Qaysi filial kassasiga to'lov olinadi (founder 2026-12-13: har filialning o'z kassasi). O'quvchining filiallari (o'zi +
    qo'shimcha guruhlari) ichidan xodim ishlaydiganlari. Qaytaradi: (tanlangan filial, tanlash mumkin bo'lganlar ro'yxati)."""
    from academics.models import Enrollment
    from org.models import Branch
    from org.scope import branch_ids
    ids = {student.branch_id} | {r['branch_id'] for r in bill['rows']}
    ids |= set(Enrollment.objects.filter(student=student, left_on__isnull=True).values_list('group__branch_id', flat=True))
    ids.discard(None)
    mine = branch_ids(user)
    allowed = sorted(ids if mine is None else ids & set(mine))
    options = list(Branch.objects.filter(pk__in=allowed).order_by('name'))
    if not options:
        return None, []
    chosen = next((b for b in options if str(b.pk) == str(raw or '')), None) \
        or next((b for b in options if b.pk == student.branch_id), options[0])
    return chosen, options if len(ids) > 1 else []


def branch_bill(bill, branch_id):
    """`account` natijasining bitta filialga tegishli qismi: qarz, muddati o'tgani, avans, oylar."""
    rows = [r for r in bill['rows'] if r['branch_id'] == branch_id]
    out = dict(bill)
    out.update(rows=rows, debt=sum((r['debt'] for r in rows), Decimal(0)),
               overdue=sum((r['debt'] for r in rows if r['overdue']), Decimal(0)),
               advance=bill['advance_by_branch'].get(branch_id, Decimal(0)))
    return out


DUP_SECONDS = 30      # shu vaqt ichida aynan bir xil to'lov qayta kelsa — takror deb hisoblanadi


@panel_required('payments.accept')
def pay(request, pk):
    student = get_object_or_404(real_students(request.user), pk=pk)
    full = account(student)
    kassa, kassas = pay_branch(student, full, request.user, request.POST.get('filial') or request.GET.get('filial'))
    bill = branch_bill(full, kassa.pk if kassa else student.branch_id)
    months = dict(pay_months(bill['rows']))
    form = PaymentForm(request.POST or None, months=months, initial={
        'amount': int(bill['debt']) or None, 'method': 'cash', 'paid_on': timezone.localdate(),
        'for_month': first_of_month(timezone.localdate()).isoformat()})
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            Student.objects.select_for_update().filter(pk=student.pk).first()   # bir o'quvchiga parallel to'lovlar navbat bilan
            dup = Payment.objects.filter(student=student, amount=d['amount'], method=d['method'], paid_on=d['paid_on'], received_by=request.user,
                                         voided=False, created_at__gte=timezone.now() - timedelta(seconds=DUP_SECONDS)).first()
            if dup:     # sekin internetda tugma ikki marta bosilgan yoki so'rov qayta yuborilgan — ikkinchi to'lov yozilmaydi
                messages.info(request, f"Bu to'lov allaqachon qabul qilingan. Chek: {dup.receipt_no}")
                return redirect(reverse('receipt', kwargs={'pk': student.pk, 'pay': dup.pk}) + '?chop=1')   # birinchi javob ko'rilmagan
            p = Payment.objects.create(student=student, amount=d['amount'], method=d['method'], paid_on=d['paid_on'], note=d['note'],
                                       for_month=d['for_month'], received_by=request.user, branch=kassa)
        audit.log(request, "To'lov qabul qildi", student, label=f'{student} — {p.receipt_no}',
                  details={'summa': f'{p.amount:,}'.replace(',', ' '), 'usul': p.get_method_display(), 'chek': p.receipt_no,
                           'oy': f'{p.for_month:%m.%Y}', **({'kassa': kassa.name} if kassa else {})},
                  target_type='student')
        messages.success(request, f"To'lov qabul qilindi. Chek: {p.receipt_no}")
        # ?chop=1 — yangi to'lov: «avtomatik chop etish» yoqilgan kompyuterda chek o'zi chop etiladi (billing/receipt.html)
        return redirect(reverse('receipt', kwargs={'pk': student.pk, 'pay': p.pk}) + '?chop=1')
    monthly = bill['rows'][-1]['charge'].amount if bill['rows'] else bill['price']
    quick = [("To'liq qarz", bill['debt'])] if bill['debt'] else []
    if 0 < bill['overdue'] < bill['debt']:
        quick.append(("Muddati o'tgan", bill['overdue']))
    if monthly and monthly != bill['debt']:
        quick.append(('1 oylik', monthly))
    # tasdiqlash oynasi uchun: shu o'quvchidan bugun olingan to'lov bo'lsa, ikkinchi marta olinmasin deb ogohlantiriladi
    today_paid = sum(Payment.objects.filter(student=student, voided=False, created_at__date=timezone.localdate())
                     .values_list('amount', flat=True))
    return render(request, 'panel/pay.html', {'nav': 'finance', 'student': student, 'bill': bill, 'form': form,
                                              'today': timezone.localdate(), 'today_paid': int(today_paid),
                                              'kassa': kassa, 'kassas': kassas,
                                              'quick': [(label, int(v)) for label, v in quick],
                                              'methods': METHOD_TILES, 'method': form['method'].value() or 'cash'})


def can_change_method(granted, payment, today=None):
    """To'lov turini (naqd / karta / ...) tuzatish: to'lovni bekor qila oladigan rahbar — har doim; to'lov qabul qiluvchi xodim —
    faqat to'lov qabul qilingan kuni (founder, 2026-12-06). Summa va sana o'zgarmaydi."""
    if payment.voided:
        return False
    if 'payments.void' in granted:
        return True
    today = today or timezone.localdate()
    return 'payments.accept' in granted and timezone.localtime(payment.created_at).date() == today


@require_POST
@panel_required('payments.accept')
def payment_method(request, pk):
    p = get_object_or_404(scope_payments(Payment.objects.all(), request.user), pk=pk)
    method = request.POST.get('method', '')
    if method not in Payment.Method.values:
        messages.error(request, "To'lov turi tanlanmadi")
    elif not can_change_method(perms_of(request.user), p):
        messages.error(request, "To'lov turini faqat qabul qilingan kuni o'zgartirish mumkin. Keyin — markaz rahbari yoki founder.")
    elif method != p.method:
        before = p.get_method_display()
        p.method = method
        p.save(update_fields=['method'])
        audit.log(request, "To'lov turini o'zgartirdi", p.student, label=f'{p.student} — {p.receipt_no}',
                  details={'usul': audit.change(before, p.get_method_display()), 'summa': f'{p.amount:,}'.replace(',', ' ')},
                  target_type='student')
        messages.success(request, f"{p.receipt_no}: to'lov turi — {p.get_method_display()}")
    return redirect('panel:student', pk=p.student_id)


@require_POST
@panel_required('payments.void')
def payment_void(request, pk):
    p = get_object_or_404(scope_payments(Payment.objects.all(), request.user), pk=pk)
    reason = request.POST.get('reason', '').strip()[:200]
    if not reason:
        messages.error(request, "To'lovni bekor qilish uchun sababini yozing.")
    elif not p.voided:
        p.voided, p.voided_by, p.voided_at, p.void_reason = True, request.user, timezone.now(), reason
        p.save(update_fields=['voided', 'voided_by', 'voided_at', 'void_reason'])
        audit.log(request, "To'lovni bekor qildi", p.student, label=f'{p.student} — {p.receipt_no}',
                  details={'summa': f'{p.amount:,}'.replace(',', ' '), 'sabab': reason or '—'}, target_type='student')
        messages.success(request, f"{p.receipt_no} chek bekor qilindi")
    return redirect('panel:student', pk=p.student_id)


def _scoped_charge(request, pk):
    from billing.models import Charge
    from org.scope import scope_students
    c = get_object_or_404(Charge.objects.select_related('student__user', 'group'), pk=pk)
    get_object_or_404(scope_students(Student.objects.all(), request.user), pk=c.student_id)     # boshqa filial o'quvchisi — 404
    return c


def _charge_label(c):
    return f"{c.month:%m.%Y}" + (f' · {c.group.name}' if c.group_id else '') + f" — {c.amount:,} so'm".replace(',', ' ')


@require_POST
@panel_required('payments.charges')
def charge_cancel(request, pk):
    """Oylik hisobni qo'lda bekor qilish (takroriy yoki xato yozilgan, 19.12). Yozuv o'chmaydi — «bekor qilingan» bo'lib qoladi,
    qayta hisoblashda tiklanmaydi; kerak bo'lsa «Tiklash»."""
    from billing.services import MANUAL_PREFIX
    c = _scoped_charge(request, pk)
    reason = request.POST.get('reason', '').strip()[:150]
    if not reason:
        messages.error(request, "Hisobni bekor qilish uchun sababini yozing.")
    elif not c.cancelled:
        c.cancelled, c.cancel_reason = True, MANUAL_PREFIX + reason
        c.save(update_fields=['cancelled', 'cancel_reason'])
        audit.log(request, "Oylik hisobni bekor qildi", c.student, label=f'{c.student.user.get_full_name()} — {_charge_label(c)}',
                  details={'sabab': reason}, target_type='student')
        messages.success(request, f"Hisob bekor qilindi: {_charge_label(c)}")
    return redirect(reverse('panel:student', args=[c.student_id]) + '#pay')


@require_POST
@panel_required('payments.charges')
def charge_restore(request, pk):
    """Qo'lda bekor qilingan hisobni qaytarish (avtomatik bekor qilinganlar — chiqqan, kutishdagi oy — tiklanmaydi)."""
    from billing.services import is_manual_cancel, rebuild_charges
    c = _scoped_charge(request, pk)
    if is_manual_cancel(c):
        c.cancelled, c.cancel_reason = False, ''
        c.save(update_fields=['cancelled', 'cancel_reason'])
        rebuild_charges(c.student, create=False)        # kunlari eskirgan bo'lsa moslanadi
        c.refresh_from_db()
        audit.log(request, "Oylik hisobni tikladi", c.student, label=f'{c.student.user.get_full_name()} — {_charge_label(c)}',
                  target_type='student')
        messages.success(request, f"Hisob tiklandi: {_charge_label(c)}")
    return redirect(reverse('panel:student', args=[c.student_id]) + '#pay')


@panel_required('payments.view')
def discounts(request):
    # Soni: shu oyda amal qiladigan, hozir o'qiyotgan o'quvchilar (chiqib ketgan / muddati tugagan sanalmaydi)
    month = first_of_month(timezone.localdate())
    from billing.services import discount_sums
    sums = discount_sums(month, request.user)
    groups, total = {}, 0
    for d in scope_discounts(Discount.objects.all(), request.user).select_related('organization').prefetch_related('assignments__student__user'):
        amount = sums.get(d.pk, 0)
        total += amount
        g = groups.setdefault(d.organization_id, {'org': d.organization, 'rows': [], 'sum': 0})
        g['rows'].append({'d': d, 'count': sum(1 for a in d.assignments.all() if a.covers(month) and a.student.user.is_active),
                          'all': len(d.assignments.all()), 'amount': amount})
        g['sum'] += amount
    orgs = sorted(groups.values(), key=lambda g: (g['org'] is None, g['org'].name if g['org'] else ''))
    return render(request, 'panel/discounts.html', {'nav': 'finance', 'orgs': orgs, 'total': total, 'month': month,
                                                    'granted': perms_of(request.user)})


@panel_required('payments.discounts')
def discount_edit(request, pk=None):
    obj = get_object_or_404(scope_discounts(Discount.objects.all(), request.user), pk=pk) if pk else None
    form = DiscountForm(request.POST or None, instance=obj, organization=current_org(request) if not obj else None)
    if request.method == 'POST' and form.is_valid():
        old = f'{obj.name} −{obj.percent:g}%' if obj else ''
        d = form.save(commit=False)
        if not obj:
            d.organization = form.organization
        d.save()
        audit.log(request, 'Chegirmani o\'zgartirdi' if obj else "Chegirma qo'shdi", d, label=str(d),
                  details={'eski': old, 'yangi': str(d)} if obj else {'chegirma': str(d)}, target_type='discount')
        if obj:   # foiz o'zgargan bo'lsa, biriktirilgan o'quvchilar hisobi yangilanadi
            for sd in d.assignments.select_related('student'):
                recalc_charges(sd.student, sd.valid_from)
        messages.success(request, 'Saqlandi')
        return redirect('panel:discounts')
    return render(request, 'panel/discount_form.html', {'nav': 'finance', 'form': form, 'obj': obj,
                                                         'title': 'Chegirmani tahrirlash' if obj else 'Yangi chegirma'})


@require_POST
@panel_required('payments.discounts')
def discount_delete(request, pk):
    d = get_object_or_404(scope_discounts(Discount.objects.all(), request.user), pk=pk)
    if d.assignments.exists():
        d.is_active = False
        d.save(update_fields=['is_active'])
        for sd in d.assignments.select_related('student'):
            recalc_charges(sd.student, sd.valid_from)
        messages.info(request, "Bu chegirma o'quvchilarga biriktirilgan — o'chirilmadi, faqat faolsiz qilindi")
    else:
        audit.log(request, "Chegirmani o'chirdi", label=str(d), target_type='discount')
        d.delete()
        messages.success(request, "Chegirma o'chirildi")
    return redirect('panel:discounts')


@require_POST
@panel_required('payments.discounts')
def student_discount_add(request, pk):
    student = get_object_or_404(real_students(request.user), pk=pk)
    from billing.services import org_of
    d = (scope_discounts(Discount.objects.filter(pk=request.POST.get('discount'), is_active=True), request.user)
         .filter(Q(organization__isnull=True) | Q(organization=org_of(student))).first())
    if not d:
        messages.error(request, 'Chegirmani tanlang')
        return redirect('panel:student', pk=pk)
    try:
        vf = date.fromisoformat(request.POST['valid_from'] + '-01') if request.POST.get('valid_from') else None
        vt = date.fromisoformat(request.POST['valid_to'] + '-01') if request.POST.get('valid_to') else None
    except ValueError:
        messages.error(request, "Oy noto'g'ri kiritilgan")
        return redirect('panel:student', pk=pk)
    sd = StudentDiscount.objects.create(student=student, discount=d, valid_from=vf, valid_to=vt,
                                        note=request.POST.get('note', '').strip()[:200], assigned_by=request.user)
    recalc_charges(student, vf)
    audit.log(request, "Chegirma biriktirdi", student, label=f'{student} — {d}', details={'chegirma': str(d), 'sabab': sd.note or '—'},
              target_type='student')
    messages.success(request, f'{d.name} chegirmasi biriktirildi. Bir nechta bo\'lsa, eng kattasi qo\'llanadi.')
    return redirect('panel:student', pk=pk)


@require_POST
@panel_required('payments.discounts')
def student_discount_remove(request, pk, sd_id):
    sd = get_object_or_404(scope_via_student(StudentDiscount.objects.all(), request.user), pk=sd_id, student_id=pk)
    student, label, vf = sd.student, str(sd.discount), sd.valid_from
    sd.delete()
    recalc_charges(student, vf)
    audit.log(request, "Chegirmani olib tashladi", student, label=f'{student} — {label}', details={'chegirma': label}, target_type='student')
    messages.success(request, 'Chegirma olib tashlandi')
    return redirect('panel:student', pk=pk)


@panel_required('payments.settings')
def finance_settings(request):
    org = current_org(request)
    cfg = BillingSettings.get(org)
    form = SettingsForm(request.POST or None, initial={'monthly_price': int(cfg.monthly_price), 'due_day': cfg.due_day,
                                                       'billing_start': cfg.billing_start, 'pay_info': cfg.pay_info})
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        before = (int(cfg.monthly_price), cfg.due_day, cfg.billing_start)
        cfg.monthly_price, cfg.due_day, cfg.billing_start = d['monthly_price'], d['due_day'], first_of_month(d['billing_start'])
        info_changed, cfg.pay_info = cfg.pay_info.strip() != d['pay_info'].strip(), d['pay_info'].strip()
        cfg.save()
        n = recalc_current_month(organization=org) if before[0] != d['monthly_price'] else 0
        audit.log(request, "To'lov sozlamalarini o'zgartirdi", label="Moliya sozlamalari", target_type='billing',
                  details={'oylik narx': audit.change(before[0], d['monthly_price']), "to'lov muddati": audit.change(before[1], d['due_day']),
                           "to'lov yo'riqnomasi": "o'zgartirildi" if info_changed else "o'zgarmadi"})
        messages.success(request, "Saqlandi" + (f". Joriy oy uchun {n} ta hisob yangilandi (o'tgan oylar o'zgarmadi)." if n else ''))
        return redirect(f"{reverse('panel:finance')}?org={org.pk}")
    return render(request, 'panel/finance_settings.html', {'nav': 'finance', 'form': form, 'org': org, 'orgs': list(orgs_for(request.user))})


@panel_required('payments.reports')
def reports_page(request):
    key = request.GET.get('r')
    report = None
    if key in reports.TITLES:
        report = reports.build(key, request.GET, with_phone='sensitive.phones' in perms_of(request.user), user=request.user)
        report['display'] = [[exports.display(v, k) for v, k in zip(r, report['kinds'])] for r in report['rows']]
        if report['totals']:
            report['totals_display'] = [exports.display(v, k) for v, k in zip(report['totals'], report['kinds'])]
        report['summary_display'] = [(a, exports.money(b)) for a, b in report['summary']]
    from academics.models import Group
    from org.scope import orgs_for
    return render(request, 'panel/reports.html', {'nav': 'finance', 'catalog': reports.REPORTS, 'key': key, 'report': report,
                                                  'groups': scope_groups(Group.objects.all(), request.user), 'p': request.GET,
                                                  'orgs': list(orgs_for(request.user)),
                                                  'discount_list': scope_discounts(Discount.objects.all(), request.user)
                                                  .select_related('organization').order_by('-percent', 'name'),
                                                  'today': timezone.localdate(), 'query': request.GET.urlencode()})


@panel_required('payments.reports')
def report_download(request, key, fmt):
    if key not in reports.TITLES or fmt not in ('xlsx', 'pdf'):
        return redirect('panel:reports')
    report = reports.build(key, request.GET, with_phone='sensitive.phones' in perms_of(request.user), user=request.user)
    audit.log(request, 'Hisobot yukladi', label=report['title'], details={'format': fmt.upper(), 'davr': report['subtitle']}, target_type='report')
    name = f"{key}-{timezone.localdate():%Y-%m-%d}.{fmt}"
    if fmt == 'xlsx':
        resp = HttpResponse(exports.xlsx_bytes(report), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    else:
        resp = HttpResponse(exports.pdf_bytes(report), content_type='application/pdf')
    resp['Content-Disposition'] = f'attachment; filename="{name}"'
    return resp
