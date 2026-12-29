import os
import re
import tempfile
from collections import Counter, defaultdict
from datetime import timedelta

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from access.models import AccessEvent
from access.sync import sync_in_background
from access.services import day_summaries, is_break_time, scans_on
from academics.models import Group
from accounts.models import Student, User
from accounts.passwords import initial_password
from accounts.phone import to_digits
from accounts.student_import import _unique_username, group_name_from_filename, import_students
from journal.models import Attendance

from . import audit
from .models import StaffProfile
from .hubs import org_hub
from .access import panel_required, perms_of
from .forms import ImportForm, ParentForm, StudentForm
from org.holidays import off_orgs
from org.scope import branches_for, pick_branch, scope_groups, scope_students

from .views_core import real_students
from .views_devices import apply_photo, photo_ok as _photo_ok
from .terms import localize, localize_form, terms_of
from . import student_lists

PAGE_SIZE = 25


def _back(student):
    return redirect(reverse('panel:student', args=[student.pk]) + '#parents')


def _filtered(request, granted):
    holat = request.GET.get('holat', '')
    today = timezone.localdate()
    if holat in ('chiqqan', 'bitirgan', 'ketgan') and 'students.change' in granted:      # chiqqanlar (arxiv); bitirganlar, shu oy ketganlar — bir qismi
        qs = (scope_students(Student.objects.exclude(user__username__startswith='sinov_').filter(user__is_active=False, left_at__isnull=False),
                             request.user).select_related('user', 'group'))
        if holat == 'bitirgan':
            qs = qs.filter(left_reason=Student.GRADUATED)
        elif holat == 'ketgan':
            qs = student_lists.left_this_month(qs, today)
    else:
        qs = real_students(request.user).select_related('user', 'group')
    qs = qs.prefetch_related('parents').order_by('user__last_name', 'user__first_name')
    q = request.GET.get('q', '').strip()
    if q:
        name = Q()
        for token in q.split():
            name &= Q(user__first_name__icontains=token) | Q(user__last_name__icontains=token)
        cond = name | Q(access_id__icontains=q)
        digits = re.sub(r'\D', '', q)
        if len(digits) >= 4 and 'sensitive.phones' in granted:   # telefon bo'yicha qidirish faqat ruxsati borlarga
            cond |= Q(parents__phone_digits__contains=digits)
        qs = qs.filter(cond).distinct()
    group = request.GET.get('sinf', '')
    if group.isdigit():
        from academics.enrollment import member_q
        qs = qs.filter(member_q([int(group)])).distinct()
    if holat in student_lists.FILTERS and student_lists.FILTERS[holat][1] in granted:      # bosh sahifa kartalari (markaz)
        qs = student_lists.FILTERS[holat][0](qs, today)
    elif holat == 'kelmagan' and 'monitoring.view' in granted:
        qs = qs.exclude(pk__in=scans_on(today).values('student_id')).exclude(branch__organization__in=off_orgs(today))      # bayramda «kelmagan» emas
    elif holat == 'qarz' and 'payments.view' in granted:
        from .views_finance import debtor_ids
        qs = qs.filter(pk__in=debtor_ids(request.user))
    rasm = request.GET.get('rasm', '')
    if rasm:                                        # yuz rasmi / terminal holati (access/face_status.py)
        from access.face_status import filter_users
        from accounts.models import User
        qs = qs.filter(user__in=filter_users(User.objects.filter(student__in=qs), rasm))
    return qs


def _rasm_options():
    from access.face_status import RASM_OPTIONS
    return RASM_OPTIONS


def _presence_state(p, today, wait_label, org=None, off=()):
    """Bugungi holat: (nuqta klassi, matn). Yakshanba yoki bayramda (`off` — dam oladigan tashkilotlar) kelmagan o'quvchi
    "kelmagan" emas — dam olish kuni."""
    if p and p['in'] and not p['out']:
        return 'in', {'center': 'Markazda', 'kindergarten': "Bog'chada"}.get(getattr(org, 'kind', ''), 'Maktabda')
    if p and p['out']:
        from access.models import leave_from
        if p['out'].time() >= leave_from(org):
            return 'out', 'Ketdi'
        # chiqish vaqtidan oldin chiqqan: hozir hali vaqt bo'lmasa — tanaffus; vaqt o'tib qaytmagan — erta ketgan bo'lishi mumkin
        return 'out', f"Tashqarida · {p['out']:%H:%M}" if is_break_time(org=org) else f"Erta chiqqan? · {p['out']:%H:%M}"
    if today.weekday() > 5 or (org is not None and org.pk in off):
        return 'off', 'Dam olish kuni'
    return 'wait', wait_label


def _presence_map(student_ids, today):
    state = {}
    for e in AccessEvent.objects.filter(student_id__in=student_ids, occurred_at__date=today).order_by('occurred_at'):
        s = state.setdefault(e.student_id, {'in': None, 'out': None})
        from access.models import effective_direction
        s['in'] = s['in'] or timezone.localtime(e.occurred_at)                              # birinchi skan — keldi
        if effective_direction(e.direction, timezone.localtime(e.occurred_at)) == 'in':   # ertalabki chiqish skani — kelish
            s['out'] = None     # oxirgi skan kirish bo'lsa — maktabda
        else:
            s['out'] = timezone.localtime(e.occurred_at)
    return state


@panel_required('students.view')
@org_hub('students')
def students(request):
    granted = perms_of(request.user)
    page = Paginator(_filtered(request, granted).select_related('branch__organization'), PAGE_SIZE).get_page(request.GET.get('page'))
    ids = [s.pk for s in page]
    today = timezone.localdate()
    presence = _presence_map(ids, today) if 'monitoring.view' in granted else None
    debts = last_paid = None
    if 'payments.view' in granted:
        from billing.services import summaries_for
        debts = {pk: x['debt'] for pk, x in summaries_for(request.user, ids).items()}
        last_paid = student_lists.last_payments(ids)
    streaks = student_lists.absence_streaks(ids, today)
    rows, off = [], off_orgs(today)
    for s in page:
        parents = list(s.parents.all())
        p = presence.get(s.pk) if presence is not None else None
        state = None
        if presence is not None:
            state = _presence_state(p, today, 'Kelmagan', s.branch.organization if s.branch_id else None, off)
        rows.append({'s': s, 'parent': parents[0] if parents else None, 'extra_parents': max(len(parents) - 1, 0),
                     'state': state, 'debt': (debts or {}).get(s.pk, 0) if debts is not None else None,
                     'streak': streaks.get(s.pk, 0), 'last_paid': (last_paid or {}).get(s.pk)})
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'panel/students.html', {
        'nav': 'students', 'page': page, 'rows': rows, 'groups': scope_groups(Group.objects.all(), request.user), 'q': request.GET.get('q', ''),
        'sinf': request.GET.get('sinf', ''), 'holat': request.GET.get('holat', ''), 'qs': params.urlencode(),
        'rasm': request.GET.get('rasm', ''), 'rasm_options': _rasm_options(),
        'can_sms': 'sms.send' in granted,      # belgilab SMS yuborish (22.12)
        'show_phone': 'sensitive.phones' in granted, 'can_change': 'students.change' in granted, 'show_state': presence is not None, 'show_debt': debts is not None,
        'has_center': branches_for(request.user).filter(organization__kind='center').exists(),     # «Kursni bitirganlar» — faqat markazda
        'new_days': student_lists.NEW_DAYS,
        **_tg_guide(request.GET.get('holat') == 'telegramsiz', request.user),
    })


def _tg_guide(show, user):
    if not show:
        return {}
    from org.scope import orgs_for
    from tgbot.services import bot_url, parent_guide
    school = 'school' in set(orgs_for(user).values_list('kind', flat=True))
    return {'tg_guide': parent_guide(school), 'tg_url': bot_url()}


@panel_required('students.view')
def students_xlsx(request):
    """Ro'yxatni Excel (.xlsx) qilib yuklash — sahifadagi joriy filtrlar bilan (qidiruv, sinf, holat, rasm)."""
    from io import BytesIO

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    granted = perms_of(request.user)
    phones = 'sensitive.phones' in granted
    wb = Workbook()
    ws = wb.active
    ws.title = "O'quvchilar"
    ws.append(['№', 'Familiya', 'Ism', 'Sinf', 'Filial', 'Face ID'] + (['Ota-ona', 'Telefon'] if phones else []))
    for i, s in enumerate(_filtered(request, granted).select_related('branch'), 1):
        row = [i, s.user.last_name, s.user.first_name, s.group.name if s.group else '', s.branch.name if s.branch_id else '', s.access_id or '']
        if phones:
            p = next(iter(s.parents.all()), None)
            row += [p.get_full_name() if p else '', p.phone if p else '']
        ws.append(row)
    for cell in ws[1]:
        cell.font, cell.fill = Font(bold=True), PatternFill('solid', fgColor='E8ECF2')
        cell.alignment = Alignment(horizontal='center', vertical='center')
    for col in range(1, ws.max_column + 1):
        letter = get_column_letter(col)
        width = max((len(str(c.value or '')) for c in ws[letter]), default=8)
        ws.column_dimensions[letter].width = min(max(width + 2, 5), 45)
    ws.freeze_panes = 'A2'
    buf = BytesIO()
    wb.save(buf)
    response = HttpResponse(buf.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="oquvchilar-{timezone.localdate():%Y-%m-%d}.xlsx"'
    audit.log(request, "Ro'yxatni yuklab oldi", label="O'quvchilar (Excel)", target_type='student')
    return response


@panel_required('students.view')
def student_detail(request, pk):
    granted = perms_of(request.user)
    student = get_object_or_404(scope_students(Student.objects.select_related('user', 'group').prefetch_related('parents'), request.user), pk=pk)
    today = timezone.localdate()
    ctx = {'nav': 'students', 's': student, 'granted': granted, 'parents': list(student.parents.all()),
           'show_phone': 'sensitive.phones' in granted, 'can_change': 'students.change' in granted}

    since = today - timedelta(days=29)
    att = list(student.attendance.filter(date__gte=since).select_related('lesson__teaching__subject').order_by('-date', 'lesson__period'))
    counts = Counter(a.status for a in att)
    total = len(att)
    ctx['att'] = {'total': total, 'present': counts['present'], 'absent': counts['absent'], 'late': counts['late'],
                  'excused': counts['excused'], 'rate': round(100 * (total - counts['absent']) / total) if total else None,
                  'issues': [a for a in att if a.status != 'present'][:30]}
    if 'monitoring.view' in granted:
        ctx['access_days'] = day_summaries(student, days=14)
        p = _presence_map([student.pk], today).get(student.pk)
        ctx['presence'] = _presence_state(p, today, 'Bugun kelmagan', student.branch.organization if student.branch_id else None, off_orgs(today))
    if 'sensitive.grades' in granted:
        by = defaultdict(list)
        for g in student.grades.select_related('teaching__subject').order_by('-date', '-id')[:200]:
            by[g.teaching.subject.name].append(g)
        ctx['grades'] = [{'subject': n, 'avg': round(sum(g.score for g in gs) / len(gs), 1), 'count': len(gs),
                          'last': [g.score for g in gs[:10]]} for n, gs in sorted(by.items())]
    if 'payments.view' in granted:
        from billing.models import Discount, Payment
        from billing.services import account
        ctx['bill'] = account(student)
        from .views_finance import can_change_method
        for p in ctx['bill']['payments']:
            p.method_editable = can_change_method(granted, p, today)
        ctx['pay_methods'] = Payment.Method.choices
        ctx['payments'] = ctx['bill']['rows']
        ctx['debt'] = ctx['bill']['debt']
        from billing.services import MANUAL_PREFIXES
        ctx['cancelled_charges'] = [c for c in student.charges.filter(cancelled=True).select_related('group').order_by('month', 'group_id')
                                    if c.cancel_reason.startswith(MANUAL_PREFIXES)]
        # faqat o'quvchi tashkilotining chegirmalari va umumiylari (boshqa tashkilotniki tanlansa «Chegirmani tanlang» xatosi chiqardi, 18.12)
        from billing.services import org_of
        ctx['all_discounts'] = Discount.objects.filter(Q(organization__isnull=True) | Q(organization=org_of(student)), is_active=True)
    # qo'shimcha guruhlar (o'quv markaz: bir o'quvchi bir nechta kursda)
    from academics.models import Enrollment
    ctx['enrollments'] = list(Enrollment.objects.filter(student=student).select_related('group').order_by('left_on', 'group__name'))
    can_enroll = Enrollment.allowed_for(student)
    if not can_enroll:          # maktab: bo'lim yo'q; eskidan ochiq qolgani bo'lsa — faqat chiqarish uchun ko'rinadi
        ctx['enrollments'] = [e for e in ctx['enrollments'] if e.left_on is None]
    ctx['open_other'] = next((e.group for e in ctx['enrollments'] if e.left_on is None and e.group_id != student.group_id), None)
    from billing.models import Freeze
    from org.models import Organization
    ctx['freezes'] = list(student.freezes.all())
    ctx['can_freeze'] = ctx['can_change'] and Freeze.allowed_for(student)
    ctx['freeze_max'] = Freeze.MAX_DAYS
    if ctx['can_change'] and can_enroll:
        taken = {e.group_id for e in ctx['enrollments'] if e.left_on is None} | {student.group_id}
        ctx['enroll_choices'] = [g for g in Group.objects.filter(branch_id=student.branch_id).order_by('name') if g.pk not in taken]
    kind = student.branch.organization.kind if student.branch_id else Organization.Kind.SCHOOL
    ctx['leave_label'] = {Organization.Kind.CENTER: 'Markazdan chiqarish', Organization.Kind.KINDERGARTEN: "Bog'chadan chiqarish"}.get(kind, 'Maktabdan chiqarish')
    ctx['waiting'] = kind == Organization.Kind.CENTER and not student.has_left and student.group_id is None and         not any(e.left_on is None for e in ctx['enrollments'])
    if student.has_left and ctx['can_change']:       # qaytarishda sinf/guruh tanlanadi (standart — oxirgisi)
        org_id = student.branch.organization_id if student.branch_id else None
        ctx['restore_groups'] = sorted(scope_groups(Group.objects.filter(branch__organization_id=org_id).select_related('branch'), request.user),
                                       key=lambda g: (g.branch.name if g.branch_id else '', g.name))
    return render(request, 'panel/student_detail.html', ctx)


@require_POST
@panel_required('students.change')
def enrollment_add(request, pk):
    """O'quvchini qo'shimcha guruhga yozish (asosiy guruhi o'zgarmaydi). Oylik hisob shu guruh narxi bo'yicha alohida yoziladi."""
    from academics.models import Enrollment
    student = get_object_or_404(scope_students(Student.objects.select_related('user'), request.user), pk=pk)
    if not Enrollment.allowed_for(student):
        messages.error(request, "Maktabda qo'shimcha guruh yo'q. Sinfni «Tahrirlash»da almashtiring")
        return redirect('panel:student', pk=pk)
    group = Group.objects.filter(pk=request.POST.get('group') or 0, branch_id=student.branch_id).first()
    if group is None or group.pk == student.group_id:
        messages.error(request, 'Guruh tanlanmadi')
        return redirect('panel:student', pk=pk)
    joined = parse_date_or_today(request.POST.get('joined_on'))
    from billing.services import rebuild_charges
    if student.group_id is None:          # asosiy guruhi yo'q — shu guruh asosiy bo'ladi (alohida «qo'shimcha» hisob ochilmaydi)
        student.group = group
        student.save(update_fields=['group'])
        rebuild_charges(student)
        audit.log(request, "O'quvchini guruhga yozdi", student.user, label=f'{student.user.get_full_name()} → {group.name}', target_type='student')
        messages.success(request, f"{group.name} — asosiy guruh qilib belgilandi")
        return redirect('panel:student', pk=pk)
    e, created = Enrollment.objects.get_or_create(student=student, group=group, defaults={'joined_on': joined})
    if not created and e.left_on:
        e.left_on, e.joined_on = None, joined
        e.save(update_fields=['left_on', 'joined_on'])
    rebuild_charges(student)
    audit.log(request, "Qo'shimcha guruhga yozdi", student.user, label=f'{student.user.get_full_name()} → {group.name}', target_type='student')
    messages.success(request, f"{group.name} guruhiga qo'shildi")
    return redirect('panel:student', pk=pk)


@require_POST
@panel_required('students.change')
def enrollment_leave(request, pk, eid):
    """Qo'shimcha guruhdan chiqarish: shu oydan keyin hisob yozilmaydi, tarix (davomat, to'lov) saqlanadi."""
    from academics.models import Enrollment
    student = get_object_or_404(scope_students(Student.objects.select_related('user'), request.user), pk=pk)
    e = get_object_or_404(Enrollment.objects.select_related('group'), pk=eid, student=student)
    if e.left_on is None:
        e.left_on = timezone.localdate()
        e.save(update_fields=['left_on'])
        from billing.services import first_of_month
        student.charges.filter(group=e.group, month__gt=first_of_month(e.left_on), cancelled=False) \
            .update(cancelled=True, cancel_reason="Guruhdan chiqdi")
        from billing.services import rebuild_charges
        rebuild_charges(student, create=False)     # markaz: daraja aniqlanguncha qo'yilgan, darsga kelmagan guruh — shu oy hisobi yo'q
        audit.log(request, "Qo'shimcha guruhdan chiqardi", student.user, label=f'{student.user.get_full_name()} ← {e.group.name}', target_type='student')
        messages.success(request, f"{e.group.name} guruhidan chiqarildi")
    return redirect('panel:student', pk=pk)


@require_POST
@panel_required('students.change')
def freeze_add(request, pk):
    """O'qishni muzlatish (o'quv markaz va maktablar): shu kunlar oylik hisobdan chiqariladi, eng uzog'i 14 kun."""
    from django.utils.dateparse import parse_date
    from billing.models import Freeze
    from billing.services import rebuild_charges
    student = get_object_or_404(scope_students(Student.objects.select_related('user', 'branch__organization'), request.user), pk=pk)
    if not Freeze.allowed_for(student):
        messages.error(request, "Muzlatish faqat o'quv markaz va maktablarda")
        return redirect('panel:student', pk=pk)
    try:
        start, end = parse_date(request.POST.get('start') or ''), parse_date(request.POST.get('end') or '')
    except ValueError:
        start = end = None
    error = ''
    if not start or not end:
        error = "Boshlanish va tugash sanasini kiriting"
    elif end < start:
        error = "Tugash sanasi boshlanishidan oldin bo'lishi mumkin emas"
    elif (end - start).days + 1 > Freeze.MAX_DAYS:
        error = f"Muzlatish eng uzog'i {Freeze.MAX_DAYS} kun"
    elif student.freezes.filter(start__lte=end, end__gte=start).exists():
        error = "Bu kunlar boshqa muzlatish bilan ustma-ust tushyapti"
    if error:
        messages.error(request, error)
        return redirect('panel:student', pk=pk)
    with transaction.atomic():
        f = Freeze.objects.create(student=student, start=start, end=end, note=(request.POST.get('note') or '').strip()[:200],
                                  created_by=request.user)
        rebuild_charges(student)
    audit.log(request, "O'qishni muzlatdi", student, label=f'{student.user.get_full_name()}: {start:%d.%m.%Y}–{end:%d.%m.%Y} ({f.length} kun)',
              details={'sabab': f.note} if f.note else None, target_type='student')
    messages.success(request, f"Muzlatildi: {f.length} kun. Shu kunlar oylik hisobdan chiqarildi.")
    return redirect('panel:student', pk=pk)


@require_POST
@panel_required('students.change')
def freeze_delete(request, pk, fid):
    from billing.services import rebuild_charges
    student = get_object_or_404(scope_students(Student.objects.select_related('user'), request.user), pk=pk)
    f = get_object_or_404(student.freezes, pk=fid)
    label = f'{student.user.get_full_name()}: {f.start:%d.%m.%Y}–{f.end:%d.%m.%Y}'
    with transaction.atomic():
        f.delete()
        rebuild_charges(student)
    audit.log(request, "Muzlatishni bekor qildi", student, label=label, target_type='student')
    messages.success(request, "Muzlatish bekor qilindi, hisob qayta yozildi.")
    return redirect('panel:student', pk=pk)


def parse_date_or_today(raw):
    from django.utils.dateparse import parse_date
    try:
        return parse_date(raw or '') or timezone.localdate()
    except ValueError:
        return timezone.localdate()


_STUDENT_LABELS = {'last_name': 'Familiya', 'first_name': 'Ism', 'group': 'Sinf', 'birth_date': "Tug'ilgan sana", 'access_id': 'Face ID',
                   'joined_on': "O'qishni boshlagan sana"}


def _student_state(student):
    return {'last_name': student.user.last_name, 'first_name': student.user.first_name,
            'group': student.group.name if student.group else '', 'birth_date': student.birth_date, 'access_id': student.access_id,
            'joined_on': student.joined_on}


def _attach_parent(request, student, name, phone):
    """Telefon bo'yicha ota-onani biriktiradi: hisob bor bo'lsa o'shani (ustoz ham ota-ona bo'lishi mumkin), bo'lmasa yangisini ochadi."""
    digits = to_digits(phone)
    existing = User.objects.filter(phone_digits=digits).order_by('id')
    user = existing.filter(role=User.Role.TEACHER).first() or existing.first()
    created = user is None
    if created:
        user = User(username=digits, role=User.Role.PARENT, first_name=name, phone=phone)
        user.set_unusable_password()
        user.save()
    student.parents.add(user)
    audit.log(request, "Ota-ona biriktirdi", student, label=f"{student.user.get_full_name()} ← {user.get_full_name() or user.username}",
              details={'telefon': phone, 'yangi hisob': 'ha' if created else "yo'q (mavjud hisob)"}, target_type='student')
    return user, created


@panel_required('students.add')
def student_add(request):
    form = StudentForm(request.POST or None, user=request.user)
    localize_form(form, request)
    upload = request.FILES.get('photo')
    if request.method == 'POST' and form.is_valid() and _photo_ok(form, upload):
        d = form.cleaned_data
        with transaction.atomic():
            user = User(username=_unique_username(f"{d['last_name']}-{d['first_name']}"), first_name=d['first_name'],
                        last_name=d['last_name'], role=User.Role.STUDENT)
            user.set_unusable_password()
            user.save()
            student = Student.objects.create(user=user, group=d['group'], birth_date=d['birth_date'], access_id=d['access_id'],
                                             joined_on=d['joined_on'] or timezone.localdate(), branch=pick_branch(request.user, d['group']))
        audit.log(request, "O'quvchi qo'shdi", student, label=user.get_full_name(), target_type='student')
        if d.get('parent_phone'):
            parent, created = _attach_parent(request, student, d['parent_name'].strip(), d['parent_phone'])
            who = parent.get_full_name() or parent.username
            messages.success(request, f"{user.get_full_name()} qo'shildi, ota-onasi biriktirildi: {who}"
                             + (" (yangi hisob; kirish uchun \"Ota-onalar\" yorlig'ida parolni tiklang)." if created else " (mavjud hisob)."))
        else:
            messages.success(request, f"{user.get_full_name()} qo'shildi. Endi ota-onasini biriktiring.")
        if upload:
            apply_photo(request, user, upload, user.get_full_name())
        return redirect('panel:student', pk=student.pk)
    return render(request, 'panel/student_form.html', {'nav': 'students', 'form': form, 'title': "Yangi o'quvchi"})


@panel_required('students.change')
def student_edit(request, pk):
    student = get_object_or_404(scope_students(Student.objects.select_related('user', 'group', 'branch__organization'), request.user), pk=pk)
    form = StudentForm(request.POST or None, instance=student, user=request.user)
    localize_form(form, request)
    if request.method == 'POST' and form.is_valid():
        before = _student_state(student)
        d = form.cleaned_data
        with transaction.atomic():
            student.user.first_name, student.user.last_name = d['first_name'], d['last_name']
            student.user.save()
            joined_changed = d.get('joined_on') and d['joined_on'] != student.joined_on
            group_changed = d['group'] != student.group
            student.group, student.birth_date, student.access_id = d['group'], d['birth_date'], d['access_id']
            if d.get('joined_on'):
                student.joined_on = d['joined_on']
            student.save()
            if joined_changed or group_changed:
                from academics.waiting import is_center, send_to_waiting
                from billing.services import rebuild_charges, reprice_main
                if group_changed and not student.has_left and student.group_id is None and is_center(student):
                    send_to_waiting(student, from_group=before['group'] or '')    # markaz: guruhsiz — kutayotganlarga (2026-12-10)
                elif group_changed and not student.has_left and student.group_id:
                    reprice_main(student)         # shu oy — yangi guruh (bosqich) narxi; oldingi bosqich uchun alohida hisob yo'q
                rebuild_charges(student)          # kelgan oy qayta bo'linadi, oldingi oylar bekor / qaytadi
                if group_changed and not student.has_left and student.group_id:
                    from academics.enrollment import absorb_main
                    absorb_main(student)          # qo'shimcha guruhi asosiy qilindi — shu guruh uchun ikkinchi hisob qolmaydi
        after = _student_state(student)
        diff = audit.changes(before, after, _STUDENT_LABELS)
        if diff:
            moved = before['group'] and before['group'] != after['group'] and len(diff) == 1
            audit.log(request, "O'quvchini boshqa guruhga o'tkazdi" if moved else "O'quvchini o'zgartirdi", student, label=student.user.get_full_name(), details=diff, target_type='student')
        messages.success(request, "Saqlandi.")
        return redirect('panel:student', pk=student.pk)
    return render(request, 'panel/student_form.html', {'nav': 'students', 'form': form, 'student': student,
                                                       'title': student.user.get_full_name()})


@panel_required('students.change')
@require_POST
def parent_add(request, pk):
    student = get_object_or_404(scope_students(Student.objects.all(), request.user), pk=pk)
    form = ParentForm(request.POST)
    if not form.is_valid():
        messages.error(request, ' '.join(e for errs in form.errors.values() for e in errs))
        return _back(student)
    user, created = _attach_parent(request, student, form.cleaned_data['name'], form.cleaned_data['phone'])
    messages.success(request, f"{user.get_full_name() or user.username} biriktirildi" + (" (yangi hisob; kirish uchun parolni tiklang)." if created else '.'))
    return _back(student)


@panel_required('students.change')
@require_POST
def parent_remove(request, pk, parent_id):
    student = get_object_or_404(scope_students(Student.objects.all(), request.user), pk=pk)
    parent = get_object_or_404(student.parents, pk=parent_id)
    student.parents.remove(parent)
    audit.log(request, "Ota-onani ajratdi", student, label=f"{student.user.get_full_name()} ← {parent.get_full_name() or parent.username}", target_type='student')
    messages.success(request, 'Ota-ona o\'quvchidan ajratildi.')
    return _back(student)


@panel_required('students.change')
@require_POST
def parent_password(request, pk, parent_id):
    """Ota-ona parolini boshlang'ich holatga (telefonning oxirgi 4 raqami) qaytaradi; login — telefon raqami."""
    student = get_object_or_404(scope_students(Student.objects.all(), request.user), pk=pk)
    parent = get_object_or_404(student.parents, pk=parent_id)
    if parent.role != User.Role.PARENT or StaffProfile.objects.filter(user=parent).exists():
        messages.error(request, "Bu hisob ustoz yoki xodimga tegishli, uning parolini bu yerdan o'zgartirib bo'lmaydi.")
        return _back(student)
    password = initial_password(parent)
    audit.log(request, "Parolni boshlang'ich holatga qaytardi", parent, label=parent.get_full_name() or parent.username, target_type='user')
    messages.add_message(request, messages.SUCCESS,
                         f"{parent.get_full_name() or parent.username} — login: {parent.phone or parent.username} · boshlang'ich parol: {password} "
                         "(telefonning oxirgi 4 raqami; birinchi kirishda almashtiradi)", extra_tags='secret')
    return _back(student)


@panel_required('students.import')
def students_import(request):
    form = ImportForm(request.POST or None, request.FILES or None)
    report = None
    if request.method == 'POST' and form.is_valid():
        upload = form.cleaned_data['file']
        group = form.cleaned_data['group'].strip() or group_name_from_filename(upload.name)
        if not group:
            form.add_error('group', "Sinf nomini yozing (fayl nomidan aniqlab bo'lmadi)")
        else:
            fd, path = tempfile.mkstemp(suffix='.xlsx')
            try:
                with os.fdopen(fd, 'wb') as out:
                    for chunk in upload.chunks():
                        out.write(chunk)
                report = import_students(path, group, branch=pick_branch(request.user))
            except (ValueError, OSError, KeyError) as e:
                form.add_error('file', f"Faylni o'qib bo'lmadi: {e}")
            finally:
                os.unlink(path)
            if report:
                audit.log(request, "Excel'dan o'quvchilar yukladi", label=f"{group}: {report['created']} ta yangi", target_type='student',
                          details={'yangi': report['created'], 'oldindan bor': report['existing'], 'yangi ota-ona hisobi': report['parents_new']})
    return render(request, 'panel/students_import.html', {'nav': 'students', 'form': form, 'report': report})


# ------------------------------------------------------------------ maktabdan chiqarish / o'chirish

@require_POST
@panel_required('students.change')
def student_leave(request, pk):
    student = get_object_or_404(scope_students(Student.objects.select_related('user', 'group'), request.user), pk=pk)
    if student.has_left:
        return redirect('panel:student', pk=pk)
    label, group = student.user.get_full_name(), student.group.name if student.group_id else ''
    from academics.models import Enrollment
    other = (Enrollment.objects.filter(student=student, left_on__isnull=True).exclude(group_id=student.group_id)
             .select_related('group__branch').order_by('joined_on', 'pk').first())
    if other is not None:
        # boshqa guruhda (ko'pincha boshqa filialda) o'qishda davom etadi — butunlay chiqarilmaydi (18.12: SAT 1-3 holati)
        from academics.enrollment import promote
        new = promote(student, other)
        audit.log(request, "O'quvchini guruhdan chiqardi (boshqa guruhida qoldi)", student, label=f'{label}: {group or "—"} → {new.name}',
                  target_type='student', details={'eski': group or '—', 'yangi asosiy': f'{new.branch.name}: {new.name}'})
        messages.success(request, f"{label} {group or 'asosiy guruh'}dan chiqarildi, lekin «{new.name}» ({new.branch.name}) guruhida o'qishda "
                                  f"davom etadi — endi u asosiy guruhi. Butunlay chiqarish uchun yana bir marta «chiqarish»ni bosing.")
        return redirect('panel:students')
    student.leave()
    audit.log(request, "O'quvchini maktabdan chiqardi", student, label=label, target_type='student', details={'sinf': group})
    sync_in_background()
    messages.success(request, localize(f"{label} maktabdan chiqarildi: ro'yxatlar va terminallardan olinadi. Ma'lumotlari saqlandi (Holat → Chiqqanlar).", terms_of(request)))
    return redirect('panel:students')


@require_POST
@panel_required('students.change')
def student_restore(request, pk):
    student = get_object_or_404(scope_students(Student.objects.select_related('user'), request.user), pk=pk)
    if student.has_left:
        label = student.user.get_full_name()
        raw = request.POST.get('group', '')
        group = scope_groups(Group.objects.filter(pk=raw, branch__organization_id=student.branch.organization_id),
                             request.user).first() if raw.isdigit() and student.branch_id else None
        student.restore(group)
        audit.log(request, "O'quvchini qaytardi", student, label=label + (f' → {group.name}' if group else ''), target_type='student')
        sync_in_background()
        messages.success(request, f"{label} qaytarildi" + ('' if student.group_id else localize(" (sinfi topilmadi, sinfni tanlang)", terms_of(request))) + '.')
    return redirect('panel:student', pk=pk)


@require_POST
@panel_required('students.change')
def student_delete(request, pk):
    """Butunlay o'chirish: faqat avval maktabdan chiqarilgan o'quvchi. Baho, davomat va to'lov tarixi ham o'chadi."""
    student = get_object_or_404(scope_students(Student.objects.select_related('user'), request.user), pk=pk)
    if not student.has_left:
        messages.error(request, localize("Avval o'quvchini maktabdan chiqaring, so'ng butunlay o'chirish mumkin.", terms_of(request)))
        return redirect('panel:student', pk=pk)
    label, user = student.user.get_full_name(), student.user
    gone = {'baho': student.grades.count(), 'davomat': student.attendance.count(), "to'lov": student.fee_payments.count()}
    with transaction.atomic():
        if user.photo:
            user.photo.delete(save=False)
        user.delete()                    # Student va unga bog'liq yozuvlar ham o'chadi; ota-ona hisoblari qoladi
    audit.log(request, "O'quvchini butunlay o'chirdi", label=label, target_type='student', details=gone)
    sync_in_background()
    messages.success(request, f"{label} butunlay o'chirildi.")
    return redirect('panel:students')
