"""Eski med.spetion.uz (SQLite) bazasida Tibbiyot Face ID larini yangi oraliqqa ko'chirish — ESKI SERVERDA, terminallar bilan bir payt.

Qoida accounts/face_ids.py · tibbiyot_id bilan bir xil (bu fayl eski serverda Django'siz ishlaydi, shuning uchun nusxasi shu yerda):
o'quvchi 9xxx -> 2xxxx (9001 -> 20001), ustoz 7xxx -> 27xxx, xodim 8xxx -> 28xxx.
`access_id` va `employee_no` ustunli hamma jadval yangilanadi (o'quvchi, foydalanuvchi, kirish-chiqish tarixi, yuz holati...).
Oldidan bazaning to'liq nusxasi olinadi. Standart — SINOV (hech narsa yozilmaydi).

    python3 renumber_old_med.py --db /var/www/med-spetion/data/db.sqlite3
    python3 renumber_old_med.py --db /var/www/med-spetion/data/db.sqlite3 --apply
"""
import argparse
import sqlite3
import time
from pathlib import Path


def tibbiyot_id(old):
    s = str(old or '').strip()
    if len(s) != 4 or not s.isdigit():
        return None
    n = int(s)
    if 9001 <= n <= 9999:
        return str(n + 11000)
    if 7001 <= n <= 8999:
        return str(n + 20000)
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--db', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--backup-dir', default='/root/backups')
    a = ap.parse_args()
    db = sqlite3.connect(a.db, timeout=30)
    tables = [r[0] for r in db.execute("select name from sqlite_master where type='table'")]
    targets = []
    for t in tables:
        cols = [r[1] for r in db.execute(f'pragma table_info("{t}")')]
        targets += [(t, c) for c in cols if c in ('access_id', 'employee_no')]
    if a.apply:
        Path(a.backup_dir).mkdir(parents=True, exist_ok=True)
        dst = Path(a.backup_dir) / f'med-db-before-renumber-{time.strftime("%Y%m%d-%H%M%S")}.sqlite3'
        b = sqlite3.connect(dst)
        db.backup(b)
        b.close()
        print(f'Zaxira: {dst}')
    total = 0
    with db:
        for t, c in targets:
            rows = db.execute(f'select rowid, "{c}" from "{t}" where "{c}" is not null and "{c}" <> \'\'').fetchall()
            changes = [(tibbiyot_id(v), rid) for rid, v in rows if tibbiyot_id(v)]
            other = sorted({v for _, v in rows if not tibbiyot_id(v)})
            print(f'{t}.{c}: {len(rows)} ta qiymat, almashadi {len(changes)}'
                  + (f' · qoidaga tushmaydi: {", ".join(map(str, other[:8]))}{" ..." if len(other) > 8 else ""}' if other else ''))
            if changes:
                ex = rows[0]
                print(f'    masalan: {ex[1]} -> {tibbiyot_id(ex[1]) or "(o`zgarmaydi)"}')
            if a.apply:
                db.executemany(f'update "{t}" set "{c}" = ? where rowid = ?', changes)
            total += len(changes)
        if not a.apply:
            db.rollback()
    db.close()
    print(f'Jami: {total} ta qiymat' + (' YOZILDI' if a.apply else " — SINOV, hech narsa yozilmadi (--apply)"))


if __name__ == '__main__':
    main()
