"""O'quv markaz: guruh bosqichlari — muddatlar ro'yxati va bosqichni yakunlash/tasdiqlash (academics/stages.py)."""
from datetime import date

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date

from academics import stages as st
from academics.models import Group, StageFinish, Teaching
from billing.models import BillingSettings
from billing.services import group_price
from org.scope import scope_groups

from . import audit
from .access import panel_required, perms_of

ORDER = ['sent', 'over', 'soon', 'draft', 'nodate', 'nolevel', 'going']
BADGE = {'sent': 'warn', 'over': 'bad', 'soon': 'warn', 'draft': 'blue', 'nodate': 'gray', 'nolevel': 'gray', 'going': ''}
NEEDED = ('sent', 'over', 'soon', 'draft')
APPROVE = ('groups.change', 'students.move')      # tasdiqlash o'quvchilarni guruhdan o'tkazadi va chiqaradi


def _groups(user):
    return st.center_groups(scope_groups(Group.objects.exclude(name__startswith='Sinov-'), user))


def _date(raw):
    try:
        return parse_date((raw or '').strip())
    except ValueError:
        return None


@panel_required('groups.view')
def stages(request):
    groups = list(_groups(request.user).order_by('branch__order', 'branch__name', 'name'))
    if not groups:
        raise Http404("O'quv markaz guruhlari yo'q")
    can_change = 'groups.change' in perms_of(request.user)
    if request.method == 'POST' and can_change:
        _save_dates(request, groups)
        return redirect(request.get_full_path())
    opened, teachers = st.open_map(groups), {}
    for t in Teaching.objects.filter(group__in=groups, teacher__isnull=False).select_related('teacher').order_by('-pk'):
        teachers[t.group_id] = t.teacher.get_full_name() or t.teacher.username      # asosiysi — birinchi biriktirilgan
    rows = []
    for g in groups:
        state = st.state_of(g, opened.get(g.pk))
        rows.append({'g': g, 'state': state, 'label': st.STATES[state], 'badge': BADGE[state], 'end': st.ends_on(g),
                     'progress': st.progress(g), 'teacher': teachers.get(g.pk, ''), 'months': st.months_of(g)})
    counts = {'kerak': sum(r['state'] in NEEDED for r in rows), 'sanasiz': sum(r['state'] == 'nodate' for r in rows),
              'bosqichsiz': sum(r['state'] == 'nolevel' for r in rows), 'hammasi': len(rows)}
    view = request.GET.get('holat', '')
    keep = {'kerak': NEEDED, 'sanasiz': ('nodate',), 'bosqichsiz': ('nolevel',)}.get(view)
    if keep:
        rows = [r for r in rows if r['state'] in keep]
    rows.sort(key=lambda r: (ORDER.index(r['state']), r['end'] or date.max))
    return render(request, 'panel/stages.html', {'nav': 'groups', 'rows': rows, 'counts': counts, 'view': view, 'can_change': can_change,
                                                 'multi': len({g.branch_id for g in groups}) > 1})


def _save_dates(request, groups):
    changed = []
    for g in groups:
        raw = request.POST.get(f's_{g.pk}')
        if raw is None or not g.level_id:
            continue
        start = _date(raw)
        if raw.strip() and start is None:
            continue                                   # yaroqsiz sana — tegilmaydi
        m = request.POST.get(f'm_{g.pk}', '').strip()
        months = int(m) if m.isdigit() and 1 <= int(m) <= 24 else st.months_of(g)
        if months == st.months_of(g):
            months = g.stage_months                    # o'zgarmadi
        if (start, months) != (g.stage_started_on, g.stage_months):
            g.stage_started_on, g.stage_months = start, months
            g.save(update_fields=['stage_started_on', 'stage_months'])
            changed.append(g.name)
    if changed:
        audit.log(request, "Bosqich sanalarini o'zgartirdi", label=f'{len(changed)} ta guruh', target_type='group', details={'guruhlar': changed})
    messages.success(request, f"Saqlandi: {len(changed)} ta guruh" if changed else "O'zgarish yo'q")


@panel_required('groups.view')
def stage(request, pk):
    group = get_object_or_404(_groups(request.user), pk=pk)
    if not group.level_id:
        messages.error(request, f"{group.name}: avval guruhga bosqich tanlang")
        return redirect('panel:group_edit' if 'groups.change' in perms_of(request.user) else 'panel:stages',
                        **({'pk': pk} if 'groups.change' in perms_of(request.user) else {}))
    granted = perms_of(request.user)
    can_approve = all(p in granted for p in APPROVE)
    finish, students = st.open_finish(group), st.students_of(group)
    targets = st.repeat_targets(group, scope_groups(Group.objects.all(), request.user))
    today, nxt = timezone.localdate(), group.level.next_level()
    form = {'after': st.default_after(group), 'name': st.suggest_name(group, nxt), 'started_on': today.isoformat(),
            'new_group': f'{group.name} (qayta)'[:50], 'own_price_off': False}
    if request.method == 'POST':
        if not can_approve:
            return render(request, 'panel/forbidden.html', {'need': APPROVE}, status=403)
        form.update(after=request.POST.get('after', ''), name=request.POST.get('name', ''), started_on=request.POST.get('started_on', ''),
                    new_group=request.POST.get('new_group', ''), own_price_off='own_price_off' in request.POST)
        try:
            done = _post(request, group, students, targets, form)
            return redirect('panel:stages') if done else redirect('panel:stage', pk=pk)
        except st.StageError as e:
            messages.error(request, str(e))
        finish = st.open_finish(group)
    results = st.results_map(finish)
    history = (StageFinish.objects.filter(group=group, status=StageFinish.Status.APPROVED)
               .select_related('level__course', 'next_level__course', 'approved_by'))
    return render(request, 'panel/stage.html', {
        'nav': 'groups', 'group': group, 'finish': finish, 'sent': finish is not None and finish.status == StageFinish.Status.SENT,
        'rows': [{'s': s, 'r': results.get(s.pk)} for s in students], 'results': st.Result.choices, 'targets': targets,
        'next': nxt, 'next_from': st.next_month(today), 'end': st.ends_on(group), 'progress': st.progress(group),
        'price': group_price(group, BillingSettings.get(group.branch.organization), today.replace(day=1)),
        'can_approve': can_approve, 'form': form, 'history': history})


def _post(request, group, students, targets, form):
    """Belgilarni saqlaydi va amalni bajaradi. True — tasdiqlandi."""
    marks, ids = st.read_marks(request.POST, students), {g.pk for g in targets}
    for row in marks.values():
        if row.get('target_id') is not None and row['target_id'] not in ids:
            row['target_id'] = None
    finish = st.open_finish(group, create=True)
    st.save_marks(finish, marks)
    action = request.POST.get('action')
    if action == 'approve':
        # nom faqat keyingi bosqichga o'tganda o'zgaradi (maydon qolgan hollarda yashirin)
        done = st.approve(finish.pk, request.user, after=form['after'], allowed_targets=targets,
                          name=form['name'] if form['after'] == st.After.NEXT else '', new_group=form['new_group'],
                          started_on=_date(form['started_on']), own_price_off=form['own_price_off'])
        _approved(request, done, form['after'])
        return True
    if action == 'return':
        note = request.POST.get('reason', '').strip()
        st.send_back(finish, note)
        audit.log(request, 'Bosqich natijalarini ustozga qaytardi', group, label=group.name, target_type='group', details={'izoh': note or '—'})
        messages.success(request, "Ustozga qaytarildi")
    else:
        messages.success(request, "Saqlandi (hali tasdiqlanmadi)")
    return False


def _approved(request, done, after):
    group, c = done['group'], done['counts']
    details = {"o'tdi": c['passed'], "qayta o'qiydi": c['repeat'], 'ketdi': c['left'], 'keyin': str(st.After(after).label)}
    if done['old_name'] != group.name:
        details['nom'] = audit.change(done['old_name'], group.name)
    if done['next_level']:
        details['bosqich'] = audit.change(done['level'], done['next_level'])
        details['narx'] = f"{int(done['old_price'])} → {int(done['new_price'])} ({done['price_from']:%m.%Y} dan)"
    audit.log(request, 'Guruh bosqichini tasdiqladi', group, label=f"{done['old_name']}: {done['level']}", target_type='group', details=details)
    if done['gone']:
        from access.sync import sync_in_background
        sync_in_background()
    text = [{st.After.NEXT: f"{group.name} — {done['next_level']} bosqichiga o'tdi",
             st.After.SAME: f"{group.name} — {done['level']} bosqichida davom etadi",
             st.After.FINISH: f"{group.name} — kurs yakunlandi"}[st.After(after)]]
    if done['moved']:
        text.append(f"{done['moved']} ta o'quvchi qayta o'qishga o'tkazildi")
    if done['gone']:
        text.append(f"{done['gone']} ta o'quvchi «Chiqqanlar»ga o'tdi" + (" (kursni bitirganlar — «Kursni bitirganlar» ro'yxatida)"
                                                                         if after == st.After.FINISH else ''))
    if done['next_level'] and done['old_price'] != done['new_price']:
        text.append(f"Yangi narx {done['price_from']:%d.%m.%Y} dan")
    messages.success(request, '. '.join(text) + '.')
