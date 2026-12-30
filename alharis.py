import os, logging, asyncio, uuid
import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

logging.basicConfig(level=logging.INFO)
TOKEN = os.environ["TELEGRAM_TOKEN"]
OWNER_ID = int(os.environ["OWNER_ID"])
CHANNEL_ID = os.environ.get("CHANNEL_ID", "@vialharis")
GEMINI_KEY = os.environ["GEMINI_KEY"]
MODEL = "gemini-flash-latest"

os.makedirs("saved", exist_ok=True)
FILES = {}
async def brain(text: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={GEMINI_KEY}"
    prompt = f"اكتب سكربت فيديو 15 ثانية باللهجة السعودية، حماسي، عن: {text}. ومعاهو كابشن جاهز مع @vialharis"
    try:
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.post(url, json={"contents":[{"parts":[{"text":prompt}]}]})
            print(f"GEMINI STATUS: {r.status_code}")
            print(f"GEMINI RESPONSE: {r.text[:500]}")
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print(f"GEMINI ERROR: {e}")
        return "العقل ما قدر يكتب هسي، جرب تاني."

async def send_long(msg, text):
    for i in range(0, len(text), 4000):
        await msg.reply_text(text[i:i+4000])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID: return
    await update.message.reply_text("هلا يا حارس 🔥\nارسل فكرة بالكتابة وانا اكتب ليك السكربت، او ارسل فيديو / صورة وانا اجهزو للنشر.")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID: return
    await update.message.reply_text("العقل شغال... 🇸🇦")
    script = await brain(update.message.text)
    await send_long(update.message, script)

async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID: return
    msg = update.message
    file, is_video = None, False
    if msg.video: file = await msg.video.get_file(); is_video = True
    elif msg.photo: file = await msg.photo[-1].get_file()
    elif msg.document: file = await msg.document.get_file()
    else: return
    ext = "mp4" if is_video else "jpg"
    fid = uuid.uuid4().hex[:8]
    path = f"saved/{fid}.{ext}"
    FILES[fid] = path
    await file.download_to_drive(path)
    kb = [[InlineKeyboardButton("تمام - انشر ✅", callback_data=f"ok:{fid}")],[InlineKeyboardButton("رفض ❌", callback_data=f"no:{fid}")]]
    caption = "اراجعو ليك؟\nانشر ولا اعدل؟\n\n@vialharis"
    if is_video:
        with open(path,'rb') as v: await msg.reply_video(video=v, caption=caption, reply_markup=InlineKeyboardMarkup(kb))
    else:
        with open(path,'rb') as p: await msg.reply_photo(photo=p, caption=caption, reply_markup=InlineKeyboardMarkup(kb))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if q.from_user.id != OWNER_ID: return
    action, fid = q.data.split(":",1)
    path = FILES.get(fid)
    if not path or not os.path.exists(path):
        await q.edit_message_caption("الملف ده اتمسح او البوت اتعمل ليهو ريستارت"); return
    if action == "no":
        os.remove(path); FILES.pop(fid,None)
        await q.edit_message_caption("تم الرفض ❌"); return
    try:
        if path.endswith(".mp4"):
            with open(path,'rb') as v: await context.bot.send_video(chat_id=CHANNEL_ID, video=v, caption="@vialharis")
        else:
            with open(path,'rb') as p: await context.bot.send_photo(chat_id=CHANNEL_ID, photo=p, caption="@vialharis")
        await q.edit_message_caption("تم النشر ✅ @vialharis")
    except Exception as e:
        await q.edit_message_caption(f"ما قدرت انشر: {e}")

async def post_init(app):
    await app.bot.delete_webhook(drop_pending_updates=True)

if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.VIDEO | filters.PHOTO | filters.Document.IMAGE | filters.Document.VIDEO, handle_media))
    app.add_handler(CallbackQueryHandler(button))
    print("الحارس + العقل شغالين")
    app.run_polling()
