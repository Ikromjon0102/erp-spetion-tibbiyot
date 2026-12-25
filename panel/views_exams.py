"""Maktab imtihonlari (panel): ustozlar kiritgan natijalar, kiritmaganlar, tasdiqlash (ota-onalarga ochish), muddat va Excel."""
from datetime import date, datetime

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from exams import services
from exams.models import ExamDay, ExamSheet
from org.scope import current_org, orgs_for

from . import audit
from .access import panel_required, perms_of


def _schools(request):
    return [o for o in orgs_for(request.user) if o.kind == services.SCHOOL]


def _org(request):
    schools = _schools(request)
    if not schools:
        raise Http404
    org = current_org(request)
    return (org if org.kind == services.SCHOOL else schools[0]), schools


def _back(org, day=None):
    return redirect(f"{reverse('panel:exams')}?org={org.pk}" + (f'&kun={day.pk}' if day else ''))


@panel_required('exams.view')
def exams(request):
    org, schools = _org(request)
    services.ensure_day(org)
    days = list(ExamDay.objects.filter(organization=org))
    wanted = request.POST.get('kun') or request.GET.get('kun') or ''
    day = next((d for d in days if str(d.pk) == wanted), None) or next((d for d in days if not d.cancelled), days[0] if days else None)
    can_approve = 'exams.approve' in perms_of(request.user)
    if request.method == 'POST':
        if not can_approve:
            raise Http404
        return _action(request, org, day)
    if day is not None and request.GET.get('export') == 'xlsx':
        resp = HttpResponse(services.xlsx(day), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        resp['Content-Disposition'] = f'attachment; filename="imtihon-{org.pk}-{day.date:%Y-%m-%d}.xlsx"'
        return resp
    report = services.day_report(day) if day else []
    today = timezone.localdate()
    online = set(day.online_groups.values_list('pk', flat=True)) if day and day.quarter else set()
    groups = services.school_groups(org)
    return render(request, 'panel/exams.html', {
        'online_names': [g.name for g in groups if g.pk in online], 'today': today, 'quarter_now': services.quarter_now(today),
        'edit_groups': [{'g': g, 'on': g.pk in online, 'senior': services.takes_online(g.name)} for g in groups],
        'new_groups': [{'g': g, 'on': False, 'senior': services.takes_online(g.name)} for g in groups],
        'nav': 'exams', 'org': org, 'orgs': schools, 'days': days, 'day': day, 'report': report, 'can_approve': can_approve,
        'is_open': day is not None and services.is_open(day), 'now': timezone.now(),
        'n_sheets': sum(len(g['rows']) for g in report), 'n_classes': sum(1 for g in report if g['rows'])})


def _save_quarter(request, org, day, edit):
    if edit and (day is None or not day.quarter):
        raise Http404
    p = request.POST
    try:
        if edit and day.approved:
            raise services.ExamError("Natijalar tasdiqlangan — avval tasdiqni bekor qiling")
        try:
            start, end = date.fromisoformat(p.get('date', '')), date.fromisoformat(p.get('end_date', ''))
            deadline = timezone.make_aware(datetime.fromisoformat(p['deadline'])) if p.get('deadline') else None
        except ValueError:
            raise services.ExamError("Sanalarni to'g'ri kiriting")
        quarter = int(p['quarter']) if p.get('quarter', '').isdigit() else None
        online = {int(x) for x in p.getlist('online') if x.isdigit()}
        saved = services.save_quarter(org, quarter, start, end, online, deadline, day if edit else None)
    except services.ExamError as e:
        messages.error(request, str(e))
        return _back(org, day)
    audit.log(request, "Chorak imtihonini o'zgartirdi" if edit else 'Chorak imtihonini ochdi', label=f'{org.label}: {saved.title}',
              details={'Platformada': [g.name for g in saved.online_groups.all()]}, target_type='exams')
    messages.success(request, f"{saved.title}: ustozlar {timezone.localtime(saved.deadline):%d.%m.%Y %H:%M} gacha kiritadi")
    return _back(org, saved)


def _action(request, org, day):
    action = request.POST.get('action')
    if action in ('add_quarter', 'edit_quarter'):
        return _save_quarter(request, org, day, action == 'edit_quarter')
    if action == 'add_day':
        try:
            d = date.fromisoformat(request.POST.get('date', ''))
        except ValueError:
            messages.error(request, "Sanani tanlang")
            return _back(org, day)
        new, created = ExamDay.objects.get_or_create(organization=org, date=d, defaults={'deadline': services.default_deadline(d)})
        if not created and new.cancelled:
            new.cancelled = False
            new.save(update_fields=['cancelled'])
        audit.log(request, "Imtihon kunini qo'shdi", label=f'{org.label}: {d:%d.%m.%Y}', target_type='exams')
        messages.success(request, f"{d:%d.%m.%Y} imtihon kuni qo'shildi")
        return _back(org, new)
    if day is None:
        return _back(org)
    label = f'{org.label}: {day.title}'
    try:
        if action == 'approve':
            services.approve(day, request.user)
            audit.log(request, 'Imtihon natijalarini tasdiqladi (ota-onalarga ochildi)', label=label, target_type='exams')
            messages.success(request, "Tasdiqlandi — natijalar ota-onalarga ko'rinmoqda")
        elif action == 'unapprove':
            services.unapprove(day)
            audit.log(request, 'Imtihon tasdiqini bekor qildi', label=label, target_type='exams')
            messages.success(request, "Tasdiq bekor qilindi — ota-onalarga ko'rinmaydi. Ustozlar tuzatishi uchun muddatni uzaytiring")
        elif action == 'deadline':
            try:
                dt = timezone.make_aware(datetime.fromisoformat(request.POST.get('deadline', '')))
            except ValueError:
                raise services.ExamError("Muddatni to'g'ri kiriting")
            day.deadline = dt
            day.save(update_fields=['deadline'])
            audit.log(request, "Imtihon kiritish muddatini o'zgartirdi", label=f'{label} → {dt:%d.%m.%Y %H:%M}', target_type='exams')
            messages.success(request, 'Muddat saqlandi')
        elif action in ('cancel', 'restore'):
            if action == 'cancel' and day.sheets.exists():
                raise services.ExamError("Natija kiritilgan kunni bekor qilib bo'lmaydi")
            day.cancelled = action == 'cancel'
            day.save(update_fields=['cancelled'])
            audit.log(request, "Imtihon kunini bekor qildi" if day.cancelled else "Imtihon kunini qaytardi", label=label, target_type='exams')
            messages.success(request, 'Saqlandi')
    except services.ExamError as e:
        messages.error(request, str(e))
    return _back(org, day)


@panel_required('exams.view')
def exam_sheet(request, pk):
    sheet = get_object_or_404(ExamSheet.objects.select_related('day__organization', 'group', 'subject', 'entered_by'), pk=pk)
    if sheet.day.organization not in _schools(request):
        raise Http404
    saved = {r.student_id: r for r in sheet.results.all()}
    rows = [{'name': f'{s.user.last_name} {s.user.first_name}'.strip(), 'r': saved.get(s.pk)} for s in services.students_of(sheet.group)]
    return render(request, 'panel/exam_sheet.html', {'nav': 'exams', 'sheet': sheet, 'rows': rows, 'stats': services.sheet_stats(sheet)})
