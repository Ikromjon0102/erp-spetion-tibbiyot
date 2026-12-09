"""«Kutayotganlar» (o'quv markaz, 2026-12-10): guruhsiz o'quvchilar ro'yxati va ularni guruhga joylash. Qoidalar — academics/waiting.py."""
from datetime import date

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from academics.models import Group
from academics.waiting import CENTER, next_month_start, place as place_student, waiting_qs
from accounts.models import Student
from org.scope import scope_groups, scope_students

from . import audit
from .access import panel_required, perms_of
from .attendance_journal import natural


def _groups(user):
    return sorted(scope_groups(Group.objects.filter(branch__organization__kind=CENTER).exclude(name__startswith='Sinov-')
                               .select_related('branch', 'level__course'), user),
                  key=lambda g: (g.branch.order if g.branch_id else 0, g.branch.name if g.branch_id else '', natural(g.name)))


@panel_required('students.view')
def waiting(request):
    granted = perms_of(request.user)
    qs = waiting_qs(scope_students(Student.objects.all(), request.user)).select_related('user', 'branch').prefetch_related('parents', 'waits')
    q = request.GET.get('q', '').strip()
    if q:
        name = Q()
        for token in q.split():
            name &= Q(user__first_name__icontains=token) | Q(user__last_name__icontains=token)
        qs = qs.filter(name)
    rows = []
    for s in qs.order_by('-user__date_joined'):
        w = next((x for x in s.waits.all() if x.end is None), None)
        parent = next(iter(s.parents.all()), None)
        rows.append({'s': s, 'since': timezone.localtime(w.created_at if w else s.user.date_joined).date(),
                     'from_group': w.from_group if w else '', 'back': w is not None, 'parent': parent})
    return render(request, 'panel/waiting.html', {
        'nav': 'waiting', 'rows': rows, 'q': q, 'groups': _groups(request.user), 'start': next_month_start(),
        'can_place': 'students.change' in granted, 'can_group': 'groups.change' in granted,
        'show_phone': 'sensitive.phones' in granted})


@require_POST
@panel_required('students.change')
def place(request):
    group = next((g for g in _groups(request.user) if str(g.pk) == request.POST.get('group')), None)
    try:
        start = date.fromisoformat(request.POST.get('start') or '')
    except ValueError:
        start = None
    ids = [int(x) for x in request.POST.getlist('ids') if x.isdigit()]
    students = list(waiting_qs(scope_students(Student.objects.filter(pk__in=ids), request.user)).select_related('user', 'branch'))
    if group is None or start is None or not students:
        messages.error(request, "O'quvchilarni belgilang, guruh va boshlanish sanasini tanlang.")
        return redirect('panel:waiting')
    other_org = [s for s in students if s.branch.organization_id != group.branch.organization_id]
    if other_org:
        messages.error(request, "Boshqa tashkilot o'quvchisini bu guruhga joylab bo'lmaydi: " + ', '.join(s.user.get_full_name() for s in other_org))
        return redirect('panel:waiting')
    for s in students:
        kind = place_student(s, group, start)
        audit.log(request, "O'quvchini guruhga joyladi (kutayotganlardan)", s, label=f'{s.user.get_full_name()} → {group.name}',
                  details={'boshlanish': f'{start:%d.%m.%Y}', 'holat': 'yangi' if kind == 'new' else 'qaytdi'}, target_type='student')
    messages.success(request, f"{len(students)} ta o'quvchi «{group.name}» guruhiga joylandi, hisob {start:%d.%m.%Y} dan.")
    return redirect('panel:waiting')
