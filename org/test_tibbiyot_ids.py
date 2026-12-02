"""Tibbiyot Face ID oralig'i: qoida, eski baza skripti, taxallus (ko'chirish 2026-12-02)."""
import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from django.test import SimpleTestCase, TestCase

from access.models import AccessAlias
from accounts.face_ids import next_student_id, tibbiyot_id
from org.management.commands.import_old_med import Command

ROOT = Path(__file__).resolve().parent.parent


UTF8 = {**os.environ, 'PYTHONIOENCODING': 'utf-8'}      # Windows konsoli kodlashi testni buzmasin


class RuleTests(SimpleTestCase):
    def test_rule(self):
        self.assertEqual([tibbiyot_id(x) for x in ('9001', '9129', '7001', '8001', '8028')],
                         ['20001', '20129', '27001', '28001', '28028'])
        self.assertEqual([tibbiyot_id(x) for x in ('20001', '10001', '7000', 'abc', '', None)], [None] * 6)

    def test_import_accepts_already_renumbered(self):
        self.assertEqual(Command.tib_id('20005'), '20005')       # terminal va eski baza ertalab ko'chirilgan
        self.assertEqual(Command.tib_id('9005'), '20005')        # ko'chirilmagan bo'lsa ham shu raqam
        self.assertEqual(Command.tib_id('7010'), '27010')

    def test_old_db_script_matches_rule(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        from renumber_old_med import tibbiyot_id as copy
        for x in ('9001', '9999', '7001', '8999', '20001', '10500', 'x'):
            self.assertEqual(copy(x), tibbiyot_id(x))

    def test_old_db_script_dry_run_then_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'old.sqlite3'
            con = sqlite3.connect(db)
            con.executescript("""
                create table accounts_student (id integer primary key, access_id varchar unique);
                create table accounts_user (id integer primary key, access_id varchar unique, role varchar);
                create table access_accessevent (id integer primary key, employee_no varchar);
                insert into accounts_student values (1, '9001'), (2, '9002');
                insert into accounts_user values (1, '7001', 'teacher'), (2, '8001', 'staff'), (3, null, 'parent');
                insert into access_accessevent values (1, '9001'), (2, '7001'), (3, 'abc');
            """)
            con.commit(); con.close()
            script = str(ROOT / 'tools' / 'renumber_old_med.py')
            out = subprocess.run([sys.executable, script, '--db', str(db)], capture_output=True, text=True, encoding='utf-8', env=UTF8)
            self.assertIn('SINOV', out.stdout)
            def q(sql):
                with closing(sqlite3.connect(db)) as c:
                    return c.execute(sql).fetchall()
            self.assertEqual(q('select access_id from accounts_student order by id'), [('9001',), ('9002',)])
            subprocess.run([sys.executable, script, '--db', str(db), '--apply', '--backup-dir', tmp], check=True, capture_output=True, env=UTF8)
            self.assertEqual(q('select access_id from accounts_student order by id'), [('20001',), ('20002',)])
            self.assertEqual(q('select access_id from accounts_user order by id'), [('27001',), ('28001',), (None,)])
            self.assertEqual(q('select employee_no from access_accessevent order by id'), [('20001',), ('27001',), ('abc',)])
            self.assertTrue(list(Path(tmp).glob('med-db-before-renumber-*.sqlite3')))


class AliasAndAllocationTests(TestCase):
    def test_teacher_alias_resolves_5_digit_ids(self):
        AccessAlias.objects.create(employee_no='27010', access_id='7003')
        self.assertEqual(AccessAlias.canonical('27010'), '7003')
        self.assertEqual(AccessAlias.canonical('9001'), '9001')

    def test_tibbiyot_range_does_not_shift_new_student_ids(self):
        self.assertEqual(next_student_id({'9001', '9002', '20001', '20129'}), '9003')
