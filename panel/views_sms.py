"""Panel → SMS (Eskiz): qarzdorlarga eslatma (ko'rib chiqib, tasdiqlab yuboriladi), sinov SMS, matnlar va jurnal (2026-12-18).
22.12: tanlab yuborish (o'quvchilar / sinf ro'yxatida belgilanganlarga yoki ro'yxatdagi hammasiga) va Eskiz kabinetidan
tasdiqlangan matnlarni tanlab qo'shish (o'zgaruvchili %w/%d matnlar hozircha qo'shilmaydi)."""
import copy
import secrets

from django import forms
from django.contrib import messages
from django.db.models import Q
from django.http import QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import Student
from org.scope import branch_ids, branches_for, orgs_for, scope_students
from sms import eskiz, failed
from sms.campaign import debtors, selected
from sms.models import SmsMessage, SmsTemplate
from sms.services import daily_limit, normalize_phone, parts, placeholders, queue, render as render_text, sent_today

from . import audit
from .access import panel_required, perms_of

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


# ------------------------------------------------------------------ tanlab yuborish (22.12)

MAX_SELECT = 3000


def _selection(request):
    """O'quvchilar sahifasidan: `ids` (belgilanganlar) yoki `all=1` + `qs` (shu filtrdagi hammasi). Faqat ko'rish doirasidagilar."""
    if request.POST.get('all') == '1':
        from .views_students import _filtered
        fake = copy.copy(request)
        fake.GET = QueryDict(request.POST.get('qs', ''))
        qs = _filtered(fake, perms_of(request.user))
    else:
        ids = [int(x) for x in request.POST.getlist('ids') if x.isdigit()][:MAX_SELECT]
        qs = scope_students(Student.objects.filter(pk__in=ids), request.user)
    return list(qs.select_related('user', 'branch__organization').prefetch_related('parents')[:MAX_SELECT])


@require_POST
@panel_required('sms.send')
def sms_select(request):
    """1-qadam: kimga va qaysi matn (matnni almashtirsa — qayta ko'rsatiladi); 2-qadam `confirm=ha` — navbatga."""
    students = _selection(request)
    back = reverse('panel:students') + ('?' + request.POST.get('qs', '') if request.POST.get('qs') else '')
    if not students:
        messages.info(request, "Hech kim tanlanmagan — ro'yxatda o'quvchilarni belgilang")
        return redirect(back)
    orgs = {st.branch.organization_id for st in students if st.branch_id}
    options = [t for t in _templates(request.user).filter(is_active=True).select_related('organization')
               if t.organization_id is None or t.organization_id in orgs]
    template = next((t for t in options if str(t.pk) == request.POST.get('matn')), options[0] if options else None)
    data = selected(request.user, template, students) if template else None
    if request.POST.get('confirm') == 'ha' and template:
        if not data['rows']:
            messages.info(request, "Yuboriladigan SMS yo'q")
            return redirect(back)
        if sent_today() + len(data['rows']) > daily_limit():
            messages.error(request, f"Kunlik chegara ({daily_limit()} ta) oshib ketadi — kamroq o'quvchi tanlang")
            return redirect(back)
        n = queue(data['rows'], template, by=request.user, batch=secrets.token_hex(5))
        audit.log(request, 'Tanlab SMS yubordi', label=template.name, target_type='sms',
                  details={'SMS': n, "o'quvchi": data['students']})
        messages.success(request, f"{n} ta SMS navbatga qo'yildi — bir necha daqiqada yuboriladi. Natija «SMS» sahifasidagi jurnalda.")
        return redirect(back)
    return render(request, 'panel/sms_select.html', {
        'nav': 'sms', 'students': students, 'options': options, 'template': template, 'data': data,
        'sample': data['rows'][:40] if data else [], 'cost': data['parts'] * PRICE_PER_PART if data else 0,
        'all': request.POST.get('all') == '1', 'qs': request.POST.get('qs', ''), 'ids': [st.pk for st in students],
        'over_limit': bool(data) and sent_today() + len(data['rows']) > daily_limit(), 'configured': eskiz.configured(), 'back': back})


# ------------------------------------------------------------------ ketmagan SMS'lar (29.12)

@panel_required('sms.send')
def sms_failed(request):
    """O'zi yuborgan, lekin ketmagan SMS'lar: qayta yuborish yoki yopish. Bildirishnoma shu sahifani ochadi."""
    if request.method == 'POST' and request.POST.get('amal') == 'yopish':
        n = failed.close(request.user)
        audit.log(request, 'Ketmagan SMS ro\'yxatini yopdi', label=f'{n} ta', target_type='sms')
        messages.success(request, "Ro'yxat yopildi, SMS yuborilmadi")
        return redirect('panel:sms')
    if request.method == 'POST':
        data = failed.plan(request.user)
        if sent_today() + len(data['rows']) > daily_limit():
            messages.error(request, f"Kunlik chegara ({daily_limit()} ta) oshib ketadi — ertaga yuboring")
            return redirect('panel:sms_failed')
        n = failed.resend(request.user)
        if n:
            audit.log(request, 'Ketmagan SMS\'larni qayta yubordi', label=f'{n} ta', target_type='sms', details={'SMS': n})
            messages.success(request, f"{n} ta SMS navbatga qo'yildi — bir necha daqiqada yuboriladi. Ketmasa, sizga yana xabar keladi.")
        else:
            messages.info(request, "Qayta yuboriladigan SMS yo'q")
        return redirect('panel:sms')
    data = failed.plan(request.user)
    return render(request, 'panel/sms_failed.html', {
        'nav': 'sms_failed', 'data': data, 'sample': data['rows'][:40], 'cost': sum(parts(r[1]) for r in data['rows']) * PRICE_PER_PART,
        'balance': eskiz.balance() if data['rows'] else None, 'has_push': request.user.push_subscriptions.exists()})


# ------------------------------------------------------------------ Eskiz'dan matn qo'shish (22.12)

def _guess_kind(text):
    low = text.lower().replace("'", '').replace('`', '').replace('ʻ', '')
    if 'tolov' in low:
        return SmsTemplate.Kind.DEBT
    if 'ishtirok etmad' in low or 'darsga kelmad' in low:
        return SmsTemplate.Kind.ABSENT
    return SmsTemplate.Kind.OTHER


@panel_required('sms.send')
def sms_import(request):
    error, items = '', []
    try:
        items = eskiz.templates() if eskiz.configured() else []
    except eskiz.EskizError as e:
        error = str(e)
    mine = list(_templates(request.user).select_related('organization'))
    orgs = list(orgs_for(request.user))
    can_all = branch_ids(request.user) is None
    rows = []
    for t in items:
        added = [x.organization.label if x.organization else 'hamma tashkilot' for x in mine if x.text.strip() == t['text']]
        rows.append({**t, 'ok': t['status'] in ('service', 'reklama') and not t['vars'], 'kind': _guess_kind(t['text']), 'added': added})
    if request.method == 'POST' and not error:
        raw = request.POST.get('org', '')
        org = next((o for o in orgs if str(o.pk) == raw), None)
        if org is None and not (raw == '' and can_all):
            messages.error(request, 'Tashkilotni tanlang')
            return redirect('panel:sms_import')
        picked = {int(x) for x in request.POST.getlist('pick') if x.isdigit()}
        made = []
        for r in rows:
            if r['id'] not in picked or not r['ok']:
                continue
            if SmsTemplate.objects.filter(text=r['text'], organization=org).exists():
                continue
            kind = request.POST.get(f"kind_{r['id']}")
            kind = kind if kind in SmsTemplate.Kind.values else r['kind']
            label = ' '.join(r['text'].replace('Assalomu aleykum!', '').split())[:60]
            made.append(SmsTemplate.objects.create(
                name=f"{label}… (Eskiz {r['id']})"[:100], text=r['text'], kind=kind, organization=org, is_active=True,
                eskiz_id=r['id'], eskiz_type=r['status']))
        if made:
            audit.log(request, "Eskiz'dan SMS matni qo'shdi", label=f'{len(made)} ta matn', target_type='sms',
                      details={'tashkilot': org.label if org else 'hamma', 'Eskiz id': ', '.join(str(m.eskiz_id) for m in made)})
            messages.success(request, f"{len(made)} ta matn qo'shildi")
        else:
            messages.info(request, "Yangi matn qo'shilmadi (tanlanmagan yoki allaqachon bor)")
        return redirect('panel:sms')
    return render(request, 'panel/sms_import.html', {
        'nav': 'sms', 'rows': rows, 'error': error, 'configured': eskiz.configured(), 'orgs': orgs, 'can_all': can_all,
        'kinds': SmsTemplate.Kind.choices})
