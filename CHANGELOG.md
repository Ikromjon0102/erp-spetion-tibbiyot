# O'zgarishlar tarixi

Yangi o'zgarishlar yuqoridan qo'shiladi.

## Ketmagan SMS: yuborgan odamga xabar va qayta yuborish (2026-12-29, deploy qilindi 30.12 00:22, prod `fe8c491`)
- SMS ketmasa (Eskiz bilan aloqa yo'q, qabul qilmadi yoki rad etdi) — **yuborgan odamning o'ziga** brauzer bildirishnomasi va (ulangan bo'lsa) Telegram: «N ta SMS ketmadi». Bir marta, 08:00–21:00 orasida, urinishlar tugagach. Panelda ham hal qilinguncha ogohlantirish turadi.
- Bosilsa — **«Ketmagan SMSlar»** (`/panel/sms/ketmagan/`): soni, narxi, balans; «Qayta yuborish» yoki «Yopish». Qarz eslatmasi bugungi qarz bo'yicha qayta tuziladi: to'lab bo'lganlarga ketmaydi, summa yangilanadi; ikki marta bosilsa ham bir marta ketadi. Odatdagi yo'l bilan qayta yuborilsa ham ro'yxat o'zi yopiladi.
- Eskiz qabul qilib, yetkaza olmaganlari (REJECTED) alohida, qayta yuborilmaydi — raqamni tekshirish kerak. Ro'yxatda oxirgi 3 kun.
- Har kim faqat o'zi yuborganini ko'radi. `sms/failed.py`, migratsiya `sms/0004`, testlar `sms/test_failed.py`.
- Tuzatish: cron'dan ketadigan bosqich eslatmalari (`push/reminders.py`) endi yuborilib bo'lguncha kutadi (`wait=True`).

## Yordamchi: «Ketishi mumkin» tuzatildi (2026-12-29, deploy qilindi 22:18, prod `9575680`)
- Terminaldan o'tgan kun endi «kelgan» hisoblanadi, ustoz davomatda «kelmadi» qo'ygan bo'lsa ham (maktablardagi 4 boladan 3 tasi noto'g'ri tushgan edi). Ketma-ket va 30 kunlik hisob bir xil kunlardan, to'liq sababli kunlarsiz (`reports.presence_days`).
- Bot ulanganda darhol yordamchi tugmalari chiqadi; eski «Baholar» tugmasi AI'ga savol bo'lib ketmaydi.

## Founder yordamchisi: Telegram'da hisobot va savol-javob (2026-12-29, deploy qilindi 17:48, prod `d2b4c3f`)
- @spetion_robot'da faqat ro'yxatdagi odamga (`AssistantAccess`, «maktab egasi» yoki texnik admin) tugmalar: **📊 Bugun · 💰 Oylik tushum · 🔴 Qarzdorlar · ⚠️ Ketishi mumkin · 🖥 Tizim holati** (oxirgisi — texnik admin). Hammasini sayt hisoblaydi, AI kerak emas. Boshqalar uchun bot o'zgarmadi.
- **Har kuni 08:00 xulosa** (`send_digest`): kechagi kun (dushanba — shanba va yakshanba), oy rejasi, qarz, ketishi mumkinlar soni.
- **Erkin savol** — Claude API (`assistant/ai.py`): AI faqat tayyor hisobot funksiyalarini chaqiradi, bazaga kirmaydi, hech narsani o'zgartirmaydi. O'quvchi ismi AI'ga yuborilmaydi ([O123] belgisi, ismni sayt qo'yadi). Hisobotda yo'q raqam chiqsa ogohlantirish. Xarajat chegarasi kuniga $0,5, oyiga $5; har savol narxi bilan jurnalda (`AiQuestion`).
- «Ketishi mumkin»: ketma-ket kelmagan, ko'p qoldirgan, bahosi tushgan + qarz (`reports.risk`; faqat qarzning o'zi belgi emas).
- Maktabda deyarli hech kim kelmagan kun «Dam olish kunlari»ga yozilmagan bo'lsa — hisobotda aytiladi.
- `.env`: `ANTHROPIC_API_KEY` (bo'sh — AI o'chiq), `AI_MODEL`, `AI_EFFORT`, `AI_DAY_USD`, `AI_MONTH_USD`. Yangi paket `anthropic`, migratsiya `assistant/0001`, testlar `assistant/tests.py`. Yoqish tartibi: `docs/runbook.md`.

## To'lovni tasdiqlash oynasi, maktabda qo'shimcha guruh yo'q (2026-12-29, deploy qilindi 10:49, prod `5929539`)
- **To'lov qabul qilish:** tugma bosilganda to'lov darhol yozilmaydi — oynada o'quvchi, summa (raqam va so'z bilan), oy, usul, kassa, sana va to'lovdan keyingi qarz/avans chiqadi: «Yo'q, tuzataman» / «Ha, qabul qilaman». Ogohlantirish: bugun shu o'quvchidan to'lov olingan bo'lsa, summa qarzdan ko'p bo'lsa, sana bugungi bo'lmasa. Hamma tashkilotda. `templates/panel/pay.html`, `today_paid` (`panel/views_finance.py`).
- **Maktabda «Qo'shimcha guruhlar» bo'limi yo'q** (server ham rad etadi); sinf «Tahrirlash»da almashtiriladi. Markaz va bog'chada o'zgarmadi. `Enrollment.allowed_for`; migratsiya yo'q; testlar `panel/test_pay_confirm.py`.

## Muzlatish maktablarda ham (2026-12-29, deploy qilindi 10:05, prod `0066011`)
- O'quvchi kartasidagi «Muzlatish» endi maktablarda ham bor (oldin faqat o'quv markazda edi). Qoida bir xil: eng uzog'i 14 kun, ustma-ust bo'lmaydi, shu kunlar oylikdan chiqadi (kalendar kun); oldindan to'langan bo'lsa ortiqchasi avansga o'tadi; bekor qilinsa hisob qaytadi. Bog'chada — yo'q.
- `Freeze.KINDS`, `Freeze.allowed_for` (`billing/models.py`), migratsiya yo'q; testlar `billing/test_joined.py`.

## Chorak imtihoni: qog'ozdagi natijalarni kiritish (2026-12-25, deploy qilindi 15:47, prod `0202e4f`)
- Panel → «Imtihon natijalari» → **«Chorak imtihonini ochish»** (`exams.approve`): chorak, birinchi va oxirgi kuni, ustozlar muddati (bo'sh — oxirgi kuni 19:00) va platformada topshiradigan sinflar («8–10-sinflarni belgilash» tugmasi; hamma qog'ozda bo'lsa belgilanmaydi). Keyin o'zgartirish mumkin; natijasi kiritilgan sinfni platformaga belgilab bo'lmaydi.
- Ustozda oldingidek «Imtihon» tugmasi: faqat qog'ozda topshirgan sinflari chiqadi. Tasdiqlash va Excel oldingidek.
- Shu kunlarga yoki 7 kun yaqiniga to'g'ri kelgan 2 haftalik imtihon (natijasi bo'lmasa) olib tashlanadi va qayta ochilmaydi.
- Ota-ona: «2-chorak imtihoni (…)» sarlavhasi; «Choraklar bo'yicha» ustunida qog'ozdagi chorak foizi.
- `ExamDay.quarter`, `end_date`, `online_groups` (migratsiya `exams/0002`), testlar `exams/tests.py`.

## Dashboard: oyda tushgan pul tarkibi (2026-12-23, deploy qilindi 24.12 00:26 va 00:35, prod `9bde2fc`)
- Founder (Tibbiyot): «kutilgan to'lov bilan to'langan farq qilyapti, yig'ilgan kutilgandan ko'p». Sabab: «To'langan» — oyda kassaga tushgan hamma pul, unda o'tgan oylar qarzi va keyingi oy uchun oldindan to'lov ham bor (dekabr, Tibbiyot: kutilgan ≈169 mln, tushum ≈171 mln, shundan dekabr uchun ≈145 mln, eski qarz ≈23 mln, oldindan ≈2,6 mln).
- Endi «To'langan» ostida: **shu oy uchun · eski qarzlar · oldindan**; tashkilot kartasida «shu oy uchun», filial jadvalida sichqoncha bilan ko'rsatilganda. Har o'quvchi × filial: oy ichidagi to'lov avval eski qarzni, keyin shu oy hisobini yopadi, ortgani — oldindan; oy boshidagi avans shu oy hisobini birinchi yopadi.
- **«% yig'ildi» va «To'lanmagan»** endi faqat shu oy hisobi bo'yicha (avval eski qarz to'lovi shu oy to'lovidek sanalardi). `panel/owner_stats.py`, test `panel/test_owner.py`.
- Prod tekshiruvi (Tibbiyot, dekabr): tushum 171 075 000 = shu oy 141 443 000 + eski qarz 27 239 000 + oldindan 2 393 000; to'lanmagan 23 944 000. Tuzatish (24.12 00:35 prodda): «%» noyabrda dekabr uchun oldindan to'langanni ham hisobga oladi (84% → 86%).
- Tuzatish (24.12 00:35 prodda, brauzerda tekshirildi): «To'langan» ostidagi uch qism katta shriftda chalkash chiqardi — endi kichik ikki ustunli ro'yxat; filial jadvalida sichqoncha yozuvi HTML'ni buzardi (`mny` atribut ichida) — endi oddiy raqam.

## Tanlab SMS yuborish, Eskiz'dan matn qo'shish (2026-12-22, deploy qilindi 22:32, prod `438da9b`)
- **O'quvchilar** ro'yxatida (sinf / guruh tanlansa — shu sinf) har qatorda belgi, «Sahifadagilarni belgilash», «Tanlanganlarga SMS (N)» va «Ro'yxatdagi / Topilgan hammasiga SMS (N)» — faqat `sms.send` ruxsati borlarga. Keyin «SMS / Tanlanganlarga»: matn tanlash (shu o'quvchilar tashkilotiga mos faol matnlar), matnning o'zi, o'quvchilar soni, SMS soni va narxi, telefonsizlar, 20 soatda takrorlanganlar, boshqa tashkilot o'quvchilari (tashkilot matni ularga ketmaydi) → tasdiqlab yuborish. SMS ota-onalarga, filial yoziladi, jurnalga «Tanlab SMS yubordi». `{ism}`, `{summa}` (qarz), `{oy}`, `{tashkilot}` ishlaydi.
- **SMS → «Eskiz'dan qo'shish»:** Eskiz kabinetidagi matnlar (`/user/templates`) — tasdiqlangan (service) va reklama belgilanadi, tashkilot va turi (qarz / darsga kelmadi / boshqa — matndan taxmin) tanlanadi; matn aynan qo'shiladi (`SmsTemplate.eskiz_id`, `eskiz_type`, sms 0003). O'zgaruvchili (%w, %d), moderatsiyadagi va rad etilgan matnlar qo'shilmaydi; tizimda borlari ko'rsatiladi, takror qo'shilmaydi.
- `sms/campaign.py`: qarzdorlar va tanlanganlar uchun umumiy `_build`; `panel/views_sms.py` `sms_select`, `sms_import`; testlar `sms/test_select.py`.

## SMS jurnali: sinov SMS ko'rinmasdi (2026-12-22, deploy qilindi 22:32, prod `438da9b`)
- Sinov SMS filialga bog'lanmaydi, jurnal esa filial bo'yicha filtrlanardi — panelda ish maydoni tanlangan founder va filialli xodimlar o'z sinov SMS'ini ko'rmasdi (SMS yetkazilgan edi). Endi jurnalda o'zi yuborgan filialsiz SMS'lar ham bor (`panel/views_sms._log`).
- Prodda: Eskiz «SPETION SCHOOL» matni (109865) tasdiqlandi — faollashtirildi, Private School va Medical School'ga alohida (SmsTemplate 4, 5). 22.12 sinov: 2 ta SMS yetkazildi.

## Kassa qoldig'i va pulni ko'chirish (2026-12-21, deploy qilindi 22.12 22:32, prod `438da9b`)
- Qarorlar — `docs/qarorlar.md` «kassa qoldig'i» (so'rovnoma javoblari): qoldiq filial bo'yicha, tasdiqsiz, hamma tashkilotda, kvitansiya ixtiyoriy.
- **Kassa sahifasi** tepasida «Kassadagi qoldiq — hozir»: filial × to'lov turi (naqd, to'lov tizimi, karta, bank hisob raqami) va jami. Qoldiq = boshlang'ich qoldiq + kirim − chiqim (xarajat, oylik) ± ko'chirish, boshlang'ich qoldiq kunidan bugungacha. Kiritilmagan tur — «—». Kassir va filial rahbari o'z filialini, founder va rahbariyat hammasini ko'radi (xarajatlarni ko'rish ruxsati bo'lmasa ham qoldiq ko'rinadi, xarajat qatorlari emas).
- **Boshlang'ich qoldiq** (`/panel/tolovlar/kassa/qoldiq/`): filial, sana (shu kun ochilishidagi pul), har tur summasi; qayta kiritilsa yangisi amal qiladi.
- **Pul ko'chirish** (`/panel/tolovlar/kassa/kochirish/`): «Ko'chirildi» — turdan turga (naqd → bank, naqd → karta, karta → bank) yoki boshqa filial kassasiga; «Qo'lda berildi» — rahbar yoki founderga (kassadan chiqadi, tushum ham xarajat ham emas). Izoh, kvitansiya rasmi. Yonida hozirgi qoldiq.
- Ko'chirishlar Kassa ro'yxatida «⇄ ko'chirish» (kirim/chiqim summasiga qo'shilmaydi), «Faqat ko'chirish» filtri, Excel'da ham. Qabul qilgan filial ham ko'radi.
- Bekor qilish (o'chirilmaydi, sabab majburiy): yozgan xodim shu kuni, «To'lovni bekor qilish» ruxsati borlar va founder har doim. Jurnalga yoziladi.
- Yangi ruxsat `payments.cashbox` — to'lov qabul qiladiganlarga va Hisobchi lavozimiga o'zi qo'shiladi (panel 0016). Model `finance.CashMove` (finance 0004), hisob `finance/cashbox.py`, sahifalar `panel/views_cashmove.py`, testlar `panel/test_cashmove.py`.

## O'quv markaz uchun yangi dars jadvali (2026-12-21, prodda, 2fe8d90 + c70c0d0)
- Markaz xodimlari maktabnikidek «hafta × dars soati» jadvalini yoqtirmadi. Endi markazda «Dars jadvali»: **toq kunlar / juft kunlar**, filial tanlovi va 3 ko'rinish:
  - **Xonalar** — qator xona, gorizontal vaqt; har guruh kartochka (nomi, vaqti, ustozi, o'quvchilar soni), rang — ustozniki; xona tanlanmagan guruhlar «Xonasiz» qatorida.
  - **Ustozlar** — qator ustoz (kim qachon band).
  - **Ro'yxat** — vaqt bo'yicha, telefonda o'zi shu ko'rinish ochiladi.
- Bugungi kun: qizil «hozir» chizig'i, davomat belgisi (yashil — olingan, to'q sariq — boshlangan, hali olinmagan), «Hozir bo'sh xonalar» (qachongacha bo'shligi bilan).
- Bir xona (yoki ustozda) vaqti to'qnashgan darslar qizil chiziq bilan va tepada ogohlantirish.
- Bitta guruhning haftalik jadvali (`?sinf=`) va maktab jadvali avvalgidek. `panel/center_timetable.py`, `templates/panel/schedule_center.html`.
- Testlar: `panel/test_center_timetable.py` (7).
- Tuzatish (prodda, c70c0d0): «Xonasiz» qatorida ustma-ust tushgan guruhlar «to'qnashuv» deb ko'rsatilmaydi (prodda Junior va Qo'g'ayda noto'g'ri ogohlantirish chiqdi).
- edutizim bilan solishtirildi (faqat o'qish): Markaz 63 guruhidan 62 tasining kuni/vaqti/xonasi bir xil; edutizim'da faqat Markaz filiali bor. Bizda Markazda 2 xona yo'q («3-room asosiy», «6 - room asosiy»), 2 joyda xona to'qnashuvi bor (toq kunlar: «7 - room asosiy», «Offmart 6»).

## «Xonalar» menyuda (2026-12-20, prodda, 2fe8d90 bilan)
- Xonalar ro'yxati (qo'shish, nomini o'zgartirish) bor edi, lekin faqat «Dars jadvali» tepasidagi tugmada — markaz xodimlari topa olmagan. Endi «Sozlamalar → Xonalar» (telefonda «Ko'proq»). Guruh va dars formalaridagi yo'l-ko'rsatma matni ham yangilandi.
- Prodda (ma'lumot): Qo'g'ay filialiga 2–10-xonalar qo'shildi (jami 10), zaxira `erp-before-rooms-qogay-20261220-1754.sql.gz`.
- Asosiy maktab: ustoz «keldi» degan, lekin terminal ko'rmagan o'quvchilar hisoboti (14–19.12) — `datalar/` da (repoda emas): 9 tasi dekabrda umuman skan qilinmagan, 57 tasi haftada 3+ kun.
- Markaz uchun yangi dars jadvali namunasi (xonalar × vaqt, toq/juft kunlar, ustozlar, ro'yxat) — `datalar/o'quv markaz/jadval-namuna/`, founder/markaz fikrini kutmoqda.

## Ota-onalarni Telegram botga ulash: ulanmaganlar ro'yxati va yo'riqnoma (2026-12-20, prodda, 9562516)
- Sabab: «keldi/ketdi» xabari bor, lekin Asosiy maktabda 522 ota-onadan 5 tasi botga ulangan (Tibbiyot 61/115). Hamma ota-onaning telefoni tizimda — ulash: bot → «Start» → «Telefon raqamni yuborish».
- Panel: bosh sahifada «Telegram bot» kartasi (ota-onasi ulangan o'quvchilar / jami), bosilsa — «O'quvchilar» ro'yxati yangi holat bilan: «Ota-onasi Telegram botga ulanmagan». Shu ro'yxat tepasida ota-onalarga yo'riqnoma (nusxa olish tugmasi, bot havolasi).
- «Mening sinfim» (sinf rahbari): «Telegram bot» kartasi (ulangan / jami), har o'quvchida «✓ Telegram» yoki «Telegram yo'q», «ulanmaganlar» filtri (`?tg=0`) va yo'riqnoma.
- Yo'riqnoma matni — `tgbot.services.parent_guide` (maktab / markaz matni), bot nomi `getMe`dan (keshlanadi; zaxira `BOT_USERNAME`, standart spetion_robot).
- Testlar: `tgbot/test_parent_link_list.py` (2).
- Video (repoda emas): «Telegram botga ulanish» — ota-onalar uchun, telefon, 37 s (`datalar/videolar/ota-onalar-telegram-botga-ulanish.mp4`).
- Prodda (faqat ma'lumot): 12.12 imtihoniga kechikkan natijalar qo'shildi — 7-Red 1 o'quvchi, 5-Red 2 o'quvchi (rus tili, adabiyot), zaxira `erp-before-exam-fix-20261219-1851.sql.gz`.

## Markaz bosh sahifasi kartalari, ro'yxatda yangi ustunlar, telefon tuzatishi (2026-12-19, prodda, 0ed85aa)
- Markaz bosh sahifasida 4 karta (bosilsa — «O'quvchilar» ro'yxati shu filtr bilan): «Birinchi darsga kelmagan» (oxirgi 30 kunda kelgan, davomati olingan, bir marta ham «keldi» yo'q), «Birinchi to'lovni qilgan» (birinchi to'lovi shu oyda), «Shu oy ketganlar» (arxiv), «Muzlatilgan» (bugun). Shu filtrlar ro'yxatning «holat» tanlovida ham bor. `panel/student_lists.py`.
- O'quvchilar ro'yxatida 2 ustun: «Ketma-ket» — oxirgi davomat kunlaridan orqaga ketma-ket kelmagan kunlar (sababli sanalmaydi; 1–2 sariq, 3+ qizil), «Oxirgi to'lov» sanasi (to'lov ruxsati bilan). Telefonda kartada.
- Telefonda o'quvchi kartasidagi «Qo'shimcha guruhlar» jadvali: guruh nomi to'liq qatorda, ostida sana, holat va «Chiqarish».
- Dekabr raqamlari: markaz o'quvchilari 01.12 da import qilingan, shuning uchun «birinchi to'lov» hozircha deyarli hamma to'laganlar; yanvardan haqiqiy yangilar.
- Testlar: `panel/test_student_lists.py` (2).
- Video (repoda emas, `datalar/videolar/`): «Yangi imkoniyatlar» — rahbarlar uchun, kompyuter ko'rinishi 1920×1080, 63 s.
- Video: «Chegirmalar» — chegirma turini yaratish, o'quvchiga biriktirish, hisobot, olib tashlash; kompyuter 1920×1080, 60 s.

## Takroriy hisob qaytadan paydo bo'lmasin + markaz rahbariyatiga ruxsat (2026-12-19, prodda, c04f59f)
- «Tahrirlash»da asosiy guruh qilib o'quvchining qo'shimcha guruhi tanlansa: qo'shimcha yozuv yopiladi, shu oy asosiy hisob yangi guruh narxida, shu guruhning qo'shimcha hisobi bekor («Takroriy hisob: …» — rahbar «Bekor qilingan hisoblar»da ko'radi va tiklay oladi). O'tgan oylarga tegilmaydi; asosiy hisob bo'lmasa qo'shimchasi qoladi. `academics.enrollment.absorb_main`.
- O'quv markaz importi ham shunday (qo'shimcha guruh asosiy bo'lganda); ustoz ro'yxatidan asosiy guruhiga qayta yozish qo'shimcha yozuv ochmaydi (`roster.enroll`).
- `payments.charges` ruxsati «Markaz direktori» va «O'quv markaz rahbari» lavozimlariga ham (mavjud xodimlarga, `panel 0015`).
- Testlar: `billing/test_absorb_main.py` (4), jami 972 o'tdi.

## Takroriy oylik hisobni bekor qilish (2026-12-19, prodda, 5c5834b)
- O'quvchi kartasi → «To'lov»: har oylik hisob yonida «Bekor qilish» (sabab majburiy). Hisob o'chmaydi — «Bekor qilingan hisoblar» ro'yxatida turadi, «Tiklash» bilan qaytadi; qayta hisoblashda o'zi tiklanmaydi. Faoliyat jurnaliga yoziladi.
- Yangi ruxsat `payments.charges` — Maktab egasi, Direktor, Filial rahbari (mavjud xodimlarga ham, migratsiya `panel 0014`). Filial rahbari faqat o'z filiali o'quvchilarini ko'radi. Kassirda yo'q.
- Sabab: import va «Tahrirlash»dan keyin bir nechta o'quvchida bir guruh bir oyda ikki marta hisoblangan edi (asosiy + o'sha guruh qo'shimcha sifatida). Prodda tuzatildi (zaxira olingan): asosiy hisob bekor, to'liq qo'shimcha hisob qoldi.
- Testlar: `billing/test_charge_cancel.py` (5), jami 968 o'tdi.

## «Mening sinfim» tuzatishlari (2026-12-19, deploy qilindi `35808ae`)
- Belgi (sariq) mezoni: maktabda bir kunda bir necha dars — endi butun kun kelmagan kunlar (3+), oylik davomat 85% dan past yoki o'rtacha baho 3,5 dan past; «N kun kelmagan · N darsda yo'q» (avval har dars «marta kelmadi» sanalib, sinfning yarmi sariq bo'lardi).
- Tungi rejimda sariq kartalar o'qiladi (shaffof sariq fon); sarlavha qirqilmaydi (sinf nomi, «Mening sinfim» — pastki qatorda).
- Video: `ustozlar-mening-sinfim.mp4` (48 s).
- Yana videolar (19.12, `datalar/videolar/`, repoda emas): markaz ustozi guruh ro'yxati (32 s), kassir to'lov va chek (44 s), qarzdorlarga SMS (52 s), guruhni o'chirish va «Kutayotganlar» (44 s).
- Ovoz uchun VoiceLab.uz (o'zbek TTS) sinaldi: SMS videosi «Shohruxmirzo» ovozi bilan qayta yozildi (42 s); yangi video «O'quvchini o'tkazish va chiqarish» (39 s, «Davronbek»).

## Telefon ko'rinishi: guruhlar va hafta jadvali (2026-12-19, deploy qilindi `4677f54`)
- Guruhlar jadvali telefonda: har raqam yonida ustun nomi (O'quvchi, To'lagan, Kutilgan, Yig'ildi) — avval yalang'och raqamlar edi.
- Markaz bosh sahifasidagi hafta jadvali telefonga sig'adi: kun qisqa nom (Du, Se...), «Guruh» ustuni yashirin (davomat «3/3» da bor).
- Video qo'llanma: «Davomat va guruhlar sahifasi» — markaz filial rahbarlari uchun (75 s, `datalar/videolar/markaz-rahbarlari-davomat-va-guruhlar.mp4`; pipeline `datalar/videolar/pipeline/`, namunaviy baza, soxta ismlar).

## Gateway nazorati (2026-12-18, serverda o'rnatildi)
- `deploy/hikgw/hikgw_watch.sh` (`/usr/local/sbin`, cron har 5 daqiqa, `/etc/cron.d/hikgw-watch`): 7091 (dg_pss) javob bermasa (20 s oraliq bilan 2 marta) — `hikgw` qayta ishga tushadi va Telegram'ga xabar (`/root/.spetion-alert`); 30 daqiqada ko'pi bilan bir marta. Bitta tekshiruv ~0,04 s. Jurnal: `/var/log/hikgw-watch.log` (faqat hodisa bo'lsa).

## Maktabda «Ustozlar bo'yicha» olib tashlandi (2026-12-18, deploy qilindi, prod `591c155`)
- Guruhlar sahifasidagi ustozlar bo'yicha pul taqsimoti endi faqat o'quv markazda (foizli oylik). Maktablar qat'iy oylikda — u yerda faqat sinf bo'yicha to'lovlar (to'lagan, kutilgan, yig'ildi) qoladi (founder).

## Sinf rahbari va «Mening sinfim» (2026-12-18, deploy qilindi, prod `4f435c2`)
- `Group.class_teacher` (academics 0015): panel → sinfni tahrirlash → «Sinf rahbari» (maktab). Asosiy maktabda «Kelajak darsi» ustozidan oldindan to'ldiriladi (0016: 25 sinfdan 23 tasi; 8-Ingliz, 8-Med rus va Tibbiyotning 6 sinfi — founder tanlaydi). Guruhlar jadvalida sinf rahbari ko'rinadi (yo'q bo'lsa — belgi).
- Ustoz ilovasi `/ustoz/sinf/<id>/`: sinf rahbari — bugun kim keldi (Face ID), shu oy davomati, fanlar bo'yicha o'rtacha baho, ko'p kelmagan (3+) yoki bahosi 3,5 dan past o'quvchilar (sariq), ota-ona telefonlari (bosib qo'ng'iroq). Bosh sahifada «Mening sinfim» kartasi.
- Markaz va bog'cha: dars beradigan ustoz/tarbiyachi o'z guruhi sahifasini (davomat, telefonlar) ochadi — «Guruhlarim» kartasi endi doim bosiladi. Maktabda fan ustozi boshqa sinf sahifasini ko'rmaydi.

## Guruhlar sahifasi — jadval va oy puli (2026-12-18, deploy qilindi, prod `b2d23fe`)
- Kartalar o'rniga jadval: nom (va daraja), ustoz (markazda ismi, maktabda «N ta ustoz»; ustozsiz — belgi), kunlar va vaqt (markaz), o'quvchilar soni (bosilsa ro'yxat), filial (bir nechta bo'lsa), bosqich tugash sanasi (tugayotgan — sariq, o'tgan — qizil). Ustida jami guruh va o'quvchi.
- Qidiruv (guruh nomi yoki ustoz ismi), filial va dars kunlari (Du-Ch-Ju / Se-Pa-Sh) filtri.
- O'quvchilar soni endi faqat faollar (chiqarilganlar sanalmaydi) — o'quvchilar ro'yxati va ustoz sahifasi bilan bir xil.
- **Oy puli** (to'lovlarni ko'rish ruxsati bilan; oy tanlanadi): har guruhda «To'lagan N / M», «Kutilgan» (shu oy hisoblari), «Yig'ildi» (shu oy to'lovlari); **«Ustozlar bo'yicha»** bo'limi — guruh, o'quvchi, to'lagan, kutilgan, yig'ildi (oylik berishdan oldin). `billing/group_money.py`: to'lov qaysi kassaga tushgan bo'lsa, o'quvchining o'sha filialdagi guruhlariga, shu oy hisoblari ulushida.
- **Oylik (foiz) tuzatildi:** endi xuddi shu «Yig'ildi» dan hisoblanadi — avval boshqa filialda asosiy, Markazda qo'shimcha o'qiydigan o'quvchining Markaz kassasiga to'lovi ustozga tushmasdi; izohda «N o'quvchi».

## Markaz bosh sahifasi: davomat dars kunlari bo'yicha (2026-12-18, deploy qilindi, prod `10fbce7`)
- Faqat o'quv markaz ko'rilayotganda (filial rahbari yoki founder markazga kirganda) «Bugun markazda / Hali kelmaganlar» (Face ID) o'rniga: **«Bugun darsi bor»** — bugun darsi bor guruhlar va ularning o'quvchilari (asosiy + qo'shimcha, takrorsiz); **«Davomat olingan»** — necha guruhda ustoz davomat olgan, keldi / kelmadi / sababli.
- **«Davomat dars kunlari bo'yicha»** jadvali: shu hafta Du–Sh, har kun — guruh, o'quvchi, davomat olgan guruhlar, keldi, kelmadi (kelajak kunlar — reja). `panel/center_attendance.py`. Prod ma'lumotida sinaldi: Du-Ch-Ju ~72–77 guruh / ~800 o'quvchi, Se-Pa-Sh ~81–82 guruh.

## SMS (Eskiz), chegirmalar tashkilot bo'yicha, «chiqarish» xatosi, chekda ikki guruh (2026-12-18, deploy qilindi 22:05, prod `2bfc381`; cron `send_sms` qo'yildi; Eskiz kaliti .env ga — founder; 22:40 `ace6342`: «DELIVERED» holati, narx 320 so'm/qism — sinov SMS yetkazildi, 2 qism 640 so'm; 22:30 `c3cfd02`: SMS havolasi rahbariyat menyusida «Aloqa», telefonda va «Qarzdorlar» sahifasida)
- **SMS (Eskiz.uz)** — yangi `sms` ilovasi: panel → «SMS» (`sms.send` ruxsati; Direktor/Filial rahbari namunasida yo'q — founder beradi). Qarzdorlarga eslatma: matn, filial, qarz kamida → «Ko'rib chiqish» (kimga, namuna matn, telefoni yo'qlar, taxminiy narx) → tasdiqlab yuborish; bir telefonga bir matn 20 soatda qayta ketmaydi; kunlik chegara (`SMS_DAILY_LIMIT`, 3000). Sinov SMS, matnlar (Eskiz'da tasdiqlangan matn aynan; `{ism}`, `{summa}`, `{oy}`, `{tashkilot}`), jurnal (navbatda/yuborildi/yetkazildi/yetkazilmadi). Navbat: fon oqimi + cron `send_sms` (har daqiqa, yetkazilganini ham so'raydi). Eskiz: `.env` da `ESKIZ_EMAIL`, `ESKIZ_PASSWORD` (kabinet → SMS → SMS shlyuz), jo'natuvchi `4546`; token 25 kun keshlanadi, 401 da qayta olinadi. Kabinetdagi 3 ta tasdiqlangan qarz matni va moderatsiyadagi «SPETION SCHOOL» (faolsiz) qo'shildi (sms 0002).
- **Chegirmalar:** o'quvchi kartasida faqat o'z tashkiloti chegirmalari (boshqasini tanlasa «Chegirmani tanlang» xatosi chiqardi). «Chegirmalar» sahifasi tashkilotlar bo'yicha, har chegirmaning shu oy summasi va jami (`discount_sums`).
- **«Chiqarish» xatosi (SAT 1-3):** boshqa guruhda (ko'pincha boshqa filialda) ham o'qiydigan o'quvchi chiqarilsa — butunlay chiqmaydi: o'sha guruh asosiy bo'ladi, filiali o'sha guruh filiali (`academics.enrollment.promote`); shu oy hisoblari qoladi, keyingi oylar — yangi guruh bo'yicha. Prodda (18.12, zaxira `erp-before-sat-fix-20261218-1623`): import xatosi bilan IELTS zone/Junior'ga yozilib, rahbar chiqarib yuborgan 6 o'quvchi qaytarildi — SAT 1-3 asosiy guruh, Markaz filiali, noto'g'ri 499 000 / 295 000 hisob o'rniga SAT hisobi (to'lovlari yo'q edi). Guruhda endi 21. Xuddi shunday Yusufjonning Matematika guruhlaridagi 4 o'quvchi (founder roziligi) — Markazga, guruhi asosiy.
- **Chek:** markazda o'quvchi shu filialda bir necha kursda o'qisa, chekda har guruh nomi, ustozi va kunlari.

## Terminallarga rasm: firewall avtomatik, VIP (2026-12-18, deploy qilindi 11:51, prod `a9b9e71`)
- **Muammo (17.12):** 83 kishining rasmi (Asosiy 77, Tibbiyot 6) terminallar tomonidan «checkTheImageServerConfiguration» bilan rad etildi. Sabablari: (1) maktablarning tashqi IP'si kuniga 3–4 marta almashadi, 7091 (gateway rasm serveri) esa ufw'da eski IP'larga ochiq edi; (2) gateway'ning rasm serveri `dg_pss` qotib qolgan (5 kun ishlagan, 7091 ulanishlarni qabul qilmaydi, navbatda 12 mingdan ortiq).
- **Firewall avtomatik (serverda o'rnatildi 18.12):** `deploy/hikgw/hikgw_fw.py` (`/usr/local/sbin`, cron har daqiqa, `/etc/cron.d/hikgw-fw`) — 7091 faqat gateway'ga ISUP bilan ulangan yoki so'nggi 15 daqiqada davomat yuborgan terminallar IP'siga ochiladi, 6 soat ko'rinmagan IP yopiladi; faqat «hikgw-auto» izohli qoidalar. Eski qo'lda qo'yilgan ikki qoida o'chirildi.
- **Provayder diapazonlari (founder ruxsati, 18.12):** Asosiy maktab IP'si bir kunda 5 marta almashdi, terminal rasmni ko'pincha firewall hali bilmagan IP'dan yuklaydi. Endi 7091 doimiy ochiq: Uzbektelecom (AS8193, RIPEstat e'lonlari birlashtirilgan — 27 blok) + 85.217.140.0/24 + 95.214.208.0/22 — `deploy/hikgw/isp_ranges.txt`, qo'llash `deploy/hikgw/hikgw_isp.sh` («hikgw-isp» qoidalar). `hikgw_fw.py` boshqa IP'lar uchun ishlashda davom etadi. Shu kuni Asosiy va Tibbiyotning 8 terminalida hamma (468/147) va VIP'lar bor.
- **Navbat:** bu xato endi vaqtinchalik — 24 soat qayta uriniladi (avval 3 urinishda tashlab yuborilardi).
- **VIP — barcha terminallar** (founder: founder va oilasi hamma tashkilot terminallarida): panel → Qurilmalar → «VIP — barcha terminallar» (faqat rahbariyat). Ism + rasm → Face ID 6xxx, rasm gateway'dagi **hamma** terminalga navbat bilan; «O'chirish» — hamma terminaldan olib tashlanadi, qayta yoqsa bo'ladi. `User.Role.VIP` (accounts 0012): tizimga kira olmaydi, o'quvchi/xodim ro'yxatlari, davomat va maoshda yo'q.
- 18.12: founder bergan 2 VIP (6001, 6002) bazaga qo'shildi (zaxira `erp-before-vip-20261218-0556`), Tibbiyot 4 terminaliga yuborildi; Asosiyga navbatda (maktab tarmog'ida 7091 ulanishlari yarim yo'lda uziladi — router qayta yoqilishi kerak).

## O'quv markaz: guruhni o'chirish, filial kassasi, «guruh» atamalari (2026-12-13, deploy qilindi 14:07, prod `b6ef46d`; 1199 to'lovga filial yozildi)
- **Guruhni o'chirish** (founder: rahbarlar guruhlarni noto'g'ri kiritgan, markazlar ishga tushguncha): guruh tahrirlash sahifasida «Guruhni o'chirish» → nima o'chishi ko'rsatiladi (o'quvchilar, kutishga o'tadiganlar, hisoblar summasi, to'lovlar, davomat) → «Ha, o'chirilsin» belgisi. Shu guruhning oylik hisoblari (qarzlari) o'chadi; o'quvchilar o'chmaydi — boshqa guruhi yo'qlari «Kutayotganlar»ga tushadi; to'lovlar avans bo'lib qoladi. Faqat markaz guruhi, `groups.change` ruxsati, audit jurnalida. `academics/group_delete.py`.
- **Har filialning o'z kassasi:** `Payment.branch` (billing 0011; eski to'lovlar — o'quvchining filiali). To'lov faqat shu filial guruhlari hisobini yopadi (`allocate_by_branch`; asosiy hisob — o'quvchi filiali, qo'shimcha guruh — guruh filiali). Ikki filialda o'qiydigan o'quvchini ikkinchi filial xodimi ham ko'radi (`scope_students`) va o'z guruhi to'lovini o'z kassasiga oladi; to'lov sahifasida «Kassa: …». Kassa, To'lovlar, hisobotlar, rahbariyat raqamlari va chek — to'lov qaysi kassaga tushgan bo'yicha (`scope_payments`). Qarz ham filial bo'yicha: qarzdorlar ro'yxati, bosh sahifa va «Qarzdorlar» hisobotida xodim faqat o'z filiali guruhi qarzini ko'radi (`summaries_for`), rahbariyat raqamlarida qarz guruh filialiga bo'linadi — ikki filialda o'qiydigan o'quvchi qarzi ikki marta sanalmaydi.
- **Atamalar:** panelda markaz va bog'cha uchun «Sinflar» o'rniga «Guruhlar», «Maktabdan chiqqan» o'rniga «Markazdan chiqqan», «Bugun maktabda» → «Bugun markazda» va h.k. (`panel/terms.py`: shablonda `{{ term.Sinflar }}`, formalar va xabarlar — `localize`). Ish maydonida maktab bo'lsa — eski atamalar.

## Brauzer bildirishnomalari: e'lonlar va bosqich tugashi eslatmasi (2026-12-12, deploy qilindi 22:45, prod `54c8e46`; VAPID kalit `.env` da, cron 04:00 UTC)
- Yangi `push` ilovasi (Web Push, `pywebpush`): `Subscription` (qurilma obunasi), `StageReminder` (yuborilgan eslatma). Kalitlar `.env` da (`VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`; `manage.py vapid_keys`), yo'q bo'lsa hammasi jim o'tadi.
- Ustoz sahifasi va panel bosh sahifasida «🔔 Bildirishnomalarni yoqing» kartasi: bosilsa ruxsat so'raladi, obuna saqlanadi va sinov xabari keladi; yoqilgan qurilmada karta ko'rinmaydi, «×» — 3 kunga yashiradi. iPhone'da brauzerda ochilgan bo'lsa «Bosh ekranga qo'shish» ko'rsatmasi. Service worker xabarni ko'rsatadi, bosilsa sahifani ochadi.
- E'lon chiqqanda — qabul qiluvchilarning (`recipients_of`) bildirishnoma yoqilgan qurilmalariga darhol.
- Markaz: bosqich tugashiga 14, 10, 5, 3 kun qolganda va tugash kuni (`send_stage_reminders`, har kuni 09:00): guruh ustoziga va shu filialdagi `groups.change` ruxsatli rahbarga (maktab egasi va superuser olmaydi), har odamga kuniga bitta xabar; rahbarga Telegram'da ham. Takrorlanmaydi.
- Panel → Ustozlar: 🔔 belgisi va «Bildirishnoma: yoqqanlar / yoqmaganlar» filtri.
- `deploy_erp.sh`: `requirements.txt` o'zgarsa `pip install` qiladi.

## Ustoz ilovasi: pastki menyuda 5-tugma sig'madi (2026-12-12, deploy qilindi 20:20, prod `b37a032`)
- «Imtihon» qo'shilgach ustoz pastki menyusida 5 tugma bo'ldi; jadvaldagi holat `.pill` (min-width 76px) menyu belgilariga ham tegib, har tugma 88px bo'lib, 5-tugma telefon ekranidan chiqib qolgan edi (390px da). `templates/teacher/schedule.html`: `.tabbar .pill { min-width:0 }`. Imtihon formasida «Savollar soni» namunasi qisqartirildi.
- Ustozlar uchun ovozli qo'llanma video (65 s: 6 qadam + ota-ona ko'rinishi, Spetion logotipi, namuna ma'lumot bilan): `datalar/videolar/imtihon-natijalari-ustozlar.mp4` (repoda emas).

## Maktab imtihonlari: qog'ozdagi natijani ustoz kiritadi (2026-12-12, deploy qilindi 20:00, prod `32219c9`)
- Yangi `exams` ilovasi (migratsiyalar `exams/0001`, `panel/0013`). Imtihon kuni — tashkilot bo'yicha, 12.12.2026 dan har 14 kunda shanba o'zi ochiladi (`ExamDay`, faqat maktab). Ustoz ilovasida «Imtihon» tugmasi (ochiq kun bo'lsa): o'zi dars beradigan har sinf va fan — savollar soni, har o'quvchi nechta topgani, «Kelmadi». Muddat — dushanba 17:00; muddatdan keyin va tasdiqlangach o'zgartirib bo'lmaydi. Imtihon bo'lmagan fanni ustoz o'chiradi.
- Panel → «Imtihon natijalari» (ruxsat `exams.view`, `exams.approve` — Maktab egasi, Direktor, Zam): sinf × fan jadvali (kiritilgan/jami, kelmagan, o'rtacha %, kim kiritdi), sinfda kiritilmagan fanlar, varaq bo'yicha o'quvchilar, Excel (har sinf alohida varaq), tasdiqlash / bekor qilish, ustozlar muddatini o'zgartirish, «Bu kun imtihon bo'lmadi», boshqa kunni qo'shish.
- Ota-ona: tasdiqlangandan keyin «Baholar»da oxirgi imtihon (fan: 24/30, foiz, jami) va «Imtihonlar dinamikasi» grafigi (exam platformasi natijalari bilan birga; sinf o'rtachasi). Jurnalga (Grade) yozilmaydi. Testlar `exams/tests.py`.

## Bog'cha: yangi 12 kunlik menyu, hafta kunlariga bog'langan (2026-12-11, deploy qilindi 20:30, prod `c8c9630`)
- `MealPlan.weekly` (meals 0005): sikl kuni hafta kunidan hisoblanadi — 1-hafta Du=1 … Sha=6, 2-hafta Du=7 … Sha=12, keyin takror. Bayram kuni o'sha kun menyusi tushib qoladi, keyingi kunlar surilmaydi. «Bugun sikldagi N-kun» bu rejimda qaysi hafta ekanini belgilaydi; hafta kunlari o'zgarsa hisob haftadan qoladi. Panel → Taomnoma → Sozlamalar: «Hafta kunlariga bog'langan» (yoqilsa «Har oy 1-kundan» o'chadi). Testlar `meals/tests.py`.
- Bog'cha menyusi (founder): 12 kun, 4 ovqat (zakuska soat 11:00), 1-kun — 14.12 dushanba; afishalar (matn rasmda). Prodga yuklandi 20:31 (`datalar/bog'cha/yangi menu/yukla.py`, zaxira `erp-before-bogcha-menu12-20261211-1531.sql.gz`): 12 kun, 12 afisha; 12.12 shanba — 12-kun, 14.12 — 1-kun.

## Tibbiyot: parolsiz ota-onalarga boshlang'ich parol (2026-12-11, ma'lumot; kod o'zgarmadi)
- Tibbiyotda 92 ota-ona hisobi parolsiz edi (eski tizimdan ko'chirilgan). Telegram botga ulanmagan 51 tasiga `initial_password` (telefonning oxirgi 4 raqami, birinchi kirishda almashtirish), har biri audit jurnalida. Telegram orqali kiradigan 41 tasiga tegilmadi: parol berilsa, `must_change_password` ularni mini-ilovada parol almashtirish sahifasiga majburan yuboradi. Zaxira `erp-before-med-parent-pw-20261210-2050.sql.gz`.

## Markaz: bosqich sanalari va «Kursni bitirgan» holati (2026-12-10, deploy qilindi 22:46, prod `cc098b4`)
- Bosqich sanalari edutizim'dan (`org.markaz_import.set_stage_dates`, prodga 22:33 yozildi — kod deploysiz): 63 Markaz guruhiga `stage_started_on`/`stage_months`. Edutizim'da yili xato (7 oydan uzun) — tugash sanasi saqlanib, darajaning muddati olinadi; hisobotda «check». Sana kiritilgan guruhga tegilmaydi.
- «Kursni bitirgan»: `Student.left_reason` (accounts 0011). Bosqichni yakunlashda «Kurs tugadi» + «o'tdi» belgilangan, boshqa guruhi yo'q o'quvchi «Chiqqanlar»ga «bitirgan» belgisi bilan o'tadi (tashlab ketgan — oddiy chiqqan). Panel → O'quvchilar → «Kursni bitirganlar» filtri (faqat markaz filiali bor xodimga), ro'yxatda «bitirgan DD.MM.YYYY», kartada «Kursni bitirgan». Qaytarilsa belgi tozalanadi. Testlar: `academics/test_stages.py`, `org/test_edutizim_import.py`.

## Terminali yo'q filialda «Hali kelmagan» ko'rsatilmaydi (2026-12-10, deploy qilindi 21:47, prod `9a95b88`)
- O'quv markaz va bog'chada yuz terminali yo'q — ota-ona sahifasida qizil «Hali maktabga kelmagan», Telegram «/bugun»da «❌ hali kelmagan» chiqardi. Endi holat faqat filialda faol terminal (`access.Device`) bo'lsa ko'rsatiladi (`accounts.child_data.has_terminal`); botda «kelish-ketish qayd etilmaydi (terminal yo'q)»; «Davomat» bo'limidagi «Maktabga kelish va ketish» ham yashirinadi. Terminal panelda shu filialga qo'shilsa — o'zi qaytadi. Testlar: `accounts/test_child_app.py`, `tgbot/tests.py`.

## Markaz filiali: edutizim'dan import (2026-12-10, prodga yozildi 20:08–20:18, kod deploy qilindi 21:05)
- `org/markaz_import.py`: `parse_edutizim` (edutizim API eksporti: guruh, ustoz, kunlar 1=Yak…7=Sha, vaqt, xona, kurs; faol + muzlatilgan o'quvchilar; guruhsizlar alohida), `match_groups` (guruh nomi boshqa — o'quvchilari bo'yicha moslanadi), `pair_similar` (familiya va ism alohida o'xshash, birinchi harf bir xil: Hashimova/Xoshimova bir odam, opa-singil emas).
- Qoidalar: guruh nomi «edutizim nomi (ustoz ismi)»; o'quvchi ismi bizdagi yozilishda qoladi; asosiy guruhi o'zgarmaydi; telefonlar faqat qo'shiladi; dekabrda kelganlar — o'sha kundan; Biologiya, Kimyo, Tarix — yangi kurs (bitta bosqich, 295 000); eski balans o'tkazilmaydi.
- Prodda sinov (bekor qilingan): 27 guruh moslandi, 36 yangi, 369 o'quvchi moslandi (35 tasi ism o'xshashligi bo'yicha), 352 yangi, 29 qaytariladi, 43 chiqqanlarga. Hisobot: `datalar/o'quv markaz/markaz-edutizim-2026-12-10/` (shaxsiy ma'lumot, repoda emas).
- Prodga yozildi (founder ruxsati, modul /tmp orqali): natija sinov bilan bir xil. Markaz: 64 guruh (63 tasida ustoz), 189 dars, 687 faol o'quvchi, dekabr 776 hisob — 224 576 000 so'm. Bo'sh qolgan eski «Guruh T 17-19» (tarixi bor) — rahbar arxivlaydi. Zaxira: `/var/backups/erp/erp-before-markaz-edutizim-20261210-1508.sql.gz`.
- Xato tuzatildi (20:34): yangi o'quvchining ikkinchi fani `roster.enroll` orqali bugungi sana (10.12) bilan yozilgan — dekabr hisobi bo'lingan. Endi edutizim'dagi kelgan sana (kamida 01.12). Prodda 53 ta qo'shimcha guruh sanasi to'g'rilandi, dekabr 224 576 000 → 228 497 000 so'm (+3 921 000). Zaxira `erp-before-markaz-enrfix-20261210-1534.sql.gz`. Markazda chegirma yo'q (edutizim'da ham).
- `add_waiting` (21:26): edutizim'dagi 77 «yangi» o'quvchidan 76 tasi tizimda bor (guruhida — bu ro'yxat «yaqinda kelganlar», guruhsizlar emas); 1 ta guruhsiz «Kutayotganlar»ga qo'shildi (ro'yxatda jami 2). Zaxira `erp-before-markaz-waiting-20261210-1626.sql.gz`. Test `org/test_edutizim_import.py`.

## Ustoz sahifasi: maktabda dars soatlari raqamlangan (2026-12-10, deploy qilindi 21:05, prod `a2511a0`)
- Maktab ustozi «Bugun» va «Hafta»da kunni dars soatlari bo'yicha ko'radi: 1, 2, 3 … raqamli qatorlar, darsi yo'q soat — «Bo'sh» (hozirgi bo'sh soat belgilanadi), katta tanaffus alohida qator. «Sinflar jadvali»da ham raqam va oradagi bo'sh soat («Dars yo'q»), oxirgi darsdan keyingilar ko'rsatilmaydi.
- Soatlar har maktabning o'z jadvalidan olinadi (`journal.teacher_data.period_grids`: barcha sinflar darslari, har soat uchun eng ko'p uchraydigan vaqt) — maktablarda 8 va 9 soat, vaqtlari har xil. O'quv markaz va bog'chada o'zgarish yo'q. Test `journal/test_teacher_orgs.py`.

## To'lov oyi, davomat jurnali, 58 mm chek, kutish ro'yxati (2026-12-10, deploy qilindi 21:05, prod `a2511a0`)
- To'lov formasida «Qaysi oy uchun» (standart — joriy oy; joriy oydan iyungacha + qarzi qolgan oldingi oylar). `Payment.for_month` (migratsiya `billing/0009`); to'lov avval tanlangan oyni yopadi (`allocate`, `account` va `summaries` bir xil hisoblaydi). Oy chekda, o'quvchi kartasida, ota-ona ilovasida va to'lovlar ro'yxatida.
- Panel → «Davomat jurnali» (`/panel/davomat-jurnali/`, ruxsat `monitoring.view`): sinf/guruh + oy, kun xulosasi, fan filtri, jami va %, Excel. Test `panel/test_attendance_journal.py`.
- Chek: o'quv markazda standart «Termal 58 mm» (tanlov alohida eslab qolinadi), 58/80 mm tik chekda QR (34–40 mm), yonboshiga 80 mm chekda QR 17 → 25 mm. Test `billing/test_pay_month.py`.
- O'quv markaz «Kutayotganlar» (`/panel/kutayotganlar/`): guruhsiz o'quvchilar, belgilab guruhga joylash (boshlanish sanasi). Guruhdan chiqarilgan (ustoz ro'yxati yoki kartadan guruhni olib tashlash) endi chiqqanlarga emas, shu ro'yxatga tushadi; chiqarilgan oy to'liq, keyingi oylar joylanguncha yozilmaydi (`billing.Waiting`, migratsiya `billing/0010`). Kartada «Markazdan chiqarish» / «Bog'chadan chiqarish» nomi; chiqqanni qaytarishda sinf/guruh tanlanadi. Test `academics/test_waiting.py`.

## O'quvchi rasmi o'chirilganda yuzi terminallardan ham olinadi (2026-12-10, deploy qilindi 21:05, prod `a2511a0`)
- Xato: o'quvchi kartasidagi «Rasmni o'chirish» faqat panelda o'chirardi, yuz terminallarda qolardi (ustoz/xodimda 08.12 da tuzatilgan edi). Endi `FaceRemoval` navbatiga qo'yiladi. Test `panel/test_people_delete.py`.
- Topilgan holat: Asosiyda bir o'quvchining noto'g'ri biriktirilgan Telegram rasmi 04.12 da paneldan o'chirilgan, lekin terminallarda qolgan — har kuni ~16:00 da kirish terminali oldidagi boshqa bola uning nomiga yozilgan (ertalab bitta ham skan yo'q). 09.12 kechasi bu Face ID 4 terminaldan olib tashlashga navbatga qo'yildi (zaxira `erp-before-face9288-removal-20261209-2032`); terminallar o'sha payt offline edi, navbat ulanganda bajaradi.

## Ustoz va xodimni o'chirish (2026-12-08, deploy qilindi 12:03, prod `909a16f`)
- Ustoz: nofaol qilingach «Butunlay o'chirish» tugmasi chiqadi. Xodim: «Xodimni o'chirish». Oylik, dars, baho, to'lov tarixi yoki farzandi bor odam o'chmaydi — nofaol saqlanadi.
- O'chirilgan, nofaol qilingan, rasmi o'chirilgan yoki filialdan olingan ustoz/xodimning yuzi terminallardan ham olinadi (`FaceRemoval` navbati, terminal o'chiq bo'lsa qayta uriniladi); qayta faol qilinsa, yuzi o'zi qaytadi. Chiqib ketgan o'quvchilarga hozircha tegilmaydi.
- O'chirilgan xodimning skan qilingan Face ID raqami yangi odamga berilmaydi. Avval o'chirilgan xodim qayta qo'shilsa, hisobi yana faol bo'ladi.
- Migratsiya `access/0010_face_removal`. Testlar `panel/test_people_delete.py`.

## Tibbiyot terminallari serverga ulandi (2026-12-08, kod o'zgarmadi)
- 4 ta DS-K1T343EFWX gateway'da (ISUP 5.0): rasm panelda yuklansa, terminalga o'zi boradi. Davomat yuborish sozlamasi o'zgarmadi. Zaxira `erp-before-tibbiyot-gateway-20261208-0552`.

## Bog'cha: «Menyu» bo'limi (2026-12-08, deploy qilindi 08:33, prod `bab4863`; menyu yuklandi)
- Ota-ona ilovasida «Davomat» o'rniga «Menyu»: kunlar afisha ko'rinishida, bugungi kun birinchi, qolganlari tepaga suriladi. Bosh sahifada «Bugungi menyu».
- Bog'chada «Davomat» va «Hali maktabga kelmagan» yozuvi yo'q; «Mashg'ulot» jadval kiritilganda o'zi chiqadi.
- Taomnoma: kun rasmini yuklash (kun sahifasida), sozlamada «Har oy 1-kundan boshlansin». Maktablar taomnomasi o'zgarmadi.
- Tuzatish: vazifasi yo'q o'quvchida «Barcha vazifalar» tugmasi yashirinmasdi.
- Bir martalik ko'rsatish: `MealPlan.extra_date/extra_day` — shu sanada (bayram bo'lsa ham) tanlangan kun menyusi chiqadi, sanoq o'zgarmaydi (8-dekabr: 7-kun, founder ko'rishi uchun).
- Migratsiyalar `meals/0003_menu_day_monthly`, `0004_meal_plan_extra_date`.

## Dam olish kuni: katta sarlavha (2026-12-08, deploy qilindi 00:07, prod `3bcef34`)
- Tabrik sarlavhasi «Bugun dam olish kuni» o'rniga «Bugun — energiya to‘plash kuni!»; har kun uchun «Katta sarlavha» maydonida o'zgartiriladi. Migratsiya `org/0012_holiday_title`.

## Dam olish kuni tabrigi: boyitilgan matn va tahrirlash (2026-12-07, deploy qilindi 23:53, prod `094a8e7`)
- «Tabrik matni» katta maydon: qalin, yotiq, tagiga chizilgan, ro'yxat, emoji, 2000 belgigacha (avval 200). Server xavfsiz teglardan boshqasini olib tashlaydi (`org/richtext.py`).
- Belgilangan kunni **tahrirlash** (qalamcha): o'chirib qayta yozish shart emas; bir xil yozuvli maktablar birga o'zgaradi. Migratsiya `org/0011_holiday_richtext`.

## Tuzatish: «kelmagan»lar soni xato edi (2026-12-07, deploy qilindi 23:25, prod `9bd30e0`)
- «Kelmagan» filtri, bosh sahifadagi kelgan/kelmaganlar va filiallar jadvali faqat **kirish** terminali skanini sanardi: ertalab skan qilmay kirib, faqat chiqishda skan qilgan o'quvchi «kelmagan» bo'lib qolardi (Tibbiyotda 46 ko'rinardi, aslida 9). Endi istalgan terminaldagi skan — kelgan (`access/services.scans_on`). Migratsiya yo'q.

## Dam olish kunlari (2026-12-07, deploy qilindi 22:42, prod `1574306`; 8-dekabr ikkala maktabga belgilandi)
- Panel «Sozlamalar → Dam olish kunlari» (Dars jadvali sahifasida ham tugma): tashkilot, sana (yoki davr), nomi, tabrik matni.
- Shu kuni ustoz va ota-ona sahifasida «Bugun dam olish kuni · Yaxshi dam oling, sizni buyuk ishlar kutmoqda!», bir kun oldin — «Ertaga dam olish kuni». Faqat belgilangan tashkilotda (markaz odatdagidek).
- Darslar ko'rinmaydi, o'quvchi «kelmagan» emas (ota-ona, panel, Telegram «Bugun»), davomat nazorati so'ramaydi, taomnoma sikli to'xtaydi, vazifa muddati keyingi dars kuniga. Oylik to'lovga ta'sir qilmaydi.
- Migratsiya `org/0010_holiday` (yangi jadval). Testlar `org/test_holidays.py`.

## O'quv markaz: bosqichni yakunlash (2026-12-07, deploy qilindi 22:28, prod `2d1f7a6`)
- Ustoz ilovasi («Guruhlarim» → «Yakunlash»): tugashiga 2 hafta qolganda har o'quvchiga «o'tdi / qayta o'qiydi / ketdi» + ball, «Rahbarga yuborish».
- Panel «Sinflar → Bosqichlar»: guruhlar muddati (boshlangan sana + necha oy, hammasi bir sahifada kiritiladi), holati; bosh sahifada eslatma.
- Rahbar tasdiqlaydi (`groups.change` + `students.move`): guruh keyingi bosqichga / shu bosqichda davom (Junior, Matematika) / kurs tugadi; qayta o'qiydiganlar shu bosqichdagi boshqa yoki yangi guruhga; ketganlar chiqadi. Ustozga qaytarish mumkin.
- Narx keyingi oyning 1-sanasidan: joriy oy hisobi o'zgarmaydi (`billing.services.group_price(month=…)`), chegirma saqlanadi.
- Migratsiya `academics/0014_stage_finish` (yangi ustun va jadvallar; mavjud ma'lumot o'zgarmaydi). Testlar `academics/test_stages.py`.

## Tuzatish: panel sahifalari pastida ortiqcha matn (2026-12-07, deploy qilindi 22:02, prod `8e16595`)
- `_back.html` dagi ko'p qatorli `{# #}` izoh sahifada matn bo'lib chiqardi — `{% comment %}` ga o'tkazildi; barcha shablonlar uchun test qo'shildi (`panel/test_templates.py`).

## «Ortga» tugmasi (2026-12-07, deploy qilindi 21:13, prod `733d749`)
- Panelda sarlavha yonida **«Ortga»**: oldingi sahifaga filtrlari, sahifa raqami va surilgan joyi bilan qaytaradi (masalan, rasmsizlar → 4-B → o'quvchi → rasm qo'shish → Ortga). Sarlavhadagi «O'quvchilar /» havolasi ham filtrlangan ro'yxatga olib boradi. `templates/panel/_back.html`, migratsiya yo'q.

## Founder sahifasi: summalar to'liq (2026-12-07, deploy qilindi 20:25, prod `81fd4b3`)
- «Raqamlar» sahifasida telefonda ham summalar yaxlitlanmaydi («20.9 mln» emas, «20 900 000»). Telefonda ko'rsatkichlar bir ustunda, filiallar jadvali karta ko'rinishida. Migratsiya yo'q.

## Paneldan terminallarga rasm yuborish (2026-12-07, deploy qilindi 20:25, prod `81fd4b3`)
- «Qurilmalar»da **«Terminallarga yuborish»** kartasi: nechta odamning rasmi yetmagan, «Hammasini yuborish» va «Tanlab yuborish». «Yuz rasmlari»da belgilash kataklari, «Terminalga yuborish kerak» filtri; terminal tanimayotgan odamni ham belgilab qayta yuborsa bo'ladi.
- Rasm yuklanganda gateway'dagi terminallarga **o'zi yuboriladi**. Navbat bazada (`FaceTask`, `access/face_queue.py`): internet uzilsa 24 soat qayta uriniladi, terminal rasmni rad etsa 3 urinishdan keyin xato ko'rinadi. Navbat holati sahifada o'zi yangilanadi.
- Gateway orqali terminaldan **hech kim o'chirilmaydi** (chiqib ketganlarni olib tashlash — keyin, alohida rozilik bilan).
- Migratsiya `access.0009`. `.env` da `HIKGW_PASS`, cron'da `face_queue`, bir marta `gateway_link --commit` (tartib: `deploy/hikgw/README.md`). `HIKGW_PASS` bo'lmasa hammasi avvalgidek.

## Asosiy maktab terminallari gateway'ga ulandi (2026-12-07)
- 4 terminal (13–16) ISUP orqali my.spetion.uz dagi Hik DeviceGateway'ga yo'naltirildi (avval eduschool). Server ularni masofadan ko'radi. Sayt kodi va bazasi o'zgarmagan, deploy yo'q.
- `access/gateway.py`: yuz yozish/almashtirish va o'chirish gateway formatida (testlar bilan; deploy qilinmagan). Kutilgan rasmlar 4 terminalga gateway orqali yuborildi.
- Masofadan rasm yuborish sinaldi (chiqish 2, 1 kishi): ishladi. Server firewall'ida 7091/tcp faqat maktab IP'siga ochildi.

## Tuzatish: ustoz sahifasi bo'sh ochilardi (2026-12-07)
- `44aaefe` (06.12 00:20 deploy) da `journal/teacher_data.py` dagi izoh darsning `start`/`end` maydonlarini yutib yuborgan: skript `mins(undefined)` da yiqilib, darsi bor har bir ustozda sahifa bo'sh qolgan (pastki menyudan boshqa hech narsa). Maydonlar qaytarildi; test — har bir darsda vaqt bo'lishi shart. Migratsiya yo'q.

## Bog'cha «2-guruh (3 yoshli)» to'ldirildi (2026-12-06, prod ma'lumot)
- **Guruh raqamlari tuzatildi:** qo'lyozma ro'yxatda 3 yoshlilar — 3-guruh; Excel'da 2 va 3 almashgan edi. Endi «3-guruh (3 yoshli)» va «2-guruh (1.5 yoshli)» (audit jurnalida «Guruhni o'zgartirdi»).
- Founder'ning to'liq ro'yxati bo'yicha: 12 bolaning bosh harf bilan yozilgan ismi to'liq qilindi, 20 bolaga ota-ona telefoni biriktirildi (login — telefon, birinchi parol — oxirgi 4 raqam), ro'yxatda bor, tizimda yo'q 1 bola qo'shildi (01.12 dan, dekabr to'liq). Ikki guruhda takror yozilgan 1 bola (to'lov/davomatsiz) o'chirildi — 1-guruhdagi yozuvi qoldi. Har bir o'zgarish audit jurnalida. Kod o'zgarmadi; zaxira olingan. Batafsil — `datalar/bog'cha/` (repoda yo'q).

## Bog'cha xodimlari oyligi kiritildi (2026-12-06, prod ma'lumot)
- Founder Excel'i («Xodimlar» varag'i) bo'yicha bog'chaning 23 xodimiga qat'iy oylik, 2026-yil noyabrdan kuchga kiradi. Har biri audit jurnalida «Oylik belgiladi». Kod o'zgarmadi; prod zaxirasi olingan. Ro'yxat — `datalar/bog'cha/oylik-2026-12-06.md` (repoda yo'q).
- Excel'dagi, tizimda yo'q 4 xodim qo'shildi (telefon — login, birinchi parol — oxirgi 4 raqam, almashtirish majburiy) va oyliklari belgilandi; 6 yoshli guruh yordamchisi o'z guruhiga biriktirildi. Bog'chada jami 27 xodimga oylik.
- **Xato tuzatildi:** bog'cha importida yangi xodim asosiy filialga (Asosiy maktab) ham biriktirilib qolardi — bog'chaning 22 xodimi maktab ro'yxatlarida chiqardi. Import endi yangi hisobni faqat bog'cha filialiga biriktiradi (test qo'shildi); prod'da 22 kishidan maktab filiali olib tashlandi (maktabda darsi yo'q edi; har biri audit jurnalida). Zaxira olingan.

## Kassa sahifasi (2026-12-06, founder so'rovi — eduschool «Moliya → Kassa» ko'rinishi)
- «To'lovlar» → **Kassa** (`/panel/tolovlar/kassa/`, Xarajatlar sahifasidan ham): kirim (o'quvchi to'lovlari) va chiqim (xarajatlar, oyliklar) bitta ro'yxatda, yangisi tepada.
- Tepada to'lov turlari plitkalari: naqd, to'lov tizimi, plastik karta, bank — kirim, chiqim va qoldiq; plitka bosilsa shu tur bo'yicha filtr.
- Filtrlar: bugun / kecha / shu hafta / shu oy yoki ixtiyoriy sana oralig'i, kirim yoki chiqim, to'lov turi, xodim (kim qabul qilgan / yozgan), filial, o'quvchi yoki izoh bo'yicha qidiruv. Jami kirim ↓, chiqim ↑, qoldiq va soni.
- Har qatorda: sana va soat, kim (o'quvchi sahifasiga havola), tranzaksiya (o'quvchi to'lovi yoki xarajat kategoriyasi), summa, to'lov turi, qabul qilgan xodim, izoh, chek. Bekor qilingan to'lov chizilgan holda turadi, summaga qo'shilmaydi.
- Chiqim faqat xarajatlarni ko'rish ruxsati borlarga ko'rinadi; filial xodimi o'z filialini ko'radi. Excel — hisobot ruxsati bilan (jurnalga yoziladi). Yangi ma'lumot yozilmaydi, bazaga o'zgarish yo'q.

## Hik DeviceGateway my.spetion.uz da (sinov, 2026-12-06)
- Serverda `/opt/hikgw` papkasida alohida `hikgw` xizmati (Hikvision o'rnatish skriptisiz — tizim kutubxonalari, sysctl va firewall'ga tegmaydi; CPU/RAM chegarasi bilan). Tashqariga faqat ISUP porti 7661; web panel faqat SSH tunnel orqali.
- Gateway'da Asosiy maktabning 4 terminali uchun ISUP yozuvlari tayyor. `deploy/hikgw/point_terminals.py` — maktabda bir marta terminalni serverga yo'naltiradi; `deploy/hikgw/gateway_sync.py` — keyin rasmlarni istalgan joydan gateway orqali yuboradi. ERP kodi o'zgarmadi, deploy qilinmadi.

## To'lov turi, kunlik tushum, xonalar, joylashtirish hisobi, kurs o'rinlari (2026-12-06)
- **To'lov turini tuzatish:** o'quvchi sahifasi → «To'lovlar tarixi»da usulni (naqd / to'lov tizimi / karta / bank) tanlab saqlash. To'lov qabul qiluvchi — faqat qabul qilingan kuni; to'lovni bekor qila oladigan rahbar — har doim. Summa va sana o'zgarmaydi, jurnalga «To'lov turini o'zgartirdi», chekda yangi turi.
- **Kunlar bo'yicha tushum:** «To'lovlar» sahifasida oy kunlari jadvali (har kun: naqd, to'lov tizimi, karta, bank, jami, to'lovlar soni; oyni oldinga/orqaga). Filial rahbari o'z filialini ko'radi; kun bosilsa — o'sha kunning kassa hisoboti.
- **Xonalar:** «Dars jadvali → Xonalar» — har filial xonalari (raqam yoki nom), qo'shish, nomini o'zgartirish (guruh va darslarda ham yangilanadi), olib tashlash (ishlatilgani — faqat yashiriladi). Guruh va dars formasida ro'yxatdan tanlanadi; dars formasida band xona — xato. Markaz guruhining xonasi hamma kunlarga; alohida kunga qo'yilgan boshqa xona guruh xonasi o'zgarganda saqlanadi. «8» ekranda «8-xona», nom o'zicha; ustoz ilovasida ham xona ko'rinadi. Migratsiya: mavjud «8-xona» → ro'yxatda «8».
- **Markaz: daraja aniqlanguncha qo'yilgan guruh uchun hisob yo'q** — shu oyda qo'shilib shu oyda chiqarilgan va bu guruhda birorta darsga kelmagan (davomatda «keldi/kechikdi» yo'q) qo'shimcha guruh hisobi bekor («Joylashtirish: bu guruhda o'qimadi»). Asosiy guruhi yo'q markaz o'quvchisiga asosiy hisob yozilmaydi; birinchi tanlangan guruh asosiy bo'ladi. Asosiy guruh almashtirilsa joriy oy yangi guruh (bosqich) narxida. O'qigan guruhi qarzi saqlanadi.
- Prod (06.12): deploy `6085e4b`; markaz hisoblari qayta hisoblandi — faqat Ismatullayev Xusanboy (2 ortiqcha hisob bekor, qarz 798 000 → 266 000). Chiqib ketganlarning chiqqan oyi to'liq qoladi (guruhsiz qoidasi ularga tegmaydi).
- **Kurs o'rinlari:** bosh sahifa va founder sahifasida «o'quvchilar» (odam) yonida «kurs o'rinlari» (asosiy + qo'shimcha guruhlar). Qo'shimcha guruh hisobi (kutilayotgan tushum, chegirma taqsimoti) o'sha guruh filialiga yoziladi.

## O'quv markaz: dars jadvali vaqt bo'yicha (2026-12-06)
- Panel «Dars jadvali» markaz ish maydonida qatorlarni maktab «dars soati» (1-soat 08:30–09:15) bo'yicha emas, guruh darsining boshlanish vaqti bo'yicha ko'rsatadi; «sinf» o'rniga «guruh». Guruh darslari guruh jadvalidan tuziladi — sahifada guruh sahifasiga havola, «+ dars» katagi yo'q.
- Ustoz bo'yicha tanlanganda faqat tanlangan ish maydonidagi darslar chiqadi: maktabda ham dars beradigan ustozning 45 daqiqalik maktab darslari markaz jadvalida endi ko'rinmaydi.
- Ustoz va ota-ona ilovasida markaz darsiga «1-dars» yozilmaydi (vaqt ko'rsatiladi); farzand jadvali vaqt bo'yicha tartiblanadi.
- Ma'lum: `journal.test_teacher_orgs.test_meals_for_org_with_menu` yakshanba kuni yiqiladi (sanaga bog'liq, avvaldan bor).

## O'quv markaz: rahbarlar Excel'i bo'yicha yangilash — IELTS zone, Qo'g'ay, Junior (2026-12-05, prod)
- `org/markaz_import.py`: namuna fayllari («Ustozlar/Guruhlar/O'quvchilar», yashirin ID) va Junior'ning o'z formati (varaq — bosqich, «Nigora 8-10 M» sarlavhalari). Ma'lumot o'chirib qayta kiritilmadi — mavjudi moslandi (to'lovlar, cheklar, ota-ona hisoblari, Telegram, tarix saqlandi).
- Moslash: ID faqat ism mos kelsa (IELTS zone faylida 31 qator eski qator ustiga yozilgan edi), keyin ota-ona telefoni + ism o'xshashligi (x/h, q/k, yo/o … farqlari), keyin aniq ism. Junior guruhlari — ustoz + vaqt + kunlar bo'yicha; nomlari «Junior 1 8-10 M (Nigora)», matematika — alohida kurs.
- Namuna tarqatilgandan keyingi (03.12 19:00) ustoz/rahbar amallari faoliyat jurnalidan o'qildi va kuchda qoldi: chiqargan guruhiga qaytarilmadi, qo'shgani saqlandi; ustoz qayta qo'shgan 3 ta takror yozuv yopildi.
- Natija: 789 o'quvchi moslandi, 50 yangi, 90 ta faylda yo'q — «Chiqqanlar»ga (dekabr hisobi bekor; to'lovlilarga tegilmadi), 23 ta fayldagi guruhiga qaytarildi, 83 tasining guruhi o'zgardi; 8 yangi guruh, 5 ta bo'sh guruh o'chirildi; 249 avtomatik dars (jadval). Markaz filialiga tegilmadi (fayli kelmagan) — u yerdagi guruhlar saqlandi.
- Narx bosqichdan (guruhning o'z narxi bo'shatildi), 9 chegirma (100% ×8, 30% ×1); 1% (3 ta) yozilmadi. Qo'g'ay vaqtlari guruh nomidan (2 soat); «Ona tili» ×2 va «Logistika» — jadvalsiz.
- Ustozlarning «O'quvchilar» bo'limi yopildi (`TEACHER_ROSTER_UNTIL=2026-12-04` prod `.env`da) — ro'yxatni endi faqat rahbar o'zgartiradi.
- Zaxira: `/var/backups/erp/erp-before-markaz-import-20261205.sql.gz`. Rahbarlar uchun hisobot: `datalar/o'quv markaz/Markaz_import_natija_2026-12-05.xlsx` (shaxsiy ma'lumot, repoda emas).

## Chek: to'lov haqiqiyligini tekshirish QR kodi (2026-12-05)
- Termal chekning o'ng qismida (lentada — pastda) guruh nomi tagida, shior tepasida QR kod va «To'lovni tekshirish» yozuvi. Bekor qilingan chekda QR o'rnida «BEKOR QILINGAN».
- QR → `/c/<raqam>-<imzo>/` (imzo — SECRET_KEY bilan HMAC, 12 belgi; raqamni o'zgartirib boshqa chekni ochib bo'lmaydi). Sahifa kirishsiz ochiladi, qidiruvga yopiq (noindex): «Haqiqiy to'lov cheki» yoki «Bu chek bekor qilingan», chek raqami, sana, o'quvchi (familiya + ism bosh harfi), summa, to'lov turi, tashkilot va filial.
- QR SVG — reportlab ichidagi kodlovchi bilan (yangi kutubxona yo'q), 17 mm; markaz chekida o'qituvchilar ro'yxati bilan ham 66 mm ga sig'adi.

## Chek: hamma tashkilot va filialda namunadagi termal ko'rinish (2026-12-05)
- Bog'cha kassasida chek eski (A4) ko'rinishda va termal printerda uzun bo'sh qog'oz bilan chiqdi. Sabab: printer tanlovi har brauzerda saqlanadi, standart «A4» edi va sahifa ochilishi bilan o'zi saqlab qo'yilardi — yangi kassa kompyuterlarida namunadagi chek chiqmasdi.
- Endi xodim uchun standart — «Termal 80 mm» (namunadagidek yonboshiga), ota-ona uchun — A4. Tanlov faqat tugma bosilganda saqlanadi (yangi kalit `receiptPaper2`, eski «a4» yozuvlari hisobga olinmaydi).
- Bog'cha va markaz chekida «Sinf» o'rniga «Guruh». «Chek tuzatilgan» sahifasi termal rejimda bo'sh chiqmaydi.

## Tashqi kuzatuv: ikki server bir-birini tekshiradi (2026-12-03, prod)
- `deploy/droplet/uptime_watch.py` (cron har daqiqa, root): eski server (164.90.162.22) → my.spetion.uz; yangi server → spetion.uz, exam.spetion.uz.
- Ketma-ket 2 tekshiruvda javob yo'q / kutilmagan HTTP kod / 5 soniyadan sekin → Telegram «🔴 … ishlamayapti» (healthcheck bilan bir xil chat), uzoq davom etsa — soatda eslatma, tiklanganda «✅ … N daqiqa ishlamadi».
- Natijalar ERP ga (`POST /ops/uptime/`, `X-Uptime-Token` = `.env` dagi `UPTIME_TOKEN`); ERP ishlamasa hodisalar navbatda qoladi va keyin yuboriladi.
- «Tizim holati» → «Tashqi kuzatuv»: har sayt holati, javob vaqti, 30 kunlik ishlash foizi, uzilishlar soni va oxirgi 10 uzilish; kuzatuvchi 10 daqiqadan ko'p jim bo'lsa — qizil.
- Serverlarda: `/usr/local/bin/spetion-uptime-watch`, `/etc/spetion-uptime.json` (600), `/etc/cron.d/spetion-uptime`, holat va jurnal `/var/lib/spetion-uptime/`; eski serverga `/root/.spetion-alert` (600) nusxalandi. Boshqa loyihalarga tegilmadi.
- Cheklov: ikkala server bir vaqtda o'chsa (masalan DigitalOcean hisobi to'xtatilsa, agar ikkalasi bitta hisobda bo'lsa) xabar kelmaydi.

## Panel menyusi: «Kurslar va narxlar» (2026-12-03)
- Chap menyu tashkilot turiga qarab (foydalanuvchi qarori): «Galereya» — faqat bog'cha tanlanganda, «Taomnoma» — markazda yo'q; markazda ularning o'rnida «Kurslar va narxlar». Telefondagi «Ko'proq» menyusi ham shunday.
- Sahifa faqat «To'lov sozlamalari» ichida edi — founder «Hammasi» rejimida topolmadi. Endi «To'lovlar» sahifasida «Sozlamalar» yonida tugma, chap menyuda (Hammasi rejimida «Moliya» bo'limida, markaz ichida «To'lovlar»dan keyin) va telefonda «Ko'proq» ro'yxatida. Faqat narx sozlash huquqi bor va ish maydonida o'quv markaz bo'lsa ko'rinadi.

## Ustoz sahifasi: bog'cha tarbiyachisining guruhi (2026-12-03)
- Bog'chada dars jadvali yo'q edi — tarbiyachi sahifasida guruh ko'rinmasdi. Endi «Guruhlarim»da o'z guruhi (filial, bolalar soni) chiqadi; «Dars jadvali hali kiritilmagan» yozuvi bog'chada ko'rsatilmaydi.

## Bog'cha (Spetion Land): boshlang'ich ma'lumot kiritildi (2026-12-03, prod)
- `org/bogcha_import.py`: mudira Excel'idan guruhlar, tarbiyachilar, mudira, bolalar va ota-onalar (`parse` → JSON, `apply(commit=False)` — sinov hisoboti).
- Prodga kiritildi (zaxira: `/var/backups/erp/erp-before-bogcha-20261203-1701.sql.gz`): 7 guruh («1-guruh (2 yoshli)» … «7-guruh (6 yoshli)», narx guruh bo'yicha 795 000 / 695 000 / 1 150 000), 25 tarbiyachi (13 tasi guruhlarga biriktirilgan, fan «Tarbiya»), mudira — «Filial rahbari» (panel), 121 bola, 60 yangi ota-ona hisobi (bir telefon — bitta hisob, aka-ukalar birga).
- Ism ichidagi «10 %» / «30 %» — chegirma (35 + 5 bola), dekabrdan. Hisob 1-dekabrdan noldan: dekabr to'liq oy, 93 565 000 (chegirmadan keyin 89 772 500); noyabr to'lovlari/qarzlari kiritilmadi.
- Kiritilmadi: «ketdi» deb belgilangan 1 bola, ismi yo'q 3 qator (faqat telefon), bo'sh 8-guruh. Jinsi va manzil — kerak emas.

## O'quv markaz: guruh jadvali → avtomatik darslar — 2-bosqich (2026-12-03)
- Guruh formasida (faqat markaz) **«Ustoz va dars jadvali»**: ustoz, dars kunlari (Toq — Du, Chor, Ju / Juft — Se, Pay, Sha / Har kuni / Boshqa — kunlarni belgilash), boshlanish vaqti, davomiylik (1–3 soat, standart 1,5), xona.
- Saqlanganda darslar avtomatik yaratiladi (`academics/center_schedule.sync_lessons`) — ustoz sahifasidagi «Bugun/Hafta», davomat, chekdagi «kurs kunlari» shundan ishlaydi. Jadval o'zgarsa eski darslar o'chirilmaydi, yashiriladi (davomat tarixi saqlanadi).
- Ustoz bir vaqtda boshqa guruhda (maktabda ham) dars bersa — saqlanmaydi; xona band bo'lsa — ogohlantirish.
- Guruhda dars (Teaching) yo'q bo'lsa, ustoz tanlanganda bosqich kursi nomidagi fan bilan yaratiladi.
- «Sinflar» ro'yxatida markaz guruhi jadvali: «Toq kunlar · 14:00–15:30 · 12-xona».
- Maktab va bog'cha guruhlarida bu maydonlar yo'q, jadvali avvalgidek «Dars jadvali» sahifasida.

## O'quv markaz: kurslar, bosqichlar va narxlar — 1-bosqich (2026-12-03)
- Yangi modellar `academics.Course` va `academics.Level` (tartib, oylik narx, davomiylik — standart 3 oy, faol/nofaol), `Group.level`. Faqat o'quv markaz; maktab va bog'chada maydon yo'q, narx avvalgidek.
- Narxlar ro'yxati migratsiya bilan (faqat kind='center'): Ingliz tili — Beginner/Elementary/Pre-Int/Intermediate 295 000, Upper-Int 345 000, Advanced 395 000, IELTS Standard 495 000, IELTS Max 545 000 (zanjir tugaydi); CEFR 495 000 (alohida kurs); Junior, Matematika, SAT, Ona tili, Rus tili — 295 000.
- Narx tartibi (`billing.services.group_price`): guruhning o'z narxi → bosqich narxi → tashkilot narxi. Hozir markazdagi 118 guruhning hammasida o'z narxi bor — **hech kimning hisobi o'zgarmadi**; guruh narxini bo'sh qoldirsangiz, bosqich narxi olinadi.
- Panel: **To'lovlar → Sozlamalar → «Kurslar va narxlar»** (`/panel/tolovlar/kurslar/`, huquq `payments.settings`): kurs/bosqich qo'shish, narx va davomiylikni o'zgartirish (joriy oy hisoblari yangilanadi, jurnalga yoziladi). Guruh formasida «Bosqich» (faqat markaz), «Sinflar» ro'yxatida bosqich nomi.
- **Tuzatish:** narx o'zgarganda `recalc_current_month` qo'shimcha guruh (Enrollment) hisoblarini asosiy guruh narxi bilan qayta yozardi — endi har hisob o'z guruhi narxi bilan; `group=` bilan chaqirilganda shu guruhning qo'shimcha yozilish hisoblari ham yangilanadi.

## O'quv markaz: ma'lumot to'plash Excel namunasi (2026-12-03)
- `docs/namunalar/Markaz_malumot_namunasi.xlsx` — filial rahbarlari to'ldiradi: **Ustozlar** (familiya, ism, telefon, filial, fan), **Guruhlar** (filial, nom, fan, ustoz/2-ustoz — ro'yxatdan, dars kunlari: toq/juft/har kuni/boshqa, boshlanish–tugash vaqti, xona, oylik narx), **O'quvchilar** (familiya, ism, tug'ilgan sana, guruh + qo'shimcha guruh — ro'yxatdan, ota-ona F.I. va telefon(lar), boshlagan sana, chegirma % va sababi).
- Yo'riqnoma varag'i, namuna qatori, majburiy/ixtiyoriy ranglar, ro'yxatdan tanlash va «Tekshiruv» ustuni (takror nom, yo'q guruh, vaqt xatosi, to'ldirilmagan maydon, takror o'quvchi). Generator: `docs/namunalar/markaz_namuna_yaratish.py`.
- **Filial bo'yicha to'ldirilgan nusxalar** (`--dump`, prod ma'lumotidan; fayllar `datalar/o'quv markaz/toldirilgan-namuna/` da — gitignore, GitHub'ga chiqmaydi): Junior, IELTS zone, Markaz, Qo'g'ay. Dars kunlari guruh nomidagi M/T dan (113/118), vaqt bo'sh — rahbar to'ldiradi. Yashirin «ID (tizim)» ustuni — import mavjud yozuvni aniq topadi. «Tekshiruv» aniq yozadi: «To'ldiring: boshlanish, tugash, ustoz».
- Keyingi qadam: shu fayl uchun import buyrug'i (mavjud o'quvchilarni ism + ota-ona telefoni bo'yicha topib yangilaydi, takror ochmaydi).

## O'quv markaz: ustoz «Guruhlarim», guruhni boshqa filialga o'tkazish, login bloki (2026-12-03)
- **Ustoz sahifasi «Guruhlarim»** endi biriktirilgan guruhlarni (`Teaching`) ko'rsatadi — dars jadvali kiritilmagan bo'lsa ham. Oldin faqat dars jadvalidan olinardi, markazda jadval yo'q (0 dars) — hamma markaz ustozida «Sizga hali guruh biriktirilmagan» chiqardi. Kartochkada filial, o'quvchilar soni, «Dars jadvali hali kiritilmagan» belgisi; «O'quvchilar» bo'limi ochiq bo'lsa (07.12 gacha) bosilganda guruh ro'yxatiga o'tadi.
- **Guruhni boshqa filialga o'tkazish:** «Sinflar» → guruhni tahrirlash → **Filial** (shu tashkilotning sizga ochiq filiallari). O'tkazilganda asosiy guruhi shu bo'lgan o'quvchilar ham yangi filialga o'tadi; qo'shimcha guruh sifatida yozilganlar o'z filialida qoladi. Nom yangi filialda band bo'lsa saqlanmaydi. Jurnalga «filial: eski → yangi, o'quvchilar: N» yoziladi. Yangi guruh qo'shishda ham filial tanlanadi (oldin xodimning birinchi filialiga tushardi).
- **Tuzatish (o'sha kuni):** birinchi chiqarishda «Ro'yxat ›» yozuvidagi apostrof JS satrini yopib, ustoz sahifasining butun skriptini (pastki tugmalar ham) ishdan chiqardi — server darhol oldingi versiyaga qaytarildi, tuzatildi. Endi test ustoz sahifasi skriptini `node --check` bilan tekshiradi (`journal/test_roster.py`).
- **Login bloki har IP ga alohida:** nginx orqasida ilova hamma so'rovni 127.0.0.1 dan deb ko'rardi — 5 xato urinish loginni hamma joydan 10 daqiqaga bloklardi (kimdir boshqaning loginini ataylab bloklashi mumkin edi). `accounts.middleware.RealIPMiddleware` — localhost proksidan kelganda `X-Real-IP` olinadi. Faoliyat jurnalida ham endi haqiqiy IP.

## Tuzatish: jonli filtrda «Yuklab olish (CSV)» filtrsiz yuklardi (2026-12-03)
- Jonli filtr (`form[data-live]`) faqat `.content` ni yangilardi; tepadagi tugmalar va sarlavhadagi son eski holatda qolardi. Masalan «Rasm: yo'q» tanlanib CSV bosilsa, 421 ta o'quvchining hammasi yuklanardi. Endi `header.bar` dagi sarlavha va tugmalar ham yangilanadi (barcha jonli filtrli sahifalarda).
- O'quvchilar ro'yxati endi **Excel (.xlsx)** bo'lib yuklanadi (CSV o'rniga): №, familiya, ism, sinf, filial, Face ID (+ ruxsat bo'lsa ota-ona va telefon); sahifadagi filtrlar qo'llanadi. URL: `/panel/oquvchilar/royxat.xlsx`.

## Termal chek — namunadagidek yonboshiga (2026-12-03)
- «Termal 80 mm» endi **yonboshiga** chiqadi (190×66 mm blok 90° burilgan, lenta bo'ylab): chapda vertikal logo, tashkilot va «Chek #SPS-26-…»; o'rtada filial, kassir, sana | vaqt, o'quvchi, **ota-ona telefoni**, izoh, to'lov turi, miqdori; o'ngda guruh/sinf, o'quv markazda **kurs kunlari** (dars jadvalidan: Toq / Juft kunlar) va **o'qituvchilar**, pastda **shior**.
- Eski tik ko'rinish — «80 mm tik» tanlovi. 58 mm va A4 o'zgarmagan.
- Tashkilotga `receipt_slogan` (standart «Build your future with us.»), founder «Tashkilot sozlamalari»da o'zgartiradi.
- Prodda tashkilot nomlari: Spetion Private School / Medical School / Learning School / Spetion Land (chekda shular chiqadi).
- Vertikal logo ramkada: `templates/billing/_logo_vertical.svg` (spetion_logos_pack).

## Chek raqami — tashkilot kodi va yil (2026-12-03)
- Yangi format: **`<kod>-<yil>-<tartib>`**, masalan `SPS-26-00883`. Kodlar: Asosiy maktab — **SPS** (Spetion Private School), Tibbiyot — **SMS** (Spetion Medical School), O'quv markaz — **SLS** (Spetion Learning School), Bog'cha — **SL** (Spetion Land).
- Raqam har tashkilotda alohida va uzluksiz (`billing.ReceiptCounter`, qator qulflanadi — parallel to'lovda takrorlanmaydi). Yil chek berilgan sanadan, har yil 1-yanvardan 00001. Bekor qilingan chek raqamini saqlaydi.
- Hisoblagich tashkilotdagi mavjud cheklar sonidan davom etadi (Asosiy 883 dan, Tibbiyot 91 dan). Eski cheklar (`CH2612-…`) o'zgarmaydi.
- Kodni founder «Tashkilot sozlamalari»da o'zgartira oladi (bo'sh bo'lsa `CH`).
- Termal chekda logo kattalashtirildi (16 → 30 px).

## To'lov cheki — termal printer (2026-12-03)
- Tuzatish: Chrome orqali chop etilganda o'ng tomon qirqilardi (POS-80C da sahifaning ~70 mm qismi chiqadi). Chek kengligi endi moslashuvchan, eng ko'pi 68 mm (58 mm lentada 46 mm).
- **Avtomatik chop etish:** chek sahifasida «yangi to'lovda avtomatik chop etish» (shu kompyuterda); to'lov qabul qilingach `?chop=1` bilan ochiladi va chop oynasi o'zi chiqadi (bir marta, yangilaganda takrorlanmaydi). Chrome `--kiosk-printing` bilan ochilsa — oynasiz to'g'ridan-to'g'ri printerga.
- Server: `check_agents` cron o'chirildi (agent ishlatilmaydi).
- Chek sahifasida **printer tanlovi: Termal 80 mm / Termal 58 mm / A4** (shu kompyuter brauzerida eslab qolinadi). Termal rejimda: oq-qora, monospace, lenta kengligi (72 / 48 mm chop maydoni), `@page { margin:0 }`, summa ajratilgan, «Chop etildi: sana vaqt». 58 mm da maydonlar ustma-ust. Ekrandagi ko'rinish o'zgarmagan. Xprinter POS-80 uchun.

## Qidiruv va Qurilmalar sahifasi (2026-12-03)
- **Tuzatish: tez yozganda qidiruvda harflar yo'qolardi.** Jonli qidiruv (`form[data-live]`) javob kelganda butun `.content`ni, shu jumladan qidiruv maydonini almashtirardi — so'rov ketayotganda bosilgan harflar eski maydonda qolib ketardi. Endi forma tegilmaydi, faqat natija almashadi («Tozalash» havolasi yangilanadi). O'quvchilar, ustozlar, ota-onalar, qarzdorlar, dars jadvali, faoliyat jurnali.
- Qurilmalar sahifasida agent bo'limlari (ulash kodi, agentni yuklab olish, «agent ulanmagan» belgilari) yashirildi — agent dalada ishlamadi, rasmlar joyida yuklanadi. Qaytarish: `ACCESS_AGENT_UI=1`. Kod va API o'z joyida.

## Yuz rasmi va terminal holati filtri (2026-12-02)
- Qurilmalar → **«Yuz rasmlari»** sahifasi (`/panel/qurilmalar/rasmlar/`, ruxsat: «Qurilmalar holatini ko'rish»): o'quvchilar, ustozlar va xodimlar (terminaldagi barcha toifa) holati sonlari bilan — Rasmi yo'q, Face ID yo'q, Yuklashda xato (terminal rad etgan, xato matni bilan), Terminalga yuklanmagan (qaysi terminalga yetmagani), Filialda terminal yo'q, Terminallarda bor; «Muammolilar (hammasi)». Filtr: kim, filial, qidiruv. **Excel** — suratga olish ro'yxati (avvalgi qo'lda tuziladigan `Rasmsizlar_*.xlsx` o'rniga).
- Qurilmalar sahifasidagi «N ta yuborilishi kerak», «N xato», «So'nggi xatolar» va rasm statistikasi shu ro'yxatga olib boradi.
- O'quvchilar va ustozlar ro'yxatida «Rasm holati» filtri (CSV yuklab olish ham shu filtr bilan).
- `manage.py face_mark --device N [--like M]` — joyida qo'lda yuklangan rasmlarni panelga yozish (stdin: terminaldagi employeeNo JSON ro'yxati yoki «M-terminalda yozilganlar»). Asosiy maktab chiqish1/2 uchun 02.12 dagi yuklash yozildi.
- Tuzatish (prod ma'lumotida ko'rilgan): yuklash yozuvi umuman yo'q terminallar (Tibbiyot) uchun «Holati noma'lum», «yuklanmagan» emas; terminalsiz filialda (Markaz) rasmsizlik muammo hisoblanmaydi — «Filialda terminal yo'q».
- «Yuklanmagan» rasm xeshi bo'yicha aniqlanadi (yangi rasm yuklansa — qayta yuborilishi kerak); xesh rasm fayli nomi bo'yicha keshda (`access/face_status.py`), fayl bir marta o'qiladi.

## Davomat nazorati sahifasi (2026-12-02)
- Bosh sahifadagi «Davomat olinmagan» kartasi va bugungi darslar ro'yxati endi **«Davomat nazorati»** sahifasiga olib boradi (ruxsat: «Kunlik nazorat»).
- Ustozlar bo'yicha: kim nechta darsda davomat olmagan, necha foiz darsda olgan, jami darslari; eng ko'p olmaganlar tepada; ustoz bosilsa — darslar (sana, hafta kuni, vaqt, sinf/guruh, fan, filial).
- Davr: bugun / kecha / shu hafta / shu oy yoki sanalar oralig'i (eng uzog'i 92 kun); filial va ustoz filtri; bugun uchun «faqat tugagan darslar». Excel: «Ustozlar» va «Olinmagan darslar» varaqlari.
- Hisobga olinmaydi: yakshanba, sinov ustozlari, o'quvchisiz guruhlar, filialda birorta darsda ham davomat olinmagan o'tgan kunlar (dam olish/bayram deb — sahifada alohida ro'yxat), filial tizimdan foydalanishni boshlashidan oldingi kunlar.
- Dars jadvaliga **«jadvalga kirgan / chiqqan sana»** qo'shildi (`Lesson.valid_from/valid_to`): yangi dars — bugundan, jadvaldan olib tashlangan yoki jadval qayta yuklanganda eski dars — kechagacha. O'tgan kunlar uchun hisob o'sha kungi jadval bo'yicha. Eski darslarda sana yo'q — ular har doim jadvalda bo'lgan deb olinadi.
- Testlar: roster testlari faqat oyning 1-kunida o'tardi (chala oy hisobi) — sanaga bog'liq emas qilindi; Windows'da skript chiqishi kodlashi tuzatildi.

## Tizim holati sahifasi — 1-qism (2026-12-02)
- Panel → Sozlamalar → **«Tizim holati»** (faqat texnik administrator; boshqalar uchun sahifa yo'q — 404). Yuqorida umumiy holat va bo'limlar: yashil/sariq/qizil, belgi va so'z bilan.
- **Server yuklamasi**: CPU, RAM, disk, load — 24 soat (har 5 daqiqa) va 7 kun (soatlik o'rtacha) grafiklari, chegara chizig'i, sichqoncha bilan qiymat, jadval ko'rinishi.
- Bo'limlar: Server (oxirgi surat 15 daqiqadan eski — qizil; disk > 80%, RAM > 90% — qizil), Xizmatlar (erp, exam-api, exam-sweep, nginx, PostgreSQL — holati, qancha vaqtdan beri, o'zi qayta yonishlar), Baza (hajmi, ulanishlar, eng katta jadvallar), Zaxira (oxirgi nusxa, Telegramga yuborilgan, tiklash sinovi), Tashqi (SSL muddati 4 domen, Telegram webhook), Terminallar va agentlar (oxirgi xabar, bugungi skanlar soni), healthcheck ogohlantirishlari tarixi. O'quvchi/ota-ona ma'lumoti ko'rsatilmaydi.
- Yangi ilova `ops`: `HealthSample` (30 kun saqlanadi), `manage.py collect_health` — cron har 5 daqiqada (`/etc/cron.d/spetion`, erp foydalanuvchisi).

## Tibbiyot my.spetion.uz ga ko'chdi (2026-12-02)
- med.spetion.uz to'xtatildi (`med-spetion` o'chirilgan, avtoyoqilmaydi). Eski baza va rasmlar ko'chirildi: 135 o'quvchi (118 faol), 6 sinf, 276 dars, 14529 terminal voqeasi, 258 oylik hisob, 90 to'lov (123 451 000 so'm), 5505 davomat, 1627 baho, 70 uy vazifa — eski baza bilan bir xil. Ustoz/xodim/ota-onalar telefon bo'yicha mavjud hisoblarga birlashdi; Telegram ulanishlari (40) saqlangan.
- 29-noyabrdagi oldindan ko'rish nusxasi avval `wipe_branch_copy` bilan tozalandi (undan keyin yangi serverga Tibbiyot ma'lumoti kiritilmagani tekshirildi).
- Face ID yangi oraliqda (o'quvchi 2xxxx, ustoz 27xxx, xodim 28xxx); boshqa tashkilotda o'z raqami bor 4 ustoz uchun taxallus.
- Karomatxon Kaxxorova: 29.11 nusxasidan qolgan eski hisob (soxta telefon) o'chirildi, haqiqiy hisobga eski `karomatxon` logini qaytarildi.
- Kelgan sana: hamma Tibbiyot o'quvchisiga 01.11.2026 (hisob summasi o'zgarmadi).
- med.spetion.uz: sahifalar 301 → my.spetion.uz; terminal (`/api/access/`) va Telegram webhook so'rovlari my.spetion.uz ga uzatiladi. Bot webhooki my.spetion.uz da.
- Zaxiralar: yangi serverda `/var/backups/erp/erp-before-tibbiyot-move-20261202.dump`, `env-before-bot-20261202`; eski serverda `/root/backups/med-db-final-20261202.sqlite3`, `med-media-final-20261202.tgz`, `nginx-med.spetion.uz-20261202.conf`. Import xaritasi: `/var/www/erp/import_med_map_20261202.json`.

## Tibbiyot: dekabr dars jadvali (2026-12-01)
- med.spetion.uz da jadval `Dars_Jadvali(Dekabr).xlsx` bo'yicha yangilandi: 276 darsdan 47 tasi o'zgardi, yangi ustoz yo'q, yangi fan — Fizika (Baxtiyor). «Jis.tarbiya» oldindan «Jismoniy tarbiya» ga almashtirildi (aks holda yangi fan yaratilardi). Zaxira: eski serverda `/root/backups/med-spetion-db-20261201-before-dekabr-schedule.sqlite3`. Ertangi ko'chirishda yangi jadval my.spetion.uz ga o'zi o'tadi.

## Login: bitta yuklanish belgisi; Yusufjon hisoblari birlashtirildi (2026-12-01)
- Login tugmasida ikkita aylanuvchi belgi chiqardi (login sahifasining o'zi va umumiy `_busy.html`). Endi faqat «Kirilmoqda…»; qayta bosishdan himoya va yuqoridagi chiziq saqlandi, «orqaga» qaytilganda tugma tiklanadi.
- Abduraxmonov Yusufjon: markaz fayli boshqa telefon bilan alohida ustoz ochgan edi — Asosiy maktabdagi hisobga (raqami qoldi) birlashtirildi, Markaz filiali qo'shildi. Boshqa takror ustoz/xodim topilmadi.

## Hisobot: oylik kutilayotgan tushum (2026-12-01)
- To'lovlar → Hisobotlar → «Oylik kutilayotgan tushum»: tanlangan oyning haqiqiy hisoblari — har o'quvchida to'liq narx, chegirma/grant (−), chala oy (−) va kutilayotgan summa; jami qatori va chegirma turlari bo'yicha «N ta, kutilayotgan X so'm». Filtr: oy, chegirma (hammasi / chegirma-grant borlar / chegirmasizlar / chala oy / aniq chegirma, masalan «10%» yoki «Grant»), tashkilot, sinf/guruh. Excel va PDF.
- «Chegirmalar» sahifasida o'quvchilar soni endi shu oyda amal qiladigan va hozir o'qiyotganlar (avval chiqib ketgan va muddati tugaganlar ham sanalardi); son bosilsa — o'sha chegirmadagilar hisoboti.

## Oylik hisob: kelgan sana, chala oy, chiqish va muzlatish (2026-12-01)
- Muammo: o'quvchi qachon kelganidan qat'i nazar hisob tashkilotning «hisob boshlanadigan oyi»dan yozilardi; to'lov eng eski oyni yopgani uchun yangi kelganning puli eski oyga tushardi; chala oy yo'q edi. Hamma tashkilotda, eng ko'p o'quv markazda.
- O'quvchi kartasida **«O'qishni boshlagan sana»** (yangi o'quvchida bo'sh qolsa — bugun). Hisob shu oydan; kelgan oy **kalendar kunlari bo'yicha** bo'linadi (1000 so'mga yaxlitlab), panel va ota-ona sahifasida «26/30 kun» ko'rinadi. Sana o'zgartirilsa hisob o'zi qayta yoziladi.
- **Chiqib ketgan** o'quvchi: chiqqan oy to'liq, keyingi oylar «bekor qilingan» (qaytsa — tiklanadi).
- **Muzlatish** (faqat o'quv markaz, eng uzog'i 14 kun): o'quvchi kartasida sanalar va sabab; shu kunlar oylik hisobdan chiqadi; jurnalga yoziladi.
- Qo'shimcha guruhlar (markaz) ham o'z qo'shilgan sanasidan bo'linadi; chegirma qayta hisoblanganda chala oy saqlanadi.
- `manage.py set_joined_dates --org … --date … [--new-after …] [--report f.csv] [--commit]` — mavjud o'quvchilarga sana qo'yish (standart: sinov, CSV hisobot: bekor bo'ladigan oylar, chala oy, qarz oldin/keyin).

## O'quvchilar ro'yxatida tartib raqami va topilganlar soni (2026-11-30)
- Panel «O'quvchilar»: har qatorda tartib raqami (sahifalar bo'yicha davom etadi), jadval ustida «Jami / Topildi: N ta o'quvchi» — sinf tanlanganda yoki qidirilganda o'zi yangilanadi (avval son faqat sarlavhada edi va filtrda yangilanmasdi — sanab chiqishga to'g'ri kelardi).
- Markaz: SAT guruhlari (7 ta) narxi 499 000 so'm (founder); keyin panelda guruh kartasidan o'zgartirsa bo'ladi. SAT DCHJ — Bexruz Abdullajanov (tasdiqlandi).

## Bekor qilingan to'lov ota-onaga ko'rinmaydi; chekda tashkilot nomi (2026-11-30)
- Ota-ona sahifasida «Bekor qilingan» to'lovlar chiqardi va chekda «BEKOR QILINGAN» shtampi turardi — ota-ona «to'lovim nega bekor bo'ldi» deb tushunishi mumkin edi. Bekor qilish — kassaning tuzatishi (xato summa, boshqa o'quvchiga yozilgan, ikki marta yozilgan), shuning uchun endi ota-onaga umuman ko'rinmaydi: to'lovlar tarixida faqat haqiqiy to'lovlar. Eski havola bilan ochsa — shtamp, summa va sabab o'rniga «Chek tuzatilgan… to'g'ri to'lovlaringiz «To'lovlar» bo'limida, savol bo'lsa buxgalteriyaga» izohi. Xodimlar (panel) avvalgidek to'liq ko'radi.
- Chekda maktab nomi qattiq yozilgan edi («Tibbiyotga ixtisoslashgan…») — endi o'quvchining tashkiloti nomi.
- Asosiy maktab: Telegram eksportidan yana 23 o'quvchi rasmi biriktirildi (25 tadan, 2 tasida rasm bor edi); rasmsiz qoldi 84/416.

## Login tezligi (2026-11-30)
- O'lchov (server, 2 yadro): parol tekshirish 1.43 s (Django 6 standarti — PBKDF2 1 500 000 iteratsiya). Ertalab ko'p odam bir vaqtda kirganda navbat cho'zilardi — «login sekin» shikoyatining asosiy sababi. Sahifalar o'zi tez: o'quvchilar, to'lovlar, ota-onalar, jadval 0.05–0.07 s; qarzdorlar 0.23 s; bosh sahifa 0.9 s (88 SQL).
- Endi 600 000 iteratsiya (OWASP tavsiyasi, `config/hashers.py`) — ~2.5 barobar tez. Eski parollar ishlayveradi, egasi keyingi kirganda avtomatik qayta hashlanadi.
- PostgreSQL ulanishi qayta ishlatiladi (`CONN_MAX_AGE=60`, health check) — har so'rovda yangi ulanish ochilmaydi.

## Yuklanish holati va ikki marta bosishdan himoya (2026-11-30)
- Dastur sekin javob berganda tugmalar bir necha marta bosilardi. Endi (`templates/ui/_busy.html`, panel va ilovalar — login ham): forma yuborilgach tugmada aylanuvchi belgi chiqadi va forma qayta yuborilmaydi; sahifa almashayotganda yuqorida yashil chiziq yuradi. Javob 20 soniyada kelmasa (fayl yuklab olindi yoki xato) — tugma yana bosiladigan bo'ladi; «orqaga» qaytilganda ham. `data-nobusy` — istisno.
- Server tomonda ham: bir xil to'lov (o'quvchi, summa, usul, sana, qabul qilgan xodim) 30 soniya ichida qayta kelsa — ikkinchisi yozilmaydi, avvalgi chek ochiladi. Oylik to'lovi ham xuddi shunday (ikki marta xarajat yozilmaydi).

## Ota-onani tahrirlash: raqam boshqa ota-onaniki bo'lsa — birlashtirish (2026-11-30)
- Avval «Bu raqam boshqa hisobda» xatosi chiqardi (opa-singillarni bitta ota-onaga o'tkazib bo'lmasdi). Endi so'raydi: «Bu raqam X hisobida — farzandlari: ... Bir odammi?» → «Ha, birlashtirish»: farzandlar shu ota-onaga o'tadi (bitta login — hamma farzandlar), eski hisob (faqat ota-ona bo'lsa) faolsizlanadi, Telegram chatlari ko'chadi, jurnalga yoziladi. O'quvchi va texnik admin raqamiga birlashtirilmaydi.

## Dars jadvali: 9-soat va undan keyingi darslar (2026-11-30)
- Paneldagi dars formasi 1–8 soat bilan cheklangan edi (9-soatga dars qo'yib bo'lmasdi). Endi 1–15. Panel jadvali, ustoz va ota-ona ilovalari darsni o'z vaqti bilan ko'rsatadi.

## Xarajat kategoriyalari — founder ro'yxati (2026-11-30)
- 30 kategoriya, hamma tashkilot uchun bir xil (migratsiya `finance/0003`): oziq-ovqat, oshxona buyumlari, non va sut, ustozlarga avans/oylik, texnik xodimlar oyligi, ish haqi soliqlari, mukofot, svet, suv, gaz, ichimlik suvi, internet, chiqindi, kanselyariya, darsliklar, sport, ko'rgazmali qurollar, maishiy texnika, mebel, tozalash, ta'mirlash, xavfsizlik, ijara, reklama, transport, bayramlar, bank/litsenziya, asoschi xarajatlari, ehtimoliy xarajatlar.
- «Ustozlarga avans», «Ustozlarga oylik», «Texnik xodimlar oyligi» — Oyliklar bo'limida to'langanda avtomatik yoziladi (ustoz: avans/oylik turiga qarab; boshqa xodimlar — texnik xodimlar oyligi), xarajatlar sahifasida qo'lda tanlanmaydi (ikki marta yozilmasin). Eski «Maosh» o'rniga.
- Eski kategoriyalardagi xarajatlar yangisiga o'tkaziladi (Ijara → Bino ijarasi, Maosh → Ustozlarga oylik, Boshqa → Ehtimoliy...). Serverda hozircha xarajat yo'q.

## O'quv markaz: ma'lumotlarni kiritish va ustozlar ro'yxatni o'zi shakllantiradi (2026-11-30)
- `import_centre` (`org/centre_import.py`): `datalar/o'quv markaz` dagi 46 fayl (15 xil ko'rinish, Excel + Word) — bloklarga ajratiladi (sarlavha, ustunlar, qatorlar). Natija (sinov): 118 guruh, ~1230 o'quvchi (73 tasi bir nechta guruhda — qo'shimcha guruh), ~1060 ota-ona hisobi, 47 ustoz, 8 xodim (4 filial rahbari, 2 reception, 2 tozalovchi). Ketganlar («out», «kemadi», «topshirdi», «...ga o'tdi», «muzlatilgan») kiritilmaydi. Xodimlar telefon bo'yicha mavjud hisobga (maktabda ham ishlasa) — faqat filial qo'shiladi. Narx darajaga qarab (IELTS/CEFR 495 000, Upper 345 000, Advanced 395 000, qolgani 295 000); SAT — narx kutilmoqda. Sukut bo'yicha sinov, `--commit` bilan yoziladi.
- Ustoz ilovasi «O'quvchilar» (`journal/roster.py`, vaqtinchalik — `TEACHER_ROSTER_UNTIL`, 07.12.2026 kun oxirigacha): o'quv markaz ustozi o'z guruhlarida o'quvchi qo'shadi (ism + ota-ona telefoni bir xil bo'lsa — yangi ochilmaydi, shu guruhga ham yoziladi), ism/telefonni tuzatadi, guruhdan chiqaradi (boshqa guruhi bo'lmasa — «Chiqqanlar», rahbar qaytaradi), boshqa guruhga o'tkazadi. Joriy oy hisobi guruhlarga moslanadi; har amal faoliyat jurnalida «(ustoz)» belgisi bilan. Tugmalar ikki marta bosilmaydi.

## Kelish-ketish qoidasi (founder, 2026-11-30): ota-onaga «Tashqarida» yo'q
- Kunning birinchi skani (qaysi terminal bo'lmasin) — «keldi» (ilova, Telegram, xodimlar davomati).
- Ota-ona ilovasi va bot: 16:00 gacha chiqish skanlari ko'rsatilmaydi — «Maktabda · HH:MM dan beri»; chiqish vaqtidan keyingi chiqish — darhol «Uyga ketdi · HH:MM» (keyingi skanlar vaqtni yangilaydi, Telegram kuniga bitta); keyin qaytib kirsa — yana «Maktabda». 18:00 dan keyin ham ketish skani bo'lmasa — «Ketish qayd etilmagan».
- 16:00 buyrug'i endi 16:00 dan oldingi chiqish uchun «chiqdi» yubormaydi (tanaffusda chiqib, kirishda skan qilmay qaytgan bolaga noto'g'ri xabar ketmasin).
- Panel (xodimlar) — nazorat saqlanadi: tanaffusda «Tashqarida · HH:MM», chiqish vaqti o'tib qaytmagan — «Erta chiqqan? · HH:MM», keyin — «Ketdi».
- Asosiy maktab chiqish terminallari (192.168.1.192/.193): tanish masofasi auto -> 1 m, burilish burchagi 45° -> 25° (ertalab kirib kelayotganlarni ushlamasin). Kirish terminallari o'zgarmadi.

## Ertalabki chiqish skani — «keldi» (2026-11-30)
- Asosiy maktab, 1-kun: 07:44–08:05 da chiqish terminallari kirib kelayotgan bolalarni ham ushladi (23 o'quvchi «Tashqarida» bo'lib qoldi, 11 tasida faqat chiqish skani). 16:00 dagi `send_leave_notices` ularga ertalabki vaqt bilan «chiqdi» yuborardi.
- `access.models.effective_direction`: 10:00 gacha chiqish terminalidagi skan — kelish. Qo'llanadi: kelish-ketish xulosasi (ilova holati, tarix), «keldi» xabari, 16:00 «chiqdi» buyrug'i, panel o'quvchilar holati, xodimlar davomati. Soatga bog'liq testlar chegarani o'chirib ishlaydi.

## 01.12.2026 dan yangi hisob; markaz filiallari; texnik admin (2026-11-30)
- Founder qarori: Asosiy maktab, O'quv markaz va Bog'cha 01.12.2026 dan nol balans bilan (oldingi qarz/haqlar qog'ozda). Hisob boshi 2026-12-01. Asosiy maktabning Excel'dan kiritilgan 880 to'lovi (1 614 800 000) va sentabr–noyabr 1256 hisobi o'chirilmadi — «bekor qilingan» (sabab yozilgan, qaytarish mumkin). Chegirma, grant, Free qoladi. Tibbiyot — eski balans bilan.
- O'quv markaz: umumiy narx 295 000 (kurs/daraja narxlari guruhda); filiallar papka nomi bilan: Markaz, Junior, IELTS zone, Qo'g'ay. Rahbar — Abdurasul Abduraxmonov (lavozim «O'quv markaz rahbari», 4 filial, panel).
- Founder uchun alohida texnik admin (to'liq ruxsat, boshqa xodimlarga ko'rinmaydi): login `ikromjon` yoki telefon. Shu telefondagi ota-ona hisobi alohida saqlangan.
- Zaxira: `/var/backups/erp/erp-before-dec-reset-20261130.dump`.

## Bir o'quvchi — bir nechta guruh (o'quv markaz) (2026-11-29)
- `academics.Enrollment` (o'quvchi, guruh, qo'shilgan/chiqqan sana): asosiy guruh (`Student.group`, maktabda sinf) o'zgarmaydi, qo'shimcha kurslar shu yerda. Yordamchilar `academics/enrollment.py` (`members`, `member_q`, `student_group_ids`).
- Jurnal (davomat, baho), ustoz ruxsati, ota-ona ilovasi (jadval, uy vazifa, e'lonlar), panel (guruh filtri, guruh a'zolari soni, davomat olinmagan darslar), qarzdorlar hisoboti, galereya — asosiy + qo'shimcha guruhlar bo'yicha.
- Hisob: har qo'shimcha guruh uchun alohida oylik hisob (`Charge.group`, guruh narxi yoki tashkilot narxi), qo'shilgan oydan chiqqan oygacha; chegirma hammasiga. Ilova va kartada oy yonida guruh nomi. Foizli ustoz oyligi: to'lov o'quvchining guruhlari o'rtasida o'sha oy hisoblari ulushida bo'linadi.
- Panel → o'quvchi kartasi: «Qo'shimcha guruhlar» — qo'shish (sana bilan) va chiqarish (keyingi oylar hisobi bekor, tarix qoladi).

## Rahbariyat raqamlari: tushum va «To'lanmagan» To'lovlar sahifasi bilan bir xil (2026-11-29)
- Tushum (oy va o'quv yili) — kassaga kirgan hamma pul, oy ichida ketgan o'quvchining to'lovi ham (Tibbiyot: 21.11 da ketgan 3 o'quvchining 3 590 000 so'mi tushmay qolgan edi).
- «To'lanmagan (hali to'lanishi kerak)» — har o'quvchi bo'yicha alohida: birovning ortiqcha/oldindan to'lovi boshqaning qarzini yopmaydi (Tibbiyot: 4 o'quvchining 465 000 so'm ortiqcha to'lovi farq qilardi). Endi qarzdorlar ro'yxatidagi summa bilan bir xil.

## Tibbiyot maktabi ma'lumotlari my.spetion.uz ga ko'chirildi (2026-11-29, 16:07 holati)
- Yangi buyruq `import_old_med --sqlite <eski baza nusxasi> --branch N [--media] [--map] [--commit]` (`org/management/commands/import_old_med.py`): eski med.spetion.uz (SQLite, eski kod) ma'lumotini mavjud bazaga **qo'shadi** (Asosiy maktabga tegmaydi). Telefon bo'yicha birlashtirish (ikki maktabda farzandi bor ota-ona, ikkala maktabda dars beruvchi ustoz), parollar saqlanadi, Face ID yangidan (eski 9001/7001/8001 Asosiy bilan to'qnashardi), kirish-chiqish tarixidagi raqamlar ham almashtirildi, terminallar eski tokeni bilan. Superuser/demo, sessiya, faoliyat jurnali ko'chirilmaydi. --commit siz — faqat sanaydi.
- Natija (filial 1): 6 sinf, 129 o'quvchi (117 faol, 114 rasmli), 19 ustoz, 8 xodim (direktor, zam, reception panelga kiradi), 276 dars, 11 281 kirish-chiqish, 4 467 davomat, 1 295 baho, 56 uy vazifa, 82 to'lov, 129 oylik hisob, 4 e'lon, 39 Telegram ulanishi. 18 hisob mavjudga birlashtirildi (4 ustoz ikkala maktabda, 13 ota-ona). Zaxira: `/var/backups/erp/erp-before-tibbiyot-import-20261129.dump` (+ media tgz); xarita `/var/www/erp/import_med_map_20261129.json`.
- Hali: med.spetion.uz ishlashda davom etadi (DNS, Telegram bot, Tibbiyot terminallari u yerda). Ko'chish kunida: oradagi yangi ma'lumot, DNS/bot, terminallarni yangi Face ID bilan qayta yuklash.

## Ustoz va xodimlar davomati (2026-11-29)
- Panel → «Xodimlar davomati» (`/panel/xodimlar-davomati/`, ruxsat `staff.view`): ish vaqti belgilanmaydi — faqat kim nechida kelib-ketgani (Face ID skanlaridan). Kun: birinchi kirish — keldi; kunning oxirgi skani chiqish bo'lsa — ketdi (oxirgi skan kirish — «—»). Faqat tanlangan filial terminallari.
- Joriy oyda «Bugun»: kelgan / hozir binoda / ketgan, kelish vaqti bo'yicha ro'yxat, skan qilmaganlar.
- Oylik jurnal: qatorlar — ustoz va xodimlar (avval ustozlar), ustunlar — kunlar (yakshanba soya), katakda «keldi / ketdi», «Kelgan kunlar». **Excel** — chop etish uchun: A4 albom, bir sahifa kengligida, sarlavha har sahifada, oxirida «Direktor: ____ (imzo)» va tuzilgan sana.

## Asosiy maktab terminallari: eduschool yuzlari olindi; voqea yuborish cheklovi (2026-11-29)
- `tools/pull_terminal_faces.py` (faqat o'qiydi) — terminaldagi eduschool kiritgan 123 yuz va ism; `manage.py attach_terminal_faces` — ism bo'yicha rasmsiz ustoz/o'quvchiga. Natija: 17 ustoz + 2 o'quvchi avtomatik, qo'lda tekshirilgan 2 ustoz, 1 o'quvchi, 3 xodim (direktor, administrator, qorovul). Ustozlar 44/48, o'quvchilar 308/415 rasmli. Zaxira: `/var/backups/erp/erp-before-terminal-faces-20261129.dump`.
- **Topildi:** DS-K1T341CM (V3.3) bir vaqtda faqat bitta HTTP voqea manzilini ushlaydi — 2-slotga `my.spetion.uz` yozilganda eduschool (1-slot) o'chdi; bir necha daqiqada to'rtala terminalda asl holiga qaytarildi. Kelish-ketishni olish uchun qaror kerak: eduschool'ni o'chirib bizga yo'naltirish yoki agent terminal jurnalidan o'qib uzatishi (docs/isup-server.md).
- Founder qarori (1-yo'l): to'rtala terminal voqealari endi faqat `my.spetion.uz` ga (eduschool olmaydi). Jonli sinov: 14:57 da skanlar 4 terminaldan keldi.
- Rasmlar noutbukdan (`push_faces.py`): chiqish1/2 ga 357 kishi. So'ng founder so'rovi bilan eduschool'ning 190 yozuvi to'rtala terminaldan o'chirildi (bir odamning ikki yuzi muammo qilardi): endi har terminalda faqat bizning 357 kishi. Zaxira: `datalar/asosiy maktab/terminal_eduschool_royxati.txt`, `terminal_rasmlar/`.
- `AccessAlias` (migratsiya 0008): terminaldagi begona (eduschool) ID -> bizdagi Face ID; bir odam terminalda ikki marta turganda skan qaysi yozuv bilan kelsa ham to'g'ri odamga tushadi, oldingi egasiz voqealar ham bog'lanadi. `attach_terminal_faces` moslikdan taxallus yozadi: 93 avtomatik + 7 qo'lda.

## Kelish-ketish: «Ketdi» faqat chiqish xabarlari vaqtidan keyin (2026-11-29)
- Founder (Tibbiyot): tanaffusdagi chiqish skani ota-ona ilovasida «Ketdi» vaqti bo'lib qolardi. Endi `day_summaries`: `left` — faqat chiqish xabarlari vaqtidan (tashkilot sozlamasi, standart 16:00) keyingi chiqish skani; `out` — oxirgi chiqish (tanaffus ham). Kelgan vaqt darhol ko'rinadi.
- Ilova holati: tanaffusda chiqqan — «Tashqarida · HH:MM dan» (kechqurun ham, 16:00 dan keyin chiqish skani bo'lmasa); 16:00 dan keyin chiqqan — «Uyga ketdi · HH:MM». Kelish-ketish tarixi (ilova va panel) shu qoidada. Telegram «chiqdi» xabari avvaldan 16:00 dan keyin yuboriladi; bot «Bugun» javobi ham shu qoidada.

## Ilova ikonkasi: «Dark liquid glass» (2026-11-28)
- Founder tanlovi: qorong'i shisha fonda 4 rangli belgi (yuqoridan yumshoq nur va yaltiroq, chekka nuri, logo ostida soya va rangli nur). Koddan yasaladi: `python tools/brand/make_app_icon.py` (fon chetigacha to'liq — iOS/Android o'zi burchaklaydi; maskable variantda logo xavfsiz zona ichida). 1024 px nusxa: `static/brand/logo/spetion-ilova-ikonka-1024.png`. Ochilish ekrani foni qorong'i, `?v=4`.

## Ota-ona ilovasi: dars jadvalida sanalar (2026-11-28)
- Kun tugmalarida kun nomi o'rniga sana (Du 30.11, Se 01.12 …), sarlavha ostida hafta oralig'i («30-noyabr – 5-dekabr»). Yakshanba kuni keyingi hafta ko'rsatiladi (taomnoma bilan bir xil hafta). Ustoz ilovasining «Hafta» bo'limida sanalar oldindan bor edi.

## Asosiy maktab: dars jadvali kiritildi (2026-11-28)
- Yangi buyruq `import_school_schedule --branch N --file <jadval.xlsx> [--pay-sheet <to'lov jadvali>] [--dry-run]` (`academics/school_schedule_import.py`): ruscha «Расписание Классов» varag'i (5 kun × 9 soat). Fanlar o'zbekchaga (Математика -> Matematika, Урок Будущего -> Kelajak darsi ...), ustoz ismi kirill -> lotin qilib filial ustozlaridan topiladi, «Кл. руководитель» — to'lov jadvalidagi sinf rahbari, «Вакант» — ustozsiz, «ОБЕД» — dars emas. Qayta yuklansa eski darslar nofaol qilinadi (davomat tarixi qoladi).
- Sinflar: 1-A/B/V/G -> 1-Red/White/Green/Blue; 2..7 A -> Red, B -> Blue, 5-V -> 5-Green; 8-A -> 8-9-Huquq, 8-B -> 8-Red, 8-V -> 8-Blue, 8-G -> 8-Ingliz, 8-D -> 8-Med rus; 10-A/B/V -> 10-Huquq/Matem/Ingliz.
- my.spetion.uz: 1000 dars, 25 sinf, 20 fan, 47 ustozdan 46 tasi topildi. Abdullayeva Xilola (Mental arifmetika, 1-sinflar, 8 dars) ustoz sifatida ochildi — telefoni dushanba. Ustozsiz: 8-Ingliz va 8-Med rus «Kelajak darsi» (sinf rahbari yo'q). Zaxira: `/var/backups/erp/erp-before-schedule-20261128.dump`.
- Ustozlar rasmlari: «Teacher.jpg» — Tursunboyev Faxriddin (25 / 47). «Ra'no Madaminova», «Yakubova Nigora» — Tibbiyot ustozlari (Tibbiyot ko'chirilganda).

## Ilova ikonkasi: 4 rangli belgi (2026-11-28)
- O'rnatilgan ilova (PWA) va iPhone ikonkasi: gradientli, chetlari qirqilgan belgi o'rniga oq fonda 4 rangli Spetion belgisining o'zi (`static/brand/icon-*.png`, `apple-touch-icon.png`). Android doira/qirqishida ham to'liq ko'rinadi (maskable — xavfsiz zona ichida). Ochilish ekrani foni oq. Manzilga `?v=3` — telefon yangi ikonkani oladi.

## Asosiy maktab: ustozlar rasmlari (2026-11-28)
- `datalar/asosiy maktab/ustozlar rasmi` (29 fayl) — fayl nomi bo'yicha 24 ustozga rasm biriktirildi (ikki nusxalilardan yangisi). Ustozlar: 24 / 47 rasmli. Egasi topilmadi: «Teacher.jpg», «Ra'no Madaminova», «Yakubova Nigora» (xodimlar ro'yxatida yo'q). «Yuldasheva D» -> Yuldasheva Dilafruz.

## Asosiy maktab: o'quvchi rasmlari Telegram guruhidan (2026-11-28)
- Yangi buyruq `attach_telegram_photos --branch N --export <ChatExport papkasi> [--replace] [--dry-run]` (`accounts/telegram_photos.py`): Telegram Desktop eksportidagi rasm + izoh («Familiya Ism / 7b uzb») bo'yicha o'quvchiga biriktiradi. Yozilish farqlari (h/x, o/a, jon/jan, -bek/-xon, «qizi/o'g'li», kirill) hisobga olinadi; familiya ham, ism ham alohida mos bo'lishi shart; sinf raqami va harfi (r/b/w/g) teng nomzodlarni ajratadi. Shubhali moslik biriktirilmaydi.
- my.spetion.uz: 370 rasmdan 293 o'quvchiga biriktirildi (Face ID bilan). Founder tasdig'idan keyin yana 12 ta qo'shildi: jami 305 / 415, rasmsiz 110 (ro'yxat: datalar/asosiy maktab/rasmsizlar_dushanba.txt). ~58 rasmning egasi to'lov jadvalida yo'q. Eksport serverdan o'chirildi. Zaxira: `/var/backups/erp/erp-before-photos-20261128.dump`.

## Asosiy maktab: xodimlar ro'yxati yangilandi, markaz filiali olib tashlandi (2026-11-28)
- Xato: yangi ustoz/xodim yaratilganda `org/signals.py` uni «birinchi filial»ga (O'quv markaz · 40-maktab) ham qo'shardi — Asosiy direktori panelda markazni ko'rgan. Import endi yangi xodimni faqat ko'rsatilgan filialda qoldiradi; serverda 60 xodimdan markaz filiali olib tashlandi.
- Xodimlarga ham birinchi parol — telefonning oxirgi 4 raqami (almashtirish shart): serverda paroli yo'q 16 xodimga qo'yildi (direktor kira oladi). Founder qarori bilan ota-onalarga ham shu qoida: import yangi ota-onaga oxirgi 4 raqamni qo'yadi, serverdagi ota-onalarga ham qo'yildi (Telegram orqali kirish o'zgarmadi). O'quvchilarda sayt paroli yo'q.
- Yangilangan ro'yxat: ism tuzatildi (Xoshimov Jahongir, No'monjonov Axrorbek), Solijanov Shaxzodga telefon, yangi ustozlar Xalikova Gulnora (ota-ona hisobi ustozga aylandi) va Odilbekov Ixtiyor (telefonsiz). Import qayta ishga tushirilganda shunday tuzatishlarni o'zi qiladi.
- Zaxira: `/var/backups/erp/erp-before-staff-update-20261128.dump`.

## ISUP 5.0 server: loyiha va prototip (2026-11-28)
- `docs/isup-server.md`: terminallarni binodagi kompyutersiz, to'g'ridan-to'g'ri serverdan boshqarish rejasi (eduschool.uz kabi). Tanlov — Hikvision'ning rasmiy ISUP SDK (Linux x64) ustida kichik Python shlyuzi (`isup-gateway`, systemd); ochiq kodli muqobillar ko'rib chiqildi va yaroqsiz deb topildi. Portlar (7660 CMS, 7663 alarm, 443 faceURL), xavfsizlik, Django bilan aloqa, har terminalni o'tkazish va qaytarish tartibi, bosqichlar (≈ 10–13 ish kuni), founder qo'lda qiladigan ishlar.
- Prototip `tools/isup_server/` (SDK'siz): qurilmalar ro'yxati va ISUP kalitlari, hodisalarni mavjud `/api/access/hikvision/<token>/` ga yuborish (navbat bilan), ISAPI-over-ISUP mijozi (`access.hikvision.Client` bilan bir xil usullar, yuz `faceURL` bilan), bir martalik rasm manzillari, ichki API, soxta backend. 24 test (`python manage.py test tools.isup_server`). Ishlab chiqarishga hech narsa qo'yilmadi.

## Asosiy maktab: to'lovlar, chegirmalar va grantlar kiritildi (2026-11-28)
- `import_pay_sheet --payments` (`billing/pay_sheet_history.py`), founder qoidalari: badal 2 000 000; kam yozilgani shaxsiy chegirma (10/35/25/30/19/20/5%); «Grand» — choraklik imtihon 1-o'rni, noyabr–dekabr 100%; «Free» — muddatsiz 100% (panelda olib tashlash mumkin); «1300000(bol)» — kasal oy summasi; «tibbiyot» — Tibbiyotga o'tgan: shu oydan hisob bekor, o'quvchi chiqarildi; «Yozda», «bol-y», «spravka» va tushunarsiz belgilar ko'rib chiqish ro'yxatiga.
- my.spetion.uz: 880 to'lov (1 614 800 000 so'm), 1256 oylik hisob (sentabr–noyabr), 170 chegirma, 22 grant, 1 Free, 5 o'quvchi Tibbiyotga o'tgan. Excel sana raqamlari (46346) to'lov deb olinmaydi.
- O'quvchi ismlari: kirill -> lotin, BOSH HARF -> oddiy (35 ta). Asoschi hisobi: Sherzod Mahammadjanov.
- Ko'rib chiqish ro'yxati: `datalar/asosiy maktab/korib_chiqish.txt` (30 holat). Zaxira: `/var/backups/erp/erp-before-asosiy-payments-20261128.dump`.

## Asosiy maktab: o'quvchilar va xodimlar kiritildi (2026-11-28)
- Yangi buyruq `import_pay_sheet --branch N --staff X.xlsx --students Y.xlsx [--dry-run]`: maktabning to'lov jadvali (har sinf alohida varaq) va xodimlar ro'yxati. Avval xodimlar — farzandi shu maktabda o'qiydigan ustoz bitta hisobda ham ota-ona bo'ladi. Qayta ishga tushirsa takrorlanmaydi.
- my.spetion.uz ga: 25 sinf, 420 o'quvchi (Face ID bilan), 495 ota-ona (Telefon 1 va 2; aka-uka bitta ota-onada), 45 ustoz (boshlang'ich parol — telefonning oxirgi 4 raqami, almashtirish shart), 16 boshqa xodim (Direktor panelga kiradi, qolganlari kirmaydi).
- Kiritilmadi (founder javobi kutilmoqda): oylik badal, chegirmalar, sentabr–noyabr to'lovlari, dars jadvali. Asosiy maktab oylik narxi vaqtincha 0 — noto'g'ri qarz yozilmasin. «Asoschi» qatori o'tkazib yuborildi; 24 o'quvchi telefonsiz.
- Zaxira: `/var/backups/erp/erp-before-asosiy-import-20261128.dump`.

## my.spetion.uz: sinov ma'lumotlari o'chirildi (2026-11-28)
- Hamma mock ma'lumot o'chirildi: 64 foydalanuvchi (48 o'quvchi, ustozlar, xodimlar, ota-ona), guruh, fan, dars, davomat, baho, uy vazifa, e'lon, to'lov, xarajat, oylik, menyu va taomlar, galereya, terminallar va voqealar, faoliyat jurnali, sessiyalar.
- Qoldi: 4 tashkilot, 7 filial (sozlamalari bilan), 9 lavozim. Yangi egasi hisobi `asoschi` (birinchi kirishda parol almashtiriladi).
- Oldin zaxira: `/var/backups/erp/erp-before-mock-wipe-20261128.dump` (pg_dump). Bo'sh bazada 58 panel sahifasi har filialda tekshirildi.

## Agent v0.1.1: terminallar kameralardan ajratiladi (2026-11-28)
- Asosiy maktab tarmog'ida SADP 60 ta Hikvision qurilma topdi (4 terminal + kamera/registratorlar). `DeviceType` raqam kodi (852140) bo'lgani uchun ro'yxatda farqlab bo'lmasdi.
- Model endi seriya raqamidan olinadi (`DS-K1T341CM…` → `DS-K1T341CM`); biriktirish oynasida faqat `DS-K…` (kirish nazorati) qurilmalari, IP tartibida; kameralar soni yozib qo'yiladi.

## Binodagi agent — 2-bosqich: Windows dasturi (2026-11-27)
- **`SpetionAgent.exe`** (`tools/spetion_agent/`, yo'riqnoma `tools/spetion_agent/README.md`): ulash kodi bilan filialga bog'lanadi; tarmoqdagi Hikvision terminallarini o'zi topadi (SADP, parolsiz; bo'lmasa IP qo'lda) va panel terminallariga biriktiriladi; terminal paroli bir marta kiritiladi.
- Fonda ishlaydi (soat yonida ikonka), Windows bilan birga ishga tushadi, bitta nusxa. Har daqiqa heartbeat; filial izi o'zgarsa — sync; xato bo'lsa 30 daqiqada qayta; IP o'zgarsa MAC bo'yicha topadi.
- Kalit va parol DPAPI bilan shifrlangan. Jurnal `%LOCALAPPDATA%\SpetionAgent\agent.log`.
- **O'zini yangilaydi:** server `/api/access/agent/release/` (versiya + sha256); `deploy/droplet/push_agent.sh` bilan yangi versiya joylanadi. Panel → Qurilmalar: «Agentni yuklab olish».
- Imzosiz (birinchi ishga tushirishda Windows ogohlantiradi — «Baribir ishga tushirish»).

## Binodagi agent — 1-bosqich: server tomoni (2026-11-27)
- Reja: 20 terminal, 8 bino (Tibbiyot 4, Asosiy maktab 4, Bog'cha 2, Markaz 2 + 4 filial × 2). Har binoda bitta agent (Windows, fonda) o'sha binodagi terminallarga rasm yuboradi. Agent dasturi — 2-bosqich.
- **Ulash kodi:** panel → Qurilmalar → «Ulash kodi olish» (filial tanlanadi). 8 raqamli kod, 24 soat, bir marta ishlaydi, bir marta ko'rsatiladi; bazada faqat xeshi. Agent kodni kiritib **filial kalitini** oladi (`POST /api/access/agent/pair/`, IP bo'yicha soatiga 10 urinish).
- **Filial kaliti** faqat o'z filialining terminallari, ro'yxati va rasmlarini ko'radi (boshqa filial — 404). Bazada sha256. Paneldan «Uzish» — darhol ishlamay qoladi. Umumiy `FACE_AGENT_TOKEN` faqat server administratori uchun qoladi. `tools/push_faces.py` filial kaliti bilan ham ishlaydi.
- **Heartbeat** (`POST /api/access/agent/heartbeat/`, har daqiqa): agent terminallar holatini yuboradi (IP, MAC, onlayn, terminaldagi odam/yuz soni, xato); javobda filialning qisqa **izi** — kim va qaysi rasm (rasm fayllari o'qilmaydi). Iz o'zgarsa agent sync qiladi.
- **Panel → Qurilmalar:** «Binodagi kompyuterlar (agent)» — onlayn/aloqa yo'q, oxirgi aloqa, versiya, «Uzish». Har terminal qatorida agent ko'rgan IP, terminaldagi odam/yuz soni. Server to'g'ridan-to'g'ri yeta olmaydigan terminallarda «Tekshirish/Yuborish» tugmalari yashirildi.
- **Ogohlantirish:** `manage.py check_agents` (cron, har 10 daqiqa, Du–Sh 09:00–17:00): agent 30 daqiqa aloqaga chiqmasa — bir marta xabar, qayta ulansa — xabar (ALERT chat + Telegram'ga ulangan founder).
- Tuzatildi: xodim rasmini yuklash/o'chirish xato berardi (`_staff_user` chaqiruvi). Cron'dagi `generate_recurring_expenses` `.env` ni o'qimasdi — endi o'qiydi (`setup.sh`).

## Terminallarga rasm yuborish — yangi server uchun (2026-11-26)
- `tools/push_faces.py` qayta yozildi: baza nusxasi (sqlite) o'rniga **server API** bilan ishlaydi — kimni qaysi terminalga yuborish kerak, rasmlar, natija (`access/agent.py`: `/api/access/agent/devices|manifest|photo|report/`, kalit `FACE_AGENT_TOKEN`). Natija serverga yoziladi: panel «Qurilmalar»da «yuborilishi kerak» soni va oxirgi sync izohi endi to'g'ri. Nofaol/rasmi olingan odam `sync` da terminaldan o'chadi. Maktab kompyuterida faqat Python + `requests` kerak (Django shart emas).
- Eski usul ko'chirishgacha `tools/push_faces_sqlite.py` da. `docs/terminallar.md` va yo'riqnoma yangilandi.

## spetion.uz landing — yangi dizayn (2026-11-26, founder tasdiqladi)
- `landing/` (repoga olindi). Bo'limlar: hero (til markazidan — butun ta'lim oilasigacha), statistika, **Spetion oilasi** (til markazi, Spetion School, tibbiyot maktabi, bog'cha — har biri o'z rangida), tarix (4 bosqich), nega Spetion, **My Spetion** (ota-ona nimalarni ko'radi, telefon maketi, kirish tugmasi), asoschi, Instagram. Login va panel bilan bir uslub (aurora, shisha kartalar), yorug'/qorong'i, telefon. SEO: description, canonical, Open Graph, JSON-LD (EducationalOrganization).
- Joylandi: https://spetion.uz/. Eski sahifa zaxirasi serverda `/root/backups/spetion-landing-index-before-redesign-20261126.html`.

## Founder paneli: «Rahbariyat» rejimi va rahbariyatga xabar (2026-11-26)
- **Ixcham menyu** (founder, «Hammasi» tanlanganda): Raqamlar, Rahbariyatga xabar, **Tashkilotlar** (har biri — bosilsa shu tashkilot ichiga kiradi), Moliya (xarajat, oylik), Sozlamalar (tashkilot va brend, xodimlar, lavozimlar, jurnal). O'quvchilar, ota-onalar, jadval, sinflar, to'lovlar, e'lonlar, taomnoma, galereya, qurilmalar, exam bog'lash — faqat tashkilot ichida; u yerda tepada «‹ Rahbariyat» qaytish. Telefonda: Raqamlar · Xabarlar · Tashkilotlar · Xarajatlar · Ko'proq.
- **Rahbariyatga xabar** (`/panel/xabarlar/`): founder bir yoki bir nechta rahbarni lavozim bo'yicha guruhlangan ro'yxatdan tanlab yozadi (qidiruv, butun lavozimni belgilash). Xabar panelda va Telegram'da; a'zolar javob yozadi (yozishma); founder kim qachon o'qiganini ko'radi. Founder quyi xodimlarga ismi bilan emas, «Rahbariyat» bo'lib ko'rinadi. Faqat a'zolar ko'radi; yozishmani faqat founder ochadi. Menyuda o'qilmaganlar soni.
- **Xodimlar ham Telegram botga ulanadi** (telefon raqami orqali) — rahbariyat xabarlari kelishi uchun. Avval faqat ota-onalar ulanardi.
- Founder raqamlar sahifasida «Kundalik ish paneli» o'rniga «Rahbariyatga yozish».

## Production tayyorgarligi: my.spetion.uz (2026-11-26)
- **Qidiruv tizimlari tasdiqlandi (kodlar serverda):** Google (meta teg va `/google74e779e242cab715.html`), Yandex (meta teg). **spetion.uz** landing sahifasida (eski VPS, `/var/www/spetion-landing/index.html`, zaxira `/root/backups/spetion-landing-index-20261126.html`) sarlavhadagi Instagram tugmasi o'rniga «My Spetion» tugmasi va pastki qismda «My Spetion — kirish» havolasi.
- **Panel va ilova ko'rinishi:** tibbiyotga xos «+» naqsh olib tashlandi; fonda tashkilot rangidagi sekin harakatlanuvchi aurora (faqat transform — telefonni qiynamaydi; harakatni kamaytirish hurmat qilinadi) va nozik donadorlik. Yon menyuda rangli nur. Statistika kartalarida xira dog' o'rniga yuqori chetda rangli chiziq, raqamlar kattaroq. Yorliqlar (badge) bir qatorda.
- **Yangi ikonka:** brauzer tabi, telefon ekrani (PWA) va Apple uchun — to'q fonda «quyosh» belgisi, tashkilotlar ranglaridagi gradient (`static/brand/`, `tools/make_brand_icons.py` bilan qayta yasaladi). Havola ulashilganda chiqadigan rasm (`og.png`).
- **SEO:** `my.spetion.uz/` kirmagan foydalanuvchiga kirish sahifasini 200 bilan ko'rsatadi (yo'naltirish emas). Sarlavha «My Spetion — …», description, canonical, Open Graph, JSON-LD (WebSite, Organization, SoftwareApplication). `robots.txt` (ichki sahifalar yopiq; sinov/eski manzillarda hammasi yopiq), `sitemap.xml`. Ichki sahifalarda `noindex`. Google / Bing / Yandex tasdiqlash kodlari `.env` dan (`GOOGLE_SITE_VERIFICATION`, `BING_SITE_VERIFICATION`, `YANDEX_VERIFICATION`).
- **Login sahifasi yangilandi:** tibbiyot maktabiga bog'liq «+» belgisi va fon naqshi olib tashlandi. Neytral Spetion brendi; fonda tashkilotlar ranglaridagi sekin harakatlanuvchi aurora (harakatni kamaytirish sozlamasi hurmat qilinadi). Katta ekranda chapda shior va tashkilotlar, o'ngda shisha karta; telefonda logo, tashkilotlar va karta. «Telefon raqam yoki login», kirish tugmasida yuklanish holati, xato xabari silkinadi, «Parolni unutdingizmi?» yig'ma. Yorug' va qorong'i rejim.
- **my.spetion.uz** — yagona tizim manzili (SSL). Server 2 CPU / 2 GB: gunicorn 3 worker. med-new.spetion.uz sinov manzili sifatida qoladi.
- **Galereyaga ko'p rasm:** nginx 12 MB chegarasi bir yo'la bir nechta telefon rasmini rad etardi — galereya yo'llarida 400 MB / 300 s; JPEG kichraytirib o'qiladi (tezroq, kam xotira).
- **Qurilma qo'shishda filial tanlanadi** (avval qo'shgan xodimning birinchi filialiga tushardi — founder boshqa tashkilot uchun qo'shsa xato filial). Sozlash sahifasida terminal uchun aniq ko'rsatma (Host, HTTPS, 443, URL, JSON).
- **Telegram «Batafsil» tugmasi** hozircha med.spetion.uz da qoladi (ota-onalar ishlatmoqda); ko'chirish kuni `.env` da `SITE_URL` o'zgaradi.
- `deploy/droplet/nginx-med-legacy.conf`: ko'chirish kuni med.spetion.uz — terminal voqealari (`/api/access/`) va Telegram webhook to'g'ridan-to'g'ri qabul qilinadi (terminallarni qayta sozlash shart emas), qolgan sahifalar my.spetion.uz ga 301.
- **`docs/terminallar-yoriqnoma.md`** — terminal sozlovchi uchun: ko'chirish kuni tekshiruv, yangi terminal ulash (panel → token → HTTP Listening), muammolar jadvali.

## Taqdimotdan keyingi takliflar (2026-11-26)
- **Tarbiyachi telefondan yuklaydi:** ustoz ilovasida «Rasmlar» tugmasi (faqat bog'cha guruhi bor ustozda). `/ustoz/galereya/`: albom ochish, rasmni tanlash yoki suratga olish, rasmdagi bolalarni belgilash — faqat o'z guruhlari. Guruh tarbiyachisi o'z albomidagi rasmlarni ko'radi.
- **Telegram xabari:** belgilar saqlangach har yangi belgilangan bolaning ota-onasiga: «📸 Bobur — «Kuzgi sayr» (Quyoshcha): 2 ta yangi rasm», «Batafsil» — ilovadagi «Rasmlar». Bir albom bo'yicha bolaga bitta xabar (`GalleryNotice`), qayta saqlashda takrorlanmaydi.
- **«Fotograf» lavozimi** (`panel.0011`): faqat galereya — bog'chada rasmga olib ota-onalarga tarqatadigan xodim uchun. Qaysi bog'cha/filial — «Ish filiallari».
- **Bog'cha galereyasi** (yangi `gallery` ilovasi, «Galereya» menyusi, ruxsat `gallery.view` / `gallery.manage`): albom (guruh, nomi, sana) va bir yo'la 60 tagacha rasm. Rasmlar 1600 px gacha kichraytiriladi, eskizi 480 px. Har rasm tagida guruh bolalari — kim borligi belgilanadi («Hammasi» / «Hech kim» tugmalari). **Ota-ona ilovasida «Rasmlar» yorlig'i — faqat o'z farzandi belgilangan rasmlar**; belgilanmagan rasm hech bir ota-onaga ko'rinmaydi (fayl ham 404). Fayllar ochiq emas, ruxsat tekshiradigan view orqali beriladi. Modul tashkilot sozlamasida yoqiladi (bog'chada avtomatik yoqildi). Ruxsat Maktab egasi, Direktor, Filial rahbari lavozimlariga va ulardagi xodimlarga qo'shildi (migratsiya `panel.0010`).
- **O'quv markazda guruhdan-guruhga o'tkazish — faqat filial rahbari** (yangi ruxsat `students.move`; Direktor andozasida yo'q). Ruxsatsiz xodimda o'quvchi tahririda guruh maydoni qulflangan. Maktab va bog'chada sinf o'zgartirish avvalgidek oddiy tahrir. Guruhsiz o'quvchini guruhga qo'shish hammaga ochiq. Jurnalda «O'quvchini boshqa guruhga o'tkazdi».
- **Avans summasi qo'lda:** foiz olib tashlandi (`org.0006`). Hisobchi yoki rahbar «Avans» tugmasida summani o'zi yozadi. Oyliklar sahifasidagi avans kartasi: berilgan summa, necha kishi olgan, necha kishi hali olmagan. Eslatma: «N kishi hali avans olmagan». Sozlamada faqat avans kuni qoldi.

## «Filial rahbari» lavozimi (2026-11-23)
- Yangi lavozim andozasi (migratsiya `panel.0008`): o'z filialida kundalik boshqaruv — o'quvchi, ustoz, ota-ona, sinf, jadval, to'lov qabul qilish, qarzdorlar, kunlik nazorat, terminallar, e'lonlar, taomnoma, xodimlar ro'yxatini ko'rish. **Yo'q:** xodim qo'shish/ruxsat, xarajat va oyliklar, narx va chegirmalar, to'lovni bekor qilish, faoliyat jurnali, exam bog'lash.
- Qaysi filial — xodim qo'shishda «Ish filiallari»da bitta filial belgilanadi; boshqa filiallar unga ko'rinmaydi, yangi filial ham avtomatik qo'shilmaydi.
- Sinov serverida: «Filial rahbari» (Markaz · Apteka) — +998 90 111-00-08.

## Yangi filial avtomatik biriktiriladi (2026-11-23)
- Founder yangi filial qo'shganda u tashkilotning **hamma filialiga biriktirilgan panel xodimlariga** (markaz direktori, hisobchi...) o'zi qo'shiladi. Bitta filialda ishlaydigan xodim (filial rahbari, reception) va ustozlarga qo'shilmaydi. Tashkilotda oldin bitta filial bo'lsa hech kim avtomatik qo'shilmaydi. Kimlarga qo'shilgani xabarda va jurnalda.

## Oylik: kiritish, avans va yakuniy hisob (2026-11-23, hisobchi fikri)
- **Qo'shishda oylik:** «Ustoz qo'shish» va «Xodim qo'shish» formalarida «Oylik ish haqi» bloki — qat'iy oylik (so'm) yoki foiz (o'quvchilar to'lovidan), yoki «keyin kiritiladi». Faqat oylik ruxsati borlarga (founder, hisobchi) chiqadi; direktor ustoz qo'shsa blok o'rnida «oylikni hisobchi kiritadi» yoziladi. Bir nechta filial belgilansa: foiz — hammasiga, qat'iy oylik — birinchi filialga.
- **Kartada «Oylik» bloki** (ustoz va xodim sahifasi, `payroll.view` bo'lsa): amaldagi oylik, shu oy avansi va yakuniy hisob holati; «Oylikni o'zgartirish» → bitta odamning oylik sahifasi (o'zgartirish «qaysi oydan» bilan, eski oylar o'zgarmaydi; tarix).
- **«Xodimlar oyligi»** (avvalgi «Oylik qoidalari» o'rniga): filialdagi hamma ustoz va xodim, oyligi belgilanmaganlar tepada. Founder ro'yxatda yo'q.
- **Avans va yakuniy hisob:** tashkilot bo'yicha sozlama — avans kuni (standart 15) va foizi (standart 50%, minggacha yaxlitlanadi); yakuniy hisob — oyning oxirgi kuni. Oyliklar sahifasida ikki karta: sana, «N kun qoldi / o'tdi», reja, to'langan, to'lanmagan. Jadvalda «Avans» ustuni va «Avans» tugmasi (summa va tur oldindan to'ldiriladi).
- Joriy oy hisobi sahifa ochilganda o'zi yangilanadi («Qayta hisoblash» tugmasi qoldi). Oyligi belgilanmaganlar soni ogohlantirishda.
- **Eslatma:** avansdan 3 kun oldin va oyning oxirgi 3 kunida (o'tgan oy qoldig'i — keyingi oyning 1–10 kunlari) bosh sahifada va founder «Raqamlar»ida: «Avans · 15-noyabr (2 kun qoldi) — 12 kishiga … so'm to'lanmagan».

## Founder ko'rinmaydi; tashkilot va filial qo'shish — faqat founder (2026-11-23)
- **Founder hech kimga ko'rinmaydi:** «maktab egasi» va texnik admin boshqa xodimlarning «Xodimlar» ro'yxatida, sonida va kartasida yo'q (kartasi 404); ular qilgan ishlar «Faoliyat jurnali»da va xodim kartasidagi «Oxirgi o'zgarishlar»da quyi xodimlarga umuman ko'rsatilmaydi. Founderlar bir-birini va hamma yozuvni ko'radi.
- **Filial qo'shish** («Tashkilot va brend» → «Filiallar»): nomi, manzili, telefoni; mavjud filialni qayta nomlash. Tashkilot ichida nom takrorlanmaydi.
- **Yangi tashkilot qo'shish** («Yangi tashkilot»): nomi, qisqa nomi, turi (maktab / bog'cha / o'quv markaz), rangi, taomnoma, birinchi filial. Saqlangach ish maydonida tanlanadi.
- Ikkalasi **faqat founder** uchun (markaz direktori yoki «Tashkilot sozlamasi» ruxsati bor xodim ham qila olmaydi — 403). Jurnalga yoziladi.
- **«Tashkilot va brend» sahifasi butunlay faqat founderda** (nomi, rangi, modullar, filiallar): boshqa xodimlarning menyusidan olib tashlandi, sahifa ularga 403. `org.settings` ruxsati endi faqat «Exam bilan bog'lash» uchun.

## Filial darajasidagi ko'rinish (2026-11-23)
- **Filial kartalari:** ish maydoni bitta tashkilotni, lekin bir nechta filialni qamrasa (markaz direktori 3–5 filial bilan, yoki founder «Markaz»ni tanlaganda), har bo'lim avval **filial kartalarini** ko'rsatadi: o'quvchilar, ustozlar, xodimlar, ota-onalar, sinflar, dars jadvali, terminallar, to'lovlar (shu oy tushumi), xarajatlar va oyliklar (ruxsat bo'lsa), e'lonlar. Karta bosilsa o'sha filial tanlanadi. Bir nechta tashkilot bo'lsa — avvalgidek tashkilot kartalari (`panel/hubs.py`: `hub_level`, `counts`). Ikki filialda ishlaydigan odam «jami»da bir marta sanaladi.
- **Bosh sahifada «Filiallar bo'yicha» jadvali** (bir nechta filial/tashkilot bilan ishlaydigan xodimlar uchun): o'quvchilar, bugun kelganlar, shu oy tushumi va (ruxsat bo'lsa) xarajati; qator bosilsa filial tanlanadi.
- Ish maydoni nomi: bitta tashkilotli xodimda «Markaz · barcha filiallar».
- Sinov ma'lumoti: `seed_mock_center` — markazga «Filial 2 (Chilonzor)», «Filial 3 (Yunusobod)» (guruh, o'quvchi, to'lov, ustoz, terminal, xarajat) va «Markaz direktori» (+998 90 111-00-07).
- Lavozimlar (Direktor, Hisobchi...) — umumiy andoza (ruxsatlar to'plami); qaysi tashkilot/filialni ko'rishi xodimning ish filiallari bilan belgilanadi.

## Xodim va ustoz qo'shish: filial va parol (2026-11-23)
- **Xato:** Tibbiyot uchun qo'shilgan direktor Bog'chaga ham tushib qolgan edi. Sabab: yangi xodim yaratuvchining joriy «Ish maydoni»ga (o'sha payt Bog'cha) biriktirilardi, ustiga avtomatik «asosiy filial» (Tibbiyot) qo'shilardi; formada filial tanlovi yo'q edi.
- **Tuzatildi:** «Xodim qo'shish» va «Ustoz qo'shish» formalarida majburiy **«Ish filiallari»** (tashkilotlar bo'yicha katakchalar). Joriy ish maydoni oldindan belgilanadi, lekin ko'rinib turadi; tahrirlovchining bitta filiali bo'lsa — o'zi tanlanadi. Yangi odam faqat belgilangan filiallarga tushadi (avtomatik filial qo'shilmaydi). Yangi odam joriy ish maydonida ko'rinmasa, ish maydoni uning tashkilotiga o'tadi (aks holda saqlangach sahifa «topilmadi» bo'lardi).
- **Parol qoidasi hamma uchun bir xil:** login — telefon, boshlang'ich parol — telefonning oxirgi 4 raqami, birinchi kirishda yangi parol qo'yiladi. Endi xodimlar (direktor, hisobchi...) uchun ham (avval tasodifiy bir martalik parol edi); xodim sahifasidagi tugma — «Parolni tiklash (oxirgi 4 raqam)». Telefon kiritilmagan bo'lsa — bir martalik parol.
- Sinov serveridagi yangi direktordan ortiqcha Bog'cha filiali olib tashlandi.

## Ustoz sahifasi: tashkilot bo'yicha (2026-11-23, founder fikrlari)
- **Faqat o'z tashkilotlari:** ustoz sahifasi avval tizimdagi BARCHA darslarni yuklardi (markaz ustozi tibbiyot sinflarini ham ko'rardi). Endi faqat ustozning filiallari va dars beradigan guruhlari tashkilotlari (`journal/teacher_data.py`). Davomat holati API'si ham faqat o'z darslari bo'yicha.
- **«Sinflar»:** maktab va bog'chada — o'z filialining barcha sinflari jadvali; o'quv markazda — faqat o'z guruhlari, «Guruhlarim» ko'rinishida: har guruh qaysi kunlari, soat nechadan nechagacha («Du, Ch, Ju · 08:00–10:00»; ketma-ket darslar bitta oraliq bo'lib birlashadi). Faqat markazda ishlaydigan ustozda tab nomi «Guruhlar».
- **Bir nechta tashkilotda ishlasa:** «Bugun» va «Hafta»da darslar tashkilot bo'yicha alohida bloklarda (rangli nuqta bilan), «Hozir» kartasida tashkilot nomi, «Sinflar»da tashkilot tanlagichi; turli filialda bir xil nomli sinflar filial nomi bilan.
- **Taomnoma dars jadvali ichida** (ota-ona sahifasidagidek): tushlik va yengil tushlik «Bugun», «Hafta» va «Sinflar» ro'yxatlarida o'z soatida qisqa qator («Menyu»), bosilsa taomlar rasmi bilan batafsil oyna. Boshqa haftaga o'tilganda o'sha hafta taomnomasi yuklanadi (`/ustoz/api/taomnoma/`). Alohida taomnoma kartasi olib tashlandi.
- **Tashkilot tanlansa butun sahifa rangi o'zgaradi:** bir nechta tashkilotda ishlaydigan ustozda «Hammasi / Asosiy maktab / Markaz» tanlagichi («Bugun», «Hafta»), «Sinflar»dagi tanlov ham umumiy; tanlov eslab qolinadi; `theme-color` ham yangilanadi.
- **Ustoz rasmi** (terminal uchun olingan yuz rasmi) salomlashuv qatorida va profil tugmasida; rasm yuklanmagan bo'lsa bosh harflar.
- **Kun/tun tugmasi profil yonida** — barcha rollar: ota-ona, o'quvchi, ustoz (yuqori panel) va boshqaruv paneli (telefonda ham sarlavha yonida; avval faqat «Ko'proq» ichida edi). Profil tugmasida rasm bo'lsa — rasm.
- Ustoz sahifasidagi qattiq yashil rang tashkilot rangiga o'tkazildi.

## Tashqi zaxira: Telegram (2026-11-23)
- `spetion-tg-backup`: har kecha zaxira @spetion_robot orqali founder Telegramiga yuboriladi — ERP va exam bazalari har kuni, fayllar yakshanba to'liq / boshqa kunlari o'zgarganlari. GPG (AES-256) bilan shifrlangan, 45 MB lik qismlarga bo'linadi, hashtaglar bilan (`#zaxira #erp #d2026_11_23`). Shifrlash → bo'lish → birlashtirish → ochish → `pg_restore` sinovi o'tdi.
- Server ogohlantirishlari va 500 xatolar ham shu chatga keladi (droplet `.env` da `ALERT_BOT_TOKEN`, `ALERT_CHAT_ID`; asosiy `BOT_TOKEN` droplet'ga qo'yilmadi — med.spetion.uz bot webhook'iga tegmaslik uchun).
- Healthcheck: Telegram nusxasi 26 soatdan eski bo'lsa ogohlantiradi.

## Ishonchlilik va ko'p tashkilot kamchiliklari (2026-11-23)
- **Zaxira nusxa tuzatildi:** fayllar arxivi noto'g'ri papkani (`/var/www/erp/media`, bo'sh) olardi — taom/yuz rasmlari va cheklar zaxiraga tushmasdi. Endi `/var/www/erp/app/media` (+ exam storage). Har nusxa `pg_restore -l` bilan tekshiriladi; vaqt 02:30 Toshkent (21:30 UTC; avval 07:30 Toshkent — dars vaqtida edi). rclone'da `spetion-offsite` sozlansa, tashqariga ham nusxa ko'chiriladi.
- **Haftalik tiklash sinovi** (`spetion-restore-test`, yakshanba): oxirgi ERP nusxasi vaqtinchalik bazaga tiklanadi, o'quvchi/foydalanuvchi/to'lov sanaladi, natija `RESTORE_TEST` ga. Birinchi sinov: OK (24 o'quvchi, 35 foydalanuvchi, 57 to'lov).
- **Monitoring** (`spetion-healthcheck`, har 5 daqiqa): ERP va exam javobi, disk, xotira, zaxira yangiligi (26 soat), tiklash sinovi. Holat o'zgarganda (muammo / tuzaldi) Telegramga xabar; qisqa uzilishlar (yangilanishda qayta ishga tushish) ikki tekshiruvda takrorlansagina hisoblanadi. Sozlama: `/root/.spetion-alert` (`ALERT_BOT_TOKEN`, `ALERT_CHAT_ID`).
- **Xatolar jurnali va Telegram:** `LOGGING` sozlandi (journald), 500 xatolar Telegramga (`config/alerts.py`; bir xil xato 10 daqiqada bir marta, shaxsiy ma'lumotsiz). `.env`: `ALERT_CHAT_ID` (va ixtiyoriy `ALERT_BOT_TOKEN`).
- **Xavfsizlik sarlavhalari:** HSTS (30 kun, subdomenlarsiz), `Referrer-Policy: same-origin`.
- **Chiqish xabari vaqti tashkilot bo'yicha** (`Organization.leave_notify_from`; bo'sh bo'lsa umumiy). Panel «Qurilmalar»: ish maydonida tashkilot tanlangan bo'lsa — o'sha tashkilot vaqti. Holat («Tashqarida»/«Ketdi»), Telegram xabarlari va `send_leave_notices` shunga qaraydi.
- **Yuz rasmlari filial bo'yicha:** `tools/push_faces.py` qurilmaga faqat o'z filialining odamlarini yuboradi (`terminals.json` da `"branch"`); filialsiz qurilma uchun ogohlantirish.
- **Telegram xabarlarida tashkilot nomi** («✅ Madina 08:12 da keldi · Tibbiyot»); «maktabga» so'zi bog'cha/markaz uchun noto'g'ri edi.
- **PWA nomi umumiy** «Spetion», o'rnatilgan ilova rangi foydalanuvchining tashkilotidan. Panel shrifti sahifani to'smaydi.
- Deploy tekshiruvi to'g'ri Host bilan (`/login/` 200) va exam `health` ni kutadi.

## Audit 1-bosqichi (2026-11-23)
Loyiha auditidan keyingi tez tuzatishlar (hisobot: claude.ai artifact «Spetion ERP auditi»).
- **Telefonda ish maydoni** (Kritik): telefonda yon menyu yashirin bo'lgani uchun tashkilotni almashtirib bo'lmas edi. Endi sarlavha ostida rangli chip («● Hammasi ⌄») va «Ko'proq» ichida «Ish maydoni» bandi; bosilsa pastdan tashkilot/filiallar varag'i ochiladi.
- **Xavfsiz standartlar:** `DEBUG` faqat `manage.py runserver` da (yoki `DEBUG=1` aniq berilsa) yoqiladi; serverda (gunicorn) `SECRET_KEY` bo'lmasa ilova ishga tushmaydi.
- **Guruh nomi filial ichida noyob:** turli tashkilotda bir xil «7-A» bo'lishi mumkin (`uniq_group_name_per_branch`). Excel import, jadval importi, o'quvchini qayta tiklash va panel formasi filial bo'yicha ishlaydi.
- **Ustoz va xodim filiallari panelda:** ustoz va xodim kartasida «Ish filiallari» — belgilash/olib tashlash. Tahrirlovchi faqat o'z ruxsatidagi filiallarni o'zgartiradi, qolganlari tegilmaydi; kamida bitta filial; o'zini o'zi o'zgartira olmaydi; jurnalga yoziladi.
- Vaqtga bog'liq test (15:40 dan oldin yiqilardi) qat'iy vaqt bilan tuzatildi; exam reposidagi seed tuzatishi commit qilindi.

## 2026-11-22 (exam integratsiyasi)

## Ish maydoni (workspace) va tushunarli founder sahifasi (2026-11-22)
- **Ish maydoni tanlagichi** (panel chap menyusi): Hammasi / tashkilot / filial. Tanlov sessiyada saqlanadi va panelning HAMMA ro'yxati va hisobotiga o'zi qo'llanadi (`org/workspace.py`, `org/middleware.py`; `org.scope.branch_ids` tanlovni hisobga oladi). Panel tanlangan tashkilot rangiga bo'yaladi. Bitta filialga ruxsati bor xodimda tanlagich yo'q; ruxsatsiz tanlov 'Hammasi'ga qaytadi.
- **«Hammasi» rejimida ro'yxat o'rniga tashkilot kartalari** (`panel/hubs.py`): o'quvchilar, ustozlar, xodimlar, ota-onalar — har tashkilotda soni (markaz filiallari alohida); kartani bossangiz o'sha tashkilot ro'yxati ochiladi. Qidiruv (`?q=`) hamma tashkilot bo'yicha ishlaydi. Minglab yozuv bir sahifaga to'kilmaydi.
- **Founder sahifasi soddalashtirildi:** 4 raqam (o'quvchi, tushum, xarajat, foyda) har birining tagida «nima ekani» yozilgan; davr bitta tanlanadi (shu oy / o'quv yili); «to'lovlar holati» (kutilgan / kelgan / kelmagan); «Hammasi»da tashkilot kartalari, tashkilot tanlansa — filiallar jadvali; chegirma/grant tarkibi yig'ma blokda.
- **Hamma bo'lim «Hammasi»da tashkilot kartalari:** sinflar, dars jadvali, to'lovlar (shu oy tushumi), xarajatlar (shu oy), oyliklar (to'lanmagani), e'lonlar, qurilmalar ham.
- To'lovlar holati yorliqlari: kutilgan / to'langan / to'lanmagan. Telefonda «kutilgan tushum tarkibi» ochilganda sahifa kengayib ketishi tuzatildi.
- **Telefonda qisqa summalar:** katta raqamlar telefonda qisqa ko'rinadi (20 900 000 → 20.9 mln, 750 000 → 750 ming), kompyuterda to'liq; to'liq raqam bosib/ushlab turilganda ko'rinadi (`mny` filtri). Telefonda jadvaldan ikkinchi darajali ustunlar yashiriladi — gorizontal surilish yo'q.
- **Yuk sinovi (4000 o'quvchi):** `seed_scale` buyrug'i (~4000 o'quvchi, 3200 ota-ona, 220 ustoz, 12 000 hisob, 9000 to'lov) — faqat sinov bazasida. Ro'yxatlar 60–100 ms, founder sahifasi 80–270 ms, to'lovlar 270 ms, qarzdorlar 230 ms (SQLite, lokal). Tuzatildi: katta to'plam uchun `ensure_charges` natijasi 10 daqiqa eslab qolinadi, `summaries` o'quvchi obyektlarini yuklamaydi, qarzdorlar sahifasi faqat joriy sahifani yuklaydi (1000 ms → 230 ms), founder hisobotida ichki so'rovlar.
- Testlar: `panel/test_workspace.py`, `panel/test_owner.py`.

## Maktab egasi uchun «Raqamlar» sahifasi (2026-11-22)
- Founder (`is_owner`) `/panel/` ga kirganda yangi raqamli sahifa ochiladi (`panel/owner_stats.py`, `views_owner.py`, `templates/panel/owner.html`); eski kundalik panel `?kunlik=1` da qoladi, boshqa xodimlar uchun o'zgarmagan.
- **Foyda = kassaga tushgan tushum − xarajatlar** (oyliklar ham xarajat). Tepada 4 ta raqam: jami o'quvchi, tushum, xarajat, foyda (o'quv yili boshidan + shu oy).
- **Oylik reja:** kutilayotgan tushum (narx − chegirma; grant = 100% chegirma), kelgan pul, % yig'ilish, hali kelmagani, jami qarz, to'lanmagan oyliklar, prognoz foyda.
- Tashkilot va **filial** (markaz filiallari alohida) bo'yicha jadval; har tashkilot uchun kutilayotgan tushum tarkibi (masalan 300 × 2 000 000, 20 × 1 800 000 (−10%), 30 × 1 500 000 (−25%), grant); oylar bo'yicha tushum/xarajat/foyda/kutilgan grafigi; oy tanlash va tashkilot filtri.

## Ota-ona ilovasi: fikrlar asosida tuzatishlar (2026-11-22)

- **Rang tuzatildi (2026-11-22, keyingi):** `_glass.html` (liquid glass) tashkilot rangini qayta yashilga bo'yab yuborayotgan edi. Endi `org/theme.py` glass o'zgaruvchilarining hammasini (fon gradienti, shisha yuzalar, chiziqlar, soyalar, `--rgb`/`--glow`) bitta rangdan hisoblaydi, `org-theme` glassdan KEYIN ulanadi; yon menyu, hero, tugmalar, soyalar o'zgaruvchilarga o'tdi. Holat ranglari (Joyida, davomat %, qarz, baho) tashkilot rangiga bog'liq emas (`--ok`, `--bad`, `--late`). Sahifalar orasi `@view-transition` bilan 0.4 s yumshoq o'tadi; `<html data-org>` va `theme-color` har farzandda yangilanadi.
- **Imtihon bloki bo'shligi:** `.bar` sinfi glass'ning panel `.bar` qoidasi bilan to'qnashib, blok ustini yopib qo'ygan edi (`.xbar` ga o'zgartirildi); SVG atributlarida `var()` ishlamagani uchun chiziqlar ko'rinmasdi (`style=` ga o'tkazildi). Kun rejimida menyu matni ham tuzatildi.
- **Butun sahifa tashkilot rangida:** yuqori panel, pastki menyu faol tugmasi, hero va fon tashkilot rangidan hisoblanadi (oldin hero qattiq yashil edi). Qizil `#E53935` (ochroq), to'q sariq `#F97316` — endi bir-biriga yaqin emas.
- **Menyu jadvalga ko'chdi:** bosh sahifadagi menyu kartasi olib tashlandi; tushlik/poldnik dars jadvalida o'z soatida chiqadi, bosilsa taomlar rasmi bilan modal oyna. Ovqat soati panelda (Taomnoma sozlamalari) o'zgartiriladi (`MealType.at`, standart 12:30 / 15:30).
- **Bog'cha:** baho, imtihon, vazifa yo'q; «Dars jadvali» → «Mashg'ulotlar».
- **Tezlik:** imtihon dinamikasi sahifa bilan birga emas, alohida (`/oquvchi/<id>/imtihon/`) yuklanadi; Google Fonts ekranni to'smaydi; so'rovlar kamaydi. Server javobi ~0.3 s.
- **Imtihon dinamikasi:** chiziqli grafik (o'quvchi va sinf o'rtachasi, fan bo'yicha filtr, nuqtani bosib tafsilot), fanlar bo'yicha ko'rsatkich va o'zgarish, choraklar ustunli grafigi.
- **Exam (`exam-spetion`)**: `/api/v1/integration/students` va `/students/{id}/dynamics` (faqat o'qish, `X-Integration-Key` = `ERP_API_KEY`; kalit bo'sh bo'lsa 404; dinamikada sinf reytingi yo'q). Testlar: `test_integration.py`.
- **ERP `examlink` ilovasi**: `ExamLink` (ERP o'quvchi ↔ exam o'quvchi), `client.py` (5 s timeout, dinamika 10 daqiqa keshlanadi, exam ishlamasa sahifa buzilmaydi), `matching.py` (imlo variantlarini tenglaydi: o'/g', dj→j, x→h, q→k, so'zlar tartibi; ≥0.85, avval sinfi mos juftlar).
- **Panel «Sozlamalar → Exam bilan bog'lash»** (`org.settings` ruxsati): taklif qilingan juftlar, tasdiqlash, bog'lanishni uzish, juft topilmaganlar ro'yxati.
- **Ota-ona ilovasi**: «Baholar» sahifasida «Imtihonlar dinamikasi» (hozirgi %, yil boshidan o'zgarish, fanlar, choraklar).
- **Deploy to'plami** `deploy/droplet/`: `setup.sh` (yangi Ubuntu droplet: Postgres, nginx, systemd, swap, firewall, kunlik backup, secretlar), `push.sh <ip> [--first]` (ERP + exam kodini yuboradi, migratsiya), `MIGRATE_DATA.md` (eski serverdan ma'lumot ko'chirish). Hali hech qayerda ishga tushirilmagan.
- Sozlama: `EXAM_API_URL`, `EXAM_API_KEY`.
- Exam ko'p tashkilotli qilindi (maktab/markaz alohida sinflar bilan) — tafsilot exam `CHANGELOG.md`.

## 2026-11-21

### Qo'shildi
- **Taomnoma moduli** (`meals` ilovasi, Panel → Taomnoma). **Oshpaz platformaga kirmaydi**: menyuni va taom rasmlarini xodim (zavxoz, direktor, hisobchi... `meals.*` ruxsati bor odam) kiritadi. **Taom rasmi bir marta yuklanadi** va menyuning hamma kunlarida, har siklda qayta ishlatiladi (har kuni rasmga olish shart emas). Rasm 1000 px gacha kichraytirilib JPEG saqlanadi; ko'p rasmni bir yo'la yuklash mumkin (fayl nomi taom nomiga mos: `Osh.jpg`). «Non», «Choy» kabi bir xil taom bitta rasmni ulashadi (katta-kichik harfga qaralmaydi).
- **14 kunlik sikl** (uzunligi sozlanadi), ovqat turlari tashkilotda sozlanadi (standart: Tushlik va Ikkinchi tushlik/poldnik; bog'chada «Nonushta» qo'shiladi), «ko'zda tutilmagan» kunlar (6- va 14-kun poldnik). Sikl faqat ovqat beriladigan kunlar bo'yicha ketadi: dam olish va **ovqatsiz kunlar (bayram, ta'til)** da to'xtab turadi. Hafta kunlari o'zgarsa (dekabrdan shanba qo'shilsa) sikl hisobi uzilmaydi. Panelda «Bugun sikldagi nechanchi kun» ni qo'lda tuzatish mumkin. Tashkilot bo'yicha ajratilgan; modulni faqat «Maktab egasi» yoqadi (o'quv markazda o'chiq).
- **Ota-ona sahifasida «Bugungi menyu»:** farzandning tashkiloti menyusi, taom rasmlari bilan, «Farzandingiz bugun maktabda bo'ldi / hali kelmagan» izohi; bugun ovqat berilmasa (dam olish, ta'til) ertangi menyu ko'rsatiladi. Taom rasmini tizimga kirgan har bir foydalanuvchi ko'ra oladi (maxfiy emas).
- **`python manage.py seed_menu [--org "Nomi"] [--force]`** — founder bergan 14 kunlik maktab menyusini (taom nomlari) yuklaydi; menyusi bor tashkilotga tegmaydi. Rasmlardagi AI suratlari ota-onaga ko'rsatilmaydi. Ruxsatlar `meals.view/manage`: Zavxoz, Direktor va Maktab egasida bor; boshqalarga founder beradi. Migratsiya: `meals.0001`, `panel.0007`. Testlar: `meals/tests.py` (28 ta).
- **Xarajatlar moduli** (`finance` ilovasi, Panel → Moliya → Xarajatlar). Kategoriyalar (ijara, kommunal, oziq-ovqat, jihoz va ta'mirlash, reklama, soliq, transport, maosh, boshqa), sana, summa, kimga, to'lov usuli, izoh va chek rasmi (rasm faqat ruxsati va filiali bor xodimga ochiladi). Oy bo'yicha ko'rinish, filial va kategoriya filtri, kategoriya bo'yicha taqsimot va **kirim–chiqim–foyda** (kirim = o'quvchilarning shu oy haqiqiy to'lovlari). **Takroriy xarajatlar** (ijara, kommunal): oyda bir marta yoziladi — paneldagi «Shu oyga yozish» tugmasi yoki `python manage.py generate_recurring_expenses [--month YYYY-MM]` (oyning 1-kuni cron uchun). Tahrirlash/o'chirish jurnalga yoziladi. Filial bo'yicha ajratilgan.
- **Oyliklar moduli** (Panel → Moliya → Oyliklar). **Oylik qoidasi** xodimga kuchga kirish oyi bilan: qat'iy oylik yoki foiz (default 40%, ustozning o'quvchilari shu oy qilgan haqiqiy to'lovdan; bekor qilingan to'lov hisobga olinmaydi; guruhda bir nechta ustoz bo'lsa to'lov teng bo'linadi). Oylik o'zgarsa yangi qoida qo'shiladi, eski oylar o'zgarmaydi. Oy «Hisoblash» tugmasi bilan hisoblanadi (qayta bosish mukofot, ushlanma va to'lovlarga tegmaydi), mukofot/ushlanma qo'shiladi, avans va oylik to'lanadi. **To'langanda avtomatik «Maosh» xarajati yoziladi**, to'lov bekor qilinsa xarajat ham o'chadi. «Maosh» xarajati xarajatlar sahifasidan tahrirlanmaydi.
- **Yangi ruxsatlar:** `expenses.view/add/change/manage`, `payroll.view/manage`, `org.settings`. Xarajat va oyliklar **faqat «Hisobchi» va «Maktab egasi»da**; Direktorda va boshqa lavozimlarda yo'q. Founder xodimlar sahifasida kerakli odamga alohida beradi. Migratsiya: `panel.0006` (mavjud lavozimlarga ruxsatlarni qo'shadi; Direktorga `org.settings`), `finance.0001–0002`. Testlar: `finance/tests.py` (23 ta).
- **Tashkilot brendi (rang):** logo hamma tashkilotda bir xil, ilova va panelning fon/urg'u rangi tashkilotga qarab. Bitta HEX rangdan butun palitra (yorug' va qorong'i rejim, matn o'qilishi) o'zi hisoblanadi (`org/theme.py`, `org/context.py`). Ota-ona farzand sahifasini ochganda ilova rangi o'sha farzand tashkilotiga o'tadi (rang yumshoq almashadi); farzandlar ro'yxatida har kartada tashkilot rangi va nomi, farzandlar almashtirgichida tashkilot rangidagi nuqta; bitta telefon bilan turli tashkilotdagi farzandlar bitta ro'yxatda. Panel xodimning o'z tashkiloti rangida. Boshlang'ich ranglar: tibbiyot `#166534`, asosiy maktab `#1E3A8A`, o'quv markaz `#B91C1C`, bog'cha `#C2410C`.
- **Panel → Sozlamalar → «Tashkilot va brend»** (`org.settings` ruxsati): tashkilot nomi, qisqa nomi va rangi; founder va filial adminlari (Direktor) o'z tashkilotini o'zgartira oladi; taomnoma/xarajat modullarini yoqish-o'chirishni faqat «Maktab egasi». Noto'g'ri rang rad etiladi. Migratsiya: `org.0003`.
- **`python manage.py create_orgs`** — asosiy maktab, bog'cha va o'quv markaz tashkilotlarini (bo'lmasa) yaratadi; qayta ishga tushirish xavfsiz. Testlar: `org/test_theme.py` (18 ta).
- **Narx tashkilot bo'yicha, guruhda ixtiyoriy.** `BillingSettings` endi har tashkilotda bittadan (oylik narx, to'lov muddati, hisob boshlanish oyi, rekvizitlar); yangi tashkilotda narx 0 (hisob yozilmaydi, panelda ogohlantirish chiqadi). `Group.monthly_price`: guruhda o'z narxi bo'lsa shu qo'llanadi (o'quv markazda kursga qarab), bo'sh bo'lsa tashkilot narxi. Narx o'zgarsa faqat joriy oy hisobi yangilanadi (tashkilot yoki guruh bo'yicha), o'tgan oylar o'zgarmaydi. To'lov muddati va qarz hisobi o'quvchining o'z tashkiloti bo'yicha. Panel → To'lovlar → Sozlamalar'da tashkilot tanlagich (bir nechta tashkilotni ko'radigan xodimga); Sinflar → sinf formasida «Oylik narx». Migratsiyalar: `billing.0003–0004`, `academics.0005`. Testlar: `billing/test_multi_org.py` (11 ta).
- **Chegirmalar tashkilot bo'yicha:** `Discount.organization` (bo'sh = hamma tashkilotda); nom tashkilot ichida noyob; xodim faqat o'z tashkiloti chegirmalarini ko'radi va faqat o'quvchining tashkilotiga mos chegirmani biriktira oladi. Chegirma foizi guruh narxidan ham hisoblanadi. Hisobotlarda «chegirmalar» o'quvchining haqiqiy narxidan tejashni ko'rsatadi.
- **Ma'lumotlarni tashkilot/filial bo'yicha ajratish.** `Student.branch` (guruh tanlansa guruh filialiga o'zi tenglashadi), `User.branches` (ustoz va xodimlarning ish filiallari), `Announcement.branch`. Panelda xodim faqat o'z filiallari ma'lumotini ko'radi: o'quvchilar, sinflar, ustozlar, ota-onalar, dars jadvali, to'lovlar va qarzdorlar, hisobotlar, e'lonlar, qurilmalar, xodimlar, faoliyat jurnali, bosh sahifa raqamlari. «Maktab egasi» va superuser hamma filialni ko'radi. Boshqa filial yozuviga to'g'ridan-to'g'ri havola 404 beradi; chek 403. Filiali yo'q xodim hech narsa ko'rmaydi. Yangi yozuvlar (o'quvchi, sinf, qurilma, e'lon, ustoz, xodim) yaratuvchining filialiga tushadi. Yordamchilar: `org/scope.py`. Migratsiyalar: `accounts.0008–0009`, `notices.0005–0006`. Testlar: `org/test_isolation.py` (19 ta).
- **E'lonlar filial bo'yicha:** guruhsiz e'lon endi «shu filialning hammasiga» (avval butun tizimga); qabul qiluvchilar hisobi va ota-ona/ustoz/o'quvchi e'lon ro'yxati shunga moslandi. Ota-onaning farzandlari turli filialda bo'lsa, har ikkala filial e'lonlarini ko'radi.
- **Terminalga faqat o'z filiali odamlari yuboriladi** (`access.sync.eligible_users(device)`): o'quvchilar shu filialdan, ustoz va xodimlar shu filialda ishlaydiganlar. Bog'cha bolalari med maktab terminaliga tushmaydi.
- **`org` ilovasi (ko'p tashkilot asosi):** `Organization` (tur: maktab/bog'cha/o'quv markaz, brend rangi, taomnoma va xarajat modullari yoqilgani) va `Branch` (filial). `Group.branch` va `Device.branch`; mavjud guruh va terminallar migratsiyada «Tibbiyot maktabi / Asosiy» filialga bog'landi, yangi yozuvlar filial ko'rsatilmasa shunga tushadi. Migratsiyalar: `org.0001–0002`, `academics.0003–0004`, `access.0005–0006`. Testlar: `org/tests.py`.
- **`docs/qarorlar.md`** — kengayish bo'yicha qabul qilingan qarorlar va sabablari (bitta baza ko'p tashkilot, brend, ota-ona bitta hisob, xarajat/oylik, taomnoma, exam integratsiyasi, deploy).
- **`TODO.md`** — «Kengayish» reja bo'limi.

## 2026-11-20

### Qo'shildi
- **Yuz rasmlari terminallarga yuklandi.** Bosqichma-bosqich: avval 5, 7, 8, 9-sinflar (62 kishi) va direktor (Face ID 8001), keyin 6 va 10-sinflar (6-sinf 12, 10-sinf 16). Jami 4 ta Hikvision terminalda 91 kishi (90 o'quvchi + direktor), har birida yuz soni tekshirildi.
- **Xodimlar uchun yuz rasmi:** Panel → Xodimlar → xodim sahifasida rasm yuklash/o'chirish. Face ID 8001 dan avtomatik beriladi, xodimlar terminalga ham yuboriladi. Direktor (Umidjon Yusupov) rasmi VPS ga va terminallarga yuklandi.
- **Rasmli avatar:** panelda o'quvchilar, ustozlar, xodimlar, qarzdorlar, ota-onalar ro'yxatida va ota-ona ilovasida (farzand kartasi va sahifasi) bosh harflar o'rniga yuz rasmi. Ro'yxatlarda 96 px kichik nusxa ishlatiladi (diskda keshlanadi), shuning uchun sahifa og'irlashmaydi. Rasmni faqat shu farzandning ota-onasi ko'ra oladi.
- **O'quvchini maktabdan chiqarish / butunlay o'chirish.** Panel → O'quvchi sahifasi → «Maktabdan chiqarish»: o'quvchi sinf, ro'yxatlar, qarzdorlar, hisobotlar va ota-ona ilovasidan yo'qoladi, kirishi yopiladi, terminaldan olinadi; baho, davomat va to'lov tarixi saqlanadi. Ro'yxatda Holat → «Chiqqanlar (arxiv)» da ko'rinadi, u yerdan «Qaytarish» (oxirgi sinfiga) yoki «Butunlay o'chirish» (faqat chiqarilganlar uchun, tasdiq bilan; baho/davomat/to'lov ham o'chadi, ota-ona hisoblari qoladi). Migratsiya: `accounts.0007`.
- **Chiqish xabarlari vaqti (boshlang'ich 16:00), paneldan o'zgartiriladi:** Panel → Qurilmalar → «Chiqish xabarlari». Barcha skanlar saqlanadi. Ota-onaga «keldi» xabari kunning birinchi kirishida, «chiqdi» xabari esa faqat shu vaqtdan keyin va kuniga bittadan boradi (takroriy skan xabar bermaydi). Shu vaqtdan oldingi chiqish skani tanaffus: holat «Tashqarida · HH:MM dan» (ota-ona ilovasi, panel, bot), «Uyga ketdi» emas. Vaqt kelganda oxirgi skani «chiqish» bo'lgan o'quvchilarga xabarni `send_leave_notices` buyrug'i yuboradi. Migratsiya: `access.0004`.
- **`CHANGELOG.md`** yuritila boshlandi.
- **Hujjatlar (`docs/`):** `runbook.md` (server, joylash, zaxira, cron, bot), `terminallar.md` (terminallar, Face ID, rasm yuborish), `kirish-chiqish-qoidalari.md` (holat va xabar qoidalari, qarorlar). README da havolalar.
- **`tools/push_faces.py`** — terminallarga rasm yuborish skripti repoga ko'chirildi (avval vaqtinchalik papkada edi): terminalni MAC bo'yicha topadi (DHCP IP o'zgarsa ham), `test`/`sync`/`status` va `prune` (terminaldan ortiqchalarni ro'yxatlash, `--apply` bilan o'chirish) rejimlari; parol faqat `HIK_PASS` muhit o'zgaruvchisidan. `tools/terminals.json` — terminallar ro'yxati (MAC, IP). `access/hikvision.py` ga `list_users()` va `user_count()` qo'shildi.

### O'zgartirildi
- **Ota-ona boshlang'ich paroli = telefonning oxirgi 4 raqami** (ustozlardagi kabi, birinchi kirishda almashtirish shart). Avval panelda qo'shilgan ota-onaga tasodifiy bir martalik parol berilardi va telefonning oxirgi 4 raqami ishlamasdi. Endi ota-ona qo'shilganda, «Parolni tiklash» (ota-ona sahifasi va o'quvchi sahifasidagi ota-onalar jadvali) va `issue_parent_passwords` buyrug'i shu qoidaga o'tdi (buyruq CSV ustuni: «Boshlang'ich parol (oxirgi 4 raqam)»). Xodimlar (panelga kirish) va Telegram `/parol` oldingidek tasodifiy bir martalik parol beradi.

### Tuzatildi
- **Kirish/chiqish holati:** o'quvchi terminalni ketma-ket (kirish/chiqish) skan qilganda «Uyga ketdi» noto'g'ri chiqardi (oxirgi chiqishdan keyingi kirish hisobga olinmasdi). Endi oxirgi skan hal qiladi (ota-ona sahifasi, panel, Telegram bot).
- **Dars jadvali filtri:** ustoz tanlansa sinf tozalanadi (va aksincha), 5-sinfga qaytib ketmaydi.
- **Tungi rejimda `select` ro'yxati:** ochiladigan menyuning foni va matni ikkalasi ham och bo'lib o'qib bo'lmasdi. Panelga `color-scheme` va `option` ranglari qo'shildi.
- **Terminal bilan aloqa:** Hikvision 401 (eskirgan Digest nonce) bersa, yangi sessiya bilan qayta uriniladi (ko'p rasm yuborishda uzilib qolmasligi uchun).

### Texnik / sozlash
- **VPS:** barcha o'zgarishlar joylandi (migratsiyalar `accounts.0007`, `access.0004`). Zaxiralar: `data/db.sqlite3.before-student-left`, `data/db.sqlite3.before-leave-notice`.
- **Cron:** `/etc/cron.d/med-spetion-leave` — `send_leave_notices` har 5 daqiqada, Toshkent 12:00–21:00 (UTC 07–16), jurnal `/var/www/med-spetion/leave.log`.
- **Telegram bot** (@spetion_robot): webhook tekshirildi (`https://med.spetion.uz/tg/webhook/`, xatosiz), test xabarlar (keldi, chiqdi, baho) yetib keldi. Hozircha botga ulangan ota-ona yo'q (0 / 107); ota-onalar uchun ulanish e'lon matni tayyorlandi.
- **Terminal IP lari o'zgargan (DHCP):** .108, .109 (kirish), .110, .104 (chiqish). Routerda MAC bo'yicha qotirish tavsiya etiladi. Terminallarda vaqt NTP rejimida.
- **Kechikish o'lchovi:** terminal skanidan bazaga yozilishigacha 0.5–2.7 s (o'rtacha 1.6 s). Sahifalar avtomatik yangilanmaydi (serverga yuk uchun), xabar Telegram orqali boradi.
- **Ma'lum cheklov:** terminaldan chiqqan o'quvchini terminaldan olib tashlash hozircha avtomatik emas (VPS terminalga yeta olmaydi), maktab tarmog'idagi skript orqali qo'lda bajariladi.
