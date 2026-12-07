"""Dam olish kunlari (bayram, ta'til): qaysi tashkilotda qaysi kunlari dars bo'lmaydi (org/holidays.py)."""
from datetime import date, timedelta

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from org.models import Holiday, Organization
from org.richtext import clean, plain_of
from org.scope import _base_branch_ids

from . import audit
from .access import panel_required

MAX_DAYS = 120
MAX_TEXT, MAX_HTML = 2000, 20000        # tabrik: ko'rinadigan matn va teglari bilan


def _orgs(user):
    """Dam olish kunini belgilay oladigan tashkilotlar: hamma filiali shu xodimga ochiq (bitta filial rahbari butun markazniki uchun emas)."""
    orgs = list(Organization.objects.filter(is_active=True).prefetch_related('branches'))
    ids = _base_branch_ids(user)
    if ids is None:
        return orgs
    mine = lambda o: [b.pk for b in o.branches.all() if b.is_active]
    return [o for o in orgs if mine(o) and set(mine(o)) <= set(ids)]


def _date(raw):
    try:
        return date.fromisoformat((raw or '').strip())
    except ValueError:
        return None


def _same(h, orgs):
    """Shu kunning boshqa tashkilotlardagi aynan bir xil yozuvlari (birga tahrirlanadi), o'zi bilan."""
    return list(Holiday.objects.filter(organization__in=orgs, start=h.start, end=h.end, name=h.name, title=h.title, message=h.message)
                .select_related('organization').order_by('organization__order'))


@panel_required('schedule.change')
def holidays(request):
    orgs = _orgs(request.user)
    form = {'orgs': [o.pk for o in orgs if o.kind == Organization.Kind.SCHOOL] or [o.pk for o in orgs[:1]], 'start': '', 'end': '', 'name': '',
            'title': '', 'message': ''}
    edit = request.POST.get('id') if request.POST.get('action') == 'edit' else request.GET.get('tahrir')
    rows = []
    if edit:
        h = get_object_or_404(Holiday, pk=edit if str(edit).isdigit() else 0, organization__in=orgs)
        rows = _same(h, orgs)
        edit = h.pk
        form = {'orgs': [x.organization_id for x in rows], 'start': h.start.isoformat(), 'end': h.end.isoformat() if h.end != h.start else '',
                'name': h.name, 'title': h.title, 'message': clean(h.message)}
    choices = [x.organization for x in rows] if edit else orgs
    if request.method == 'POST':
        if request.POST.get('action') == 'delete':
            h = get_object_or_404(Holiday, pk=request.POST.get('id') or 0, organization__in=orgs)
            audit.log(request, "Dam olish kunini o'chirdi", label=f'{h.organization.label}: {h}', target_type='holiday')
            h.delete()
            messages.success(request, "O'chirildi")
            return redirect('panel:holidays')
        raw = request.POST.get('message', '')
        form = {'orgs': [o.pk for o in choices if str(o.pk) in request.POST.getlist('org')], 'start': request.POST.get('start', ''),
                'end': request.POST.get('end', ''), 'name': ' '.join(request.POST.get('name', '').split())[:100],
                'title': ' '.join(request.POST.get('title', '').split())[:80], 'message': clean(raw[:MAX_HTML])}
        start, end = _date(form['start']), _date(form['end'] or form['start'])
        chosen = [o for o in choices if o.pk in form['orgs']]
        error = ''
        if not chosen:
            error = 'Tashkilotni tanlang'
        elif start is None or end is None:
            error = "Sanani to'g'ri kiriting"
        elif end < start:
            error = "Tugash sanasi boshlanishidan oldin bo'lmasin"
        elif (end - start).days >= MAX_DAYS:
            error = f"Dam olish {MAX_DAYS} kundan oshmasin"
        elif not form['name']:
            error = "Nomini yozing (masalan: Konstitutsiya kuni)"
        elif len(raw) > MAX_HTML or len(plain_of(form['message'])) > MAX_TEXT:
            error = f"Tabrik matni {MAX_TEXT} belgidan oshmasin"
        else:
            busy = (Holiday.objects.filter(organization__in=chosen, start__lte=end, end__gte=start)
                    .exclude(pk__in=[x.pk for x in rows if x.organization in chosen]).select_related('organization').first())
            if busy:
                error = f"{busy.organization.label}: bu kunlar allaqachon belgilangan ({busy})"
        if not error:
            for x in rows:
                if x.organization in chosen:
                    x.start, x.end, x.name, x.title, x.message = start, end, form['name'], form['title'], form['message']
                    x.save()
            for o in chosen if not edit else []:
                Holiday.objects.create(organization=o, start=start, end=end, name=form['name'], title=form['title'], message=form['message'], created_by=request.user)
            when = f'{start:%d.%m.%Y}' + (f'–{end:%d.%m.%Y}' if end != start else '')
            audit.log(request, "Dam olish kunini o'zgartirdi" if edit else 'Dam olish kunini belgiladi', label=f"{when} {form['name']}", target_type='holiday',
                      details={'tashkilot': [o.label for o in chosen]})
            messages.success(request, f"{'Saqlandi' if edit else 'Belgilandi'}: {when}, {', '.join(o.label for o in chosen)}")
            return redirect('panel:holidays')
        messages.error(request, error)
    today = timezone.localdate()
    items = (Holiday.objects.filter(organization__in=orgs, end__gte=today - timedelta(days=365)).select_related('organization')
             .order_by('start', 'organization__order'))
    items = list(items)
    return render(request, 'panel/holidays.html', {'nav': 'holidays', 'orgs': orgs, 'choices': choices, 'edit': edit, 'form': form, 'today': today,
                                                   'coming': [h for h in items if h.end >= today], 'past': [h for h in reversed(items) if h.end < today],
                                                   'default_text': Holiday.DEFAULT_TEXT, 'default_title': Holiday.DEFAULT_TITLE})
