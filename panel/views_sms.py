"""Panel → SMS (Eskiz): qarzdorlarga eslatma (ko'rib chiqib, tasdiqlab yuboriladi), sinov SMS, matnlar va jurnal (2026-12-18)."""
import secrets

from django import forms
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from org.scope import branch_ids, branches_for, orgs_for
from sms import eskiz
from sms.campaign import debtors
from sms.models import SmsMessage, SmsTemplate
from sms.services import daily_limit, normalize_phone, parts, placeholders, queue, render as render_text, sent_today

from . import audit
from .access import panel_required

PRICE_PER_PART = 320        # 18.12 sinovi: 2 qismli SMS uchun 640 so'm yechildi — taxminiy xarajat shu bo'yicha


class TemplateForm(forms.ModelForm):
    class Meta:
        model = SmsTemplate
        fields = ['name', 'kind', 'organization', 'text', 'is_active']
        widgets = {'text': forms.Textarea(attrs={'rows': 5})}

    def __init__(self, *args, user=None, **kw):
        super().__init__(*args, **kw)
        self.fields['organization'].queryset = orgs_for(user)
        self.fields['organization'].required = False

    def clean_text(self):
        text = self.cleaned_data['text'].strip()
        unknown = placeholders(text) - {'ism', 'summa', 'oy', 'tashkilot'}
        if unknown:
            raise forms.ValidationError(f"Noma'lum o'zgaruvchi: {', '.join('{' + u + '}' for u in sorted(unknown))}")
        return text


def _templates(user):
    return SmsTemplate.objects.filter(Q(organization__isnull=True) | Q(organization__in=orgs_for(user)))


def _log(user):
    """Jurnal: o'z filiallari SMS'lari + o'zi yuborgan filialsiz SMS'lar (sinov SMS filialga bog'lanmaydi — 22.12 da ish maydoni
    tanlangan founder'ga ham ko'rinmay qolgan edi)."""
    qs = SmsMessage.objects.select_related('student__user', 'template', 'created_by')
    ids = branch_ids(user)
    return qs if ids is None else qs.filter(Q(branch_id__in=ids) | Q(branch__isnull=True, created_by=user))


def _branch(request, data):
    raw = data.get('filial', '')
    if raw.isdigit() and any(b.pk == int(raw) for b in branches_for(request.user)):
        return int(raw)
    return None


@panel_required('sms.send')
def sms_home(request):
    templates = list(_templates(request.user))
    log = list(_log(request.user)[:60])
    return render(request, 'panel/sms.html', {
        'nav': 'sms', 'configured': eskiz.configured(), 'balance': eskiz.balance() if eskiz.configured() else None,
        'today': sent_today(), 'limit': daily_limit(), 'templates': templates,
        'debt_templates': [t for t in templates if t.is_active and t.kind == SmsTemplate.Kind.DEBT],
        'active_templates': [t for t in templates if t.is_active],
        'branches': list(branches_for(request.user).select_related('organization')), 'log': log,
        'queued': _log(request.user).filter(status=SmsMessage.Status.QUEUED).count(),
    })


@require_POST
@panel_required('sms.send')
def sms_debtors(request):
    """1-qadam «Ko'rib chiqish» (confirm yo'q) — kimga va qanday matn; 2-qadam «Yuborish» (confirm=ha) — navbatga."""
    template = get_object_or_404(_templates(request.user).filter(is_active=True, kind=SmsTemplate.Kind.DEBT), pk=request.POST.get('matn'))
    branch_id = _branch(request, request.POST)
    try:
        min_debt = max(int(request.POST.get('kamida') or 1), 1)
    except ValueError:
        min_debt = 1
    data = debtors(request.user, template, branch_id, min_debt)
    if request.POST.get('confirm') != 'ha':
        return render(request, 'panel/sms_preview.html', {
            'nav': 'sms', 'template': template, 'branch_id': branch_id, 'min_debt': min_debt, 'data': data,
            'sample': data['rows'][:40], 'cost': data['parts'] * PRICE_PER_PART,
            'branch': next((b for b in branches_for(request.user) if b.pk == branch_id), None),
            'over_limit': sent_today() + len(data['rows']) > daily_limit(), 'configured': eskiz.configured()})
    if not data['rows']:
        messages.info(request, 'Yuboriladigan SMS yo\'q')
        return redirect('panel:sms')
    if sent_today() + len(data['rows']) > daily_limit():
        messages.error(request, f"Kunlik chegara ({daily_limit()} ta) oshib ketadi — filial yoki qarz summasi bilan kamaytiring")
        return redirect('panel:sms')
    batch = secrets.token_hex(5)
    n = queue(data['rows'], template, by=request.user, batch=batch)
    audit.log(request, "Qarzdorlarga SMS yubordi", label=template.name, target_type='sms',
              details={'SMS': n, 'o\'quvchi': data['students'], 'filial': str(branch_id or 'hammasi'), 'kamida': min_debt})
    messages.success(request, f"{n} ta SMS navbatga qo'yildi — bir necha daqiqada yuboriladi. Natija pastdagi jurnalda.")
    return redirect('panel:sms')


@require_POST
@panel_required('sms.send')
def sms_test(request):
    template = get_object_or_404(_templates(request.user).filter(is_active=True), pk=request.POST.get('matn'))
    phone = normalize_phone(request.POST.get('telefon'))
    if not phone:
        messages.error(request, "Telefon raqam noto'g'ri (masalan: 90 123 45 67)")
        return redirect('panel:sms')
    text = render_text(template, ism=request.POST.get('ism', '').strip() or None, summa=request.POST.get('summa', '').strip() or None)
    if placeholders(text):
        messages.error(request, "Matndagi o'zgaruvchilarni to'ldiring (ism / summa)")
        return redirect('panel:sms')
    queue([(phone, text, None, None)], template, by=request.user, batch='sinov')
    audit.log(request, 'Sinov SMS yubordi', label=f'{template.name} → {phone[:5]}…{phone[-2:]}', target_type='sms')
    messages.success(request, f"Sinov SMS navbatga qo'yildi ({parts(text)} qism). Natija pastdagi jurnalda.")
    return redirect('panel:sms')


@panel_required('sms.send')
def sms_template(request, pk=None):
    obj = get_object_or_404(_templates(request.user), pk=pk) if pk else None
    if obj is not None and obj.organization_id is None and branch_ids(request.user) is not None:
        messages.error(request, "Umumiy matnni faqat rahbariyat o'zgartiradi")
        return redirect('panel:sms')
    form = TemplateForm(request.POST or None, instance=obj, user=request.user)
    if request.method == 'POST' and request.POST.get('delete') and obj is not None:
        if obj.messages.exists():
            obj.is_active = False
            obj.save(update_fields=['is_active'])
            messages.success(request, "Matn ishlatilgan — o'chirilmadi, faolsiz qilindi")
        else:
            obj.delete()
            messages.success(request, "Matn o'chirildi")
        return redirect('panel:sms')
    if request.method == 'POST' and form.is_valid():
        saved = form.save()
        audit.log(request, 'SMS matnini saqladi', label=saved.name, target_type='sms')
        messages.success(request, 'Matn saqlandi')
        return redirect('panel:sms')
    return render(request, 'panel/sms_template.html', {'nav': 'sms', 'form': form, 'obj': obj})
