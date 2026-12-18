#!/usr/bin/env python3
"""7091 (gateway rasm serveri) portini faqat hozir ulanib turgan terminallar IP'siga ochadi (2026-12-18).

Nega: terminal rasmni gateway'ning 7091 portidan o'zi yuklab oladi; maktablarning tashqi IP'si kuniga bir necha marta
almashadi, qo'lda qo'yilgan ufw qoidasi eskirib qolsa hamma rasm «checkTheImageServerConfiguration» bilan rad etiladi.

Terminal IP'si qayerdan olinadi (ikkalasi ham faqat bizning terminallarda bo'ladi):
  1) gateway'ga ISUP (7661/tcp) bilan ulangan manzillar — terminal o'z maxfiy kaliti bilan ro'yxatdan o'tgan;
  2) so'nggi 15 daqiqada davomat yuborgan manzillar (nginx: /api/access/hikvision/<token>/ → 200, token maxfiy).
Ko'ringan IP oxirgi marta ko'ringanidan keyin TTL soat ochiq turadi, keyin qoida o'chiriladi.
Faqat «hikgw-auto» izohli qoidalar boshqariladi; boshqa ufw qoidalariga tegilmaydi.

O'rnatish: /usr/local/sbin/hikgw_fw.py, /etc/cron.d/hikgw-fw:
  * * * * * root /usr/bin/python3 /usr/local/sbin/hikgw_fw.py >> /var/log/hikgw-fw.log 2>&1
"""
import ipaddress
import json
import os
import re
import subprocess
import time
from datetime import datetime, timedelta, timezone

PORT = 7091
TAG = 'hikgw-auto'
TTL_HOURS = 6
PUSH_MINUTES = 15
STATE = '/var/lib/hikgw-fw/state.json'
NGINX_LOG = '/var/log/nginx/access.log'
PUSH_RE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "POST /api/access/hikvision/[^/ ]+/ HTTP/[\d.]+" 200 ')


def log(msg):
    print(f'{datetime.now():%Y-%m-%d %H:%M:%S} {msg}', flush=True)


def public_ip(text):
    try:
        ip = ipaddress.ip_address(text.strip('[]'))
    except ValueError:
        return None
    return str(ip) if ip.version == 4 and ip.is_global else None


def isup_peers():
    out = subprocess.run(['ss', '-Htn', 'state', 'established', '( sport = :7661 )'],
                         capture_output=True, text=True, check=True).stdout
    peers = set()
    for line in out.splitlines():
        cols = line.split()
        if len(cols) >= 4:
            ip = public_ip(cols[3].rsplit(':', 1)[0])
            if ip:
                peers.add(ip)
    return peers


def push_peers():
    since = datetime.now(timezone.utc) - timedelta(minutes=PUSH_MINUTES)
    peers = set()
    try:
        with open(NGINX_LOG, 'rb') as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 3_000_000))
            lines = f.read().decode('utf-8', 'ignore').splitlines()
    except OSError:
        return peers
    for line in lines:
        m = PUSH_RE.match(line)
        if not m:
            continue
        try:
            at = datetime.strptime(m.group(2), '%d/%b/%Y:%H:%M:%S %z')
        except ValueError:
            continue
        ip = public_ip(m.group(1))
        if ip and at >= since:
            peers.add(ip)
    return peers


def ufw_rules():
    """{ip} — hozir ufw'dagi «hikgw-auto» qoidalari."""
    out = subprocess.run(['ufw', 'status'], capture_output=True, text=True, check=True).stdout
    ips = set()
    for line in out.splitlines():
        if line.startswith(f'{PORT}/tcp') and f'# {TAG}' in line:
            ip = public_ip(line.split()[2])
            if ip:
                ips.add(ip)
    return ips


def main():
    now = time.time()
    try:
        with open(STATE) as f:
            seen = json.load(f)
    except (OSError, ValueError):
        seen = {}
    for ip in isup_peers() | push_peers():
        seen[ip] = now
    keep = {ip for ip, t in seen.items() if now - t < TTL_HOURS * 3600}
    seen = {ip: t for ip, t in seen.items() if ip in keep}
    have = ufw_rules()
    for ip in sorted(keep - have):
        subprocess.run(['ufw', 'allow', 'from', ip, 'to', 'any', 'port', str(PORT), 'proto', 'tcp', 'comment', TAG],
                       check=True, capture_output=True)
        log(f'ochildi {ip}')
    for ip in sorted(have - keep):
        subprocess.run(['ufw', 'delete', 'allow', 'from', ip, 'to', 'any', 'port', str(PORT), 'proto', 'tcp'],
                       check=True, capture_output=True)
        log(f'yopildi {ip}')
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(seen, f)
    os.replace(tmp, STATE)


if __name__ == '__main__':
    main()
