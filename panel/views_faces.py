"""«Yuz rasmlari» sahifasi: kimning rasmi yo'q, Face ID si yo'q, terminalga yetmagan yoki terminal rad etgan — sonlari bilan,
filtr va Excel (suratga olish ro'yxati). Holatlar: `access/face_status.py`."""
from io import BytesIO

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse, QueryDict
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from access import face_queue
from access.face_status import LABELS, PROBLEMS, SLUG_OF, SLUGS, counts, statuses
from access.models import Device, FaceTask
from accounts.models import User
from org.scope import branches_for, scope_devices, scope_students, scope_teachers

from . import audit
from .access import can, panel_required

KINDS = [('', 'Hammasi'), ('oquvchi', "O'quvchilar"), ('ustoz', 'Ustozlar'), ('xodim', 'Xodimlar')]
ROLE_LABEL = {User.Role.STUDENT: "O'quvchi", User.Role.TEACHER: 'Ustoz', User.Role.STAFF: 'Xodim'}
PAGE_SIZE = 50


def people(user, kind='', branch_id=None, q=''):
    """Terminalda bo'lishi kerak bo'lgan toifadagi faol odamlar (sinov hisoblarisiz), foydalanuvchi ko'ra oladigan filiallardan."""
    base = (User.objects.filter(is_active=True, is_demo=False).exclude(username__startswith='sinov_')
            .select_related('student__group', 'student__branch__organization').prefetch_related('branches__organization'))
    parts = []
    if kind in ('', 'oquvchi'):
        from accounts.models import Student
        sids = scope_students(Student.objects.filter(user__is_active=True), user)
        if branch_id:
            sids = sids.filter(branch_id=branch_id)
        parts.append(Q(role=User.Role.STUDENT, student__in=sids))
    for code, role in (('ustoz', User.Role.TEACHER), ('xodim', User.Role.STAFF)):
        if kind in ('', code):
            staff = scope_teachers(User.objects.filter(role=role), user)
            if branch_id:
                staff = staff.filter(branches=branch_id)
            parts.append(Q(pk__in=staff.values('pk')))
    cond = Q()
    for p in parts:
        cond |= p
    qs = base.filter(cond)
    if q:
        name = Q()
        for token in q.split():
            name &= Q(first_name__icontains=token) | Q(last_name__icontains=token)
        qs = qs.filter(name | Q(student__access_id__icontains=q) | Q(access_id__icontains=q))
    return qs.order_by('role', 'last_name', 'first_name')


def where(u):
    s = getattr(u, 'student', None)
    if s is not None:
        return (str(s.group) if s.group_id else '—'), (str(s.branch) if s.branch_id else '—')
    return '—', ', '.join(str(b) for b in u.branches.all()) or '—'


def terminals(user):
    """Foydalanuvchi ko'ra oladigan, gateway orqali masofadan boshqariladigan terminallar."""
    return face_queue.gateway_devices(scope_devices(Device.objects.all(), user))


def _filters(request, g):
    branches = list(branches_for(request.user).select_related('organization'))
    branch_id = int(g['filial']) if g.get('filial', '').isdigit() and any(b.pk == int(g['filial']) for b in branches) else None
    kind = g.get('kim', '') if g.get('kim', '') in dict(KINDS) else ''
    slug = g.get('holat', '') if g.get('holat', '') in SLUGS else ''
    return branches, branch_id, kind, slug, g.get('q', '').strip()


@panel_required('devices.view')
def face_status(request):
    g = request.GET
    branches, branch_id, kind, slug, q = _filters(request, g)

    everyone = list(people(request.user, kind, branch_id, q))
    status = statuses(everyone)
    numbers = counts(status)
    devs = terminals(request.user)
    todo = face_queue.plan(devs, [u.pk for u in everyone])
    can_send = {pk for _, ppl, _ in todo for pk in ppl}
    behind = {pk for _, _, missing in todo for pk in missing}
    to_send = bool(g.get('yubor') and devs)
    if to_send:             # faqat masofadan yuborsa bo'ladigan va hali yetmaganlar
        chosen = [u for u in everyone if u.pk in behind]
    elif slug:
        chosen = [u for u in everyone if status[u.pk]['code'] == SLUGS[slug]]
    else:
        chosen = [u for u in everyone if status[u.pk]['code'] in PROBLEMS] if g.get('muammo') else everyone
    rows = [{'u': u, 'st': status[u.pk], 'what': where(u)[0], 'branch': where(u)[1], 'role': ROLE_LABEL.get(u.role, '')} for u in chosen]

    if g.get('export') == 'xlsx':
        return _xlsx(rows, slug)
    page = Paginator(rows, PAGE_SIZE).get_page(g.get('page'))
    queued = {}
    for t in FaceTask.objects.filter(device__in=devs, user__in=[r['u'].pk for r in page]).select_related('device'):
        queued.setdefault(t.user_id, []).append(t)
    for r in page:
        r['can'] = r['u'].pk in can_send
        r['queue'] = queued.get(r['u'].pk)
    params = g.copy()
    params.pop('page', None)
    params.pop('export', None)
    base = g.copy()
    for k in ('holat', 'page', 'export', 'muammo', 'yubor'):
        base.pop(k, None)
    chips = [{'slug': SLUG_OF[c], 'label': LABELS[c], 'n': numbers[c], 'problem': c in PROBLEMS} for c in LABELS]
    return render(request, 'panel/face_status.html', {
        'nav': 'devices', 'page': page, 'chips': chips, 'slug': slug, 'kinds': KINDS, 'kind': kind, 'branches': branches,
        'branch_id': branch_id, 'q': q, 'qs': params.urlencode(), 'base_qs': base.urlencode(), 'total': len(everyone),
        'problems': sum(numbers[c] for c in PROBLEMS), 'found': len(rows), 'only_problems': bool(g.get('muammo')) and not to_send,
        'to_send': to_send, 'terminals': devs,
        'sync': bool(devs) and can(request.user, 'devices.manage'), 'behind': len(behind), 'queue': face_queue.summary(devs)})


@require_POST
@panel_required('devices.manage')
def face_send(request):
    """Tanlanganlarni (ids) yoki filtrdagi terminalga yetmaganlarning hammasini (all=1) navbatga qo'yadi."""
    back = QueryDict(request.POST.get('qs', ''))
    _, branch_id, kind, _, q = _filters(request, back)
    allowed = set(people(request.user, kind, branch_id, q).values_list('pk', flat=True))
    every = request.POST.get('all') == '1'
    ids = None if every else {int(x) for x in request.POST.getlist('ids') if x.isdigit()} & allowed
    devs = terminals(request.user)
    url = reverse('panel:devices') if request.POST.get('back') == 'devices' else reverse('panel:face_status') + (f'?{back.urlencode()}' if back else '')
    if not devs:
        messages.error(request, "Masofadan boshqariladigan terminal yo'q")
        return redirect(url)
    if not every and not ids:
        messages.error(request, 'Hech kim tanlanmadi')
        return redirect(url)
    if every:               # faqat yetmaganlar: hammasida borlarni qaytadan yubormaymiz
        ids = {pk for _, _, missing in face_queue.plan(devs, allowed) for pk in missing}
    n, tasks = face_queue.send(devs, ids, request.user) if ids else (0, 0)
    if n:
        audit.log(request, 'Rasmlarni terminallarga yubordi', label=f'{n} kishi', target_type='device', details={'odam': n, 'yuborish': tasks})
        messages.success(request, f"{n} kishining rasmi navbatga qo'yildi. Yuborish fonda ketadi, bu sahifani yopsangiz ham to'xtamaydi.")
    elif every:
        messages.success(request, "Yuboriladigan rasm yo'q: hammasi terminallarda bor.")
    else:
        messages.error(request, "Tanlanganlarni yuborib bo'lmaydi: rasmi yoki Face ID si yo'q, yoki filialida ulangan terminal yo'q.")
    return redirect(url)


@panel_required('devices.view')
def face_queue_state(request):
    return JsonResponse(face_queue.summary(terminals(request.user)))


@require_POST
@panel_required('devices.manage')
def face_queue_cancel(request):
    n, _ = (FaceTask.objects.filter(device__in=terminals(request.user))
            .filter(Q(busy_until__isnull=True) | Q(busy_until__lte=timezone.now())).delete())
    if n:
        audit.log(request, 'Rasm yuborish navbatini bekor qildi', label=f'{n} ta', target_type='device')
    messages.success(request, f"Navbatdan {n} ta yuborish olib tashlandi" if n else "Navbat bo'sh")
    return redirect('panel:devices')


def _xlsx(rows, slug):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = 'Yuz rasmlari'
    ws.append(['№', 'Familiya', 'Ism', 'Kim', 'Sinf / lavozim', 'Filial', 'Face ID', 'Holat', 'Tafsilot'])
    for i, r in enumerate(rows, 1):
        u = r['u']
        ws.append([i, u.last_name, u.first_name, r['role'], r['what'], r['branch'], u.device_id, r['st']['label'], r['st']['detail']])
    for cell in ws[1]:
        cell.font, cell.fill = Font(bold=True), PatternFill('solid', fgColor='E8ECF2')
        cell.alignment = Alignment(horizontal='center', vertical='center')
    for col in range(1, ws.max_column + 1):
        width = max((len(str(c.value or '')) for c in ws[get_column_letter(col)]), default=8)
        ws.column_dimensions[get_column_letter(col)].width = min(max(width + 2, 6), 50)
    ws.freeze_panes = 'A2'
    buf = BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    resp['Content-Disposition'] = f'attachment; filename="yuz-rasmlari{"-" + slug if slug else ""}.xlsx"'
    return resp
