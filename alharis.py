import os, json, uuid, subprocess, shutil, httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes, PicklePersistence

GEMINI_KEY = os.environ.get("GEMINI_KEY")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
MODELS = ["gemini-2.0-flash"]

def tmp(s): return f"/tmp/{uuid.uuid4().hex}{s}"

async def call_gemini(p):
    if not GEMINI_KEY: return ""
    for m in MODELS:
        try:
            async with httpx.AsyncClient(timeout=60) as c:
                r = await c.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}", json={"contents": [{"parts": [{"text": p}]}]})
                if r.status_code == 200:
                    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        except: pass
    return ""

def parse_json(txt):
    import re
    if not txt: return None
    txt = txt.replace("```json", "").replace("```", "").strip()
    m = re.search(r"\{.*\}", txt, re.DOTALL)
    if m:
        try: return json.loads(m.group(0))
        except: pass
    return None

async def brain_plan(topic):
    q = f"""انت مخرج تيك توك. المنتج: {topic}
ارجع JSON فقط: {{"hook": "هوك", "script": "سكربت سوداني", "style": "fast او slow", "duration": 15, "words": ["كلمة", "كلمة"]}}"""
    d = parse_json(await call_gemini(q))
    if d and "hook" in d:
        d["duration"] = max(5, min(int(d.get("duration", 15)), 30))
        return d
    return {"hook": topic, "script": topic, "style": "fast", "duration": 15, "words": topic.split()}

def render_hyperframes(plan, input_path, output_path):
    proj = tmp("_proj")
    os.makedirs(f"{proj}/assets", exist_ok=True)
    if input_path.lower().endswith((".mp4", ".webm", ".mov")):
        try: shutil.copy(input_path, f"{proj}/assets/bg.mp4")
        except: pass
        shutil.copy("composition_video.html", f"{proj}/index.html")
    else:
        try: shutil.copy(input_path, f"{proj}/assets/bg.jpg")
        except:
            from PIL import Image
            Image.new("RGB", (720, 1280), (15, 15, 35)).save(f"{proj}/assets/bg.jpg")
        shutil.copy("composition.html", f"{proj}/index.html")
    if os.path.exists("gsap.min.js"):
        shutil.copy("gsap.min.js", f"{proj}/gsap.min.js")
    variables = json.dumps({"hook": plan.get("hook", ""), "words": ",".join(plan.get("words", plan.get("script", "").split()[:8]))}, ensure_ascii=False)
    cmd = ["npx", "hyperframes", "render", "-c", "index.html", "-o", output_path, "--variables", variables]
    try:
        subprocess.run(cmd, cwd=proj, check=True, timeout=300)
        if not os.path.exists(output_path) or os.path.getsize(output_path) < 10000:
            raise Exception("HyperFrames طلع ملف فاضي")
    except Exception as e:
        print(f"HyperFrames فشل، برجع لـ v4: {e}")
        edit_v4_fallback(input_path, output_path, plan)

def edit_v4_fallback(input_path, output_path, plan):
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except:
        ffmpeg = "ffmpeg"
    duration = int(plan.get("duration", 15))
    frames = duration * 30
    vf = f"scale=2160:-2,zoompan=z='1+0.3*on/{frames-1}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=720x1280:fps=30,format=yuv420p"
    if input_path.lower().endswith((".jpg", ".png", ".jpeg")):
        subprocess.run([ffmpeg, "-y", "-i", input_path, "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", output_path], check=True)
    else:
        subprocess.run([ffmpeg, "-y", "-i", input_path, "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,format=yuv420p", "-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", output_path], check=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = [[InlineKeyboardButton("🎬 ارسل فيديو / صورة منتج", callback_data="go")]]
    await update.message.reply_text("الحارس v5 🧠 HyperFrames\nكابشن زي Submagic + عربي صح + حركة ناعمة\nارسل فيديو أو صورة:", reply_markup=InlineKeyboardMarkup(kb))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    await q.edit_message_text("ارسل فيديو 10 ثواني أو صورة + اسم المنتج")

async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("waiting_edit"):
        return await handle_edit(update, context)
    msg = await update.message.reply_text("🧠 v5 بيكتب هوك + سكربت...")
    try:
        text, input_path = "", ""
        if update.message.video:
            f = await update.message.video.get_file()
            input_path = tmp(".mp4"); await f.download_to_drive(input_path); text = update.message.caption or "منتج"
        elif update.message.photo:
            f = await update.message.photo[-1].get_file()
            input_path = tmp(".jpg"); await f.download_to_drive(input_path); text = update.message.caption or "منتج"
        else:
            text = update.message.text or ""
            if not text.strip():
                await msg.edit_text("ارسل فيديو أو صورة"); return
            from PIL import Image
            input_path = tmp(".jpg"); Image.new("RGB", (720, 1280), (15, 15, 35)).save(input_path)
        plan = await brain_plan(text)
        await msg.edit_text(f"⚙️ HyperFrames بيرسم: {plan.get('style')}...")
        output = tmp(".mp4")
        render_hyperframes(plan, input_path, output)
        await update.message.reply_video(video=open(output, "rb"), caption=plan.get("hook", "") + "\n\n" + plan.get("script", ""))
        await msg.delete()
        kb = [[InlineKeyboardButton("✅ تمام", callback_data="approve")], [InlineKeyboardButton("✏️ عدل", callback_data="edit")]]
        await update.message.reply_text("عايز تعديل ولا تمام؟", reply_markup=InlineKeyboardMarkup(kb))
        context.user_data["last_plan"] = plan; context.user_data["last_input"] = input_path
    except Exception as e:
        await msg.edit_text(f"حصل خطأ:\n{e}")

async def feedback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if q.data == "approve": await q.edit_message_text("✅ تمام، انشرو 🔥")
    else:
        context.user_data["waiting_edit"] = True
        await q.edit_message_text("قول التعديل شنو؟")

async def handle_edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    edit = update.message.text or ""; plan = context.user_data.get("last_plan", {})
    msg = await update.message.reply_text(f"🧠 بعدل: {edit}...")
    try:
        q = f"الخطة: {plan}\nالتعديل: {edit}\nارجع JSON: {{\"hook\": \"...\", \"script\": \"...\", \"style\": \"fast\", \"duration\": 15, \"words\": []}}"
        new = parse_json(await call_gemini(q)) or plan
        out = tmp(".mp4"); render_hyperframes(new, context.user_data.get("last_input", ""), out)
        context.user_data["waiting_edit"] = False; context.user_data["last_plan"] = new
        await update.message.reply_video(video=open(out, "rb"), caption=new.get("hook", "") + "\n\n" + new.get("script", ""))
        await msg.delete()
    except Exception as e: await msg.edit_text(f"حصل خطأ:\n{e}")

def main():
    if not TELEGRAM_TOKEN or not GEMINI_KEY:
        print("ناقص TELEGRAM_TOKEN أو GEMINI_KEY"); return
    data_dir = os.environ.get("DATA_DIR", "/tmp"); os.makedirs(data_dir, exist_ok=True)
    app = Application.builder().token(TELEGRAM_TOKEN).persistence(PicklePersistence(filepath=os.path.join(data_dir, "bot.pkl"))).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(feedback, pattern="^(approve|edit)$"))
    app.add_handler(CallbackQueryHandler(button, pattern="^go$"))
    app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO | filters.VIDEO) & ~filters.COMMAND, handle))
    print("الحارس v5 شغال...")
    app.run_polling()
if __name__ == "__main__": main()
