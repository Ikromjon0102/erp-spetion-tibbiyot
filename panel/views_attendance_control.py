"""Davomat nazorati sahifasi: qaysi ustoz qaysi darslarda davomat olmagan (davr, filial, ustoz bo'yicha) va Excel."""
from datetime import date, timedelta
from io import BytesIO

from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from accounts.models import User
from org.scope import branches_for, scope_teachers

from .access import panel_required
from .attendance_control import MAX_DAYS, build

PERIODS = [('bugun', 'Bugun'), ('kecha', 'Kecha'), ('hafta', 'Shu hafta'), ('oy', 'Shu oy')]


def _parse(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def period_range(period, today, dan=None, gacha=None):
    """(boshlanish, tugash, davr kodi). Sana oralig'i berilsa — o'sha (eng ko'pi MAX_DAYS kun)."""
    if dan or gacha:
        start, end = dan or gacha, gacha or today
        if start > end:
            start, end = end, start
        end = min(end, today)
        start = max(start, end - timedelta(days=MAX_DAYS - 1))
        return start, end, 'oraliq'
    if period == 'kecha':
        y = today - timedelta(days=1)
        return y, y, period
    if period == 'hafta':
        return today - timedelta(days=today.weekday()), today, period
    if period == 'oy':
        return today.replace(day=1), today, period
    return today, today, 'bugun'


@panel_required('monitoring.view')
def attendance_control(request):
    now = timezone.localtime()
    today = now.date()
    g = request.GET
    start, end, period = period_range(g.get('davr', 'bugun'), today, _parse(g.get('dan')), _parse(g.get('gacha')))
    branches = list(branches_for(request.user).select_related('organization'))
    branch_id = int(g['filial']) if g.get('filial', '').isdigit() and any(b.pk == int(g['filial']) for b in branches) else None
    teachers = scope_teachers(User.objects.filter(role=User.Role.TEACHER, is_active=True, is_demo=False), request.user) \
        .order_by('last_name', 'first_name')
    if branch_id:
        teachers = teachers.filter(branches=branch_id)
    teacher_id = int(g['ustoz']) if g.get('ustoz', '').isdigit() else None
    finished_only = g.get('tugagan') == '1'
    data = build(request.user, start, end, now, branch_id=branch_id, teacher_id=teacher_id, finished_only=finished_only)

    if g.get('export') == 'xlsx':
        return _xlsx(data, branches, branch_id)
    params = g.copy()
    params.pop('export', None)
    return render(request, 'panel/attendance_control.html', {
        'nav': 'dashboard', 'data': data, 'periods': PERIODS, 'period': period, 'branches': branches, 'branch_id': branch_id,
        'teachers': teachers, 'teacher_id': teacher_id, 'finished_only': finished_only, 'today': today,
        'includes_today': end == today, 'single_day': start == end, 'qs': params.urlencode(),
        'dan': g.get('dan', ''), 'gacha': g.get('gacha', ''), 'max_days': MAX_DAYS})


def _xlsx(data, branches, branch_id):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    start, end = data['start'], data['end']
    span = start.strftime('%d.%m.%Y') + ('' if start == end else ' – ' + end.strftime('%d.%m.%Y'))
    where = next((f'{b.organization.name} · {b.name}' for b in branches if b.pk == branch_id), 'Hamma filiallar')
    head = PatternFill('solid', fgColor='E8ECF2')
    wb = Workbook()

    ws = wb.active
    ws.title = 'Ustozlar'
    ws.append([f'Davomat nazorati — {span}'])
    ws['A1'].font = Font(size=14, bold=True)
    ws.append([f"{where}. Jami darslar: {data['total']}, davomat olingan: {data['taken']}, olinmagan: {data['missing']}."])
    ws.append([])
    ws.append(['№', 'Ustoz', 'Olinmagan darslar', 'Jami darslar', 'Bajarilgan, %'])
    for i, e in enumerate(data['teachers'], 1):
        ws.append([i, str(e['teacher'] or 'Ustoz biriktirilmagan'), e['count'], e['total'], e['pct']])

    ws2 = wb.create_sheet('Olinmagan darslar')
    ws2.append(['№', 'Ustoz', 'Sana', 'Hafta kuni', 'Vaqt', 'Sinf / guruh', 'Fan', 'Filial'])
    for i, r in enumerate(data['rows'], 1):
        l = r['lesson']
        ws2.append([i, str(r['teacher'] or 'Ustoz biriktirilmagan'), r['date'].strftime('%d.%m.%Y'), r['weekday'],
                    f"{l.start:%H:%M}–{l.end:%H:%M}", str(r['group']), str(r['subject']), str(r['group'].branch)])

    for sheet, row in ((ws, 4), (ws2, 1)):
        for cell in sheet[row]:
            cell.font, cell.fill, cell.alignment = Font(bold=True), head, Alignment(horizontal='center', vertical='center', wrap_text=True)
        for col in range(1, sheet.max_column + 1):
            width = max((len(str(c.value or '')) for c in sheet[get_column_letter(col)][row - 1:]), default=8)
            sheet.column_dimensions[get_column_letter(col)].width = min(max(width + 2, 6), 40)
        sheet.freeze_panes = sheet.cell(row + 1, 1)

    buf = BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    resp['Content-Disposition'] = f'attachment; filename="davomat-nazorati-{start:%Y%m%d}-{end:%Y%m%d}.xlsx"'
    return resp
