"""Bola sahifasi (ota-ona / o'quvchi) uchun ma'lumotlarni tayyorlash: baholar, davomat, jadval, to'lov, holat."""
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta

from django.utils import timezone

from access.services import day_summaries, is_break_time
from academics.constants import DAY_CODES, DAY_NAMES
from academics.models import Lesson
from journal.models import Attendance, Homework, HomeworkRead
from notices.views import announcements_for, with_read_flags

STATUS_UI = {  # holat -> (yozuv, CSS sinf)
    Attendance.Status.PRESENT: ('Keldi', 'ok'),
    Attendance.Status.ABSENT: ('Kelmadi', 'bad'),
    Attendance.Status.LATE: ('Kech', 'late'),
    Attendance.Status.EXCUSED: ('Sababli', 'exc'),
}
ATT_DAYS = 30
HW_KEEP_DAYS = 30        # topshirish sanasi shundan eski vazifalar ko'rsatilmaydi
HW_PER_SUBJECT = 10


def homework_for(student, viewer, is_guardian):
    """Sinfdagi vazifalar fan bo'yicha. O'qilmaganlar (ota-ona/o'quvchi uchun) qizil nuqta bilan ko'rsatiladi."""
    from academics.enrollment import student_group_ids
    gids = student_group_ids(student)          # asosiy + qo'shimcha guruhlar (o'quv markaz)
    if not gids:
        return {}, 0
    today = timezone.localdate()
    items = list(Homework.objects.filter(teaching__group_id__in=gids,
                                         due_date__gte=today - timedelta(days=HW_KEEP_DAYS))
                 .select_related('teaching__subject', 'teaching__teacher').order_by('-assigned_on', '-id'))
    track = is_guardian or viewer.is_student   # ustoz/admin ko'rganda nuqta kerak emas
    seen = set(HomeworkRead.objects.filter(user=viewer, homework__in=items).values_list('homework_id', flat=True)) if track else set()
    by_subject, unread = defaultdict(list), 0
    for h in items:
        name = h.teaching.subject.name
        if len(by_subject[name]) >= HW_PER_SUBJECT:
            continue
        read = h.pk in seen or not track
        unread += 0 if read else 1
        teacher = h.teaching.teacher
        by_subject[name].append({
            'id': h.pk, 'text': h.text, 'read': read, 'past': h.due_date < today,
            'due': h.due_date.strftime('%d.%m'), 'due_wd': (DAY_CODES + ['Ya'])[h.due_date.weekday()],
            'days_left': (h.due_date - today).days, 'assigned': h.assigned_on.strftime('%d.%m'),
            'teacher': (teacher.get_full_name() or teacher.username) if teacher else '',
        })
    return dict(by_subject), unread


MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']


def _week_label(a, b):
    """'30-noyabr – 5-dekabr' yoki '1–6-dekabr'."""
    if a.month == b.month:
        return f'{a.day}–{b.day}-{MONTHS[b.month - 1]}'
    return f'{a.day}-{MONTHS[a.month - 1]} – {b.day}-{MONTHS[b.month - 1]}'


def _meal_rows(org, monday, today):
    """Taomnoma qatorlari jadval ichida: {hafta kuni: [qator]} va modal uchun {kalit: taomlar}. Faqat ovqat beriladigan kunlar."""
    rows, detail = {}, {}
    if org is None or not org.meals_enabled:
        return rows, detail
    from django.urls import reverse
    from meals.services import menu_for_date
    for idx in range(6):
        d = monday + timedelta(days=idx)
        menu = menu_for_date(org, d)
        for m in menu['meals']:
            if not m['served']:
                continue
            start = m['type'].start_time()
            end = (datetime.combine(d, start) + timedelta(minutes=30)).time()
            key = f'{d.isoformat()}-{m["type"].pk}'
            names = ', '.join(x.name for x in m['dishes'])
            rows.setdefault(idx, []).append({
                'meal': True, 'key': key, 'period': '', 'start': f'{start:%H:%M}', 'end': f'{end:%H:%M}',
                'subject': m['type'].name, 'teacher': names, 'room': '', 'mark': None, 'hw': 0, 'hw_unread': 0,
            })
            detail[key] = {'title': m['type'].name, 'date': d.strftime('%d.%m'), 'time': f'{start:%H:%M}',
                           'dishes': [{'name': x.name, 'photo': reverse('dish_photo', args=[x.pk]) if x.photo else ''} for x in m['dishes']]}
    return rows, detail


def _gallery(student, org):
    """Galereya: faqat shu bola belgilangan rasmlar, albom bo'yicha. Modul yoqilmagan tashkilotda None (yorliq chiqmaydi)."""
    if org is None or not org.gallery_enabled:
        return None
    from gallery.services import photos_for_child
    albums = []
    for ph in photos_for_child(student):
        if not albums or albums[-1]['id'] != ph.album_id:
            albums.append({'id': ph.album_id, 'title': ph.album.title, 'date': ph.album.date, 'photos': []})
        albums[-1]['photos'].append(ph.pk)
    return albums


def grade_class(avg):
    return 'g5' if avg >= 4.5 else 'g4' if avg >= 3.5 else 'g3' if avg >= 2.5 else 'g2'


LATE_EVENING = time(18, 0)


def has_terminal(student):
    """Filialda faol yuz terminali bormi. Yo'q bo'lsa (o'quv markaz, bog'cha — 2026-12-10) skan bo'lmagani «kelmagan» degani emas:
    ota-onaga «Hali kelmagan» ko'rsatilmaydi. Terminal panelda shu filialga qo'shilsa — o'zi qaytadi."""
    if not student.branch_id:
        return False
    cache = getattr(student, '_has_terminal', None)
    if cache is None:
        from access.models import Device
        cache = student._has_terminal = Device.objects.filter(branch_id=student.branch_id, is_active=True).exists()
    return cache


def presence(student, now=None):
    """Bugungi holat: maktabdami, ketdimi yoki hali kelmaganmi (Hikvision kirish-chiqishidan)."""
    now = now or timezone.localtime()
    today = now.date()
    row = next((r for r in day_summaries(student, days=1) if r['date'] == today), None)
    if row and row['arrived'] and not row['left']:
        # 16:00 gacha chiqish skanlari ota-onaga ko'rsatilmaydi (tanaffus, terminal yonidan o'tish); kechqurun ham ketish skani
        # bo'lmasa — «qayd etilmagan» (erta ketgan yoki chiqishda skan qilmagan bo'lishi mumkin)
        if now.time() >= LATE_EVENING:
            return {'state': 'none', 'text': 'Ketish qayd etilmagan', 'sub': f"Kelgan: {row['arrived']:%H:%M}",
                    'arrived': row['arrived'], 'left': None}
        return {'state': 'in', 'text': f"Maktabda · {row['arrived']:%H:%M} dan beri", 'arrived': row['arrived'], 'left': None}
    if row and row['left']:
        sub = f"Kelgan: {row['arrived']:%H:%M}" if row['arrived'] else ''
        return {'state': 'out', 'text': f"Uyga ketdi · {row['left']:%H:%M}", 'sub': sub,
                'arrived': row['arrived'], 'left': row['left']}
    if today.weekday() == 6:
        return {'state': 'off', 'text': 'Bugun dam olish kuni'}
    from org.holidays import holiday_on
    holiday = holiday_on(student.branch.organization if student.branch_id else None, today)
    if holiday:
        return {'state': 'off', 'text': 'Bugun dam olish kuni', 'sub': holiday.name}
    if not has_terminal(student):
        return {'state': 'none', 'text': ''}      # terminal yo'q (markaz, bog'cha): skan bo'lmagani «kelmagan» degani emas
    if now.hour >= 9:
        return {'state': 'wait', 'text': 'Hali maktabga kelmagan'}
    return {'state': 'none', 'text': 'Hali kelganligi qayd etilmagan'}


def _average(scores):
    return sum(scores) / len(scores) if scores else None


def attendance_rate(student, today=None):
    today = today or timezone.localdate()
    counts = Counter(student.attendance.filter(date__gte=today - timedelta(days=ATT_DAYS - 1))
                     .values_list('status', flat=True))
    total = sum(counts.values())
    return round(100 * (total - counts[Attendance.Status.ABSENT]) / total) if total else None


def overview(student):
    """Bolalar ro'yxati kartasi uchun qisqa ma'lumot."""
    avg = _average(list(student.grades.values_list('score', flat=True)))
    return {'presence': presence(student), 'avg': f'{avg:.1f}' if avg is not None else None,
            'avg_class': grade_class(avg) if avg is not None else '', 'rate': attendance_rate(student)}


def child_context(student, viewer):
    now = timezone.localtime()
    today = now.date()
    org = student.branch.organization if student.branch_id else None
    kindergarten = org is not None and org.kind == 'kindergarten'     # bog'chada baho/imtihon/vazifa yo'q, jadval — mashg'ulotlar

    # --- baholar
    grades = [] if kindergarten else list(student.grades.select_related('teaching__subject').order_by('-date', '-id')[:300])
    by_subject = defaultdict(list)
    for g in grades:
        by_subject[g.teaching.subject.name].append(g)
    subjects = []
    for name in sorted(by_subject):
        items = by_subject[name]
        avg = _average([g.score for g in items])
        subjects.append({
            'name': name, 'avg': f'{avg:.1f}', 'avg_class': grade_class(avg), 'count': len(items),
            'recent': [g.score for g in items[:8]],
            'items': [{'date': g.date, 'score': g.score, 'kind': g.get_kind_display(), 'comment': g.comment}
                      for g in items],
        })
    overall = _average([g.score for g in grades])
    recent_grades = [{'subject': g.teaching.subject.name, 'score': g.score, 'date': g.date, 'kind': g.get_kind_display()}
                     for g in grades[:5]]

    # --- darslardagi davomat (so'nggi 30 kun)
    att = list(student.attendance.filter(date__gte=today - timedelta(days=ATT_DAYS - 1))
               .select_related('lesson__teaching__subject').order_by('-date', 'lesson__period'))
    counts = Counter(a.status for a in att)
    total = len(att)
    absent = counts[Attendance.Status.ABSENT]
    att_stats = {
        'total': total, 'absent': absent, 'late': counts[Attendance.Status.LATE],
        'excused': counts[Attendance.Status.EXCUSED], 'present': counts[Attendance.Status.PRESENT],
        'rate': round(100 * (total - absent) / total) if total else None,
    }
    center = org is not None and org.kind == 'center'                 # markazda «dars soati» yo'q — vaqt ko'rsatiladi
    issues = [{'date': a.date, 'period': None if center else a.lesson.period, 'start': f'{a.lesson.start:%H:%M}', 'subject': a.lesson.teaching.subject.name,
               'label': STATUS_UI[a.status][0], 'cls': STATUS_UI[a.status][1]}
              for a in att if a.status != Attendance.Status.PRESENT][:40]
    marks_today = {a.lesson_id: a.status for a in att if a.date == today}

    # --- dars jadvali
    monday = today - timedelta(days=today.weekday()) if today.weekday() < 6 else today + timedelta(days=1)   # yakshanba — keyingi hafta
    days = [{'idx': i, 'code': c, 'name': n, 'lessons': [], 'is_today': i == today.weekday(), 'date': monday + timedelta(days=i)}
            for i, (c, n) in enumerate(zip(DAY_CODES, DAY_NAMES))]
    week_label = _week_label(days[0]['date'], days[-1]['date'])
    from academics.enrollment import student_group_ids
    gids = student_group_ids(student)
    if gids:
        lessons = (Lesson.objects.filter(teaching__group_id__in=gids, active=True)
                   .select_related('teaching__subject', 'teaching__teacher').order_by('weekday', 'start', 'period'))
        for l in lessons:
            if l.weekday >= len(days):
                continue
            teacher = l.teaching.teacher
            mark = marks_today.get(l.id) if l.weekday == today.weekday() else None
            days[l.weekday]['lessons'].append({
                'id': l.id, 'period': None if center else l.period, 'start': f'{l.start:%H:%M}', 'end': f'{l.end:%H:%M}',
                'subject': l.teaching.subject.name, 'room': l.room,
                'teacher': (teacher.get_full_name() or teacher.username) if teacher else '',
                'mark': STATUS_UI[mark] if mark else None,
            })
    from org.holidays import between, notices
    for h in between([org.pk] if org else [], days[0]['date'], days[-1]['date']):     # bayram kunlari: darslar ko'rinmaydi
        for day in days:
            if h.start <= day['date'] <= h.end:
                day['holiday'], day['lessons'] = h, []
    today_idx = today.weekday() if today.weekday() < len(days) else None
    is_guardian = student.parents.filter(pk=viewer.pk).exists()
    homework, hw_unread = ({}, 0) if kindergarten else homework_for(student, viewer, is_guardian)
    for day in days:
        for lesson in day['lessons']:
            hws = homework.get(lesson['subject'], [])
            lesson['hw'] = len(hws)
            lesson['hw_unread'] = sum(1 for h in hws if not h['read'])
    show_schedule = not kindergarten or any(d['lessons'] for d in days)      # bog'cha: mashg'ulotlar kiritilguncha yashirin
    meal_rows, meal_detail = ({}, {}) if kindergarten else _meal_rows(org, monday, today)     # bog'chada alohida «Menyu» bo'limi
    menu_days = None
    if kindergarten and org.meals_enabled:
        from meals.services import upcoming_days
        menu_days = upcoming_days(org, today)
    for idx, rows in meal_rows.items():      # ovqat o'z soatida jadvalga qo'shiladi (dars bilan vaqt bo'yicha tartiblanadi)
        if idx < len(days):
            days[idx]['lessons'] = sorted(days[idx]['lessons'] + rows, key=lambda x: x['start'])

    # --- to'lov: faqat ota-ona va ma'muriyatga
    bill, payments, debt = None, None, 0
    if is_guardian or viewer.is_school_admin:
        from billing.services import account
        bill = account(student)
        payments, debt = bill['rows'], bill['debt']
        if not viewer.is_school_admin:
            # bekor qilingan to'lov — kassaning tuzatishi (xato summa, boshqa o'quvchi, ikki marta yozilgan); ota-onaga ko'rinmaydi.
            # Qarz/avans hisobiga u baribir kirmaydi
            bill['payments'] = [p for p in bill['payments'] if not p.voided]

    # --- e'lonlar va aka-uka almashtirgich
    news = []
    if is_guardian or viewer.is_parent or viewer.is_student:
        news = [{'id': a.pk, 'read': a.is_read, 'title': a.title, 'body': a.body, 'date': a.created_at, 'group': a.group}
                for a in with_read_flags(viewer, announcements_for(viewer)[:3])]
    siblings = []
    if is_guardian:
        siblings = list(viewer.children.filter(user__is_active=True).select_related('user', 'branch__organization'))
        siblings = siblings if len(siblings) > 1 else []

    pres = presence(student, now)
    from exams.services import latest_for_student
    exam_latest = None if kindergarten else latest_for_student(student)       # qog'ozdagi imtihon (tasdiqlangani)
    # dinamika alohida (sekin) so'rov bilan yuklanadi: exam platformasi + qog'ozdagi imtihonlar
    has_exam = (not kindergarten) and (getattr(student, 'exam_link', None) is not None or exam_latest is not None)

    return {
        'student': student, 'today': today, 'presence': pres, 'has_exam': has_exam, 'exam_latest': exam_latest, 'kindergarten': kindergarten,
        'meal_detail': meal_detail, 'show_schedule': show_schedule, 'menu_days': menu_days, 'tomorrow': today + timedelta(days=1),
        'today_menu': menu_days[0] if menu_days and menu_days[0]['date'] == today else None,
        'avg': f'{overall:.1f}' if overall is not None else None,
        'avg_class': grade_class(overall) if overall is not None else '',
        'n_grades': len(grades), 'subjects': subjects, 'recent_grades': recent_grades,
        'att_stats': att_stats, 'issues': issues, 'access_days': day_summaries(student), 'terminal': has_terminal(student),
        'days': days, 'week_label': week_label, 'today_idx': today_idx, 'default_day': today_idx if today_idx is not None else 0,
        'today_lessons': days[today_idx]['lessons'] if today_idx is not None else [],
        'payments': payments, 'debt': debt, 'bill': bill, 'news': news, 'siblings': siblings,
        'homework': homework, 'hw_unread': hw_unread,
        'gallery': _gallery(student, org), 'holiday_notices': notices([org], today),
        'today_holiday': days[today_idx].get('holiday') if today_idx is not None else None,
    }
