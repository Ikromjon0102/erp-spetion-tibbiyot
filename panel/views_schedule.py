import re
from collections import Counter

from django import forms
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from academics.models import Group, Lesson, Subject, Teaching
from accounts.models import User

from org.models import Organization
from org.scope import scope_groups, scope_teachers, scope_via_group

from . import audit
from .hubs import org_hub
from .access import panel_required, perms_of
from .terms import localize_form

DAYS = list(Lesson.Weekday.choices)
TIME = forms.TimeInput(attrs={'type': 'time'}, format='%H:%M')


def _natural(name):
    m = re.match(r'\s*(\d+)', name or '')
    return (int(m.group(1)) if m else 999, name or '')


def teachers_active(user):
    return scope_teachers(User.objects.filter(role=User.Role.TEACHER, is_active=True, is_demo=False), user).order_by('last_name', 'first_name')


class LessonForm(forms.Form):
    group = forms.ModelChoiceField(label='Sinf', queryset=Group.objects.all(), empty_label='— sinf —')
    subject = forms.ModelChoiceField(label='Fan', queryset=Subject.objects.all(), required=False, empty_label='— fan tanlang —')
    new_subject = forms.CharField(label='Yoki yangi fan nomi', max_length=100, required=False)
    teacher = forms.ModelChoiceField(label='Ustoz', queryset=User.objects.none(), required=False, empty_label='— ustozsiz —')
    weekday = forms.TypedChoiceField(label='Hafta kuni', choices=DAYS, coerce=int)
    period = forms.IntegerField(label='Dars soati', min_value=1, max_value=15)   # 9-, 10-soat ham bo'ladi (founder, 2026-11-30)
    start = forms.TimeField(label='Boshlanishi', widget=TIME)
    end = forms.TimeField(label='Tugashi', widget=TIME)
    room = forms.CharField(label='Xona', max_length=30, required=False)

    def __init__(self, *args, lesson=None, user=None, **kwargs):
        self.lesson = lesson
        super().__init__(*args, **kwargs)
        self.fields['group'].queryset = scope_groups(Group.objects.all(), user)
        from academics.models import Room
        from org.scope import branch_ids
        ids = branch_ids(user) if user is not None else []
        rooms_qs = Room.objects.filter(is_active=True).select_related('branch')
        if ids is not None:
            rooms_qs = rooms_qs.filter(branch_id__in=ids)
        current = lesson.room if lesson is not None else (self.initial.get('room') or '')
        names = sorted({r.name for r in rooms_qs})
        if names:
            from academics import rooms
            self.fields['room'] = rooms.choice_field(names, current)
        self.fields['teacher'].queryset = teachers_active(user)
        self.fields['teacher'].label_from_instance = lambda u: f'{u.last_name} {u.first_name}'.strip() or u.username

    def clean(self):
        d = super().clean()
        if self.errors:
            return d
        if not d.get('subject') and not (d.get('new_subject') or '').strip():
            self.add_error('subject', 'Fanni tanlang yoki yangi fan nomini yozing')
        if d['end'] <= d['start']:
            self.add_error('end', "Tugash vaqti boshlanishdan keyin bo'lsin")
            return d
        clash = Lesson.objects.filter(active=True, weekday=d['weekday'], start__lt=d['end'], end__gt=d['start'])
        if self.lesson is not None:
            clash = clash.exclude(pk=self.lesson.pk)
        same_group = clash.filter(teaching__group=d['group']).select_related('teaching__subject', 'teaching__teacher').first()
        if same_group:
            raise forms.ValidationError(f"Bu sinfda shu vaqtda dars bor: {same_group.teaching.subject} "
                                        f"({same_group.start:%H:%M}–{same_group.end:%H:%M})")
        room = (d.get('room') or '').strip()
        if room and d['group'].branch_id:
            from academics import rooms
            known = rooms.names_for(d['group'].branch_id)
            if known and room not in known and not (self.lesson is not None and self.lesson.room == room):
                self.add_error('room', f"«{room}» bu sinf filialining xonalari ro'yxatida yo'q")
                return d
            other = rooms.busy(d['group'].branch_id, d['weekday'], d['start'], d['end'], room,
                               exclude_lesson=self.lesson.pk if self.lesson is not None else None)
            if other:
                raise forms.ValidationError(f"{rooms.label(room)} shu vaqtda band: {other.teaching.group} "
                                            f"({other.start:%H:%M}–{other.end:%H:%M})")
        if d.get('teacher'):
            busy = clash.filter(teaching__teacher=d['teacher']).select_related('teaching__group', 'teaching__subject').first()
            if busy:
                raise forms.ValidationError(f"Ustozda shu vaqtda boshqa dars bor: {busy.teaching.group} — {busy.teaching.subject} "
                                            f"({busy.start:%H:%M}–{busy.end:%H:%M})")
        return d


def _period_times():
    """Har bir dars soati uchun eng ko'p uchraydigan vaqt (formani oldindan to'ldirish uchun)."""
    seen = {}
    for p, s, e in Lesson.objects.filter(active=True).values_list('period', 'start', 'end'):
        seen.setdefault(p, Counter())[(s.strftime('%H:%M'), e.strftime('%H:%M'))] += 1
    return {p: c.most_common(1)[0][0] for p, c in seen.items()}


@panel_required('schedule.view')
@org_hub('schedule')
def schedule(request):
    groups = sorted(scope_groups(Group.objects.select_related('branch__organization'), request.user), key=lambda g: _natural(g.name))
    teachers = list(teachers_active(request.user))
    sinf, ustoz = request.GET.get('sinf', ''), request.GET.get('ustoz', '')
    if not sinf and not ustoz and groups and all(g.branch_id and g.branch.organization.kind == Organization.Kind.CENTER for g in groups):
        return _center_schedule(request, groups, teachers)
    group = next((g for g in groups if str(g.pk) == sinf), None)
    teacher = next((t for t in teachers if str(t.pk) == ustoz), None) if not group else None
    if not group and not teacher and groups:
        group = groups[0]
    # Ustoz bir nechta tashkilotda ishlasa ham — faqat tanlangan ish maydonidagi darslari (markazda maktab darslari chiqmaydi)
    qs = scope_via_group(Lesson.objects.filter(active=True), request.user, 'teaching__group').select_related(
        'teaching__subject', 'teaching__group__branch__organization', 'teaching__teacher')
    qs = qs.filter(teaching__group=group) if group else qs.filter(teaching__teacher=teacher) if teacher else qs.none()
    lessons = list(qs.order_by('weekday', 'start', 'period'))
    kinds = {g.branch.organization.kind for g in groups if g.branch_id}
    center = kinds == {Organization.Kind.CENTER}
    # O'quv markazida «dars soati» yo'q: guruh darsi 1,5–2 soat, qatorlar — boshlanish vaqti bo'yicha
    by_time = center or any(l.teaching.group.branch_id and l.teaching.group.branch.organization.kind == Organization.Kind.CENTER
                            for l in lessons)
    cells, rows = {}, set()
    for les in lessons:
        key = les.start if by_time else les.period
        cells.setdefault((key, les.weekday), []).append(les)
        rows.add(key)
    if by_time:
        grid = [{'time': k, 'days': [cells.get((k, d), []) for d, _ in DAYS]} for k in sorted(rows)]
    else:
        times = _period_times()
        grid = [{'period': p, 'time': times.get(p), 'days': [cells.get((p, d), []) for d, _ in DAYS]} for p in sorted(rows)]
    return render(request, 'panel/schedule.html', {'nav': 'schedule', 'groups': groups, 'teachers': teachers, 'group': group, 'teacher': teacher,
                                                   'grid': grid, 'days': DAYS, 'total': len(lessons), 'by_time': by_time,
                                                   'unit': 'guruh' if center else 'sinf'})


def _center_schedule(request, groups, teachers):
    """O'quv markaz: xonalar × vaqt / ustozlar / ro'yxat (panel/center_timetable.py). Bitta guruh yoki ustozning haftalik
    jadvali (?sinf= / ?ustoz=) avvalgidek eski ko'rinishda."""
    from django.utils import timezone
    from . import center_timetable as ct
    now = timezone.localtime()
    branches = sorted({g.branch for g in groups}, key=lambda b: (b.order, b.name))
    branch = next((b for b in branches if str(b.pk) == request.GET.get('filial')), branches[0])
    kind = request.GET.get('kun') if request.GET.get('kun') in ct.KINDS else (ct.kind_of(now.weekday()) or 'toq')
    view = request.GET.get('kor') if request.GET.get('kor') in ct.VIEWS else 'xona'
    data = ct.build([g for g in groups if g.branch_id == branch.pk], kind, view, now)
    return render(request, 'panel/schedule_center.html', {
        'nav': 'schedule', 'branches': branches, 'branch': branch, 'kind': kind, 'view': view, 'kinds': ct.KIND_LABEL,
        'today_name': ct.DAY_NAMES[now.weekday()], 'today_kind': ct.kind_of(now.weekday()),
        'explicit_view': 'kor' in request.GET, 'first_group': groups[0], **data})


def _teaching_for(d):
    subject = d['subject'] or Subject.objects.get_or_create(name=d['new_subject'].strip())[0]
    teaching, _ = Teaching.objects.get_or_create(teacher=d.get('teacher') or None, subject=subject, group=d['group'])
    return teaching


@panel_required('schedule.change')
def lesson_edit(request, pk=None):
    lesson = get_object_or_404(scope_via_group(Lesson.objects.select_related('teaching__subject', 'teaching__group', 'teaching__teacher'), request.user, 'teaching__group'), pk=pk, active=True) if pk else None
    initial = {}
    if lesson:
        t = lesson.teaching
        initial = {'group': t.group, 'subject': t.subject, 'teacher': t.teacher, 'weekday': lesson.weekday, 'period': lesson.period,
                   'start': lesson.start, 'end': lesson.end, 'room': lesson.room}
    else:
        for key, field in (('sinf', 'group'), ('ustoz', 'teacher'), ('kun', 'weekday'), ('soat', 'period')):
            if request.GET.get(key):
                initial[field] = request.GET[key]
        times = _period_times().get(int(initial['period'])) if str(initial.get('period', '')).isdigit() else None
        if times:
            initial['start'], initial['end'] = times
    form = LessonForm(request.POST or None, initial=initial, lesson=lesson, user=request.user)
    localize_form(form, request)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        teaching = _teaching_for(d)
        values = {'teaching': teaching, 'weekday': d['weekday'], 'period': d['period'], 'start': d['start'], 'end': d['end'], 'room': d['room']}
        if lesson:
            before = f'{lesson.teaching.subject} · {lesson.get_weekday_display()} {lesson.period}-soat {lesson.start:%H:%M}'
            for k, v in values.items():
                setattr(lesson, k, v)
            lesson.save()
            audit.log(request, "Darsni o'zgartirdi", lesson, label=f'{teaching.group} — {teaching.subject}', details={'eski': before}, target_type='lesson')
        else:
            lesson = Lesson.objects.create(**values)
            audit.log(request, "Dars qo'shdi", lesson, label=f'{teaching.group} — {teaching.subject}', target_type='lesson')
        messages.success(request, 'Saqlandi')
        return redirect(f"{redirect('panel:schedule').url}?sinf={teaching.group_id}")
    return render(request, 'panel/lesson_form.html', {'nav': 'schedule', 'form': form, 'lesson': lesson, 'period_times': _period_times(),
                                                      'title': 'Darsni tahrirlash' if lesson else "Dars qo'shish"})


@require_POST
@panel_required('schedule.change')
def lesson_delete(request, pk):
    lesson = get_object_or_404(scope_via_group(Lesson.objects.select_related('teaching__subject', 'teaching__group'), request.user, 'teaching__group'), pk=pk, active=True)
    group_id = lesson.teaching.group_id
    for k, v in Lesson.retire_fields().items():   # davomat va baholar tarixi saqlanishi uchun o'chirilmaydi, faqat jadvaldan chiqariladi
        setattr(lesson, k, v)
    lesson.save(update_fields=['active', 'valid_to'])
    audit.log(request, "Darsni jadvaldan olib tashladi", lesson, label=f'{lesson.teaching.group} — {lesson.teaching.subject}', target_type='lesson')
    messages.success(request, "Dars jadvaldan olib tashlandi (davomat va baho tarixi saqlanadi)")
    return redirect(f"{redirect('panel:schedule').url}?sinf={group_id}")


@panel_required('schedule.view')
def rooms(request):
    """Filial xonalari ro'yxati: qo'shish, nomini o'zgartirish (guruh va darslarda ham yangilanadi), o'chirish / faolsizlantirish."""
    from academics.models import Room
    from academics import rooms as rm
    from org.scope import branches_for
    branches = list(branches_for(request.user).select_related('organization').order_by('organization__name', 'order', 'name'))
    can_change = 'schedule.change' in perms_of(request.user)
    if request.method == 'POST':
        if not can_change:
            messages.error(request, "Xonalarni o'zgartirishga ruxsat yo'q")
            return redirect('panel:rooms')
        action = request.POST.get('action')
        branch = next((b for b in branches if str(b.pk) == request.POST.get('branch')), None)
        room = Room.objects.filter(pk=request.POST.get('room') or 0, branch__in=branches).select_related('branch').first()
        name = rm.normalize(request.POST.get('name', ''))[:30]
        if action == 'add' and branch and name:
            obj, created = Room.objects.get_or_create(branch=branch, name=name)
            if not created and not obj.is_active:
                obj.is_active = True
                obj.save(update_fields=['is_active'])
            audit.log(request, "Xona qo'shdi", obj, label=f'{branch.name}: {rm.label(name)}', target_type='room')
            messages.success(request, f"{branch.name}: {rm.label(name)} qo'shildi")
        elif action == 'rename' and room and name and name != room.name:
            if Room.objects.filter(branch=room.branch, name=name).exists():
                messages.error(request, f"{room.branch.name} filialida «{rm.label(name)}» allaqachon bor")
            else:
                old = room.name
                with transaction.atomic():
                    Group.objects.filter(branch=room.branch, room=old).update(room=name)
                    Lesson.objects.filter(teaching__group__branch=room.branch, room=old).update(room=name)
                    room.name = name
                    room.save(update_fields=['name'])
                audit.log(request, "Xona nomini o'zgartirdi", room, label=f'{room.branch.name}: {rm.label(name)}',
                          details={'nom': audit.change(rm.label(old), rm.label(name))}, target_type='room')
                messages.success(request, f"Saqlandi: {rm.label(old)} → {rm.label(name)} (guruh va darslarda ham)")
        elif action == 'delete' and room:
            used = Lesson.objects.filter(active=True, teaching__group__branch=room.branch, room=room.name).exists() or \
                Group.objects.filter(branch=room.branch, room=room.name).exists()
            if used:
                room.is_active = False
                room.save(update_fields=['is_active'])
                messages.info(request, f"{room}: darslarda ishlatilgan — ro'yxatdan yashirildi (darslardagi yozuv qoldi)")
            else:
                room.delete()
                messages.success(request, f"{rm.label(room.name)} o'chirildi")
            audit.log(request, "Xonani olib tashladi", None, label=f'{room.branch.name}: {rm.label(room.name)}', target_type='room')
        return redirect(reverse('panel:rooms') + (f'#b{branch.pk if branch else room.branch_id if room else ""}'))
    usage = {}
    for bid, name in Lesson.objects.filter(active=True, teaching__group__branch__in=branches).exclude(room='') \
            .values_list('teaching__group__branch_id', 'room'):
        usage[(bid, name)] = usage.get((bid, name), 0) + 1
    data = []
    for b in branches:
        items = sorted(Room.objects.filter(branch=b, is_active=True), key=lambda r: rm._sort_key(r.name))
        data.append({'branch': b, 'rooms': [{'r': r, 'n': usage.get((b.pk, r.name), 0)} for r in items]})
    return render(request, 'panel/rooms.html', {'nav': 'rooms', 'data': data, 'can_change': can_change,
                                                'multi_org': len({b.organization_id for b in branches}) > 1})
