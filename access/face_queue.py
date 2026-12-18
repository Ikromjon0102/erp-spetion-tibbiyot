"""Rasmlarni gateway'dagi terminallarga yuborish navbati (2026-12-07).

Nega navbat: terminal rasmni maktab internetidan o'zi yuklab oladi — bitta rasm bir necha soniyadan 45 soniyagacha, internet
uzilsa `urlDownloadFail`. So'rov kutib turmaydi: FaceTask yoziladi, fon oqimi (`kick`) yuboradi, o'tmaganini keyinroq qayta
uradi. Fon oqimi server qayta yuklanganda o'ladi — cron'dagi `manage.py face_queue` navbatni davom ettiradi.

Rasm yuborish hech kimni o'chirmaydi. Terminaldan olib tashlash — alohida navbat (FaceRemoval, `release`): faqat xodim/ustoz panelda
o'chirilganda, nofaol qilinganda, rasmi o'chirilganda yoki filialdan olinganda, aniq shu odamning raqami bo'yicha (2026-12-08).
Chiqib ketgan o'quvchilar hozircha olib tashlanmaydi."""
import logging
import threading
import time
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import close_old_connections, transaction
from django.db.models import Q
from django.utils import timezone

from accounts.photos import photo_bytes

from .face_status import current_digest
from .gateway import GatewayAdmin, GatewayClient
from .hikvision import DeviceError
from .models import AccessAlias, Device, FaceRemoval, FaceSync, FaceTask
from .sync import _digest, _display_name, eligible_users

log = logging.getLogger(__name__)

BUSY_SECONDS = 240          # bitta yuborish shundan uzoq cho'zilmaydi (so'rov 45 s, ko'pi bilan 3–4 so'rov)
GIVE_UP_HOURS = 24          # internet/terminal yo'q bo'lsa, shuncha vaqt uriniladi
REFUSED_TRIES = 3           # terminal rasmni o'zi rad etsa (yuz aniq emas va h.k.)
OFFLINE_PAUSE = 120         # terminal offline: shu terminal navbati shuncha soniya kutadi
AUTH_PAUSE = 1800           # gateway paroli noto'g'ri: qayta-qayta urinish gateway admin'ni bloklaydi
REMOVE_DAYS = 30            # terminaldan olib tashlashga shuncha kun uriniladi
# checkTheImageServerConfiguration — terminal 7091 dan rasm ololmadi (maktab IP'si almashib, firewall hali yangilanmagan;
# deploy/hikgw/hikgw_fw.py bir daqiqada ochadi) — rasmning aybi emas, qayta uriniladi (2026-12-18)
TEMPORARY = ("ulanib bo'lmadi", 'urldownloadfail', 'timeout', 'busy', 'network', 'checktheimageserverconfiguration')


def client_for(device):
    return GatewayClient(settings.HIKGW_URL, settings.HIKGW_USER, settings.HIKGW_PASS, device.gateway_id)


def gateway_devices(qs=None):
    qs = Device.objects.all() if qs is None else qs
    return [d for d in qs.filter(is_active=True).exclude(gateway_id='').select_related('branch') if d.via_gateway]


def online_map():
    """{devIndex: True/False} — gateway'dagi terminallar holati (20 soniya keshlanadi); gateway javob bermasa — bo'sh."""
    if not settings.HIKGW_PASS:
        return {}
    value = cache.get('hikgw-online')
    if value is None:
        try:
            value = {d['devIndex']: d['online'] for d in GatewayAdmin(settings.HIKGW_URL, settings.HIKGW_USER, settings.HIKGW_PASS).devices()}
        except DeviceError:
            value = {}
        cache.set('hikgw-online', value, 20)
    return value


# ---- kim yuborilishi kerak -------------------------------------------------------------------------------------------------

def plan(devices, pks=None):
    """[(qurilma, {user_id: User} — shu terminalga yuborsa bo'ladiganlar, {user_id} — hozirgi rasmi hali yetmaganlar)]"""
    digests, out = {}, []
    for d in devices:
        people = {u.pk: u for u in eligible_users(d, pks=pks)}
        done = dict(FaceSync.objects.filter(device=d, ok=True, user__in=list(people)).values_list('user_id', 'digest'))
        missing = set()
        for pk, u in people.items():
            if pk not in digests:
                digests[pk] = current_digest(u)
            if digests[pk] and done.get(pk) != digests[pk]:
                missing.add(pk)
        out.append((d, people, missing))
    return out


def enqueue(device, pks, by=None):
    """Navbatga qo'shadi (bor bo'lsa — urinishlar boshidan, darhol). Nechta vazifa yozilgani."""
    pks, now = list(pks), timezone.now()
    if not pks:
        return 0
    FaceTask.objects.filter(device=device, user__in=pks).update(attempts=0, next_at=now, created_at=now, error='')
    FaceTask.objects.bulk_create([FaceTask(device=device, user_id=pk, created_by=by) for pk in pks], ignore_conflicts=True)
    return len(pks)


def send(devices, pks=None, by=None):
    """Panel tugmasi. `pks` berilmasa — yetmaganlarning hammasi. Tanlanganlardan qaysi terminalga yetmagan bo'lsa, faqat
    o'shanga; hammasida bor deb yozilgan bo'lsa (terminal tanimayapti, qo'lda o'chirilgan) — hammasiga qaytadan.
    (odamlar soni, vazifalar soni) qaytaradi."""
    todo = plan(devices, pks)
    behind = {pk for _, _, missing in todo for pk in missing}
    people, tasks = set(), 0
    for d, can, missing in todo:
        chosen = missing if pks is None else missing | (set(can) - behind)
        tasks += enqueue(d, chosen, by)
        people |= chosen
    if tasks:
        kick()
    return len(people), tasks


def enqueue_pending(only_user_id=None):
    """Rasm yuklanganda va hokazo: gateway'dagi terminallarga yetmaganlarni navbatga qo'yadi. So'rovni hech qachon buzmaydi."""
    try:
        devices = gateway_devices()
        tasks = sum(enqueue(d, missing) for d, _, missing in plan(devices, None if only_user_id is None else [only_user_id])) if devices else 0
    except Exception:
        log.exception('Rasm navbatiga qo\'yishda xato')
        return
    if tasks:
        kick()


def summary(devices):
    """Panel uchun navbat holati: nechta vazifa/odam qoldi, hozir kim yuborilyapti, oxirgi xato."""
    tasks = list(FaceTask.objects.filter(device__in=devices).select_related('device', 'user'))
    now = timezone.now()
    busy = next((t for t in tasks if t.busy_until and t.busy_until > now), None)
    bad = next((t for t in tasks if t.error), None)
    off = list(FaceRemoval.objects.filter(device__in=devices).select_related('device'))
    bad_off = next((r for r in off if r.error), None)
    error = f'{_display_name(bad.user)} ({bad.device.name}): {bad.error}' if bad else ''
    if not error and bad_off:
        error = f"{bad_off.name}ni olib tashlash ({bad_off.device.name}): {bad_off.error}"
    return {'left': len(tasks) + len(off), 'people': len({t.user_id for t in tasks}) + len({r.employee_no for r in off}),
            'busy': f'{_display_name(busy.user)} → {busy.device.name}' if busy else '', 'error': error}


# ---- terminaldan olib tashlash ------------------------------------------------------------------------------------------------

def release(user, branch_ids=(), gone=False):
    """Odam endi bo'lmasligi kerak bo'lgan terminallardan olib tashlashni navbatga qo'yadi; nechta terminal ekanini qaytaradi.
    Qaraladigan terminallar: rasmi yuborilganlari va `branch_ids` filiallari. `gone` — hisob hozir butunlay o'chiriladi."""
    emp, count = user.device_id, 0
    if not emp:
        return 0
    synced = dict(FaceSync.objects.filter(user=user).values_list('device_id', 'employee_no'))
    aliases = set(AccessAlias.objects.filter(access_id=emp).values_list('employee_no', flat=True))   # eski raqami bilan turgan bo'lishi mumkin
    for d in gateway_devices():
        if d.pk not in synced and d.branch_id not in branch_ids:
            continue
        if not gone and eligible_users(d, pks=[user.pk]):       # bu yerda qoladi
            continue
        FaceTask.objects.filter(device=d, user=user).delete()
        now = timezone.now()
        for no in {emp, synced.get(d.pk) or emp} | aliases:
            FaceRemoval.objects.update_or_create(device=d, employee_no=no, defaults={
                'name': _display_name(user)[:200], 'created_at': now, 'next_at': now, 'attempts': 0, 'error': ''})
        count += 1
    if count:
        kick()
    return count


def _claim_removal():
    now = timezone.now()
    free = Q(busy_until__isnull=True) | Q(busy_until__lte=now)
    r = FaceRemoval.objects.filter(free, next_at__lte=now).select_related('device').first()
    if r and FaceRemoval.objects.filter(free, pk=r.pk).update(busy_until=now + timedelta(seconds=BUSY_SECONDS)):
        return r
    return None


def _remove(r):
    device, mine = r.device, FaceRemoval.objects.filter(pk=r.pk)
    numbers = {r.employee_no, AccessAlias.canonical(r.employee_no)}
    if not device.is_active or not device.via_gateway or any(u.device_id in numbers for u in eligible_users(device)):
        mine.delete()           # terminal uzilgan, odam qaytarilgan yoki raqam endi boshqa odamniki — tegilmaydi
        return
    try:
        client_for(device).delete_user(r.employee_no)
    except DeviceError as e:
        text, now = str(e), timezone.now()
        if 'notexist' in text.lower().replace(' ', ''):
            pass                # terminalda yo'q ekan — maqsad bajarilgan
        elif now - r.created_at > timedelta(days=REMOVE_DAYS):
            log.error('Terminaldan olib tashlanmadi: %s, %s — %s', device, r.employee_no, text)
            mine.delete()
            return
        else:
            delay = AUTH_PAUSE if 'paroli' in text.lower() else min(15 * 2 ** min(r.attempts, 7), 1800)
            mine.update(busy_until=None, attempts=min(r.attempts + 1, 1000), error=text[:300], next_at=now + timedelta(seconds=delay))
            return
    FaceSync.objects.filter(device=device, employee_no=r.employee_no).delete()
    mine.delete()
    _note(device)


# ---- yuborish --------------------------------------------------------------------------------------------------------------

def _claim():
    """Vaqti kelgan bitta vazifani band qiladi. Boshqa jarayon hozir yuborayotgan bo'lsa — False, vazifa yo'q bo'lsa — None."""
    now = timezone.now()
    if FaceTask.objects.filter(busy_until__gt=now).exists():
        return False
    task = FaceTask.objects.filter(next_at__lte=now).select_related('device').first()
    if task is None:
        return None
    won = FaceTask.objects.filter(Q(busy_until__isnull=True) | Q(busy_until__lte=now), pk=task.pk).update(
        busy_until=now + timedelta(seconds=BUSY_SECONDS))
    return task if won else False


def _process(task):
    device = task.device
    mine = FaceTask.objects.filter(pk=task.pk)
    user = next(iter(eligible_users(device, pks=[task.user_id])), None)
    if user is None or not device.is_active or not device.via_gateway:      # rasmi olindi, nofaol bo'ldi, filiali o'zgardi
        mine.delete()
        return
    emp = user.device_id
    try:
        jpeg = photo_bytes(user)
    except (OSError, ValueError):
        mine.delete()
        return
    digest = _digest(user, jpeg)
    try:
        c = client_for(device)
        c.upsert_user(emp, _display_name(user))
        c.set_face(emp, jpeg)
    except DeviceError as e:
        _failed(task, user, str(e))
        return
    FaceSync.objects.update_or_create(device=device, user=user, defaults={
        'employee_no': emp, 'digest': digest, 'ok': True, 'error': '', 'synced_at': timezone.now()})
    fresh = next(iter(eligible_users(device, pks=[user.pk])), None)
    if fresh is not None and current_digest(fresh) not in (None, digest):   # yuborilayotganda yangi rasm qo'yilgan
        mine.update(busy_until=None, attempts=0, next_at=timezone.now(), error='')
    else:
        mine.delete()
    _note(device)


def _failed(task, user, text):
    now, low = timezone.now(), text.lower()
    mine = FaceTask.objects.filter(pk=task.pk)
    if 'paroli' in low:
        log.error('Gateway paroli noto\'g\'ri — rasm navbati to\'xtatildi')
        mine.update(busy_until=None, error=text[:300])
        FaceTask.objects.filter(next_at__lt=now + timedelta(seconds=AUTH_PAUSE)).update(next_at=now + timedelta(seconds=AUTH_PAUSE))
        return
    attempts = task.attempts + 1
    temporary = any(t in low for t in TEMPORARY)
    if (not temporary and attempts >= REFUSED_TRIES) or now - task.created_at > timedelta(hours=GIVE_UP_HOURS):
        FaceSync.objects.update_or_create(device=task.device, user=user, defaults={
            'employee_no': user.device_id, 'digest': '', 'ok': False, 'error': text[:300]})
        mine.delete()
        _note(task.device)
        return
    delay = min(15 * 2 ** min(attempts - 1, 6), 600)
    mine.update(busy_until=None, attempts=attempts, error=text[:300], next_at=now + timedelta(seconds=delay))
    if 'offline' in low or ': connectionerror' in low:      # terminal yoki gateway yo'q — qolganlarini birma-bir urish foydasiz
        pause = now + timedelta(seconds=OFFLINE_PAUSE)
        FaceTask.objects.filter(device=task.device, next_at__lt=pause).update(next_at=pause)


def _note(device):
    left = FaceTask.objects.filter(device=device).count() + FaceRemoval.objects.filter(device=device).count()
    Device.objects.filter(pk=device.pk).update(last_sync_at=timezone.now(),
                                               last_sync_note=f'Navbatda: {left}' if left else 'Navbat tugadi')


def run(budget=600, wait=60):
    """Navbatni bo'shatadi. `budget` soniyadan keyin yoki keyingi urinishgacha `wait` soniyadan ko'p qolsa — chiqadi."""
    if not settings.HIKGW_PASS:         # gateway sozlanmagan jarayon navbatga tegmasin
        return 0
    end, sent = time.monotonic() + budget, 0
    while time.monotonic() < end:
        removal = _claim_removal()
        if removal is not None:
            try:
                _remove(removal)
            except Exception:
                log.exception('Terminaldan olib tashlash: %s', removal.pk)
                FaceRemoval.objects.filter(pk=removal.pk).update(busy_until=None, error='Ichki xato', next_at=timezone.now() + timedelta(minutes=10))
            sent += 1
            continue
        task = _claim()
        if task is False:
            break
        if task is None:
            nxt = min((m for m in (model.objects.order_by('next_at').values_list('next_at', flat=True).first()
                                   for model in (FaceTask, FaceRemoval)) if m), default=None)
            left = (nxt - timezone.now()).total_seconds() if nxt else None
            if left is None or left > wait:
                break
            time.sleep(min(max(left, 0.1), 5))
            continue
        try:
            _process(task)
        except Exception:
            log.exception('Rasm navbati: vazifa %s', task.pk)
            FaceTask.objects.filter(pk=task.pk).update(busy_until=None, attempts=task.attempts + 1, error='Ichki xato',
                                                       next_at=timezone.now() + timedelta(minutes=10))
        sent += 1
    return sent


def _thread():
    try:
        run()
    except Exception:
        log.exception('Rasm navbati xatosi')
    finally:
        close_old_connections()


def kick():
    """Navbatni fonda yuborishni boshlaydi (tranzaksiya yopilgach)."""
    if getattr(settings, 'FACE_SYNC_BACKGROUND', True):
        transaction.on_commit(lambda: threading.Thread(target=_thread, daemon=True).start())
