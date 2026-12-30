import os, requests, subprocess, uuid
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from gtts import gTTS

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
HF_TOKEN = os.getenv("HF_TOKEN")

def ask_qwen(text):
    headers = {"Authorization": f"Bearer {HF_TOKEN}"}
    for model in ["Qwen/Qwen2.5-7B-Instruct", "meta-llama/Meta-Llama-3.1-8B-Instruct"]:
        try:
            r = requests.post("https://router.huggingface.co/v1/chat/completions", headers=headers, json={"model": model, "messages": [{"role": "user", "content": f"رد بلهجة سودانية بسيطة: {text}"}], "max_tokens": 300}, timeout=25)
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"][:800]
        except: pass
    return "جرب تاني."

def make_video(image_path, price, user_id):
    uid = str(uuid.uuid4())[:8]
    audio_path = f"/tmp/{uid}.mp3"
    video_no_audio = f"/tmp/{uid}_no.mp4"
    final_video = f"/tmp/{uid}.mp4"
    text = f"عرض خاص! بس بسعر {price}. اطلب هسي قبل ما يخلص العرض."
    gTTS(text=text, lang="ar", slow=False).save(audio_path)
    # فيديو زوم + لوغو + سعر
    if os.path.exists("logo.png"):
        cmd = ["ffmpeg","-y","-loop","1","-i",image_path,"-i","logo.png","-i",audio_path,"-filter_complex","[0:v]scale=720:1280,zoompan=z='min(zoom+0.001,1.2)':d=240:s=720x1280:fps=30[v];[1:v]scale=150:-1[logo];[v][logo]overlay=20:20,drawtext=text='Price: "+price+"':fontcolor=white:fontsize=48:box=1:boxcolor=black@0.6:x=(w-text_w)/2:y=h-150[vout]","-map","[vout]","-map","2:a","-shortest",final_video]
    else:
        cmd = ["ffmpeg","-y","-loop","1","-i",image_path,"-i",audio_path,"-vf","scale=720:1280,zoompan=z='min(zoom+0.001,1.2)':d=240:s=720x1280:fps=30,drawtext=text='Price: "+price+"':fontcolor=white:fontsize=48:box=1:boxcolor=black@0.6:x=(w-text_w)/2:y=h-150","-shortest",final_video]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return final_video

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("انا الحارس شغال 👌\nارسل صورة المنتج واكتب السعر في الكابشن، مثال: 5000\nوانا اعمل ليك فيديو احترافي بالصوت واللوغو.")

async def reply_ai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(ask_qwen(update.message.text))

async def reply_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    price = update.message.caption or "اسأل عن السعر"
    await update.message.reply_text(f"استلمت الصورة، بعمل ليك الفيديو بالسعر: {price} ... ثواني")
    try:
        photo = await update.message.photo[-1].get_file()
        img = f"/tmp/{update.message.from_user.id}.jpg"
        await photo.download_to_drive(img)
        video = make_video(img, price, update.message.from_user.id)
        await update.message.reply_video(video=video, caption=f"🔥 عرض خاص - السعر: {price}\nاطلب هسي!")
    except Exception as e:
        print("VIDEO ERR", e)
        await update.message.reply_text("الفيديو ما اتعمل، اتأكد انك رافع logo.png و ffmpeg شغال في Railway.")

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_ai))
app.add_handler(MessageHandler(filters.PHOTO, reply_photo))
app.run_polling(drop_pending_updates=True)
