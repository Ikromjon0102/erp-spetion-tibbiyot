from django.core.management.base import BaseCommand

from push.reminders import send_due


class Command(BaseCommand):
    help = ("Markaz: bosqich tugashiga 14, 10, 5, 3 kun qolganda va tugash kuni ustoz va filial rahbariga eslatma "
            "(brauzer bildirishnomasi, rahbarga Telegram ham). Kuniga bir marta cron bilan (09:00). Qayta ishlatsa takrorlamaydi.")

    def add_arguments(self, parser):
        parser.add_argument('--dry', action='store_true', help="Yubormaydi, faqat nechta ekanini ko'rsatadi")

    def handle(self, *args, **opts):
        groups, people = send_due(dry=opts['dry'])
        if groups or opts['dry']:
            self.stdout.write(f"Bosqich eslatmasi: {groups} guruh, {people} kishi{' (sinov, yuborilmadi)' if opts['dry'] else ''}")
