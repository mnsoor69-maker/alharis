import os
import subprocess
import asyncio
import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
from PIL import Image, ImageDraw, ImageFont

GEMINI_KEY = os.environ.get("GEMINI_KEY")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")

MODELS = ["gemini-2.5-flash", "gemini-2.0-flash"]

async def brain(prompt: str, kind: str):
    if kind == "idea":
        q = f"حول الفكرة دي لقصة تيك توك مشوقة 30 ثانية باللهجة السعودية: {prompt}. ارجع القصة بس."
    elif kind == "image":
        q = f"اكتب وصف مشوق 15 ثانية باللهجة السعودية للصورة دي: {prompt}. ارجع الوصف بس."
    else:
        q = f"اكتب سكربت فيديو تيك توك 15 ثانية باللهجة السعودية عن: {prompt}. ارجع السكربت بس."
    for model in MODELS:
        for attempt in range(2):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}"
                payload = {"contents": [{"parts": [{"text": q}]}]}
                async with httpx.AsyncClient(timeout=60) as c:
                    r = await c.post(url, json=payload)
                    if r.status_code in [503, 429]:
                        await asyncio.sleep(2)
                        continue
                    r.raise_for_status()
                    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            except Exception:
                continue
    return prompt

def make_video(text: str, video: str, image_path: str = None):
    if image_path and os.path.exists(image_path):
        img = Image.open(image_path).convert("RGB").resize((720, 1280))
    else:
        img = Image.new("RGB", (720, 1280), (10, 10, 25))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 40)
    except Exception:
        font = ImageFont.load_default()
    d.text((40, 100), "Alharis", fill=(255, 200, 0), font=font)
    d.text((40, 600), "New Video", fill=(255, 255, 255), font=font)
    img.save("/tmp/bg.jpg")
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg = "ffmpeg"
    subprocess.run([ffmpeg, "-y", "-loop", "1", "-i", "/tmp/bg.jpg", "-t", "15", "-vf", "scale=720:1280", "-c:v", "libx264", video], check=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = [
        [InlineKeyboardButton("🎬 فيديو بدون صوت", callback_data="silent")],
        [InlineKeyboardButton("💡 فكرة لفيديو", callback_data="idea")],
        [InlineKeyboardButton("🖼️ صورة لفيديو", callback_data="image")],
    ]
    await update.message.reply_text("اختار نوع الفيديو:", reply_markup=InlineKeyboardMarkup(kb))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    context.user_data["mode"] = q.data
    if q.data == "image":
        await q.edit_message_text("ارسل الصورة هسي 📸")
    elif q.data == "idea":
        await q.edit_message_text("ارسل فكرتك هسي 💡 مثال: واحد لقى كنز")
    else:
        await q.edit_message_text("ارسل موضوع الفيديو هسي 🎬 مثال: النجاح")

async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mode = context.user_data.get("mode", "silent")
    msg = await update.message.reply_text("بجهز فيديوك...")
    try:
        image_path = None
        text = ""
        if update.message.photo:
            photo = await update.message.photo[-1].get_file()
            image_path = "/tmp/user.jpg"
            await photo.download_to_drive(image_path)
            text = update.message.caption or "صورة جميلة"
            mode = "image"
        else:
            text = update.message.text or ""
        script = await brain(text, mode)
        video = "/tmp/out.mp4"
        make_video(script, video, image_path)
        await update.message.reply_video(video=open(video, "rb"), caption=script)
        await msg.delete()
    except Exception as e:
        await msg.edit_text(f"حصل خطأ:\n{e}")

app = Application.builder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CallbackQueryHandler(button))
app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO) & ~filters.COMMAND, handle))
app.run_polling()
