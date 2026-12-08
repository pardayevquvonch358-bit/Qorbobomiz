QORBOBO SOVG‘ASI — Render uchun loyiha

1) Render'da yangi Background Worker yarating.
2) GitHub repository'ga ushbu ZIP ichidagi fayllarni joylang.
3) Render Build Command: pip install -r requirements.txt
4) Render Start Command: python bot.py
5) Environment Variables:
   BOT_TOKEN = BotFather bergan YANGI token
   CHANNELS = @Quvonch_mumin616
   CHANNEL_URL = https://t.me/Quvonch_mumin616
   PORT = 10000
   WEBAPP_URL = (Mini App HTTPS manzili bo‘lsa kiriting, aks holda bo‘sh qoldiring)

MUHIM:
- Bot @Quvonch_mumin616 kanalida ADMIN bo‘lishi kerak.
- Botga kanal a'zolarini ko‘rish/obunani tekshirish uchun administrator huquqi bering.
- Kanal ochiq bo‘lishi va @username to‘g‘ri yozilishi kerak.
- Bot tokenini hech qachon kodga yoki ommaviy GitHub repository'ga yozmang.
- Avval oshkor bo‘lgan tokenni BotFather orqali bekor qilib, yangisini yarating.
- Render'da polling ishlatilgani uchun Web Service emas, Background Worker tanlang.
- PORT health-check server uchun ishlatiladi; Background Worker'da portga tashqi routing shart emas.

Majburiy obuna:
- /start bosilganda tekshiriladi.
- Obuna bo‘lmaguncha menyu va bot funksiyalari ochilmaydi.
- Obuna bo‘lgach «Obunani tekshirish» tugmasi orqali davom etadi.
- Guruhdagi Yashirin Qorbobo buyruqlari obuna tekshiruviga bog‘lanmagan.

Eslatma:
Bu boshlang‘ich professional loyiha. Deploydan keyin Telegram'da /start, obuna tekshiruvi,
test yaratish, natijalar va guruh qur'asini alohida sinab ko‘ring.

Mini App: webapp/index.html
- Ushbu papkani HTTPS qo‘llaydigan statik hostingga (masalan GitHub Pages) joylang.
- Hosil bo‘lgan HTTPS manzilini Render Environment Variables ichida WEBAPP_URL sifatida kiriting.
- Telegram BotFather orqali Mini App domenini sozlang.
