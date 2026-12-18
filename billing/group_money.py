"""Guruh va ustoz bo'yicha oy puli (founder, 18.12: oylik berishdan oldin — kimning nechta o'quvchisi, nechtasi qancha to'ladi).

- A'zolar: guruhning faol o'quvchilari (asosiy + chiqmagan qo'shimcha).
- Kutilgan: shu oyning bekor qilinmagan hisoblari (asosiy hisob — asosiy guruhniki, qo'shimcha — o'z guruhiniki).
- Yig'ildi: shu oy (to'lov sanasi bo'yicha) qilingan, bekor qilinmagan to'lovlar. To'lov qaysi kassaga (filialga) tushgan bo'lsa,
  o'quvchining o'sha filialdagi guruhlariga, shu oy hisoblari ulushida bo'linadi (hisob yo'q bo'lsa — teng).
  Oylik (foiz) ham shu raqamdan hisoblanadi (`finance.payroll.percent_base`)."""
from collections import defaultdict
from decimal import Decimal

from academics.models import Enrollment, Group, Teaching
from accounts.models import Student
from billing.models import Charge, Payment

ZERO = Decimal(0)


def _members(group_ids):
    out = defaultdict(set)
    for gid, sid in Student.objects.filter(group_id__in=group_ids, user__is_active=True).values_list('group_id', 'pk'):
        out[gid].add(sid)
    for gid, sid in Enrollment.objects.filter(group_id__in=group_ids, left_on__isnull=True, student__user__is_active=True) \
            .values_list('group_id', 'student_id'):
        out[gid].add(sid)
    return out


def group_money(group_ids, month):
    """{guruh: {'members': n, 'paid': n, 'expected': so'm, 'collected': so'm, 'paid_ids': set}}"""
    group_ids = set(group_ids)
    month = month.replace(day=1)
    members = _members(group_ids)
    student_ids = set().union(*members.values()) if members else set()
    out = {g: {'members': len(members.get(g, ())), 'paid': 0, 'expected': ZERO, 'collected': ZERO, 'paid_ids': set()} for g in group_ids}
    if not student_ids:
        return out
    students = {s['pk']: s for s in Student.objects.filter(pk__in=student_ids).values('pk', 'group_id', 'branch_id')}
    branch_of = dict(Group.objects.filter(pk__in=set(g for s in students.values() for g in [s['group_id']] if g)
                                          | group_ids).values_list('pk', 'branch_id'))
    # o'quvchining shu oy hisoblari: {o'quvchi: {guruh: summa}}
    charges = defaultdict(lambda: defaultdict(lambda: ZERO))
    for sid, gid, amount in Charge.objects.filter(student_id__in=student_ids, month=month, cancelled=False) \
            .values_list('student_id', 'group_id', 'amount'):
        g = gid or students[sid]['group_id']
        if g:
            charges[sid][g] += Decimal(amount)
            if g in out and sid in members.get(g, ()):
                out[g]['expected'] += Decimal(amount)
    extra_groups = defaultdict(set)
    for sid, gid in Enrollment.objects.filter(student_id__in=student_ids, left_on__isnull=True).values_list('student_id', 'group_id'):
        extra_groups[sid].add(gid)
    for gid, br in Group.objects.filter(pk__in=set(g for v in extra_groups.values() for g in v)).values_list('pk', 'branch_id'):
        branch_of.setdefault(gid, br)
    for sid, b, amount in Payment.objects.filter(student_id__in=student_ids, voided=False, paid_on__year=month.year,
                                                 paid_on__month=month.month).values_list('student_id', 'branch_id', 'amount'):
        s = students[sid]
        b = b or s['branch_id']
        mine = ({s['group_id']} if s['group_id'] else set()) | extra_groups.get(sid, set())
        here = [g for g in mine if branch_of.get(g) == b] or [g for g in mine if g == s['group_id']] or list(mine)
        if not here:
            continue
        weights = {g: charges[sid].get(g, ZERO) for g in here}
        total = sum(weights.values())
        for g in here:
            share = (weights[g] / total) if total > 0 else Decimal(1) / len(here)
            if g in out and sid in members.get(g, ()):
                out[g]['collected'] += Decimal(amount) * share
                out[g]['paid_ids'].add(sid)
    for v in out.values():
        v['paid'] = len(v['paid_ids'])
        v['collected'] = v['collected'].quantize(Decimal(1))
    return out


def teacher_money(group_ids, money):
    """[{'teacher', 'groups', 'students', 'paid', 'expected', 'collected'}] — ustoz bo'yicha (bir guruhda bir nechta ustoz
    bo'lsa, guruh puli ular o'rtasida teng bo'linadi — oylikdagi kabi). Kamayish tartibida (yig'ilgan bo'yicha)."""
    per_group = defaultdict(list)
    for gid, tid in Teaching.objects.filter(group_id__in=group_ids, teacher__isnull=False).values_list('group_id', 'teacher_id').distinct():
        if tid not in per_group[gid]:
            per_group[gid].append(tid)
    rows = {}
    members = _members(group_ids)
    for gid, tids in per_group.items():
        m = money.get(gid)
        if m is None:
            continue
        for tid in tids:
            r = rows.setdefault(tid, {'groups': 0, 'students': set(), 'paid': set(), 'expected': ZERO, 'collected': ZERO})
            r['groups'] += 1
            r['students'] |= members.get(gid, set())
            r['paid'] |= m['paid_ids']
            r['expected'] += m['expected'] / len(tids)
            r['collected'] += m['collected'] / len(tids)
    from accounts.models import User
    names = {u.pk: u for u in User.objects.filter(pk__in=rows)}
    out = [{'teacher': names[t], 'groups': r['groups'], 'students': len(r['students']), 'paid': len(r['paid'] & r['students']),
            'expected': r['expected'].quantize(Decimal(1)), 'collected': r['collected'].quantize(Decimal(1))} for t, r in rows.items()]
    return sorted(out, key=lambda r: (-r['collected'], r['teacher'].last_name))
