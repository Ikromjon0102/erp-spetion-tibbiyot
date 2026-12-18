import re
from datetime import timedelta

from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from academics import stages
from academics.models import Group, Teaching
from accounts.models import Student
from org.scope import pick_branch, scope_groups

from . import audit
from .hubs import org_hub
from .access import panel_required
from .forms import GroupForm
from .terms import localize, localize_form, terms_of


def _natural(group):
    m = re.match(r'\s*(\d+)', group.name)
    return (int(m.group(1)) if m else 999, group.name)


@panel_required('groups.view')
@org_hub('groups')
def groups(request):
    """Jadval ko'rinishi (founder, 18.12: kartalar chiroyli, lekin tushunarsiz edi): nom, ustoz, kunlar/vaqt, o'quvchi, filial,
    markazda bosqich tugashi; qidiruv (guruh yoki ustoz), filial va dars kunlari bo'yicha filtr."""
    from org.scope import branches_for
    base = scope_groups(Group.objects.exclude(name__startswith='Sinov-').select_related('level__course', 'branch__organization', 'class_teacher'), request.user)
    # faqat faol o'quvchilar (chiqarilganlar sanalmaydi — o'quvchilar ro'yxati bilan bir xil son)
    qs = base.annotate(n=Count('students', filter=Q(students__user__is_active=True), distinct=True)
                       + Count('enrollments', filter=Q(enrollments__left_on__isnull=True, enrollments__student__user__is_active=True), distinct=True))
    g = request.GET
    q, kun = g.get('q', '').strip(), g.get('kun', '')
    branches = list(branches_for(request.user).select_related('organization'))
    branch_id = int(g['filial']) if g.get('filial', '').isdigit() and any(b.pk == int(g['filial']) for b in branches) else None
    if branch_id:
        qs = qs.filter(branch_id=branch_id)
    if kun in ('toq', 'juft'):
        qs = qs.filter(weekdays__startswith='0' if kun == 'toq' else '1')
    rows = list(qs)
    teachers = {}
    for gid, first, last in (Teaching.objects.filter(group__in=[r.pk for r in rows], teacher__isnull=False)
                             .order_by('pk').values_list('group_id', 'teacher__first_name', 'teacher__last_name')):
        name = f'{first} {last}'.strip()
        if name and name not in teachers.setdefault(gid, []):
            teachers[gid].append(name)
    if q:
        low = q.lower()
        rows = [r for r in rows if low in r.name.lower() or any(low in t.lower() for t in teachers.get(r.pk, []))]
    today = timezone.localdate()
    center = any(r.branch_id and r.branch.organization.kind == 'center' for r in rows) or \
        stages.center_groups(scope_groups(Group.objects.all(), request.user)).exists()
    for r in rows:
        r.teachers = teachers.get(r.pk, [])
        r.is_center = bool(r.branch_id and r.branch.organization.kind == 'center')
        if r.is_center:
            r.stage_end, r.stage_state = stages.ends_on(r), stages.state_of(r, today=today)
    rows.sort(key=lambda r: ((r.branch.organization.name, r.branch.name) if r.branch_id else ('', ''), _natural(r)))
    money_ctx = {}
    from .access import perms_of
    if 'payments.view' in perms_of(request.user):
        # oy puli: kutilgan, nechtasi to'lagan, yig'ildi — guruh va ustoz bo'yicha (founder, 18.12: oylik berishdan oldin)
        from billing.group_money import group_money, teacher_money
        from billing.services import first_of_month
        from .attendance_journal import parse_month
        month = parse_month(g.get('oy'), today)
        money = group_money([r.pk for r in rows], month)
        for r in rows:
            r.money = money.get(r.pk)
        # ustozlar bo'yicha taqsimot — faqat o'quv markaz (foizli oylik); maktabda ustozlar qat'iy oylikda (founder, 18.12)
        teachers_rows = teacher_money([r.pk for r in rows if r.is_center], money)
        if q:
            low = q.lower()
            teachers_rows = [t for t in teachers_rows if low in f'{t["teacher"].first_name} {t["teacher"].last_name}'.lower()] or teachers_rows
        money_ctx = {'money': True, 'month': month, 'month_value': month.strftime('%Y-%m'), 'teachers_money': teachers_rows,
                     'sum_expected': sum(m['expected'] for m in money.values()), 'sum_collected': sum(m['collected'] for m in money.values()),
                     'sum_paid': sum(m['paid'] for m in money.values()), 'prev_month': (first_of_month(month) - timedelta(days=1)).strftime('%Y-%m'),
                     'next_month': (month.replace(day=28) + timedelta(days=7)).strftime('%Y-%m') if month < first_of_month(today) else ''}
    return render(request, 'panel/groups.html', {**money_ctx,
        'nav': 'groups', 'groups': rows, 'center': center, 'q': q, 'kun': kun, 'branch_id': branch_id,
        'branches': branches, 'multi_branch': len({r.branch_id for r in rows}) > 1 or len(branches) > 1,
        'total_students': sum(r.n for r in rows), 'filtered': bool(q or kun or branch_id)})


@panel_required('groups.change')
def group_edit(request, pk=None):
    group = get_object_or_404(scope_groups(Group.objects.all(), request.user), pk=pk) if pk else None
    before = group.name if group else ''
    before_price = group.monthly_price if group else None     # forma tekshirilganda obyekt o'zgaradi, shuning uchun eski nom oldindan olinadi
    before_branch = group.branch if group else None
    before_level = group.level if group else None
    before_room = group.room if group else None
    before_start = group.stage_started_on if group else None
    form = GroupForm(request.POST or None, instance=group, branch=before_branch or pick_branch(request.user), user=request.user)
    localize_form(form, request)
    if request.method == 'POST' and form.is_valid():
        saved = form.save(commit=False)
        saved.branch = form.cleaned_data.get('branch') or before_branch or pick_branch(request.user)
        if form.center and before_start and saved.level_id and saved.level_id != (before_level.pk if before_level else None) \
                and saved.stage_started_on == before_start:
            saved.stage_started_on = timezone.localdate()      # bosqich qo'lda almashtirildi — muddat yangidan
        moved = 0
        with transaction.atomic():
            saved.save()
            if group and before_branch and saved.branch_id != before_branch.pk:
                # guruh boshqa filialga o'tdi — asosiy guruhi shu bo'lgan o'quvchilar ham o'sha filialga
                moved = Student.objects.filter(group=saved).exclude(branch=saved.branch).update(branch=saved.branch)
        sched = None
        if form.center:            # o'quv markaz: ustoz va jadval naqshidan darslar
            from academics import center_schedule as cs
            changed_teacher = cs.assign_teacher(saved, form.cleaned_data.get('teacher'))
            sched = cs.sync_lessons(saved, old_room=before_room)
        if saved.monthly_price != before_price or (group and saved.level_id != (before_level.pk if before_level else None)):
            from billing.services import recalc_current_month
            recalc_current_month(group=saved)
        details = {}
        if group and before != saved.name:
            details['nom'] = audit.change(before, saved.name)
        if group and saved.level_id != (before_level.pk if before_level else None):
            details['bosqich'] = audit.change(before_level or '—', saved.level or '—')
        if group and before_branch and saved.branch_id != before_branch.pk:
            details['filial'] = audit.change(before_branch.name, saved.branch.name)
            details["o'quvchilar"] = moved
        if sched is not None:
            if changed_teacher:
                details['ustoz'] = audit.change(changed_teacher[0] or '—', changed_teacher[1] or '—')
            if sched['created'] or sched['retired']:
                details['jadval'] = f"{cs.schedule_label(saved) or 'olib tashlandi'} (yangi dars: {sched['created']}, chiqarildi: {sched['retired']})"
            if sched['no_teaching']:
                messages.warning(request, "Ustoz biriktirilmagan — darslar ustoz tanlangach yaratiladi.")
            for w in form.warnings:
                messages.warning(request, w)
        audit.log(request, "Sinfni o'zgartirdi" if group else "Sinf qo'shdi", saved, label=saved.name, target_type='group',
                  details=details)
        messages.success(request, f"Saqlandi. Guruh «{saved.branch.name}» filialiga o'tkazildi ({moved} o'quvchi bilan)."
                         if 'filial' in details else 'Saqlandi.')
        return redirect('panel:groups')
    return render(request, 'panel/group_form.html', {'nav': 'groups', 'form': form, 'group': group,
                                                     'title': group.name if group else localize("Yangi sinf", terms_of(request))})


@panel_required('groups.change')
def group_delete(request, pk):
    """O'quv markaz: noto'g'ri kiritilgan guruhni o'chirish (academics/group_delete.py). Avval nima o'chishini ko'rsatadi."""
    from academics import group_delete as gd
    group = get_object_or_404(scope_groups(Group.objects.select_related('branch__organization', 'level'), request.user), pk=pk)
    if not gd.can_delete(group):
        messages.error(request, "Faqat o'quv markaz guruhini o'chirish mumkin.")
        return redirect('panel:group_edit', pk=pk)
    if request.method == 'POST':
        if request.POST.get('confirm') != 'ha':
            messages.error(request, "O'chirish uchun «Ha, o'chirilsin» belgisini qo'ying.")
            return redirect('panel:group_delete', pk=pk)
        name, branch = group.name, group.branch.name
        res = gd.delete_group(group)
        audit.log(request, "Guruhni o'chirdi", None, label=name, target_type='group',
                  details={'filial': branch, "o'quvchilar": res['students'], 'kutishga': res['to_waiting'],
                           "o'chgan hisoblar": f"{res['charges']} ta, {res['charges_sum']:,} so'm".replace(',', ' ')})
        messages.success(request, f"«{name}» guruhi o'chirildi. {res['students']} o'quvchidan {res['to_waiting']} tasi "
                                  "«Kutayotganlar»ga o'tdi — ularni to'g'ri guruhga joylang.")
        return redirect('panel:groups')
    return render(request, 'panel/group_delete.html', {'nav': 'groups', 'group': group, 'p': gd.preview(group)})
