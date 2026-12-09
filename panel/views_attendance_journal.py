"""Davomat jurnali sahifasi: sinf/guruh + oy (+ fan) bo'yicha to'liq oylik davomat va Excel. Qarang `attendance_journal.py`."""
from datetime import timedelta

from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from academics.models import Group, Subject
from org.scope import scope_groups

from .access import panel_required
from .attendance_journal import LEGEND, build, natural, parse_month, xlsx


@panel_required('monitoring.view')
def attendance_journal(request):
    today = timezone.localdate()
    g = request.GET
    groups = sorted(scope_groups(Group.objects.exclude(name__startswith='Sinov-').select_related('branch__organization'), request.user),
                    key=lambda x: (x.branch.organization.name if x.branch_id else '', natural(x.name)))
    group = next((x for x in groups if str(x.pk) == g.get('guruh')), None)
    month = parse_month(g.get('oy'), today)
    subjects = list(Subject.objects.filter(teachings__group=group).distinct().order_by('name')) if group else []
    subject = next((s for s in subjects if str(s.pk) == g.get('fan')), None)
    data = build(group, month, today, subject.pk if subject else None) if group else None
    if data and g.get('export') == 'xlsx':
        resp = HttpResponse(xlsx(data, subject.name if subject else ''),
                            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        resp['Content-Disposition'] = f'attachment; filename="davomat-{group.pk}-{month:%Y-%m}.xlsx"'
        return resp
    months, m = [], today.replace(day=1)
    for _ in range(12):
        months.append(m)
        m = (m - timedelta(days=1)).replace(day=1)
    params = g.copy()
    params.pop('export', None)
    many_orgs = len({x.branch.organization_id for x in groups if x.branch_id}) > 1
    return render(request, 'panel/attendance_journal.html', {
        'nav': 'attendance_journal', 'groups': groups, 'group': group, 'months': months, 'month': month, 'subjects': subjects,
        'subject': subject, 'data': data, 'legend': LEGEND, 'qs': params.urlencode(), 'many_orgs': many_orgs})
