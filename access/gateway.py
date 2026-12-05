"""Hik DeviceGateway orqali terminal bilan ishlash (ISUP 5.0, 2026-12-06 — sinov bosqichi, hali hech qayerga ulanmagan).

Terminal ISUP 5.0 bilan gateway'ga o'zi ulanadi (maktabda port ochish, kompyuter kerak emas). Biz gateway'ga oddiy ISAPI
so'rovini yuboramiz va oxiriga `devIndex=<uuid>` qo'shamiz — gateway uni terminalga uzatadi (Developer Guide V1.8.2, 5.2.11).
Shuning uchun `access.hikvision.Client` dagi hamma ISAPI chaqiruvlar (foydalanuvchi, yuz, sanash, o'chirish) o'zgarmaydi.

Gateway'ning o'zi (qurilma qo'shish/ro'yxat) — `GatewayAdmin`. Kirish — HTTP Digest (gateway admin). Parol koddan/repodan
tashqarida saqlanadi. Eslatma: noto'g'ri parol bilan bir necha urinishdan keyin gateway admin'ni vaqtincha bloklaydi.
Hujjat: docs/isup-server.md, 0-bo'lim."""
import json

import requests
from requests.auth import HTTPDigestAuth

from .hikvision import TIMEOUT, Client, DeviceError

OFFLINE = 'theDeviceIsOffline'


def _json(resp):
    try:
        return resp.json()
    except ValueError:
        return None


def _gateway_error(resp):
    """Gateway'ning o'z xatolari (terminal emas): None yoki DeviceError matni."""
    body = _json(resp) or {}
    if not isinstance(body, dict):
        return None
    sub = body.get('subStatusCode') or ''
    if sub == OFFLINE:
        return "Qurilmaga ulanib bo'lmadi: terminal gateway'ga ulanmagan (offline)"
    if resp.status_code == 401 or sub == 'badAuthorization':
        return "Gateway logini yoki paroli noto'g'ri"
    return None


class GatewayClient(Client):
    """`Client` bilan bir xil, lekin so'rovlar gateway orqali: base = gateway, har so'rovga devIndex qo'shiladi."""

    def __init__(self, base_url, username, password, dev_index):
        self.base = base_url.rstrip('/')
        self.dev_index = dev_index
        self.s = requests.Session()
        self.s.auth = HTTPDigestAuth(username, password)
        self.s.verify = False

    def _req(self, method, path, **kw):
        path = path + ('&' if '?' in path else '?') + f'devIndex={self.dev_index}'
        r = super()._req(method, path, **kw)
        err = _gateway_error(r)
        if err:
            raise DeviceError(err)
        return r


class GatewayAdmin:
    """Gateway'ning o'zini boshqarish: ISUP 5.0 terminalni qo'shish, ro'yxat, o'chirish."""

    def __init__(self, base_url, username, password):
        self.client = GatewayClient(base_url, username, password, dev_index='')

    def _call(self, method, path, body=None):
        c = self.client
        try:
            r = c.s.request(method, c.base + path, timeout=TIMEOUT,
                            data=json.dumps(body) if body is not None else None,
                            headers={'Content-Type': 'application/json'})
        except requests.exceptions.RequestException as e:
            raise DeviceError(f"Gateway'ga ulanib bo'lmadi: {e.__class__.__name__}")
        err = _gateway_error(r)
        if err:
            raise DeviceError(err)
        data = _json(r)
        if r.status_code >= 400 or (isinstance(data, dict) and data.get('statusCode') not in (None, 1)):
            code = (data or {}).get('subStatusCode') or (data or {}).get('statusString') or r.text[:200]
            raise DeviceError(f'Gateway: {code} (HTTP {r.status_code})')
        return data or {}

    def add_isup_device(self, ehome_id, ehome_key, name=''):
        """ISUP 5.0 terminalni ro'yxatga qo'shadi; devIndex (uuid) qaytaradi. Terminalda ham shu ID va kalit yoziladi."""
        dev = {'protocolType': 'ehomeV5', 'EhomeParams': {'EhomeID': ehome_id, 'EhomeKey': ehome_key},
               'devName': name[:128], 'devType': 'AccessControl'}
        data = self._call('POST', '/ISAPI/ContentMgmt/DeviceMgmt/addDevice?format=json', {'DeviceInList': [{'Device': dev}]})
        out = ((data.get('DeviceOutList') or [{}])[0]).get('Device') or {}
        if out.get('status') != 'success':
            raise DeviceError(f"Gateway qurilmani qo'shmadi: {out.get('subStatusCode') or out.get('status') or data}")
        return out['devIndex']

    def devices(self):
        """[{devIndex, name, ehome_id, online, protocol}] — gateway'dagi hamma qurilmalar."""
        out, pos = [], 0
        while True:
            body = {'SearchDescription': {'position': pos, 'maxResult': 100, 'Filter': {
                'key': '', 'devType': '', 'protocolType': ['ehomeV5', 'ISAPI'], 'devStatus': ['online', 'offline']}}}
            res = self._call('POST', '/ISAPI/ContentMgmt/DeviceMgmt/deviceList?format=json', body).get('SearchResult') or {}
            rows = [m.get('Device') or {} for m in res.get('MatchList') or []]
            out += [{'devIndex': d.get('devIndex'), 'name': d.get('devName', ''),
                     'ehome_id': (d.get('EhomeParams') or {}).get('EhomeID', ''),
                     'online': d.get('devStatus') == 'online', 'protocol': d.get('protocolType', '')} for d in rows]
            pos += len(rows)
            if not rows or pos >= int(res.get('totalMatches') or 0):
                return out

    def delete_device(self, dev_index):
        self._call('DELETE', f'/ISAPI/ContentMgmt/DeviceMgmt/delDevice?format=json&devIndex={dev_index}')
