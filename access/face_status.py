"""Har bir odamning yuz rasmi va terminal holati (panel ro'yxatlaridagi filtr va «Yuz rasmlari» sahifasi uchun).

Holatlar (birinchi mos keladigani):
  no_device  — filialida terminal yo'q (masalan, o'quv markaz filiallari) — rasm kerak emas, muammo emas
  no_photo   — yuz surati yuklanmagan (yoki fayli o'qilmaydi)
  no_faceid  — rasmi bor, lekin Face ID raqami yo'q (terminalga yuborib bo'lmaydi)
  untracked  — filial terminallarida yuklash yozuvi (FaceSync) umuman yo'q: terminalda bor-yo'qligini tizim bilmaydi
  error      — yozuvi bor terminallardan biri rasmni rad etgan (FaceSync ok=False, xato matni bilan)
  pending    — yozuvi bor terminallarning birortasiga hozirgi rasm yetmagan
  ok         — yozuvi bor hamma terminalda bor

Rasmlar terminallarga joyida, noutbukdan ISAPI bilan yuklanadi; natija `manage.py face_mark` bilan FaceSync'ga yoziladi —
aks holda bu sahifa yuklanganlarni ham «yuklanmagan» deb ko'rsatadi.

Rasm o'zgarganini bilish uchun rasm xeshi kerak: u (odam, rasm fayli nomi, Face ID, ism) bo'yicha keshda saqlanadi —
yangi rasm har doim yangi nom bilan saqlanadi, shuning uchun fayl bir marta o'qiladi.
"""
import hashlib

from django.core.cache import cache

from accounts.photos import photo_bytes

from .models import Device, FaceSync
from .sync import _digest, _display_name

LABELS = {
    'no_photo': "Rasmi yo'q",
    'no_faceid': "Face ID yo'q",
    'error': 'Yuklashda xato',
    'pending': 'Terminalga yuklanmagan',
    'untracked': "Holati noma'lum",
    'no_device': "Filialda terminal yo'q",
    'ok': 'Terminallarda bor',
}
PROBLEMS = ['no_photo', 'no_faceid', 'error', 'pending']
# URL dagi qisqa nomlar
SLUGS = {'yoq': 'no_photo', 'faceid': 'no_faceid', 'xato': 'error', 'yuklanmagan': 'pending', 'nomalum': 'untracked',
         'terminalsiz': 'no_device', 'tayyor': 'ok'}
SLUG_OF = {v: k for k, v in SLUGS.items()}
CACHE_DAYS = 30


def current_digest(user):
    """Hozirgi rasm xeshi (terminaldagi bilan solishtirish uchun); rasm o'qilmasa — None."""
    key = 'facedig:' + hashlib.md5(f'{user.pk}|{user.photo.name}|{user.device_id}|{_display_name(user)}'.encode()).hexdigest()
    value = cache.get(key)
    if value is None:
        try:
            value = _digest(user, photo_bytes(user))
        except (OSError, ValueError):
            value = ''
        cache.set(key, value, CACHE_DAYS * 86400)
    return value or None


def _branch_ids(user):
    student = getattr(user, 'student', None)
    if student is not None:
        return {student.branch_id} if student.branch_id else set()
    return {b.pk for b in user.branches.all()}


def statuses(users):
    """{user_id: {'code', 'label', 'detail'}}. `users` — User obyektlari (student va branches oldindan yuklangani yaxshi)."""
    users = list(users)
    synced = set(FaceSync.objects.values_list('device_id', flat=True).distinct())
    devices = {}
    for d in Device.objects.filter(is_active=True).values('pk', 'branch_id', 'name'):
        d['tracked'] = d['pk'] in synced
        devices.setdefault(d['branch_id'], []).append(d)
    syncs = {(fs.user_id, fs.device_id): fs for fs in FaceSync.objects.filter(user__in=[u.pk for u in users])}
    out = {}
    for u in users:
        all_devs = [d for b in (devices if u.role == 'vip' else _branch_ids(u)) for d in devices.get(b, [])]
        devs = [d for d in all_devs if d['tracked']]
        if not all_devs:
            code, detail = 'no_device', ''
        elif not u.photo:
            code, detail = 'no_photo', ''
        elif not u.device_id:
            code, detail = 'no_faceid', ''
        elif not devs:
            code, detail = 'untracked', "terminallarga yuklash yozuvi yo'q: " + ', '.join(d['name'] for d in all_devs)
        else:                                       # kuzatiladigan terminallardagi holat
            digest = current_digest(u)
            if digest is None:
                code, detail = 'no_photo', "rasm fayli o'qilmadi"
            else:
                errors, missing = [], []
                for d in devs:
                    fs = syncs.get((u.pk, d['pk']))
                    if fs and fs.ok and fs.digest == digest:
                        continue
                    if fs and not fs.ok and fs.error:
                        errors.append(f"{d['name']}: {fs.error}")
                    else:
                        missing.append(d['name'])
                if errors:
                    code, detail = 'error', '; '.join(errors)[:300]
                elif missing:
                    code, detail = 'pending', ', '.join(missing)
                else:
                    code, detail = 'ok', ''
        out[u.pk] = {'code': code, 'label': LABELS[code], 'detail': detail, 'slug': SLUG_OF[code]}
    return out


def counts(status_map):
    result = dict.fromkeys(LABELS, 0)
    for s in status_map.values():
        result[s['code']] += 1
    return result


RASM_OPTIONS = [('yoq', "Rasmi yo'q"), ('faceid', "Face ID yo'q"), ('yuklanmagan', 'Terminalga yuklanmagan'), ('xato', 'Yuklashda xato'),
                ('nomalum', "Holati noma'lum")]


def filter_users(user_qs, slug):
    """User QuerySet'idan faqat shu holatdagilar (slug: SLUGS kalitlari). Noma'lum slug — o'zgarmaydi."""
    if slug not in SLUGS:
        return user_qs
    from accounts.models import User
    code = SLUGS[slug]
    users = User.objects.filter(pk__in=user_qs.values('pk')).select_related('student').prefetch_related('branches')
    st = statuses(users)
    return user_qs.filter(pk__in=[pk for pk, x in st.items() if x['code'] == code])


def mark_on_terminal(device, employee_nos, when=None):
    """Joyida qo'lda yuklangandan keyin: terminalda bor (employeeNo ro'yxati) va shu terminalga tegishli odamlar uchun
    FaceSync ok=True, hozirgi rasm xeshi bilan. {'marked', 'missing': [ism...], 'unknown': [employeeNo...]}"""
    from django.utils import timezone
    from .sync import eligible_users
    when = when or timezone.now()
    present = {str(x).strip() for x in employee_nos if str(x).strip()}
    by_no = {u.device_id: u for u in eligible_users(device)}
    marked = 0
    for no in present & set(by_no):
        u = by_no[no]
        digest = current_digest(u)
        if digest is None:
            continue
        FaceSync.objects.update_or_create(device=device, user=u, defaults={
            'employee_no': no, 'digest': digest, 'ok': True, 'error': '', 'synced_at': when})
        marked += 1
    return {'marked': marked, 'missing': sorted(_display_name(by_no[n]) for n in set(by_no) - present),
            'unknown': sorted(present - set(by_no))}
