"""Server surati: CPU, xotira, disk, load, xizmatlar, baza hajmi -> HealthSample. 30 kundan eskilari o'chiriladi.

Cron (erp foydalanuvchisi, har 5 daqiqada): /etc/cron.d/spetion — `manage.py collect_health`.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from ops.collect import snapshot
from ops.models import HealthSample

KEEP_DAYS = 30


class Command(BaseCommand):
    help = "Server holatini yozib qo'yish (Tizim holati sahifasi uchun)"

    def handle(self, *args, **opts):
        now = timezone.now()
        prev = HealthSample.objects.filter(at__gte=now - timedelta(minutes=30)).first()
        data = snapshot(prev_cpu=(prev.data.get('cpu') if prev else None))
        HealthSample.objects.create(at=now, data=data)
        removed, _ = HealthSample.objects.filter(at__lt=now - timedelta(days=KEEP_DAYS)).delete()
        if opts.get('verbosity', 1) > 1:
            self.stdout.write(f"CPU {data['cpu_pct']}%, RAM {(data['mem'] or {}).get('pct')}%, o'chirildi {removed}")
