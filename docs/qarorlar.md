# Qabul qilingan qarorlar (kengayish)

Founder taqdimotidan keyin (2026-11-21) loyiha 4 turdagi tashkilotga kengaymoqda. Bu hujjatda qarorlar va sabablari yoziladi. Yangi qaror yuqoridan qo'shiladi.

## Founder yordamchisi (2026-12-29)
- Raqamni AI emas, sayt hisoblaydi; AI savolni tushunib, tayyor hisobotni tanlaydi. Bazaga kirmaydi, hech narsani o'zgartirmaydi. Asosiy hisobotlar AI'siz tugma bilan ham bor — API to'xtasa ham ishlaydi.
- O'zimizning serverda, oddiy Messages API bilan (Anthropic'ning tayyor agent xizmatida emas): o'quvchi ma'lumoti va suhbat tarixi o'zimizda qoladi.
- Kompyuterda bepul model ishlatish rad etildi: mini kompyuter (i3 4-avlod, 4 GB) o'zbekcha savolga yaraydigan modelni ko'tarmaydi.
- Avval faqat foydalanuvchining o'zida sinaladi, keyin founderga ochiladi.

## Dashboard «To'langan» tarkibi (2026-12-23)
- Founder savoli (Tibbiyot): yig'ilgan pul kutilgandan ko'p. «To'langan» kassaga tushgan pul bo'lib qoladi (foyda shundan), lekin ostida uch qism: shu oy uchun, eski qarzlar, oldindan.
- Taqsimot «Qaysi oy uchun» belgisiga emas, hisob-kitobga tayanadi: to'lov avval eski qarzni, keyin shu oyni yopadi (kassirlar oyni ko'p belgilamagan: noyabrda 89 dan 75 tasi belgisiz).
- «% yig'ildi» va «To'lanmagan» — shu oy hisobidan to'langani bo'yicha.

## Tashkilotlar (qamrov)
| Tashkilot | O'quvchi | Izoh |
|---|---|---|
| Tibbiyot maktabi | 500+ (ikki maktab jami) | hozirgi loyiha, Du–Sha o'qiydi |
| Asosiy maktab | | dekabrdan shanba ham dars |
| Bog'cha | ~100 | 1–3 mahal ovqat |
| O'quv markaz | 3000+ | 4–5 filial, haftada 3 kun 2 soatdan yoki har kuni 2 soat; ovqat yo'q |

Markaz va bog'cha jarayonlari maktabnikiga deyarli bir xil: oylik to'lov, qarzdorlik, davomat, baho, ota-ona sahifasi, vazifalar, xabarnomalar.

## 1. Bitta tizim, bitta baza, ko'p tashkilot (2026-11-21)
- Tuzilma: **Tashkilot (`org.Organization`) → Filial (`org.Branch`) → Guruh**. Terminal (`Device`) ham filialga bog'lanadi.
- Alohida instance (har tashkilotga alohida deploy) rad etildi. **Sabab:** bitta ota-ona bitta telefon raqam bilan farzandlarini turli tashkilotdan bitta ilovada ko'rishi kerak; umumiy hisobot; 2 GB serverga bitta jarayon yengilroq.
- Xavf: ma'lumotlar ajratilishi kodda ta'minlanadi (boshqa tashkilot ma'lumotini ko'rmaslik). Bu alohida qadam (TODO 2).
- Mavjud ma'lumot migratsiyada «Tibbiyot maktabi / Asosiy» ga bog'langan; yangi guruh/terminal filial ko'rsatilmasa shunga tushadi (`org.models.default_branch`).
- Guruh nomi hozircha butun tizimda noyob (ko'p kod shunga tayanadi); tashkilot ichida noyob qilish TODO 2 da.

## 1a. Ma'lumotlarni ajratish qoidalari (2026-11-21)
- **Kim nimani ko'radi:** «Maktab egasi» (founder) va superuser — hamma filial. Boshqa xodim va ustoz — faqat `User.branches` dagi filiallar. Filiali yo'q xodim hech narsa ko'rmaydi (xavfsiz tomon). Ota-ona va o'quvchi panelga kirmaydi: ota-ona faqat o'z farzandlarini (turli tashkilotdan bo'lishi mumkin), o'quvchi o'zini ko'radi.
- **O'quvchi** o'z `branch` iga ega (sinfsiz o'quvchi ham tashkilotga bog'langan qoladi); guruh tanlansa guruh filialiga tenglashadi.
- **Boshqa filial yozuvi** havola orqali ham ochilmaydi (404; chek 403). Barcha `get_object_or_404` shu qoidadan o'tadi; testlar buni tekshiradi.
- **E'lon:** guruhsiz e'lon = shu filialning hammasi. Ota-ona farzandlari filiallari e'lonlarini ko'radi.
- **Terminal:** qurilmaga faqat shu qurilma filialining odamlari yuboriladi.
- **Ota-onalar ro'yxati:** xodim faqat o'z filialida farzandi bor (yoki hali farzandi biriktirilmagan) ota-onani ko'radi; ota-ona kartasida boshqa tashkilotdagi farzandlar yashiriladi.
- **Yangi yozuvlar** yaratuvchining filialiga tushadi. Yangi ustoz/xodim hisobi asosiy filialga biriktiriladi (signal), keyin aniqlashtiriladi.
- **Hali global:** oylik narx va to'lov sozlamalari, chegirmalar, chiqish xabari vaqti, guruh nomi noyobligi (TODO 2a).

## 1b. Narx va chegirmalar (2026-11-21)
- **Oylik narx tashkilot bo'yicha** (`BillingSettings` har tashkilotda bittadan), **guruhda ixtiyoriy o'zgartiriladi** (`Group.monthly_price`): bo'sh bo'lsa tashkilot narxi, to'lgan bo'lsa guruhniki. Maktab va bog'chada guruh narxi bo'sh qoladi, o'quv markazda kursga qarab to'ldiriladi. Rad etilgan: o'quvchi bo'yicha alohida narx (buning o'rniga chegirma tizimi).
- **Chegirmalar saqlanadi** va tashkilot bo'yicha ishlaydi (`Discount.organization`; bo'sh = hamma tashkilotda). Chegirma foizi guruh narxidan ham hisoblanadi; bir necha bo'lsa eng kattasi.
- Yangi tashkilotda narx 0 bo'ladi: narx kiritilmaguncha hisob yozilmaydi (xato summa chiqmasligi uchun). To'lov muddati va qarz hisobi o'quvchining o'z tashkiloti sozlamasi bo'yicha.
- Narx o'zgarsa faqat joriy oy hisobi yangilanadi; o'tgan oylar o'zgarmaydi (eski qoida saqlandi).

## 1c. Xarajat va oyliklar ruxsati (2026-11-21)
- **Faqat hisobchi (buxgalter) va founder** ko'radi va boshqaradi. Direktor, zam, reception, ustoz va ota-ona ko'rmaydi. Ruxsatlar alohida: `expenses.*` va `payroll.*`.
- **Founder xohlagan odamga alohida bera oladi:** Panel → Xodimlar → xodim sahifasida ruxsatlarni belgilaydi (mavjud ruxsat tizimi). Direktor lavozimida bu ruxsatlar boshidan yo'q.
- Hisobchi o'z filialidagi xarajat va oyliklarni ko'radi; founder hamma tashkilotni. Kirim = o'quvchilarning haqiqiy to'lovlari; chiqim = xarajatlar (oyliklar ham «Maosh» sifatida shu yerga tushadi); foyda = kirim − chiqim.
- **Oylik qoidasi:** maktab va bog'chada qat'iy, markazda foiz (default 40%, ustozning o'quvchilari shu oy qilgan haqiqiy to'lovdan). Kuchga kirish sanasi bilan saqlanadi. Guruhda bir nechta ustoz bo'lsa o'quvchi to'lovi ustozlar o'rtasida teng bo'linadi.
- Oylik to'lovi avtomatik «Maosh» xarajatini yaratadi (qo'lda ikki marta kiritilmaydi).

## 2. Brend
- Logo hamma tashkilotda bir xil; **ilova fon rangi** tashkilotga qarab: tibbiyot to'q yashil `#166534`, asosiy maktab to'q ko'k `#1E3A8A`, o'quv markaz qizil `#E53935`, bog'cha to'q sariq `#F97316` (2026-11-22: qizil ochroq, sariqdan ajralib turishi uchun o'zgartirildi) (boshlang'ich; tasdiqlandi 2026-11-21). Rang `Organization.brand_color` da; butun palitra (och/qorong'i rejim) shu bitta rangdan hisoblanadi.
- **Keyin o'zgartirish:** founder va filial adminlari panelda (Sozlamalar → Tashkilot va brend) o'z tashkilotining nomi va rangini o'zgartira oladi (`org.settings` ruxsati). Modullarni (taomnoma, xarajat) yoqish-o'chirish faqat «Maktab egasi»da.
- Ota-ona farzandni almashtirsa, ilova rangi o'sha farzand tashkilotiga o'tadi.

## 3. Ota-ona: bitta hisob
- Bitta telefon raqam = bitta ota-ona hisobi; farzandlari turli tashkilotda bo'lishi mumkin va hammasi bitta ilovada ko'rinadi (bitta raqam hammasiga berilgan).

## 4. Xarajatlar va oyliklar
- Xarajatlar moduli: kategoriya, takrorlanuvchi shablon, chek rasmi, kirim–chiqim–foyda hisoboti. Faqat ma'muriyat/buxgalter ko'radi.
- **Ustoz va xodimlar oyligi xarajatga kiradi.** Maktab va bog'chada oylik **qat'iy** (kelajakda o'zgarishi mumkin: summa «qaysi sanadan kuchga kiradi» bilan saqlanadi). O'quv markazda **foiz**: ustozning o'zi o'qitgan o'quvchilar **haqiqatda qilgan to'lovdan**; har bir ustozga alohida foiz, boshlang'ich **40%**. Oylik to'langanda avtomatik «Maosh» xarajati yoziladi.

## 5. Taomnoma
- Maktabda (va bog'chada) 1–3 mahal ovqat; **o'quv markazda yo'q** (`Organization.meals_enabled`).
- Maktab menyusi: **14 kunlik aylanma sikl**, ikki turi: tushlik va ikkinchi tushlik (poldnik); poldnik ba'zi kunlarda yo'q (6- va 14-kun). Sikl **o'quv kunlari** bo'yicha ketadi (tibbiyot: Du–Sha; asosiy maktab: dekabrdan Sha ham).
- Taom pishganda mas'ul (**oshpaz roli**) **haqiqiy taom rasmini** yuklaydi; ota-ona «bugun farzandim nima yedi» bo'limida rasmni ko'radi (founderning tayyor menyu rasmlari AI surat, ota-onaga ko'rsatilmaydi, faqat taom nomlari olinadi). Rejadan farq qilsa oshpaz haqiqiy nomni o'zgartiradi. Farzand kelmagan bo'lsa «bugun maktabda emas» deb chiqadi.
- Bog'cha menyusi founderdan hali olinmagan.
- **Yangilanish (2026-11-22): oshpaz platformaga kirmaydi.** Alohida «Oshpaz» roli va har kungi haqiqiy rasm yuklash rad etildi (oshpazlarning ishi ko'p). Menyuni va taom rasmlarini xodim (zavxoz, direktor, hisobchi... `meals.*`) bir marta kiritadi; **har taomning rasmi bir marta yuklanadi** va har siklda qayta ishlatiladi. Ota-onaga «Bugungi menyu» (reja + taom rasmlari) ko'rsatiladi; «bola nima yedi» emas, «bugun menyuda nima» — chunki har kuni tasdiqlanmaydi.
- Sikl faqat ovqat beriladigan kunlar bo'yicha ketadi; ovqatsiz kunlar (bayram, ta'til) panelda belgilanadi, sikl shu kunlarda to'xtaydi. Hafta kunlari o'zgarsa hisob bugundan qayta bog'lanadi (sikl uzilmaydi).

## 6. Exam loyihasi bilan integratsiya
- Exam (FastAPI + React) alohida tizim bo'lib qoladi; ERP u bilan SSO va server-server API orqali bog'lanadi (ERP asosiy hisob; sinf/o'quvchi/ustozlar ERP'dan olinadi).
- Ota-ona ilovasida o'quvchi portfoliosi: imtihon natijalari dinamikasi.

## 7. Deploy
- DigitalOcean droplet 2 GB / 2 CPU (~$18/oy), imtihon kunlari vaqtincha 4 GB ga ko'tariladi; diskni oshirmaymiz. Haftalik backup yoqiladi. Faqat med va exam eski VPS'dan ko'chiriladi, qolgan loyihalar joyida qoladi. **Deploy hozircha to'xtatilgan** (boshqa masalalar bor).
- 2 GB ga sig'dirish: swap 2 GB, Postgres kichik sozlama, 2+2 gunicorn worker, Docker'siz (systemd), MinIO o'rniga disk/DO Spaces, Celery 1 jarayon.

## 8. Yangilanish (2026-11-22): o'quvchilar, exam va server
- **O'quvchilar:** exam ro'yxati = eski yagona maktab. 1-noyabrdan tibbiyot yo'nalishi ajralgan (examdagi ~43 ta mos o'quvchi tibbiyotga), qolganlari **Asosiy maktab**ga biriktiriladi. Ikkala maktabda ham yo'q (chiqib ketgan) o'quvchilarni founder/admin o'zi o'chiradi. Imtihon natijalari bog'langan o'quvchini o'chirishdan oldin nofaol qilish tavsiya etiladi.
- **Exam hamma tashkilot uchun:** maktablar va o'quv markazlarda ham imtihon bo'ladi; natijalardan o'quvchi o'zlashtirishi dinamikasi shakllantiriladi (ma'lumot yig'iladi). Exam ko'p tashkilotli bo'ladi (maktab/tashkilot bo'yicha ajratish).
- **Server:** hozircha DigitalOcean'da yangi droplet olib ishga tushiriladi. Ota-ona va ustozlarga berishdan oldin (to'liq taqdimotdan keyin) founderning yakuniy serveriga (o'z serveri/boshqa hosting) ko'chiriladi. Shuning uchun deploy skripti ko'chiriladigan (bitta buyruq, `pg_dump` + media) bo'lishi kerak. Biometrik (yuz) ma'lumot lokalizatsiyasi bo'yicha huquqshunos xulosasi kerak.

## 9. Rollar va ruxsatlar (2026-11-23 — 2026-11-26, rollar bo'yicha sharhdan)
- **Founder hech kimga ko'rinmaydi:** quyi xodimlar ro'yxatida, jurnalda va xodim kartasida founder va uning ishlari ko'rsatilmaydi. Tashkilot va filial qo'shish — faqat founder.
- **Yangi filial avtomatik:** tashkilotning hamma filialini ko'radigan xodimlarga (markaz direktori, hisobchi) yangi filial o'zi qo'shiladi; bitta filialdagi xodim va ustozlarga qo'shilmaydi.
- **«Filial rahbari»** — o'z filialida kundalik boshqaruv. Narx, chegirma, to'lovni bekor qilish, xarajat/oylik, jurnal — markazda (founder). **Sabab:** narx markaz bo'yicha bir xil; to'lovni bekor qilish — o'g'rilik xavfi.
- **O'quv markazda guruhdan-guruhga o'tkazish — faqat filial rahbari** (`students.move`, 2026-11-26). Maktab va bog'chada sinf o'zgartirish oddiy tahrir.

## 10. Oylik (2026-11-23, yangilandi 2026-11-26)
- Oylik ustoz/xodim qo'shishda kiritiladi, kartada o'zgartiriladi («qaysi oydan» — eski oylar o'zgarmaydi).
- **Avans — summasi qo'lda** (hisobchi yoki rahbar yozadi), foiz bilan rejalanmaydi. Avans kuni tashkilot bo'yicha (standart 15), yakuniy hisob — oyning oxirgi kuni. Eslatma bosh sahifada.
- Ko'p filialda ishlovchi: foiz — har filialga, **qat'iy oylik — faqat birinchi filialga** (ikki marta hisoblanmasin). Tasdiqlangan.

## 11. Bog'cha galereyasi (2026-11-26)
- Albom (guruh, nom, sana) va rasmlar; **har rasmda kim borligi qo'lda belgilanadi**. Ota-ona faqat o'z farzandi belgilangan rasmni ko'radi; belgilanmagan rasm hech kimga ko'rinmaydi. Fayllar ochiq emas — ruxsat tekshiradigan view orqali.
- Yuklaydiganlar: tarbiyachi (ustoz ilovasidan, faqat o'z guruhi), «Fotograf» lavozimi (faqat galereya), direktor / filial rahbari.
- Belgilangach ota-onaga Telegram xabari — bir albom bo'yicha bolaga bitta xabar (spam bo'lmasin).
- **Video yo'q** — videolar serverni tez to'ldiradi (founder qarori). Rasmlar 1600 px gacha kichraytiriladi (~200–400 KB).

## 12. Domen va server (2026-11-26)
- **spetion.uz** — landing sahifa. **my.spetion.uz** — hamma tashkilot uchun yagona tizim (panel, ustoz va ota-ona ilovasi, Telegram Mini App). «kundalik.spetion.uz» rad etildi: davlat elektron kundaligi (kundalik.com) bilan adashtirish xavfi.
- **med.spetion.uz saqlanadi:** ota-ona va ustozlarga tarqatilgan. Ko'chirish kuni DNS yangi serverga o'tkaziladi va nginx 301 bilan my.spetion.uz ga (yo'li bilan) yo'naltiradi; foydalanuvchi bir marta qayta kiradi.
- Server: DigitalOcean droplet 46.101.207.23 — 2 CPU / 2 GB / 60 GB (2026-11-26 kattalashtirildi). Gunicorn 3 worker. Galereya yuklash yo'llarida nginx 400 MB / 300 s.
- med-new.spetion.uz — sinov manzili sifatida vaqtincha qoladi.

## 13. Terminallarga rasm: binodagi agent (2026-11-27)
- 20 terminal, 8 alohida bino. Server maktab tarmog'iga kira olmaydi, shuning uchun har binoda bitta **agent** (kichik Windows dasturi, fonda, kompyuter yoqilganda ishga tushadi) o'sha binodagi terminallarga rasm yuboradi. Har binoda doim ishlaydigan kompyuter bor.
- Tashkilot/filialni dastur taxmin qilmaydi: paneldagi **bir martalik ulash kodi** bilan biriktiriladi (xato taxmin bir maktab bolalari yuzini boshqa maktab terminaliga yuborib qo'yardi).
- Har agentda **o'z filialining kaliti** (bekor qilinadigan). Umumiy kalit maktab kompyuterlariga tarqatilmaydi: u hamma bolalarning biometrik rasmlarini ochardi.
- Agent faqat tashqariga ulanadi (maktab routerida port ochish kerak emas). Kompyuter kechasi o'chsa — yoqilganda kechikkan rasmlar yuboriladi; ish vaqtida 30 daqiqa aloqa bo'lmasa ogohlantirish.
- Boshida **imzosiz** exe (8 ta o'rnatishni o'zimiz qilamiz; Windows «noma'lum dastur» ogohlantirishi). Imzo sertifikati keyin.
- Yangi terminallar: hozirgi model (DS-K1T343EFWX), imkon bo'lsa LAN kabel, routerda doimiy IP.
- ISUP («Platform access», kompyutersiz) keyinroq alohida o'rganiladi.

## 14. Terminallarni serverdan boshqarish: ISUP 5.0 (2026-11-28, taklif — founder tasdig'i kutilmoqda)
- Binodagi Windows agent dalada ishlamadi. Taklif: eduschool.uz kabi **ISUP 5.0** — terminal o'zi serverga tashqariga ulanadi, server shu ulanish orqali foydalanuvchi va yuz rasmini yuboradi, hodisalarni oladi. Binoda kompyuter va routerda port kerak emas. To'liq reja: `docs/isup-server.md`.
- **Hikvision'ning rasmiy ISUP SDK** (Linux x64) + o'zimizning kichik Python shlyuzi. **Sabab:** protokol yopiq va shifrlangan (har terminal kaliti + sessiya kaliti); ishonchli ochiq kodli ISUP 5.0 server topilmadi (topilganlari o'ylab topilgan format yoki SDK'ning ruxsatsiz nusxasi); protokolni o'zimiz yozish — haftalar va ishonchsiz. SDK'ni **founder o'z hisobi bilan** yuklab oladi va litsenziyasini qabul qiladi; repoga qo'yilmaydi.
- Python (ctypes), Java emas: alohida JVM xotirasi kerak emas, loyiha muhiti va testlari bir xil.
- Hodisalar mavjud `/api/access/hikvision/<token>/` ga tushadi; terminaldagi **HTTP listening o'chirilmaydi** (shlyuz to'xtasa ham hodisa keladi; ikki yo'ldan kelgan skan bitta yozuv bo'ladi).
- Yuz rasmi terminalga **bir martalik, 5 daqiqalik HTTPS manzil** (faceURL) bilan beriladi; bolalar rasmlari ochiq papkada turmaydi.
- Terminallarga IP emas, `isup.spetion.uz` nomi yoziladi — server ko'chganda 20 terminalni qayta sozlash shart bo'lmaydi.
- eduschool yozgan odamlar terminalda qoladi: sync faqat o'zi yozganlarni o'chiradi; raqam boshqa odamda bo'lsa — avtomatik yozilmaydi.

## 15. Oylik hisob: kelgan sana, chala oy, chiqish, muzlatish (2026-12-01, founder tasdiqladi)
Muammo (Tibbiyot direktori): yangi kelgan o'quvchiga eski oylar ham yozilardi, to'lov eng eski oyni yopgani uchun «eski oyga to'lov chiqardi»; noyabr o'rtasida kelganlar kunlik to'lagan, tizim to'liq oy yozgan. Taklif sahifasi: https://claude.ai/artifact/Hus8CBK6ixBjitGY85eYwx
- **Kelgan sana** (`Student.joined_on`): hisob shu oydan; oldingi oylar yozilmaydi (bor bo'lsa — «bekor qilingan», o'chirilmaydi).
- **Chala oy — kalendar kunlari bo'yicha** (founder): narx × (oydagi kunlar − kelmagan kunlar) ÷ oydagi kunlar; 1000 so'mga yaxlitlanadi (bizning tanlov — naqd hisob qulay). Misol: 2 000 000, 5-noyabrdan → 26/30 → 1 733 000. Dars kunlari bo'yicha variant rad etildi (founder: kalendar kun oddiyroq).
- **Chiqib ketish — chiqqan oy to'liq** (founder), keyingi oylar yozilmaydi. Istisno: ustoz «O'quvchilar» bo'limida ro'yxatdan chiqarish (xato kiritilgan) — joriy oy ham bekor.
- **Muzlatish — faqat o'quv markaz, eng uzog'i 14 kun** (founder): shu kunlar hisobdan chiqadi; ustma-ust muzlatish taqiqlangan. **O'zgardi (2026-12-29):** maktablarda ham yoqildi, qoida o'sha (14 kun, kalendar kun); bog'chada yo'q. 14 kundan oshsa — jiddiyroq sabab bilan ikkinchi 14 kunlik alohida yozuv ochiladi (ustma-ust tushmasa tizim ruxsat beradi).
- **Mavjud o'quvchilar:** Tibbiyot — hammasi 01.11.2026 (istisnolarni direktor panelda o'zi tuzatadi — bunday o'quvchi kam), qolgan tashkilotlar — 01.12.2026; shundan keyin kelganlar — o'z sanasi (`set_joined_dates`, avval sinov hisoboti).
- **Tekshirish:** «Oylik kutilayotgan tushum» hisoboti — oy bo'yicha kim qaysi chegirma/grantda, chala oylar va kutilayotgan jami (founder so'rovi).
- Qo'lda bekor qilingan yoki qo'lda o'zgartirilgan to'liq oylarga qayta hisoblash tegmaydi.

## Yuz rasmi holati (2026-12-03)
- **Terminalsiz filialda rasm talab qilinmaydi** (o'quv markaz filiallari): «Filialda terminal yo'q», muammolar ro'yxatiga kirmaydi.
- **Yozuvi yo'q terminal — «Holati noma'lum»**, «yuklanmagan» emas: panelda yuklash yozuvi (FaceSync) umuman yo'q terminalda kim borligini tizim bilmaydi.
- **Rasm yuklash — joyida, qo'lda** (agent dalada ishlamadi; uni ishlatish uchun ancha mukammallashtirish kerak): tashkilot tarmog'ida, terminal paroli chatda beriladi, serverdan faqat o'qiladi, noutbukdan ISAPI bilan yuboriladi. **Har yuklashdan keyin natija `manage.py face_mark` bilan panelga yoziladi** — aks holda «Yuz rasmlari» sahifasi yuklanganlarni ham «yuklanmagan» ko'rsatadi (03.12 da shunday bo'ldi: Asosiy chiqishlariga 02.12 da yuklangan 28 kishi «yuklanmagan» chiqdi).
- «Yuklanmagan» — rasm xeshi bo'yicha: terminalga yuborilgandan keyin rasm almashtirilsa, odam yana «yuklanmagan» bo'ladi.

## Chek printeri va eski server (2026-12-03)
- **Termal chek (Xprinter POS-80C, 80 mm):** chek sahifasida printer turi va «avtomatik chop etish» har kompyuterda alohida (brauzerda saqlanadi). Xodim uchun standart — «Termal 80 mm» yonboshiga (05.12: bog'chada A4 chiqqani uchun), ota-ona uchun — A4; tanlov faqat tugma bosilganda saqlanadi. To'liq oynasiz chop — kassa kompyuterida Chrome `--kiosk-printing` yorlig'i bilan.
- **Eski server (164.90.162.22) turaversin** — med qismi hozircha o'chirilmaydi (foydalanuvchi). Terminallar 02.12 dan beri yangi serverga to'g'ridan-to'g'ri ulanmoqda.
- `check_agents` cron o'chirildi — agent ishlatilmaydi.

## Chek raqami (2026-12-03)
- Format `SPS-26-00001`: tashkilot kodi + chek berilgan yil + tashkilot ichida uzluksiz tartib raqami (har yil 1 dan). Kodlar foydalanuvchi tanlovi: SPS (Spetion Private School — Asosiy maktab), SMS (Spetion Medical School — Tibbiyot), SLS (Spetion Learning School — O'quv markaz), SL (Spetion Land — Bog'cha).
- Eski raqamlar o'zgartirilmaydi (chop etilib berilgan). Bekor qilingan chek raqami qayta berilmaydi.
- **Chekda QR kod (foydalanuvchi, 05.12):** to'lov haqiqiyligini tekshirish uchun, guruh nomi tagida va shior tepasida. Ochiq sahifada shaxsiy ma'lumot minimal (o'quvchi — familiya va ism bosh harfi; ota-ona telefoni ko'rsatilmaydi); havola imzolangan, chek raqamini tanlab ochib bo'lmaydi.
- **Termal chek namunadagidek yonboshiga** (foydalanuvchi, 03.12; eduschool cheki namunasi): telefon — ota-onaniki; shior hammasida bir xil, tashkilot sozlamasida o'zgaradi. Kurs kunlari va o'qituvchilar faqat o'quv markazda (maktab sinfida o'qituvchi ko'p).
- **Tashkilot nomlari o'zgartirildi (03.12, foydalanuvchi):** Asosiy maktab → **Spetion Private School** (SPS), Tibbiyot maktabi → **Spetion Medical School** (SMS), O'quv markaz → **Spetion Learning School** (SLS), Bog'cha → **Spetion Land** (SL). Qisqa nomlar (ilovada) o'zgarmagan. Eski nomlar faqat sinov/seed buyruqlarida (`create_orgs`, `seed_mock_*`) qolgan — prodda ishlatilmaydi.

## O'quv markaz guruhlari va login bloki (2026-12-03)
- **Guruhni boshqa filialga o'tkazish** guruh tahrirlash formasida (filial — faqat shu tashkilot ichida; tashkilotlararo o'tkazish yo'q, narx/hisob tashkilotga bog'liq). Asosiy guruhi shu bo'lgan o'quvchilar ham o'tadi; qo'shimcha guruh (Enrollment) o'quvchilari o'z filialida qoladi. Terminal (Face ID) filialga bog'liq bo'lsa, o'tkazilgan o'quvchilarni yangi filial terminaliga yuklash kerak.
- **Ustoz «Guruhlarim»** — manba `Teaching` (biriktirish), dars jadvali faqat kun/soatni qo'shadi.
- **Login bloki** login + haqiqiy IP bo'yicha (nginx `X-Real-IP`, faqat localhost proksidan ishoniladi).

## Panel menyusi tashkilot turiga qarab (2026-12-03, foydalanuvchi)
- «Galereya» faqat bog'chada; «Taomnoma» markazda ko'rinmaydi; markazda shu joyda «Kurslar va narxlar».

## Bog'cha boshlang'ich ma'lumoti (2026-12-03, foydalanuvchi)
- Guruh nomi: «N-guruh (yoshi)», masalan «1-guruh (2 yoshli)». Bolasi yo'q guruh (8-guruh) ochilmaydi.
- Narx guruh bo'yicha (guruhning o'z narxi): 1.5–2 yosh 795 000, 3–5 yosh 695 000, 6 yosh 1 150 000.
- To'lovlar 1-dekabrdan **noldan**: eski to'lov va qarzlar kiritilmaydi, dekabr hamma uchun to'liq oy.
- Lavozimi yozilmagan xodim — **tarbiyachi** (ustoz hisobi). Mudira — «Filial rahbari» (panelga kiradi).
- Jinsi va uy manzili — kerak emas. Bor ma'lumot kiritiladi, yetishmagani (telefon, to'liq ism) keyin panelda to'ldiriladi.

## O'quv markaz: kurs bosqichlari (2026-12-03, foydalanuvchi) — reja: `docs/markaz-bosqichlar.md`
- **Faqat o'quv markaz**; maktab va bog'chaga tegilmaydi (ular yaxshi ishlayapti).
- Bosqichni tugatgan guruh o'zi keyingi bosqichga o'tadi; yangi narx keyingi oyning 1-sanasidan.
- Natijani ustoz belgilaydi, rahbar tasdiqlaydi. O'tolmagan — shu bosqichdagi boshqa/yangi guruhga, to'liq narxda qayta o'qiydi.
- Narx hamma filialda bir xil: Beginner/Elementary/Pre-Int/Intermediate 295 000, Upper-Int 345 000, Advanced 395 000, IELTS Standard 495 000, IELTS Max 545 000, CEFR 495 000, Junior 295 000; boshqa fanlar — bitta standart bosqich, bir xil narx.
- Davomiylik standart 3 oy (guruhda o'zgartiriladi). Chegirma yangi bosqichda saqlanadi.

## O'quv markaz Excel'ini kiritish (2026-12-05, foydalanuvchi)
- **O'chirib qayta kiritilmaydi — mavjudi yangilanadi.** Sabab: to'lovlar va berilgan cheklar (SLS-26-…), ota-ona hisoblari (parolini almashtirgan, Telegram'ga ulangan, maktab/bog'chada ham farzandi bor), dekabr hisoblari, faoliyat jurnali; fayli kelmagan Markaz filiali.
- ID ism mos kelsagina; faylda yo'q faol o'quvchi «Chiqqanlar»ga (to'lovi bo'lsa — tegilmaydi; fayli kelmagan filialdagi guruhi bo'lsa — o'sha qoladi); namunadan keyingi ustoz amali kuchda; «IELTS 3-5 T Qo'g'ay (Samandar)» — IELTS zone'ga; vaqt yozilmagan guruh — nomidan, 2 soat; 1% chegirma yozilmaydi; Junior — ustoz + vaqt + kunlar bo'yicha moslanadi, Matematika alohida kurs, kelgan sana 01.12, telefonlar faqat qo'shiladi; narx bosqichdan.
- **Ustozlar ro'yxatni o'zgartira olmaydi** (import bilan birga yopildi) — o'quvchi qo'shish/chiqarish/o'tkazish faqat rahbar panelida.

## To'lov turi, joylashtirish, xonalar, sanash (2026-12-06, foydalanuvchi)
- **To'lov turi** qabul qilingandan keyin o'zgartirilishi mumkin: qabul qiluvchi xodim — faqat shu kuni, to'lovni bekor qila oladigan rahbar — har doim. Summa va sana o'zgarmaydi.
- **Yangi o'quvchi kichik exam bilan yuqori bosqichdan boshlasa** — faqat o'sha bosqich uchun to'laydi: daraja aniqlanguncha vaqtincha qo'yilgan (shu oyda qo'shilib-chiqarilgan, darsga kelmagan) guruh uchun hisob yo'q. Beginner'dan o'qib kelgan o'quvchi — o'sha bosqich qarzini to'lab o'tadi (qarz qoladi).
- **Xonalar** — filial bo'yicha ro'yxat (raqam yoki nom), guruh/darsda ro'yxatdan tanlanadi.
- **Sanash:** o'quvchi — odam (Face ID, ota-ona, xabar), «kurs o'rinlari» — guruhlardagi joylar; ikkalasi ko'rsatiladi. Qo'shimcha kurs tushumi guruh filialiga.

## Kassa sahifasi (2026-12-06, founder)
- Eduschool'dagi kassa ko'rinishi: kirim va chiqim bitta ro'yxatda, to'lov turlari bo'yicha summalar, kim va qachon qabul qilgani. Alohida «kassa» (pul qutisi) hisobi va kassalar orasida ko'chirish **qilinmadi** — bizda to'lov turi bor, kassa balansi yuritilmaydi; kerak bo'lsa keyin.
- Chiqim (xarajatlar) faqat `expenses.view` ruxsati borlarga. Founder: xarajatlarni adminlarga ham ochish mumkin — bu xodim ruxsatlari orqali (xodim sahifasida yoki lavozimning boshlang'ich ruxsatlarida «Xarajatlar»ni yoqish), kod o'zgarmaydi.

## Terminallarga rasm yuborish paneldan (2026-12-07, founder)
- Yuborilmaganlarni **tanlab yuborish** tugmasi; yangi rasm o'zi yuboriladi. Odam faqat o'z filiali terminaliga.
- Gateway orqali terminaldan avtomatik o'chirish **yo'q** — faqat founder roziligi bilan. (2026-12-08: ustoz/xodim uchun panelda o'chirilganda yoki nofaol qilinganda olinadi; o'quvchilar uchun qoida o'sha-o'sha.)

## Founder sahifasi (2026-12-07)
- Summalar telefonda ham **to'liq** ko'rsatiladi, yaxlitlanmaydi (boshqa sahifalarda telefonda qisqa ko'rinish qoladi).

## O'quv markaz: bosqichni yakunlash tafsilotlari (2026-12-07)
- Bitta bosqichli kurslar (Junior, Matematika, CEFR …) tugaganda standart tanlov — **shu bosqichda davom etadi**; zanjir oxiri (IELTS Max) — kurs tugadi. Rahbar o'zgartira oladi.
- Rahbar ustozni kutmasdan ham o'zi belgilab tasdiqlay oladi. Tasdiqlash — `groups.change` + `students.move`.
- O'rtada o'tgan guruhda joriy oy eski narxda; qayta o'qishga o'tgan o'quvchiga joriy oy ikkinchi marta yozilmaydi. Guruhning o'z narxi bo'lsa, rahbar belgilamaguncha saqlanadi.
- «Guruhsiz kutish ro'yxati» qilinmadi: guruhsiz o'quvchining hisoblari bekor bo'ladi. O'rniga «yangi guruh ochiladi».

## Dam olish kunlari (2026-12-07, founder)
- Bayram kunlari **tashkilot bo'yicha** belgilanadi (avval maktablar uchun; markaz va bog'cha tanlansa). Ustoz va ota-onaga tabrik faqat ilovada, Telegram xabari yuborilmaydi.
- Belgilash: `schedule.change` ruxsati bor va tashkilotning hamma filiali ochiq xodim (bitta filial rahbari butun markazni yopa olmaydi).

## Kelgan/kelmagan — faqat skan (2026-12-07)
- Ustoz darsda «bor» deb belgilagani «kelgan» hisoblanmaydi; kelgan = shu kuni istalgan terminalda skan.
- Yaqin kelajakda teskarisi (hali qilinmagan, TODO): skan qilmagan o'quvchiga ustoz «keldi» ham, baho ham qo'ya olmaydi.

## Bog'cha menyusi (2026-12-08)
- 10 kunlik menyu **har oyning 1-sanasidan** qayta boshlanadi; bog'cha Du–Sha ishlaydi. Yakshanba va bayram sanoqqa kirmaydi.
- Taom nomlari panelda matn bo'lib turadi (imlo xatosi bo'lsa rasmni qayta yasash shart emas), rasm — faqat patnis surati.

## 2026-12-08: ustoz/xodimni o'chirish
- Butunlay o'chirish faqat izi yo'q hisob uchun (adashib yoki ikki marta qo'shilgan). Tarixi borlar nofaol saqlanadi: baho, davomat va oylik hisobotlari buzilmasin.
- Terminaldan olib tashlash rasm navbatidan alohida va faqat panelda tasdiqlangan amaldan keyin, aniq bitta raqam bo'yicha. Raqam boshqa odamga o'tgan yoki odam qaytarilgan bo'lsa, o'chirilmaydi.

## 2026-12-10: to'lov oyi, davomat jurnali, chek, kutish ro'yxati (founder)
- **To'lov qaysi oy uchun:** to'lov qabul qilishda oy tanlanadi (standart — joriy oy; ro'yxatda joriy oydan iyungacha va qarzi qolgan oldingi oylar). Tanlangan oy **avval shu oyni** yopadi, ortgani keyingi oylarga, so'ng eng eski qarzga (`billing.services.allocate`). Jami qarz/avans o'zgarmaydi. Eski to'lovlarda oy yo'q — eng eski qarzdan.
- **Davomat jurnali** (panel, «Kunlik nazorat» ruxsati): sinf/guruh + oy, katakda kun xulosasi (✓, K, ✗, S, 4/6), fan bo'yicha, Excel.
- **Chek:** o'quv markaz va filiallarida Xprinter 58 mm — standart 58 mm (tik, QR bilan); boshqa tashkilotlarda 80 mm. QR kattalashtirildi (80 mm da 25 mm, 58 mm da 34 mm).
- **Kutayotganlar (faqat o'quv markaz):** guruhsiz o'quvchilar — yangi kelganlar va guruhdan chiqarilganlar. Guruhdan chiqarilgan oy to'liq hisoblanadi, keyingi oydan guruhga joylanguncha hisob yozilmaydi (`billing.Waiting`). Ro'yxatdan belgilab guruhga joylanadi; hisob boshlanish sanasidan (standart — keyingi oyning 1-kuni). O'qishni tashlaganlar — «Markazdan chiqarish». Maktab va bog'chada o'zgarish yo'q; chiqqanlarni qaytarishda sinf/guruh tanlash mumkin.
- **Ustoz sahifasida dars soatlari (maktab):** kun 1…N soat qatorlari bilan ko'rinadi, darsi yo'q soat «Bo'sh» bo'lib turadi (dars yo'q kun — avvalgidek «Bu kuni dars yo'q»). Soatlar soni va vaqti har maktabning o'z jadvalidan (o'zgarmas 8 soatlik ro'yxat emas).
- **Markaz filiali edutizim'dan (founder):** to'liq ma'lumot edutizim'dan olinadi (Excel emas). Eski balans o'tkazilmaydi — hisob 01.12 dan, eski qarz/avans rahbarga Excel. Bazadagi Markaz yozuvlari o'chirilmaydi — moslanadi (ism bizdagi yozilishda, asosiy guruh o'zgarmaydi); edutizim'da yo'q faol o'quvchi «Chiqqanlar»ga (to'lovi bo'lsa — tegilmaydi). Biologiya, Kimyo, Tarix — yangi kurs, 295 000.
- **Terminali yo'q filial (founder):** markaz va bog'chada terminal o'rnatilguncha ota-onaga «kelmagan» holati ko'rsatilmaydi. Qaytarish qo'lda emas — filialga terminal (Qurilmalar) qo'shilganda o'zi yoqiladi.
- **Markaz bosqich sanalari (founder, 10.12):** hammasiga 1-dekabr qo'yilmaydi — edutizim'dagi haqiqiy bosqich sanalari olinadi (ko'pi 01.10–30.12). Boshqa filiallarda rahbarlar kiritadi.
- **Kursni bitirgan (founder, 10.12):** kursni to'liq tugatgan o'quvchi tashlab ketganlardan ajratiladi — «Chiqqanlar» ichida «bitirgan» belgisi va alohida ro'yxat. Bosqich tugashi haqida Telegram ogohlantirish — keyinroq (TODO).

## 2026-12-11: bog'cha menyusi 12 kunlik (founder)
- Har oy 1-kundan boshlanish o'rniga hafta kunlariga bog'langan: 1-hafta dushanba — 1-kun … shanba — 6-kun, 2-hafta — 7…12, aniq 2 haftada takrorlanadi. Bayram sanoqni surmaydi (o'sha kun menyusi tushib qoladi). 1-kun — 14.12.

## 2026-12-12: maktab imtihonlari natijasi (founder)
- 40 kompyuter ~250 o'quvchiga yetmaydi — imtihon qog'ozda, natija tizimga. Imtihon har 2 haftada shanba (12.12 dan), tizim kunni o'zi ochadi; zavuch surishi yoki «bo'lmadi» deyishi mumkin.
- Kiritadi: shu sinfga shu fandan kiradigan ustoz (o'z sinf va fanlari, fanlar ro'yxati/yo'nalish sozlanmaydi). Savollar soni va har o'quvchi nechta topgani; dushanba 17:00 gacha.
- Ota-onaga zavuch/rahbar tasdiqlagandan keyin ko'rinadi: ball (24/30), foiz, jami va dinamika. Boshqa bolalarning bali ko'rsatilmaydi, faqat sinf o'rtachasi. Jurnalga baho bo'lib yozilmaydi.
- Ustozlarga qo'llanma — qisqa ovozli video (sun'iy ovoz, haqiqiy ekranlar, faqat namuna ismlar; haqiqiy o'quvchi ma'lumoti ko'rsatilmaydi). Video repoda saqlanmaydi (`datalar/videolar`).

## 2026-12-12: ustozlarga brauzer bildirishnomasi (founder)
- Ustozlar Telegram botidan foydalanmaydi — e'lon va eslatmalar brauzer bildirishnomasi (Web Push) bilan; Telegram bot ustozga ochilmaydi.
- Bosqich tugashi eslatmasi: 14, 10, 5, 3 kun qolganda va tugash kuni, 09:00 da; guruh ustozi va filial rahbari. Maktab egasi olmaydi (hamma filial — juda ko'p xabar); rahbar Telegram'ga ulangan bo'lsa u yerga ham.
- Har odamga kuniga bitta xabar (bir nechta guruh — ro'yxat bilan). iPhone'da faqat bosh ekranga o'rnatilgan ilovada ishlaydi — ustozlarga ko'rsatma beriladi.

## 2026-12-18: terminal rasmlari — 7091 avtomatik, VIP (founder)
- Maktablarning tashqi IP'si dinamik, shuning uchun 7091 qo'lda ochilmaydi: `hikgw_fw.py` faqat haqiqiy terminallar (ISUP kaliti bilan ulangan yoki maxfiy token bilan davomat yuborgan) IP'siga ochadi. Founder ruxsati bilan (18.12).
- VIP alohida model emas, `User.Role.VIP`: butun yuz navbati (FaceSync/FaceTask/FaceRemoval) foydalanuvchiga bog'langan — qayta yozish kerak bo'lmaydi; boshqa ro'yxatlar rolni aniq tanlagani uchun VIP hech qayerga tushmaydi. Oila a'zolari tizimda yo'q edi — shu sahifadan qo'shiladi.

## 2026-12-13: o'quv markazni ishga tushirish (founder)
- Filial rahbarlari guruhlarni noto'g'ri kiritgan — markaz guruhini o'chirish mumkin: shu guruh qarzlari ham o'chadi, o'quvchilar o'chmaydi («Kutayotganlar»ga), to'langan pul avans bo'lib qoladi. Maktab sinfi va bog'cha guruhi o'chirilmaydi.
- Har filialning alohida kassasi bor: ikki filialda o'qiydigan o'quvchi to'lovi faqat o'sha filialda, o'sha filial guruhi uchun qabul qilinadi. A filialdagi to'lov B filial qarzini yopmaydi.
- Markaz va bog'cha panelida maktab atamalari («sinf», «maktabdan chiqarish») ishlatilmaydi.

## 2026-12-19: takroriy oylik hisob (founder)
- Takroriy yoki xato yozilgan oylik hisobni founder va filial rahbari o'zi bekor qiladi (kassir emas). O'chirilmaydi — bekor qilinadi, kerak bo'lsa tiklanadi; sabab majburiy.
- Bir guruh bir oyda ikki marta hisoblangan bo'lsa — kassir odatda to'liq oyni olgan, shuning uchun to'liq hisob qoladi, ikkinchisi bekor.
- Oldini olish: qo'shimcha guruh asosiy qilinsa, shu oy bitta hisob — yangi guruh narxida (asosiy hisob), qo'shimchasi bekor. «O'tkazish»/«Asosiy qilish» (shu oy ikkala guruhda o'qigan) avvalgidek ikkala hisob qoladi.
- Bekor qilish/tiklash ruxsati markaz direktori va o'quv markaz rahbarida ham bor.

## 2026-12-19: markaz bosh sahifasi kartalari (founder ro'yxatidan)
- «Birinchi darsga kelmagan» — oxirgi 30 kunda qo'shilgan, davomati olingan, lekin bir marta ham «keldi/kechikdi» yo'q (davomat olinmagan yangilar sanalmaydi — ustoz hali belgilamagan).
- «Birinchi to'lov» — bekor qilinmagan birinchi to'lovi shu oyda. «Shu oy ketganlar» — arxiv, tahrirlash ruxsati bilan (ro'yxatdagidek).
- Ro'yxatdagi «Ketma-ket» — kun bo'yicha (maktabda kunda bir necha dars): kunda bir marta ham kelmagan bo'lsa — kelmagan kun; sababli kun sanalmaydi va zanjirni uzmaydi; 60 kundan orqaga qaramaydi.

## 2026-12-20: ota-onalarni Telegram botga ulash (founder)
- Founder «ertalab kirdi degan xabar ota-onaga borsin» dedi — xabar allaqachon bor (Telegram), muammo — ulanmagan ota-onalar (Asosiy 5/522).
- Brauzer bildirishnomasi ota-onalarga qilinmaydi: saytni ochib ruxsat berish kerak, iPhone'da qo'shimcha sozlash; Telegram hammada bor.
- Ro'yxatni sinf rahbari (o'z sinfi) va rahbarlar (hammasi) ko'radi. Sinf rahbariga shaxsiy ulash havolasi (LinkCode) berilmaydi: havola bilan ota-ona hisobiga (baholar, bot orqali parol tiklash) kirish mumkin — faqat raqam orqali ulash.

## 2026-12-21: o'quv markaz dars jadvali (founder)
- Markazda maktabdagi «hafta × dars soati» jadvali o'rniga «xonalar × vaqt» (toq/juft kunlar alohida). Founder edutizim'dagi tartibni (xonalar ustunda, vaqt pastga) emas, bizning namunani (xonalar qatorda, vaqt gorizontal) tanladi.
- Bitta guruhning haftalik jadvali va maktab jadvali o'zgarmaydi. Jadval ma'lumoti guruhdan (kunlar, vaqt, xona) — alohida kiritilmaydi.


## 2026-12-21: kassa qoldig'i va pulni ko'chirish (so'rovnoma javobi; texnik admin founder o'rniga belgiladi)
- Qoldiq **filial bo'yicha** yuritiladi (kassir bo'yicha emas): har filialda bitta kassa, har to'lov turida qoldiq = boshlang'ich + kirim − chiqim ± ko'chirish.
- Boshlang'ich qoldiq — funksiya ishga tushgan kuni kassadagi pul sanab kiritiladi.
- Ko'chirish tasdiqsiz: yozilishi bilan qoldiqqa ta'sir qiladi, javobgarlik yozgan xodimda (jurnalda kim, qachon).
- Hamma tashkilotda: o'quv markaz, maktablar, bog'cha.
- Ko'chirish turlari: naqd → bank hisob raqami; naqd → plastik karta; karta / to'lov tizimi → bank; naqd → rahbar yoki founderga qo'lda (kassadan chiqadi, tushumga ham xarajatga ham kirmaydi); bir filial kassasidan boshqasiga.
- Kvitansiya rasmi ixtiyoriy.
- Qoldiqni ko'radi: founder va rahbariyat (hamma filial), filial rahbari va kassir — o'z filiali kassasini (qoldiq filial bo'yicha bo'lgani uchun kassirning «o'z kassasi» = o'z filiali).

## 2026-12-22: tanlab SMS yuborish va Eskiz matnlari (texnik admin)
- O'quvchilar ro'yxatida (sinf / guruh filtri bilan ham) o'quvchilar belgilanadi → «Tanlanganlarga SMS» yoki filtrdagi hammasiga; avval matn, kimlarga, narx ko'rsatiladi, keyin tasdiqlanadi. Hamma tashkilotda bir xil.
- SMS ota-onalarga (2 tagacha), ota-onasi raqamsiz bo'lsa — o'quvchining o'z raqamiga (qarzdorlar SMS'idagi qoida).
- Tugma faqat «SMS yuborish» ruxsati borlarga (sinf rahbari / ustozga berilmaydi).
- Eskiz kabinetidagi tasdiqlangan matnlar (service va reklama) panelda tanlab qo'shiladi, tashkilotga bog'lanadi. O'zgaruvchili (%w, %d) matnlar hozircha qo'shilmaydi — keyin o'ylanadi.

## 2026-12-25: chorak imtihoni
- Asosiy maktab: 8–10-sinflar exam platformasida, qolganlari qog'ozda. Tibbiyot: hamma sinf qog'ozda; qog'ozdagisini fan ustozi oldingi imtihondagidek kiritadi, zavuch tasdiqlaydi.
- Chorak imtihonini zavuch/rahbar ochadi (o'zi ochilmaydi, bir necha kun davom etishi mumkin). Shu kunlarda va 7 kun yaqinida oddiy 2 haftalik imtihon ochilmaydi (texnik qaror).
- Ustozlar muddati: imtihon kuni 19:00 gacha, zavuch o'zgartira oladi.

## 2026-12-29: to'lovni tasdiqlash, maktabda qo'shimcha guruh (foydalanuvchi)
- Maktab o'quvchisi faqat bitta sinfda: qo'shimcha guruhga qo'shish olib tashlandi (ko'p chalkashlik keltirgan). Prodda ochiq qo'shimcha yozuv yo'q edi.
- To'lov yozilishidan oldin kassir summa va tafsilotni ko'rib tasdiqlaydi.

## 2026-12-29: bahoga izoh (foydalanuvchi)
- Ustoz har bahoga izoh yozmaydi: ko'p vaqt oladi. Maydon qo'shilmaydi; ota-onalardan talab bo'lsa, faqat past baho uchun tayyor sabablar ko'rib chiqiladi.
