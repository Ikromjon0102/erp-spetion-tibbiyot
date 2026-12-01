"""Mavjud o'quvchilarga «o'qishni boshlagan sana» qo'yish va hisoblarini shu sana bo'yicha qayta yozish (bir martalik).

Founder qarori (2026-12-01): Tibbiyot — 01.11.2026, qolgan tashkilotlar — 01.12.2026; shundan keyin kelganlar — o'z sanasi.

    python manage.py set_joined_dates --org Tibbiyot --date 2026-11-01 --new-after 2026-11-17 --report tib.csv
    python manage.py set_joined_dates --org Tibbiyot --date 2026-11-01 --new-after 2026-11-17 --commit

Sinov rejimi (standart): hech narsa yozilmaydi, faqat hisobot. `--new-after SANA`: shu sanadan keyin tizimga qo'shilgan
o'quvchilarga qo'shilgan kuni qo'yiladi (ular haqiqatan yangi kelganlar); undan oldingilar (ommaviy import) — `--date`.
Kelgan oydan oldingi hisoblar o'chirilmaydi — «bekor qilingan» bo'ladi; to'lovlarga tegilmaydi.
"""
import csv
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from academics.models import Enrollment
from accounts.models import Student
from billing.services import ZERO, rebuild_charges
from org.models import Organization


def _snapshot(student):
    charges = list(student.charges.filter(cancelled=False))
    paid = sum((p.amount for p in student.fee_payments.filter(voided=False)), ZERO)
    charged = sum((c.amount for c in charges), ZERO)
    return {'charged': charged, 'paid': paid, 'debt': max(charged - paid, ZERO), 'advance': max(paid - charged, ZERO),
            'months': {(c.month, c.group_id): c for c in charges}}


def _money(v):
    return f'{int(v):,}'.replace(',', ' ')


class Command(BaseCommand):
    help = "O'quvchilarga kelgan sana qo'yish va hisoblarni qayta yozish (standart: sinov, --commit bilan yoziladi)"

    def add_arguments(self, parser):
        parser.add_argument('--org', required=True, help="Tashkilot id si yoki nomining bir qismi")
        parser.add_argument('--date', required=True, type=date.fromisoformat, help='Hammaga qo\'yiladigan sana (YYYY-MM-DD)')
        parser.add_argument('--new-after', type=date.fromisoformat,
                            help="Shu sanadan (shu kun ham) keyin tizimga qo'shilganlar — o'z qo'shilgan kuni")
        parser.add_argument('--overwrite', action='store_true', help="Sanasi allaqachon bor o'quvchilarni ham qayta yozish")
        parser.add_argument('--report', help='Hisobot CSV fayli (Excel ochadi)')
        parser.add_argument('--commit', action='store_true', help='Bazaga yozish (bo\'lmasa — faqat sinov)')

    def handle(self, *args, **o):
        org = self._org(o['org'])
        students = list(Student.objects.filter(branch__organization=org).exclude(user__username__startswith='sinov_')
                        .select_related('user', 'group', 'branch').order_by('branch__name', 'group__name', 'user__last_name'))
        self.stdout.write(f"{org.name}: {len(students)} o'quvchi · sana {o['date']:%d.%m.%Y}"
                          + (f" · {o['new_after']:%d.%m.%Y} dan keyin qo'shilganlar — o'z sanasi" if o['new_after'] else '')
                          + ('' if o['commit'] else ' · SINOV (yozilmaydi)'))
        rows, totals = [], {'before': ZERO, 'after': ZERO, 'debt_before': ZERO, 'debt_after': ZERO, 'adv_after': ZERO}
        changed = own_date = skipped = 0
        with transaction.atomic():
            for s in students:
                if s.joined_on and not o['overwrite']:
                    skipped += 1
                    continue
                target = o['date']
                created = timezone.localtime(s.user.date_joined).date()
                if o['new_after'] and created >= o['new_after'] and created > target:
                    target, own = created, True
                    own_date += 1
                else:
                    own = False
                before = _snapshot(s)
                s.joined_on = target
                s.save(update_fields=['joined_on'])
                for e in Enrollment.objects.filter(student=s):        # qo'shimcha guruh ham o'quvchi kelgan kundan oldin boshlanmaydi
                    if e.joined_on is None or e.joined_on < target:
                        e.joined_on = target
                        e.save(update_fields=['joined_on'])
                rebuild_charges(s, create=not s.left_at)   # chiqib ketganga yangi hisob ochilmaydi (bor hisoblar moslanadi)
                after = _snapshot(s)
                gone = sorted(m for m in before['months'] if m not in after['months'])
                split = [f"{c.month:%m.%Y} {c.days_label}" for c in sorted(after['months'].values(), key=lambda c: c.month) if c.partial]
                if before['charged'] != after['charged'] or gone:
                    changed += 1
                for k, v in (('before', before['charged']), ('after', after['charged']), ('debt_before', before['debt']),
                             ('debt_after', after['debt']), ('adv_after', after['advance'])):
                    totals[k] += v
                rows.append([s.branch.name if s.branch_id else '', s.group.name if s.group_id else (s.left_group_name or ''),
                             s.user.get_full_name(), 'chiqqan' if s.left_at else '', f'{target:%d.%m.%Y}', "o'z sanasi" if own else '',
                             ', '.join(f'{m:%m.%Y}' for m, _ in gone), ', '.join(split),
                             int(before['charged']), int(after['charged']), int(after['paid']), int(before['debt']), int(after['debt']),
                             int(after['advance'])])
            if not o['commit']:
                transaction.set_rollback(True)

        if o['report']:
            with open(o['report'], 'w', newline='', encoding='utf-8-sig') as fh:
                w = csv.writer(fh, delimiter=';')
                w.writerow(['Filial', 'Sinf/guruh', "O'quvchi", 'Holat', 'Kelgan sana', 'Izoh', 'Bekor bo\'lgan oylar', 'Chala oy',
                            'Hisob oldin', 'Hisob keyin', "To'langan", 'Qarz oldin', 'Qarz keyin', 'Avans keyin'])
                w.writerows(rows)
            self.stdout.write(f"Hisobot: {o['report']}")
        self.stdout.write(
            f"Sana qo'yildi: {len(rows)} (o'z sanasi: {own_date}), avvaldan bor (tegilmadi): {skipped}, hisobi o'zgargan: {changed}\n"
            f"Jami hisob: {_money(totals['before'])} -> {_money(totals['after'])} so'm\n"
            f"Jami qarz: {_money(totals['debt_before'])} -> {_money(totals['debt_after'])} so'm, avans keyin: {_money(totals['adv_after'])} so'm")
        self.stdout.write(self.style.SUCCESS('YOZILDI') if o['commit'] else self.style.WARNING("SINOV — hech narsa yozilmadi (--commit)"))

    def _org(self, value):
        qs = Organization.objects.filter(pk=int(value)) if value.isdigit() else Organization.objects.filter(name__icontains=value)
        orgs = list(qs)
        if len(orgs) != 1:
            raise CommandError(f"Tashkilot {'topilmadi' if not orgs else 'bir nechta: ' + ', '.join(x.name for x in orgs)}")
        return orgs[0]
