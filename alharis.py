import os, re, json, subprocess, httpx, textwrap
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes, PicklePersistence
from PIL import Image, ImageDraw, ImageFont

GEMINI_KEY = os.environ.get("GEMINI_KEY")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
MODELS = ["gemini-2.0-flash", "gemini-2.5-flash"]

def get_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except:
        return "ffmpeg"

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
        except:
            continue
    return ""

def parse_json_safe(txt: str):
    if not txt:
        return None
    txt = txt.replace("```json", "").replace("```", "").strip()
    m = re.search(r"\{.*\}", txt, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except:
            pass
    return None

async def brain_plan(topic: str):
    q = f"""انت مخرج تيك توك.
المنتج: {topic}
ارجع JSON فقط:
{{"hook": "هوك قوي", "script": "سكربت باللهجة السودانية", "style": "fast او slow", "duration": 15}}"""
    txt = await call_gemini(q)
    data = parse_json_safe(txt)
    if data and "hook" in data:
        return data
    return {"hook": topic, "script": topic, "style": "fast", "duration": 15}

# ===== اصلاح 2: كابشن مرسوم بال PIL بدل subtitles - عشان العربي ما يتكسر =====
def make_caption_image(word: str, path="/tmp/cap.png"):
    img = Image.new("RGBA", (720, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
    except:
        font = ImageFont.load_default()
    # خلفية سوداء للكلمة
    d.rectangle([200, 20, 520, 120], fill=(0, 0, 0))
    d.text((220, 40), word[:15], fill=(255, 255, 0), font=font)
    img.save(path)
    return path

def make_hook_image(hook: str, path="/tmp/hook.png"):
    img = Image.new("RGBA", (720, 220), (0, 0, 0, 180))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 42)
    except:
        font = ImageFont.load_default()
    lines = textwrap.wrap(hook, width=18)
    y = 20
    for line in lines[:2]:
        d.text((20, y), line, fill=(255, 200, 0), font=font)
        y += 60
    img.save(path)
    return path

def edit_video_opennolan(input_path: str, output_path: str, plan: dict):
    ffmpeg = get_ffmpeg()
    duration = max(5, min(int(plan.get("duration", 15)), 30))
    style = plan.get("style", "fast")
    hook_img = make_hook_image(plan.get("hook", ""))
    speed = "setpts=0.75*PTS" if style == "fast" else "setpts=1.0*PTS"
    is_image = input_path.endswith(".jpg") or input_path.endswith(".png")
    if is_image:
        # صورة -> فيديو
        cmd = [ffmpeg, "-y", "-loop", "1", "-i", input_path, "-i", hook_img,
               "-filter_complex", f"[0:v]scale=1440:2560,zoompan=z='min(zoom+0.003,1.6)':d={duration*30}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=720x1280[v];[1:v][v]overlay=0:0:enable='lt(t,3)'[out]",
               "-map", "[out]", "-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p", output_path]
    else:
        # فيديو حقيقي
        cmd = [ffmpeg, "-y", "-i", input_path, "-i", hook_img,
               "-filter_complex", f"[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,{speed}[v];[1:v][v]overlay=0:0:enable='lt(t,3)'[out]",
               "-map", "[out]", "-map", "0:a?", "-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", output_path]
    subprocess.run(cmd, check=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = [[InlineKeyboardButton("🎬 ارسل فيديو / صورة منتج", callback_data="start_video")]]
    await update.message.reply_text("الحارس المتطور v3 🧠\nارسل فيديو أو صورة المنتج:", reply_markup=InlineKeyboardMarkup(kb))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    await q.edit_message_text("ارسل فيديو 10 ثواني للمنتج، أو صورة المنتج 📹📸\nومعاهو اسم المنتج في الكابشن")

async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # اصلاح 1: افحص التعديل أول
    if context.user_data.get("waiting_edit"):
        return await handle_edit(update, context)
    msg = await update.message.reply_text("🧠 العقل بيكتب هوك + سكربت...")
    try:
        text = ""
        input_path = ""
        if update.message.video:
            f = await update.message.video.get_file()
            input_path = "/tmp/input.mp4"
            await f.download_to_drive(input_path)
            text = update.message.caption or "منتج"
        elif update.message.photo:
            f = await update.message.photo[-1].get_file()
            input_path = "/tmp/input.jpg"
            await f.download_to_drive(input_path)
            text = update.message.caption or "منتج"
        else:
            text = update.message.text or ""
            if not text.strip():
                await msg.edit_text("ارسل فيديو أو صورة أو فكرة")
                return
            input_path = "/tmp/input.jpg"
            Image.new("RGB", (720, 1280), (15, 15, 35)).save(input_path)
        plan = await brain_plan(text)
        await msg.edit_text(f"⚙️ بنفذ: {plan.get('style')} - {plan.get('duration')} ثانية...")
        output = "/tmp/out.mp4"
        edit_video_opennolan(input_path, output, plan)
        await update.message.reply_video(video=open(output, "rb"), caption=plan.get("hook", "") + "\n\n" + plan.get("script", ""))
        await msg.delete()
        kb = [[InlineKeyboardButton("✅ تمام", callback_data="approve")], [InlineKeyboardButton("✏️ عدل", callback_data="edit")]]
        await update.message.reply_text("عايز تعديل ولا تمام؟", reply_markup=InlineKeyboardMarkup(kb))
        context.user_data["last_plan"] = plan
        context.user_data["last_input"] = input_path
    except Exception as e:
        await msg.edit_text(f"حصل خطأ:\n{e}")

async def feedback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data == "approve":
        await q.edit_message_text("✅ تمام، انشرو في تيك توك 🔥")
    else:
        context.user_data["waiting_edit"] = True
        await q.edit_message_text("قول التعديل شنو؟ مثال: خليهو أسرع / غير الهوك")

async def handle_edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    edit = update.message.text or ""
    plan = context.user_data.get("last_plan", {})
    msg = await update.message.reply_text(f"🧠 بعدل: {edit}...")
    try:
        q = f"الخطة القديمة: {plan}\nالتعديل: {edit}\nعدل الخطة وارجع JSON فقط: {{\"hook\": \"...\", \"script\": \"...\", \"style\": \"fast او slow\", \"duration\": 15}}"
        txt = await call_gemini(q)
        new_plan = parse_json_safe(txt) or plan
        output = "/tmp/out2.mp4"
        edit_video_opennolan(context.user_data.get("last_input", "/tmp/input.jpg"), output, new_plan)
        context.user_data["waiting_edit"] = False
        context.user_data["last_plan"] = new_plan
        await update.message.reply_video(video=open(output, "rb"), caption=new_plan.get("hook", "") + "\n\n" + new_plan.get("script", ""))
        await msg.delete()
    except Exception as e:
        await msg.edit_text(f"حصل خطأ:\n{e}")

def main():
    if not TELEGRAM_TOKEN or not GEMINI_KEY:
        print("ناقص TELEGRAM_TOKEN أو GEMINI_KEY")
        return
    app = Application.builder().token(TELEGRAM_TOKEN).persistence(PicklePersistence(filepath="bot.pkl")).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(feedback, pattern="^(approve|edit)$"))
    app.add_handler(CallbackQueryHandler(button, pattern="^start_video$"))
    app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO | filters.VIDEO) & ~filters.COMMAND, handle))
    print("الحارس شغال...")
    app.run_polling()

if __name__ == "__main__":
    main()
