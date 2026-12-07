"""Ustoz va xodimlar kelish-ketish jurnali (Hikvision skanlaridan). Ish vaqti belgilanmaydi — faqat kim nechida kelib-ketgani.

Kun bo'yicha: «keldi» — birinchi kirish skani, «ketdi» — kunning oxirgi skani chiqish bo'lsa o'sha vaqt (oxirgi skan kirish
bo'lsa — hali binoda yoki chiqishda skan qilmagan, bo'sh). Oylik jadval Excel'ga chop etish uchun chiqariladi (A4, albom).
"""
import calendar
from collections import defaultdict
from datetime import datetime, time
from io import BytesIO

from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from access.models import AccessEvent, Device, effective_direction
from accounts.child_data import MONTHS
from accounts.models import User
from finance.salary import employees_qs

from .access import panel_required
from .views_expenses import parse_month, shift_month
from .views_payroll import _current_branch

WEEKDAYS = ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya']


def _people(request, branch):
    """Filialning ustoz va xodimlari (Face ID si borlari — terminalda skan qila oladiganlar), avval ustozlar."""
    qs = employees_qs(request.user).filter(branches=branch).select_related('staff_profile__position').distinct()
    people = []
    for u in qs:
        if not u.access_id:
            continue
        sp = getattr(u, 'staff_profile', None)
        role = 'Ustoz' if u.role == User.Role.TEACHER else (sp.position.name if sp and sp.position_id else 'Xodim')
        people.append({'user': u, 'name': f'{u.last_name} {u.first_name}'.strip(), 'role': role,
                       'teacher': u.role == User.Role.TEACHER})
    people.sort(key=lambda p: (not p['teacher'], p['name'].lower()))
    return people


def month_grid(branch, month, people):
    """{access_id: {kun: {'in': time|None, 'out': time|None}}} — shu filial terminallaridagi skanlardan."""
    first = timezone.make_aware(datetime.combine(month, time.min))
    last = timezone.make_aware(datetime.combine(shift_month(month, 1), time.min))
    ids = [p['user'].access_id for p in people]
    days = defaultdict(lambda: defaultdict(lambda: {'in': None, 'out': None, 'last': None}))
    events = (AccessEvent.objects.filter(device__branch=branch, employee_no__in=ids, occurred_at__gte=first, occurred_at__lt=last)
              .order_by('occurred_at').values_list('employee_no', 'direction', 'occurred_at'))
    for no, direction, at in events:
        local = timezone.localtime(at)
        cell = days[no][local.day]
        cell['in'] = cell['in'] or local.time()                       # birinchi skan — keldi
        if effective_direction(direction, local) == Device.Direction.IN:
            cell['last'] = 'in'
        else:
            cell['out'] = local.time()
            cell['last'] = 'out'
    for per_day in days.values():
        for cell in per_day.values():
            if cell['last'] != 'out':          # oxirgi skan kirish — ketgani noma'lum
                cell['out'] = None
    return days


def _build(request):
    month = parse_month(request.GET.get('oy'))
    branch, branches = _current_branch(request)
    people = _people(request, branch) if branch else []
    grid = month_grid(branch, month, people) if branch else {}
    n_days = calendar.monthrange(month.year, month.month)[1]
    today = timezone.localdate()
    from org.holidays import between
    off = between([branch.organization_id], month, month.replace(day=n_days)) if branch else []      # bayram — yakshanbadek ko'rinadi
    rest = lambda d: d.weekday() == 6 or any(h.start <= d <= h.end for h in off)
    day_list = [{'n': d, 'date': month.replace(day=d), 'wd': WEEKDAYS[month.replace(day=d).weekday()],
                 'sunday': rest(month.replace(day=d)), 'today': month.replace(day=d) == today,
                 'future': month.replace(day=d) > today} for d in range(1, n_days + 1)]
    for p in people:
        cells = grid.get(p['user'].access_id, {})
        p['cells'] = [{'d': d, 'c': cells.get(d['n'])} for d in day_list]
        p['present'] = sum(1 for x in p['cells'] if x['c'] and x['c']['in'])
        p['today'] = cells.get(today.day) if month == today.replace(day=1) else None
    return {'month': month, 'branch': branch, 'branches': branches, 'people': people, 'days': day_list, 'today': today,
            'is_current': month == today.replace(day=1)}


@panel_required('staff.view')
def staff_attendance(request):
    ctx = _build(request)
    if request.GET.get('export') == 'xlsx' and ctx['branch']:
        return _xlsx(ctx)
    if ctx['is_current']:
        here = [p for p in ctx['people'] if p['today'] and p['today']['in']]
        ctx['today_stats'] = {'came': len(here), 'total': len(ctx['people']),
                              'inside': sum(1 for p in here if not p['today']['out']),
                              'left': sum(1 for p in here if p['today']['out'])}
        ctx['today_rows'] = sorted(here, key=lambda p: p['today']['in'])
        ctx['absent'] = [p for p in ctx['people'] if p not in here]
    ctx.update(nav='staff_attendance', prev_month=shift_month(ctx['month'], -1), next_month=shift_month(ctx['month'], 1),
               month_label=f"{MONTHS[ctx['month'].month - 1].capitalize()} {ctx['month'].year}")
    return render(request, 'panel/staff_attendance.html', ctx)


def _xlsx(ctx):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    month, branch, days, people = ctx['month'], ctx['branch'], ctx['days'], ctx['people']
    label = f"{MONTHS[month.month - 1].capitalize()} {month.year}"
    wb = Workbook()
    ws = wb.active
    ws.title = label[:30]
    thin = Side(style='thin', color='999999')
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal='center', vertical='center', wrap_text=True)
    head_fill, sun_fill = PatternFill('solid', fgColor='E8ECF2'), PatternFill('solid', fgColor='F3F3F3')
    first_day = 4                                            # A: №, B: F.I.Sh., C: lavozim, D.. kunlar
    last_col = first_day + len(days)                         # + «Kelgan kunlar»

    ws.cell(1, 1, f'{branch.organization.name} · {branch.name}').font = Font(size=10, color='555555')
    ws.cell(2, 1, f'Ustoz va xodimlarning kelish-ketish jurnali — {label}').font = Font(size=14, bold=True)
    ws.cell(3, 1, "Har katakda: kelgan vaqt / ketgan vaqt (Face ID terminali skanlaridan). «—» — chiqishda skan qilinmagan.").font = \
        Font(size=9, italic=True, color='555555')
    headers = ['№', 'F.I.Sh.', 'Lavozim']
    for c, h in enumerate(headers, 1):
        cell = ws.cell(5, c, h)
        cell.font, cell.fill, cell.alignment, cell.border = Font(bold=True, size=9), head_fill, center, box
        ws.merge_cells(start_row=5, start_column=c, end_row=6, end_column=c)
    for i, d in enumerate(days):
        col = first_day + i
        a = ws.cell(5, col, d['n'])
        b = ws.cell(6, col, d['wd'])
        for cell in (a, b):
            cell.font, cell.alignment, cell.border = Font(bold=True, size=8), center, box
            cell.fill = sun_fill if d['sunday'] else head_fill
    tot = ws.cell(5, last_col, 'Kelgan kunlar')
    tot.font, tot.fill, tot.alignment, tot.border = Font(bold=True, size=8), head_fill, center, box
    ws.merge_cells(start_row=5, start_column=last_col, end_row=6, end_column=last_col)

    row = 7
    for n, p in enumerate(people, 1):
        for c, v in enumerate([n, p['name'], p['role']], 1):
            cell = ws.cell(row, c, v)
            cell.font, cell.border = Font(size=9), box
            cell.alignment = Alignment(vertical='center', wrap_text=True, horizontal='center' if c == 1 else 'left')
        for i, x in enumerate(p['cells']):
            d, cell_data = x['d'], x['c']
            text = ''
            if cell_data and cell_data['in']:
                text = f"{cell_data['in']:%H:%M}\n{cell_data['out']:%H:%M}" if cell_data['out'] else f"{cell_data['in']:%H:%M}\n—"
            elif cell_data and cell_data['out']:
                text = f"—\n{cell_data['out']:%H:%M}"
            cell = ws.cell(row, first_day + i, text)
            cell.font, cell.alignment, cell.border = Font(size=7), center, box
            if d['sunday']:
                cell.fill = sun_fill
        cell = ws.cell(row, last_col, p['present'])
        cell.font, cell.alignment, cell.border = Font(bold=True, size=9), center, box
        ws.row_dimensions[row].height = 24
        row += 1

    row += 2
    ws.cell(row, 2, 'Direktor: ______________________   (imzo)').font = Font(size=10)
    ws.cell(row + 1, 2, f"Tuzilgan sana: {timezone.localdate():%d.%m.%Y}").font = Font(size=9, color='555555')

    ws.column_dimensions['A'].width = 4
    ws.column_dimensions['B'].width = 24
    ws.column_dimensions['C'].width = 11
    for i in range(len(days)):
        ws.column_dimensions[get_column_letter(first_day + i)].width = 5.2
    ws.column_dimensions[get_column_letter(last_col)].width = 7
    ws.row_dimensions[5].height = 18
    ws.freeze_panes = ws.cell(7, first_day)
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = '5:6'
    ws.page_margins.left = ws.page_margins.right = 0.3
    ws.page_margins.top = ws.page_margins.bottom = 0.4

    buf = BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    resp['Content-Disposition'] = f'attachment; filename="xodimlar-davomati-{month:%Y-%m}.xlsx"'
    return resp
