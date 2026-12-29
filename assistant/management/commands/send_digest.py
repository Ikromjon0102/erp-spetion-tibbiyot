from django.core.management.base import BaseCommand
from django.utils import timezone

from assistant import bot, reports
from assistant.access import allowed
from assistant.models import AssistantAccess


class Command(BaseCommand):
    help = "Ertalabki xulosa (cron, Toshkent 08:00): ruxsati bor odamlarga Telegram orqali. Kuniga bir marta; --dry — faqat ekranga"

    def add_arguments(self, parser):
        parser.add_argument('--dry', action='store_true')

    def handle(self, dry, **o):
        today = timezone.localdate()
        for a in AssistantAccess.objects.filter(digest=True).exclude(digest_sent_on=today).select_related('user'):
            chats = list(a.user.telegram_links.values_list('chat_id', flat=True))
            if not allowed(a.user) or not (chats or dry):
                continue
            text = reports.digest(a.user)
            if dry:
                self.stdout.write(text)
                continue
            AssistantAccess.objects.filter(pk=a.pk).update(digest_sent_on=today)       # qayta ishga tushsa takrorlanmasin
            for c in chats:
                bot.reply(c, a.user, text)
            self.stdout.write(f'Xulosa yuborildi: {len(chats)} ta chat')
