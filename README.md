# 🤖 GitHub Actions Workflow Monitor

GitHub Actions'da workflow yiqilsa, **Telegram'ga darhol xabar keladi**. Keyin Gemini AI job loglarini o'qib, **sabab**, **dalil** va **yechim**ni yuboradi.

<p align="center"><img src="docs/flow.svg" alt="GitHub Actions xatosi GitHub App va Vercel orqali Telegramga yetib boradi" width="770"></p>

## ✨ Imkoniyatlar

- App o'rnatilgan barcha repolar kuzatiladi, private'lar ham.
- `failure`, `timed_out` va `startup_failure` haqida xabar beradi.
- AI tahlili alohida xabar bo'lib keladi, asosiy xabarni kechiktirmaydi.
- Xohlasangiz, muvaffaqiyatli run'lar ham tahlil qilinadi.
- Istalgan reponi terminaldan qo'lda tahlil qilish mumkin.

## ⚡ Nega webhook

<p align="center"><img src="docs/compare.svg" alt="Oldingi jadval usuli va hozirgi webhook usuli taqqoslovi" width="770"></p>

Avval GitHub Actions jadvali har 5 daqiqaga qo'yilgan edi, lekin GitHub rejali run'larni bir necha soatga kechiktirishi mumkin. Webhook'da bo'sh tekshiruvlar yo'q, shuning uchun API limiti ham deyarli sarflanmaydi.

## 🚀 O'rnatish

<p align="center"><img src="docs/setup.svg" alt="O'rnatishning besh qadami" width="770"></p>

### 1. Kalitlarni oling

| Nomi | Qayerdan olinadi |
|---|---|
| `GITHUB_TOKEN` | [Fine-grained token](https://github.com/settings/personal-access-tokens/new): **All repositories**, `Actions: Read-only` |
| `TELEGRAM_BOT_TOKEN` | [@BotFather](https://t.me/BotFather) → `/newbot`. Keyin o'z botingizga `/start` yuboring |
| `TELEGRAM_CHAT_ID` | [@userinfobot](https://t.me/userinfobot) → `/start` |
| `GEMINI_API_KEY` | [aistudio.google.com/apikey](https://aistudio.google.com/apikey). Ixtiyoriy: bo'lmasa AI tahlili kelmaydi |
| `WEBHOOK_SECRET` | O'zingiz yaratasiz: `python -c "import secrets; print(secrets.token_hex(32))"` |

Ixtiyoriy: `NOTIFY_ON_SUCCESS=true` (muvaffaqiyatli run'lar haqida ham xabar), `GEMINI_MODEL` (birinchi sinab ko'riladigan model).

### 2. Vercel'ga joylang

Reponi fork qiling, so'ng [vercel.com/new](https://vercel.com/new) da import qiling. **Framework Preset: Other**, Build va Output sozlamalariga tegmang. Yuqoridagi qiymatlarni **Environment Variables** ga kiriting va **Deploy** bosing.

### 3. Manzilni tekshiring

`https://<loyiha>.vercel.app/api/webhook` sahifasi `ok` qaytarishi kerak.

### 4. GitHub App yarating

[github.com/settings/apps/new](https://github.com/settings/apps/new):

| Maydon | Qiymat |
|---|---|
| Webhook URL | `https://<loyiha>.vercel.app/api/webhook` |
| Webhook secret | `WEBHOOK_SECRET` bilan aynan bir xil |
| Repository permissions → Actions | **Read-only** |
| Subscribe to events | **Workflow run** |
| Where can this app be installed | **Only on this account** |

Private key kerak emas.

### 5. App'ni o'rnating

**Install App** → **All repositories**. Keyin **Advanced → Recent Deliveries** da `ping` yashil bo'lishi kerak.

## 🛠 Muammo bo'lsa

| Belgi | Sabab va yechim |
|---|---|
| `/api/webhook` 404 | Vercel boshqa branch'ni deploy qilgan. Production branch'ni tekshiring |
| Delivery javobi `401` | GitHub App va Vercel'dagi secret bir xil emas |
| Delivery javobi `500` | `WEBHOOK_SECRET` kiritilmagan. Kiritib, qayta deploy qiling |
| Delivery javobi `502` | Telegram'ga yuborilmadi. Token va chat ID'ni tekshirib, **Redeliver** bosing |
| Xabar bor, AI tahlili yo'q | `GEMINI_API_KEY` yoki GitHub token ruxsati, muddati. Vercel **Logs** ni ko'ring |

## 💻 Lokal va qo'lda ishlatish

```bash
pip install -r requirements.txt
cp .env.example .env      # keyin .env ichiga kalitlarni yozing
python main.py            # barcha repolarning oxirgi run'ini tekshirish
python main.py --analyze owner/repo          # bitta repo, natija terminalga
python main.py --analyze owner/repo --send   # Telegram'ga ham yuborish
python -m unittest discover -s tests         # testlar
```

`.env` fayli `.gitignore` da, uni commit qilmang.

Actions orqali qo'lda tekshirish ham mumkin: **Actions → GitHub Actions Workflow Monitor → Run workflow**. Buning uchun repo **Secrets** ga `MY_GITHUB_TOKEN` (classic, `repo` va `workflow`), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `GEMINI_API_KEY` qo'shiladi.

## ⚠️ Maxfiylik va cheklovlar

- Log parchalari Google Gemini API'ga yuboriladi, **private repolarniki ham**. Token va parolga o'xshash qiymatlar yashiriladi, lekin bu to'liq kafolat emas.
- Xabar faqat App o'rnatilgan repolardan keladi.
- Xabardagi vaqt UTC bo'yicha.
- Qo'lda tekshiruvda har bir repoda faqat eng oxirgi run ko'riladi.

## 📁 Loyiha tarkibi

| Fayl | Vazifasi |
|---|---|
| `api/webhook.py` | Vercel'dagi webhook qabul qiluvchi |
| `main.py` | Telegram xabari va qo'lda tekshirish |
| `ai.py` | Loglarni yig'ish va Gemini tahlili |
| `vercel.json` | Vercel sozlamalari |
| `tests/` | Webhook testlari |
| `.github/workflows/monitor.yml` | Qo'lda ishga tushirish |
| `docs/` | README sxemalari |
