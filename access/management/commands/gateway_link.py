import re

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from access.gateway import GatewayAdmin
from access.models import Device


class Command(BaseCommand):
    help = "Gateway'dagi terminallarni (ISUP ID: spetion<qurilma raqami>) paneldagi qurilmalarga bog'laydi. --commit bo'lmasa, faqat ko'rsatadi."

    def add_arguments(self, parser):
        parser.add_argument('--commit', action='store_true')

    def handle(self, *args, **opts):
        if not settings.HIKGW_PASS:
            raise CommandError('HIKGW_PASS sozlanmagan')
        for g in GatewayAdmin(settings.HIKGW_URL, settings.HIKGW_USER, settings.HIKGW_PASS).devices():
            m = re.fullmatch(r'spetion(\d+)', g['ehome_id'])
            d = Device.objects.filter(pk=m[1]).first() if m else None
            if d is None:
                self.stdout.write(f"{g['ehome_id']}: panelda mos qurilma yo'q")
                continue
            if opts['commit']:
                Device.objects.filter(pk=d.pk).update(gateway_id=g['devIndex'])
            self.stdout.write(f"{g['ehome_id']} -> #{d.pk} {d} ({d.branch}) {'onlayn' if g['online'] else 'OFFLINE'}"
                              + (' — bog\'landi' if opts['commit'] else ''))
