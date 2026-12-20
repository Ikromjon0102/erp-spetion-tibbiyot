"""O'quv markaz dars jadvali (2026-12-20): xonalar × vaqt, ustozlar × vaqt va vaqt bo'yicha ro'yxat.

Markazda maktabdagidek «hafta × dars soati» jadvali noqulay (150+ guruh, hamma guruh toq yoki juft kunlarda) — markaz xodimlari
so'radi. Har guruh bir kartochka: toq kunlar (Du, Chor, Ju) yoki juft kunlar (Se, Pay, Sha) tanlanadi, qator — xona (yoki ustoz),
gorizontal — vaqt. Bir qatorda ustma-ust tushgan darslar alohida yo'lakka chiqadi va «to'qnashuv» deb belgilanadi.
Ma'lumot `Lesson` dan (guruh jadvali naqshidan avtomatik tuziladi, `academics/center_schedule.py`), xona — darsniki.
"""
from collections import defaultdict
from datetime import time

from django.db.models import Count

from academics import rooms as rm
from academics.models import Enrollment, Lesson
from accounts.models import Student
from journal.models import Attendance

KINDS = {'toq': (0, 2, 4), 'juft': (1, 3, 5)}
KIND_LABEL = {'toq': 'Toq kunlar · Du Chor Ju', 'juft': 'Juft kunlar · Se Pay Sha'}
DAY_NAMES = ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba']
DAY_SHORT = ['Du', 'Se', 'Chor', 'Pay', 'Ju', 'Sha']
VIEWS = ('xona', 'ustoz', 'royxat')
# Ustoz rangi (kartochka chetidagi chiziq; foni shu rangdan och — qorong'i mavzuda ham o'qiladi)
PALETTE = ['#2E7D4F', '#3559A8', '#B4652A', '#7B4397', '#9A7414', '#2A7F86', '#B03A55', '#5D7A2A',
           '#C0392B', '#1F6F9F', '#8E5B3E', '#4B5BB5', '#A0438A', '#3F7F5F', '#B7791F', '#6B6F80']


def kind_of(weekday):
    """0..5 → 'toq' / 'juft'; yakshanba → None."""
    if weekday > 5:
        return None
    return 'toq' if weekday in KINDS['toq'] else 'juft'


def _mins(t):
    return t.hour * 60 + t.minute


def _pct(x):
    """CSS uchun foiz — har doim nuqta bilan (shablonda lokalizatsiya «33,3» qilib qo'ymasin)."""
    return f'{x:.3f}'


def _hhmm(m):
    return f'{m // 60:02d}:{m % 60:02d}'


def _teacher_name(u):
    if u is None:
        return ''
    first = (u.first_name or '').strip()
    return f"{(u.last_name or '').strip()} {first[:1] + '.' if first else ''}".strip() or u.username


def _counts(gids):
    """Guruh → o'quvchi soni (asosiy + chiqmagan qo'shimcha; maktabni tark etganlar sanalmaydi)."""
    out = defaultdict(int)
    for gid, n in (Student.objects.filter(group_id__in=gids, left_at__isnull=True)
                   .values_list('group_id').annotate(n=Count('id'))):
        out[gid] += n
    for gid, n in (Enrollment.objects.filter(group_id__in=gids, left_on__isnull=True, student__left_at__isnull=True)
                   .values_list('group_id').annotate(n=Count('student', distinct=True))):
        out[gid] += n
    return out


def _lanes(items, check=True):
    """Bir qatordagi darslarni yo'laklarga taqsimlaydi; ustma-ust tushganlar `clash` bo'ladi (`check=False` — «Xonasiz» /
    «Ustozsiz» qatori: u yerda ustma-ust tushish to'qnashuv emas). Yo'laklar soni qaytadi."""
    ends = []
    for it in sorted(items, key=lambda x: (x['s'], x['e'])):
        for i, end in enumerate(ends):
            if end <= it['s']:
                it['lane'], ends[i] = i, it['e']
                break
        else:
            it['lane'] = len(ends)
            ends.append(it['e'])
    for a in items:
        a['clash'] = check and any(b is not a and a['s'] < b['e'] and b['s'] < a['e'] for b in items)
    return max(len(ends), 1)


def build(groups, kind, view, now):
    """groups — bitta filialning markaz guruhlari. now — mahalliy datetime (bugungi kun va «hozir» chizig'i uchun)."""
    days = KINDS[kind]
    today = now.weekday()
    is_today = today in days
    pref = today if is_today else days[0]
    gids = [g.pk for g in groups]
    lessons = list(Lesson.objects.filter(active=True, weekday__in=days, teaching__group_id__in=gids)
                   .select_related('teaching__group', 'teaching__teacher', 'teaching__subject').order_by('weekday', 'start'))
    # Har dars (guruh+fan) bir marta: bugungi (yoki to'plamdagi birinchi) kun nusxasi
    chosen = {}
    for les in lessons:
        cur = chosen.get(les.teaching_id)
        if cur is None or (les.weekday == pref and cur.weekday != pref):
            chosen[les.teaching_id] = les
    seen_days = defaultdict(set)
    for les in lessons:
        seen_days[les.teaching_id].add(les.weekday)
    taken = set(Attendance.objects.filter(date=now.date(), lesson_id__in=[l.pk for l in chosen.values() if l.weekday == today])
                .values_list('lesson_id', flat=True).distinct()) if is_today else set()
    counts = _counts(gids)
    now_m = _mins(now.time())

    teachers = sorted({les.teaching.teacher for les in chosen.values() if les.teaching.teacher_id},
                      key=lambda u: (u.last_name.lower(), u.first_name.lower()))
    color = {u.pk: PALETTE[i % len(PALETTE)] for i, u in enumerate(teachers)}

    items = []
    for les in chosen.values():
        g, t = les.teaching.group, les.teaching.teacher
        s, e = _mins(les.start), _mins(les.end)
        status = ''
        if is_today and les.weekday == today:
            status = 'ok' if les.pk in taken else ('wait' if s <= now_m else '')
        part = sorted(seen_days[les.teaching_id])
        items.append({
            'group': g, 'name': g.name, 'subject': les.teaching.subject.name if les.teaching.subject_id else '',
            'teacher': _teacher_name(t), 'teacher_id': t.pk if t else None, 'color': color.get(t.pk if t else None, '#7A8A80'),
            'room': les.room or '', 'room_label': rm.label(les.room) if les.room else '', 's': s, 'e': e,
            'start': _hhmm(s), 'end': _hhmm(e), 'n': counts.get(g.pk, 0), 'status': status,
            'days': '' if tuple(part) == days else ', '.join(DAY_SHORT[d] for d in part),
        })

    lo = min([it['s'] for it in items] + [8 * 60]) // 60 * 60
    hi = -(-max([it['e'] for it in items] + [19 * 60]) // 60) * 60
    span = hi - lo
    for it in items:
        it['left'] = _pct((it['s'] - lo) * 100 / span)
        it['width'] = _pct((it['e'] - it['s']) * 100 / span)
    hours = [{'label': _hhmm(m), 'left': _pct((m - lo) * 100 / span)} for m in range(lo, hi + 1, 60)]
    now_left = _pct((now_m - lo) * 100 / span) if is_today and lo <= now_m <= hi else None

    rows = []
    if view == 'ustoz':
        by = defaultdict(list)
        for it in items:
            by[it['teacher_id']].append(it)
        for u in teachers:
            rows.append({'title': _teacher_name(u), 'items': by[u.pk], 'color': color[u.pk]})
        if by.get(None):
            rows.append({'title': 'Ustozsiz', 'sub': 'ustoz biriktirilmagan', 'items': by[None], 'warn': True})
    else:
        branch_id = groups[0].branch_id if groups else None
        names = rm.names_for(branch_id)
        by = defaultdict(list)
        for it in items:
            by[it['room']].append(it)
        extra = sorted((r for r in by if r and r not in names), key=rm._sort_key)
        for r in sorted(names, key=rm._sort_key) + extra:
            rows.append({'title': rm.label(r), 'room': r, 'items': by.get(r, [])})
        if by.get(''):
            rows.append({'title': 'Xonasiz', 'sub': 'xona tanlanmagan', 'items': by[''], 'warn': True})
    for row in rows:
        row['lanes'] = _lanes(row['items'], check=not row.get('warn'))
        busy = sum(it['e'] - it['s'] for it in row['items'])
        row.setdefault('sub', f"{busy // 60}{',5' if busy % 60 >= 30 else ''} soat band" if busy else "bo'sh")

    clashes = [row['title'] for row in rows if any(it['clash'] for it in row['items'])]
    free = []
    if now_left is not None and view != 'ustoz':
        for row in rows:
            if row.get('warn') or 'room' not in row:
                continue
            if any(it['s'] <= now_m < it['e'] for it in row['items']):
                continue
            nxt = min((it['s'] for it in row['items'] if it['s'] > now_m), default=None)
            free.append({'room': row['title'], 'until': _hhmm(nxt) if nxt else None})

    timeline = []
    for it in sorted(items, key=lambda x: (x['s'], x['room'], x['name'])):
        if not timeline or timeline[-1]['time'] != it['start']:
            timeline.append({'time': it['start'], 'm': it['s'], 'items': []})
        timeline[-1]['items'].append(it)
    if now_left is not None:
        for blk in timeline:
            blk['now_before'] = False
        idx = next((i for i, b in enumerate(timeline) if b['m'] > now_m), None)
        if idx is not None:
            timeline[idx]['now_before'] = True

    return {
        'rows': rows, 'hours': hours, 'now_left': now_left, 'now': _hhmm(now_m), 'is_today': is_today,
        'legend': [{'name': _teacher_name(u), 'color': color[u.pk]} for u in teachers],
        'clashes': clashes, 'free': free, 'timeline': timeline, 'total': len(items),
        'taken': sum(1 for it in items if it['status'] == 'ok'), 'waiting': sum(1 for it in items if it['status'] == 'wait'),
    }
