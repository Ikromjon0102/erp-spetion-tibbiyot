"""Bog'cha (Spetion Land) boshlang'ich ma'lumotini kiritish: guruhlar, tarbiyachilar, mudira, bolalar va ota-onalar.

Manba — mudira bergan Excel (`datalar/bog'cha/*.xlsx`, shaxsiy ma'lumot, repoga kirmaydi):
  «N-guruh» varaqlari: 1-qator sarlavha «N-guruh (3 yoshli) — ...», 2-qator «Ustozlar: A , B», 3-qator ustun nomlari,
  keyin bolalar (№, Familiya ism, Tug'ilgan sana, Yoshi, Jinsi, Manzil, Ota-ona, Telefon, Badal, To'landi, Qoldiq, Izoh).
  «Xodimlar» varag'i: №, F.I.Sh, Biriktirilgan guruh («mudira» / «3 yoshli» / «—»), telefon.

Qarorlar (foydalanuvchi, 2026-12-03): guruh nomi «1-guruh (2 yoshli)»; narx guruh bo'yicha (badal ustunidan);
hisob 1-dekabrdan noldan (eski to'lov/qarz kiritilmaydi, bolalar dekabrga to'liq); lavozimi yo'q xodim — tarbiyachi;
jinsi va manzil kerak emas; ism ichidagi «10 %» / «30 %» — shu foizli chegirma. Bo'sh guruh (bolasi yo'q) ochilmaydi.

Ishlatish: `parse(path)` → oddiy dict (JSON), `apply(data, commit=False)` → hisobot. commit=False — hammasi bekor qilinadi.
"""
import datetime
import re
from collections import defaultdict

from org.centre_import import fmt_phone, key_of, phones_in

START = datetime.date(2026, 12, 1)          # hisob shu kundan (BillingSettings.billing_start bilan bir xil)
SUBJECT = 'Tarbiya'
HEAD_POSITION = 'Filial rahbari'            # mudira — bog'cha rahbari


def _words(text):
    text = re.sub(r'\s+', ' ', str(text or '').replace('`', "'").replace('‘', "'").replace('’', "'")).strip(' .,-')
    words = [w for w in text.split(' ') if w]
    return [w[0].upper() + w[1:] if (w.islower() or w.isupper()) and len(w) > 1 else w for w in words]


def split_name(raw):
    """«Qosimjanova Oysha 10 %» → ('Qosimjanova', 'Oysha', 10). Chegirmasiz — 0. Bitta so'z — ism deb olinadi."""
    text = str(raw or '')
    pct = re.search(r'(\d+)\s*%', text)
    discount = int(pct.group(1)) if pct else 0
    words = _words(re.sub(r'\d+\s*%', ' ', text))
    if not words:
        return None
    if len(words) == 1:
        return '', words[0], discount
    return words[0], ' '.join(words[1:]), discount


def _teacher_names(cell):
    text = re.sub(r'^\s*Ustozlar\s*:', '', str(cell or ''))
    return [' '.join(_words(p)) for p in text.split(',') if _words(p)]


def parse(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    groups, staff, skipped = [], [], []
    for ws in wb.worksheets:
        m = re.match(r'(\d+)-guruh$', ws.title.strip())
        if not m:
            continue
        head = str(ws['A1'].value or '')
        age = re.search(r'\(([^)]*yosh[^)]*)\)', head)
        name = f'{m.group(1)}-guruh ({age.group(1).strip()})' if age else f'{m.group(1)}-guruh'
        kids, prices = [], defaultdict(int)
        for r in ws.iter_rows(min_row=4, values_only=True):
            r = list(r) + [None] * 12
            if not isinstance(r[0], int):
                continue
            raw, birth, parent, phone, price, rest = r[1], r[2], r[6], r[7], r[8], r[10]
            if not raw:
                if phone or parent:
                    skipped.append(f'{name}: {r[0]}-qator — ismi yo\'q (telefon: {phone or "—"})')
                continue
            if isinstance(rest, str) and 'ketdi' in rest.lower():
                skipped.append(f'{name}: {str(raw).strip()} — «ketdi»')
                continue
            n = split_name(raw)
            if n is None:
                continue
            if isinstance(price, (int, float)) and price > 0:
                prices[int(price)] += 1
            good, bad = phones_in(phone)
            kids.append({'last': n[0], 'first': n[1], 'discount': n[2], 'raw': str(raw).strip(),
                         'birth': birth.date().isoformat() if isinstance(birth, datetime.datetime) else None,
                         'parent': ' '.join(_words(parent)), 'phones': good, 'bad_phones': bad})
        if not kids:
            continue
        groups.append({'name': name, 'order': int(m.group(1)), 'teachers': _teacher_names(ws['A2'].value),
                       'price': max(prices, key=prices.get) if prices else None, 'kids': kids})
    if 'Xodimlar' in wb.sheetnames:
        for r in wb['Xodimlar'].iter_rows(min_row=3, values_only=True):
            r = list(r) + [None] * 4
            words = _words(r[1]) if isinstance(r[0], int) else []
            if not words:
                continue
            role = 'head' if 'mudira' in str(r[2] or '').lower() else 'teacher'
            good, _bad = phones_in(r[3])
            staff.append({'last': words[0], 'first': ' '.join(words[1:]), 'role': role, 'phone': good[0] if good else None})
    groups.sort(key=lambda g: g['order'])
    return {'groups': groups, 'staff': staff, 'skipped': skipped}


class _Rollback(Exception):
    pass


def _user_for(last, first, digits, role):
    """Telefon bo'yicha mavjud hisob (ustoz maktabda ham ishlashi mumkin) yoki yangi. Qaytaradi (user, yangimi)."""
    from accounts.face_ids import next_staff_id, next_teacher_id
    from accounts.models import User
    from accounts.student_import import _unique_username
    if digits:
        existing = User.objects.filter(phone_digits=digits).order_by('id')
        user = existing.filter(role__in=[User.Role.TEACHER, User.Role.STAFF, User.Role.ADMIN]).first() or existing.first()
        if user is not None and (user.role in (User.Role.TEACHER, User.Role.STAFF, User.Role.ADMIN) or hasattr(user, 'staff_profile')):
            return user, False
        if user is not None:
            user._was = user.get_role_display()                # ota-ona hisobi — ustoz ham bo'ladi (farzandlari saqlanadi)
    else:
        user = None
    is_new = user is None
    if is_new:
        user = User(username=_unique_username(digits or f'{last}-{first}'), phone=fmt_phone(digits) if digits else '')
    user.last_name, user.first_name = last, first
    if digits:
        if is_new or not user.has_usable_password() or user.must_change_password:
            user.set_password(digits[-4:])                 # login — telefon, birinchi parol — oxirgi 4 raqam
            user.must_change_password = True
    elif is_new:
        user.set_unusable_password()                       # telefoni yo'q — kira olmaydi, panelda telefon qo'shiladi
    if role == 'head':
        user.role = User.Role.STAFF
        user.access_id = user.access_id or next_staff_id()
    else:
        user.role = User.Role.TEACHER
        user.access_id = user.access_id or next_teacher_id()
    user.save()
    return user, is_new


def _attach(user, branch, is_new):
    """Yangi hisob — faqat bog'cha filiali: `org.signals` yangi xodimni asosiy filialga (maktab) ham qo'shadi, u olib tashlanadi
    (2026-12-06 xatosi: bog'cha xodimlari maktab ro'yxatlarida chiqqan). Mavjud hisob (maktabda ham ishlaydi) — filial qo'shiladi."""
    if is_new:
        user.branches.set([branch])
    else:
        user.branches.add(branch)


def apply(data, commit=False):
    from contextlib import nullcontext

    from django.db import transaction
    from django.test.utils import override_settings

    from academics.models import Group, Subject, Teaching
    from accounts.models import Student, User
    from billing.models import BillingSettings, Discount, StudentDiscount
    from billing.services import ensure_charges, recalc_charges, rebuild_charges
    from journal import roster
    from org.models import Organization
    from panel.models import StaffProfile

    report = defaultdict(list)
    for k in ('groups_new', 'teachers_new', 'teachers_existing', 'kids_new', 'kids_dup', 'parents_new', 'discounts', 'charges'):
        report[k] = 0
    org = Organization.objects.get(kind='kindergarten')
    branch = org.branches.filter(is_active=True).order_by('pk').first()
    cfg = BillingSettings.get(org)
    if cfg.billing_start != START:
        report['warnings'].append(f'Hisob boshlanishi {cfg.billing_start} (kutilgan {START}) — o\'zgartirilmadi')
    report['skipped'] = list(data.get('skipped', []))
    fast = nullcontext() if commit else override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
    try:
        with fast, transaction.atomic():
            parents_before = User.objects.filter(role=User.Role.PARENT).count()
            people = {}
            # 1) xodimlar ro'yxati (telefon bilan)
            for s in data['staff']:
                user, is_new = _user_for(s['last'], s['first'], s['phone'], s['role'])
                _attach(user, branch, is_new)
                people[key_of(s['last'], s['first'])] = user
                label = f"{s['last']} {s['first']}"
                if s['role'] == 'head':
                    from org.centre_import import _position
                    pos = _position(HEAD_POSITION)
                    StaffProfile.objects.update_or_create(user=user, defaults={'position': pos, 'is_active': True,
                                                                               'perms': list(pos.default_perms)})
                    report['head'].append(f'{label} — {HEAD_POSITION} (panel)')
                else:
                    report['teachers_new' if is_new else 'teachers_existing'] += 1
                if not is_new:
                    branches = ', '.join(sorted({b.name for b in user.branches.exclude(pk=branch.pk)})) or '—'
                    report['existing_accounts'].append(f"{label}: {getattr(user, '_was', user.get_role_display())}, filiallari: {branches}")
                if not s['phone']:
                    report['staff_no_phone'].append(label)
            # 2) guruhlar, tarbiyachilar, bolalar
            subject, _ = Subject.objects.get_or_create(name=SUBJECT)
            kid_ids = []
            for g in data['groups']:
                group, created = Group.objects.get_or_create(branch=branch, name=g['name'],
                                                             defaults={'monthly_price': g['price'], 'year': START.year})
                report['groups_new'] += created
                for tname in g['teachers']:
                    words = tname.split(' ')
                    last, first = words[0], ' '.join(words[1:])
                    user = people.get(key_of(last, first))
                    if user is None:                       # «Xodimlar»da yo'q tarbiyachi — telefonsiz ochiladi
                        user, is_new = _user_for(last, first, None, 'teacher')
                        _attach(user, branch, is_new)
                        people[key_of(last, first)] = user
                        report['teachers_new'] += is_new
                        report['staff_no_phone'].append(f'{tname} (faqat guruh varag\'ida)')
                    Teaching.objects.get_or_create(teacher=user, subject=subject, group=group)
                    report['assigned'].append(f"{g['name']}: {tname}")
                if len(g['teachers']) < 2:
                    report['one_teacher'].append(g['name'])
                for k in g['kids']:
                    label = f"{g['name']}: {k['last']} {k['first']}".strip()
                    for b in k['bad_phones']:
                        report['bad_phone'].append(f'{label} — {b}')
                    if not k['phones']:
                        report['no_phone'].append(label)
                    if not k['last']:
                        report['short_name'].append(label)
                    birth = datetime.date.fromisoformat(k['birth']) if k['birth'] else None
                    student, state = roster.add_student(group, k['last'], k['first'], [fmt_phone(d) for d in k['phones']],
                                                        birth, k['parent'])
                    if state != 'new':
                        report['kids_dup'] += 1
                        report['dup'].append(label)
                        continue
                    report['kids_new'] += 1
                    Student.objects.filter(pk=student.pk).update(joined_on=START)   # dekabr to'liq (bo'lib hisoblanmaydi)
                    rebuild_charges(student)                       # yaratilganda bugungi sanadan bo'lingan oyni tuzatadi
                    kid_ids.append(student.pk)
                    if k['discount']:
                        pct = k['discount']
                        discount, _ = Discount.objects.get_or_create(organization=org, name=f'Chegirma {pct}%',
                                                                     defaults={'percent': pct})
                        StudentDiscount.objects.create(student=student, discount=discount, valid_from=START,
                                                       note=f"Ro'yxatda «{pct} %» (boshlang'ich kiritish)")
                        report['discounts'] += 1
                        report['discount_by_pct'].append(pct)
                        recalc_charges(student, START)
            report['charges'] = ensure_charges(kid_ids)
            from django.db.models import Count, Sum
            from billing.models import Charge
            report['december'] = dict(Charge.objects.filter(student_id__in=kid_ids, month=START, cancelled=False)
                                      .aggregate(n=Count('id'), base=Sum('base_price'), amount=Sum('amount')))
            report['parents_new'] = User.objects.filter(role=User.Role.PARENT).count() - parents_before
            if not commit:
                raise _Rollback
    except _Rollback:
        pass
    return report
