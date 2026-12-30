import os, requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
HF_TOKEN = os.getenv("HF_TOKEN")

def ask_qwen(text):
    headers = {"Authorization": f"Bearer {HF_TOKEN}"}
    payload = {
        "model": "Qwen/Qwen2.5-72B-Instruct",
        "messages": [{"role": "user", "content": f"انت الحارس، رد بلهجة سودانية بسيطة: {text}"}],
        "max_tokens": 300,
        "temperature": 0.7
    }
    try:
        r = requests.post("https://router.huggingface.co/v1/chat/completions", headers=headers, json=payload, timeout=60)
        out = r.json()
        return out["choices"][0]["message"]["content"][:800]
    except:
        return "النت تقيل شوية، جرب تاني."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("انا الحارس شغال 👌 قول لي اي حاجة.")

async def reply_ai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ans = ask_qwen(update.message.text)
    await update.message.reply_text(ans)

async def reply_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("شايف الصورة 👌 وصف لي فيها شنو، وانا ارد عليك.")

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_ai))
app.add_handler(MessageHandler(filters.PHOTO, reply_photo))
app.run_polling()
