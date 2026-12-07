# O'quv markaz: kurs bosqichlari, guruh jadvali va bosqichdan o'tish (reja, 2026-12-03)

**Faqat O'quv markaz (Organization.kind = center).** Maktablar va bog'cha o'zgarmaydi: ularda yangi maydonlar bo'sh qoladi,
narx, jadval va hisob-kitob hozirgidek ishlaydi. Har yangi kod yo'li `kind == center` tekshiruvi bilan.

## Foydalanuvchi qarorlari (2026-12-03)
1. Bosqichni tugatgan guruh **o'zi keyingi bosqichga o'tadi** (ustoz, vaqt, xona odatda o'zgarmaydi).
2. Yangi bosqich narxi **keyingi oyning 1-sanasidan**.
3. Natijani **ustoz belgilaydi, rahbar tasdiqlaydi**.
4. Narx **hamma filialda bir xil** (tashkilot bo'yicha bitta narxlar ro'yxati).
5. Bosqich davomiyligi **standart 3 oy**, guruhda o'zgartirish mumkin.
6. Junior, Matematika va boshqa fanlar — **bitta standart bosqich, bir xil narx**.
7. Chegirma yangi bosqichda **saqlanadi**.
8. Qayta o'qigan o'quvchi bosqichni **boshidan, to'liq narxda** to'laydi (o'z chegirmasi bo'lsa — saqlanadi).

## Narxlar ro'yxati (Sherzodbek, IELTS zone)
Ingliz tili: Beginner 295 000 → Elementary 295 000 → Pre-Intermediate 295 000 → Intermediate 295 000 →
Upper-Intermediate 345 000 → Advanced 395 000 → IELTS Standard 495 000 → IELTS Max 545 000.
CEFR 495 000. Junior 295 000. Boshqa fanlar — standart bitta bosqich (narxi founderdan tasdiqlansin).

## Model (taklif)
- **Course** (kurs): tashkilot, nomi (Ingliz tili, CEFR, Junior, Matematika, SAT …), tartib.
- **Level** (bosqich): kurs, nomi, tartib, oylik narx, davomiylik (oy, standart 3), keyingi bosqich (ixtiyoriy — zanjir oxiri bo'sh).
- **Group** ga (faqat markaz): `level`, `starts_on` (bosqich boshlangan sana), `duration_months` (bo'sh → bosqichniki),
  jadval naqshi: `days` (toq / juft / har kuni / qo'lda), `start_time`, `lesson_minutes` (90 / 120), `room`.
- **GroupStage** (guruh tarixi): guruh, bosqich, boshlangan sana, tugagan sana, narx amal qiladigan oy (`price_from`).
- **StudentStage** (o'quvchi tarixi): o'quvchi, guruh, bosqich, davr, natija (o'tdi / qayta o'qiydi / ketdi), ball, kim belgiladi, kim tasdiqladi.

## Narx
`price_for(student, month)`: markazda — o'sha oy 1-sanasida amal qilgan bosqich narxi (GroupStage.price_from bo'yicha);
guruhning o'z narxi qo'yilgan bo'lsa — u ustun. Maktab/bog'cha — hozirgidek. Chegirma (StudentDiscount) o'zgarmaydi.

## Jadval
Guruh naqshidan (kunlar + boshlanish + davomiylik) `Lesson` yozuvlari avtomatik yaratiladi/yangilanadi (`valid_from/valid_to` bilan,
eski davomat buzilmaydi). Tekshiruv: bir ustoz bir vaqtda ikki guruhda / bir xona band — ogohlantirish.

## Bosqichni yakunlash (oqim)
1. Rejadagi tugash sanasidan 2 hafta oldin rahbar va ustozga eslatma («Beginner 4-6 M — imtihon vaqti»).
2. Ustoz ilovasida: har o'quvchiga «o'tdi / qayta o'qiydi / ketdi» + ball (ixtiyoriy) → «Rahbarga yuborish».
3. Rahbar panelda ko'radi, tuzatadi, **tasdiqlaydi**:
   - guruh keyingi bosqichga o'tadi (GroupStage yangi yozuv, narx keyingi oydan);
   - «qayta o'qiydi» — shu bosqichdagi boshqa guruhga (ro'yxatdan tanlanadi) yoki yangi guruh ochiladi / kutish ro'yxati; narx to'liq;
   - «ketdi» — hozirgi «chiqarish» tartibi (tarix saqlanadi).
4. Hamma o'zgarish faoliyat jurnaliga.

## Ko'rinishlar
- Panel: «Kurslar va narxlar» (founder/rahbar), guruh kartasida bosqich, «2-oy / 3», tugash sanasi; «Tugayotgan guruhlar» ro'yxati.
- Ustoz ilovasi: guruh kartasida bosqich va muddat; yakunlash oynasi.
- Ota-ona ilovasi: farzandning bosqichlar tarixi; chekda «Kurs: Elementary».
- Hisobot: bosqich bo'yicha o'tish foizi, ustoz bo'yicha natija, bosqichlar bo'yicha tushum.

## Excel (rahbarlar to'ldirayotgan fayl)
Qayta yuborilmaydi: bosqich import paytida guruh nomidan aniqlanadi (Beginner, Elementary, IELTS Standart …);
aniqlanmaganlari ro'yxat bilan foydalanuvchiga beriladi. Kunlar va vaqt Excel'dan → guruh jadval naqshi.

## Bosqichlar (amalga oshirish tartibi)
1. Kurs/bosqich/narxlar + guruhga bosqich (narx bosqichdan) — panelda «Kurslar va narxlar».
2. Guruh jadval naqshi → avtomatik `Lesson` + to'qnashuv tekshiruvi.
3. Excel importi (bosqich nomdan, jadval, ustoz, chegirma).
4. Bosqichni yakunlash (ustoz belgilaydi → rahbar tasdiqlaydi), tarix, eslatmalar.
5. Ota-ona ilovasi, chek, hisobotlar.

## Javoblar (2026-12-03)
- Boshqa fanlar — 295 000. (SAT guruhlarida hozir o'z narxi 499 000 yozilgan — guruh narxi ustun, o'zgarmadi; bosqich narxiga o'tkazish uchun guruh narxini bo'shatish kerak.)
- CEFR — alohida kurs. IELTS Max — zanjir tugaydi.
- Eslatma — faqat panelda (Telegram kerak emas).

## Holat
- [x] 1. Kurs/bosqich/narxlar, guruhga bosqich, «Kurslar va narxlar» sahifasi (2026-12-03)
- [x] 2. Guruh jadvali naqshi → avtomatik darslar, ustoz/xona to'qnashuvi (2026-12-03)
- [~] 3. Excel importi — IELTS zone, Qo'g'ay, Junior (2026-12-05, `org/markaz_import.py`); Markaz filiali fayli kutilmoqda. SAT guruhlari bosqich narxida (295 000).
- [x] 4. Bosqichni yakunlash (2026-12-07, `academics/stages.py`; modellar `StageFinish` + `StageResult`, GroupStage/StudentStage o'rniga)
- [ ] 5 — ota-ona ilovasi, chek, hisobotlar
