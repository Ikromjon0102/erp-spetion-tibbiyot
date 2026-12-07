from django.core.management.base import BaseCommand

from access import face_queue


class Command(BaseCommand):
    help = "Terminallarga rasm yuborish navbatini davom ettiradi (cron: har 3 daqiqada). Navbat bo'sh bo'lsa, darhol chiqadi."

    def handle(self, *args, **opts):
        n = face_queue.run(budget=170, wait=30)
        if n:
            self.stdout.write(f'face_queue: {n} urinish')
