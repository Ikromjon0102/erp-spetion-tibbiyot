"""@spetion_app kanaliga post yuborish / tuzatish. Token .env dagi BOT_TOKEN dan o'qiladi va hech qachon ekranga chiqmaydi.

  python .claude/skills/post/send.py post.html --check                      # faqat tekshirish, yubormaydi
  python .claude/skills/post/send.py post.html [--photo a.png | --video a.mp4]
  python .claude/skills/post/send.py post.html --edit 25                    # yuborilgan postni tuzatish
Yuborilganlar: datalar/telegram/posts.json (gitga kirmaydi); bir xil matn ikki marta yuborilmaydi.
"""
import argparse
import datetime
import html
import json
import mimetypes
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / 'datalar' / 'telegram' / 'posts.json'
CHAT = '@spetion_app'
TAGS = {'b', 'i', 'u', 's', 'a', 'code', 'blockquote'}


def token():
    for line in (ROOT / '.env').read_text(encoding='utf-8').splitlines():
        if line.startswith('BOT_TOKEN='):
            return line.split('=', 1)[1].strip().strip('"\'')
    sys.exit('.env da BOT_TOKEN topilmadi')


def call(method, fields, files=None):
    data, headers = urllib.parse.urlencode(fields).encode(), {}
    if files:
        b, parts = uuid.uuid4().hex, []
        for k, v in fields.items():
            parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        for k, path in files.items():
            mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
            parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="post{path.suffix}"\r\n'
                         f'Content-Type: {mime}\r\n\r\n'.encode() + path.read_bytes() + b'\r\n')
        data, headers = b''.join(parts) + f'--{b}--\r\n'.encode(), {'Content-Type': f'multipart/form-data; boundary={b}'}
    try:
        req = urllib.request.Request(f'https://api.telegram.org/bot{token()}/{method}', data=data, headers=headers)
        r = json.load(urllib.request.urlopen(req, timeout=100))
    except urllib.error.HTTPError as e:
        r = json.load(e)
    except urllib.error.URLError as e:      # javob kelmadi: post chiqqan bo'lishi ham mumkin
        sys.exit(f"Ulanish xatosi ({e.reason}). Qayta yuborishdan oldin kanalni tekshiring.")
    if not r.get('ok'):
        sys.exit(f"{method}: {r.get('error_code')} {r.get('description')}")
    return r['result']


def problems(text, limit):
    out = []
    plain = html.unescape(re.sub(r'<[^>]+>', '', text))
    size = len(plain.encode('utf-16-le')) // 2
    print(f'Uzunligi: {size} / {limit}')
    if size > limit:
        out.append("matn juda uzun")
    if bad := {t.lower() for t in re.findall(r'</?([a-zA-Z0-9]+)', text)} - TAGS:
        out.append(f"Telegram qabul qilmaydigan teg: {', '.join(sorted(bad))}")
    if re.search(r'\+?998[\s\d()-]{9,}|\b\d{1,3}(\.\d{1,3}){3}\b', plain):
        out.append("telefon raqam yoki IP manzil bor")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('text', type=Path)
    ap.add_argument('--photo', type=Path)
    ap.add_argument('--video', type=Path)
    ap.add_argument('--edit', type=int)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.photo and a.video:
        sys.exit('Rasm yoki video — bittasi')
    text = a.text.read_text(encoding='utf-8').strip()
    log = json.loads(LOG.read_text(encoding='utf-8')) if LOG.exists() else []
    old = next((p for p in log if p['id'] == a.edit), None)
    media = 'photo' if a.photo else 'video' if a.video else (old or {}).get('media')
    if bad := problems(text, 1024 if media else 4096):
        sys.exit("Yuborilmadi: " + '; '.join(bad))
    if not a.edit and any(p['text'] == text for p in log):
        sys.exit('Yuborilmadi: aynan shu post avval chiqqan')
    if a.check:
        print("Tekshiruv o'tdi, yuborilmadi")
        return
    if a.edit:
        if old is None:
            sys.exit("Bu post shu skill bilan yuborilmagan")
        key, method = ('caption', 'editMessageCaption') if media else ('text', 'editMessageText')
        call(method, {'chat_id': CHAT, 'message_id': a.edit, key: text, 'parse_mode': 'HTML'})
        old['text'] = text
        mid = a.edit
    else:
        if media:
            f = {'chat_id': CHAT, 'caption': text, 'parse_mode': 'HTML'}
            if media == 'video':
                f['supports_streaming'] = 'true'
            r = call('sendPhoto' if media == 'photo' else 'sendVideo', f, {media: a.photo or a.video})
        else:
            r = call('sendMessage', {'chat_id': CHAT, 'text': text, 'parse_mode': 'HTML', 'disable_web_page_preview': 'true'})
        mid = r['message_id']
        head = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        log.append({'id': mid, 'sana': datetime.datetime.now().isoformat(timespec='minutes'), 'commit': head, 'media': media, 'text': text})
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'https://t.me/{CHAT[1:]}/{mid}')


if __name__ == '__main__':
    main()
