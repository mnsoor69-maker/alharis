import os, requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
HF_TOKEN = os.getenv("HF_TOKEN")

def ask_qwen(text):
    try:
        r = requests.post(
            "https://router.huggingface.co/v1/chat/completions",
            headers={"Authorization": f"Bearer {HF_TOKEN}"},
            json={"model": "Qwen/Qwen2.5-72B-Instruct", "messages": [{"role": "user", "content": text}], "max_tokens": 300},
            timeout=20
        )
        print("HF:", r.status_code, r.text[:500])
        return r.json()["choices"][0]["message"]["content"][:800]
    except Exception as e:
        print("HF ERROR:", e)
        return "وصلتني رسالتك، بس الذكاء الاصطناعي ما رد هسي، جرب تاني."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("انا الحارس شغال 👌 قول لي اي حاجة.")

async def reply_ai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = update.message.text
    print("MSG:", txt)
    await update.message.reply_text(f"استلمت: {txt} ... ثواني بفكر ليك")
    ans = ask_qwen(f"رد بلهجة سودانية: {txt}")
    await update.message.reply_text(ans)

async def reply_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("شايف الصورة 👌")

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_ai))
app.add_handler(MessageHandler(filters.PHOTO, reply_photo))
app.run_polling(drop_pending_updates=True)
