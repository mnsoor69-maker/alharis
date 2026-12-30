import os
import re
import json
import subprocess
import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes, PicklePersistence
from PIL import Image, ImageDraw, ImageFont

# ===== إعدادات =====
GEMINI_KEY = os.environ.get("GEMINI_KEY")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
MODELS = ["gemini-2.0-flash", "gemini-2.5-flash"]
MEMORY_FILE = "memory.json"

# ===== 💾 الذاكرة =====
def load_memory(context=None):
    if context and context.user_data.get("memory"):
        return context.user_data["memory"]
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "user_topics" in data:
                    return data
        except Exception:
            pass
    return {"user_topics": [], "videos": []}

def save_memory(mem, context=None):
    if context:
        context.user_data["memory"] = mem
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

# ===== 🧠 استدعاء Gemini =====
async def call_gemini(prompt: str):
    if not GEMINI_KEY:
        return ""
    for model in MODELS:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}"
            async with httpx.AsyncClient(timeout=60) as c:
                r = await c.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                if r.status_code == 200:
                    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                if r.status_code in [429, 503]:
                    continue
        except Exception:
            continue
    return ""

def parse_json_safe(txt: str):
    if not txt:
        return None
    txt = txt.replace("```json", "").replace("```", "").strip()
    m = re.search(r"\{.*\}", txt, re.DOTALL)
    if m:
        try:
            data = json.loads(m.group(0))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return None

# ===== 🔍 البحث - بدون DuckDuckGo المحظور =====
async def search_trend(topic: str):
    q = f"شنو ترند تيك توك الحالي عن: {topic}؟ اديني 3 نقاط: شنو الهوك الشغال هسي، وشنو الناس بتحب تشوفو، وشنو الكلام البيجيب مشاهدات؟"
    res = await call_gemini(q)
    if res:
        return res
    return f"ترند {topic} - هوك قوي مطلوب"

# ===== 🧠 العقل يقرر بعد البحث =====
async def brain_plan(topic: str, trend_info: str, mem: dict):
    past = ", ".join(mem.get("user_topics", [])[-5:])
    q = f"""انت عقل Agent تيك توك.
موضوع المستخدم: {topic}
نتيجة البحث عن الترند: {trend_info}
مواضيع قديمة: {past}
بعد ما شفت البحث، قرر الخطة وارجع JSON فقط بهذا الشكل:
{{"hook": "هوك قوي", "script": "سكربت باللهجة السودانية", "style": "slow او fast او pan", "duration": 15, "mood": "حماسي او حزين"}}"""
    txt = await call_gemini(q)
    data = parse_json_safe(txt)
    if data and "hook" in data and "script" in data:
        data["style"] = data.get("style", "slow") if data.get("style") in ["slow", "fast", "pan"] else "slow"
        try:
            data["duration"] = int(data.get("duration", 15))
        except Exception:
            data["duration"] = 15
        data["duration"] = max(5, min(data["duration"], 30))
        return data
    return {"hook": topic, "script": topic, "style": "slow", "duration": 15, "mood": "عادي"}

# ===== 🧠 العقل يعدل الخطة القديمة =====
async def brain_edit(old_plan: dict, edit_text: str):
    q = f"""الخطة القديمة: {old_plan}
التعديل المطلوب من المستخدم: {edit_text}
عدل الخطة القديمة حسب التعديل فقط، ما تعمل خطة جديدة من الصفر، وارجع JSON فقط بنفس الشكل:
{{"hook": "...", "script": "...", "style": "slow او fast او pan", "duration": 15, "mood": "..."}}"""
    txt = await call_gemini(q)
    data = parse_json_safe(txt)
    if data and "hook" in data and "script" in data:
        data["style"] = data.get("style", old_plan.get("style", "slow")) if data.get("style") in ["slow", "fast", "pan"] else old_plan.get("style", "slow")
        try:
            data["duration"] = int(data.get("duration", old_plan.get("duration", 15)))
        except Exception:
            data["duration"] = old_plan.get("duration", 15)
        data["duration"] = max(5, min(data["duration"], 30))
        return data
    return old_plan

# ===== ⚙️ التنفيذ الديناميكي - slow / fast / pan فقط =====
def make_video_dynamic(text: str, video: str, image_path: str = None, style: str = "slow", duration: int = 15):
    if image_path and os.path.exists(image_path):
        try:
            img = Image.open(image_path).convert("RGB").resize((720, 1280))
        except Exception:
            img = Image.new("RGB", (720, 1280), (15, 15, 35))
    else:
        img = Image.new("RGB", (720, 1280), (15, 15, 35))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 40)
    except Exception:
        font = ImageFont.load_default()
    d.text((40, 100), "Alharis", fill=(255, 200, 0), font=font)
    d.text((40, 600), "Trending Now", fill=(255, 255, 255), font=font)
    img.save("/tmp/bg.jpg")
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg = "ffmpeg"
    frames = max(int(duration) * 30, 30)
    if style == "fast":
        vf = f"scale=1440:2560,zoompan=z='min(zoom+0.004,1.8)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=720x1280"
    elif style == "pan":
        vf = f"scale=1440:2560,zoompan=z='1.2':d={frames}:x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)':s=720x1280"
    else:
        vf = f"scale=1440:2560,zoompan=z='min(zoom+0.001,1.3)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=720x1280"
    subprocess.run([ffmpeg, "-y", "-loop", "1", "-i", "/tmp/bg.jpg", "-vf", vf, "-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p", video], check=True)

# ===== واجهة البوت =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = [
        [InlineKeyboardButton("🔥 فيديو ترند", callback_data="trend")],
        [InlineKeyboardButton("🎬 فيديو بدون صوت", callback_data="silent")],
        [InlineKeyboardButton("🖼️ صورة لفيديو", callback_data="image")],
    ]
    await update.message.reply_text("الحارس المتطور جاهز 🧠💾⚙️\nعقل + ذاكرة + تنفيذ\nاختار:", reply_markup=InlineKeyboardMarkup(kb))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    context.user_data["mode"] = q.data
    context.user_data["waiting_edit"] = False
    if q.data == "image":
        await q.edit_message_text("ارسل الصورة هسي 📸")
    elif q.data == "trend":
        await q.edit_message_text("ارسل موضوع الترند 🔥 مثال: الفلوس")
    else:
        await q.edit_message_text("ارسل موضوع الفيديو 🎬 مثال: النجاح")

async def feedback_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = [
        [InlineKeyboardButton("✅ تمام، انشرو", callback_data="approve")],
        [InlineKeyboardButton("✏️ عدل", callback_data="edit")],
    ]
    await update.message.reply_text("شوف الفيديو 👆\nعايز تعديل ولا تمام؟", reply_markup=InlineKeyboardMarkup(kb))

async def feedback_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data == "approve":
        mem = load_memory(context)
        if mem.get("videos"):
            mem["videos"][-1]["approved"] = True
            save_memory(mem, context)
        await q.edit_message_text("✅ تمام، الفيديو اتحفظ في الذاكرة، انشرو في تيك توك 🔥")
    elif q.data == "edit":
        context.user_data["waiting_edit"] = True
        await q.edit_message_text("قول لي التعديل شنو؟ ✏️\nمثال: خليهو أسرع / غير الهوك / خليهو حزين")

# ===== التنفيذ الرئيسي: بحث -> عقل -> تنفيذ -> مراجعة =====
async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("waiting_edit"):
        return await handle_edit(update, context)
    mem = load_memory(context)
    msg = await update.message.reply_text("🔍 ببحث في الترند...")
    try:
        image_path = None
        text = ""
        if update.message.photo:
            photo = await update.message.photo[-1].get_file()
            image_path = "/tmp/user.jpg"
            await photo.download_to_drive(image_path)
            text = update.message.caption or "صورة جميلة"
        else:
            text = update.message.text or ""
        if not text.strip():
            await msg.edit_text("ارسل موضوع الفيديو أو صورة 📸")
            return
        trend_info = await search_trend(text)
        await msg.edit_text("🧠 العقل بيقرر بعد البحث...")
        plan = await brain_plan(text, trend_info, mem)
        await msg.edit_text(f"⚙️ بنفذ: {plan.get('style')} - {plan.get('duration')} ثانية...")
        video = "/tmp/out.mp4"
        make_video_dynamic(plan.get("script", text), video, image_path, style=plan.get("style", "slow"), duration=int(plan.get("duration", 15)))
        mem["user_topics"].append(text)
        mem["videos"].append(plan)
        save_memory(mem, context)
        context.user_data["last_image"] = image_path
        await update.message.reply_video(video=open(video, "rb"), caption=plan.get("hook", "") + "\n\n" + plan.get("script", ""))
        await msg.delete()
        await feedback_buttons(update, context)
    except Exception as e:
        try:
            await msg.edit_text(f"حصل خطأ:\n{e}")
        except Exception:
            await update.message.reply_text(f"حصل خطأ:\n{e}")

async def handle_edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    edit_text = update.message.text or ""
    mem = load_memory(context)
    last_plan = mem["videos"][-1] if mem.get("videos") else {"hook": "", "script": "", "style": "slow", "duration": 15}
    msg = await update.message.reply_text(f"🧠 فهمت التعديل: {edit_text}\n⚙️ بعدل الفيديو...")
    try:
        new_plan = await brain_edit(last_plan, edit_text)
        video = "/tmp/out2.mp4"
        image_path = context.user_data.get("last_image")
        if image_path and not os.path.exists(image_path):
            image_path = None
        make_video_dynamic(new_plan.get("script", ""), video, image_path, style=new_plan.get("style", "slow"), duration=int(new_plan.get("duration", 15)))
        if mem.get("videos"):
            mem["videos"][-1] = new_plan
        else:
            mem["videos"].append(new_plan)
        save_memory(mem, context)
        context.user_data["waiting_edit"] = False
        await update.message.reply_video(video=open(video, "rb"), caption=new_plan.get("hook", "") + "\n\n" + new_plan.get("script", ""))
        await msg.delete()
        await feedback_buttons(update, context)
    except Exception as e:
        try:
            await msg.edit_text(f"حصل خطأ:\n{e}")
        except Exception:
            await update.message.reply_text(f"حصل خطأ:\n{e}")

def main():
    if not TELEGRAM_TOKEN:
        print("ناقص TELEGRAM_TOKEN في Variables")
        return
    if not GEMINI_KEY:
        print("ناقص GEMINI_KEY في Variables")
        return
    persistence = PicklePersistence(filepath="bot_persistence.pkl")
    app = Application.builder().token(TELEGRAM_TOKEN).persistence(persistence).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(feedback_button, pattern="^(approve|edit)$"))
    app.add_handler(CallbackQueryHandler(button, pattern="^(trend|silent|image)$"))
    app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO) & ~filters.COMMAND, handle))
    print("الحارس شغال...")
    app.run_polling()

if __name__ == "__main__":
    main()
