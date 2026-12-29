"""Yordamchi: kimga ochiqligi, hisobot raqamlari, AI himoyalari (ism yuborilmaydi, chegara, begona raqam) va 08:00 xulosa.
AI so'rovlari haqiqiy emas — `ai._call` o'rnida tayyor javoblar."""
import json
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace as NS
from unittest import mock

from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from academics.models import Group, Lesson, Subject, Teaching
from accounts.models import Student, User
from billing.models import BillingSettings, Charge, Payment
from billing.services import first_of_month
from journal.models import Attendance
from org.models import Branch, Organization
from tgbot import bot as tgbot
from tgbot.models import TelegramLink

from . import ai, bot, reports
from .models import AiQuestion, AssistantAccess


def usage(i=1000, o=100, r=0, w=0):
    return NS(input_tokens=i, output_tokens=o, cache_read_input_tokens=r, cache_creation_input_tokens=w)


def says(text, stop='end_turn', **kw):
    return NS(stop_reason=stop, content=[NS(type='text', text=text)], usage=usage(**kw), model='claude-opus-5-6')


def calls(name, _model='claude-opus-5-6', **args):
    return NS(stop_reason='tool_use', content=[NS(type='tool_use', id='t1', name=name, input=args)], usage=usage(), model=_model)


@override_settings(BOT_TOKEN='123:TEST', ANTHROPIC_API_KEY='k', AI_MODEL='claude-opus-5-6', AI_DAY_USD=0.5, AI_MONTH_USD=5, OPS_SSL_HOSTS=[], OPS_SERVICES=[])
class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.today = timezone.localdate()
        self.month = first_of_month(self.today)
        self.orgs = [Organization.objects.create(name=n, kind=k, order=50 + i) for i, (n, k) in enumerate([('Maktab-1', 'school'), ('Markaz-1', 'center')])]
        self.br = [Branch.objects.create(organization=o, name='B') for o in self.orgs]
        self.boss = User.objects.create_superuser('boss', password='x', phone='+998901112233')
        self.st = [self.student(f'st{i}', f'Ismi{i}', self.br[0]) for i in range(3)] + [self.student('mk', 'Markazcha', self.br[1])]
        old = self.month - timedelta(days=1)
        for s, debt in zip(self.st, (900000, 500000, 0, 300000)):
            Charge.objects.create(student=s, month=first_of_month(old), base_price=1000000, amount=1000000)
            if debt < 1000000:
                Payment.objects.create(student=s, amount=1000000 - debt, paid_on=first_of_month(old), branch=s.branch)
        self.sent = []
        p = mock.patch('tgbot.services.api', side_effect=lambda m, **kw: self.sent.append((m, kw)) or {'ok': True})
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch('assistant.bot.api', side_effect=lambda m, **kw: self.sent.append((m, kw)))
        q.start()
        self.addCleanup(q.stop)

    def student(self, login, first, branch):
        g, _ = Group.objects.get_or_create(name=f'G{branch.pk}', branch=branch)
        u = User.objects.create_user(login, password='x', role='student', first_name=first, last_name='Sirli')
        return Student.objects.create(user=u, group=g, branch=branch)

    def say(self, text, chat=7):
        tgbot.handle({'message': {'chat': {'id': chat}, 'from': {'id': chat}, 'text': text}})
        return [kw.get('text', '') for m, kw in self.sent if m == 'sendMessage']


class AccessTests(Base):
    def test_only_listed_owner_gets_assistant(self):
        TelegramLink.objects.create(user=self.boss, chat_id=7)
        with mock.patch('assistant.ai._call') as call:
            self.assertIn('Buyruqlar', self.say('Bugun nima gap?')[-1])            # ro'yxatda yo'q — oddiy bot
            parent = User.objects.create_user('ota', password='x', role='parent')
            AssistantAccess.objects.create(user=parent)                            # ro'yxatda, lekin egasi emas
            TelegramLink.objects.create(user=parent, chat_id=8)
            self.assertIn('Buyruqlar', self.say('Qarzdorlar kim?', chat=8)[-1])
            self.say('🔴 Qarzdorlar', chat=8)
            self.say('🔴 Qarzdorlar', chat=99)                                     # umuman ulanmagan chat
        call.assert_not_called()
        self.assertFalse(any('Sirli' in t for t in self.say('/start', chat=99)))

    def test_buttons_work_without_ai(self):
        AssistantAccess.objects.create(user=self.boss)
        TelegramLink.objects.create(user=self.boss, chat_id=7)
        with override_settings(ANTHROPIC_API_KEY=''):
            self.assertIn('Yordamchi', self.say('/start')[-1])
            for b in bot.BUTTONS:
                n = len(self.sent)
                self.assertNotIn("tayyorlab bo'lmadi", self.say(b)[-1])
                self.assertGreater(len(self.sent), n)
            self.assertIn('AI hali ulanmagan', self.say('salom')[-1])
        self.assertEqual(AiQuestion.objects.count(), 0)

    def test_linking_shows_assistant_buttons(self):
        AssistantAccess.objects.create(user=self.boss)
        with mock.patch('assistant.ai._call') as call:
            tgbot.handle({'message': {'chat': {'id': 7}, 'from': {'id': 7}, 'contact': {'phone_number': '998901112233', 'user_id': 7}}})
            self.assertIn('Qarzdorlar', str(self.sent[-1][1]['reply_markup']))
            self.assertIn('Yordamchi', self.say('📝 Baholar')[-1])
        call.assert_not_called()

    def test_unlink_command_still_works(self):
        AssistantAccess.objects.create(user=self.boss)
        TelegramLink.objects.create(user=self.boss, chat_id=7)
        self.say('/chiqish')
        self.assertFalse(TelegramLink.objects.exists())

    def test_command(self):
        with self.assertRaises(CommandError):
            call_command('assistant_access', 'st0', stdout=StringIO())             # egasi emas
        call_command('assistant_access', 'boss', stdout=StringIO())
        self.assertTrue(AssistantAccess.objects.get(user=self.boss).digest)
        call_command('assistant_access', stdout=StringIO())
        call_command('assistant_access', 'boss', '--off', stdout=StringIO())
        self.assertFalse(AssistantAccess.objects.exists())

    def test_one_question_at_a_time(self):
        AssistantAccess.objects.create(user=self.boss)
        TelegramLink.objects.create(user=self.boss, chat_id=7)
        cache.add(f'assistant-busy:{self.boss.pk}', 1, 60)
        with mock.patch('assistant.ai._call') as call:
            self.assertIn('kuting', self.say('savol')[-1])
        call.assert_not_called()


class ReportTests(Base):
    def org(self, d, name):
        return next(r for r in d['tashkilotlar'] if r['tashkilot'] == name)

    def test_debtors(self):
        d = reports.debtors(self.boss, limit=1)
        m = self.org(d, 'Maktab-1')
        self.assertEqual((m['qarzdor'], m['qarz']), (2, 1400000))
        self.assertEqual(m['eng_katta'], [{'oquvchi': self.st[0].pk, 'guruh': f'G{self.br[0].pk}', 'qarz': 900000}])
        self.assertEqual(d['jami_qarz'], 1700000)
        self.assertEqual([r['tashkilot'] for r in reports.debtors(self.boss, 'Markaz-1')['tashkilotlar']], ['Markaz-1'])
        self.assertIn('900 000', reports.render(d))
        self.assertIn('Ismi0', reports.render(d))

    def test_day_income_by_org_without_voided(self):
        Payment.objects.create(student=self.st[0], amount=250000, paid_on=self.today, branch=self.br[0])
        Payment.objects.create(student=self.st[1], amount=99000, paid_on=self.today, branch=self.br[0], voided=True)
        d = reports.day(self.boss)
        m = self.org(d, 'Maktab-1')
        self.assertEqual((m['tushum'], m['tolov_soni']), (250000, 1))
        self.assertIsNone(m['keldi'])                                             # terminal yo'q — «kelmadi» deb aytilmaydi
        self.assertEqual(d['jami_tushum'], 250000)

    def test_unmarked_holiday_is_pointed_out(self):
        from access.models import AccessEvent, Device
        dev = Device.objects.create(name='K', branch=self.br[0])
        day = reports.last_workday(self.today)
        self.assertIn('Dam olish kunlari', self.org(reports.day(self.boss, day), 'Maktab-1')['eslatma'])
        at = timezone.make_aware(timezone.datetime(day.year, day.month, day.day, 8, 30))
        AccessEvent.objects.create(device=dev, student=self.st[0], occurred_at=at)
        m = self.org(reports.day(self.boss, day), 'Maktab-1')
        self.assertEqual((m['keldi'], m['kelmadi'], m.get('eslatma')), (1, 2, None))

    def test_month_equals_founder_page(self):
        from panel.owner_stats import build_report
        Payment.objects.create(student=self.st[0], amount=250000, paid_on=self.today, branch=self.br[0])
        d, rep = reports.month(self.boss), build_report(self.boss, self.today, self.today)
        self.assertEqual(d['jami']['tushum'], int(rep['grand']['income_m']))
        self.assertEqual(self.org(d, 'Maktab-1')['eski_qarzdan'], 250000)
        self.assertEqual(len(reports.month(self.boss, None, 'Maktab-1')['tashkilotlar']), 1)

    def test_risk_needs_study_sign_not_only_debt(self):
        t = Teaching.objects.create(group=self.st[0].group, subject=Subject.objects.create(name='F'),
                                    teacher=User.objects.create_user('u', password='x', role='teacher'))
        ls = Lesson.objects.create(teaching=t, weekday=0, period=1, start='09:00', end='09:45')
        for i in range(1, 9):
            Attendance.objects.create(student=self.st[2], lesson=ls, date=self.today - timedelta(days=i), status='absent' if i <= 6 else 'present')
            Attendance.objects.create(student=self.st[0], lesson=ls, date=self.today - timedelta(days=i), status='present')
        m = self.org(reports.risk(self.boss), 'Maktab-1')
        self.assertEqual([r['oquvchi'] for r in m['royxat']], [self.st[2].pk])    # st0 qarzdor, lekin darsga keladi
        self.assertIn('6 kun ketma-ket kelmagan', m['royxat'][0]['sabab'])

    def test_terminal_scan_overrides_teacher_absent(self):
        from access.models import AccessEvent, Device
        t = Teaching.objects.create(group=self.st[0].group, subject=Subject.objects.create(name='F'),
                                    teacher=User.objects.create_user('u', password='x', role='teacher'))
        ls = Lesson.objects.create(teaching=t, weekday=0, period=1, start='09:00', end='09:45')
        ls2 = Lesson.objects.create(teaching=t, weekday=0, period=2, start='10:00', end='10:45')
        for s in self.st[:2]:
            for i in range(1, 7):
                Attendance.objects.create(student=s, lesson=ls, date=self.today - timedelta(days=i), status='absent')
                Attendance.objects.create(student=s, lesson=ls2, date=self.today - timedelta(days=i), status='excused')
            Attendance.objects.create(student=s, lesson=ls, date=self.today - timedelta(days=7), status='excused')
        dev = Device.objects.create(name='K', branch=self.br[0])
        for i in range(1, 7):
            AccessEvent.objects.create(device=dev, student=self.st[0], occurred_at=timezone.now() - timedelta(days=i))
        found = self.org(reports.risk(self.boss), 'Maktab-1')['royxat']
        self.assertEqual([r['oquvchi'] for r in found], [self.st[1].pk])          # st0 terminaldan o'tgan
        self.assertEqual(found[0]['sabab'][:2], ['6 kun ketma-ket kelmagan', '30 kunda 6 dars kunidan 6 tasini qoldirgan'])

    def test_last_workday(self):
        from datetime import date
        self.assertEqual(reports.last_workday(date(2026, 12, 28)), date(2026, 12, 26))      # dushanba → shanba
        self.assertEqual(reports.last_workday(date(2026, 12, 29)), date(2026, 12, 28))


class AiTests(Base):
    def ask(self, q, *answers):
        with mock.patch('assistant.ai._call', side_effect=answers) as call:
            out = ai.ask(self.boss, q)
        self.calls = call.call_args_list
        return out

    def test_names_never_sent_but_shown(self):
        tok = f'[O{self.st[0].pk}]'
        out = self.ask('Eng katta qarzdor kim?', calls('qarzdorlar', nechta=1), says(f"Eng katta qarz: {tok}, 900 000 so'm."))
        self.assertIn("Ismi0", out)
        self.assertIn("900 000 so'm", out)
        self.assertNotIn('⚠️', out)
        sent = str([c.args for c in self.calls])
        self.assertIn(tok, sent)
        self.assertNotIn('Ismi', sent)
        self.assertNotIn('Sirli', sent)
        row = AiQuestion.objects.get()
        self.assertNotIn('Ismi', row.answer)
        self.assertEqual((row.tools, row.error), ('qarzdorlar', ''))
        self.assertEqual(row.cost, Decimal('0.012'))                               # 2 × (1000×4 + 100×20) / 1 mln

    def test_invented_number_is_flagged(self):
        self.assertIn('⚠️', self.ask('Qarz qancha?', calls('qarzdorlar'), says("Jami 7 777 000 so'm.")))
        self.assertIn('⚠️', self.ask('Qarz qancha?', calls('qarzdorlar'), says("Jami 1.7 mln so'm.")))
        self.assertNotIn('⚠️', self.ask('Qarz qancha?', calls('qarzdorlar'), says("Jami 1 700 000 so'm.")))

    def test_html_escaped_and_unknown_token(self):
        out = self.ask('x', says('<b>[O999999]</b>'))
        self.assertIn('&lt;b&gt;', out)
        self.assertIn("noma'lum", out)

    def test_bad_tool_input_returned_as_error(self):
        self.ask('x', calls('qarzdorlar', tashkilot="Yo'q maktab"), calls('drop_table'), calls('kunlik_holat', sana='2999-01-01'), says('Bilmadim.'))
        results = [b for m in self.calls[0].args[0] if m['role'] == 'user' and isinstance(m['content'], list) for b in m['content']]
        self.assertEqual([b['is_error'] for b in results], [True] * 3)

    def test_budget_stops_before_call(self):
        AiQuestion.objects.create(user=self.boss, question='q', cost=Decimal('0.5'))
        self.assertIn('Bugungi AI xarajat chegarasi', self.ask('x', says('ok')))
        self.assertEqual(self.calls, [])
        AiQuestion.objects.create(user=self.boss, question='q', cost=Decimal('5'))
        self.assertIn('Shu oy uchun', self.ask('x', says('ok')))

    def test_refusal_cutoff_and_loop(self):
        self.assertIn('javob bermadi', self.ask('x', says('', stop='refusal')))
        self.assertIn('tugata olmadi', self.ask('x', says('yarim', stop='max_tokens')))
        self.assertIn('murakkab', self.ask('x', *[calls('qarzdorlar')] * ai.MAX_STEPS))
        self.assertEqual(AiQuestion.objects.exclude(error='').count(), 3)

    def test_follow_up_keeps_history(self):
        self.ask('Maktabda qarz?', says('Javob bir'))
        self.ask('Markazda-chi?', says('Javob ikki'))
        first = self.calls[0].args[0]
        self.assertEqual([m['content'] for m in first[:2]], ['Maktabda qarz?', 'Javob bir'])

    def test_system_tool_only_for_superuser(self):
        self.assertIn('tizim_holati', [t['name'] for t in ai.tool_defs(self.boss)])
        self.boss.is_superuser = False
        with mock.patch('org.scope._is_all', return_value=True):
            self.assertNotIn('tizim_holati', [t['name'] for t in ai.tool_defs(self.boss)])
        self.assertFalse(reports.system(self.boss)['ruxsat'])

    def test_real_client_request_and_errors(self):
        """Haqiqiy kutubxona, lekin tarmoqsiz: so'rov shakli to'g'ri va xatolar tushunarli matnga aylanadi."""
        import anthropic
        import httpx2
        seen = []

        def answer(status, body):
            def handler(request):
                seen.append((request, json.loads(request.content)))
                return httpx2.Response(status, json=body)
            real = anthropic.Anthropic
            return mock.patch('anthropic.Anthropic', lambda **kw: real(**{**kw, 'max_retries': 0},
                              http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler))))
        ok = {'id': 'm', 'type': 'message', 'role': 'assistant', 'model': 'claude-opus-5-6', 'stop_reason': 'end_turn', 'stop_sequence': None,
              'content': [{'type': 'text', 'text': 'Salom'}], 'usage': {'input_tokens': 10, 'output_tokens': 5}}
        with answer(200, ok):
            self.assertEqual(ai.ask(self.boss, 'x'), 'Salom')
        req, body = seen[0]
        self.assertEqual((body['model'], body['output_config'], body['fallbacks']), ('claude-opus-5-6', {'effort': 'low'}, 'default'))
        self.assertIn('server-side-fallback-2026-07-01', req.headers['anthropic-beta'])
        err = lambda t, m: {'type': 'error', 'error': {'type': t, 'message': m}}
        with answer(401, err('authentication_error', 'bad key')):
            self.assertIn('kaliti ishlamayapti', ai.ask(self.boss, 'x'))
        with answer(400, err('invalid_request_error', 'Your credit balance is too low')):
            self.assertIn('pul tugagan', ai.ask(self.boss, 'x'))
        with answer(500, err('api_error', 'x')):
            self.assertIn('xizmatida xato', ai.ask(self.boss, 'x'))


class DigestTests(Base):
    def test_sent_once_a_day(self):
        AssistantAccess.objects.create(user=self.boss)
        TelegramLink.objects.create(user=self.boss, chat_id=7)
        for _ in range(2):
            call_command('send_digest', stdout=StringIO())
        texts = [kw['text'] for m, kw in self.sent if m == 'sendMessage']
        self.assertEqual(sum('xulosasi' in t for t in texts), 1)
        self.assertIn('1 700 000', '\n'.join(texts))

    def test_off_or_not_owner(self):
        AssistantAccess.objects.create(user=self.boss, digest=False)
        TelegramLink.objects.create(user=self.boss, chat_id=7)
        call_command('send_digest', stdout=StringIO())
        self.assertEqual(self.sent, [])

    def test_long_text_is_split(self):
        parts = list(bot.chunks('\n'.join(['<b>qator</b>' * 5] * 200)))
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(len(p) <= bot.LIMIT for p in parts))
