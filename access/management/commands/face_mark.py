"""Joyida (noutbukdan ISAPI bilan) yuklangan rasmlarni panelga yozish — «Yuz rasmlari» sahifasi to'g'ri ko'rinsin.

    echo '["20001", "20002"]' | manage.py face_mark --device 25 --device 26      # stdin: terminaldagi employeeNo ro'yxati (JSON)
    manage.py face_mark --device 15 --like 13                                   # 13-terminalda yozilganlar 15-da ham bor

Faqat shu terminal filialida bo'lishi kerak bo'lgan odamlar yoziladi; ro'yxatda bo'lmaganlar va notanish raqamlar ko'rsatiladi.
"""
import json
import sys

from django.core.management.base import BaseCommand, CommandError

from access.face_status import current_digest, mark_on_terminal
from access.models import Device, FaceSync


class Command(BaseCommand):
    help = "Qo'lda yuklangan rasmlarni FaceSync'ga yozish"

    def add_arguments(self, parser):
        parser.add_argument('--device', type=int, action='append', required=True)
        parser.add_argument('--like', type=int, help="shu terminalda hozirgi rasm bilan yozilganlar ro'yxati olinadi")

    def handle(self, *args, **opts):
        if opts.get('like'):
            src = Device.objects.get(pk=opts['like'])
            nos = [fs.employee_no for fs in FaceSync.objects.filter(device=src, ok=True).select_related('user__student')
                   if fs.digest and fs.digest == current_digest(fs.user)]
        else:
            try:
                nos = json.load(sys.stdin)
            except ValueError as e:
                raise CommandError(f'stdin JSON emas: {e}')
        for pk in opts['device']:
            d = Device.objects.get(pk=pk)
            r = mark_on_terminal(d, nos)
            self.stdout.write(f"{d.name} ({d.branch}): yozildi {r['marked']}, terminalda yo'q {len(r['missing'])}, "
                              f"notanish {len(r['unknown'])}")
            for name in r['missing'][:30]:
                self.stdout.write(f"   yo'q: {name}")
