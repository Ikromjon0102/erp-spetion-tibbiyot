import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from accounts.models import Student, User
from accounts.photos import PhotoError, save_photo
from accounts.telegram_photos import match
from org.models import Branch


class Command(BaseCommand):
    help = ("Terminaldan o'qib olingan yuz rasmlarini (tools/pull_terminal_faces.py: index.json + <employeeNo>.jpg) ism bo'yicha "
            "filial ustozlari va o'quvchilariga biriktiradi. Faqat rasmi YO'Q odamlarga; shubhali moslik biriktirilmaydi.")

    def add_arguments(self, parser):
        parser.add_argument('--branch', type=int, required=True)
        parser.add_argument('--folder', required=True)
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--no-alias', action='store_true',
                            help="Terminal ID taxallusini yozmaslik (odatda kerak: skan begona ID bilan kelsa ham bizdagi odamga tushadi)")

    def handle(self, branch, folder, dry_run, no_alias=False, **opts):
        branch = Branch.objects.filter(pk=branch).first() or None
        if branch is None:
            raise CommandError('Filial topilmadi')
        folder = Path(folder)
        index = json.loads((folder / 'index.json').read_text(encoding='utf-8'))
        teachers = list(User.objects.filter(branches=branch, role=User.Role.TEACHER).distinct())
        students = list(Student.objects.filter(branch=branch, group__isnull=False).select_related('user', 'group'))
        people = [(('t', u.pk), u.last_name, u.first_name, '') for u in teachers] + \
                 [(('s', s.pk), s.user.last_name, s.user.first_name, s.group.name) for s in students]
        users = {('t', u.pk): u for u in teachers} | {('s', s.pk): s.user for s in students}
        entries = [(folder / x['file'], x['name'], '', x['employee_no'], '') for x in index if x.get('name')]
        r = match(entries, people)
        out = self.stdout.write
        out(f"Terminal rasmlari: {len(entries)}; mos keldi {len(r['matched'])}, mos kelmadi {len(r['unmatched'])}, "
            f"ikkilangan {len(r['ambiguous'])}{' (dry-run)' if dry_run else ''}")
        done, kept, aliases, relinked = {'t': [], 's': []}, 0, 0, 0
        for key, ((path, name, _l, no, _d), who, score) in sorted(r['matched'].items(), key=lambda x: x[1][1]):
            user = users[key]
            our_id = (Student.objects.get(pk=key[1]).access_id if key[0] == 's' else user.access_id)
            if our_id and not no_alias and not dry_run:
                from access.models import AccessAlias
                relinked += AccessAlias.link(no, our_id, note=f'terminal: {name}')
                aliases += 1
            if user.photo:
                kept += 1
                continue
            if not dry_run:
                try:
                    with open(path, 'rb') as f:
                        save_photo(user, f)
                except (OSError, PhotoError) as e:
                    out(self.style.WARNING(f'  xato: {name} ({no}): {e}'))
                    continue
                if key[0] == 's':
                    st = Student.objects.get(pk=key[1])
                    if not st.access_id:
                        st.save()
            done[key[0]].append(f'{name} -> {who} ({score})')
        out(self.style.SUCCESS(f"Biriktirildi: ustoz {len(done['t'])}, o'quvchi {len(done['s'])}; rasmi oldindan bor: {kept}; "
                               f"ID taxallusi: {aliases} (oldingi voqealardan bog'landi: {relinked})"))
        for kind, title in (('t', 'Ustozlar'), ('s', "O'quvchilar")):
            if done[kind]:
                out(f'{title}:')
                for x in done[kind]:
                    out(f'  {x}')
        if r['unmatched']:
            out(self.style.WARNING('Mos kelmadi (terminaldagi ism -> eng yaqini):'))
            for (path, name, _l, no, _d), near, score in r['unmatched']:
                out(f'  {name} [{no}] ~ {near}')
        for (path, name, _l, no, _d), cands in r['ambiguous']:
            out(self.style.WARNING(f'  ikkilangan: {name} [{no}] — {" / ".join(cands)}'))
