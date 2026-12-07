"""Serverda `manage.py shell` ga uzatiladi (2026-12-06 sinov; prod kodiga deploy qilinmagan): ISUP bilan gateway'ga
ulangan terminallarga yuklanmagan rasmlarni gateway orqali yuboradi. Oddiy `access.sync.sync_device` ishlaydi —
faqat qurilma mijozi `GatewayClient` bilan almashtiriladi, FaceSync odatdagidek yoziladi.

Oldiga `access/gateway.py` manbasi qo'shiladi (prodda hali yo'q). Ishga tushirish — deploy/hikgw/README.md.
Muhit: HIKGW_PASS (gateway admin), HIKGW_ISUP (JSON: {pk: {devIndex, ...}}), HIKGW_COMMIT=1 bo'lsa yuboradi,
HIKGW_ONLY=13,14 — faqat shu qurilmalar. Terminaldan hech kim o'chirilmaydi."""
import json as _jsonmod
import os as _os

from access import hikvision as _hv
from access import sync as _sync
from access.models import Device as _Device

_hv.TIMEOUT = 45        # prod kodida Client.timeout hali yo'q; faqat shu jarayon uchun
_GW = 'http://127.0.0.1:8088'
_PW = _os.environ['HIKGW_PASS']
_KEYS = _jsonmod.loads(_os.environ['HIKGW_ISUP'])
_COMMIT = _os.environ.get('HIKGW_COMMIT') == '1'
_ONLY = [x for x in _os.environ.get('HIKGW_ONLY', '').split(',') if x]

_online = {d['devIndex']: d['online'] for d in GatewayAdmin(_GW, 'admin', _PW).devices()}  # noqa: F821


class _NoDelete(GatewayClient):  # noqa: F821
    """Terminaldan hech kim o'chirilmaydi: ro'yxatdan chiqqanlarni olib tashlash — alohida, founder roziligi bilan."""
    def delete_user(self, employee_no):
        raise DeviceError("o'chirish bu skriptda yopiq")  # noqa: F821


def _pending(device):
    done = {fs.user_id: fs.digest for fs in device.face_syncs.filter(ok=True)}
    return [u for u in _sync.eligible_users(device) if done.get(u.pk) != _sync._digest(u, _sync.photo_bytes(u))]


def _main():
    for pk, k in sorted(_KEYS.items()):
        if _ONLY and pk not in _ONLY:
            continue
        d = _Device.objects.get(pk=int(pk))
        on = _online.get(k['devIndex'])
        todo = _pending(d)
        print(pk, d.name, 'online' if on else 'OFFLINE', 'kutilmoqda:', len(todo))
        if not on:
            continue
        c = _NoDelete(_GW, 'admin', _PW, k['devIndex'])
        print('   terminalda (odam, yuz):', c.user_count())
        if not _COMMIT:
            continue
        orig, _sync.Client = _sync.Client, lambda device: c
        try:
            for u in todo:      # bittadan (only_user_id) — sync_device shunda o'chirish bosqichini o'tkazib yuboradi
                r = _sync.sync_device(d, only_user_id=u.pk)
                fs = d.face_syncs.filter(user=u).first()
                print('   ', u.pk, 'yuborildi' if r['sent'] else f"XATO: {r['error'] or (fs.error if fs else '?')}")
                if r['error']:
                    return
        finally:
            _sync.Client = orig
        print('   terminalda endi:', c.user_count(), 'kutilmoqda:', len(_pending(d)))


_main()
