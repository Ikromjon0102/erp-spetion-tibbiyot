from django.core.management.base import BaseCommand

from sms.failed import notify_senders
from sms.services import check_delivery, send_pending


class Command(BaseCommand):
    help = "SMS navbatini yuboradi (fon oqimi o'lsa ham) va yetkazilganini Eskiz'dan tekshiradi. Cron: har daqiqa."

    def handle(self, *args, **opts):
        ok, bad = send_pending(budget=50)
        checked = check_delivery()
        told = notify_senders()
        if told:
            self.stdout.write(f'SMS ketmagani haqida xabar: {told} kishiga')
        if ok or bad or checked:
            self.stdout.write(f'SMS: {ok} yuborildi, {bad} xato, {checked} holati yangilandi')
