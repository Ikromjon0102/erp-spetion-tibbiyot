---
name: post
description: Spetion tizimidagi yangiliklarni @spetion_app Telegram kanaliga post qilib chiqaradi. Faqat foydalanuvchi /post deb chaqirganda.
argument-hint: "[mavzu | qoralama | tuzat <raqam>]"
disable-model-invocation: true
---

# Telegram kanalga post

Foydalanuvchi so'rovi: $ARGUMENTS

`/post` ning o'zi bitta post chiqarishga rozilik. «qoralama» deyilsa — matnni ko'rsat, yuborma. «tuzat 25 …» — o'sha postni `--edit` bilan tuzat.

## Tartib
1. **Mavzu.** Berilgan bo'lsa — shu haqida. Bo'sh bo'lsa — `datalar/telegram/posts.json` dagi oxirgi postdan keyin CHANGELOG.md ga qo'shilgan ishlar (`git log -p <commit>.. -- CHANGELOG.md`). Oxirgi post matnlarini ham o'qi, takrorlama.
2. **Faqat saytda ishlayotgan narsa.** CHANGELOG sarlavhasida «deploy qilindi» bo'lmasa, yozma. Yangilik bo'lmasa — post chiqarma, shuni ayt.
3. **Matn** `datalar/telegram/<sana>-<mavzu>.html` ga. Qoidalar pastda.
4. **Rasm yoki video** (ixtiyoriy): faqat demo bazadan, to'qima ismlar bilan. Rasmni yuborishdan oldin ochib ko'r.
5. `python .claude/skills/post/send.py <fayl> [--photo … | --video …] --check`, keyin `--check` siz bir marta yubor. Ulanish xatosi bo'lsa qayta yuborma, avval https://t.me/s/spetion_app ni tekshir.
6. Yangi video qo'llanma bo'lsa — mundarija (16-post, `datalar/videolar/pipeline/tg_channel.py`) ham yangilansin.
7. Javobda: havola va postning to'liq matni.

## Matn qoidalari
- O'zbekcha, lotin, sodda va qisqa. O'quvchi — kassir, ustoz, rahbar, ota-ona; dasturchi emas. Kod, fayl, server, hash so'zlari yo'q.
- Shakl: `🆕 <b>Sarlavha</b>`, keyin har yangilik — nima o'zgardi va kimga qanday foydasi, 1–3 qator. Eng muhimi birinchi. Kim nima qilishi kerak bo'lsa, oxirida bitta qator.
- Teglar: `<b> <i> <u> <s> <a> <code> <blockquote>`. Rasm yoki video bilan 1024 belgigacha, matnning o'zi 4096 gacha; 900 dan oshmagani yaxshi.
- Oxirida mos heshteglar: #rahbarlar #kassir #ustozlar #markaz #otaonalar
- **Kanal ochiq:** haqiqiy ism, telefon, qarz, tushum summasi, ichki muhokama, xavfsizlik kamchiligi, hali tasdiqlanmagan reja yozilmaydi. Shubha bo'lsa — yuborishdan oldin so'ra.
