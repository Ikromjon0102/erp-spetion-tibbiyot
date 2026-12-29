"""Ketmagan SMS'lar (foydalanuvchi, 29.12): yuborgan odamning o'ziga xabar boradi, ko'rib, qayta yuborishni o'zi bosadi.

Ikki xil: «ketmagan» — Eskiz'ga yetib bormagan (qayta yuborsa bo'ladi); «rad etilgan» — Eskiz qabul qilib, keyin yetkazmagan
(provider_id bor; qayta yuborish pulni kuydiradi, shuning uchun faqat ko'rsatiladi).
"""
import secrets
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import SmsMessage, SmsTemplate
from .services import placeholders

KEEP_DAYS = 3                    # shundan eski ro'yxatda ko'rinmaydi (qarz eslatmasi eskiradi)
NOTIFY_FROM, NOTIFY_TO = 8, 21   # Toshkent vaqti: tunda bezovta qilinmaydi, ertalab boradi
SETTLE_MINUTES = 30              # Eskiz javobi shuncha kutiladi — bitta partiya uchun bitta xabar


def _open():
    return SmsMessage.objects.filter(status=SmsMessage.Status.FAILED, handled_at__isnull=True,
                                     created_at__gte=timezone.now() - timedelta(days=KEEP_DAYS))


def failed_for(user):
    """Shu odam yuborgan ketmagan SMS'lar, hozir ko'ra oladigan filiallari bo'yicha."""
    from org.scope import branch_ids
    qs = _open().filter(created_by=user)
    ids = branch_ids(user)
    return qs if ids is None else qs.filter(Q(branch_id__in=ids) | Q(branch__isnull=True))


def count_for(user):
    return failed_for(user).count()


def close_replaced(rows, template):
    """Shu matn shu telefonga qayta yuborilyapti — oldingi ketmaganlari ro'yxatdan chiqadi."""
    if template is None or not rows:
        return
    per_child = bool(placeholders(template.text) & {'ism', 'summa'})
    keys = {(p, s.pk if per_child and s else None) for p, _, s, _ in rows}
    old = _open().filter(template=template).values_list('pk', 'phone', 'student_id')
    ids = [pk for pk, phone, sid in old if (phone, sid if per_child else None) in keys]
    SmsMessage.objects.filter(pk__in=ids).update(handled_at=timezone.now())


def plan(user):
    """Qayta yuborish rejasi: {'rows' (queue uchun), 'by_template', 'ids', 'paid', 'repeat', 'off', 'rejected'}.
    Qarz eslatmasi bugungi qarz bo'yicha qayta tuziladi: to'lab bo'lganlarga ketmaydi, summa yangilanadi."""
    from billing.services import summaries_for
    from .campaign import MONTHS, REPEAT_HOURS
    from .services import money, render
    msgs = list(failed_for(user).select_related('template', 'student__user', 'student__branch__organization', 'branch').order_by('created_at', 'pk'))
    out = {'rows': [], 'by_template': {}, 'paid': 0, 'repeat': 0, 'off': 0, 'left': 0, 'rejected': [m for m in msgs if m.provider_id],
           'ids': [m.pk for m in msgs if not m.provider_id]}
    msgs = [m for m in msgs if not m.provider_id]
    need = {m.student_id for m in msgs if m.student_id and m.template and
            (m.template.kind == SmsTemplate.Kind.DEBT or 'summa' in placeholders(m.template.text))}
    debts = {k: v['debt'] for k, v in summaries_for(user, need).items()} if need else {}
    recent = set(SmsMessage.objects.filter(template__in={m.template_id for m in msgs if m.template_id},
                                           created_at__gte=timezone.now() - timedelta(hours=REPEAT_HOURS))
                 .exclude(status=SmsMessage.Status.FAILED).values_list('template_id', 'phone', 'student_id'))
    recent_any = {(t, p) for t, p, _ in recent}
    seen = set()
    for m in msgs:
        t, s = m.template, m.student
        if t is None or not t.is_active:
            out['off'] += 1
            continue
        if s and not s.user.is_active:
            out['left'] += 1
            continue
        if s and t.kind == SmsTemplate.Kind.DEBT and debts.get(s.pk, 0) <= 0:
            out['paid'] += 1
            continue
        per_child = bool(placeholders(t.text) & {'ism', 'summa'})
        key = (t.pk, m.phone, m.student_id if per_child else None)
        if key in seen:
            continue
        seen.add(key)
        if ((t.pk, m.phone, m.student_id) in recent) if per_child else ((t.pk, m.phone) in recent_any):
            out['repeat'] += 1
            continue
        text = m.text
        if s:
            text = render(t, ism=f'{s.user.last_name} {s.user.first_name}'.strip(), summa=money(debts.get(s.pk, 0)),
                          oy=MONTHS[timezone.localdate().month], tashkilot=s.branch.organization.name if s.branch_id else '')
        out['rows'].append((m.phone, text, s, m.branch))
        out['by_template'].setdefault(t, []).append(out['rows'][-1])
    return out


def resend(user):
    """Qayta navbatga qo'yadi. Tugma ikki marta bosilsa ham bir marta ketadi. -> SMS soni"""
    from accounts.models import User
    from .services import queue
    with transaction.atomic():
        list(User.objects.select_for_update().filter(pk=user.pk).values_list('pk', flat=True))     # shu odamning ikkinchi bosishi kutadi
        data = plan(user)
        SmsMessage.objects.filter(pk__in=data['ids']).update(handled_at=timezone.now())
        n = 0
        for template, rows in data['by_template'].items():
            n += queue(rows, template, by=user, batch=secrets.token_hex(5))
    return n


def close(user):
    return failed_for(user).update(handled_at=timezone.now())


def notify_senders(now=None):
    """Cron (har daqiqa): partiyasi tugagan, ketmagan SMS'i bor odamlarga bitta xabar — brauzer bildirishnomasi va (ulangan bo'lsa) Telegram."""
    from accounts.models import User
    from panel.access import can
    from push import services as push
    from tgbot import services as telegram
    now = now or timezone.now()
    if not NOTIFY_FROM <= timezone.localtime(now).hour < NOTIFY_TO:
        return 0
    fresh = _open().filter(notified_at__isnull=True, created_by__isnull=False)
    told = 0
    for uid in list(fresh.order_by().values_list('created_by', flat=True).distinct()):
        busy = SmsMessage.objects.filter(created_by_id=uid, created_at__gte=now - timedelta(days=1)).filter(
            Q(status=SmsMessage.Status.QUEUED) |
            Q(status=SmsMessage.Status.SENT, sent_at__gte=now - timedelta(minutes=SETTLE_MINUTES)))
        if busy.exists():                        # hali yuborilyapti yoki Eskiz javobi kutilyapti
            continue
        n = fresh.filter(created_by_id=uid).update(notified_at=now)          # avval belgilanadi — takror xabar ketmasin
        user = User.objects.get(pk=uid)
        if not n or not can(user, 'sms.send'):
            continue
        path = '/panel/sms/ketmagan/'
        push.send([user], f'{n} ta SMS ketmadi', "Bosing, ko'rib chiqing va qayta yuboring.", url=path, tag='sms-ketmadi', wait=True)
        telegram.notify([user], f"❗ Siz yuborgan <b>{n} ta SMS</b> ketmadi. Ko'rib chiqing va qayta yuboring.", path, wait=True)
        told += 1
    return told
