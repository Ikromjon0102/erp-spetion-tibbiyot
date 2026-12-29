"""Yordamchi hisobotlari. Faqat o'qiydi; raqamlar saytdagi tayyor funksiyalardan olinadi (panel bilan bir xil chiqishi uchun).

Har funksiya oddiy dict qaytaradi (tugma — `render`, AI — JSON). O'quvchi faqat id bilan yuradi, ismi render paytida qo'yiladi:
AI'ga ism bormaydi.
"""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Avg, Count, Max, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from accounts.models import Student
from billing.models import Charge, Payment
from billing.services import first_of_month, summaries_for
from org.holidays import holiday_on
from org.scope import scope_by_branch, scope_students
from panel.views_core import real_students
from tgbot.services import esc

from .access import orgs, scoped

RISK_MIN = 3                 # shuncha ball va undan ko'p — ro'yxatga tushadi
MAX_LIST = 15


def each_org(user, org_name=None):
    for org, ids in orgs(user):
        if not org_name or org.label == org_name:
            yield org, ids, scoped(user, ids)


def _payments(u, ids, **flt):
    """Kassaga tushgan to'lovlar (ketgan o'quvchiniki ham) — to'lov tushgan filial bo'yicha, `owner_stats` bilan bir xil."""
    mine = scope_students(Student.objects.exclude(user__username__startswith='sinov_'), u).values('pk')
    return (Payment.objects.filter(voided=False, student__in=mine, **flt)
            .annotate(_b=Coalesce('branch_id', 'student__branch_id')).filter(_b__in=ids))


def last_workday(today):
    """Kechagi kun; yakshanba bo'lsa — shanba."""
    d = today - timedelta(days=1)
    return d - timedelta(days=1) if d.weekday() == 6 else d


def day(user, on=None, org_name=None, until=None):
    """Bir kunlik holat. `until` — tushum shu kungacha qo'shiladi (dushanba xulosasida yakshanba ham kirsin)."""
    from access.models import Device
    from access.services import scans_on
    from finance.models import Expense
    from panel.attendance_control import build as lessons
    from panel.center_attendance import day_summary
    now = timezone.localtime()
    today = now.date()
    on = on or today
    rows = []
    for org, ids, u in each_org(user, org_name):
        active = real_students(u)
        total = active.count()
        if not total:
            continue
        r = {'tashkilot': org.label, 'oquvchi': total, 'keldi': None, 'kelmadi': None, 'olinmagan_davomat': None}
        holiday = holiday_on(org, on)
        r['dam_olish'] = holiday.name if holiday else 'Yakshanba' if on.weekday() == 6 else ''
        if not r['dam_olish']:
            if org.kind == 'center':
                c = day_summary(u, on, today)
                r['darsi_bor'], r['keldi'], r['kelmadi'], r['sababli'] = c['students'], c['came'], c['absent'], c['excused']
            elif Device.objects.filter(branch_id__in=ids, is_active=True).exists():
                present = active.filter(pk__in=scans_on(on).values('student_id')).count()
                r['keldi'], r['kelmadi'] = present, total - present
                if present * 20 < total and (on < today or now.hour >= 10):
                    r['eslatma'] = "Deyarli hech kim kelmagan. Ta'til bo'lsa, u saytdagi «Dam olish kunlari»ga yozilmagan."
            if org.kind != 'kindergarten':
                ls = lessons(u, on, on, now)
                r['olinmagan_davomat'], r['dars'] = ls['missing'], ls['total']
        p = _payments(u, ids, paid_on__gte=on, paid_on__lte=until or on).aggregate(s=Sum('amount'), n=Count('pk'))
        r['tushum'], r['tolov_soni'] = int(p['s'] or 0), p['n']
        r['xarajat'] = int(scope_by_branch(Expense.objects.filter(date__gte=on, date__lte=until or on), u).aggregate(s=Sum('amount'))['s'] or 0)
        r['yangi_oquvchi'] = active.filter(joined_on=on).count()
        r['ketgan_oquvchi'] = scope_students(Student.objects.filter(left_at=on, user__is_active=False), u).count()
        rows.append(r)
    return {'hisobot': 'kun', 'sana': on.isoformat(), 'tashkilotlar': rows,
            'jami_tushum': sum(r['tushum'] for r in rows), 'jami_xarajat': sum(r['xarajat'] for r in rows)}


def month(user, on=None, org_name=None):
    """Oylik tushum rejaga nisbatan — founder sahifasidagi hisobning o'zi (`panel/owner_stats.py`)."""
    from panel.owner_stats import build_report
    today = timezone.localdate()
    ids = [b for _, i, _ in each_org(user, org_name) for b in i]
    rep = build_report(scoped(user, ids) if org_name else user, on or today, today)

    def pack(name, t):
        return {'tashkilot': name, 'reja': int(t['expected']), 'tushum': int(t['income_m']), 'shu_oy_uchun': int(t['inc_this']),
                'eski_qarzdan': int(t['inc_old']), 'oldindan': int(t['inc_ahead']), 'shu_oydan_tolanmagan': int(t['left']),
                'foiz': t['pct'], 'xarajat': int(t['expense_m']), 'foyda': int(t['profit_m'])}
    rows = []
    for o in rep['orgs']:
        row = pack(o['org'].label, o['total'])
        if o['multi']:
            row['filiallar'] = [{**pack(r['branch'].name, r)} for r in o['rows']]
        rows.append(row)
    return {'hisobot': 'oy', 'oy': rep['month'].strftime('%Y-%m'), 'tashkilotlar': rows, 'jami': pack('Jami', rep['grand'])}


def debtors(user, org_name=None, limit=5):
    """Muddati o'tgan qarzlar: jami va eng kattalari (faol o'quvchilar)."""
    limit = max(1, min(int(limit), MAX_LIST))
    rows = []
    for org, ids, u in each_org(user, org_name):
        info = dict(real_students(u).values_list('pk', 'group__name'))
        debts = {sid: s['overdue'] for sid, s in summaries_for(u, info).items() if s['overdue'] > 0}
        if not info:
            continue
        top = sorted(debts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
        rows.append({'tashkilot': org.label, 'qarzdor': len(debts), 'qarz': int(sum(debts.values(), Decimal(0))),
                     'eng_katta': [{'oquvchi': sid, 'guruh': info[sid] or '', 'qarz': int(v)} for sid, v in top]})
    return {'hisobot': 'qarz', 'tashkilotlar': rows, 'jami_qarzdor': sum(r['qarzdor'] for r in rows), 'jami_qarz': sum(r['qarz'] for r in rows)}


def presence_days(students, today, back=60):
    """{o'quvchi: {sana: kelganmi}} — ustoz davomati va terminal birga. Terminaldan o'tgan kun — kelgan, ustoz «kelmadi» qo'ygan
    bo'lsa ham (2026-12-29: ro'yxatdagi 4 boladan 3 tasi aslida maktabda bo'lgan). To'liq sababli kun hisobga olinmaydi."""
    from access.models import AccessEvent
    from journal.models import Attendance
    start, out = today - timedelta(days=back), {}
    for sid, d, st in (Attendance.objects.filter(student__in=students, date__gte=start, date__lte=today)
                       .exclude(status=Attendance.Status.EXCUSED).values_list('student_id', 'date', 'status')):
        day = out.setdefault(sid, {})
        day[d] = day.get(d, False) or st != Attendance.Status.ABSENT
    for sid, d in (AccessEvent.objects.filter(student__in=students, occurred_at__date__gte=start, occurred_at__date__lte=today)
                   .values_list('student_id', 'occurred_at__date').distinct()):
        out.setdefault(sid, {})[d] = True
    return out


def risk(user, org_name=None, limit=5):
    """Ketib qolishi mumkin bo'lganlar: davomat, qarz va baho belgilaridan ball. Bu taxmin emas, tekshirish uchun belgi.

    Ketma-ket kelmagan 5+ kun — 2, 3–4 kun — 1; 30 kunda qoldirgani 40%+ — 2, 25%+ — 1; qarzi 2 oylik+ — 2, 1 oylik+ — 1;
    o'rtacha bahosi 0,7+ tushgan — 1. `RISK_MIN` balldan boshlab ro'yxatga tushadi; faqat qarz — belgi emas (kamida bitta o'qish belgisi kerak).
    """
    from journal.models import Grade
    from panel.student_lists import frozen
    limit = max(1, min(int(limit), MAX_LIST))
    today = timezone.localdate()
    since = today - timedelta(days=30)
    rows = []
    for org, ids, u in each_org(user, org_name):
        active = real_students(u)
        info = dict(active.exclude(pk__in=frozen(active, today).values('pk')).values_list('pk', 'group__name'))
        if not info:
            continue
        sub = active.values('pk')
        days = presence_days(sub, today)
        fees = dict(Charge.objects.filter(student__in=sub, cancelled=False).values('student_id').annotate(m=Max('amount')).values_list('student_id', 'm'))
        debt = summaries_for(u, info)
        q = Q(date__gte=since)
        gr = {g['student_id']: g for g in Grade.objects.filter(student__in=sub, date__gte=today - timedelta(days=90), date__lte=today)
              .values('student_id').annotate(new=Avg('score', filter=q), n1=Count('pk', filter=q), old=Avg('score', filter=~q), n0=Count('pk', filter=~q))}
        found = []
        for sid in info:
            pts, why = 0, []
            all_days = days.get(sid, {})
            n = 0
            for d in sorted(all_days, reverse=True):
                if all_days[d]:
                    break
                n += 1
            if n >= 3:
                pts += 2 if n >= 5 else 1
                why.append(f'{n} kun ketma-ket kelmagan')
            ds = {d: ok for d, ok in all_days.items() if d >= since}
            missed = sum(1 for ok in ds.values() if not ok)
            if len(ds) >= 6 and missed / len(ds) >= .25:
                pts += 2 if missed / len(ds) >= .4 else 1
                why.append(f'30 kunda {len(ds)} dars kunidan {missed} tasini qoldirgan')
            g = gr.get(sid)
            if g and g['n1'] >= 4 and g['n0'] >= 4 and g['old'] - g['new'] >= .7:
                pts += 1
                why.append(f"bahosi {g['old']:.1f} dan {g['new']:.1f} ga tushgan")
            if not why:
                continue
            over, fee = debt[sid]['overdue'], fees.get(sid) or 0
            if fee and over >= fee:
                pts += 2 if over >= 2 * fee else 1
                why.append(f"qarzi {money(over)} so'm")
            if pts >= RISK_MIN:
                found.append({'oquvchi': sid, 'guruh': info[sid] or '', 'ball': pts, 'sabab': why})
        found.sort(key=lambda r: (-r['ball'], r['oquvchi']))
        rows.append({'tashkilot': org.label, 'soni': len(found), 'royxat': found[:limit]})
    return {'hisobot': 'xavf', 'tashkilotlar': rows, 'jami': sum(r['soni'] for r in rows)}


def system(user):
    """Server va terminallar — faqat texnik admin (saytdagi «Tizim holati» sahifasi kabi)."""
    if not user.is_superuser:
        return {'hisobot': 'tizim', 'ruxsat': False}
    from ops.status import build
    s = build()
    return {'hisobot': 'tizim', 'ruxsat': True, 'umumiy': s['overall_label'], 'hammasi_joyida': s['overall'] not in ('warn', 'bad'),
            'muammolar': [{'bolim': sec['title'], 'nomi': r['name'], 'holat': r['value'], 'jiddiy': r['level'] == 'bad'}
                          for sec in s['sections'] for r in sec['rows'] if r['level'] in ('warn', 'bad')]}


# ---------------------------------------------------------------- matn

UZ_MONTHS = ['', 'yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']


def money(v):
    return f'{int(v):,}'.replace(',', ' ')


def names(ids):
    return {s.pk: s.user.get_full_name() or s.user.username for s in Student.objects.filter(pk__in=list(ids)).select_related('user')}


def _day(d, title):
    from datetime import date
    on = date.fromisoformat(d['sana'])
    out = [f'📊 <b>{title}, {on.day}-{UZ_MONTHS[on.month]}</b>']
    for r in d['tashkilotlar']:
        s = [f"\n<b>{esc(r['tashkilot'])}</b> ({r['oquvchi']} o'quvchi)"]
        if r['dam_olish']:
            s.append(f"🎉 Dam olish kuni: {esc(r['dam_olish'])}")
        elif r['keldi'] is not None:
            whom = f"Darsi bor {r['darsi_bor']} o'quvchidan k" if 'darsi_bor' in r else 'K'
            s.append(f"👥 {whom}eldi: {r['keldi']}, kelmadi: {r['kelmadi']}")
        if r.get('eslatma'):
            s.append(f"❗ {esc(r['eslatma'])}")
        elif r['olinmagan_davomat']:
            s.append(f"📝 Davomat olinmagan: {r['olinmagan_davomat']} ta dars ({r['dars']} tadan)")
        s.append(f"💰 Tushum: {money(r['tushum'])} so'm ({r['tolov_soni']} ta to'lov)")
        if r['xarajat']:
            s.append(f"💸 Xarajat: {money(r['xarajat'])} so'm")
        if r['yangi_oquvchi'] or r['ketgan_oquvchi']:
            s.append(f"➕ Yangi: {r['yangi_oquvchi']} · ➖ Ketgan: {r['ketgan_oquvchi']}")
        out.append('\n'.join(s))
    out.append(f"\n<b>Jami tushum: {money(d['jami_tushum'])} so'm</b>")
    return '\n'.join(out)


def _month(d):
    y, m = d['oy'].split('-')
    out = [f'💰 <b>Oylik tushum, {UZ_MONTHS[int(m)]} {y}</b>']
    for r in d['tashkilotlar'] + [d['jami']]:
        if not (r['reja'] or r['tushum'] or r['xarajat']):
            continue
        out.append(f"\n<b>{esc(r['tashkilot'])}</b>" + (f" — reja {r['foiz']}% yopildi" if r['foiz'] is not None else '') +
                   f"\nReja: {money(r['reja'])}\nKassaga tushdi: {money(r['tushum'])}" +
                   f"\n  shu oy uchun {money(r['shu_oy_uchun'])}, eski qarzdan {money(r['eski_qarzdan'])}, oldindan {money(r['oldindan'])}" +
                   f"\nShu oydan to'lanmagan: {money(r['shu_oydan_tolanmagan'])}\nXarajat: {money(r['xarajat'])}")
    return '\n'.join(out) + "\n\nSummalar so'mda."


def _debtors(d):
    who = names(x['oquvchi'] for r in d['tashkilotlar'] for x in r['eng_katta'])
    out = [f"🔴 <b>Muddati o'tgan qarz: {money(d['jami_qarz'])} so'm, {d['jami_qarzdor']} o'quvchi</b>"]
    for r in d['tashkilotlar']:
        out.append(f"\n<b>{esc(r['tashkilot'])}</b>: {r['qarzdor']} o'quvchi, {money(r['qarz'])} so'm")
        out += [f"{i}. {esc(who.get(x['oquvchi'], '—'))} ({esc(x['guruh'] or 'guruhsiz')}) — {money(x['qarz'])}" for i, x in enumerate(r['eng_katta'], 1)]
    return '\n'.join(out)


def _risk(d):
    who = names(x['oquvchi'] for r in d['tashkilotlar'] for x in r['royxat'])
    out = [f"⚠️ <b>Ketib qolishi mumkin: {d['jami']} o'quvchi</b>\nBu hukm emas: davomat, baho va qarzdagi belgilar. Ota-onasi bilan gaplashib ko'rish kerak."]
    for r in d['tashkilotlar']:
        out.append(f"\n<b>{esc(r['tashkilot'])}</b>: {r['soni']} o'quvchi")
        out += [f"{i}. {esc(who.get(x['oquvchi'], '—'))} ({esc(x['guruh'] or 'guruhsiz')}): {esc('; '.join(x['sabab']))}" for i, x in enumerate(r['royxat'], 1)]
    return '\n'.join(out)


def _system(d):
    if not d['ruxsat']:
        return "Tizim holati faqat texnik administratorga ko'rinadi."
    if d['hammasi_joyida']:
        return '🖥 <b>Tizim holati</b>\n✅ Hammasi joyida.'
    return '🖥 <b>Tizim holati</b>\n' + '\n'.join(
        f"{'🔴' if m['jiddiy'] else '🟡'} {esc(m['bolim'])} · {esc(m['nomi'])}: {esc(m['holat'])}" for m in d['muammolar'])


def render(d, title='Bugun'):
    return {'kun': lambda x: _day(x, title), 'oy': _month, 'qarz': _debtors, 'xavf': _risk, 'tizim': _system}[d['hisobot']](d)


def digest(user):
    """Ertalabki 08:00 xulosa — AI'siz, sayt o'zi hisoblaydi."""
    today = timezone.localdate()
    on = last_workday(today)
    m, q, x = month(user), debtors(user, limit=1), risk(user, limit=1)
    t = m['jami']
    parts = [f'☀️ <b>Assalomu alaykum! {today.day}-{UZ_MONTHS[today.month]} xulosasi</b>',
             render(day(user, on, until=today - timedelta(days=1)), 'Kecha' if on == today - timedelta(days=1) else 'Shanba va yakshanba'),
             f"📅 <b>{UZ_MONTHS[today.month].capitalize()} rejasi</b>: " + (f"{t['foiz']}% yopildi, " if t['foiz'] is not None else '') +
             f"{money(t['shu_oydan_tolanmagan'])} so'm to'lanmagan",
             f"🔴 Muddati o'tgan qarz: {money(q['jami_qarz'])} so'm ({q['jami_qarzdor']} o'quvchi)",
             f"⚠️ Ketib qolishi mumkin: {x['jami']} o'quvchi"]
    if user.is_superuser:
        s = system(user)
        parts.append('🖥 Tizim: ' + ('hammasi joyida' if s['hammasi_joyida'] else f"{len(s['muammolar'])} ta ogohlantirish, «Tizim holati» tugmasini bosing"))
    return '\n\n'.join(parts)
