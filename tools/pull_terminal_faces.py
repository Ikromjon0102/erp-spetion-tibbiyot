"""Terminalda avvaldan bor (masalan eduschool.uz kiritgan) odamlarning yuz rasmlarini o'qib olish — maktab tarmog'idan.

Faqat o'qiydi: terminalda hech narsa o'zgartirilmaydi va o'chirilmaydi. Natija — papka: <employeeNo>.jpg va index.json
(employeeNo, ism, userType, fayl). Keyin rasmlar ism bo'yicha tizimdagi ustoz/o'quvchilarga biriktiriladi
(`manage.py attach_terminal_faces`).

    $env:HIK_PASS = Read-Host "Terminal paroli"     # parol faylga yozilmaydi
    python tools/pull_terminal_faces.py 192.168.1.190 "datalar/asosiy maktab/terminal_rasmlar"
    python tools/pull_terminal_faces.py 192.168.1.190 <papka> --ours-too    # bizning raqamli ID lar ham (odatda kerak emas)
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

import requests
from requests.auth import HTTPDigestAuth

requests.packages.urllib3.disable_warnings()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('host')
    ap.add_argument('out')
    ap.add_argument('--ours-too', action='store_true', help="9001+/7001+/8001+ (biz yuborgan) ID larni ham olish")
    a = ap.parse_args()
    password = os.environ.get('HIK_PASS') or sys.exit("HIK_PASS o'rnatilmagan")
    s = requests.Session()
    s.auth = HTTPDigestAuth('admin', password)
    base = f'http://{a.host}'
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    def post(path, body):
        for _ in range(3):
            r = s.post(base + path, json=body, timeout=20)
            if r.status_code != 401:
                break
            s.auth = HTTPDigestAuth('admin', password)
        r.raise_for_status()
        return r.json()

    # 1) foydalanuvchilar (ism, turi)
    users, pos = {}, 0
    while True:
        d = post('/ISAPI/AccessControl/UserInfo/Search?format=json',
                 {'UserInfoSearchCond': {'searchID': 'pull', 'searchResultPosition': pos, 'maxResults': 30}})['UserInfoSearch']
        rows = d.get('UserInfo') or []
        for x in rows:
            users[str(x.get('employeeNo'))] = {'name': x.get('name', ''), 'userType': x.get('userType', '')}
        if d.get('responseStatusStrg') != 'MORE' or not rows:
            break
        pos += len(rows)

    # 2) yuz kutubxonasi: FPID (= employeeNo) va rasm manzili
    faces, pos = {}, 0
    while True:
        d = post('/ISAPI/Intelligent/FDLib/FDSearch?format=json',
                 {'searchResultPosition': pos, 'maxResults': 30, 'faceLibType': 'blackFD', 'FDID': '1'})
        rows = d.get('MatchList') or []
        for x in rows:
            faces[str(x.get('FPID'))] = x.get('faceURL')
        if d.get('responseStatusStrg') != 'MORE' or not rows:
            break
        pos += len(rows)

    ours = re.compile(r'^[789]\d{3}$')
    index, saved = [], 0
    for no, url in faces.items():
        if not url or (ours.match(no) and not a.ours_too):
            continue
        r = s.get(url if url.startswith('http') else base + url, timeout=20)
        if r.status_code == 401:
            s.auth = HTTPDigestAuth('admin', password)
            r = s.get(url if url.startswith('http') else base + url, timeout=20)
        if r.status_code != 200 or not r.content[:3] == b'\xff\xd8\xff':
            print(f'  {no}: rasm olinmadi (HTTP {r.status_code})')
            continue
        (out / f'{no}.jpg').write_bytes(r.content)
        index.append({'employee_no': no, 'file': f'{no}.jpg', **users.get(no, {'name': '', 'userType': ''})})
        saved += 1
    (out / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{a.host}: foydalanuvchi {len(users)}, yuz {len(faces)}, saqlandi {saved} -> {out}')


if __name__ == '__main__':
    main()
