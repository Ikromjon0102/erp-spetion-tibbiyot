"""Ustoz ilovasi: «O'quvchilarim» — o'quv markaz ustozi o'z guruhlari ro'yxatini o'zi shakllantiradi (vaqtinchalik, `roster.py`)."""
from django import forms
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from academics.enrollment import members
from accounts.models import Student
from accounts.permissions import role_required
from panel import audit

from . import roster

REASON = "Ustoz guruhdan chiqardi (ro'yxat shakllantirish)"


def _guard(request):
    if not roster.roster_open():
        raise Http404


def _group(request, gid):
    _guard(request)
    return get_object_or_404(roster.teacher_groups(request.user), pk=gid)


def _student(group, sid):
    student = get_object_or_404(members(group).select_related('user', 'group'), pk=sid)
    return student


class StudentForm(forms.Form):
    last_name = forms.CharField(label='Familiya', max_length=150)
    first_name = forms.CharField(label='Ism', max_length=150)
    phone = forms.CharField(label='Ota-ona telefoni', max_length=40, required=False,
                            widget=forms.TextInput(attrs={'inputmode': 'tel', 'placeholder': '90 123 45 67'}))
    phone2 = forms.CharField(label='Ikkinchi telefon (ixtiyoriy)', max_length=40, required=False,
                             widget=forms.TextInput(attrs={'inputmode': 'tel'}))
    birth_date = forms.DateField(label="Tug'ilgan sana (ixtiyoriy)", required=False, widget=forms.DateInput(attrs={'type': 'date'}))

    def clean_last_name(self):
        from accounts.student_import import clean_text
        return clean_text(self.cleaned_data['last_name']).title()

    def clean_first_name(self):
        from accounts.student_import import clean_text
        return clean_text(self.cleaned_data['first_name']).title()

    def _phone(self, key):
        value = roster.clean_phone(self.cleaned_data.get(key))
        if value is None:
            raise forms.ValidationError("Telefon raqam noto'g'ri: 9 ta raqam (90 123 45 67) yoki +998 bilan")
        return value

    def clean_phone(self):
        return self._phone('phone')

    def clean_phone2(self):
        return self._phone('phone2')

    def phones(self):
        d = self.cleaned_data
        return [p for p in (d.get('phone'), d.get('phone2')) if p]


def _row(s, group):
    phones = [p.phone or p.phone_digits for p in s.parents.all() if p.phone_digits]
    return {'s': s, 'name': f'{s.user.last_name} {s.user.first_name}'.strip(), 'phones': phones,
            'extra': s.group_id != group.pk}


@role_required('teacher')
def home(request):
    _guard(request)
    groups = list(roster.teacher_groups(request.user))
    if len(groups) == 1:
        return redirect('journal:roster_group', gid=groups[0].pk)
    for g in groups:
        g.n = members(g).filter(user__is_active=True).count()
    return render(request, 'teacher/roster.html', {'groups': groups, 'until': roster.roster_until(),
                                                   'back_url': reverse('journal:teacher_home')})


@role_required('teacher')
def group_view(request, gid):
    group = _group(request, gid)
    students = members(group).filter(user__is_active=True).select_related('user').prefetch_related('parents') \
        .order_by('user__last_name', 'user__first_name')
    many = roster.teacher_groups(request.user).count() > 1
    return render(request, 'teacher/roster_group.html', {
        'group': group, 'rows': [_row(s, group) for s in students], 'until': roster.roster_until(),
        'back_url': reverse('journal:roster') if many else reverse('journal:teacher_home')})


@role_required('teacher')
def add(request, gid):
    group = _group(request, gid)
    form = StudentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        student, state = roster.add_student(group, d['last_name'], d['first_name'], form.phones(), d['birth_date'])
        name = student.user.get_full_name()
        if state == 'already':
            messages.info(request, f"{name} bu guruhda allaqachon bor")
        else:
            verb = "O'quvchi qo'shdi (ustoz)" if state == 'new' else "Qo'shimcha guruhga yozdi (ustoz)"
            audit.log(request, verb, student, label=f'{name} → {group.name}', target_type='student',
                      details={'telefon': ', '.join(form.phones()) or '—'})
            messages.success(request, f"{name} qo'shildi" if state == 'new'
                             else f"{name} boshqa guruhda ham o'qiydi — shu guruhga ham yozildi (yangi o'quvchi ochilmadi)")
        if 'again' in request.POST:
            return redirect('journal:roster_add', gid=group.pk)
        return redirect('journal:roster_group', gid=group.pk)
    return render(request, 'teacher/roster_form.html', {'group': group, 'form': form, 'title': "Yangi o'quvchi",
                                                        'back_url': reverse('journal:roster_group', args=[group.pk])})


@role_required('teacher')
def edit(request, gid, sid):
    group = _group(request, gid)
    student = _student(group, sid)
    phones = [p.phone or p.phone_digits for p in student.parents.all() if p.phone_digits]
    initial = {'last_name': student.user.last_name, 'first_name': student.user.first_name, 'birth_date': student.birth_date,
               'phone': phones[0] if phones else '', 'phone2': phones[1] if len(phones) > 1 else ''}
    form = StudentForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        before = {'Familiya': student.user.last_name, 'Ism': student.user.first_name,
                  "Tug'ilgan sana": student.birth_date, 'Telefon': ', '.join(phones)}
        student.user.last_name, student.user.first_name = d['last_name'], d['first_name']
        student.user.save(update_fields=['last_name', 'first_name'])
        student.birth_date = d['birth_date']
        student.save(update_fields=['birth_date'])
        roster.set_parents(student, form.phones())
        after = {'Familiya': d['last_name'], 'Ism': d['first_name'], "Tug'ilgan sana": d['birth_date'],
                 'Telefon': ', '.join(form.phones())}
        diff = {k: audit.change(before[k] or '—', after[k] or '—') for k in before if str(before[k] or '') != str(after[k] or '')}
        if diff:
            audit.log(request, "O'quvchini o'zgartirdi (ustoz)", student, label=student.user.get_full_name(), details=diff,
                      target_type='student')
        messages.success(request, 'Saqlandi')
        return redirect('journal:roster_group', gid=group.pk)
    targets = [g for g in roster.org_groups(group) if g.pk != group.pk]
    return render(request, 'teacher/roster_form.html', {
        'group': group, 'form': form, 'student': student, 'title': student.user.get_full_name(), 'targets': targets,
        'others': [g for g, _ in roster.memberships(student) if g.pk != group.pk],
        'back_url': reverse('journal:roster_group', args=[group.pk])})


@require_POST
@role_required('teacher')
def remove(request, gid, sid):
    group = _group(request, gid)
    student = _student(group, sid)
    name = student.user.get_full_name()
    state = roster.remove_from_group(student, group, REASON)
    audit.log(request, "O'quvchini guruhdan chiqardi (ustoz)", student, label=f'{name} ← {group.name}', target_type='student',
              details={'natija': "boshqa guruhi yo'q — kutayotganlarga o'tdi" if state == 'waiting' else 'boshqa guruh(lar)i qoldi'})
    messages.success(request, f"{name} guruhdan chiqarildi" + (" — «Kutayotganlar» ro'yxatiga o'tdi, rahbar yangi guruhga joylaydi" if state == 'waiting' else ''))
    return redirect('journal:roster_group', gid=group.pk)


@require_POST
@role_required('teacher')
def move(request, gid, sid):
    group = _group(request, gid)
    student = _student(group, sid)
    target = roster.org_groups(group).filter(pk=request.POST.get('to') or 0).exclude(pk=group.pk).first()
    if target is None:
        messages.error(request, 'Guruh tanlanmadi')
        return redirect('journal:roster_edit', gid=group.pk, sid=student.pk)
    name = student.user.get_full_name()
    roster.move(student, group, target, REASON)
    audit.log(request, "O'quvchini boshqa guruhga o'tkazdi (ustoz)", student, label=f'{name}: {group.name} → {target.name}',
              target_type='student')
    messages.success(request, f"{name} → {target.name}")
    return redirect('journal:roster_group', gid=group.pk)
