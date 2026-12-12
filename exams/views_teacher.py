"""Ustoz ilovasi: imtihon natijalarini kiritish (o'zi dars beradigan sinf va fanlar, muddat — dushanba 17:00)."""
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from academics.models import Group, Subject
from accounts.permissions import role_required
from panel import audit

from . import services
from .models import ExamDay, ExamSheet


@role_required('teacher')
def home(request):
    days = []
    for day in services.open_days_for(request.user):
        sheets = {(s.group_id, s.subject_id): s for s in ExamSheet.objects.filter(day=day).prefetch_related('results')}
        rows = []
        for g, sub in services.teacher_pairs(request.user, day):
            sh = sheets.get((g.pk, sub.pk))
            rows.append({'group': g, 'subject': sub, 'sheet': sh, 'n': len(sh.results.all()) if sh else 0,
                         'url': reverse('journal:exam_sheet', args=[day.pk, g.pk, sub.pk])})
        days.append({'day': day, 'rows': rows})
    return render(request, 'teacher/exam_home.html', {'days': days, 'back_url': reverse('journal:teacher_home')})


@role_required('teacher')
def sheet(request, day_id, gid, sid):
    day = get_object_or_404(ExamDay.objects.select_related('organization'), pk=day_id)
    group, subject = get_object_or_404(Group, pk=gid), get_object_or_404(Subject, pk=sid)
    if not services.can_enter(request.user, day, group, subject):
        raise Http404
    editable = services.is_open(day)
    students = services.students_of(group)
    current = ExamSheet.objects.filter(day=day, group=group, subject=subject).first()
    if request.method == 'POST':
        if not editable:
            messages.error(request, "Kiritish muddati tugagan yoki natijalar tasdiqlangan — o'zgartirish uchun zavuchga ayting")
            return redirect('journal:exam_sheet', day_id=day.pk, gid=gid, sid=sid)
        label = f'{group.name}, {subject.name}: {day.date:%d.%m.%Y}'
        if request.POST.get('action') == 'delete':
            if current:
                current.delete()
                audit.log(request, "Imtihon varag'ini o'chirdi (ustoz)", group, label=label, target_type='group')
            messages.success(request, "O'chirildi")
            return redirect('journal:exam_home')
        try:
            marks = services.read_marks(request.POST, students)
        except services.ExamError as e:
            messages.error(request, str(e))
            return render(request, 'teacher/exam_sheet.html', _ctx(day, group, subject, students, current, editable, request.POST))
        services.save_sheet(day, group, subject, marks, request.user)
        audit.log(request, 'Imtihon natijalarini kiritdi (ustoz)', group, label=label, target_type='group')
        left = len(students) - len(marks['rows'])
        messages.success(request, 'Saqlandi' + (f". {left} ta o'quvchi hali kiritilmagan" if left else ''))
        return redirect('journal:exam_home')
    return render(request, 'teacher/exam_sheet.html', _ctx(day, group, subject, students, current, editable))


def _ctx(day, group, subject, students, current, editable, post=None):
    saved = {r.student_id: r for r in current.results.all()} if current else {}
    rows = []
    for s in students:
        r = saved.get(s.pk)
        if post is not None:
            c, a = post.get(f'c_{s.pk}', ''), bool(post.get(f'a_{s.pk}'))
        else:
            c, a = ('' if r is None or r.correct is None else r.correct), bool(r and r.absent)
        rows.append({'s': s, 'name': f'{s.user.last_name} {s.user.first_name}'.strip(), 'c': c, 'a': a})
    questions = post.get('questions', '') if post is not None else (current.questions if current else '')
    return {'day': day, 'group': group, 'subject': subject, 'rows': rows, 'questions': questions, 'sheet': current,
            'editable': editable, 'back_url': reverse('journal:exam_home')}
