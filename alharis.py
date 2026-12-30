import os, requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
HF_TOKEN = os.getenv("HF_TOKEN")

def ask_qwen(text):
    headers = {"Authorization": f"Bearer {HF_TOKEN}"}
    for model in ["Qwen/Qwen2.5-7B-Instruct", "meta-llama/Meta-Llama-3.1-8B-Instruct"]:
        try:
            r = requests.post(
                "https://router.huggingface.co/v1/chat/completions",
                headers=headers,
                json={"model": model, "messages": [{"role": "user", "content": f"رد بلهجة سودانية بسيطة: {text}"}], "max_tokens": 300},
                timeout=25
            )
            print("HF", model, r.status_code, r.text[:500])
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"][:800]
        except Exception as e:
            print("ERR", e)
    return "التوكن حق HuggingFace فيهو مشكلة، اتأكد من HF_TOKEN في Railway."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("انا الحارس شغال 👌 قول لي اي حاجة.")

async def reply_ai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ans = ask_qwen(update.message.text)
    await update.message.reply_text(ans)

async def reply_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("شايف الصورة 👌 وصف لي فيها شنو.")

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_ai))
app.add_handler(MessageHandler(filters.PHOTO, reply_photo))
app.run_polling(drop_pending_updates=True)
