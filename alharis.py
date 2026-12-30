import os, logging, subprocess, uuid, textwrap
import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
import edge_tts
from PIL import Image, ImageDraw, ImageFont

TOKEN = os.getenv("TELEGRAM_TOKEN")
GEMINI_KEY = os.getenv("GEMINI_KEY")
MODEL = "gemini-flash-latest"
VOICE = "ar-SA-HamedNeural"
logging.basicConfig(level=logging.INFO)

async def brain(text: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={GEMINI_KEY}"
    prompt = f"اكتب سكربت فيديو 15 ثانية باللهجة السعودية، حماسي، عن: {text}. السكربت بس، بدون مقدمات، أقل من 40 كلمة."
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(url, json={"contents":[{"parts":[{"text":prompt}]}]})
        print(f"GEMINI STATUS: {r.status_code}")
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]

def make_image(script: str) -> str:
    path = f"/tmp/{uuid.uuid4()}.jpg"
    img = Image.new("RGB", (1080, 1920), (10, 10, 20))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 50)
    except:
        font = ImageFont.load_default()
    d.text((80, 800), textwrap.fill(script, width=22), fill=(255, 255, 255), font=font)
    d.text((80, 1700), "@vialharis", fill=(255, 200, 0), font=font)
    img.save(path)
    return path

async def make_video(script: str) -> str:
    image_path = make_image(script)
    audio = f"/tmp/{uuid.uuid4()}.mp3"
    video = f"/tmp/{uuid.uuid4()}.mp4"
    communicate = edge_tts.Communicate(script, VOICE)
    await communicate.save(audio)
    cmd = ["ffmpeg","-y","-loop","1","-i",image_path,"-i",audio,"-vf","scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-shortest",video]
    subprocess.run(cmd, check=True, capture_output=True)
    return video

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("أنا الحارس 🔥\nارسل اسم المنتج، وأنا بعمل ليك فيديو كامل بصوت سعودي.")

async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    msg = await update.message.reply_text("تمام، بجهز ليك الفيديو كامل بالصوت... ⏳")
    try:
        script = await brain(text)
        await msg.edit_text(f"السكربت:\n{script}\n\nبعمل الصوت والفيديو هسي...")
        video = await make_video(script)
        await update.message.reply_video(video=video, caption=f"{script}\n\n@vialharis")
        await update.message.reply_text("انشر ولا اعدل؟", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ تمام - انشر", callback_data="ok")],[InlineKeyboardButton("❌ رفض", callback_data="no")]]))
    except Exception as e:
        logging.error(f"ERROR: {e}")
        await msg.edit_text(f"حصل خطأ: {e}")

async def btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    await q.edit_message_text("تم النشر ✅ @vialharis" if q.data=="ok" else "تمام، ارسل تعديلك.")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
app.add_handler(CallbackQueryHandler(btn))
app.run_polling()
