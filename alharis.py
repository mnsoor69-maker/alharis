import os, json, requests
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
HF_TOKEN = os.getenv("HF_TOKEN")
MODEL = "Qwen/Qwen2.5-7B-Instruct"
MEMORY_FILE = "memory.json"

def load_memory():
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"facts": [], "chat": []}

def ask_qwen(text):
    headers = {"Authorization": f"Bearer {HF_TOKEN}"}
    payload = {
        "model": "Qwen/Qwen2.5-72B-Instruct",
        "messages": [{"role": "user", "content": f"انت الحارس، مساعد سوداني. رد بلهجة سودانية بسيطة: {text}"}],
        "max_tokens": 300,
        "temperature": 0.7
    }
    try:
        r = requests.post("https://router.huggingface.co/v1/chat/completions", headers=headers, json=payload, timeout=60)
        out = r.json()
        return out["choices"][0]["message"]["content"][:800]
    except:
        return "النت تقيل شوية، جرب تاني."
    r = requests.post(f"https://api-inference.huggingface.co/models/{MODEL}", headers=headers, json=payload, timeout=60)
    try:
        out = r.json()
        if isinstance(out, list):
            return out[0].get("generated_text", "")[-800:]
        return str(out)[:800]
    except:
        return "النت تقيل شوية، جرب تاني."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("انا الحارس شغال 👌 قول لي اي حاجة.")

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    reply = ask_qwen(text)
    memory["chat"].append({"user": text, "bot": reply})
    memory["chat"] = memory["chat"][-20:]
    save_memory(memory)
    await update.message.reply_text(reply)

async def remember(update: Update, context: ContextTypes.DEFAULT_TYPE):
    fact = " ".join(context.args)
    if fact:
        memory["facts"].append(fact)
        save_memory(memory)
        await update.message.reply_text(f"حفظتها في الزاكرة: {fact}")
    else:
        await update.message.reply_text("اكتب كدا: /remember انا اسمي ...")

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("remember", remember))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
    print("الحارس شغال...")
    app.run_polling()

if __name__ == "__main__":
    main()
