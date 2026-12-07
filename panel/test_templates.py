"""Shablonlarga umumiy tekshiruvlar."""
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class TemplateCommentTests(SimpleTestCase):
    def test_short_comments_are_single_line(self):
        """Django `{# ... #}` izohi bir qatorli: ko'p qatorli yozilsa, matni sahifada ko'rinib qoladi (2026-12-07, «Ortga»).
        Ko'p qatorli izoh uchun — {% comment %} ... {% endcomment %}."""
        bad = []
        for path in (Path(settings.BASE_DIR) / 'templates').rglob('*.html'):
            for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                if line.count('{#') != line.count('#}'):
                    bad.append(f'{path.name}:{n}')
        self.assertEqual(bad, [])
