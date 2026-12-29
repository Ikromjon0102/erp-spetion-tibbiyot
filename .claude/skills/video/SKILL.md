---
name: video
description: Spetion tizimi bo'yicha qisqa video qo'llanma tayyorlaydi (demo baza, brauzer suratlari, izoh yozuvi yoki ovoz). "Video qo'llanma qilib ber" deyilganda.
argument-hint: "<mavzu> [telefon | kompyuter]"
---

# Video qo'llanma

Mavzu: $ARGUMENTS

Avval xotiradagi `project-video-guides.md` ni o'qi (ovoz, kredit, oldingi xatolar). Ish joyi: `datalar/videolar/pipeline/` (gitga kirmaydi).

1. **Ssenariy**: 4–7 qadam, 40–90 soniya, bitta ish haqida. Imkoniyat saytda haqiqatan bormi — koddan tekshir. Ustoz va ota-onaga telefon, rahbar va kassirga kompyuter ko'rinishi.
2. **Demo baza**: eng yaqin `seed_*.py` dan nusxa, alohida `demo_*.sqlite3`, faqat to'qima ismlar. Server: `DEBUG=1 SECRET_KEY=<ixtiyoriy> SQLITE_PATH=…`, `runserver 127.0.0.1:<bo'sh port> --noreload`. SMS bor bo'lsa — `run_demo.py` / `run_guide.py` (soxta Eskiz).
3. **Suratlar**: `shots_*.py` dan nusxa; bosiladigan joy qizil ramkada. Bir vaqtda faqat bitta surat skripti. Hammasini ochib ko'r.
4. **Yig'ish**: `build_salary.py` dagi `build_fast` (ffmpeg); moviepy sekin. Standart — ovozsiz, izoh yozuvi bilan.
5. **Ovoz** (so'ralsa): matn `ovoz/<mavzu>.txt` ga abzaslab; foydalanuvchi ElevenLabs saytida Akmal bilan qiladi va mp3 beradi, `split_audio` bilan joylanadi. «Adam» ovozi ishlatilmaydi. Kreditli so'rovdan oldin narxini ayt.
6. **Tekshir**: videodan 4–5 kadr ol va qara; davomiyligi, matn sig'ishi, haqiqiy ism yo'qligi.

Natija `datalar/videolar/<kimga>-<mavzu>-<telefon|kompyuter>.mp4`. O'zing yoqqan server va brauzerni o'chir. Javobda: yo'l, davomiyligi, qadamlar, yuborish uchun 2–3 qatorli matn. Kanalga chiqarish — faqat foydalanuvchi aytsa (`/post`). Xotira faylini yangila.
