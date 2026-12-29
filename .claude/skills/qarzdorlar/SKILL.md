---
name: qarzdorlar
description: Qarzdorlar Excel faylini (dashboard, tashkilotlar, chiqib ketganlar) saytdagi yangi ma'lumot bilan yangilaydi; foydalanuvchi yozgan holat, va'da sanasi va izohlar saqlanadi. "Qarzdorlar ro'yxatini yangila" deyilganda.
argument-hint: "[eski fayl yo'li]"
---

# Qarzdorlar faylini yangilash

`bash .claude/skills/qarzdorlar/refresh.sh ["eski fayl"]` (~1 daqiqa). Eski fayl berilmasa — ish stolidagi eng oxirgi «Qarzdorlar boshqaruvi …xlsx». Serverdan faqat o'qiydi; eski fayl o'zgarmaydi, yangisi yoniga saqlanadi.

- Eski fayl Excel'da ochiq bo'lsa, foydalanuvchiga avval saqlashini ayt.
- «To'ladi» deb belgilangan, lekin tizimda hali qarzdor bo'lganlar «Tekshiruv» ustunida chiqadi: to'lov tizimga kiritilmagan bo'lishi mumkin.
- Tekshir: «xato kataklar: 0», odamlar va guruhlar jami bir xil, ko'chgan holatlar soni eski fayldagidan ro'yxatdan chiqqanlarni ayirganda to'g'ri keladi.

Javob: fayl nomi; tashkilotlar bo'yicha soni va summasi; oldingisidan farqi (nechta kishi to'lagan, nechta yangi); «To'ladi»-yu tizimda yo'qlar soni. Fayl shaxsiy ma'lumotli: gitga, kanalga, ochiq havolaga qo'yilmaydi.
