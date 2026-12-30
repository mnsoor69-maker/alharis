import os
import base64
import subprocess
import asyncio
import httpx
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from PIL import Image, ImageDraw, ImageFont

# المفاتيح من Railway
GEMINI_KEY = os.environ.get("GEMINI_KEY")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")

# 1 - العقل: يكتب السكربت
async def brain(prompt: str):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={GEMINI_KEY}"
    payload = {
        "contents": [{"parts": [{"text": f"اكتب سكربت فيديو تيك توك 15 ثانية باللهجة السعودية عن: {prompt}. ارجع السكربت بس بدون مقدمات."}]}]
    }
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(url, json=payload)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

# 2 - الصوت: من نفس Gemini - بدون gTTS وبدون edge-tts
async def gemini_tts(script: str, audio_path: str):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key={GEMINI_KEY}"
    payload = {
        "contents": [{"parts": [{"text": f"قل باللهجة السعودية: {script}"}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": "Kore"}
                }
            }
        }
    }
    async with httpx.AsyncClient(timeout=90) as c:
        r = await c.post(url, json=payload)
        r.raise_for_status()
        data = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
        open(audio_path, "wb").write(base64.b64decode(data))

# 3 - الفيديو: صورة + صوت
def make_video(script: str, audio: str, video: str):
    img = Image.new("RGB", (720, 1280), (10, 10, 20))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 40)
    except:
        font = ImageFont.load_default()
    d.text((40, 500), "Alharis", fill=(255, 200, 0), font=font)
    d.text((40, 580), script[:120], fill=(255, 255, 255), font=font)
    img.save("/tmp/bg.jpg")
    subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1", "-i", "/tmp/bg.jpg",
        "-i", audio,
        "-shortest",
        "-vf", "scale=720:1280",
        "-c:v", "libx264",
        "-c:a", "aac",
        video
    ], check=True)

# 4 - استقبال الرسائل
async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    msg = await update.message.reply_text("بجهز فيديوك...")
    script = ""
    try:
        script = await brain(text)
        audio = "/tmp/audio.wav"
        video = "/tmp/out.mp4"
        await gemini_tts(script, audio)
        make_video(script, audio, video)
        await update.message.reply_video(video=open(video, "rb"), caption=script)
        await msg.delete()
    except Exception as e:
        await msg.edit_text(f"خطأ الصوت الحقيقي:\n{e}\n\nالسكربت:\n{script if script else text}")

# 5 - تشغيل البوت
app = Application.builder().token(TELEGRAM_TOKEN).build()
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
app.run_polling()
