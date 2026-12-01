"""Eski med.spetion.uz (SQLite, eski kod, bitta maktab) ma'lumotlarini yangi bazaga bitta filial sifatida qo'shish.

    manage.py import_old_med --sqlite /tmp/med.sqlite3 --branch 1 [--media /tmp/med-media] [--commit]

- Faqat o'qiydi: eski bazaga tegmaydi. --commit bo'lmasa hammasi bajarilib, oxirida bekor qilinadi (faqat sanash).
- Foydalanuvchi telefon raqami bo'yicha mavjud hisobga birlashtiriladi (masalan farzandlari ikki maktabda o'qiydigan ota-ona);
  yangi hisoblarda eski parol (xeshi) saqlanadi — ota-ona va ustozlar avvalgi paroli bilan kiradi.
- Face ID: Tibbiyot oralig'i (accounts.face_ids.tibbiyot_id): o'quvchi 9xxx -> 2xxxx, ustoz/xodim 7xxx/8xxx -> 27xxx/28xxx.
  Terminallar va eski baza ko'chirishdan oldin shu raqamlarga o'tkaziladi (tools/renumber_terminal.py, renumber_old_med.py) —
  shuning uchun terminallarni qayta yuklash kerak emas. Raqam allaqachon yangi bo'lsa (2xxxx) — o'zi olinadi.
  Ustoz boshqa tashkilotning terminalida o'z raqami bilan turgan bo'lsa — raqami o'zgarmaydi, Tibbiyot raqami unga taxallus.
- Terminallar eski tokeni bilan ko'chiriladi (DNS ko'chgach terminal sozlamasi o'zgarmaydi).
- Superuser va demo hisoblar, sessiyalar, faoliyat jurnali ko'chirilmaydi.
- Natija xaritasi (eski id -> yangi id) --map faylga yoziladi.
"""
import json
import shutil
import sqlite3
from datetime import timezone as dt_timezone
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.dateparse import parse_date, parse_datetime, parse_time

from academics.models import Group, Lesson, Subject, Teaching
from access.models import AccessEvent, Device, PresenceNotice
from access.models import AccessAlias
from accounts.face_ids import _used, next_staff_id, next_student_id, next_teacher_id, tibbiyot_id
from accounts.models import Student, User
from billing.models import BillingSettings, Charge, Discount, Payment, StudentDiscount
from journal.models import Attendance, Grade, Homework, HomeworkRead
from notices.models import Announcement, AnnouncementRead
from org.models import Branch
from panel.models import Position, StaffProfile
from tgbot.models import TelegramLink


class Rollback(Exception):
    pass


def dt(v):
    if not v:
        return None
    d = parse_datetime(str(v).replace(' ', 'T'))
    return d.replace(tzinfo=dt_timezone.utc) if d and d.tzinfo is None else d


def dd(v):
    return parse_date(str(v)) if v else None


def tm(v):
    return parse_time(str(v)) if v else None


def dec(v):
    return Decimal(str(v)) if v not in (None, '') else None


def js(v, default):
    if v in (None, ''):
        return default
    return json.loads(v) if isinstance(v, str) else v


class Command(BaseCommand):
    help = __doc__.splitlines()[0]

    def add_arguments(self, parser):
        parser.add_argument('--sqlite', required=True)
        parser.add_argument('--branch', type=int, required=True)
        parser.add_argument('--media', help="Eski media papkasi (faces/...); rasmlar MEDIA_ROOT ga nusxalanadi")
        parser.add_argument('--map', default='', help='Eski->yangi id xaritasi (JSON) shu faylga')
        parser.add_argument('--commit', action='store_true')

    def handle(self, sqlite, branch, media, map, commit, **opts):
        self.branch = Branch.objects.select_related('organization').filter(pk=branch).first()
        if self.branch is None:
            raise CommandError('Filial topilmadi')
        self.org = self.branch.organization
        self.db = sqlite3.connect(f'file:{sqlite}?mode=ro', uri=True)
        self.db.row_factory = sqlite3.Row
        self.media = Path(media) if media else None
        self.commit = commit
        self.report, self.notes = {}, []
        try:
            with transaction.atomic():
                self.run()
                if not commit:
                    raise Rollback
        except Rollback:
            self.stdout.write(self.style.WARNING('DRY-RUN: hech narsa yozilmadi (yozish uchun --commit)'))
        out = self.stdout.write
        out(f'Filial: {self.org.name} · {self.branch.name}')
        for k, v in self.report.items():
            out(f'  {k}: {v}')
        for n in self.notes:
            out(self.style.WARNING(f'  ! {n}'))
        if commit and map:
            Path(map).write_text(json.dumps({k: {str(a): b for a, b in v.items()} for k, v in self.maps.items()},
                                            ensure_ascii=False), encoding='utf-8')
            out(f'Xarita: {map}')

    @staticmethod
    def tib_id(old):
        """Eski raqam -> Tibbiyot oralig'i; terminal va eski baza allaqachon ko'chirilgan bo'lsa (2xxxx) — o'zi."""
        s = str(old or '').strip()
        if s.isdigit() and int(s) >= 20000:
            return s
        return tibbiyot_id(s)

    def rows(self, table, order='id'):
        return list(self.db.execute(f'select * from {table} order by {order}'))

    def count(self, key, n):
        self.report[key] = n

    # ------------------------------------------------------------------------------------------------------------------
    def run(self):
        m = self.maps = {}
        taken = _used()

        # 1) fanlar — nom bo'yicha umumiy
        m['subject'] = {r['id']: Subject.objects.get_or_create(name=r['name'])[0].pk for r in self.rows('academics_subject')}
        self.count('fanlar', len(m['subject']))

        # 2) sinflar
        m['group'] = {}
        for r in self.rows('academics_group'):
            g = Group.objects.filter(branch=self.branch, name=r['name']).first() or \
                Group.objects.create(branch=self.branch, name=r['name'], year=r['year'] or 2026)
            m['group'][r['id']] = g.pk
        self.count('sinflar', len(m['group']))

        # 3) lavozimlar — nom bo'yicha
        m['position'] = {}
        for r in self.rows('panel_position'):
            p = Position.objects.filter(name=r['name']).first() or Position.objects.create(
                name=r['name'], is_owner=bool(r['is_owner']), default_perms=js(r['default_perms'], []), order=r['order'] or 0)
            m['position'][r['id']] = p.pk

        # 4) foydalanuvchilar
        m['user'], merged, created, skipped, id_map = {}, [], 0, 0, {}
        role_new_id = {'teacher': next_teacher_id, 'staff': next_staff_id}
        for r in self.rows('accounts_user'):
            if r['is_superuser'] or r['is_demo']:
                skipped += 1
                continue
            digits = r['phone_digits'] or ''
            user = User.objects.filter(phone_digits=digits).order_by('id').first() if digits else None
            if user is not None:
                merged.append(f"{r['last_name']} {r['first_name']} ({r['role']}) -> {user.username}")
                if r['role'] in ('teacher', 'staff') and user.role in ('parent', 'student'):
                    user.role = r['role']
                if not user.has_usable_password() and r['password'] and not r['password'].startswith('!'):
                    user.password = r['password']
                user.save()
            else:
                username = r['username']
                if User.objects.filter(username=username).exists():
                    username = f"{username}-tib"
                    while User.objects.filter(username=username).exists():
                        username += '1'
                user = User(password=r['password'], last_login=dt(r['last_login']), username=username,
                            first_name=r['first_name'] or '', last_name=r['last_name'] or '', email=r['email'] or '',
                            is_staff=False, is_active=bool(r['is_active']), date_joined=dt(r['date_joined']),
                            role=r['role'], phone=r['phone'] or '', phone_digits=digits, is_demo=False,
                            must_change_password=bool(r['must_change_password']), photo=r['photo'] or '')
                User.objects.bulk_create([user])
                created += 1
            # Face ID: ustoz/xodim — Tibbiyot oralig'i (27xxx/28xxx), terminaldagi raqam bilan bir xil
            if r['access_id'] and r['role'] in role_new_id:
                want = self.tib_id(r['access_id'])
                elsewhere = user.access_id and Device.objects.filter(is_active=True, branch__users=user)                     .exclude(branch=self.branch).exists()
                if want and want != user.access_id and want not in taken and not elsewhere:
                    taken.discard(user.access_id)
                    user.access_id = want
                    taken.add(want)
                    User.objects.filter(pk=user.pk).update(access_id=want)
                elif want and want != user.access_id and elsewhere:
                    AccessAlias.objects.update_or_create(employee_no=want, defaults={'access_id': user.access_id,
                                                                                    'note': 'Tibbiyot terminali raqami'})
                    self.notes.append(f"taxallus: {r['last_name']} {r['first_name']} — Tibbiyotda {want}, o'z raqami {user.access_id}")
                elif not user.access_id:
                    user.access_id = role_new_id[r['role']](taken)
                    taken.add(user.access_id)
                    User.objects.filter(pk=user.pk).update(access_id=user.access_id)
                    self.notes.append(f"{r['last_name']} {r['first_name']}: Tibbiyot raqami {want} band — yangi {user.access_id}")
                id_map[r['access_id']] = user.access_id
            if not user.photo and r['photo']:
                User.objects.filter(pk=user.pk).update(photo=r['photo'])
            if r['role'] in ('teacher', 'staff', 'admin') and r['is_active']:      # nofaol eski hisob filial bermaydi
                user.branches.add(self.branch)
            m['user'][r['id']] = user.pk
        self.count('foydalanuvchilar', f'{created} yangi, {len(merged)} mavjudga birlashtirildi, {skipped} o\'tkazildi (admin/demo)')
        self.notes += [f'birlashtirildi: {x}' for x in merged]

        # 5) o'quvchilar (yangi Face ID)
        m['student'] = {}
        for r in self.rows('accounts_student'):
            new_id = self.tib_id(r['access_id'])
            if not new_id or new_id in taken:
                if new_id:
                    self.notes.append(f"o'quvchi #{r['id']}: Tibbiyot raqami {new_id} band — yangi raqam berildi")
                new_id = next_student_id(taken)
            taken.add(new_id)
            if r['access_id']:
                id_map[r['access_id']] = new_id
            s = Student(user_id=m['user'][r['user_id']], group_id=m['group'].get(r['group_id']), branch=self.branch,
                        birth_date=dd(r['birth_date']), access_id=new_id, left_at=dd(r['left_at']),
                        left_group_name=r['left_group_name'] or '')
            Student.objects.bulk_create([s])
            m['student'][r['id']] = s.pk
        Student.parents.through.objects.bulk_create([
            Student.parents.through(student_id=m['student'][r['student_id']], user_id=m['user'][r['user_id']])
            for r in self.rows('accounts_student_parents') if r['user_id'] in m['user']], ignore_conflicts=True)
        self.count("o'quvchilar", len(m['student']))
        m['access_id'] = id_map

        # 6) xodim profillari
        sp = 0
        for r in self.rows('panel_staffprofile'):
            uid = m['user'].get(r['user_id'])
            if uid is None or StaffProfile.objects.filter(user_id=uid).exists():
                continue
            prof = StaffProfile.objects.create(user_id=uid, position_id=m['position'][r['position_id']], perms=js(r['perms'], []),
                                               is_active=bool(r['is_active']))
            self.notes.append(f'xodim: {prof.user.last_name} {prof.user.first_name} — {prof.position.name}'
                              f'{" (EGASI!)" if prof.position.is_owner else ""}, panel: {"ha" if prof.is_active else "yo`q"}')
            sp += 1
        self.count('xodim profillari', sp)

        # 7) dars biriktirish va jadval
        m['teaching'] = {}
        for r in self.rows('academics_teaching'):
            t, _ = Teaching.objects.get_or_create(teacher_id=m['user'].get(r['teacher_id']), subject_id=m['subject'][r['subject_id']],
                                                  group_id=m['group'][r['group_id']])
            m['teaching'][r['id']] = t.pk
        m['lesson'] = {}
        for r in self.rows('academics_lesson'):
            obj = Lesson(teaching_id=m['teaching'][r['teaching_id']], weekday=r['weekday'], period=r['period'],
                         start=tm(r['start']), end=tm(r['end']), room=r['room'] or '', active=bool(r['active']))
            Lesson.objects.bulk_create([obj])
            m['lesson'][r['id']] = obj.pk
        self.count('darslar', len(m['lesson']))

        # 8) terminallar (eski token bilan) va kirish-chiqish
        m['device'] = {}
        for r in self.rows('access_device'):
            d = Device.objects.filter(token=r['token']).first()
            if d is None:
                d = Device(name=r['name'], direction=r['direction'], token=r['token'], branch=self.branch,
                           is_active=bool(r['is_active']), last_seen=dt(r['last_seen']), host=r['host'] or '',
                           port=r['port'] or 80, use_https=bool(r['use_https']), username=r['username'] or 'admin',
                           password=r['password'] or '')
                Device.objects.bulk_create([d])
            m['device'][r['id']] = d.pk
        ev = [AccessEvent(device_id=m['device'][r['device_id']], student_id=m['student'].get(r['student_id']),
                          employee_no=id_map.get(r['employee_no'], r['employee_no']), person_name=r['person_name'] or '',
                          direction=r['direction'], occurred_at=dt(r['occurred_at']), sub_type=r['sub_type'],
                          raw=r['raw'] or '', created_at=dt(r['created_at']))
              for r in self.rows('access_accessevent')]
        AccessEvent.objects.bulk_create(ev, batch_size=1000, ignore_conflicts=True)
        self.count('kirish-chiqish voqealari', len(ev))
        pn = [PresenceNotice(student_id=m['student'][r['student_id']], date=dd(r['date']), kind=r['kind'], created_at=dt(r['created_at']))
              for r in self.rows('access_presencenotice') if r['student_id'] in m['student']]
        PresenceNotice.objects.bulk_create(pn, ignore_conflicts=True)
        self.count('keldi/chiqdi xabarlari', len(pn))
        a = self.rows('access_accesssettings')
        if a and a[0]['leave_notify_from'] and not self.org.leave_notify_from:
            self.org.leave_notify_from = tm(a[0]['leave_notify_from'])
            self.org.save(update_fields=['leave_notify_from'])

        # 9) moliya
        b = self.rows('billing_billingsettings')
        if b:
            cfg = BillingSettings.get(self.org)
            cfg.monthly_price, cfg.due_day = dec(b[0]['monthly_price']), b[0]['due_day']
            cfg.billing_start, cfg.pay_info = dd(b[0]['billing_start']), b[0]['pay_info'] or ''
            cfg.save()
        m['discount'] = {}
        for r in self.rows('billing_discount'):
            d = Discount.objects.filter(organization=self.org, name=r['name']).first() or Discount.objects.create(
                organization=self.org, name=r['name'], percent=dec(r['percent']), description=r['description'] or '',
                is_active=bool(r['is_active']))
            m['discount'][r['id']] = d.pk
        StudentDiscount.objects.bulk_create([
            StudentDiscount(student_id=m['student'][r['student_id']], discount_id=m['discount'][r['discount_id']],
                            valid_from=dd(r['valid_from']), valid_to=dd(r['valid_to']), note=r['note'] or '',
                            assigned_by_id=m['user'].get(r['assigned_by_id']), created_at=dt(r['created_at']))
            for r in self.rows('billing_studentdiscount')])
        ch = [Charge(student_id=m['student'][r['student_id']], month=dd(r['month']), base_price=dec(r['base_price']),
                     discount_percent=dec(r['discount_percent']) or 0, discount_label=r['discount_label'] or '', amount=dec(r['amount']),
                     cancelled=bool(r['cancelled']), cancel_reason=r['cancel_reason'] or '', created_at=dt(r['created_at']))
              for r in self.rows('billing_charge')]
        Charge.objects.bulk_create(ch, ignore_conflicts=True)
        pay = [Payment(student_id=m['student'][r['student_id']], amount=dec(r['amount']), method=r['method'], paid_on=dd(r['paid_on']),
                       receipt_no=r['receipt_no'] or '', note=r['note'] or '', received_by_id=m['user'].get(r['received_by_id']),
                       created_at=dt(r['created_at']), voided=bool(r['voided']), voided_by_id=m['user'].get(r['voided_by_id']),
                       voided_at=dt(r['voided_at']), void_reason=r['void_reason'] or '')
               for r in self.rows('billing_payment')]
        Payment.objects.bulk_create(pay)
        self.count("moliya", f"{len(ch)} oylik hisob, {len(pay)} to'lov, {len(m['discount'])} chegirma turi")

        # 10) jurnal
        att = [Attendance(student_id=m['student'][r['student_id']], lesson_id=m['lesson'][r['lesson_id']], date=dd(r['date']),
                          status=r['status'], marked_by_id=m['user'].get(r['marked_by_id']), updated_at=dt(r['updated_at']))
               for r in self.rows('journal_attendance')]
        Attendance.objects.bulk_create(att, batch_size=1000, ignore_conflicts=True)
        gr = [Grade(student_id=m['student'][r['student_id']], teaching_id=m['teaching'][r['teaching_id']], date=dd(r['date']),
                    score=r['score'], kind=r['kind'], comment=r['comment'] or '', created_by_id=m['user'].get(r['created_by_id']),
                    lesson_id=m['lesson'].get(r['lesson_id']))
              for r in self.rows('journal_grade')]
        Grade.objects.bulk_create(gr, batch_size=1000, ignore_conflicts=True)
        m['homework'] = {}
        for r in self.rows('journal_homework'):
            h = Homework(teaching_id=m['teaching'][r['teaching_id']], text=r['text'], due_date=dd(r['due_date']),
                         assigned_on=dd(r['assigned_on']), created_by_id=m['user'].get(r['created_by_id']),
                         created_at=dt(r['created_at']), updated_at=dt(r['updated_at']))
            Homework.objects.bulk_create([h])
            m['homework'][r['id']] = h.pk
        HomeworkRead.objects.bulk_create([
            HomeworkRead(homework_id=m['homework'][r['homework_id']], user_id=m['user'][r['user_id']], read_at=dt(r['read_at']))
            for r in self.rows('journal_homeworkread') if r['user_id'] in m['user']], ignore_conflicts=True)
        self.count('jurnal', f'{len(att)} davomat, {len(gr)} baho, {len(m["homework"])} uy vazifa')

        # 11) e'lonlar
        m['announcement'] = {}
        for r in self.rows('notices_announcement'):
            an = Announcement(title=r['title'], body=r['body'], audience=r['audience'], group_id=m['group'].get(r['group_id']),
                              branch=self.branch, author_id=m['user'].get(r['author_id']), created_at=dt(r['created_at']))
            Announcement.objects.bulk_create([an])
            m['announcement'][r['id']] = an.pk
        AnnouncementRead.objects.bulk_create([
            AnnouncementRead(announcement_id=m['announcement'][r['announcement_id']], user_id=m['user'][r['user_id']], read_at=dt(r['read_at']))
            for r in self.rows('notices_announcementread') if r['user_id'] in m['user']], ignore_conflicts=True)
        self.count("e'lonlar", len(m['announcement']))

        # 12) Telegram ulanishlari (ota-ona botdan qayta ro'yxatdan o'tmasin)
        tl = 0
        for r in self.rows('tgbot_telegramlink'):
            uid = m['user'].get(r['user_id'])
            if uid is None or TelegramLink.objects.filter(chat_id=r['chat_id']).exists() or TelegramLink.objects.filter(user_id=uid).exists():
                continue
            TelegramLink.objects.create(user_id=uid, chat_id=r['chat_id'], username=r['username'] or '')
            tl += 1
        self.count('Telegram ulanishlari', tl)

        # 13) rasmlar (media/faces ...)
        if self.media and self.commit:          # sinov rejimida fayl nusxalanmaydi
            copied, missing = 0, 0
            for path in User.objects.filter(pk__in=list(m['user'].values())).exclude(photo='').values_list('photo', flat=True):
                src, dst = self.media / path, Path(settings.MEDIA_ROOT) / path
                if src.exists() and not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    copied += 1
                elif not src.exists():
                    missing += 1
            self.count('rasmlar', f'{copied} nusxalandi' + (f', {missing} topilmadi' if missing else ''))
