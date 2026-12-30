import os, requests, subprocess, uuid, re, asyncio
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from PIL import Image, ImageDraw, ImageFont
import edge_tts

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
HF_TOKEN = os.getenv("HF_TOKEN")
USER_DATA = {}

def ask_qwen(text):
    headers = {"Authorization": f"Bearer {HF_TOKEN}"}
    for model in ["Qwen/Qwen2.5-7B-Instruct", "meta-llama/Meta-Llama-3.1-8B-Instruct"]:
        try:
            r = requests.post(
                "https://router.huggingface.co/v1/chat/completions",
                headers=headers,
                json={"model": model, "messages": [{"role": "user", "content": f"رد بلهجة سعودية بسيطة: {text}"}], "max_tokens": 300},
                timeout=25
            )
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"][:800]
        except:
            pass
    return "جرب مرة ثانية."

def prepare_frame(image_path, price):
    base = Image.open(image_path).convert("RGB").resize((720, 1280))
    draw = ImageDraw.Draw(base, "RGBA")
    draw.rectangle([0, 1100, 720, 1280], fill=(0, 0, 0, 180))
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 55)
        font2 = ImageFont.truetype("DejaVuSans.ttf", 35)
    except:
        font = ImageFont.load_default(); font2 = font
    draw.text((40, 1120), f"PRICE: {price}", fill=(255, 255, 0), font=font)
    draw.text((40, 1190), "Order Now - اطلب الحين", fill=(255, 255, 255), font=font2)
    if os.path.exists("logo.png"):
        try:
            logo = Image.open("logo.png").convert("RGBA"); logo.thumbnail((180, 180))
            base.paste(logo, (20, 20), logo)
        except:
            pass
    out = f"/tmp/frame_{uuid.uuid4().hex[:6]}.jpg"
    base.save(out, quality=90)
    return out

async def make_voice(text, out):
    t = edge_tts.Communicate(text, voice="ar-SA-HamedNeural")
    await t.save(out)

async def make_video(image_path, price, voice_text=None):
    uid = uuid.uuid4().hex[:8]
    frame = prepare_frame(image_path, price)
    audio_path = f"/tmp/{uid}.mp3"
    final_video = f"/tmp/{uid}.mp4"
    if not voice_text:
        voice_text = f"عرض خاص! هالمنتج بس بسعر {price}، اطلب الحين قبل ما يخلص العرض."
    await make_voice(voice_text, audio_path)
    cmd = ["ffmpeg","-y","-loop","1","-i",frame,"-i",audio_path,"-vf","scale=720:1280,zoompan=z='min(zoom+0.001,1.15)':d=240:s=720x1280:fps=30","-t","8","-pix_fmt","yuv420p","-shortest",final_video]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return final_video

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("هلا، انا الحارس شغال 👌\n\nارسل صورة المنتج واكتب السعر معها، مثال: 5000\nوبسوي لك فيديو احترافي بالصوت السعودي واللوغو والسعر.\n\nبعد الفيديو تقدر تقول:\nعدل السعر لـ 6000\nعدل الصوت خليه عرض اليوم بس")

async def reply_ai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.message.from_user.id
    txt = update.message.text.strip()
    if txt.startswith("عدل") and uid in USER_DATA:
        data = USER_DATA[uid]
        m = re.search(r"(\d+)", txt)
        if "السعر" in txt and m:
            data["price"] = m.group(1)
            await update.message.reply_text(f"تمام، عدلت السعر لـ {data['price']} ... بسوي الفيديو مرة ثانية")
            video = await make_video(data["image"], data["price"], data.get("voice"))
            await update.message.reply_video(video=video, caption=f"🔥 بعد التعديل - السعر: {data['price']}")
            return
        if "الصوت" in txt:
            new_voice = txt.replace("عدل الصوت", "").replace("خليه", "").replace("خليهو", "").strip()
            if new_voice:
                data["voice"] = new_voice
                await update.message.reply_text("تمام، عدلت الصوت ... بسوي الفيديو مرة ثانية")
                video = await make_video(data["image"], data["price"], data["voice"])
                await update.message.reply_video(video=video, caption=f"🔥 بعد التعديل - السعر: {data['price']}")
                return
        await update.message.reply_text("قل: عدل السعر لـ 6000  أو  عدل الصوت خليه ...")
        return
    await update.message.reply_text(ask_qwen(txt))

async def reply_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.message.from_user.id
    price = update.message.caption or "اسأل عن السعر"
    await update.message.reply_text(f"استلمت الصورة ✅ بسوي لك الفيديو بالسعر: {price}")
    try:
        photo = await update.message.photo[-1].get_file()
        img = f"/tmp/{uid}.jpg"
        await photo.download_to_drive(img)
        USER_DATA[uid] = {"image": img, "price": price, "voice": None}
        video = await make_video(img, price)
        await update.message.reply_video(video=video, caption=f"🔥 عرض خاص - السعر: {price}\nلو تبي تعديل قل: عدل السعر لـ 6000")
    except Exception as e:
        print("VIDEO ERR:", e)
        await update.message.reply_text("الفيديو ما انعمل، تأكد انك رافع logo.png وان ffmpeg شغال.")

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_ai))
app.add_handler(MessageHandler(filters.PHOTO, reply_photo))
app.run_polling(drop_pending_updates=True)
