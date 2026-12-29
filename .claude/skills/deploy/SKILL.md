---
name: deploy
description: Tayyor o'zgarishlarni testdan o'tkazib my.spetion.uz saytiga chiqaradi. Faqat foydalanuvchi /deploy deb chaqirganda.
argument-hint: "[tekshir]"
disable-model-invocation: true
---

# Saytga chiqarish

`/deploy` ning o'zi — hozir tayyor turgan o'zgarishlarni **bir marta** deploy qilishga rozilik. `/deploy tekshir` — faqat test va `ship --dry`, saytga chiqarilmaydi. So'rov: $ARGUMENTS

1. **Nima ketyapti.** Prod hash — TODO.md boshida («Prod = …»). `git log --oneline <prod>..HEAD` va `git status`. Yangi narsa bo'lmasa — shuni ayt va to'xta. Chala yoki foydalanuvchi bilmaydigan o'zgarish bo'lsa — deploydan oldin so'ra. Prod bazadagi ma'lumotni o'zgartiradigan migratsiya bo'lsa — nima o'zgarishini oldin ayt.
2. Commit qilinmagan tayyor ish bo'lsa — commit.
3. `bash .claude/skills/deploy/deploy.sh test` — fonda (`run_in_background`), ~5 daqiqa. Xato bo'lsa deploy yo'q: tuzat, commit, qayta test.
4. `git push`, keyin `bash .claude/skills/deploy/deploy.sh ship`. Skript baza nusxasini oladi, sayt ochilishini tekshiradi. «DEPLOY O'TDI» chiqmasa — `/root/dep-<hash>.log` ni o'qi, qayta yuborishdan oldin sababini top.
5. Yangi imkoniyat saytda haqiqatan ko'rinishini tekshir (faqat o'qish: `source .claude/skills/lib.sh; prod_py fayl.py`, RequestFactory).
6. CHANGELOG sarlavhasi: «deploy qilindi HH:MM, prod `<hash>`»; TODO.md dagi prod hash va belgi; commit, push.
7. Javob: nima chiqdi, tekshiruv natijasi, kimga aytish kerak. Oxirida: kanalga chiqarish uchun `/post`.

Mumkin emas: `push.sh`, testni tashlab ketish, `docker compose down`, `deploy/mosquitto.prod.conf` ga yozish, so'ralmagan holda firewall yoki terminalga tegish.
