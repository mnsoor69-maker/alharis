import os
import subprocess
import shutil

def image_to_live_video(image_path, audio_path, output_path):
    # الروبوت هو اللي ينفذ السكربت - SadTalker بدون API
    # بدون ترجمة، بدون Subtitle
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    if os.path.exists("SadTalker"):
        cmd = [
            "python", "SadTalker/inference.py",
            "--driven_audio", audio_path,
            "--source_image", image_path,
            "--result_dir", os.path.dirname(output_path) or ".",
            "--still", "--preprocess", "full",
            "--enhancer", "gfpgan"
        ]
        subprocess.run(cmd, check=True)
        # SadTalker بيطلع ملف باسم مختلف، نعيد تسميته
        for f in os.listdir(os.path.dirname(output_path) or "."):
            if f.endswith(".mp4") and f != os.path.basename(output_path):
                shutil.move(os.path.join(os.path.dirname(output_path) or ".", f), output_path)
                break
    else:
        # لو SadTalker ما نزل في GitHub Actions، نعمل فيديو ثابت + صوت بـ FFmpeg
        # عشان المشروع ما يقيف
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-i", image_path,
            "-i", audio_path, "-c:v", "libx264", "-tune", "stillimage",
            "-c:a", "aac", "-shortest", "-pix_fmt", "yuv420p", output_path
        ]
        subprocess.run(cmd, check=True)
    return output_path

def make_product_video(image_path, audio_path, output_path):
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", image_path,
        "-i", audio_path, "-vf", "scale=1080:1920,zoompan=z='min(zoom+0.0015,1.3)':d=250:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920",
        "-c:v", "libx264", "-c:a", "aac", "-shortest", "-pix_fmt", "yuv420p", output_path
    ]
    subprocess.run(cmd, check=True)
    return output_path

def montage_live(product_img, robot_img, voice_path, final_path):
    # بدون ترجمة نهائيا، الروبوت هو اللي ينفذ السكربت
    os.makedirs("temp", exist_ok=True)
    robot_video = image_to_live_video(robot_img, voice_path, "temp/robot_live.mp4")
    product_video = make_product_video(product_img, voice_path, "temp/product.mp4")
    # دمج: فيديو المنتج فوق، وروبوت حي صغير تحت
    cmd = [
        "ffmpeg", "-y", "-i", product_video, "-i", robot_video,
        "-filter_complex", "[1:v]scale=400:400[robot];[0:v][robot]overlay=W-w-20:H-h-20[v]",
        "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-c:a", "aac", "-shortest", final_path
    ]
    subprocess.run(cmd, check=True)
    return final_path
