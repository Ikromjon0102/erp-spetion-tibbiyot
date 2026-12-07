"""Ustoz ilovasi: guruh bosqichini yakunlash — har o'quvchiga natija belgilanadi va rahbarga yuboriladi (academics/stages.py)."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from academics import stages
from academics.models import StageFinish
from accounts.permissions import role_required
from panel import audit

from . import roster

Status = StageFinish.Status


def can_open(group, finish):
    """Ustoz sahifani ochishi: muddat tugayotgan/o'tgan yoki yakunlash boshlangan (rahbar qaytargan) bo'lsa."""
    return bool(group.level_id) and (finish is not None or stages.state_of(group) in ('soon', 'over'))


def card(group):
    """«Guruhlarim» kartasidagi bosqich qatori."""
    if not group.level_id:
        return None
    finish, end = stages.open_finish(group), stages.ends_on(group)
    text = str(group.level)
    if end:
        text += f' · {stages.progress(group)} · {end:%d.%m.%Y} gacha'
    out = {'text': text, 'url': '', 'action': '', 'hot': False}
    if can_open(group, finish):
        sent = finish is not None and finish.status == Status.SENT
        out.update(url=reverse('journal:stage', args=[group.pk]), action='Yuborilgan' if sent else 'Yakunlash', hot=not sent)
    return out


@role_required('teacher')
def stage(request, gid):
    group = get_object_or_404(roster.teacher_groups(request.user).select_related('branch__organization', 'level__course'), pk=gid)
    finish = stages.open_finish(group)
    if not can_open(group, finish):
        messages.info(request, "Bu guruhda bosqichni yakunlash vaqti hali kelmagan")
        return redirect('journal:teacher_home')
    students = stages.students_of(group)
    sent = finish is not None and finish.status == Status.SENT
    if request.method == 'POST':
        if sent:
            messages.error(request, "Natijalar yuborilgan — o'zgartirish uchun rahbarga ayting")
            return redirect('journal:stage', gid=gid)
        try:
            marks = stages.read_marks(request.POST, students)
            for row in marks.values():               # qaysi guruhga o'tishini rahbar tanlaydi
                row.pop('target_id', None)
                row.pop('target_new', None)
            finish = stages.open_finish(group, create=True)
            stages.save_marks(finish, marks)
            if request.POST.get('action') == 'send':
                stages.send(finish, request.user)
                audit.log(request, 'Bosqich natijalarini yubordi (ustoz)', group, label=f'{group.name}: {group.level}', target_type='group')
                messages.success(request, "Yuborildi. Rahbar tasdiqlashini kuting.")
            else:
                messages.success(request, 'Saqlandi. Hammasini belgilab, rahbarga yuboring.')
        except stages.StageError as e:
            messages.error(request, str(e))
        return redirect('journal:stage', gid=gid)
    results = stages.results_map(finish)
    return render(request, 'teacher/stage.html', {
        'group': group, 'finish': finish, 'sent': sent, 'end': stages.ends_on(group), 'results': stages.Result.choices,
        'rows': [{'s': s, 'name': f'{s.user.last_name} {s.user.first_name}'.strip(), 'r': results.get(s.pk)} for s in students],
        'back_url': reverse('journal:teacher_home')})
