"""Tibbiyot terminallarida Face ID larni yangi oraliqqa ko'chirish (bir martalik, 2026-12-02 ertalab) — maktab tarmog'idan.

Qoida (accounts/face_ids.py · tibbiyot_id): o'quvchi 9xxx -> 2xxxx (9001 -> 20001), ustoz 7xxx -> 27xxx, xodim 8xxx -> 28xxx.
Har odam uchun: yuz rasmi terminalning o'zidan o'qiladi -> yangi raqam bilan yoziladi (ism, rasm) -> eski raqam o'chiriladi.
Server kerak emas, faqat terminal paroli. Qayta ishga tushirish xavfsiz (yangi raqami bor odam qayta yozilmaydi).

    $env:HIK_PASS = Read-Host "Terminal paroli"
    python tools/renumber_terminal.py                 # SINOV: nima o'zgarishini ko'rsatadi, hech narsa yozmaydi
    python tools/renumber_terminal.py --apply         # to'rttala terminalda
    python tools/renumber_terminal.py --apply --only Kirish-1     # bitta terminal (avval shunda sinab ko'ring)

Terminallar: tools/terminals.json (MAC bo'yicha topiladi). DIQQAT: eski med.spetion.uz bazasidagi raqamlar ham shu payt
almashtirilishi kerak (tools/renumber_old_med.py), aks holda eski tizim yangi raqamli skanlarni tanimaydi.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import requests
from requests.auth import HTTPDigestAuth

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from access.hikvision import Client, DeviceError  # noqa: E402
from accounts.face_ids import tibbiyot_id  # noqa: E402
from tools.push_faces import Terminal, resolve  # noqa: E402

requests.packages.urllib3.disable_warnings()


def faces(host, password):
    """{employeeNo: JPEG} — terminal yuz kutubxonasidan."""
    s = requests.Session()
    s.auth = HTTPDigestAuth('admin', password)
    base = f'http://{host}'
    urls, pos = {}, 0
    while True:
        r = s.post(base + '/ISAPI/Intelligent/FDLib/FDSearch?format=json', timeout=20,
                   json={'searchResultPosition': pos, 'maxResults': 30, 'faceLibType': 'blackFD', 'FDID': '1'})
        r.raise_for_status()
        d = r.json()
        rows = d.get('MatchList') or []
        urls.update({str(x.get('FPID')): x.get('faceURL') for x in rows})
        if d.get('responseStatusStrg') != 'MORE' or not rows:
            break
        pos += len(rows)

    def get(no):
        url = urls.get(no)
        if not url:
            return None
        url = url if url.startswith('http') else base + url
        for _ in range(2):
            r = s.get(url, timeout=20)
            if r.status_code == 401:
                s.auth = HTTPDigestAuth('admin', password)
                continue
            return r.content if r.status_code == 200 and r.content[:3] == b'\xff\xd8\xff' else None
        return None
    return get


def renumber(entry, password, apply):
    client = Client(Terminal(entry['host'], password))
    users = dict(client.list_users())
    get_face = faces(entry['host'], password)
    plan = [(old, new, name) for old, name in users.items() if (new := tibbiyot_id(old))]
    done = skipped = failed = 0
    for old, new, name in plan:
        if new in users:                       # oldingi ishga tushirishda yozilgan — faqat eskisini olib tashlaymiz
            if apply:
                client.delete_user(old)
            skipped += 1
            continue
        if not apply:
            done += 1
            continue
        jpeg = get_face(old)
        try:
            client.upsert_user(new, name)
            if jpeg:
                client.set_face(new, jpeg)
            client.delete_user(old)
            done += 1
        except DeviceError as e:
            failed += 1
            print(f'    xato: {old} -> {new} {name}: {e}')
            if 'ulanib bo' in str(e) or 'parol' in str(e):
                raise
        if not jpeg:
            print(f'    ! {old} -> {new} {name}: yuz rasmi yo\'q edi — yangi raqam rasmsiz yozildi')
    other = [no for no in users if not tibbiyot_id(no) and not (no.isdigit() and int(no) >= 20000)]
    return plan, done, skipped, failed, other, client


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--apply', action='store_true', help="haqiqatan o'zgartirish (bo'lmasa — faqat sinov)")
    ap.add_argument('--only', help='faqat shu nomli terminal (terminals.json dagi name)')
    ap.add_argument('--config', default=str(ROOT / 'tools' / 'terminals.json'))
    a = ap.parse_args()
    password = os.environ.get('HIK_PASS') or sys.exit("HIK_PASS o'rnatilmagan (terminal paroli)")
    entries = [e for e in json.loads(Path(a.config).read_text(encoding='utf-8')) if not a.only or e['name'] == a.only]
    if not entries:
        sys.exit('Terminal topilmadi (--only nomini tekshiring)')
    for e in resolve(entries):
        if not e.get('host'):
            print(f"{e['name']}: tarmoqda topilmadi (MAC {e.get('mac')}) — terminal yoqilganmi, shu tarmoqdamisiz?")
            continue
        try:
            plan, done, skipped, failed, other, client = renumber(e, password, a.apply)
        except (DeviceError, requests.RequestException) as err:
            print(f"{e['name']} ({e['host']}): xato — {err}")
            continue
        verb = "ko'chirildi" if a.apply else "ko'chiriladi"
        print(f"{e['name']} ({e['host']}): {len(plan)} kishi eski raqamda · {verb} {done}, avval qilingan {skipped}, xato {failed}"
              + (f" · qoidaga tushmaydigan {len(other)} ta: {', '.join(other[:8])}" if other else ''))
        for old, new, name in plan[:3]:
            print(f'    masalan: {old} -> {new}  {name}')
        users, fcs = client.user_count()
        print(f'    terminalda: {users} foydalanuvchi, {fcs} yuz')
    if not a.apply:
        print("\nSINOV — terminalda hech narsa o'zgarmadi. Bajarish uchun: --apply")


if __name__ == '__main__':
    main()
