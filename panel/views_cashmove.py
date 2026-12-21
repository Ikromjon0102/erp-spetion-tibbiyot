"""Kassa harakatlari (2026-12-21, `docs/qarorlar.md` «kassa qoldig'i»): boshlang'ich qoldiq, pulni ko'chirish
(naqd → bank/karta, karta → bank, boshqa filial kassasiga) va rahbar/founderga qo'lda topshirish.

Yozish — `payments.cashbox`; ko'rish — Kassa sahifasini ko'radigan har kim (o'z filiallari, kelgan ko'chirish ham).
Tasdiq yo'q. O'chirilmaydi — sabab bilan bekor qilinadi: yozgan xodim shu kuni, `payments.void` egasi va founder har doim."""
from django import forms
from django.contrib import messages
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from finance.cashbox import METHOD_NAMES, METHODS, balances, openings
from finance.models import CashMove
from org.models import Branch
from org.scope import branch_ids, branches_for, orgs_for, pick_branch

from . import audit
from .access import is_owner, panel_required, perms_of
from .views_finance import MoneyField

MAX_RECEIPT = 8 * 1024 * 1024


def _fmt(n):
    return f'{n:,.0f}'.replace(',', ' ')


def scope_moves(qs, user):
    """Filial bo'yicha: o'z kassasidan ketgan va o'z kassasiga kelgan harakatlar."""
    ids = branch_ids(user)
    return qs if ids is None else qs.filter(Q(branch_id__in=ids) | Q(to_branch_id__in=ids))


def can_void(user, move, granted=None):
    if move.voided:
        return False
    granted = perms_of(user) if granted is None else granted
    if is_owner(user) or 'payments.void' in granted:
        return True
    return ('payments.cashbox' in granted and move.created_by_id == user.pk
            and timezone.localtime(move.created_at).date() == timezone.localdate())


def describe(m):
    """Ro'yxatdagi «Kim / qayerga» matni."""
    src = METHOD_NAMES.get(m.from_method, m.from_method)
    if m.kind == CashMove.Kind.OPENING:
        return f'{src} — sanab kiritildi'
    if m.kind == CashMove.Kind.HANDOVER:
        return f'{src} → {m.handed_to}'
    dst = METHOD_NAMES.get(m.to_method, m.to_method)
    if m.to_branch_id and m.to_branch_id != m.branch_id:      # filiallararo: ikkala tomon ham qayerdan-qayerga ekanini ko'rsin
        return f"{m.branch.name} → {m.to_branch.name} ({src.lower()}{' → ' + dst.lower() if m.to_method != m.from_method else ''})"
    return f'{src} → {dst}'


class CashMoveForm(forms.ModelForm):
    amount = MoneyField(label="Summa (so'm)", min_value=1)
    kind = forms.ChoiceField(label='Nima qilindi', widget=forms.RadioSelect,
                             choices=[(CashMove.Kind.MOVE, "Ko'chirildi (bankka, kartaga yoki boshqa filial kassasiga)"),
                                      (CashMove.Kind.HANDOVER, "Qo'lda berildi (rahbar yoki founderga)")])

    class Meta:
        model = CashMove
        fields = ['kind', 'branch', 'date', 'from_method', 'amount', 'to_method', 'to_branch', 'handed_to', 'note', 'receipt']
        widgets = {'date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')}
        labels = {'branch': 'Qaysi filial kassasidan', 'from_method': "Qaysi pul (to'lov turi)"}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['branch'].queryset = branches_for(user)
        self.fields['branch'].empty_label = None
        self.fields['from_method'].choices = METHODS
        self.fields['to_method'].choices = [('', '—')] + METHODS
        self.fields['to_branch'].queryset = Branch.objects.filter(is_active=True, organization__in=orgs_for(user))
        self.fields['to_branch'].empty_label = 'Shu filialning o\'zi'
        self.fields['to_branch'].label = 'Boshqa filial kassasiga bo\'lsa'
        self.fields['handed_to'].widget.attrs['placeholder'] = 'Masalan: founder, direktor'
        self.fields['note'].widget.attrs['placeholder'] = 'Masalan: kvitansiya raqami, bank nomi'

    def clean_date(self):
        d = self.cleaned_data['date']
        if d > timezone.localdate():
            raise forms.ValidationError("Kelajak sanasi bo'lishi mumkin emas")
        return d

    def clean_receipt(self):
        f = self.cleaned_data.get('receipt')
        if f and hasattr(f, 'size') and f.size > MAX_RECEIPT:
            raise forms.ValidationError("Rasm 8 MB dan katta bo'lmasin")
        return f

    def clean(self):
        data = super().clean()
        kind, branch = data.get('kind'), data.get('branch')
        if kind == CashMove.Kind.HANDOVER:
            data['to_method'], data['to_branch'] = '', None
            if not (data.get('handed_to') or '').strip():
                self.add_error('handed_to', 'Kimga berilganini yozing')
        elif kind == CashMove.Kind.MOVE:
            data['handed_to'] = ''
            if data.get('to_branch') == branch:
                data['to_branch'] = None
            if not data.get('to_method'):
                self.add_error('to_method', "Qaysi turga o'tganini tanlang")
            elif not data.get('to_branch') and data['to_method'] == data.get('from_method'):
                self.add_error('to_method', "Bir xil kassa va bir xil tur — boshqa tur yoki boshqa filialni tanlang")
        return data


class OpeningForm(forms.Form):
    branch = forms.ModelChoiceField(label='Filial (kassa)', queryset=Branch.objects.none(), empty_label=None)
    date = forms.DateField(label='Qaysi kundan', widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
                           help_text="Shu kun ochilishidagi pul: shu kundagi to'lov va xarajatlar ustiga qo'shiladi")
    note = forms.CharField(label='Izoh', max_length=300, required=False)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['branch'].queryset = branches_for(user)
        for key, name in METHODS:
            self.fields[f'm_{key}'] = MoneyField(label=name, min_value=0, required=False)

    def clean_date(self):
        d = self.cleaned_data['date']
        if d > timezone.localdate():
            raise forms.ValidationError("Kelajak sanasi bo'lishi mumkin emas")
        return d

    def method_fields(self):
        return [self[f'm_{key}'] for key, _ in METHODS]

    def clean(self):
        data = super().clean()
        if not any(data.get(f'm_{key}') is not None for key, _ in METHODS):
            raise forms.ValidationError("Kamida bitta to'lov turi summasini yozing (bo'sh kassa — 0)")
        return data


def _back(branch):
    return f"{reverse('panel:cashbox')}?filial={branch.pk}"


@panel_required('payments.cashbox')
def cash_move_add(request):
    branches = list(branches_for(request.user))
    kind = request.GET.get('tur') if request.GET.get('tur') in CashMove.Kind.values else CashMove.Kind.MOVE
    form = CashMoveForm(request.POST or None, request.FILES or None, user=request.user,
                        initial={'kind': kind, 'branch': pick_branch(request.user), 'date': timezone.localdate(), 'from_method': 'cash',
                                 'to_method': 'transfer'})
    if request.method == 'POST' and form.is_valid():
        m = form.save(commit=False)
        m.to_method, m.to_branch, m.handed_to = form.cleaned_data['to_method'], form.cleaned_data['to_branch'], form.cleaned_data['handed_to']
        m.created_by = request.user
        m.save()
        verb = "Kassadan pul ko'chirdi" if m.kind == CashMove.Kind.MOVE else "Kassadan pulni qo'lda topshirdi"
        audit.log(request, verb, m, label=f'{describe(m)} — {_fmt(m.amount)}', details={'filial': str(m.branch), 'sana': f'{m.date:%d.%m.%Y}'},
                  target_type='cashmove')
        messages.success(request, f"Yozildi: {describe(m)}, {_fmt(m.amount)} so'm")
        return redirect(_back(m.branch))
    return render(request, 'panel/cash_move_form.html', {
        'nav': 'finance', 'form': form, 'multi': len(branches) > 1, 'balances': balances(branches)})


@panel_required('payments.cashbox')
def cash_opening(request):
    branches = list(branches_for(request.user))
    form = OpeningForm(request.POST or None, user=request.user, initial={'branch': pick_branch(request.user), 'date': timezone.localdate()})
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        made = []
        for key, name in METHODS:
            amount = d.get(f'm_{key}')
            if amount is None:
                continue
            made.append(CashMove.objects.create(kind=CashMove.Kind.OPENING, branch=d['branch'], date=d['date'], amount=amount,
                                                from_method=key, note=d['note'], created_by=request.user))
        audit.log(request, "Kassa boshlang'ich qoldig'ini kiritdi", label=f"{d['branch']} — {d['date']:%d.%m.%Y}",
                  details={METHOD_NAMES[m.from_method]: _fmt(m.amount) for m in made}, target_type='cashmove')
        messages.success(request, "Boshlang'ich qoldiq saqlandi")
        return redirect(_back(d['branch']))
    current = [{'branch': b, 'rows': [(METHOD_NAMES[k], o) for k, o in openings(b).items()]} for b in branches]
    return render(request, 'panel/cash_opening.html', {'nav': 'finance', 'form': form, 'current': current, 'multi': len(branches) > 1})


def _move_or_404(request, pk):
    return get_object_or_404(scope_moves(CashMove.objects.select_related('branch', 'to_branch'), request.user), pk=pk)


@require_POST
@panel_required('payments.view')
def cash_move_void(request, pk):
    m = _move_or_404(request, pk)
    reason = (request.POST.get('reason') or '').strip()[:200]
    nxt = request.POST.get('next') or ''
    back = nxt if nxt.startswith('/panel/') else _back(m.branch)
    if not can_void(request.user, m):
        messages.error(request, "Bekor qilish mumkin emas: yozgan xodim faqat shu kuni, rahbar esa «To'lovni bekor qilish» ruxsati bilan")
        return redirect(back)
    if not reason:
        messages.error(request, 'Bekor qilish sababini yozing')
        return redirect(back)
    m.voided, m.voided_by, m.voided_at, m.void_reason = True, request.user, timezone.now(), reason
    m.save(update_fields=['voided', 'voided_by', 'voided_at', 'void_reason'])
    audit.log(request, 'Kassa harakatini bekor qildi', m, label=f'{m.get_kind_display()}: {describe(m)} — {_fmt(m.amount)}',
              details={'sabab': reason}, target_type='cashmove')
    messages.success(request, 'Bekor qilindi')
    return redirect(back)


@panel_required('payments.view')
def cash_move_receipt(request, pk):
    m = _move_or_404(request, pk)
    if not m.receipt:
        raise Http404
    return FileResponse(m.receipt.open('rb'))
