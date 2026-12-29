"""Markaz: bosqich tugashi eslatmasi — tugashiga 14, 10, 5, 3 kun qolganda va tugash kuni (founder, 2026-12-12).

Kimga: guruh ustozi (shu guruhda dars beradigan) va shu filialdagi rahbar — guruhlarni tahrirlash ruxsati
(`groups.change`) bor faol xodim. «Maktab egasi» va superuser olmaydi (hamma filial — kuniga o'nlab xabar bo'lardi).
Har odamga kuniga bitta bildirishnoma (bir nechta guruh bo'lsa, ro'yxat bilan). Telegram'ga ulangan rahbarga Telegram'da ham.
Bir guruh × tugash sanasi × kun bir marta yuboriladi (`StageReminder`), buyruq qayta ishlasa takrorlanmaydi.
"""
from collections import defaultdict

from django.db import IntegrityError, transaction
from django.utils import timezone

from academics import stages
from academics.models import Teaching

from . import services
from .models import StageReminder

DAYS = (14, 10, 5, 3, 0)


def left_text(n):
    return 'bugun tugaydi' if n == 0 else f'{n} kun qoldi'


def due_groups(today):
    """[(guruh, tugash sanasi, qolgan kun)] — bugun eslatiladiganlar (yakunlash tasdiqlanganlar emas)."""
    out = []
    for g in stages.center_groups().filter(level__isnull=False, stage_started_on__isnull=False):
        end = stages.ends_on(g)
        if end is None:
            continue
        n = (end - today).days
        if n in DAYS:
            out.append((g, end, n))
    return out


def leaders_by_branch(branch_ids):
    """{filial_id: [rahbar foydalanuvchilar]} — `groups.change` ruxsati bor faol xodimlar (egasiz)."""
    from panel.models import StaffProfile
    out = defaultdict(list)
    for p in (StaffProfile.objects.filter(is_active=True, user__is_active=True, user__is_superuser=False,
                                          position__is_owner=False, user__branches__in=branch_ids)
              .select_related('user', 'position').distinct()):
        if 'groups.change' not in (p.perms or []):
            continue
        for b in p.user.branches.filter(pk__in=branch_ids).values_list('pk', flat=True):
            out[b].append(p.user)
    return out


def send_due(today=None, dry=False):
    """Bugungi eslatmalarni yuboradi. (guruhlar soni, xabar olgan odamlar soni)."""
    today = today or timezone.localdate()
    due = []
    for g, end, n in due_groups(today):
        if StageReminder.objects.filter(group=g, ends_on=end, days_left=n).exists():
            continue
        due.append((g, end, n))
    if not due:
        return 0, 0
    leaders = leaders_by_branch({g.branch_id for g, _, _ in due})
    teachers = defaultdict(list)
    for t in Teaching.objects.filter(group__in=[g for g, _, _ in due], teacher__is_active=True).select_related('teacher'):
        teachers[t.group_id].append(t.teacher)
    per_user = defaultdict(lambda: {'user': None, 'items': [], 'teacher': False})
    for g, end, n in due:
        for u in {x.pk: x for x in teachers[g.pk]}.values():
            e = per_user[u.pk]
            e['user'], e['teacher'] = u, True
            e['items'].append((g, end, n))
        for u in leaders.get(g.branch_id, []):
            e = per_user[u.pk]
            e['user'] = u
            if (g, end, n) not in e['items']:
                e['items'].append((g, end, n))
    if dry:
        return len(due), len(per_user)
    for g, end, n in due:
        try:
            with transaction.atomic():
                StageReminder.objects.create(group=g, ends_on=end, days_left=n)
        except IntegrityError:
            pass
    from tgbot.services import esc, notify
    for e in per_user.values():
        items = sorted(e['items'], key=lambda x: (x[2], x[0].name))
        if len(items) == 1:
            g, end, n = items[0]
            title = f'⏳ {g.name}: bosqich {left_text(n)}'
            body = f'{g.level} · tugash sanasi {end:%d.%m.%Y}. Natijalarni belgilab, rahbarga yuboring.'
            url = f'/ustoz/bosqich/{g.pk}/' if e['teacher'] else '/panel/sinflar/bosqichlar/'
        else:
            title = f'⏳ {len(items)} ta guruhda bosqich tugayapti'
            body = '\n'.join(f'{g.name} — {left_text(n)} ({end:%d.%m})' for g, end, n in items)
            url = '/ustoz/' if e['teacher'] else '/panel/sinflar/bosqichlar/'
        services.send([e['user']], title, body, url, tag=f'bosqich-{today:%Y%m%d}', wait=True)      # cron: fon oqimi o'lib qolmasin
        if not e['teacher']:            # ustozlar Telegram botiga ulanmaydi; rahbar ulangan bo'lsa — u yerga ham
            notify([e['user']], f'<b>{esc(title)}</b>\n{esc(body)}', url, wait=True)
    return len(due), len(per_user)
