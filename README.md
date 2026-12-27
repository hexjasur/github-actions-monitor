# 🤖 GitHub Actions Workflow Monitor

GitHub hisobingizdagi repolarning workflow'larini kuzatadi. Biror workflow yiqilsa, **Gemini AI job loglarini o'qib sababini tushuntiradi** va natijani Telegram botingizga yuboradi.

## ✨ Imkoniyatlar

- Shaxsiy, ommaviy va a'zo bo'lgan repolarni kuzatadi (oxirgi yangilangan 100 tagacha).
- `failure`, `timed_out` va `startup_failure` holatlari haqida xabar beradi.
- AI tahlili: **sabab**, logdan **dalil** va tuzatish uchun **yechim**.
- Xohlasangiz, muvaffaqiyatli run'lar ham tahlil qilinadi: nima bajarildi, qanday ogohlantirishlar bor.
- Bir run haqida bir marta xabar beradi. Telegram'ga yuborilmasa, keyingi safar qayta urinadi.
- Istalgan reponi qo'lda tahlil qilish mumkin.

## 📨 Xabar namunasi

```text
🚨 GitHub Actions xatoligi!

📁 Repo: username/my-project
⚙️ Workflow: CI
🌿 Branch: main
👤 Muallif: username
💬 Commit: update dependencies
❌ Xato qismi: Job: test, Step: Kutubxonalarni o'rnatish
🕒 Vaqt: 2026-01-15 10:30:00

💡 AI tahlili:
SABAB: requirement.txt nomli fayl topilmadi.
DALIL: ERROR: Could not open requirements file: 'requirement.txt'
YECHIM: pip buyrug'idagi fayl nomini requirements.txt qiling.

🔗 Loglarni ochish
```

## ⚡ Tezkor xabar: Vercel webhook (tavsiya etiladi)

GitHub run tugashi bilan `api/webhook.py` ga xabar yuboradi. Xato xabari darhol, AI tahlili undan keyin alohida xabar bo'lib keladi.

1. **Vercel:** [vercel.com/new](https://vercel.com/new) da shu reponi import qiling. Framework: **Other**.
2. **Environment Variables:**

| Nomi | Qiymati |
|---|---|
| `GITHUB_TOKEN` | Fine-grained token: **All repositories**, `Actions: Read-only` |
| `TELEGRAM_BOT_TOKEN` | Bot token |
| `TELEGRAM_CHAT_ID` | Chat ID |
| `GEMINI_API_KEY` | Gemini kaliti (ixtiyoriy) |
| `WEBHOOK_SECRET` | O'zingiz yaratgan uzun tasodifiy satr |
| `NOTIFY_ON_SUCCESS` | Ixtiyoriy, `true` yoki `false` |

3. **Deploy** qiling. `https://<loyiha>.vercel.app/api/webhook` sahifasi `ok` qaytarishi kerak.
4. **GitHub App:** [github.com/settings/apps/new](https://github.com/settings/apps/new)
   - Webhook URL: yuqoridagi manzil. Secret: `WEBHOOK_SECRET` bilan bir xil.
   - Repository permissions: `Actions: Read-only`.
   - Subscribe to events: **Workflow run**.
   - Where can this app be installed: **Only on this account**.
5. App sahifasida **Install App** → **All repositories**.

Yetkazilgan xabarlarni App sozlamalaridagi **Advanced → Recent Deliveries** da ko'rish va qayta yuborish mumkin.

## 🚀 Qo'shimcha: GitHub Actions orqali qo'lda tekshirish

### 1. Reponi nusxalang

Fork qiling yoki fayllarni o'zingizning yangi repongizga push qiling. Private repo tavsiya etiladi. Fork'da **Actions** bo'limini alohida yoqish kerak.

### 2. Kalitlarni oling

| Kalit | Qayerdan olinadi |
|---|---|
| GitHub token | [github.com/settings/tokens](https://github.com/settings/tokens) → classic token, `repo` va `workflow` ruxsatlari |
| Telegram bot token | [@BotFather](https://t.me/botfather) → `/newbot`. Keyin o'z botingizga `/start` yuboring |
| Telegram chat ID | [@userinfobot](https://t.me/userinfobot) → `/start` |
| Gemini API key (ixtiyoriy) | [aistudio.google.com](https://aistudio.google.com/) → **Get API Key** |

### 3. Secret'larni qo'shing

**Settings → Secrets and variables → Actions → Secrets:**

| Nomi | Qiymati |
|---|---|
| `MY_GITHUB_TOKEN` | GitHub token |
| `TELEGRAM_BOT_TOKEN` | Bot token |
| `TELEGRAM_CHAT_ID` | Chat ID |
| `GEMINI_API_KEY` | Gemini kaliti. Bo'lmasa xabar AI tahlilisiz keladi |

**Variables** bo'limi (ixtiyoriy):

| Nomi | Vazifasi |
|---|---|
| `NOTIFY_ON_SUCCESS` | `true` bo'lsa, muvaffaqiyatli run'lar haqida ham xabar keladi (Gemini so'rovlari ko'payadi) |
| `GEMINI_MODEL` | Birinchi sinab ko'riladigan model |

### 4. Ishga tushiring

**Actions → GitHub Actions Workflow Monitor → Run workflow.**

Jadval olib tashlangan: GitHub rejali run'larni bir necha soatga kechiktirishi mumkin edi.

## 💻 Lokal ishlatish

```bash
pip install -r requirements.txt
cp .env.example .env      # keyin .env ichiga kalitlarni yozing
python main.py
```

Lokalda GitHub token o'zgaruvchisi `GITHUB_TOKEN` deb nomlanadi. `.env` fayli `.gitignore` da, uni commit qilmang.

### Bitta reponi tahlil qilish

```bash
python main.py --analyze owner/repo          # oxirgi tugagan run, natija terminalga
python main.py --analyze owner/repo --send   # Telegram'ga ham yuboradi
```

## 🧠 AI tahlili qanday ishlaydi

1. Run'ning job va step holatlari hamda loglari olinadi.
2. Logdan xato va ogohlantirish qatorlari, shuningdek oxirgi qismi ajratiladi.
3. Token va parolga o'xshash qiymatlar yashiriladi.
4. Gemini'ga yuboriladi: `gemini-3.5-flash`, javob bermasa `gemini-flash-lite-latest`, so'ng `gemini-flash-latest`.

Javob bir daqiqa yoki undan ko'proq kutilishi mumkin.

## ⚠️ Maxfiylik va cheklovlar

- Log parchalari Google Gemini API'ga yuboriladi, **private repolarniki ham**. Maxfiy qiymatlarni yashirish to'liq kafolat bermaydi. Istamasangiz, `GEMINI_API_KEY` ni qo'ymang.
- Actions logida private repo nomlari yashiriladi.
- Qo'lda tekshiruvda har bir repoda faqat eng oxirgi run ko'riladi (webhook'da har bir run keladi). Ikki tekshiruv orasida yiqilib, ortidan boshqa run boshlangan bo'lsa, xato o'tib ketadi.
- Birinchi ishga tushirishda repolardagi mavjud oxirgi xatolar haqida ham xabar keladi.

## 📁 Loyiha tarkibi

| Fayl | Vazifasi |
|---|---|
| `main.py` | Repolarni tekshirish va Telegram'ga xabar yuborish |
| `ai.py` | Loglarni yig'ish va Gemini tahlili |
| `api/webhook.py` | Vercel'dagi webhook qabul qiluvchi |
| `vercel.json` | Vercel sozlamalari |
| `.github/workflows/monitor.yml` | Qo'lda ishga tushirish |
| `.env.example` | Sozlamalar namunasi |
| `requirements.txt` | Python kutubxonalari |
