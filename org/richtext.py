"""Boyitilgan matn (qalin, yotiq, tagiga chizilgan, ro'yxat) — xavfsiz HTML.

Faqat ro'yxatdagi teglar, hech qanday atributsiz (havola, rasm, uslub, skript yo'q); qolgani oddiy matn sifatida qoladi. Saqlashda ham,
ko'rsatishda ham tozalanadi, shuning uchun eski oddiy matnlar ham to'g'ri chiqadi.
"""
import re
from html import escape
from html.parser import HTMLParser

from django.utils.safestring import mark_safe

TAGS = {'b': 'b', 'strong': 'b', 'i': 'i', 'em': 'i', 'u': 'u', 'p': 'p', 'div': 'p', 'ul': 'ul', 'ol': 'ol', 'li': 'li'}
DROP = {'script', 'style', 'title', 'textarea', 'iframe', 'noscript', 'template', 'svg', 'math', 'object'}      # ichidagi matni bilan tashlanadi
LISTS = ('ul', 'ol')


class _Cleaner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack, self.drop = [], [], 0

    def _close(self, tag):
        while self.stack:
            t = self.stack.pop()
            self.out.append(f'</{t}>')
            if t == tag:
                return

    def handle_starttag(self, tag, attrs):
        if tag in DROP:
            self.drop += 1
        if self.drop:
            return
        if tag == 'br':
            self.out.append('<br>')
            return
        t = TAGS.get(tag)
        if t is None or t == 'p' and 'li' in self.stack:
            return
        if t == 'li':
            if not any(x in self.stack for x in LISTS):
                return
            if 'li' in self.stack:
                self._close('li')
        if t in LISTS and any(x in self.stack for x in LISTS):       # ichma-ich ro'yxat kerak emas
            return
        if t in ('p', *LISTS) and 'p' in self.stack:
            self._close('p')
        self.stack.append(t)
        self.out.append(f'<{t}>')

    def handle_startendtag(self, tag, attrs):
        if tag == 'br' and not self.drop:
            self.out.append('<br>')

    def handle_endtag(self, tag):
        if tag in DROP:
            self.drop = max(0, self.drop - 1)
            return
        t = TAGS.get(tag)
        if not self.drop and t in self.stack:
            self._close(t)

    def handle_data(self, data):
        if not self.drop:
            self.out.append(escape(data.replace('\xa0', ' ')))


def clean(raw):
    """Xavfsiz HTML. Ichida matn bo'lmasa — bo'sh satr."""
    raw = (raw or '').replace('\r\n', '\n').strip()
    if not re.search(r'</?[a-zA-Z]', raw):
        raw = raw.replace('\n', '<br>')              # teglarsiz (oddiy matn): qator tashlash saqlanadi
    c = _Cleaner()
    c.feed(raw)
    c.close()
    while c.stack:
        c.out.append(f'</{c.stack.pop()}>')
    html = re.sub(r'(?:<p>(?:<br>|\s)*</p>|<br>|\s)+$', '', ''.join(c.out))
    html = re.sub(r'^(?:<p>(?:<br>|\s)*</p>|<br>|\s)+', '', html)
    return mark_safe(html) if plain_of(html) else ''


def plain_of(html):
    """Oddiy matn (ro'yxat va uzunlik uchun)."""
    from html import unescape
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', html or '')).split())
