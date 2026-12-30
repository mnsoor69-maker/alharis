import os, requests
from pyrogram import Client, filters

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
HF_TOKEN = os.getenv("HF_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))

app = Client("alharis", api_id=API_ID, api_hash=API_HASH, bot_token=TELEGRAM_TOKEN)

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

@app.on_message(filters.command("start"))
async def start(client, message):
    await message.reply_text("انا الحارس شغال 👌 قول لي اي حاجة.")

@app.on_message(filters.text & ~filters.command(["start"]))
async def reply_ai(client, message):
    ans = ask_qwen(message.text)
    await message.reply_text(ans)

@app.on_message(filters.photo)
async def reply_photo(client, message):
    await message.reply_text("شايف الصورة 👌 وصف لي فيها شنو، وانا ارد عليك.")

app.run()
