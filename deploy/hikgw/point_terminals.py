"""Maktabda, terminallar bilan bir tarmoqda, noutbukdan ishga tushiriladi: terminal ISUP 5.0 markazini my.spetion.uz
dagi Hik DeviceGateway'ga yo'naltiradi (2026-12-06 sinov). Shundan keyin terminal serverga o'zi ulanadi va rasmlarni
serverdan gateway orqali yuborish mumkin (`gateway_sync.py`), noutbuk kerak bo'lmaydi.

Terminal manzili, logini, paroli (panel bazasidan) va ISUP kaliti (serverdagi /root/.hikgw-isup.json) SSH bilan
o'qiladi — hech biri ekranga yoki faylga chiqmaydi. Terminalning eski ISUP sozlamasi E:/VM/ehome-backup-<pk>.xml ga
saqlanadi (qaytarish uchun).

    python deploy/hikgw/point_terminals.py 13 --dry     # faqat hozirgi holatni ko'rsatadi
    python deploy/hikgw/point_terminals.py 13 14 15 16  # yo'naltiradi va ro'yxatdan o'tishini kutadi
"""
import json
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

import requests
from requests.auth import HTTPDigestAuth

SERVER = '46.101.207.23'
SSH = ['ssh', '-i', 'C:/Users/UITS/.ssh/spetion_deploy_ed25519', '-o', 'BatchMode=yes', f'root@{SERVER}']
ISUP_PORT = 7661
NS = '{http://www.isapi.org/ver20/XMLSchema}'
PY = ("import json; from access.models import Device; "
      "print('JSON:' + json.dumps({str(d.pk): [d.host, d.port, d.username, d.password] "
      "for d in Device.objects.filter(pk__in=[%s])}))")


def secrets_for(pks):
    shell = (f"cd /var/www/erp/app && set -a && . /var/www/erp/.env && set +a && "
             f"sudo -E -u erp /var/www/erp/venv/bin/python manage.py shell -c \"{PY % ','.join(pks)}\" 2>/dev/null; "
             f"echo; echo KEYS:$(tr -d '\\r\\n' < /root/.hikgw-isup.json)")
    out = subprocess.run(SSH + [shell], capture_output=True, text=True, timeout=120).stdout
    devs = keys = None
    for line in out.splitlines():
        if line.startswith('JSON:'):
            devs = json.loads(line[5:])
        elif line.startswith('KEYS:'):
            keys = json.loads(line[5:])
    if not devs or not keys:
        sys.exit('Serverdan qurilma yoki kalit ma\'lumotini o\'qib bo\'lmadi')
    return devs, keys


def field(xml, name):
    el = ET.fromstring(xml).find(NS + name)
    return el.text if el is not None else None


def main(pks, dry):
    devs, keys = secrets_for(pks)
    for pk in pks:
        host, port, user, pw = devs[pk]
        k = keys[pk]
        s = requests.Session()
        s.auth = HTTPDigestAuth(user, pw)
        url = f'http://{host}:{port}/ISAPI/System/Network/Ehome'
        try:
            cur = s.get(url, timeout=8)
        except requests.RequestException as e:
            print(f'{pk} {host}: ulanib bo\'lmadi ({e.__class__.__name__}) - noutbuk maktab tarmog\'idami?')
            continue
        if cur.status_code != 200:
            print(f'{pk} {host}: GET Ehome HTTP {cur.status_code}')
            continue
        print(f"{pk} {host}: hozir {field(cur.text, 'ipAddress')}:{field(cur.text, 'portNo')} "
              f"id={field(cur.text, 'deviceID')} enabled={field(cur.text, 'enabled')} registered={field(cur.text, 'registerStatus')}")
        if dry:
            continue
        with open(f'E:/VM/ehome-backup-{pk}.xml', 'w', encoding='utf-8') as f:
            f.write(cur.text)
        body = (f'<?xml version="1.0" encoding="UTF-8"?><Ehome version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
                f'<enabled>true</enabled><addressingFormatType>ipaddress</addressingFormatType><ipAddress>{SERVER}</ipAddress>'
                f'<portNo>{ISUP_PORT}</portNo><deviceID>{k["ehome_id"]}</deviceID><key>{k["key"]}</key>'
                f'<protocolVersion>v5.0</protocolVersion></Ehome>')
        r = s.put(url, data=body.encode(), headers={'Content-Type': 'application/xml'}, timeout=12)
        if r.status_code >= 400:
            print(f'{pk} {host}: PUT Ehome HTTP {r.status_code} {r.text[:200]}')
            continue
        for _ in range(12):
            time.sleep(5)
            st = field(s.get(url, timeout=8).text, 'registerStatus')
            if st == 'true':
                break
        print(f'{pk} {host}: yo\'naltirildi → {SERVER}:{ISUP_PORT} id={k["ehome_id"]}, registered={st}')


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    main(args, '--dry' in sys.argv)
