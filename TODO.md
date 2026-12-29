# Qilinadigan ishlar

## ▶ Shu yerdan davom (2026-12-09)
Prod = `fe8c491` (30.12 00:22), `main` = origin/main. Deploy tartibi — `docs/runbook.md` boshida. Oxirgi ishlar: CHANGELOG.md tepasi.

**Founder yordamchisi (29.12)** — `assistant/`, yoqish tartibi `docs/runbook.md`
- [x] Tugmalar, 08:00 xulosa, AI qatlami, testlar; hisobotlar prod ma'lumotida o'qish rejimida tekshirildi
- [x] (29.12 17:48, prod `d2b4c3f`) Deploy, faqat foydalanuvchiga ochildi, cron 08:00
- [x] (29.12) Foydalanuvchi botga ulandi, 5 ta tugmani sinadi
- [x] (29.12 22:18, prod `9575680`) «Ketishi mumkin» tuzatishi deploy qilindi (terminal skani hisobga olinadi)
- [ ] Ustoz «kelmadi» qo'ygan, lekin terminaldan o'tgan bolalar — davomat aniqligi, zavuchlar bilan ko'rish
- [ ] (boshqa kunga qoldi, 29.12) API kaliti (foydalanuvchi) → haqiqiy savollar bilan sinash, narxini o'lchash
- [ ] Foydalanuvchi tekshirgach — founderga ochish; keyinroq filial rahbarlariga (faqat o'z filiali)
- [ ] 29.12 dan maktablarda o'quvchi yo'q (ta'til?) — «Dam olish kunlari»ga yozilmagan

**Ketmagan SMS (29.12)** — yuborgan odam o'zi hal qiladi
- [x] Bildirishnoma, panelda ogohlantirish, «Ketmagan SMSlar» sahifasi, testlar
- [x] (30.12 00:22, prod `fe8c491`) Deploy; 08:00 da Azizaga birinchi bildirishnoma ketadi — kelganini tekshirish
- [ ] 22.12 va 25.12 da Eskiz rad etgan 65 ta SMS (REJECTED) sababini Eskiz'dan so'rash

**Skillar (29.12)** — `.claude/skills/`: `/post`, `/deploy`, `/tekshir`, `/qarzdorlar`, `/video`, `/xabar`
- [x] Yozildi; test, sinov deploy (serverga chiqarmasdan), ko'rik va Excel yangilash sinaldi
- [ ] 29.12 10:03–10:08 dagi 137 ta qarz SMS'i ketmagan (Eskiz'ga ulanish uzilgan) — qayta yuborish foydalanuvchida

**To'lovni tasdiqlash, maktabda qo'shimcha guruh (29.12)**
- [x] Kod va testlar
- [x] (29.12 10:49, prod `5929539`) Deploy; maktablarda qo'shimcha guruhdan qolgan faol hisob yo'q (tekshirildi)

**Muzlatish maktablarda (29.12)**
- [x] Kod va testlar: maktab o'quvchisi kartasida ham «Muzlatish» (≤14 kun)
- [x] (29.12 10:05, prod `0066011`) Deploy
- [ ] Aniqlashtirish: (14 kun qoladi, jiddiy sabab bo'lsa ikkinchi 14 kun ochiladi — 29.12) muzlatilgan kunlarda davomat «kelmadi» hisoblanishi

**Chorak imtihoni, qog'oz variant (25.12)**
- [x] Kod: chorak imtihonini ochish, platformadagi sinflar ustozlarga chiqmaydi
- [x] (25.12 15:47, prod `0202e4f`) Deploy, migratsiya `exams/0002`
- [x] (25.12) Ikkala maktabda 2-chorak imtihoni ochildi, muddat 19:00 (Asosiyda 8–10 platformada, Tibbiyotda hamma sinf qog'ozda)
- [ ] Zavuchlar: muddatdan keyin natijalarni tekshirib tasdiqlaydi

**Ota-ona va ustoz ilovasi: yangi g'oyalar (25.12, muhokamada)**
- [ ] Xulq-atvor balli: Nizom loyihasi yozildi (Claude hujjati, havola egasida) — chorakda 100 ball, 4 daraja (−2/−5/−15/−30), rag'bat ballari. Avval maktab muhokamasi va 1–2 sinfda sinov, keyin kod (4-chorak)
- Baho qo'yishda izoh maydoni — rejadan olindi (29.12, ustoz vaqtini oladi). Ota-onalardan talab bo'lsa: faqat past bahoda bir bosishli tayyor sabablar, ixtiyoriy
- [ ] Taklif va shikoyat bo'limi; e'longa rasm va «Ko'proq» menyusi; «Bolamni olib ketaman» — kim qabul qilishi aniqlanadi

**Dashboard to'lov tarkibi (23.12)**
- [x] (23.12) «To'langan» ostida shu oy uchun / eski qarzlar / oldindan; «%» va «To'lanmagan» shu oy bo'yicha — founder savoli (Tibbiyot)
- [x] (24.12 00:26, prod `d5d034f`) Deploy
- [x] (24.12 00:35, prod `9bde2fc`) «%» va ko'rinish tuzatishi — Tibbiyot paneli toza, 86%
- [ ] Founderga qisqa javob (foydalanuvchi yuboradi)

**Markaz dars jadvali (20.12)**
- [x] (21.12, prod `2fe8d90`) Markaz uchun yangi jadval — founder o'zimiz chizgan namunani tanladi (edutizim tartibi emas): xonalar × vaqt, ustozlar, ro'yxat, toq/juft, bo'sh xonalar, to'qnashuv, davomat belgisi
- [x] (21.12) Video «Xonalar va dars jadvali» (kompyuter, 57 s) + filial rahbarlariga xabar matni tayyor — founder yuboradi
- [ ] Markaz: «7 - room asosiy» va «Offmart 6» da toq kunlarda vaqti to'qnashgan guruhlar — filial rahbari xonani to'g'rilaydi (prodda yana: Qo'g'ay toq kunlar 1-xona, IELTS zone juft kunlar 4-xona); «3-room asosiy», «6 - room asosiy» xonalarini qo'shish (edutizim'da bor)
- [ ] Ma'lumot: markazda 58 guruhda xona yo'q, Junior filialida xonalar ro'yxati bo'sh — rahbarlar «Sozlamalar → Xonalar» da to'ldiradi
- [x] (21.12, prod `2fe8d90`) Deploy: «Xonalar» menyuda
- [ ] Asosiy maktab: skansiz-lekin-keldi ro'yxatidagi 66 o'quvchini (9 + 57) qayta rasmga olish; bir haftadan keyin hisobotni qayta chiqarish

**Ota-onalar Telegram (20.12)**
- [x] (20.12 10:12, prod `9562516`) Deploy. Endi sinf rahbarlariga: «Mening sinfim» → yo'riqnoma nusxasi + video `ota-onalar-telegram-botga-ulanish.mp4` sinf guruhiga
- [ ] Bir haftadan keyin: Asosiy maktabda ulanganlar soni (20.12: 5/522), ulanmaganlarga sinf rahbari qo'ng'iroq qiladi
- [ ] Imtihon natijasi tasdiqlanganda ota-onaga Telegram xabari (founder javob bermadi — keyin so'rash)

**Tekshirildi (09.12)**
- [x] Tibbiyot: gateway'dan keyingi birinchi o'quv kuni skanlar davomatga tushdi — 09.12 da 112/121 keldi (founder tasdiqladi)
- [x] Bog'cha: oshxona 9-dekabrda 7-kun taomnomasini pishirdi — sikl hisobi to'g'ri (founder tasdiqladi)
- [ ] 8-dekabr uchun qo'yilgan bir martalik menyu (`MealPlan.extra_date`) o'zi eskiradi — tegish shart emas
- [x] (11.12 20:31) Bog'cha yangi 12 kunlik menyusi yuklandi (meals 0005, hafta kunlariga bog'langan): 12.12 shanba — 12-kun, 14.12 dushanba — 1-kun. Founder shu haftani 1-hafta desa: panel → Taomnoma → Sozlamalar → «Bugun sikldagi nechanchi kun»

**10.12 tekshirish**
- [x] (11.12 tekshirildi: FaceRemoval bo'sh, 9288 uchun FaceSync yo'q) Asosiy: Face ID 9288 4 terminaldan olindimi (`FaceRemoval` bo'sh, `FaceSync` yo'q) va kechki soxta «kirish» yozuvlari to'xtadimi. O'quvchining o'zini rasmga olish kerak
- [x] (10.12 21:05, prod `a2511a0`, migratsiyalar billing 0009/0010) Deploy: o'quvchi rasmini o'chirish, to'lov oyi, davomat jurnali, 58 mm chek, kutayotganlar, ustoz sahifasida dars soatlari — migratsiyalar `billing/0009`, `0010`. Deploydan keyin: markaz kassasida chek 58 mm chiqishini, Asosiy kassada 80 mm QR telefon bilan o'qilishini sinash
- [ ] Prodda guruhsiz markaz o'quvchilari bormi (kutish yozuvisiz eski guruhsizlar) — joylanganda `place` ularni NO_GROUP oylardan kutishda deb oladi; sonini deploydan keyin ko'rish
- [ ] Aka-uka/opa-singil adashishi: founder'dan adashayotgan juftlar ro'yxati; tavsiya — terminal oldida yangi rasm, bitta terminalda 1:N chegarasini oshirib sinash, kerak bo'lsa faqat shularga yuz+karta/PIN. Asosiyda bir ota-onali 55 oila (121 bola)

**Markaz filiali: edutizim'dan ko'chirish (10.12)**
- [x] Ma'lumot olindi (founder bergan hisob bilan, faqat o'qish): 63 guruh (ustoz, kunlar 246=Du/Ch/Ju · 357=Se/Pa/Sh, vaqt, xona, kurs/daraja), 808 guruhdagi o'quvchi (7 muzlatilgan), 416 guruhdan chiqqan, 77 yangi (guruhsiz), 213 arxiv, 21 ustoz, 9 kurs. Fayl: `datalar/o'quv markaz/markaz-edutizim-2026-12-10/edutizim_markaz_2026-12-10.json` (shaxsiy ma'lumot, repoda emas) + 63 guruh Excel
- [x] Eski balans o'tkazilmaydi (founder, 10.12) — eski qarzlar rahbarga Excel («Eski balanslar» varag'i)
- [x] Import kodi + prodda sinov (10.12): 27 guruh moslandi, 36 yangi, 369 moslandi / 352 yangi o'quvchi, 29 qaytariladi, 43 chiqqanlarga. Hisobot `Markaz_edutizim_import_sinov_2026-12-10.xlsx`
- [x] Ikkinchi fan sanasi xatosi tuzatildi (53 ta, +3,9 mln) 10.12 20:34
- [x] Prodga yozildi 10.12 20:18 (zaxira `erp-before-markaz-edutizim-20261210-1508.sql.gz`): 64 guruh, 687 faol o'quvchi, dekabr 224,6 mln
- [ ] Rahbar: 7 muzlatilganni panelda muzlatish; «Ism tekshiruvi» (35) va «Chiqqanlarga o'tdi» (43) varaqlarini ko'rish; bo'sh «Guruh T 17-19»ni arxivlash
- [x] (10.12 21:26) edutizim «yangi» 77 tadan 76 tasi guruhida bor; 1 guruhsiz «Kutayotganlar»ga qo'shildi (jami 2) — rahbar guruhga joylaydi
- [ ] Founderga: edutizim parolini almashtirish
- [x] (10.12 22:33) Bosqich sanalari edutizim'dan (`set_stage_dates`, zaxira `erp-before-markaz-stagedates-20261210-1733.sql.gz`): 63 guruh; 55 tasi 31.12 da tugaydi (17.12 dan «Tugayapti»), 2 — 31.01, 1 — muddati o'tgan (30.11). 5 ta «tekshiring»: 4 tasida edutizim'da yil 2025 deb yozilgan (01.10.2026 deb olindi), 1 tasi 15.10–30.04 (7 oy deb, 14.05 tugaydi) — rahbar panel «Bosqichlar»da to'g'rilaydi
- [ ] Junior, IELTS zone, Qo'g'ay (94 guruh): bosqich sanalarini rahbarlar panel → «Bosqichlar»da kiritadi (sanasiz guruh eslatma bermaydi)
- [x] (10.12 22:46 deploy) «Kursni bitirgan» holati (accounts 0011)
- [x] (12.12 22:45 deploy) **Bosqich tugashi eslatmasi:** birinchi — 17.12 (71 guruh, 14 kun), keyin 21, 26, 28, 31.12. founder 12.12 da o'zgartirdi — ustozlar botdan foydalanmaydi, shuning uchun brauzer bildirishnomasi; tugashiga 14, 10, 5, 3 kun qolganda va tugash kuni, 09:00 da, guruh ustozi + filial rahbari (`groups.change`), rahbarga Telegram ham. `push/reminders.py`, cron `send_stage_reminders`

**O'quv markaz: ishga tushirish yordami (founder 13.12)** — deploy qilindi 13.12 14:07
- [x] Guruhni o'chirish (qarzlari bilan; o'quvchilar «Kutayotganlar»ga, to'lov avans bo'lib qoladi)
- [x] Ikki filialda o'qisa — to'lov o'sha filial kassasiga (Payment.branch), har filial o'z guruhi qarzini ko'radi
- [x] Panelda «guruh / markaz» atamalari
- [x] Qarz ham filial bo'yicha (qarzdorlar, bosh sahifa, hisobot, rahbariyat raqamlari) — ikki marta sanalmaydi
- [x] Takroriy oylik hisobni rahbar o'zi bekor qiladi/tiklaydi (`payments.charges`) — 19.12, prodda (5c5834b); takroriy hisoblar prodda tuzatildi
- [x] Takror hisob paydo bo'lmasligi: «Tahrirlash» va import — qo'shimcha guruh asosiy bo'lsa ikkinchi hisob bekor (`absorb_main`); markaz direktori va o'quv markaz rahbariga ham `payments.charges` — 19.12, prodda (c04f59f)
- [ ] Tuzatilganlardan bittasida to'liq hisob emas, qisqasi qoldi (avans chiqdi) — rahbar paneldan «Tiklash» bilan to'g'rilaydi (ro'yxat `datalar/`da emas, chatda)
- [ ] Founder yana nimadir eslasa — shu yerga
- [ ] Qisqa video qo'llanmalar (founder 13.12, 19.12 boshlandi; pipeline `datalar/videolar/pipeline/`):
  - [x] 1. Markaz filial rahbari: bosh sahifa davomati va guruhlar sahifasi (oy puli, ustozlar bo'yicha) — 19.12
  - [x] 2. Kassir: to'lov qabul qilish va chek — 19.12 (`kassir-tolov-qabul-qilish-va-chek.mp4`)
  - [x] 3. Qarzdorlarga SMS yuborish (ko'rib chiqish → tasdiqlash) — 19.12 (`rahbarlar-qarzdorlarga-sms.mp4`, 52 s)
  - [x] 4. Sinf rahbari «Mening sinfim» va markaz ustozi guruh ro'yxati — 19.12 (2 video)
  - [x] Deploy qilindi 19.12 `35808ae`: `8039c7b`, `6fe3fa9`, `b847c45` (sinfim tuzatishlari, qarzdorlar qidiruvi)
  - [x] 5. Guruhni o'chirish va «Kutayotganlar»dan joylash — 19.12 (`markaz-guruhni-ochirish-va-kutayotganlar.mp4`, 44 s)
  - [x] 5b. O'quvchini boshqa guruhga o'tkazish, qo'shimcha guruh, chiqarish — 19.12 (`markaz-oquvchini-otkazish-va-chiqarish.mp4`, 39 s, VoiceLab «Davronbek»)
  - [x] Ovoz: VoiceLab.uz (o'zbek TTS) sinaldi — founder Davronbek va Shohruxmirzo ovozlarini ma'qul ko'rdi; SMS videosi Shohruxmirzo bilan qayta yozildi (`rahbarlar-qarzdorlarga-sms-shohruxmirzo.mp4`, 42 s). Bepul kredit tugadi — keyingi videolar uchun Starter tarifi (yiliga $30) founder'da
  - [x] Telefonda «Qo'shimcha guruhlar» jadvalida guruh nomi ustuni juda tor — 19.12 tuzatildi (prodda 0ed85aa)
  - [x] Rahbarlar: 19.12 yangiliklari, kompyuter ko'rinishi 1920×1080 (kartalar, yangi ustunlar, takroriy hisobni bekor qilish/tiklash) — `rahbarlar-yangi-imkoniyatlar-kompyuter.mp4` (63 s, ElevenLabs Akmal; `shots_desk.py`, `build_desk.py`)
  - [x] 6. Chegirma biriktirish va chegirmalar sahifasi — 19.12: kompyuter ko'rinishi, ElevenLabs Akmal → `rahbarlar-chegirmalar-kompyuter.mp4` (60 s; `shots_disc.py`, `build_disc.py`)

**Vazifa va e'lonlarga media, vazifani topshirish/qabul qilish (founder 13.12 — muhokama qilindi, hozir shart emas)**
- Holat (13.12): disk 58 GB (50 bo'sh), media 63 MB; kechki zaxira butun media'ni to'liq arxivlaydi (14 kun) — katta fayllar zaxirani 14 baravar ko'paytiradi. Uy vazifasi — faqat matn, topshirish yo'q.
- Hisob-kitob (rasm siqilgach ~300 KB): ustoz ilovalari ~1 GB/oy; o'quvchi topshirishi maktablar ~10–15 GB/oy, markaz bilan 30–40 GB/oy; video — nazoratsiz.
- Taklif: (1) fayllar DigitalOcean Spaces'da ($5/oy, 250 GB, fra1; hisobni founder ochadi), yopiq — ruxsat tekshirilib qisqa muddatli havola; zaxiraga kirmaydi. (2) Rasm telefonda siqiladi (~300 KB). (3) Cheklov: 5 rasm, PDF/Word 10 MB (faqat ustoz), ovoz 3 daqiqa, video yuklanmaydi — YouTube/Telegram havola. (4) Topshirilgan rasmlar N kundan keyin o'chadi, holat/baho qoladi.
- Topshirish: ustoz «Topshirish kerak» belgilaydi → ota-ona ilovasida «Topshirish» (rasm + izoh, kechikdi belgisi) → ustoz: topshirgan/topshirmagan, ✓ qabul / ↩ qaytarish (izoh) / baho → ota-onaga xabar; zavuchga sinf bo'yicha foiz.
- Bosqichlar: 1) yuklash asosi (siqish, ruxsatli ochish) ~1 kun; 2) e'longa rasm + vazifaga rasm/PDF/ovoz ~1 kun (disk yetadi); 3) topshirish/qabul ~2–3 kun (Spaces kerak).
- Founder qarori kerak: Spaces ma'qulmi; kim topshiradi (ota-ona / o'quvchi hisobi); har vazifadami yoki ustoz belgilagandami; rasmlar qancha saqlanadi (60 kun / chorak); video faqat havolami; maktabdan boshlaymizmi.

**E'longa rasm qo'shish (founder 11.12)** — yuqoridagi media ishining 2-bosqichiga qo'shildi
- [ ] `notices.Announcement` ga rasm maydoni (siqish), ota-ona/ustoz/o'quvchi sahifalarida e'lon ichida ko'rinadi, Telegram'ga rasm bilan (`sendPhoto`). Kerak: tadbir afishalari, tabriklar, jadval rasmi (~yarim kun, deploy)

**Kassa: naqd pulni bankka topshirish va qoldiq (javoblar 21.12 — `docs/qarorlar.md`, 21.12 qurildi, deploy kutilmoqda)**
- [x] Deploy (finance 0004, panel 0016, sms 0003) — 22.12 22:32, prod `438da9b`. `debde7e` + `b4a107e` + SMS jurnali tuzatishi + tanlab SMS / Eskiz'dan matn qo'shish. Rasmlar `datalar/kassa-rasmlar/`. Keyin: har filialda kassadagi pulni sanab «Boshlang'ich qoldiq»ni kiritish (founder/rahbarlarga xabar)
- [ ] Edutizim «Moliya → Kassalar»: to'lov turi kartalarida qoldiq va «Ko'chirish» (summa, qaysi turga, izoh). Taklif: «Bankka topshirish» yozuvi (sana, summa, turdan-turga, kim, izoh, kvitansiya rasmi; kirim ham chiqim ham emas; bekor qilish sabab bilan, audit) + Kassa sahifasida turlar bo'yicha qoldiq (boshlang'ich + kirim − chiqim ± ko'chirish)
- [x] (21.12) Founder uchun so'rovnoma sahifasi tayyor (claude.ai artifact «Kassa: bankka topshirish va qoldiq», manba `datalar/founder-sorovnoma/kassa.html`): 7 savol + izoh; javoblarni texnik admin o'zi belgiladi (21.12)
- [x] (21.12 javob berildi) Founder savollari: 1) kassa filial bo'yichami yoki odam (kassir) bo'yicha; 2) boshlang'ich qoldiq qaysi sanadan (sanab kiritiladi); 3) topshirishni ikkinchi kishi (hisobchi) tasdiqlaydimi; 4) faqat markazmi yoki maktab/bog'cha ham

**Ustozlarga e'lon bildirishnomasi (founder 12.12 — deploy qilindi 22:45)**
- [x] Brauzer bildirishnomasi (Web Push, `push/` ilovasi): ustoz sahifasida va panel bosh sahifasida «🔔 Yoqish» kartasi, e'lon chiqqanda darhol, panel → Ustozlar'da kim yoqqani (🔔 va filtr). iPhone — faqat bosh ekranga o'rnatilgan ilovada (iOS 16.4+). Deploy 12.12 22:45: VAPID kalit va cron qo'yildi; founder telefonida sinov xabari keldi (12.12). Qoldi: ustozlarga «Yoqish»ni bosing degan xabar (founder), bir haftadan keyin panelda nechta ustoz yoqqanini ko'rish
- [ ] ~~Muqobil: Telegram bot ustozni qabul qilsin~~ — kerak emas (ustozlar botdan foydalanmaydi, founder 12.12)

**Founder uchun AI agent (g'oya, founder 10.12 — 1-versiya 29.12 da yozildi, yuqorida)**
- [ ] Founderga shaxsiy AI yordamchi: boshqaruvni osonlashtirish. Misollar: «bugun qaysi filialda nima muammo bor» (kelmaganlar, qarzdorlar, tugayotgan bosqichlar, terminal holati) — ertalabki qisqa xulosa; savolga raqam bilan javob («Markazda dekabr tushumi qancha»); rahbarlar takliflari va savollarini yig'ib berish; xavfli ishni (pul, o'chirish) o'zi qilmaydi — faqat tavsiya, tasdiq founderda
- [ ] Rahbarlar guruhi uchun bot (shu bilan bog'liq): 1) «/taklif» — takliflar panelda ro'yxat (holati: ko'rildi/qilinadi/rad); 2) «qanday qilaman?» savollariga javob — faqat rahbarlar uchun o'zbekcha qo'llanmaga tayanib, bilmasa «adminga yuborildi»; 3) keyinroq raqamli savollar — faqat shaxsiy chatda, ERP hisobi va filial ruxsati bo'yicha
- Shart: avval rahbarlar qo'llanmasi; shaxsiy ma'lumot faqat ruxsat doirasida; agent ma'lumot o'zgartirmaydi

**Edutizim'dan g'oyalar (10.12, ko'rib chiqish uchun)**
- [x] Bosh sahifa kartalari: «Birinchi darsga kelmaganlar», «Birinchi to'lovni qilganlar», «Aktivdan ketganlar», «Muzlatilgan», «Qarzdorlar» — bosilsa ro'yxat (19.12, markazda; prodda 0ed85aa)
- [ ] «Lidlar» (yangi qiziqqanlar, buyurtmalar): qo'ng'iroq holati, sinov darsi, guruhga o'tkazish — markazda «Kutayotganlar»dan oldingi bosqich
- [ ] Guruhga Telegram chat (havola) va bot orqali e'lon/davomat xabari
- [ ] Dars jadvali xonalar bo'yicha (kun × soat × xona to'ri) — xona bandligini ko'rish
- [x] O'quvchining «ketma-ket kelmagan kunlari» (absence streak) va «oxirgi to'lov sanasi» ustunlari ro'yxatda (19.12, prodda 0ed85aa)
- [ ] Boshqalar (keyinroq): blok test, coin (rag'batlantirish ballari), inventarizatsiya, sotuv va marketing hisobotlari

**Founder javobini kutayotganlar**
- Bog'cha: bolalar rasmi (kim yuklaydi, yuz rasmimi yoki galereyadan), mashg'ulotlar jadvali; 10-kundagi «Sho'rva», «Turetskiy somsa» nomlari to'g'rimi
- Markaz: eski balans o'tkazilsinmi; «Xarajatlar» ruxsati kimlarga; «ish haqi» kategoriyasi; terminal parolini almashtirish; repo Private; Asosiyning 14 xodimi rasmi

**Founder ro'yxati (18.12)** — 2, 3, 5, 7 yozildi (deploy kutilmoqda); 1, 4, 6 navbatda
- [x] (18.12, deploy qilindi `10fbce7`) 1. Markaz: bosh sahifada bugungi dars kunlari bo'yicha davomat (Du-Ch-Ju / Se-Pa-Sh: darsi bor o'quvchilar, ustoz olgan davomat, olinmagan guruhlar) — Face ID kartalari o'rniga (founder: asosiy panelda)
- [x] (18.12, deploy `b2d23fe`, oy puli va ustozlar bo'yicha ham) 4. Guruhlar sahifasi: kartalar o'rniga jadval (nom, ustoz, kunlar/vaqt, o'quvchi, filial, bosqich), qidiruv va filtr
- [x] (18.12, deploy `4f435c2`; Tibbiyot 6 sinf va Asosiy 8-Ingliz, 8-Med rus — founder tanlaydi) 6. Sinf rahbari: `Group.class_teacher` (Asosiyda «Kelajak darsi» ustozidan avtomatik 23/25, Tibbiyotda founder tanlaydi) + ustoz sahifasida «Mening sinfim» (davomat, baholar, imtihon, telefonlar). Founder: sinf rahbari o'z sinfi telefonlarini, markaz ustozi o'z guruhi o'quvchilari telefonlarini ko'rsin
- [x] (18.12) Yusufjonning Matematika guruhlaridagi 4 ta IELTS zone o'quvchisi — Markazga, guruhi asosiy
- [ ] 3 (qolgani): chiqarilgan, lekin qo'shimcha guruhi ochiq 16 o'quvchi — Junior 13, Markaz 2, Qo'g'ay 1 (o'z filialida) — rahbarlar aniqlaydi: ketganmi yoki o'qiyaptimi
- [ ] 7 (qolgani): ~~kalit, cron~~ (bajarildi, sinov SMS yetkazildi); moderatsiyaga ism+summa bilan matn (founder) → panelga {ism}/{summa} bilan; ~~«SPETION SCHOOL» tasdiqlangach faollashtirish~~ (22.12: Eskiz 109865 tasdiqlandi, matn aynan; prodda faol, SmsTemplate 4 — Private School, 5 — Medical School; zaxira erp-before-sms-school-tpl-20261222-0513; sinov SMS — foydalanuvchi paneldan yuboradi); keyin: to'lov qabul qilinganda SMS (matn tasdiqlansa), «darsga kelmadi» (markaz)

**SMS (22.12)**
- [x] Tanlab yuborish (o'quvchilar / sinf ro'yxatidan), Eskiz'dan tasdiqlangan matnlarni tanlab qo'shish — hamma tashkilotda (deploy kutilmoqda)
- [ ] Deploydan keyin: «SMS → Eskiz'dan qo'shish»da kerakli matnlarni tashkilotlarga bog'lash (Junior / markaz «SPETION» matnlari — markazga)
- [ ] Keyin o'ylash: o'zgaruvchili Eskiz matnlari (%w{1,15}, %d{1,2}) — har joyga nima qo'yiladi (ism, tashkilot, qo'lda)

**Navbatdagi ishlar (boshlanmagan)**
- [x] (18.12 o'rnatildi, `hikgw_watch.sh`) Gateway rasm xizmati (`dg_pss`, 7091) qotsa — o'zi qayta ishga tushadi + Telegram
- [x] Founder AI yordamchisi: 1-versiya yozildi (29.12, yuqorida)
- [x] (18.12 bajarildi: `hikgw_fw.py` + provayder diapazonlari) 7091-port qoidasini server o'zi yangilasin — ikkala maktabning tashqi IP'si dinamik (Asosiy 08.12 da yana o'zgargan edi, qo'lda tuzatildi). Hozirgi qoidalar: `ufw status | grep 7091`
- [ ] Chiqib ketgan o'quvchilarni terminaldan olib tashlash (ustoz/xodim uchun 08.12 da qilindi — `FaceRemoval`; o'quvchilar uchun founder roziligi kerak)
- [ ] Skansiz davomat/baho yo'q (3 bosqich, pastda), Markaz ro'yxati (pastda)

- [x] Sahifalar pastidagi ortiqcha matn tuzatildi, deploy 07.12 22:02 (prod `8e16595`)
- [x] «Ortga» tugmasi deploy qilindi 07.12 21:13 (prod `733d749`)

## ▶ Maktab imtihonlari — qog'ozda olinadi, natija tizimga (2026-12-12; deploy qilindi 20:00, prod `32219c9`; menyu tuzatishi `b37a032` 20:20)
40 kompyuter ~250 o'quvchiga yetmaydi — ustozlar qog'ozda olib tekshiradi, natijani tizimga kiritadi (Tibbiyot va Asosiy).
- [x] Kelishildi: imtihon har 2 haftada shanba (12.12 dan; zavuch surishi/o'tkazib yuborishi mumkin); sinf × fan avtomatik ochiladi, kiritadi — shu sinfga shu fandan kiradigan ustoz (ikki ustoz bo'lsa ikkalasi). Ustoz: savollar soni (sinf bo'yicha) + har o'quvchi nechta topgani, kelmagan. Imtihon kuni 17:00 gacha kiritadi, keyin ota-onaga ko'rinadi (ball, foiz, jami). Jurnalga (Grade) yozilmaydi. Panel: sinf/fan/maktab jadvali, Excel. Hozirgi Grade (1–5, dars soatiga bog'liq) ishlatilmaydi — alohida model
- [x] Fanlar: 5–7 — matematika, ona tili, ingliz, rus; 8–10 yo'nalish bo'yicha: huquq — huquq/ingliz/matematika/ona tili/tarix; iqtisod — matematika/ingliz/ona tili/tarix; pedagogika — ingliz (yoki rus)/ona tili/tarix/matematika; tibbiyot — kimyo/biologiya/ingliz/matematika/tarix
- [x] Asosiy yo'nalishlari: 8-Blue, 8-Red, 10-Matem — iqtisod; 8-Ingliz, 10-Ingliz — pedagogika; 8-Med rus — tibbiyot; 8-9-Huquq, 10-Huquq — huquq. Tibbiyot maktabi 8–10 — tibbiyot (taxmin, tasdiqlash)
- [x] (12.12) Soddalashtirildi (founder): fanlar ro'yxati va yo'nalish shart emas — har ustozga o'zi kiradigan sinf va fanlar ochiladi, muddat dushanba 17:00, keyin zavuch/rahbar ko'rib tasdiqlaydi va shundan keyin ota-onaga ko'rinadi. Kod yozildi (`exams`), deploy kutilmoqda
- [ ] ~~Ochiq savollar~~ (soddalashtirish bilan kerak emas): rus sinflarida (5/6/7-Red, 8-Med rus) «ona tili» = O'zbek tilimi; Tibbiyot 5–7 da Rus tili darsi yo'q — 3 fanmi; 1–4-sinflarda imtihon yo'qmi; 17:00 dan keyin kechikkan ustoz kiritadimi (dushanbagacha?); ota-onaga butun sinf emas — o'z bali + sinf o'rtachasi (tavsiya)
- [x] Ustozlarga ovozli qo'llanma video (65 s: kiritish 6 qadam + ota-ona ko'rinishi, Spetion logotipi, namuna ma'lumot) — `datalar/videolar/imtihon-natijalari-ustozlar.mp4` (repoda emas); ustozlar guruhiga yuborish founder'da
- [ ] 12.12 natijalari: 14.12 17:00 dan keyin panelda kim kiritmaganini ko'rish, zavuch tasdiqlashi; kerak bo'lsa muddatni surish (panel → Imtihon natijalari → muddat)

## ▶ Bog'cha: founder takliflari (2026-12-08; asl chat va rasmlar `datalar/Founderdan`)
Bajarildi: «hammada dam qilaylik» — 8-dekabr bog'cha va markazga ham belgilangan.

**A. Aniq so'ralgan** — 1–4 deploy qilindi va menyu yuklandi 08.12 08:33 (prod `bab4863`). 8-dekabr (bayram) uchun 7-kun ko'rsatildi; 9-dekabr ham 7-kun — oshxona bilan tasdiqlash kerak
- [x] 1. Ota-ona ilovasi, bog'cha: «Davomat» bo'limi yashiriladi; bosh sahifadagi «Davomat» katagi va «Hali maktabga kelmagan» holati ham (bog'chada terminal yo'q, shuning uchun har kuni shu yozuv chiqadi)
- [x] 2. «Mashg'ulot» bo'limi va «Bugungi mashg'ulotlar» — jadval berilguncha yashiriladi
- [x] 3. «Davomat» o'rniga **«Menyu»** bo'limi: kun rasmi (founder posterlari), bugungi kun birinchi ochiladi, kunlar suriladi
- [x] 4. Menyuni kiritish: 10 kunlik sikl (hozir sozlamada 14), 4 mahal (nonushta, zakuska, tushlik, ikkinchi tushlik; hozir 2). Matni tayyor: `datalar/bog'cha/menyu-10-kun.md`
- [ ] 5. Yuqorida bolaning rasmi (farzandlar tugmasi yonida). Joyi kodda bor, lekin 132 boladan birortasining rasmi yuklanmagan — ism harflari chiqadi

**B. Javob kutilmoqda (founder)**
- [x] 1-kun — har oyning 1-sanasi, bog'cha 6 kun (Du–Sha)
- [x] Oshxona amalda shu hisobda: 9-dekabr 7-kun pishirildi (tasdiqlandi 09.12)
- [ ] Bolalar rasmini kim yuklaydi; yuz rasmimi yoki galereyadan
- [ ] Mashg'ulotlar (ingliz, rus, rasm, plastilin): namunaviy kun tartibi (PDF, 4 yosh guruhi) tasdiqlanadimi; tasdiqlansa 7 guruhga moslash
- [x] Posterlardagi imlo xatolari: matnni o'zimiz yozamiz, posterdan faqat patnis surati olindi. 10-kundagi «Shirva» → «Sho'rva», «Aturetskiy» → «Turetskiy somsa» — taxmin
- [x] Menyu reels kabi tepaga suriladi

**C. Videodagi boshqa bog'cha ilovasidan g'oyalar (so'ralmagan; ovozi eshitilmagan, faqat ekranlari ko'rildi)**
- [ ] Kun tartibi rangli kartalarda, «Jadval / Menyu» almashtirgichi
- [ ] Guruh sahifasi: tarbiyachi ismi, bolalar soni, «Qo'ng'iroq qilish»
- [ ] Mashg'ulot ichida tavsif va rasmlar
- [ ] Bolaning bo'yi, vazni, emlash, allergiyasi (nozik ma'lumot — ruxsat kerak)
- [ ] Onlayn to'lov (Click, Payme, Uzum); to'lovlar tarixi bizda bor
- [ ] Ertak va audioertaklar (mualliflik huquqi masalasi)

## ▶ 2026-12-07: ustoz sahifasi bo'sh (shoshilinch)
- [x] Sabab topildi va tuzatildi (`journal/teacher_data.py`, test bilan; brauzerda tekshirildi)
- [x] Deploy qilindi 07.12 08:39 (prod `47156c9`); 133 ustozning barcha darslarida vaqt bor

## ▶ 2026-12-07 ertalab: Asosiy maktabda gateway sinovi (founder maktabga borganda eslatadi)

Server tomoni tayyor (my.spetion.uz `/opt/hikgw`, `deploy/hikgw/README.md`). Noutbuk **`Uztelecom_5G_47FA`** Wi-Fi'da bo'lishi shart.

- [x] 1. `python deploy/hikgw/point_terminals.py 13 --dry` — kirish 1 (.190) ko'rinadimi, hozirgi ISUP sozlamasi
- [x] 2. `python deploy/hikgw/point_terminals.py 13` — ISUP'ni bizga yo'naltirish (eski sozlama `E:\VM\ehome-backup-13.xml` ga saqlanadi), `registerStatus=true` kutish
- [ ] 3. Prod `pg_dump` zaxira (FaceSync yoziladi)
- [ ] 4. `gateway_sync.py` avval `HIKGW_COMMIT=0` (holat), keyin `1` — kirish 1 dagi 3 ta yuklanmagan rasm
- [x] **07.12 10:53: 13–16 hammasi gateway'ga ulandi** (registered, serverdan online; davomat HTTP push sozlamasi o'zgarmagan). Paneldagi terminal paroli noto'g'ri edi — founder 4 tasini yangiladi
- [x] **07.12: bitta rasm sinovi (chiqish 2) ishladi** — 7091/tcp maktab IP'siga ochildi; skanlar 4 terminaldan ham tushyapti
- [x] `access/gateway.py`: yuz yozish/o'chirish va odam o'chirish gateway formatida (test bilan) — `docs/isup-server.md` 0.4
- [x] **07.12 13:45: kutilgan rasmlar 4 terminalga yuborildi**, hech kim o'chirilmadi (zaxira `erp-before-gateway-sync-20261207-0823`). Maktab interneti uzilib turgani uchun ko'p qayta urinish kerak bo'ldi (`urlDownloadFail`) — avtomatik sync'da qayta urinish shart
- [x] Paneldan tanlab yuborish tugmasi, avtomatik yuborish va qayta urinish yozildi (`access/face_queue.py`), testlar va brauzerda sinaldi
- [x] Founder sahifasida summalar to'liq (telefonda ham) — shu deploy bilan chiqadi
- [x] **08.12 10:53: Tibbiyotning 4 terminali (25–28, DS-K1T343EFWX) gateway'ga ulandi**, yetmagan 5 kishi yuborildi (har terminalda 143), hech kim o'chirilmadi; 7091 ikkala maktabning hozirgi manziliga ochildi (ruxsat bilan). 3 ustoz terminalda eski 27xxx taxallusi bilan turibdi — panelda «yetmagan» ko'rinadi
- [x] **Deploy qilindi 07.12 20:25** (prod `81fd4b3`; zaxira `erp-before-deploy-81fd4b3-20261207-1524`, kod `app-code-before-81fd4b3.tgz`); 4 terminal bog'landi, cron qo'shildi
- [x] Maktab tashqi IP'si o'zgargan ekan → 7091 qoidasi yangi IP'ga ko'chirildi (ruxsat bilan), eskisi yopildi; navbat sinovi 4 terminalda o'tdi (20:33)
- [x] **(18.12 bajarildi)** maktabning tashqi internet manzili dinamik — o'zgarsa rasm o'tmaydi (`urlDownloadFail`). Server 7091 qoidasini o'zi yangilasin: terminallar ulangan yangi manzilga ochib, eskisiga yopsin (ikkala maktab uchun). Manzil faqat tasdiqlangan terminaldan (gateway'da ro'yxatdan o'tgan yoki maxfiy tokenli davomat so'rovi) olinsin — istalgan ulanishga port ochilmasin. Terminallarning ichki IP'si statik bo'lishi bunga ta'sir qilmaydi
- [ ] Keyin: chiqib ketganlarni gateway orqali terminaldan o'chirish (hozir panel «terminaldan olinadi» deydi, aslida o'chmaydi; rozilik va sinov kerak)
- [ ] **Ortiqcha odamlarni terminaldan o'chirish — ruxsat kerak:** sync 4–5 rasm yuboradi, lekin ro'yxatda yo'qlarni terminaldan O'CHIRADI (kirish 3, chiqish 4; bittasi o'qiyotgan, faqat panelda rasmi yo'q)
- [ ] 5. Ishlasa: 14 (kirish 2, 3 rasm), 15 (chiqish 1, 4 rasm), 16 (chiqish 2, 4 rasm) — 1–4 qadam takrori
- [ ] 6. Natija: CHANGELOG / TODO / `docs/isup-server.md` 0.3 + push. Keyin: Device'ga `transport=isup`, sync'ni gateway'ga ulash
- Eslatma: terminalda ISUP markazi bitta — eduschool (135.181.103.251) o'rniga biz yozilamiz. Chatdagi terminal parolini ishlatmaslik (panelda bor); founder'ga almashtirishni eslatish.

## Bog'cha oyliklari (2026-12-06)
- [x] 23 xodimga oylik kiritildi (noyabrdan) — ro'yxat `datalar/bog'cha/oylik-2026-12-06.md`
- [x] Excel'dagi 4 xodim qo'shildi (06.12, telefon Excel'dan, birinchi parol — oxirgi 4 raqam), oyliklari belgilandi; 6 yoshli yordamchi 7-guruhga biriktirildi. Ikkitasining familiyasi Excel'da yo'q — founder'dan so'rash. Face ID uchun rasm kerak
- [ ] Tizimdagi 3 xodim Excel oylik ro'yxatida yo'q — hali ishlayaptimi, founder'dan so'rash
- [x] **Xato tuzatildi (06.12):** `org/signals.py` yangi xodimni asosiy filialga (Asosiy maktab) ham qo'shardi, `org/bogcha_import.py` uni qoldirardi → bog'chaning 22 xodimi maktab ro'yxatlarida edi. Importda yangi hisob endi faqat bog'cha filialida (test bilan); prod'da 22 kishidan maktab filiali olib tashlandi (audit jurnalida). Kod tuzatishi deploy qilindi (06.12, prod `32c716d`)

## Bog'cha 3-guruh (3 yoshli; avval «2-guruh» deb yozilgan) to'ldirish (2026-12-06)
- [x] Guruh raqamlari almashtirildi: 3 yoshli → «3-guruh», 1.5 yoshli → «2-guruh» (qo'lyozma bo'yicha, founder tasdiqladi; zaxira `erp-before-group-rename-20261206-1719`)
- [x] Boshqa bog'cha guruhlari raqami qo'lyozma bilan mos (foydalanuvchi tekshirdi, 06.12)
- [x] Ismlar (12), ota-ona telefonlari (20), 1 yangi bola — `datalar/bog'cha/2-guruh-toldirish-2026-12-06.md`
- [x] Takror bola o'chirildi (founder tasdiqladi; 1-guruhdagi yozuv qoldi, tug'ilgan sanasi unga ko'chirildi; zaxira `erp-before-dup-delete-20261206-1543`)
- [ ] Founder'dan: 1 bolaning telefoni «?» bilan; 1 bolaning ismi ro'yxat bilan boshqacha (bazada o'zgartirilmadi); ism yozilishidagi farqlar qaysi to'g'ri

## Kassa sahifasi (2026-12-06, founder)
- [x] «To'lovlar → Kassa»: kirim + chiqim bitta ro'yxatda, to'lov turi plitkalari, sana/xodim/tur filtrlari, Excel — **deploy qilindi 06.12 ~19:38** (prod `873cf3e`, migratsiyasiz)
- [ ] Founder: xarajatlarni (chiqim) adminlarga ochish — qaysi xodimlarga «Xarajatlar» ruxsati beriladi (xodim sahifasida yoqiladi, kod kerak emas)
- [ ] Keyin kerak bo'lsa: alohida kassalar (pul qutisi) va ular orasida ko'chirish — hozir yo'q
- [x] Vaqtga bog'liq 2 test (taomnoma — yakshanba, a77e971; `tgbot.test_leave` — 23:59 da chiqish skani chegaradan o'tardi) — 19.12: test vaqti 12:00 ga qotirildi, soxta soatlarda (23:59, 00:00, 08:00, 17:00) tekshirildi

## ▶ 2026-12-02: Tibbiyot — Face ID oralig'i (ertalab) va ko'chirish (bajarildi 2026-12-02 22:45)

Qoida (founder roziligi 2026-12-01, `accounts/face_ids.tibbiyot_id`): o'quvchi 9xxx → 2xxxx (9001 → 20001), ustoz 7xxx → 27xxx, xodim 8xxx → 28xxx. 8000+ band (xodimlar 8001–8028).

**Ertalab, o'quvchilar kelishidan oldin (Tibbiyot binosi, Tibbiyot Wi-Fi 192.168.68.x):**
- [x] (2026-12-02 ~16:35) 4 terminalda 91 kishi yangi raqamga o'tdi; keyin eski bazadagi 138 rasm (117 o'quvchi, 17 ustoz, 4 xodim) yangi raqam bilan 4 terminalga yuborildi (xatosiz) — har birida 140. Bugun chiqarilgan Fayzullo Abdurahmanov (20047), Ruhshona Ravshanova (20034) terminallardan o'chirildi — har birida 138
- [x] (bajarildi: 14571 qiymat — 135 o'quvchi, 23 ustoz/xodim, 14413 voqea; oraliqdagi 5 skan bog'landi) Shu payt eski serverda (164.90.162.22): `tools/renumber_old_med.py --db /var/www/med-spetion/data/db.sqlite3` (sinov) → `--apply` (zaxira o'zi oladi `/root/backups/med-db-before-renumber-*.sqlite3`). Eski serverga SSH bu sessiyada bloklangan edi — ruxsat yoki `!` bilan.
- [x] Tekshirish: yangi raqamli skanlar o'quvchilarga bog'lanyapti (bog'lanmaganlar faqat xodimlar 28xxx — normal).
- [ ] Rasmsizlar (Tibbiyot): o'quvchi Abdullo Holmirzayeb (20037); ustozlar Diyora Davlataliyeva (27011), Karomatxon Kaxxorova (Face ID ham yo'q); xodimlar Akramjon Raimjonov, Shahnoza Usmonova, Sherzod Rahimov, Abdullo G'ulomov (Face ID ham yo'q)

**Kechqurun (22:00 dan keyin):**
- [x] Zaxira: my.spetion pg_dump + eski sqlite + media
- [x] Deploy (import_old_med Tibbiyot oralig'ini oladi; AccessAlias 5+ belgili raqamlar)
- [x] Eski xizmatni to'xtatish (`systemctl stop med-spetion`), sqlite+media nusxasi yangi serverga
- [x] (o'chirildi: 129 o'quvchi, 11281 voqea; import dan keyin kiritilgan ma'lumot yo'q edi) Filial 1 dagi 29-noyabr nusxasini tozalash: `wipe_branch_copy --branch 1 --map /var/www/erp/import_med_map_20261129.json` (sinov) → `--commit` (yozildi `0ac6a04`, kompyuterda sinalgan, serverda hali sinov qilinmagan). O'chadi: o'quvchilar+hisoblari, sinflar/darslar, e'lonlar, terminal voqealari, telefonsiz faqat-Tibbiyot hisoblari. Qoladi: telefonli ustoz/ota-ona/xodim, terminallar, chegirma turlari, xarajat/oylik
- [x] (hamma son eski baza bilan bir xil; xarita `/var/www/erp/import_med_map_20261202.json`) `import_old_med --sqlite … --branch 1 --media …` sinov → sonlarni eski baza bilan solishtirish → `--commit --map …`
- [x] Eski serverda med.spetion.uz nginx: sahifalar 301 → my.spetion.uz; `/api/access/` va `/tg/webhook/` my.spetion.uz ga proxy (DNS ga tegilmaydi)
- [x] (yangi serverda BOT_TOKEN yo'q edi — eskisidan ko'chirildi; webhook xatosiz, 40 ulanish bor) Bot: ikki serverdagi BOT_TOKEN ni solishtirish, `tg_webhook https://my.spetion.uz`
- [x] (135 o'quvchi, summa o'zgarmadi) `set_joined_dates --org 1 --date 2026-11-01` sinov → `--commit`
- [x] (03.12 08:24: Tibbiyot 59/118 o'quvchi keldi, hammasi bog'landi, 59 «keldi» xabari; Asosiy 63/420, 63 xabar; xato yo'q; eski serverga 02.12 19:20 UTC dan beri terminal so'rovi yo'q) Tekshirish: terminal so'rovlari yangi serverda 200 (2026-12-02 22:45); **ertalab** birinchi skanlar o'quvchiga bog'lanishini, ota-ona kirishini, dekabr «kutilayotgan tushum»ni ko'rish
- [x] Karomatxon Kaxxorova birlashtirildi: 29.11 nusxasidagi soxta telefonli (+998 94 123-45-67, bog'liq narsasi yo'q) hisob o'chirildi; qolgani +998 94 054-76-04, login `karomatxon`, 7/8-sinf Biologiya. Ikki xarita solishtirildi — boshqa takror yo'q
- [ ] **med.spetion.uz domeni yangi serverga (2026-12-02):** yangi serverda nginx sayti (`deploy/droplet/nginx-med.spetion.uz.conf`: sahifalar 301 → my, `/api/access/` va `/tg/webhook/` to'g'ridan-to'g'ri erp), o'z sertifikati (webroot, 2027-03 gacha), ALLOWED_HOSTS da med.spetion.uz — TAYYOR. Eski server 80-portda faqat ACME tekshiruvini yangi serverga uzatadi. DNS o'tdi; Tibbiyot terminallari 03.12 00:21 dan to'g'ridan-to'g'ri yangi serverga ulanmoqda (eski serverga oxirgi so'rov 00:20). **03.12 foydalanuvchi qarori: eski server turaversin** (med qismi o'chirilmaydi, hozircha). Avvalgi reja: eski serverdan med qismini olib tashlash (nginx sayti, sertifikat, `med-spetion` xizmati, kod/venv); oxirgi zaxiralarni yangi serverga ham nusxalash, 1 oy saqlash
- [ ] 2 hafta keyin tozalash: yangi serverda `/var/www/erp/med_import/`, eski serverda `/var/www/med-spetion` (zaxiralar `/root/backups` da)

- [x] (o'chirildi 2026-12-02: hisob, guruh, 4 o'quvchi; yig'ilishda yangi o'quvchi qo'shilmagan) **Markaz yig'ilishi uchun sinov hisobi.** Login `sinov_markaz` (is_demo), Markaz filiali, «Namuna guruh (sinov)», 4 ta `sinov_m*` o'quvchi. O'chirish: scratchpad `demo_centre.py` ni `DEMO_REMOVE=1` bilan (guruhga yig'ilishda qo'shilgan o'quvchilar ham o'chadi, ro'yxati chiqadi).

## Panel: direktor nazorati (2026-12-02 so'rov)

- [x] (2026-12-02, `panel/attendance_control.py`, /panel/davomat-nazorati/; kechikib olingan davomat belgisi — hali yo'q) **Davomat olmagan ustozlar — bosiladigan va ro'yxatli.** Hozir bosh sahifada «Davomat olinmagan» kartasi faqat son ko'rsatadi (bosilmaydi), ostida bugungi dastlabki 8 dars (`panel/views_core.missing_attendance`, `templates/panel/dashboard.html`). Kerak:
  - karta bosilganda alohida «Davomat nazorati» sahifasi; direktor ko'rishi va nazorat qilishi uchun
  - ustozlar bo'yicha guruhlangan: ustoz — nechta darsda olmagan — qaysi darslar (sana, vaqt, sinf, fan); eng ko'p olmagan tepada
  - filtr: bugun / kecha / hafta / oy yoki sanalar oralig'i, filial, ustoz; faqat tugagan darslar (yoki «boshlangan» ham)
  - kechikib olingan davomat (dars tugagandan keyin belgilangan) alohida belgi bilan — keyin
  - Excel'ga yuklab olish; sinov (demo) ustozlar hisobga olinmaydi (hozirgidek)
- [ ] **Tibbiyot: keyingi tashrifda** terminallardagi ro'yxatni (employeeNo) o'qib `face_mark` bilan panelga yozish — hozir «Holati noma'lum» (02.12 da ~132–138 rasm yuklangan, panelga yozilmagan); qolganlarini yuklash.
- [ ] Qo'lda yuklash skriptini (`tools/push_faces.py` yoki joyidagi tartib) yuklash natijasini avtomatik `face_mark` ga uzatadigan qilish.
- [x] (2026-12-02: «Yuz rasmlari» sahifasi + o'quvchi/ustoz ro'yxatida filtr; xodimlar shu sahifada, chunki «Xodimlar» ro'yxati faqat panel xodimlari) **Yuz rasmi va terminal holati bo'yicha filtr.** O'quvchilar, ustozlar, xodimlar ro'yxatida:
  - «Rasmi yo'q» — yuz surati yuklanmagan
  - «Terminalga yuklanmagan» — rasmi bor, lekin filial terminallarining birortasiga yetmagan (FaceSync yo'q yoki eski)
  - «Yuklashda xato» — terminal rad etgan (FaceSync ok=False, xato matni bilan: sifatsiz rasm, yuz topilmadi…)
  - har biri sonlari bilan; «Qurilmalar» sahifasidagi «N ta xato» shu filtrlangan ro'yxatga olib borsin; Excel'ga yuklab olish (suratga olish ro'yxati uchun — `Rasmsizlar_Asosiy_maktab_*.xlsx` o'rniga)

## Tizim holati sahifasi (1-qism tayyor 2026-12-02; 2–3 qoldi)

Founder/egasi qarori (2026-12-02): faqat texnik admin (o'zi) ko'radi, tarix 30 kun. Tayyor tizimlar (Grafana/Prometheus/Netdata) emas — 2 GB serverda og'ir; UptimeRobot bepul rejasi yaramaydi. Panel ichida sahifa + ikki server bir-birini kuzatadi.

- [x] (2026-12-02, `ops` ilovasi, Panel → Sozlamalar → Tizim holati) 1. Asos: har 5 daqiqada surat (cron → baza, 30 kun), panelda «Tizim holati» (faqat texnik admin), bo'limlar yashil/sariq/qizil:
  - Server: CPU, RAM, swap, disk, load; 24 soat / 7 kun grafik (disk > 80%, RAM > 90%)
  - Xizmatlar: erp, exam-api, exam-sweep, nginx, PostgreSQL — holati, qachondan, qayta ishga tushishlar
  - Baza: hajmi, eng katta jadvallar, ulanishlar
  - Zaxira: oxirgi vaqt/hajm, Telegramga yuborildimi, oxirgi tiklash sinovi (26 soatdan eski — qizil)
  - Tashqi: SSL muddati (my, med, exam, spetion.uz; < 14 kun), bot webhook (navbat, oxirgi xato)
  - Terminallar va agentlar: oxirgi xabar, bugungi skanlar, agent onlayn/versiya (dars vaqtida 30 daqiqa jim — sariq)
  - O'quvchi/ota-ona ma'lumoti ko'rinmaydi — faqat sonlar
- [x] 2. Ikki server bir-birini kuzatadi (03.12 bajarildi, `deploy/droplet/uptime_watch.py`; ochiq: ikkala server bitta DO hisobidami — bo'lsa uchinchi, tashqi tekshiruv kerak: GitHub Actions yoki UptimeRobot) (curl + cron, har daqiqa, ketma-ket 2 xato yoki > 5 s → Telegram, tiklanganda «N daqiqa o'chgan edi»): eski server (164.90.162.22) → my.spetion.uz, exam; yangi server → spetion.uz landing, eski server (ko'chishgacha med.spetion.uz). Sahifada «Tashqi kuzatuv»: 30 kunlik uzilishlar va ishlash foizi. Keyin kerak bo'lsa: GitHub Actions har 30 daqiqada (ikkala server bir DO markazida).
- [ ] 3. Ilova ko'rsatkichlari: middleware — sahifa bo'yicha javob vaqti va SQL soni, eng sekin 10 sahifa, 500 xatolar (matni bilan), bugungi kirishlar; Telegram ogohlantirishlari (`config/alerts.py`), dushanba haftalik xulosa

## ▶ Shu yerdan davom (2026-12-01 holati)

Oxirgi deploy: `6dab297` (2026-11-30 kechqurun), my.spetion.uz ishlayapti. Zaxira: `/var/backups/erp/` (import_centre oldidan).

**Founderdan javob kutilmoqda:**
- [x] **Oylik hisob: kelgan/chiqqan sana va chala oy (2026-12-01, Tibbiyot direktori shikoyati, hamma tashkilotda bor).** Founder javob berdi (kalendar kun, chiqqan oy to'liq, markazda muzlatish ≤14 kun, Tibbiyot 01.11 / boshqalar 01.12), kod yozildi (CHANGELOG, qarorlar 15). **Qolgan:** deploy (22:00 dan keyin) → `set_joined_dates` sinov hisobotlari (har tashkilot) → direktorlar tasdig'i → `--commit`. Founder: Tibbiyot — hammasi 01.11 (`--new-after`siz), istisnolarni direktor panelda o'zi tuzatadi; boshqalar — 01.12. Tekshirish: «Oylik kutilayotgan tushum» hisoboti (dekabr).
  Eski izoh: Sabab: `Student`da kelgan sana yo'q → hisob `BillingSettings.billing_start` dan yoziladi (`billing/services.py` `_ensure_charges`), to'lov eng eski oydan yopiladi → yangi kelganning puli eski oyga tushadi; chala oy yo'q; `left_at` hisobda tekshirilmaydi. Taklif sahifasi: https://claude.ai/artifact/Hus8CBK6ixBjitGY85eYwx (kelgan sana maydoni, dars kunlari bo'yicha chala oy, chiqish, markazda muzlatish, qo'lda tuzatish, mavjud hisoblarni sinov rejimi bilan qayta yozish). 4 savolga javob kutilmoqda.
- [ ] **«Ish haqiga yozilsin»** — xarajat turlarida sof «Ish haqi» yo'q. Taklif: (a) «Texnik xodimlar oyligi»ni «Xodimlar ish haqi» deb qayta nomlash (filial rahbari, reception ham shunga tushadi) — tavsiya; yoki (b) yangi «Ma'muriyat ish haqi». Javobdan keyin `finance/payroll.salary_category` va kategoriyani moslash.
- [ ] **Markazdagi ustozsiz 14 guruh** — hammasi ingliz tili (SPEC ENG). Founder ustozlarni aytadi → biriktirish; «royhat speshion markaz»dagi 6 ta «Guruh M/T …» ning darajasi ham noma'lum — nomini to'g'rilash.

**Rasmsizlar (Asosiy maktab):** 84/416 o'quvchi + 2 ustoz (Odilbekov Ixtiyor, Tadjibayev Nozimjon) + 13 xodim. Ro'yxat: `Downloads/Rasmsizlar_Asosiy_maktab_2026-11-30.xlsx`. Yangi Telegram eksporti kelsa — `accounts/telegram_photos.py` (`read_export` + `match`) bilan biriktiriladi; agent yangi rasmni terminalga o'zi yuboradi.

**Keyingi texnik ishlar:** bosh sahifa 0.9 s / 59–88 SQL optimallashtirish; Markaz filiali Excel importi; Tibbiyot ko'chirish; exam haqiqiy bazasi; ISUP SDK.

**Qoida:** deploy faqat founder roziligi bilan yoki 22:00 dan keyin (ustozlar ishlayotganda emas); taklif so'ralsa — avval taklif, keyin «ha»dan so'ng deploy.

## Skan bo'lmasa davomat va baho yo'q (2026-12-07, yaqin kelajakda)
- [ ] Skan qilmagan o'quvchiga ustoz «keldi» belgilay olmaydi va baho qo'ya olmaydi (maktablar). 07.12 hisobi: hozir yoqilsa Asosiyda «bor» belgilarining 1562/2468 tasi (292 o'quvchi), Tibbiyotda 340/503 tasi (84 o'quvchi) to'silardi; Asosiyda 74 o'quvchining rasmi yo'q.
- [ ] **1-bosqich — ogohlantirish:** ustoz davomat olayotganda o'quvchi yonida «skan qilmagan» yozuvi; hech narsa to'silmaydi, ustoz bolani skanga yuboradi. Istalgan vaqtda boshlash mumkin (founder/user tasdig'i bilan).
- [ ] **2-bosqich — odat:** Asosiyda rasmi yo'q 74 o'quvchining rasmini to'ldirish; ertalab kirishda skan qilishni maktab nazorat qiladi.
- [ ] **3-bosqich — to'sish:** ertalabki skan 95% ga yetgach yoqiladi, har maktabga alohida (Tibbiyot birinchi bo'lishi mumkin).
- [ ] To'sishda istisnolar shart: terminal yoki internet ishlamasa qoida o'zi to'xtaydi; yuzi tanilmagan yoki rasmi yo'q bolani zam/reception «keldi» deb tasdiqlaydi (kim tasdiqlagani jurnalga yoziladi).

## Ustoz sahifasi: baho qo'yish

- [x] **Kelmagan o'quvchiga baho qo'yishni taqiqlash.** Hozir darsda "kelmagan" deb belgilangan o'quvchiga ham baho qo'yib bo'ladi. Buni interfeysda ham (tugmalar o'chirilgan bo'lsin), serverda ham (so'rov rad etilsin) taqiqlash kerak.
- [x] **Qo'yilgan bahoni bekor qilish.** Baho tugmasini qayta bosish bahoni olib tashlasin. Masalan: Aliyev Valiga 3 bosildi — baho qo'yildi; yana 3 bosilsa — baho bekor bo'ladi. (Boshqa baho bosilsa, baho o'sha bahoga almashadi.)

## Kengayish (2026-11-21, founder taqdimotidan keyin)

Qaror (yangilandi): **bitta tizim, bitta baza, ko'p tashkilot** (multi-tenant). Sabab: bitta ota-ona (bitta telefon) farzandlarini turli tashkilotdan (med maktab, asosiy maktab, bog'cha, markaz) bitta ilovada ko'radi. Tashkilot > Filial > Guruh. Brend: logo bir xil, fon rangi tashkilotga qarab (med: to'q yashil #166534, asosiy maktab: to'q ko'k, markaz: qizil, bog'cha: to'q sariq).

- [x] 1. `org` ilovasi: `Organization` (tur, brend rangi, modullar), `Branch`; `Group.branch`, `Device.branch`; mavjud yozuvlar «Tibbiyot maktabi / Asosiy»ga bog'landi
- [x] 2. Ma'lumotlarni filial bo'yicha ajratish (panel, e'lonlar, terminallar, hisobotlar) — `org/scope.py`, `org/test_isolation.py`
  - [x] 2a-1. Narx, to'lov muddati, rekvizitlar va chegirmalar tashkilot bo'yicha; guruhda ixtiyoriy narx
  - [x] 2a-2. (bajarildi 2026-11-23) Chiqish xabari vaqti tashkilot bo'yicha; Telegram xabarlarida tashkilot nomi; guruh nomi filial ichida noyob
  - [x] 2b. (bajarildi 2026-11-23) Panelda ustoz va xodimning filiallarini tanlash/o'zgartirish oynasi (hozir yaratuvchining filialiga tushadi, boshqasini admin orqali)
  - [x] 2c. (bajarildi 2026-11-23) `tools/push_faces.py` qurilma filialiga qarab yuboradi
- [x] 3. Ota-ona ilovasi: farzandlar turli tashkilotdan bitta ro'yxatda, farzand almashganda ilova rangi o'zgaradi; panelda «Tashkilot va brend» sozlamasi. Qolgan: telefon ilovasi (PWA) ikonka/manifest rangi hali bitta (yashil); `create_orgs` ni serverda ishga tushirish (deploy bilan)
- [x] 4. Xarajatlar: kategoriya, takroriy xarajat, chek rasmi, kirim-chiqim-foyda (faqat hisobchi va founder; `expenses.*`)
  - [ ] 4a. Keyin: kategoriyalarni panelda qo'shish/tahrirlash (hozir faqat admin orqali); xarajatlarni Excel'ga yuklash; takroriy xarajatlar uchun serverda cron
- [x] 5. Oyliklar: qat'iy oylik (kuchga kirish sanasi bilan) yoki foiz (default 40%); to'langanda avtomatik «Maosh» xarajati (`payroll.*`)
  - [ ] 5a. Keyin: oylik qaydnomasi (PDF/Excel), xodimga oylik xabari (Telegram), ustoz va xodim kartasida oylik qoidasi
- [x] 6. Taomnoma: 14 kunlik sikl, tushlik + poldnik, sikl ovqat beriladigan kunlar bo'yicha, taom rasmi bir marta yuklanadi (oshpaz platformaga kirmaydi), ota-ona sahifasida «Bugungi menyu»
  - [ ] 6a. Bog'cha menyusi founderdan hali olinmagan (1–3 mahal); serverda `create_orgs` va `seed_menu` ishga tushirish; keyin: menyuni Telegram orqali ota-onaga yuborish, allergiya/alohida ovqat belgisi, taom rasmlarini birinchi marta yuklash (xodim)
- [ ] 7. Exam bilan integratsiya: SSO (ERP asosiy hisob), sinf/o'quvchi/ustozlarni ERP'dan olish, ota-ona ilovasida o'quvchi portfoliosi: imtihon natijalari dinamikasi
- [x] 7. Exam integratsiyasi (o'qish API + bog'lash ekrani + ota-ona dinamikasi) — bajarildi 2026-11-22. Qolgan: qo'lda juftlash (taklif topmaganlar uchun), exam'ni ko'p tashkilotli qilish (7a), serverda `ERP_API_KEY`/`EXAM_API_*` sozlash
- [x] 7a. (asosi bajarildi 2026-11-22: exam'da maktab yaratish, sinf maktabga bog'lanadi; qolgan: ustoz/admin ko'rinishini maktab bo'yicha cheklash, ERP tashkiloti ↔ exam maktabi moslashtirish) Exam: ko'p tashkilotli (maktab/markaz), ERP o'quvchisi bilan bog'lash (sinf+ism, tasdiqlash ekrani), o'zlashtirish dinamikasi; chiqib ketganlarni founder o'zi o'chiradi

## Tezlik va yuklanish holati (2026-11-30) — bugun 22:00 dan keyin (hech kim foydalanmayotganda)

- [x] **Loading holati** (forma tugmasi aylanadi va qayta yuborilmaydi, sahifa o'tishida chiziq, to'lov/oylik serverda ham takrordan himoyalangan): dastur sekin javob berganda tugmalar bir necha marta bosilmoqda, login ham sekin (birinchi auth). Har formada yuborilgach tugmani o'chirish + spinner («Yuborilmoqda...»), sahifa o'tishlarida yuqorida progress chizig'i; login tugmasida ham. Ikki marta bosish — ikki marta to'lov/yozuv bo'lmasin (server tomonda ham tekshirish)
- [x] **Loading 2 ta bo'lib qolgan (2026-12-01)** — tuzatildi: login formasi `data-nobusy`, o'z belgisi + qayta yuborishdan himoya + yuqoridagi chiziq.
  Eski izoh: Login tugmasida ikkita aylanuvchi belgi: `registration/login.html` o'zi «Kirilmoqda…» + `.spin` qo'yadi, keyin umumiy `ui/_busy.html` (app/base.html orqali) yana `.busy-spin` qo'shadi. Tuzatish: login formasiga `data-nobusy` qo'yish (yoki o'z spinnerini olib tashlab umumiysiga tayanish); `teacher/gallery_add.html`, `gallery_album.html`, `schedule.html` dagi qo'lda «Yuklanmoqda…/Saqlanmoqda…» bilan ham ikki marta ko'rinmasligini tekshirish
- [x] Sekinlik sababini o'lchash (parol hash 1.43 s → 600k iteratsiya; DB ulanishi qayta ishlatiladi). Qolgan: bosh sahifa 0.9 s / 88 SQL — keyin optimallashtirish.: login (parol hash vaqti), og'ir sahifalar (SQL so'rovlar soni), gunicorn worker soni / server xotirasi
- [x] Deploy (ustoz «O'quvchilar» bo'limi + import_centre) va `import_centre --commit` (zaxira oldin; ~1100 parol — 22:00 dan keyin)

## O'quv markaz (2026-11-30)

- [x] SAT narxi — 499 000 (2026-11-30). (7 guruh: IELTS zone) — founder yozadi; keyin guruh narxi + dekabr hisoblarini moslash
- [ ] Ustozi yozilmagan 14 guruh — hammasi ingliz tili (Markaz: ABSENCE 5, elementary, intermediate, pre-intermediate, «royhat speshion markaz») — Abdurasul panelda ustoz biriktiradi, shundan keyin ustoz ro'yxatni tuzata oladi
- [x] SAT DCHJ fayli (6 guruh) Bexruz Abdullajanovga biriktirildi (IELTS zone'da faylsiz yagona ustoz) — tasdiqlash
- [ ] Munisa ustozning 4 guruhi (36 o'quvchi) telefonsiz — ustoz o'zi to'ldiradi
- [ ] **Ikki tashkilotda ishlaydigan ustozlar — takror hisoblar (2026-12-01).** `import_centre` ustozni faqat telefon bo'yicha birlashtirgan. Telefon bir xil bo'lganlar bitta hisobga markaz filiali qo'shildi: Muxtorjanov Umidjon, Dexqonova Madina, Saidboyev Shuhratjon, Toshpo'latov Jaloliddin (Asosiy → Markaz), Mamasoliyeva Oychehra, Madaminova Ra'no, Yakubova Nigora (Tibbiyot → Markaz), Tursunova Moxinur (→ Junior), Yunusboyev Azizbek, Abdullayev Biloldinxo'ja (→ IELTS zone), Abdullayev Samandar (→ Qo'g'ay). **Abduraxmonov Yusufjon birlashmagan:** Asosiy maktab ro'yxatida va markaz xodimlar faylida telefon boshqa-boshqa, shuning uchun markazda ikkinchi ustoz hisobi ochilgan. Markazdagi hisobga Asosiydagi raqamni yozganda «bu raqam Abduraxmonov Yusufjonga tegishli» deb rad etiladi. Qilinadigan ish:
  - [x] (2026-12-01) Birlashtirildi: #90 (Asosiydagi raqam) ga Markaz filiali qo'shildi, #9330 o'chirildi (unga hech narsa bog'lanmagan edi; zaxira `erp-before-merge-yusuf-20261201.dump`). **Markazda Yusufjonga guruh biriktirilmagan** — markaz fayllarida uning guruhi yo'q edi; Markaz rahbari panelda biriktiradi.
  - Eski reja: markaz guruhlari, darslar, oylik qoidasi, filial Asosiy hisobga o'tadi, takror hisob o'chiriladi yoki nofaol qilinadi. Qaysi raqam asosiy bo'lishini founder/Yusufjon aytadi.
  - [x] (2026-12-01) Qidirildi (faol ustoz/xodim, ism-familiya o'rni almashgan va x/h, -jon farqlari bilan): boshqa juft yo'q.
  - Eski reja: ism+familiya bir xil, telefon har xil, ikki tashkilotda (ayniqsa markaz ro'yxatidagi qolgan 39 ta yangi ustoz).
  - [ ] Panelda: telefon boshqa xodimga tegishli bo'lsa, faqat rad etmasdan «shu odammi? — hisoblarni birlashtirish» taklifi (yoki boshqa filialdagi mavjud xodimni o'z filialiga qo'shish oynasi), shunda takror hisob ochilmaydi
- [x] (05.12) Ustoz «O'quvchilar» bo'limi yopildi (`TEACHER_ROSTER_UNTIL=2026-12-04`, foydalanuvchi: Excel to'g'ri to'ldirildi). Keyin: kodini olib tashlash (Markaz filiali importidan keyin)
- [ ] **Markaz kurs bosqichlari** (`docs/markaz-bosqichlar.md`, qarorlar 03.12): 1) kurs/bosqich/narxlar ✓ 2) guruh jadvali → avtomatik darslar ✓ (03.12, deploy qilindi)
  - [~] **3. Excel importi** — 05.12: IELTS zone, Qo'g'ay, Junior kiritildi (`org/markaz_import.py`, CHANGELOG). **Qolgan: Markaz filiali fayli** (rahbar hali bermagan) — shu modul bilan: parse → sinov (rollback) → zaxira → commit. Rahbarlarga: `Markaz_import_natija_2026-12-05.xlsx` (telefonsiz 22, 1% chegirma 3, ustoz chiqargan/qo'shgan, bo'sh guruhlar 6, jadvalsiz 3). Eski reja: rahbarlar `datalar/o'quv markaz/toldirilgan-namuna/` fayllarini qaytargach: yashirin «ID (tizim)» bo'yicha mavjudni yangilash, yangisini qo'shish, «Ketgan» → chiqarish; bosqich guruh nomidan (aniqlanmaganlar ro'yxati); ustoz/2-ustoz, kunlar+vaqt → `sync_lessons`; chegirmalar; guruh o'z narxini bosqich narxiga o'tkazish (SAT 499 000 → 295 000 ham). Avval sinov (--report), zaxira, keyin --commit
  - [~] **4. Bosqichni yakunlash — deploy qilindi 07.12 22:28.** Endi: rahbarlar «Sinflar → Bosqichlar»da boshlangan sanalarni kiritadi (87 guruh), bosqichsiz 36 guruhga bosqich tanlaydi. Reja edi: guruhga bosqich boshlangan sana + davomiylik (standart 3 oy); tugashiga 2 hafta qolganda panelda eslatma (Telegram yo'q); ustoz ilovasida har o'quvchiga o'tdi / qayta o'qiydi / ketdi + ball → rahbar tasdiqlaydi → guruh keyingi bosqichga (narx keyingi oydan), qayta o'qiydiganlar shu bosqichdagi boshqa/yangi guruhga (to'liq narx, chegirma saqlanadi), IELTS Max — kurs tugaydi; StudentStage tarixi
  - [ ] 5. Ota-ona ilovasida bosqichlar tarixi, chekda «Kurs: …», hisobotlar (o'tish foizi, ustoz natijasi, bosqich tushumi)
- [ ] Markaz Excel namunasi (`docs/namunalar/Markaz_malumot_namunasi.xlsx`) rahbarlardan qaytgach — import buyrug'i (yangilash, takror ochmaslik), ustozlar, guruh jadvali (Lesson), chegirmalar
- [~] Markaz guruhlari dars jadvali (Lesson) — guruh formasida naqsh → avtomatik darslar (03.12, deploy); qolgani — Excel importi bilan (3-bosqich)
  - 03.12: jadvalsiz ham ustoz «Guruhlarim»da guruhlar ko'rinadi; lekin «Bugun/Hafta», davomat va chekdagi «kurs kunlari» hali jadvalni talab qiladi

## Taqdimot takliflari (2026-11-26)

- [x] O'quv markazda guruhdan-guruhga o'tkazish — faqat filial rahbari (`students.move`)
- [x] Bog'cha galereyasi: ota-ona faqat o'z farzandi belgilangan rasmlarni ko'radi
- [x] Avans summasi qo'lda (foiz olib tashlandi); ko'p filialli ustozda qat'iy oylik birinchi filialga — tasdiqlandi
- [x] Galereya: tarbiyachi o'z telefonidan (ustoz ilovasidan) rasm yuklaydi
- [x] Galereya: yangi rasm belgilanganda ota-onaga Telegram xabari; «Fotograf» lavozimi
- [x] Galereya: video qilinmaydi (founder qarori — server diski)

## Ko'chirish (my.spetion.uz) — 2026-11-26

- [x] my.spetion.uz: DNS, SSL, hostlar, yangi SECRET_KEY, gunicorn 3 worker, galereya yuklash chegarasi
- [x] Terminal sozlovchi uchun yo'riqnoma (`docs/terminallar-yoriqnoma.md`); qurilmada filial tanlash
- [x] `tools/push_faces.py` — server API bilan (baza nusxasisiz), natija panelga qaytadi
- [x] Agent 1-bosqich (server): ulash kodi, filial kaliti, heartbeat va iz, panelda agentlar holati, `check_agents` ogohlantirishi
- [x] Agent 2-bosqich: Windows dasturi `SpetionAgent.exe` (fonda, tray, SADP qidiruv, biriktirish, avto-sync, DPAPI, o'zini yangilash)
- [~] (agent dalada ishlamadi — to'xtatildi; rasm joyida qo'lda yuklanadi) Agentni binoda sinash: Tibbiyot (4 terminal), keyin Asosiy maktab; so'ng bog'cha va markaz terminallari kelgach
- [ ] Founder javoblari: Excel (narx/chegirma, «Grand/Free/tibbiyot/bol-y/Yozda», sentabr–noyabr to'lovlari, kirill ismlar)
- [x] Mock ma'lumotlarni o'chirish (2026-11-28; zaxira `/var/backups/erp/erp-before-mock-wipe-20261128.dump`)
- [x] Asosiy maktab: 25 sinf, 420 o'quvchi, ota-onalar, 61 xodim (2026-11-28)
- [x] Asosiy maktab: oylik badal, chegirma, grant, Free, sentabr–noyabr to'lovlari (2026-11-28)
- [ ] Asosiy maktab: `korib_chiqish.txt` dagi 30 holat (badalsiz 20, bol-y/spravka 4, «Shoxsanam opa», «25-da», «100$», 200 000)
- [x] Asosiy maktab: dars jadvali (1000 dars, 2026-11-28); o'quvchi rasmlari Telegramdan 305 / 415, ustozlar 25 / 47
- [ ] Asl ma'lumotlarni `datalar/` ga yig'ish va kiritish: Tibbiyot (eski serverdan), Asosiy maktab (Excel + terminaldagi 190 kishi/123 yuz), bog'cha, markaz
  - [x] Bog'cha — 7 guruh, 121 bola, 25 tarbiyachi + mudira kiritildi (03.12, prod)
  - [ ] Bog'cha: yetishmagan ma'lumotni panelda to'ldirish (mudira) — 28 bolada ota-ona telefoni yo'q (22 tasi 2-guruhda), 13 bolaning ismi to'liq emas («Tolipov S», «Sabina»), 8 tarbiyachida telefon yo'q (kira olmaydi), 4-guruhda ismsiz 3 telefon, 7-guruhga 2-tarbiyachi; 12 «lavozimsiz» xodim tarbiyachi qilib yozildi — haqiqiy lavozimi (enaga/oshpaz/qorovul) aniqlansa tuzatish
  - [x] Bog'cha tarbiyachisi ustoz sahifasida «Guruhlarim»da o'z guruhini ko'radi (03.12, deploy)
- [ ] **Hikvision MLA (2026-12-03):** Profitdev MCHJ nomidan DocuSign'da bizning tomondan imzolandi; **Hikvision ham imzoladi (2026-12-04, «Completed»)**; TPP'da ochildi (06.12): **Hik DeviceGateway V1.8.2.4 Linux64** — tayyor ISUP server (terminal → ISUP/ISAPI → gateway → HTTP bizga), `docs/isup-server.md` 0-bo'lim. Arxiv yuklandi va ko'rildi (06.12, `docs/isup-server.md` 0.1): API yetarli (ISAPI pass-through, yuz binary), litsenziya kaliti yo'q, lekin **min 4 GB RAM** va 80/443 portlarni egallaydi → alohida VPS tavsiya. Noutbuk VM'ida o'rnatildi va o'lchandi (06.12 kechasi, `docs/isup-server.md` 0.2): **xotira ~0.5 GB** (2 GB droplet yetadi), API ishlaydi, `access/gateway.py` tayyor (ulanmagan). CPU Hyper-V VM'ida ishonchsiz. **06.12 kunduzi my.spetion.uz ga o'rnatildi** (`/opt/hikgw`, `hikgw.service`, Hikvision install.sh'siz; 217 MB RAM, ~22% yadro; ISUP 7661 ochiq; gateway'da Asosiy terminallari `spetion13–16` kutyapti; `docs/isup-server.md` 0.3, `deploy/hikgw/`). Keyingi: maktabda `python deploy/hikgw/point_terminals.py 13` (bitta terminal) → `gateway_sync.py` bilan yuklanmagan rasmlar (3/3/4/4) → qolgan 3 terminal → Device'ga `transport=isup` va sync'ni gateway'ga ulash. Eski reja: Hikvision 1–3 ish kunida imzolaydi → pochtaga xat → TPP'dan yuklash: **Hik DeviceGateway Linux64** (arxiv paroli pochtaga keladi) va **ISAPI_Face Recognition Terminals_Value Series** qo'llanmasi → DeviceGateway'ni o'rganish (RAM, Docker, API) va ISUP rejasini qayta ko'rish (`docs/isup-server.md`)
- [ ] **ISUP server** (`docs/isup-server.md`): founder ISUP SDK (Linux64) ni o'z hisobi bilan yuklab oladi → M0 faceURL sinovi (LAN) → M1 CMS + pass-through → M2 hodisalar → M3 Django (`Device.transport`, `RemoteClient`) → M4 terminallarni o'tkazish (Tibbiyot, keyin Asosiy maktab). Asosiy maktab: httpHosts 2-slotini hoziroq bizga yo'naltirish mumkin
- [ ] Exam platformasidagi sinov o'quvchilarini tozalash (ERP tomonidagi bog'lanishlar o'chirildi)
- [x] Exam: maktab admini (direktor) — ko'rinish va boshqaruv o'z maktabi bilan cheklangan; parallel/maktab reytingi bitta tashkilot ichida (2026-11-29, spetion-exam `bc7cc12`, `71684e3`; exam-new'da API e2e 31/31)
- [ ] Exam: haqiqiy bazani eski serverdan (exam.spetion.uz: 217 o'quvchi, 923 natija, 58 imtihon) ko'chirish, Tibbiyot/Asosiy maktablarga bo'lish, sinf nomlarini ERP'dagidek qilish, ERP bilan bog'lash; direktorlarga `create_admin --school`; sinov direktorlari (`exam_test_credentials.csv`) o'chiriladi
