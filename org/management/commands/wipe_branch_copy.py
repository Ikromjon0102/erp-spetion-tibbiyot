"""Filialdagi import nusxasini tozalash — eski bazadan qayta kiritishdan oldin (bir martalik: Tibbiyot, 2026-12-02).

29-noyabrda `import_old_med` Tibbiyotni filial 1 ga nusxalagan; ko'chish kuni yangi nusxa qayta kiritiladi. Oddiy qayta
kiritish darslar va o'quvchilarni ikki marta yozadi, butunlay o'chirib bo'lmaydi (markaz ustozlari Tibbiyot hisoblariga
birlashgan). Shuning uchun faqat FILIALGA TEGISHLI narsalar o'chiriladi:

  O'CHIRILADI: filial o'quvchilari (hisobi bilan: oylik hisob, to'lov, chegirma, davomat, baho, xabarlar, Face ID holati),
               filial sinflari (dars biriktirish, jadval, uy vazifalari), filial e'lonlari, filial terminallarining voqealari,
               telefonsiz ota-ona/ustoz/xodim hisoblari — faqat shu filialga bog'liq bo'lsa (qayta kiritishda telefon bo'yicha
               birlashmaydi va ikkilanadi).
  QOLADI:      telefonli ustoz, xodim, ota-ona hisoblari (qayta kiritishda telefon bo'yicha o'zi birlashadi), ularning
               paroli, Telegram ulanishi, panel huquqi; terminallar (tokeni bilan); chegirma turlari; moliya sozlamasi;
               xarajat va oyliklar (bor bo'lsa — faqat ko'rsatiladi).

    manage.py wipe_branch_copy --branch 1                       # SINOV: nima o'chishini sanaydi, hech narsa o'zgarmaydi
    manage.py wipe_branch_copy --branch 1 --map /var/www/erp/import_med_map_20261129.json --commit

--map berilsa, telefonsiz hisoblar faqat o'sha importda yaratilganlar orasidan izlanadi (xavfsizroq).
"""
import json
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from academics.models import Group
from access.models import AccessEvent, Device
from accounts.models import Student, User
from notices.models import Announcement
from org.models import Branch


class Rollback(Exception):
    pass


class Command(BaseCommand):
    help = "Filialdagi import nusxasini tozalash (standart: sinov; --commit bilan o'chiriladi)"

    def add_arguments(self, parser):
        parser.add_argument('--branch', type=int, required=True)
        parser.add_argument('--map', help="import_old_med xaritasi (JSON): telefonsiz hisoblar faqat shu importdagilar orasidan")
        parser.add_argument('--commit', action='store_true')

    def handle(self, branch, map, commit, **opts):
        br = Branch.objects.select_related('organization').filter(pk=branch).first()
        if br is None:
            raise CommandError('Filial topilmadi')
        imported = None
        if map:
            data = json.loads(Path(map).read_text(encoding='utf-8'))
            imported = {int(v) for v in (data.get('user') or {}).values()}
        out = self.stdout.write
        out(f"{br.organization.name} · {br.name} (filial {br.pk})" + ('' if commit else ' · SINOV (hech narsa o`chirilmaydi)'))
        self._show_kept(br)
        total = Counter()
        try:
            with transaction.atomic():
                students = Student.objects.filter(branch=br)
                student_users = list(students.values_list('user_id', flat=True))
                others = Student.objects.filter(user_id__in=student_users).exclude(branch=br).count()
                if others:
                    raise CommandError(f"{others} ta o'quvchi hisobi boshqa filialda ham — to'xtadim")
                orphans = self._phoneless(br, student_users, imported)
                out(f"O'quvchilar: {len(student_users)} · telefonsiz, faqat shu filialga bog'liq hisoblar: {len(orphans)}")
                for u in orphans[:15]:
                    out(f'    - {u.get_full_name() or u.username} ({u.role})')
                steps = [
                    ("terminal voqealari", AccessEvent.objects.filter(device__branch=br)),
                    ("o'quvchilar (hisobi bilan)", User.objects.filter(pk__in=student_users, role=User.Role.STUDENT)),
                    ("sinflar (darslar bilan)", Group.objects.filter(branch=br)),
                    ("e'lonlar", Announcement.objects.filter(branch=br)),
                    ("telefonsiz hisoblar", User.objects.filter(pk__in=[u.pk for u in orphans])),
                ]
                for label, qs in steps:
                    n, per_model = qs.delete()
                    total.update(per_model)
                    out(f'  {label}: {n} yozuv')
                left = {"o'quvchi": Student.objects.filter(branch=br).count(), 'sinf': Group.objects.filter(branch=br).count(),
                        'voqea': AccessEvent.objects.filter(device__branch=br).count()}
                out(f'  qoldi: {left}')
                if any(left.values()):
                    raise CommandError('Filialda yozuv qoldi — to`xtadim, hech narsa o`chirilmadi')
                if not commit:
                    raise Rollback
        except Rollback:
            pass
        out('Jadvallar bo\'yicha: ' + ', '.join(f'{k.split(".")[-1]} {v}' for k, v in sorted(total.items()) if v))
        out(self.style.SUCCESS("O'CHIRILDI") if commit else self.style.WARNING("SINOV — hech narsa o'chirilmadi (--commit)"))

    def _phoneless(self, br, student_users, imported):
        """Telefonsiz ota-ona/ustoz/xodim: boshqa filialga, boshqa filial o'quvchisiga bog'lanmagan, panel egasi emas."""
        qs = (User.objects.filter(phone_digits='', role__in=[User.Role.PARENT, User.Role.TEACHER, User.Role.STAFF], is_superuser=False)
              .filter(Q(branches=br) | Q(children__branch=br)).distinct().prefetch_related('branches'))
        if imported is not None:
            qs = qs.filter(pk__in=imported)
        out = []
        for u in qs:
            if any(b.pk != br.pk for b in u.branches.all()):
                continue
            if Student.objects.filter(parents=u).exclude(branch=br).exists():
                continue
            sp = getattr(u, 'staff_profile', None)
            if sp is not None and sp.position.is_owner:
                continue
            out.append(u)
        return out

    def _show_kept(self, br):
        from finance.models import Expense, Payslip, SalaryRule
        kept = {'terminal': Device.objects.filter(branch=br).count(), 'xarajat': Expense.objects.filter(branch=br).count(),
                'oylik qoidasi': SalaryRule.objects.filter(branch=br).count(), 'oylik varaqasi': Payslip.objects.filter(branch=br).count(),
                'ustoz/xodim (telefonli)': User.objects.filter(branches=br).exclude(phone_digits='').count()}
        self.stdout.write('Tegilmaydi: ' + ', '.join(f'{k} {v}' for k, v in kept.items()))
