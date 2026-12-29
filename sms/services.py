"""SMS navbati: kimga, qaysi matn, nechta qism; yuborish (fon oqimi + cron `send_sms`) va yetkazilganini tekshirish."""
import logging
import math
import re
import threading
import time
from datetime import timedelta

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from . import eskiz
from .models import SmsMessage

log = logging.getLogger(__name__)

MAX_TRIES = 3
DELIVERED = {'DELIVRD', 'DELIVERED'}            # Eskiz «DELIVERED» qaytaradi (18.12 sinovi)
FAILED = {'UNDELIV', 'UNDELIVERED', 'REJECTD', 'REJECTED', 'EXPIRED', 'DELETED', 'UNKNOWN', 'FAILED', 'NACK'}


def normalize_phone(raw):
    """'+998 90 123-45-67', '901234567' -> '998901234567'; noto'g'ri bo'lsa ''."""
    digits = re.sub(r'\D', '', raw or '')
    if len(digits) == 9:
        digits = '998' + digits
    return digits if len(digits) == 12 and digits.startswith('998') else ''


def parts(text):
    """Nechta SMS bo'ladi: lotin (GSM) — 160 / 153, kirill va boshqa belgilar — 70 / 67."""
    gsm = all(ord(c) < 128 for c in text)
    one, many = (160, 153) if gsm else (70, 67)
    return 1 if len(text) <= one else math.ceil(len(text) / many)


def money(value):
    return f'{int(value):,}'.replace(',', ' ')


class _Safe(dict):
    def __missing__(self, key):
        return '{' + key + '}'


def render(template, **values):
    return template.text.format_map(_Safe({k: v for k, v in values.items() if v is not None})).strip()


def placeholders(text):
    return set(re.findall(r'\{(\w+)\}', text))


def sent_today():
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return SmsMessage.objects.filter(created_at__gte=start).count()


def daily_limit():
    return int(getattr(settings, 'SMS_DAILY_LIMIT', 3000))


def queue(rows, template, by=None, batch=''):
    """rows: [(telefon, matn, o'quvchi|None, filial|None)] -> yozilgan SmsMessage soni."""
    objs = [SmsMessage(phone=p, text=t, template=template, student=s, branch=b, parts=parts(t), created_by=by, batch=batch)
            for p, t, s, b in rows]
    from .failed import close_replaced
    close_replaced(rows, template)               # shu odamlarga oldin ketmagani — endi hal bo'ldi
    SmsMessage.objects.bulk_create(objs)
    if objs:
        kick()
    return len(objs)


def _send_one(msg):
    try:
        pid = eskiz.send(msg.phone, msg.text, ref=str(msg.pk))
    except eskiz.EskizError as e:
        text = str(e)
        attempts = msg.attempts + 1
        temporary = "ulanib bo'lmadi" in text.lower()
        if temporary and attempts < MAX_TRIES:
            SmsMessage.objects.filter(pk=msg.pk).update(attempts=attempts, error=text[:300],
                                                        next_at=timezone.now() + timedelta(minutes=5 * attempts))
        else:
            SmsMessage.objects.filter(pk=msg.pk).update(attempts=attempts, error=text[:300], status=SmsMessage.Status.FAILED)
        return False
    SmsMessage.objects.filter(pk=msg.pk).update(status=SmsMessage.Status.SENT, provider_id=pid, sent_at=timezone.now(),
                                                attempts=msg.attempts + 1, error='')
    return True


def send_pending(budget=240):
    """Navbatdagilarni yuboradi (bir vaqtda bitta jarayon). -> (yuborildi, xato)."""
    if not eskiz.configured():
        return 0, 0
    from django.core.cache import cache
    if not cache.add('sms-sending', 1, budget + 30):
        return 0, 0
    ok = bad = 0
    end = time.monotonic() + budget
    try:
        while time.monotonic() < end:
            msg = SmsMessage.objects.filter(status=SmsMessage.Status.QUEUED, next_at__lte=timezone.now()).order_by('next_at', 'pk').first()
            if msg is None:
                break
            if _send_one(msg):
                ok += 1
            else:
                bad += 1
                if 'eskiz sozlanmagan' in (SmsMessage.objects.get(pk=msg.pk).error or '').lower():
                    break
            time.sleep(0.05)
    finally:
        cache.delete('sms-sending')
    return ok, bad


def check_delivery(limit=200):
    """So'nggi 2 kunda yuborilganlarning yetkazilganini Eskiz'dan so'raydi."""
    if not eskiz.configured():
        return 0
    n = 0
    for msg in SmsMessage.objects.filter(status=SmsMessage.Status.SENT, sent_at__gte=timezone.now() - timedelta(days=2),
                                         sent_at__lte=timezone.now() - timedelta(minutes=2)).exclude(provider_id='')[:limit]:
        try:
            st = eskiz.status(msg.provider_id)
        except eskiz.EskizError:
            break
        if not st or (st == msg.provider_status and msg.status != SmsMessage.Status.SENT):
            continue
        new = SmsMessage.Status.DELIVERED if st in DELIVERED else SmsMessage.Status.FAILED if st in FAILED else SmsMessage.Status.SENT
        SmsMessage.objects.filter(pk=msg.pk).update(provider_status=st, status=new)
        n += 1
    return n


def _thread():
    try:
        send_pending()
    except Exception:
        log.exception('SMS navbati xatosi')
    finally:
        close_old_connections()


def kick():
    if getattr(settings, 'SMS_BACKGROUND', True):
        transaction.on_commit(lambda: threading.Thread(target=_thread, daemon=True).start())
