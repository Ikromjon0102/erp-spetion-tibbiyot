from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from accounts.phone import to_digits
from assistant import ai
from assistant.models import AssistantAccess
from panel.access import is_owner


class Command(BaseCommand):
    help = "Botdagi yordamchini ochish/yopish: assistant_access <login yoki telefon> [--off] [--no-digest]; argumentsiz — ro'yxat va xarajat"

    def add_arguments(self, parser):
        parser.add_argument('who', nargs='?')
        parser.add_argument('--off', action='store_true')
        parser.add_argument('--no-digest', action='store_true')

    def handle(self, who, off, no_digest, **o):
        if not who:
            for a in AssistantAccess.objects.select_related('user'):
                self.stdout.write(f"{a.user.username} · xulosa {'bor' if a.digest else "yo'q"} · bot {'ulangan' if a.user.telegram_links.exists() else 'ULANMAGAN'}")
            d, m = ai.spent()
            return self.stdout.write(f"AI kaliti: {'bor' if ai.enabled() else "yo'q"} · bugun ${d:.3f}, shu oy ${m:.3f}")
        found = list(User.objects.filter(username=who, is_active=True) or
                     (User.objects.filter(phone_digits=to_digits(who), is_active=True) if to_digits(who) else []))
        if len(found) != 1:
            raise CommandError(f'{len(found)} ta foydalanuvchi topildi, bittasi kerak (login bilan yozing)')
        user = found[0]
        if off:
            AssistantAccess.objects.filter(user=user).delete()
            return self.stdout.write('Yopildi')
        if not is_owner(user):
            raise CommandError("Faqat «maktab egasi» yoki texnik administratorga ochiladi")
        AssistantAccess.objects.update_or_create(user=user, defaults={'digest': not no_digest})
        self.stdout.write(f"Ochildi. Bot: {'ulangan' if user.telegram_links.exists() else 'hali ulanmagan — tg_link kerak'}")
