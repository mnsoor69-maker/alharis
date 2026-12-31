#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
الحارس (Al-Haris) — بوت تليجرام بالذكاء الاصطناعي لصناعة ونشر فيديوهات الإعلانات
ملف واحد كامل | مجاني 100% | جاهز للرفع في GitHub والتشغيل 24 ساعة في Render
================================================================================

أهم المميزات:
  • العقل الأساسي: Groq (qwen/qwen3.8-27b - نص + رؤية صور مجاني بدون بطاقة)
    مع احتياطي Groq (openai/gpt-oss-120b) واحتياطي OpenRouter (:free).
  • فحص ذاتي للموديلات: لو أي موديل وقف أو اتلغى (404/410/429)، بيتجاوزو
    تلقائياً للموديل المجاني الشغال من غير ما البوت يوقف.
  • اللغة: يفهم كلام المالك بالسوداني 100% ويرد عليه بودّ سوداني، بينما كل
    الفيديوهات والصوت والترجمة والكابشن والهاشتاقات باللهجة السعودية البيضاء.
  • تحويل صورة المنتج لفيديو إعلاني عمودي 9:16 كامل (أفتار سعودي / روبوت
    لابس لوغو المتجر + صوت سعودي + موسيقى خلفية + ترجمة متزامنة + كابشن).
  • صائد الترندات السعودي: يتابع ترندات السعودية (RSS مجاني بدون مفتاح)
    ويقترح أفكار فيديوهات بأزرار سريعة للتنفيذ.
  • قانون التعديل الصارم: لا يعدل أي مسودة إلا بأمر صريح ("أعدل"/"عدل" أو زر
    [عدل])، وأي تعديل لازم يشرح بالتفصيل شنو كان وشنو بقى.
  • المعاينة والأمان: 3 أزرار [انشر] [عدل] [رفض]، وما بنشر براهو أبداً.
    مقفول على المالك بس (OWNER_USER_ID).
  • ذاكرة دائمة (SQLite): يتذكر ذوقك، السياق، المسودات، والتعديلات.
  • جاهز لـ Render: سيرفر HTTP خفيف على $PORT لـ Health Check + استضافة مؤقتة
    آمنة للفيديو عند النشر في Instagram Reels.

المكتبات المطلوبة للتثبيت (requirements.txt):
  python-telegram-bot>=21.0
  httpx>=0.27
  Pillow>=10.0
  arabic-reshaper>=3.0.0
  python-bidi>=0.4.2
  edge-tts>=7.3.1
  gTTS>=2.5
  imageio-ffmpeg>=0.5.1

متغيرات البيئة (Environment Variables) في Render — بدون كتابة أي مفتاح في الكود:
  TELEGRAM_TOKEN      = توكن بوت التليجرام من @BotFather
  GROQ_API_KEY        = مفتاح Groq المجاني (console.groq.com)
  OPENROUTER_API_KEY  = مفتاح OpenRouter المجاني (openrouter.ai)
  OWNER_USER_ID       = رقم حسابك في تليجرام (اختياري مبدئياً، تقدر تعرفو بأمر /myid)
  STORE_NAME          = اسم المتجر (مثال: متجر الفخامة)
  STORE_TAGLINE       = عبارة المتجر القصيرة (مثال: جودة تليق فيك)
  STORE_LOGO_PATH     = رابط أو مسار اللوغو (أو ارسلو في التليجرام بـ /setlogo)
  STORE_WEBSITE       = رابط المتجر أو حساب الطلب (اختياري)
  CHANNEL_ID          = معرف قناة التليجرام للنشر (مثال: @my_channel أو -100xxxx)
  IG_USER_ID          = معرف حساب انستقرام بيزنس (اختياري)
  IG_ACCESS_TOKEN     = توكن Meta Graph API (اختياري)
  PUBLIC_BASE_URL     = رابط خدمتك في Render (مثال: https://alharis.onrender.com)
  VIDEO_WIDTH         = 720  (الافتراضي، ممتاز وخفيف على Render 512MB RAM)
  VIDEO_HEIGHT        = 1280
  VIDEO_FPS           = 20
  PORT                = 10000

طريقة التشغيل في Render:
  Build Command: pip install python-telegram-bot httpx Pillow arabic-reshaper python-bidi edge-tts gTTS imageio-ffmpeg
  Start Command: python3 alharis.py

اختبار محلي كامل قبل الرفع:
  python3 alharis.py --selftest
"""

from __future__ import annotations

import asyncio
import base64
import copy
import html
import io
import json
import logging
import math
import os
import re
import secrets
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import uuid
import wave
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, features as pil_features

try:
    import arabic_reshaper  # type: ignore
    from bidi.algorithm import get_display  # type: ignore
    HAS_ARABIC_RESHAPER = True
except Exception:
    HAS_ARABIC_RESHAPER = False

try:
    import edge_tts  # type: ignore
    HAS_EDGE_TTS = True
except Exception:
    HAS_EDGE_TTS = False

try:
    from gtts import gTTS  # type: ignore
    HAS_GTTS = True
except Exception:
    HAS_GTTS = False

try:
    import imageio_ffmpeg  # type: ignore
    HAS_IMAGEIO_FFMPEG = True
except Exception:
    HAS_IMAGEIO_FFMPEG = False

# ==============================================================================
# 1. الإعدادات والمتغيرات (كل المفاتيح من Environment Variables فقط)
# ==============================================================================

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("alharis")


def _env_str(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def _env_int(name: str, default: int) -> int:
    raw = _env_str(name)
    try:
        return int(raw) if raw else default
    except ValueError:
        return default


def _env_list(name: str, default: List[str]) -> List[str]:
    raw = _env_str(name)
    if not raw:
        return list(default)
    return [x.strip() for x in raw.split(",") if x.strip()]


@dataclass
class Config:
    # --- المفاتيح السرية (اتركها فارغة هنا وأضفها في Render Environment Variables) ---
    TELEGRAM_TOKEN: str = field(default_factory=lambda: _env_str("TELEGRAM_TOKEN", ""))
    GROQ_API_KEY: str = field(default_factory=lambda: _env_str("GROQ_API_KEY", ""))
    OPENROUTER_API_KEY: str = field(default_factory=lambda: _env_str("OPENROUTER_API_KEY", ""))

    # --- الأمان: المالك الوحيد المسموح له ---
    OWNER_USER_ID: str = field(default_factory=lambda: _env_str("OWNER_USER_ID", ""))
    ALLOWED_USER_IDS: List[str] = field(default_factory=lambda: _env_list("ALLOWED_USER_IDS", []))

    # --- هوية المتجر (سهلة التغيير لاحقاً من Render أو أوامر البوت) ---
    STORE_NAME: str = field(default_factory=lambda: _env_str("STORE_NAME", "متجرنا"))
    STORE_TAGLINE: str = field(default_factory=lambda: _env_str("STORE_TAGLINE", "جودة وفخامة تليق فيك"))
    STORE_LOGO_PATH: str = field(default_factory=lambda: _env_str("STORE_LOGO_PATH", ""))
    STORE_WEBSITE: str = field(default_factory=lambda: _env_str("STORE_WEBSITE", ""))

    # --- قنوات النشر ---
    CHANNEL_ID: str = field(default_factory=lambda: _env_str("CHANNEL_ID", ""))
    IG_USER_ID: str = field(default_factory=lambda: _env_str("IG_USER_ID", ""))
    IG_ACCESS_TOKEN: str = field(default_factory=lambda: _env_str("IG_ACCESS_TOKEN", ""))
    IG_API_VERSION: str = field(default_factory=lambda: _env_str("IG_API_VERSION", "v21.0"))
    PUBLIC_BASE_URL: str = field(default_factory=lambda: _env_str("PUBLIC_BASE_URL", "").rstrip("/"))

    # --- موديلات الذكاء الاصطناعي المجانية (مُتحقق منها ديسمبر 2026) ---
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL_PRIMARY: str = field(default_factory=lambda: _env_str("GROQ_MODEL_PRIMARY", "qwen/qwen3.8-27b"))
    GROQ_MODEL_BACKUP: str = field(default_factory=lambda: _env_str("GROQ_MODEL_BACKUP", "openai/gpt-oss-120b"))
    GROQ_STT_MODEL: str = field(default_factory=lambda: _env_str("GROQ_STT_MODEL", "whisper-large-v3-turbo"))
    GROQ_TTS_MODEL: str = field(default_factory=lambda: _env_str("GROQ_TTS_MODEL", "canopylabs/orpheus-arabic-saudi"))
    GROQ_TTS_VOICE_MALE: str = field(default_factory=lambda: _env_str("GROQ_TTS_VOICE_MALE", "abdullah"))
    GROQ_TTS_VOICE_FEMALE: str = field(default_factory=lambda: _env_str("GROQ_TTS_VOICE_FEMALE", "noura"))

    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODELS: List[str] = field(
        default_factory=lambda: _env_list(
            "OPENROUTER_MODELS",
            [
                "google/gemma-4-31b-it:free",
                "google/gemma-4-26b-a4b-it:free",
                "nvidia/nemotron-3.5-super-vl:free",
                "nvidia/nemotron-3-ultra-550b-a55b:free",
                "openrouter/free",
            ],
        )
    )

    # --- الصوت السعودي ---
    TTS_VOICE_MALE: str = field(default_factory=lambda: _env_str("TTS_VOICE_MALE", "ar-SA-HamedNeural"))
    TTS_VOICE_FEMALE: str = field(default_factory=lambda: _env_str("TTS_VOICE_FEMALE", "ar-SA-ZariyahNeural"))

    # --- إعدادات الفيديو العمودي 9:16 (موزونة لـ Render 512MB RAM) ---
    VIDEO_WIDTH: int = field(default_factory=lambda: _env_int("VIDEO_WIDTH", 720))
    VIDEO_HEIGHT: int = field(default_factory=lambda: _env_int("VIDEO_HEIGHT", 1280))
    VIDEO_FPS: int = field(default_factory=lambda: _env_int("VIDEO_FPS", 20))

    # --- التخزين والسيرفر ---
    DATA_DIR: Path = field(default_factory=lambda: Path(_env_str("DATA_DIR", ".")).resolve())
    PORT: int = field(default_factory=lambda: _env_int("PORT", 10000))
    AUTO_TREND_HOURS: int = field(default_factory=lambda: _env_int("AUTO_TREND_HOURS", 12))

    # --- روابط تحميل خط عربي عصري تلقائياً (مع بديل محلي مضمون) ---
    FONT_URLS: List[str] = field(
        default_factory=lambda: [
            "https://github.com/google/fonts/raw/main/ofl/tajawal/Tajawal-Bold.ttf",
            "https://github.com/google/fonts/raw/main/ofl/ibmplexsansarabic/IBMPlexSansArabic-Bold.ttf",
            "https://raw.githubusercontent.com/google/fonts/main/ofl/cairo/Cairo%5Bslnt%2Cwght%5D.ttf",
        ]
    )

    def __post_init__(self) -> None:
        self.DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        self.drafts_dir.mkdir(parents=True, exist_ok=True)
        self.media_pub_dir.mkdir(parents=True, exist_ok=True)
        self.fonts_dir.mkdir(parents=True, exist_ok=True)

    @property
    def db_path(self) -> Path:
        return self.DATA_DIR / "alharis_memory.db"

    @property
    def assets_dir(self) -> Path:
        return self.DATA_DIR / "alharis_data" / "assets"

    @property
    def drafts_dir(self) -> Path:
        return self.DATA_DIR / "alharis_data" / "drafts"

    @property
    def media_pub_dir(self) -> Path:
        return self.DATA_DIR / "alharis_data" / "media_pub"

    @property
    def fonts_dir(self) -> Path:
        return self.DATA_DIR / "alharis_data" / "fonts"

    def allowed_ids_set(self) -> set[str]:
        ids = set(self.ALLOWED_USER_IDS)
        if self.OWNER_USER_ID:
            for item in self.OWNER_USER_ID.split(","):
                if item.strip():
                    ids.add(item.strip())
        return ids

    def is_authorized(self, user_id: Optional[int]) -> bool:
        if user_id is None:
            return False
        allowed = self.allowed_ids_set()
        if not allowed:
            return False
        return str(user_id) in allowed


# ==============================================================================
# 2. القوالب والثيمات والمواصفات الافتراضية للفيديو
# ==============================================================================

DEFAULT_SPEC: Dict[str, Any] = {
    "theme": "saudi_green",           # saudi_green | luxury_gold | midnight_blue | desert_warm | clean_white | neon_purple
    "avatar_style": "saudi_robot",    # saudi_robot | saudi_man | saudi_woman | hidden
    "avatar_side": "right",           # right | left | center
    "avatar_scale": "medium",         # small | medium | large
    "logo_position": "top_right",     # top_right | top_left | bottom_right | bottom_left | top_center | hidden
    "logo_scale": "medium",           # small | medium | large
    "subtitle_size": "medium",        # small | medium | large
    "subtitle_position": "bottom",    # bottom | middle | top
    "music_style": "oud_inspired",    # oud_inspired | corporate | energetic | calm | none
    "music_volume": 0.16,             # 0.0 -> 0.50
    "voice_gender": "male",           # male | female
    "voice_rate": "+4%",              # "-10%" .. "+20%"
    "product_scale": "medium",        # small | medium | large
    "headline": "اختيارك الأول للفخامة والجودة",
    "badge": "جديد ✨",
    "price": "",
    "cta": "اطلبه الحين قبل نفاد الكمية!",
    "script": "يا هلا والله! اليوم جايبين لكم منتج ولا أروع يجمع بين الفخامة والجودة العالية. مناسب لكل يوم ويستاهل التجربة فعلاً. اطلبه الحين واستمتع بعروضنا المميزة، والكمية محدودة!",
    "caption": "يا هلا والله! وصلنا لكم منتج يبيض الوجه وبجودة تليق فيكم ✨ لا تفوتون الفرصة، الكمية محدودة! للطلب تواصلوا معنا الحين.",
    "hashtags": "#السعودية #الرياض #جدة #تسوق #عروض #متجر_سعودي #اكسبلور #ترند_السعودية #جودة_عالية",
    "duration_sec": 12,
}

THEMES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "saudi_green": {
        "bg_top": (7, 46, 33),
        "bg_mid": (12, 74, 51),
        "bg_bot": (4, 24, 18),
        "accent": (219, 179, 86),
        "accent2": (46, 204, 138),
        "text": (250, 252, 248),
        "muted": (195, 224, 208),
        "card": (10, 42, 30),
        "sub_bg": (5, 24, 18),
    },
    "luxury_gold": {
        "bg_top": (18, 16, 14),
        "bg_mid": (38, 30, 19),
        "bg_bot": (10, 9, 8),
        "accent": (235, 192, 92),
        "accent2": (255, 226, 148),
        "text": (255, 250, 238),
        "muted": (222, 205, 166),
        "card": (28, 23, 16),
        "sub_bg": (14, 12, 9),
    },
    "midnight_blue": {
        "bg_top": (9, 18, 42),
        "bg_mid": (17, 39, 79),
        "bg_bot": (6, 11, 26),
        "accent": (56, 189, 248),
        "accent2": (245, 198, 92),
        "text": (244, 249, 255),
        "muted": (176, 209, 238),
        "card": (12, 26, 56),
        "sub_bg": (7, 15, 34),
    },
    "desert_warm": {
        "bg_top": (64, 31, 22),
        "bg_mid": (107, 57, 35),
        "bg_bot": (36, 17, 12),
        "accent": (244, 184, 96),
        "accent2": (234, 122, 85),
        "text": (255, 248, 238),
        "muted": (240, 210, 185),
        "card": (54, 26, 18),
        "sub_bg": (32, 14, 10),
    },
    "clean_white": {
        "bg_top": (247, 245, 239),
        "bg_mid": (234, 238, 232),
        "bg_bot": (220, 228, 221),
        "accent": (14, 108, 72),
        "accent2": (201, 154, 58),
        "text": (18, 32, 26),
        "muted": (78, 99, 89),
        "card": (255, 255, 255),
        "sub_bg": (16, 36, 28),
    },
    "neon_purple": {
        "bg_top": (24, 11, 46),
        "bg_mid": (58, 22, 99),
        "bg_bot": (14, 8, 28),
        "accent": (244, 114, 182),
        "accent2": (56, 219, 214),
        "text": (252, 248, 255),
        "muted": (214, 195, 240),
        "card": (36, 16, 66),
        "sub_bg": (18, 8, 34),
    },
}

LABELS_AR: Dict[str, Dict[str, str]] = {
    "theme": {
        "saudi_green": "أخضر سعودي",
        "luxury_gold": "ذهبي فاخر",
        "midnight_blue": "أزرق ليلي عصري",
        "desert_warm": "صحراوي دافئ",
        "clean_white": "أبيض نظيف راقي",
        "neon_purple": "بنفسجي عصري",
    },
    "avatar_style": {
        "saudi_robot": "روبوت سعودي بالشماغ",
        "saudi_man": "أفتار سعودي (شاب)",
        "saudi_woman": "أفتار سعودية",
        "hidden": "مخفي",
    },
    "avatar_side": {
        "right": "يمين",
        "left": "شمال",
        "center": "في النص",
    },
    "logo_position": {
        "top_right": "يمين فوق",
        "top_left": "شمال فوق",
        "bottom_right": "يمين تحت",
        "bottom_left": "شمال تحت",
        "top_center": "في النص فوق",
        "hidden": "مخفي",
    },
    "scale": {
        "small": "صغير",
        "medium": "متوسط",
        "large": "كبير",
    },
    "subtitle_position": {
        "bottom": "تحت",
        "middle": "في النص",
        "top": "فوق",
    },
    "music_style": {
        "oud_inspired": "إيقاع عود سعودي هادي",
        "corporate": "موسيقى إعلانية راقية",
        "energetic": "موسيقى حماسية سريعة",
        "calm": "موسيقى هادية فاخرة",
        "none": "بدون موسيقى",
    },
    "voice_gender": {
        "male": "صوت راجل سعودي",
        "female": "صوت بنت سعودية",
    },
}

FIELD_TITLES_AR: Dict[str, str] = {
    "theme": "الخلفية/الثيم",
    "avatar_style": "شكل الأفتار",
    "avatar_side": "مكان الأفتار",
    "avatar_scale": "حجم الأفتار",
    "logo_position": "اللوغو",
    "logo_scale": "حجم اللوغو",
    "subtitle_size": "حجم الترجمة",
    "subtitle_position": "مكان الترجمة",
    "music_style": "الموسيقى",
    "music_volume": "صوت الموسيقى",
    "voice_gender": "الصوت",
    "voice_rate": "سرعة الصوت",
    "product_scale": "حجم المنتج",
    "headline": "العنوان",
    "badge": "الشارة",
    "price": "السعر",
    "cta": "عبارة الطلب",
    "script": "نص الكلام",
    "caption": "الوصف/الكابشن",
    "hashtags": "الهاشتاقات",
}

FALLBACK_SAUDI_TRENDS: List[Dict[str, str]] = [
    {"title": "تجهيزات الشتاء والقهوة المختصة في الرياض", "source": "ترند موسمي سعودي"},
    {"title": "عروض نهاية الأسبوع والتسوق الإلكتروني السريع", "source": "ترند تجاري سعودي"},
    {"title": "أفكار هدايا فاخرة للمناسبات والجمعات", "source": "ترند خليجي"},
    {"title": "المنتجات الذكية اللي توفر الوقت في البيت", "source": "ترند تيك توك السعودية"},
    {"title": "روتين العناية اليومية والعطور الفاخرة", "source": "ترند لايف ستايل سعودي"},
    {"title": "إكسسوارات الجوال والسيارة العملية", "source": "ترند المبيعات السعودية"},
]


def _human_value(field_name: str, val: Any) -> str:
    if field_name in ("logo_scale", "avatar_scale", "subtitle_size", "product_scale"):
        return LABELS_AR["scale"].get(str(val), str(val))
    if field_name in LABELS_AR:
        return LABELS_AR[field_name].get(str(val), str(val))
    if field_name == "music_volume":
        try:
            pct = int(round(float(val) * 100))
            return f"{pct}%"
        except Exception:
            return str(val)
    if val is None or str(val).strip() == "":
        return "بدون"
    s = str(val).strip()
    return s if len(s) <= 70 else s[:67] + "..."


def build_diff_description(old_spec: Dict[str, Any], new_spec: Dict[str, Any]) -> Tuple[str, List[str]]:
    """
    قانون التعديل الصارم:
    يولّد وصفاً واضحاً بالدارجة السودانية المفهومة لكل تعديل:
    شنو كان -> وشنو بقى.
    """
    lines: List[str] = []
    changed_fields: List[str] = []

    # صياغة طبيعية للوغو لو اتغير موقعه وحجمه معاً
    logo_pos_changed = old_spec.get("logo_position") != new_spec.get("logo_position")
    logo_scale_changed = old_spec.get("logo_scale") != new_spec.get("logo_scale")
    skip_fields = set()

    if logo_pos_changed and logo_scale_changed:
        old_p = _human_value("logo_position", old_spec.get("logo_position"))
        new_p = _human_value("logo_position", new_spec.get("logo_position"))
        old_s = _human_value("logo_scale", old_spec.get("logo_scale"))
        new_s = _human_value("logo_scale", new_spec.get("logo_scale"))
        verb = _size_verb(str(old_spec.get("logo_scale")), str(new_spec.get("logo_scale")))
        lines.append(f"• اللوغو كان {old_p} ({old_s})، نقلتو {new_p} و{verb}و لي {new_s}.")
        changed_fields.extend(["logo_position", "logo_scale"])
        skip_fields.update(["logo_position", "logo_scale"])
    elif logo_pos_changed:
        old_p = _human_value("logo_position", old_spec.get("logo_position"))
        new_p = _human_value("logo_position", new_spec.get("logo_position"))
        if new_spec.get("logo_position") == "hidden":
            lines.append(f"• اللوغو الجانبي كان {old_p}، خفيتو.")
        elif old_spec.get("logo_position") == "hidden":
            lines.append(f"• اللوغو الجانبي كان مخفي، أظهرتو {new_p}.")
        else:
            lines.append(f"• اللوغو كان {old_p}، نقلتو {new_p}.")
        changed_fields.append("logo_position")
        skip_fields.add("logo_position")
    elif logo_scale_changed:
        old_s = _human_value("logo_scale", old_spec.get("logo_scale"))
        new_s = _human_value("logo_scale", new_spec.get("logo_scale"))
        verb = _size_verb(str(old_spec.get("logo_scale")), str(new_spec.get("logo_scale")))
        lines.append(f"• حجم اللوغو كان {old_s}، {verb}و وبقى {new_s}.")
        changed_fields.append("logo_scale")
        skip_fields.add("logo_scale")

    ordered = [
        "theme", "avatar_style", "avatar_side", "avatar_scale",
        "logo_position", "logo_scale", "product_scale",
        "subtitle_size", "subtitle_position",
        "music_style", "music_volume",
        "voice_gender", "voice_rate",
        "headline", "badge", "price", "cta",
        "script", "caption", "hashtags",
    ]

    for key in ordered:
        if key in skip_fields:
            continue
        old_v = old_spec.get(key)
        new_v = new_spec.get(key)
        if old_v != new_v:
            label = FIELD_TITLES_AR.get(key, key)
            oh = _human_value(key, old_v)
            nh = _human_value(key, new_v)
            lines.append(f"• {label}: كان «{oh}»، وبقى «{nh}».")
            changed_fields.append(key)

    if not lines:
        return "ما لقيت فرق فعلي بين النسخة القديمة والجديدة. قولي بالضبط عايز تغير شنو؟", []

    return "\n".join(lines), changed_fields


def _size_verb(old_s: str, new_s: str) -> str:
    rank = {"small": 1, "medium": 2, "large": 3}
    return "كبرت" if rank.get(new_s, 2) >= rank.get(old_s, 2) else "صغرت"


# ==============================================================================
# 3. أدوات النص العربي (إزالة الإيموجي للفيديو، تنظيف <think>، استخراج JSON)
# ==============================================================================

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002700-\U000027BF"
    "\U00002600-\U000026FF"
    "\U0000FE0F"
    "\U0000200D"
    "]+",
    flags=re.UNICODE,
)


def strip_emojis(text: str) -> str:
    return re.sub(r"\s{2,}", " ", EMOJI_RE.sub("", text or "")).strip()


def strip_thinking(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"<reasoning>.*?</reasoning>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    return cleaned.strip()


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    cleaned = strip_thinking(text)
    if not cleaned:
        return None
    # مباشر
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    # داخل code block
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(1))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    # أول { لآخر }
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(cleaned[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


def safe_truncate(text: str, limit: int = 3800) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def has_edit_trigger(text: str) -> bool:
    """
    قانون التعديل: لا يعدل المسودة إلا لما المالك يقول 'عدل'/'أعدل'/'تعديل' صراحةً
    (أو يضغط زر [عدل]).
    """
    t = (text or "").strip()
    if not t:
        return False
    # يستثني الجمل الاستفهامية الافتراضية مثل "لو عدلنا بتفتكر شنو؟"
    if t.endswith("؟") and ("بتفتكر" in t or "رأيك" in t or "لو " in t):
        return False
    return bool(re.search(r"(^|\s)(أ?عدل|إعدل|تعديل|عدّل|عدله|عدلها|عدلو)(\s|$|[،.!:])", t))


# ==============================================================================
# 4. قاعدة البيانات والذاكرة الدائمة (SQLite)
# ==============================================================================

class MemoryStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=20)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._conn() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS kv_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS taste_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    note TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS drafts (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    image_path TEXT,
                    video_path TEXT,
                    spec_json TEXT NOT NULL,
                    edit_history_json TEXT NOT NULL,
                    published_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS trends_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    source TEXT,
                    fetched_at TEXT NOT NULL
                );
                """
            )

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock, self._conn() as c:
            row = c.execute("SELECT value FROM kv_settings WHERE key=?", (key,)).fetchone()
            if not row:
                return default
            try:
                return json.loads(row["value"])
            except Exception:
                return row["value"]

    def set(self, key: str, value: Any) -> None:
        raw = json.dumps(value, ensure_ascii=False)
        with self._lock, self._conn() as c:
            c.execute(
                "INSERT INTO kv_settings(key, value, updated_at) VALUES(?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                (key, raw, self._now()),
            )

    def delete(self, key: str) -> None:
        with self._lock, self._conn() as c:
            c.execute("DELETE FROM kv_settings WHERE key=?", (key,))

    def add_chat(self, role: str, content: str) -> None:
        with self._lock, self._conn() as c:
            c.execute(
                "INSERT INTO chat_history(role, content, created_at) VALUES(?,?,?)",
                (role, content[:2500], self._now()),
            )
            # نحتفظ بآخر 40 رسالة فقط للحفاظ على الخفة
            c.execute(
                "DELETE FROM chat_history WHERE id NOT IN "
                "(SELECT id FROM chat_history ORDER BY id DESC LIMIT 40)"
            )

    def get_recent_chat(self, limit: int = 12) -> List[Dict[str, str]]:
        with self._lock, self._conn() as c:
            rows = c.execute(
                "SELECT role, content FROM chat_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def add_taste(self, note: str) -> None:
        note = note.strip()
        if not note:
            return
        with self._lock, self._conn() as c:
            c.execute(
                "INSERT OR IGNORE INTO taste_notes(note, created_at) VALUES(?,?)",
                (note[:240], self._now()),
            )

    def get_tastes(self, limit: int = 15) -> List[str]:
        with self._lock, self._conn() as c:
            rows = c.execute(
                "SELECT note FROM taste_notes ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [r["note"] for r in rows]

    def get_preferred_spec(self) -> Dict[str, Any]:
        saved = self.get("preferred_spec", {})
        spec = copy.deepcopy(DEFAULT_SPEC)
        if isinstance(saved, dict):
            for k in (
                "theme", "avatar_style", "avatar_side", "avatar_scale",
                "logo_position", "logo_scale", "subtitle_size", "subtitle_position",
                "music_style", "music_volume", "voice_gender", "voice_rate", "product_scale",
            ):
                if k in saved and saved[k] is not None:
                    spec[k] = saved[k]
        return spec

    def save_preferred_spec(self, spec: Dict[str, Any]) -> None:
        style_keys = (
            "theme", "avatar_style", "avatar_side", "avatar_scale",
            "logo_position", "logo_scale", "subtitle_size", "subtitle_position",
            "music_style", "music_volume", "voice_gender", "voice_rate", "product_scale",
        )
        subset = {k: spec[k] for k in style_keys if k in spec}
        self.set("preferred_spec", subset)

    def create_draft(
        self,
        kind: str,
        spec: Dict[str, Any],
        image_path: Optional[str] = None,
        video_path: Optional[str] = None,
    ) -> str:
        draft_id = uuid.uuid4().hex[:8]
        now = self._now()
        with self._lock, self._conn() as c:
            c.execute(
                """
                INSERT INTO drafts(id, status, kind, image_path, video_path, spec_json, edit_history_json, published_json, created_at, updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    draft_id,
                    "preview",
                    kind,
                    image_path or "",
                    video_path or "",
                    json.dumps(spec, ensure_ascii=False),
                    json.dumps([], ensure_ascii=False),
                    json.dumps({}, ensure_ascii=False),
                    now,
                    now,
                ),
            )
        self.set("active_draft_id", draft_id)
        return draft_id

    def get_draft(self, draft_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._conn() as c:
            row = c.execute("SELECT * FROM drafts WHERE id=?", (draft_id,)).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "status": row["status"],
            "kind": row["kind"],
            "image_path": row["image_path"] or "",
            "video_path": row["video_path"] or "",
            "spec": json.loads(row["spec_json"]),
            "edit_history": json.loads(row["edit_history_json"]),
            "published": json.loads(row["published_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def get_active_draft(self) -> Optional[Dict[str, Any]]:
        draft_id = self.get("active_draft_id")
        if draft_id:
            d = self.get_draft(str(draft_id))
            if d and d["status"] == "preview":
                return d
        with self._lock, self._conn() as c:
            row = c.execute(
                "SELECT id FROM drafts WHERE status='preview' ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
        if row:
            return self.get_draft(row["id"])
        return None

    def update_draft(
        self,
        draft_id: str,
        *,
        status: Optional[str] = None,
        video_path: Optional[str] = None,
        spec: Optional[Dict[str, Any]] = None,
        edit_history: Optional[List[Dict[str, Any]]] = None,
        published: Optional[Dict[str, Any]] = None,
    ) -> None:
        current = self.get_draft(draft_id)
        if not current:
            return
        with self._lock, self._conn() as c:
            c.execute(
                """
                UPDATE drafts
                SET status=?, video_path=?, spec_json=?, edit_history_json=?, published_json=?, updated_at=?
                WHERE id=?
                """,
                (
                    status if status is not None else current["status"],
                    video_path if video_path is not None else current["video_path"],
                    json.dumps(spec if spec is not None else current["spec"], ensure_ascii=False),
                    json.dumps(edit_history if edit_history is not None else current["edit_history"], ensure_ascii=False),
                    json.dumps(published if published is not None else current["published"], ensure_ascii=False),
                    self._now(),
                    draft_id,
                ),
            )

    def log_trends(self, trends: List[Dict[str, str]]) -> None:
        now = self._now()
        with self._lock, self._conn() as c:
            for t in trends[:15]:
                c.execute(
                    "INSERT INTO trends_log(title, source, fetched_at) VALUES(?,?,?)",
                    (t.get("title", "")[:200], t.get("source", "")[:80], now),
                )
            c.execute(
                "DELETE FROM trends_log WHERE id NOT IN "
                "(SELECT id FROM trends_log ORDER BY id DESC LIMIT 100)"
            )

    def stats(self) -> Dict[str, int]:
        with self._lock, self._conn() as c:
            total = c.execute("SELECT COUNT(*) FROM drafts").fetchone()[0]
            pub = c.execute("SELECT COUNT(*) FROM drafts WHERE status='published'").fetchone()[0]
            prev = c.execute("SELECT COUNT(*) FROM drafts WHERE status='preview'").fetchone()[0]
            rej = c.execute("SELECT COUNT(*) FROM drafts WHERE status='rejected'").fetchone()[0]
            tastes = c.execute("SELECT COUNT(*) FROM taste_notes").fetchone()[0]
        return {"total": total, "published": pub, "preview": prev, "rejected": rej, "tastes": tastes}


# ==============================================================================
# 5. محلل أوامر التعديل بالدارجة السودانية (احتياطي فائق الدقة يعمل بدون API)
# ==============================================================================

def _detect_corner_position(text: str) -> Optional[str]:
    t = text
    has_right = any(w in t for w in ("يمين", "اليمين", "على اليمين"))
    has_left = any(w in t for w in ("شمال", "يسار", "اليسار", "الشمال"))
    has_top = any(w in t for w in ("فوق", "أعلى", "اعلى", "الأعلى"))
    has_bottom = any(w in t for w in ("تحت", "أسفل", "اسفل", "الأسفل"))
    has_center = any(w in t for w in ("نص", "النص", "وسط", "الوسط", "منتصف"))

    if has_top and has_right:
        return "top_right"
    if has_top and has_left:
        return "top_left"
    if has_bottom and has_right:
        return "bottom_right"
    if has_bottom and has_left:
        return "bottom_left"
    if has_top and has_center:
        return "top_center"
    return None


def _bump_scale(current: str, direction: str) -> str:
    order = ["small", "medium", "large"]
    idx = order.index(current) if current in order else 1
    if direction == "up":
        return order[min(2, idx + 1)]
    if direction == "down":
        return order[max(0, idx - 1)]
    return current


def parse_edit_intent_rules(text: str, current_spec: Dict[str, Any]) -> Dict[str, Any]:
    """
    يفهم أوامر التعديل باللهجة السودانية بدقة عالية،
    ويُستخدم كطبقة أولى مضمونة أو بالتكامل مع الذكاء الاصطناعي.
    """
    t = (text or "").strip()
    tl = t.lower()
    updates: Dict[str, Any] = {}

    # 1) موقع وحجم اللوغو
    mentions_logo = any(w in t for w in ("لوغو", "لوقو", "شعار", "الشعار", "اللوغو", "اللوقو", "logo"))
    if mentions_logo:
        pos = _detect_corner_position(t)
        if pos:
            updates["logo_position"] = pos
        elif any(w in t for w in ("اخفي", "أخفي", "شيل", "امسح", "بدون", "الغ")):
            updates["logo_position"] = "hidden"
        elif any(w in t for w in ("أظهر", "اظهر", "رجع", "خلي", "بين")):
            if current_spec.get("logo_position") == "hidden":
                updates["logo_position"] = "top_right"

        if any(w in t for w in ("كبر", "كبّر", "كبير", "أكبر", "اكبر", "وضح", "عظم")):
            updates["logo_scale"] = "large" if ("كبير شديد" in t or "جداً" in t) else _bump_scale(str(current_spec.get("logo_scale", "medium")), "up")
            if updates["logo_scale"] == current_spec.get("logo_scale"):
                updates["logo_scale"] = "large"
        elif any(w in t for w in ("صغر", "صغّر", "صغير", "أصغر", "اصغر", "قلل")):
            updates["logo_scale"] = "small" if ("صغير شديد" in t or "جداً" in t) else _bump_scale(str(current_spec.get("logo_scale", "medium")), "down")
            if updates["logo_scale"] == current_spec.get("logo_scale"):
                updates["logo_scale"] = "small"
        elif "متوسط" in t or "وسط" in t:
            updates["logo_scale"] = "medium"

    # 2) الأفتار
    mentions_avatar = any(w in t for w in ("أفتار", "افتار", "الأفتار", "الافتار", "شخصية", "الشخصية", "روبوت", "الروبوت", "avatar", "شماغ"))
    if mentions_avatar:
        if any(w in t for w in ("شيل", "اخفي", "أخفي", "بدون", "الغ", "احذف")):
            updates["avatar_style"] = "hidden"
        elif any(w in t for w in ("روبوت", "آلي", "الي", "robot")):
            updates["avatar_style"] = "saudi_robot"
        elif any(w in t for w in ("بنت", "امرأة", "حرمه", "حرمة", "سيدة", "نسائي", "بنات", "أنثى", "انثى")):
            updates["avatar_style"] = "saudi_woman"
        elif any(w in t for w in ("راجل", "رجل", "ولد", "شاب", "سعودي", "شماغ", "ثوب")):
            updates["avatar_style"] = "saudi_man"

        if any(w in t for w in ("يمين", "اليمين")):
            updates["avatar_side"] = "right"
        elif any(w in t for w in ("شمال", "يسار", "اليسار", "الشمال")):
            updates["avatar_side"] = "left"
        elif any(w in t for w in ("نص", "النص", "وسط", "الوسط")):
            updates["avatar_side"] = "center"

        if any(w in t for w in ("كبر", "كبير", "أكبر", "اكبر")):
            updates["avatar_scale"] = "large"
        elif any(w in t for w in ("صغر", "صغير", "أصغر", "اصغر")):
            updates["avatar_scale"] = "small"

    # 3) الثيم والخلفية والألوان
    theme_map = [
        (("ذهبي", "دهبي", "ذهب", "فاخر", "فخم", "فخامة", "أسود وذهب", "اسود وذهب", "gold"), "luxury_gold"),
        (("أخضر", "اخضر", "سعودي", "وطني", "زمرد", "green"), "saudi_green"),
        (("أزرق", "ازرق", "كحلي", "سماوي", "تقني", "ليلي", "blue"), "midnight_blue"),
        (("دافئ", "صحرا", "بني", "رملي", "عنابي", "برتقالي", "warm"), "desert_warm"),
        (("أبيض", "ابيض", "فاتح", "نظيف", "هادئ", "كريمي", "white"), "clean_white"),
        (("بنفسجي", "موف", "مجنون", "نيون", "وردي", "purple"), "neon_purple"),
    ]
    if any(w in t for w in ("خلفية", "الخلفية", "ثيم", "الثيم", "لون", "اللون", "أسلوب", "اسلوب", "ديزاين", "تصميم", "ستايل")) or any(
        kw in tl for kws, _ in theme_map for kw in kws
    ):
        for kws, theme_key in theme_map:
            if any(kw in tl for kw in kws):
                updates["theme"] = theme_key
                break

    # 4) الخط / الترجمة
    mentions_sub = any(w in t for w in ("خط", "الخط", "ترجمة", "الترجمة", "كتابة", "الكتابة", "سبتايتل", "subtitle"))
    if mentions_sub:
        if any(w in t for w in ("كبر", "كبّر", "كبير", "أكبر", "اكبر", "أوضح", "اوضح")):
            updates["subtitle_size"] = "large"
        elif any(w in t for w in ("صغر", "صغّر", "صغير", "أصغر", "اصغر")):
            updates["subtitle_size"] = "small"
        elif "متوسط" in t:
            updates["subtitle_size"] = "medium"

        if any(w in t for w in ("فوق", "أعلى", "اعلى")):
            updates["subtitle_position"] = "top"
        elif any(w in t for w in ("نص", "وسط", "منتصف")):
            updates["subtitle_position"] = "middle"
        elif any(w in t for w in ("تحت", "أسفل", "اسفل")):
            updates["subtitle_position"] = "bottom"

    # 5) المنتج
    if any(w in t for w in ("منتج", "المنتج", "صورة", "الصورة")):
        if any(w in t for w in ("كبر", "كبّر", "كبير", "أكبر", "اكبر")):
            updates["product_scale"] = "large"
        elif any(w in t for w in ("صغر", "صغّر", "صغير", "أصغر", "اصغر")):
            updates["product_scale"] = "small"

    # 6) الموسيقى
    mentions_music = any(w in t for w in ("موسيقى", "الموسيقى", "مزيكا", "المزيكا", "موسيقي", "ميوزك", "خلفية صوتية", "music"))
    if mentions_music:
        if any(w in t for w in ("شيل", "بدون", "امسح", "أوقف", "اوقف", "طفي", "الغ", "اكتم", "صامت")):
            updates["music_style"] = "none"
            updates["music_volume"] = 0.0
        elif any(w in t for w in ("عود", "شرقي", "سعودي", "تراثي", "خليجي")):
            updates["music_style"] = "oud_inspired"
            updates["music_volume"] = max(0.14, float(current_spec.get("music_volume", 0.16)) or 0.16)
        elif any(w in t for w in ("حماس", "سريع", "قوي", "نشاط", "شبابي")):
            updates["music_style"] = "energetic"
            updates["music_volume"] = max(0.16, float(current_spec.get("music_volume", 0.18)) or 0.18)
        elif any(w in t for w in ("هادي", "هادئ", "ناعم", "رايق")):
            updates["music_style"] = "calm"
            updates["music_volume"] = max(0.12, float(current_spec.get("music_volume", 0.14)) or 0.14)
        elif any(w in t for w in ("اعلاني", "إعلاني", "رسمي", "عصري", "احترافي")):
            updates["music_style"] = "corporate"
            updates["music_volume"] = max(0.15, float(current_spec.get("music_volume", 0.16)) or 0.16)

        if any(w in t for w in ("وطي", "اخفض", "خفض", "نقص", "قلل", "أخف", "اخف", "هادي")):
            updates["music_volume"] = round(max(0.06, (float(current_spec.get("music_volume", 0.16)) or 0.16) - 0.07), 2)
        elif any(w in t for w in ("علي", "علّي", "ارفع", "زيد", "أعلى", "اعلى", "قوي")):
            cur = float(current_spec.get("music_volume", 0.16)) or 0.16
            updates["music_volume"] = round(min(0.42, cur + 0.08), 2)
            if current_spec.get("music_style") == "none" and "music_style" not in updates:
                updates["music_style"] = "oud_inspired"

    # 7) الصوت (ذكر/أنثى + السرعة)
    if any(w in t for w in ("صوت", "الصوت", "معلق", "المعلق", "متحدث", "voice")):
        if any(w in t for w in ("بنت", "أنثى", "انثى", "امرأة", "حرمه", "حرمة", "نسائي", "زكية", "زهرية", "نورة")):
            updates["voice_gender"] = "female"
        elif any(w in t for w in ("راجل", "رجل", "ولد", "شاب", "ذكر", "حامد", "عبدالله", "فهد")):
            updates["voice_gender"] = "male"
        if any(w in t for w in ("أسرع", "اسرع", "سرع", "سريع")):
            updates["voice_rate"] = "+14%"
        elif any(w in t for w in ("أبطأ", "ابطأ", "بطئ", "بطيء", "على مهله", "روية")):
            updates["voice_rate"] = "-6%"
        elif any(w in t for w in ("طبيعي", "عادي", "متوازن")):
            updates["voice_rate"] = "+4%"

    # 8) السعر (مثلاً: "خلي السعر 149 ريال")
    price_match = re.search(r"(?:سعر|السعر|بـ|بي)\s*[:=]?\s*(\d{1,6}(?:[.,]\d{1,2})?\s*(?:ريال|ر\.س|SAR)?)", t)
    if price_match:
        pv = price_match.group(1).strip()
        if pv and not any(u in pv for u in ("ريال", "ر.س", "SAR")):
            pv = f"{pv} ريال"
        updates["price"] = pv

    # 9) الشارة (مثال: "الشارة عرض خاص")
    badge_match = re.search(r"(?:الشارة|شارة|التاج|العلامة)\s*[:=]?\s*[\"«]?([^\"»\n،,]{2,25})[\"»]?", t)
    if badge_match:
        updates["badge"] = badge_match.group(1).strip()

    # 10) العنوان (مثال: "العنوان: عطر الفخامة")
    hl_match = re.search(r"(?:العنوان|عنوان)\s*[:=]\s*[\"«]?([^\"»\n]{3,60})[\"»]?", t)
    if hl_match:
        updates["headline"] = hl_match.group(1).strip()

    # 11) عبارة الطلب CTA
    cta_match = re.search(r"(?:عبارة الطلب|الدعوة|cta)\s*[:=]\s*[\"«]?([^\"»\n]{3,60})[\"»]?", t, re.IGNORECASE)
    if cta_match:
        updates["cta"] = cta_match.group(1).strip()

    # 12) الكابشن
    cap_match = re.search(r"(?:الكابشن|كابشن|الوصف)\s*[:=]\s*([^\n]{5,400})", t)
    if cap_match:
        updates["caption"] = cap_match.group(1).strip()

    # 13) نص الصوت الصريح
    script_match = re.search(r"(?:النص|نص الكلام|السكريبت|الاسكريبت|قول|يقول)\s*[:=]\s*([^\n]{6,500})", t)
    if script_match:
        updates["script"] = script_match.group(1).strip()

    return updates


# ==============================================================================
# 6. العقل الذكي (Groq Qwen 3.8 الأساسي + OpenRouter :free الاحتياطي + فحص ذاتي)
# ==============================================================================

class AIBrain:
    def __init__(self, cfg: Config, memory: MemoryStore):
        self.cfg = cfg
        self.memory = memory
        self._unhealthy_until: Dict[str, float] = {}
        self.last_provider_used: str = "offline-rules"

    def _is_healthy(self, key: str) -> bool:
        return time.time() >= self._unhealthy_until.get(key, 0.0)

    def _mark_unhealthy(self, key: str, seconds: int = 3600, reason: str = "") -> None:
        self._unhealthy_until[key] = time.time() + seconds
        logger.warning("تخطي مؤقت للموديل %s لمدة %ss (%s)", key, seconds, reason[:140])

    def _system_prompt(self, store_name: str, store_tagline: str, extra_context: str = "") -> str:
        tastes = self.memory.get_tastes(10)
        taste_block = "\n".join(f"- {n}" for n in tastes) if tastes else "- لا توجد تفضيلات محفوظة بعد."
        return (
            "أنت «الحارس»، مساعد ذكاء اصطناعي احترافي وصديق مخلص لصاحب المتجر.\n"
            f"اسم المتجر الحالي: {store_name}\n"
            f"شعار/وصف المتجر: {store_tagline}\n"
            "قواعد اللغة الصارمة:\n"
            "1) المستخدم (المالك) يكتب لك باللهجة السودانية (مثال: «عدل الفيديو»، «غير زاوية اللوغو»، «شنو الترند هسي»).\n"
            "   لازم تفهم اللهجة السودانية 100%، وترد على المالك نفسه بلهجة سودانية طبيعية، ودّية، مختصرة ومفيدة.\n"
            "2) لكن أي محتوى موجّه للجمهور (نص الفيديو/script، العنوان/headline، الكابشن/caption، الهاشتاقات/hashtags، الشارة/badge، عبارة الطلب/cta)\n"
            "   لازم يكون باللهجة السعودية البيضاء الجذابة والاحترافية المناسبة للسوق السعودي.\n"
            "3) ممنوع تنشر أي شي براك — أي فيديو يمشي معاينة للمالك أول.\n"
            "4) لما المستخدم يطلب تعديل، اشرح بوضوح شنو كان وشنو بقى.\n"
            f"تفضيلات وذوق المالك المتذكرة:\n{taste_block}\n"
            f"{extra_context}"
        ).strip()

    async def _call_openai_compat(
        self,
        *,
        url: str,
        api_key: str,
        model: str,
        messages: List[Dict[str, Any]],
        provider_tag: str,
        temperature: float = 0.65,
        max_tokens: int = 900,
        json_mode: bool = False,
        extra_headers: Optional[Dict[str, str]] = None,
        extra_body: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        health_key = f"{provider_tag}:{model}"
        if not api_key or not self._is_healthy(health_key):
            return None

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if extra_headers:
            headers.update(extra_headers)

        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if extra_body:
            payload.update(extra_body)

        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                resp = await client.post(url, headers=headers, json=payload)

            if resp.status_code == 200:
                data = resp.json()
                choices = data.get("choices") or []
                if choices:
                    content = (choices[0].get("message") or {}).get("content") or ""
                    if isinstance(content, list):
                        content = " ".join(
                            p.get("text", "") for p in content if isinstance(p, dict)
                        )
                    content = strip_thinking(str(content))
                    if content:
                        self.last_provider_used = health_key
                        return content
                return None

            body_text = resp.text[:300]
            # لو خطأ بسبب json_object أو reasoning_effort نجرب بدونها بسرعة
            if resp.status_code == 400 and ("response_format" in body_text or "reasoning" in body_text or "json" in body_text.lower()):
                payload.pop("response_format", None)
                payload.pop("reasoning_effort", None)
                async with httpx.AsyncClient(timeout=45.0) as client:
                    resp2 = await client.post(url, headers=headers, json=payload)
                if resp2.status_code == 200:
                    data = resp2.json()
                    content = strip_thinking(
                        str(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
                    )
                    if content:
                        self.last_provider_used = health_key
                        return content

            if resp.status_code in (401, 403):
                self._mark_unhealthy(health_key, 1800, f"HTTP {resp.status_code} auth")
            elif resp.status_code == 402:
                self._mark_unhealthy(health_key, 7200, "HTTP 402 credit/card required")
            elif resp.status_code in (404, 410) or "deprecat" in body_text.lower() or "decommission" in body_text.lower():
                self._mark_unhealthy(health_key, 21600, f"HTTP {resp.status_code} model unavailable")
            elif resp.status_code == 429:
                self._mark_unhealthy(health_key, 180, "HTTP 429 rate limit")
            else:
                self._mark_unhealthy(health_key, 120, f"HTTP {resp.status_code}: {body_text}")
            return None
        except Exception as e:
            logger.warning("فشل الاتصال بـ %s: %s", health_key, e)
            self._mark_unhealthy(health_key, 60, str(e))
            return None

    async def complete(
        self,
        messages: List[Dict[str, Any]],
        *,
        needs_vision: bool = False,
        json_mode: bool = False,
        temperature: float = 0.65,
        max_tokens: int = 900,
    ) -> Optional[str]:
        # 1) الأساسي: Groq (qwen/qwen3.8-27b - يدعم رؤية الصور والنص ومجاني 100%)
        if self.cfg.GROQ_API_KEY:
            groq_candidates = [self.cfg.GROQ_MODEL_PRIMARY]
            if not needs_vision:
                groq_candidates.append(self.cfg.GROQ_MODEL_BACKUP)
            for model in groq_candidates:
                extra: Dict[str, Any] = {}
                if "qwen" in model.lower():
                    extra["reasoning_effort"] = "none"
                res = await self._call_openai_compat(
                    url=f"{self.cfg.GROQ_BASE_URL}/chat/completions",
                    api_key=self.cfg.GROQ_API_KEY,
                    model=model,
                    messages=messages,
                    provider_tag="groq",
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    extra_body=extra,
                )
                if res:
                    return res

        # 2) الاحتياطي: OpenRouter :free
        if self.cfg.OPENROUTER_API_KEY:
            or_headers = {
                "HTTP-Referer": self.cfg.PUBLIC_BASE_URL or "https://github.com/alharis-bot",
                "X-Title": "Al-Haris Bot",
            }
            models = list(self.cfg.OPENROUTER_MODELS)
            if needs_vision:
                # إعطاء أولوية لموديلات الرؤية المجانية أولاً
                vision_first = [
                    m for m in models
                    if any(k in m.lower() for k in ("gemma-4", "vl", "omni", "openrouter/free", "vision"))
                ]
                rest = [m for m in models if m not in vision_first]
                models = vision_first + rest

            for model in models:
                res = await self._call_openai_compat(
                    url=f"{self.cfg.OPENROUTER_BASE_URL}/chat/completions",
                    api_key=self.cfg.OPENROUTER_API_KEY,
                    model=model,
                    messages=messages,
                    provider_tag="openrouter",
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    extra_headers=or_headers,
                )
                if res:
                    return res

        return None

    async def transcribe_voice(self, audio_path: Path) -> Optional[str]:
        """تحويل الرسائل الصوتية بالسوداني/العربي لنص عبر Groq Whisper المجاني."""
        if not self.cfg.GROQ_API_KEY or not audio_path.exists():
            return None
        try:
            async with httpx.AsyncClient(timeout=40.0) as client:
                with audio_path.open("rb") as f:
                    files = {"file": (audio_path.name, f, "audio/ogg")}
                    data = {
                        "model": self.cfg.GROQ_STT_MODEL,
                        "language": "ar",
                        "prompt": "كلام باللهجة السودانية والعربية عن متجر وإعلانات وتعديل فيديو ولوجو.",
                    }
                    headers = {"Authorization": f"Bearer {self.cfg.GROQ_API_KEY}"}
                    resp = await client.post(
                        f"{self.cfg.GROQ_BASE_URL}/audio/transcriptions",
                        headers=headers,
                        files=files,
                        data=data,
                    )
            if resp.status_code == 200:
                return (resp.json().get("text") or "").strip() or None
            logger.warning("فشل تفريغ الصوت Groq STT: %s %s", resp.status_code, resp.text[:200])
            return None
        except Exception as e:
            logger.warning("خطأ تفريغ الصوت: %s", e)
            return None

    @staticmethod
    def _image_to_data_url(image_path: Path) -> str:
        with Image.open(image_path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=85)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"

    async def analyze_product_and_script(
        self,
        *,
        image_path: Optional[Path],
        user_note: str,
        store_name: str,
        store_tagline: str,
        base_spec: Dict[str, Any],
    ) -> Tuple[Dict[str, Any], str]:
        """يحلل صورة المنتج (أو الفكرة) ويكتب سكريبت سعودي وكابشن وهاشتاقات."""
        sys_prompt = self._system_prompt(
            store_name,
            store_tagline,
            extra_context=(
                "مهمتك الآن: تجهيز بيانات إعلان فيديو عمودي (9:16) جاهز للنشر في السعودية.\n"
                "أرجع JSON فقط بهذه المفاتيح بدون أي نص خارج الـ JSON:\n"
                "{\n"
                '  "product_name": "اسم المنتج المختصر",\n'
                '  "headline": "عنوان قصير جذاب بالسعودي (3-6 كلمات)",\n'
                '  "badge": "شارة قصيرة مثل: جديد / عرض خاص / الأكثر مبيعاً",\n'
                '  "price": "السعر إذا ذُكر فقط وإلا نص فارغ",\n'
                '  "cta": "عبارة طلب قصيرة بالسعودي مثل: اطلبها الحين قبل نفاد الكمية!",\n'
                '  "script": "نص منطوق للأفتار باللهجة السعودية البيضاء الجذابة (22 إلى 38 كلمة، واضح وجاهز للصوت بدون إيموجي)",\n'
                '  "caption": "كابشن احترافي بالسعودي للنشر في تليجرام وانستقرام مع إيموجي خفيفة",\n'
                '  "hashtags": "8 هاشتاقات سعودية مناسبة مفصولة بمسافة",\n'
                '  "suggested_theme": "saudi_green|luxury_gold|midnight_blue|desert_warm|clean_white|neon_purple",\n'
                '  "owner_reply": "رد قصير ودود للمالك بالسوداني يشرح شنو جهزتو في الإعلان"\n'
                "}"
            ),
        )

        text_instruction = (
            f"ملاحظة المالك عن المنتج/الفكرة: {user_note or 'حلل الصورة وطلع أقوى إعلان سعودي مناسب للمتجر'}\n"
            "تذكر: افهم كلام المالك سوداني، لكن الإعلان (script/headline/caption/hashtags) باللهجة السعودية فقط."
        )

        user_content: Any
        needs_vision = False
        if image_path and image_path.exists():
            needs_vision = True
            user_content = [
                {"type": "text", "text": text_instruction},
                {"type": "image_url", "image_url": {"url": self._image_to_data_url(image_path)}},
            ]
        else:
            user_content = text_instruction

        raw = await self.complete(
            [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_content}],
            needs_vision=needs_vision,
            json_mode=True,
            temperature=0.7,
            max_tokens=850,
        )

        spec = copy.deepcopy(base_spec)
        owner_reply = ""
        parsed = extract_json_object(raw or "") if raw else None

        if parsed:
            for k in ("headline", "badge", "price", "cta", "script", "caption", "hashtags"):
                val = parsed.get(k)
                if isinstance(val, str) and val.strip():
                    spec[k] = val.strip()
            spec["script"] = strip_emojis(spec["script"])
            st = str(parsed.get("suggested_theme") or "").strip()
            if st in THEMES and not self.memory.get("preferred_spec"):
                spec["theme"] = st
            owner_reply = str(parsed.get("owner_reply") or "").strip()
        else:
            # بديل ذكي يعمل بدون مفاتيح API
            note_clean = strip_emojis(user_note or "").strip()
            price_m = re.search(r"(\d{1,6}(?:[.,]\d{1,2})?\s*(?:ريال|ر\.س|SAR)?)", note_clean)
            if price_m:
                pv = price_m.group(1).strip()
                if not any(u in pv for u in ("ريال", "ر.س", "SAR")):
                    pv += " ريال"
                spec["price"] = pv
            title = note_clean[:42] if note_clean else f"عرض مميز من {store_name}"
            spec["headline"] = title
            spec["badge"] = "عرض مميز"
            spec["script"] = (
                f"يا هلا والله بمتابعين {store_name}! اليوم جايبين لكم {title}. "
                "خيار عملي وجودة تبيض الوجه وتستاهل التجربة فعلاً. "
                + (f"وبسعر ولا أروع {spec['price']} فقط! " if spec["price"] else "")
                + "لا تفوتكم الفرصة، اطلبوا الحين والكمية محدودة."
            )
            spec["caption"] = (
                f"يا هلا والله! وصلنا لكم {title} في {store_name} ✨\n"
                + (f"السعر: {spec['price']} فقط!\n" if spec["price"] else "")
                + "جودة مضمونة وسرعة في التوصيل داخل السعودية 🇸🇦\n"
                "للطلب تواصلوا معنا الحين!"
            )
            store_tag = re.sub(r"\s+", "_", store_name)
            spec["hashtags"] = f"#السعودية #الرياض #جدة #تسوق #عروض #{store_tag} #ترند_السعودية #اكسبلور"
            owner_reply = f"جهزت لك معاينة الإعلان بلهجة سعودية جذابة عن «{title}»، شوفها وأنا منتظر قرارك!"

        return spec, owner_reply

    async def parse_edit_command(
        self,
        *,
        user_text: str,
        current_spec: Dict[str, Any],
        store_name: str,
        store_tagline: str,
    ) -> Tuple[Dict[str, Any], str]:
        """يحلل طلب التعديل بالذكاء الاصطناعي + القواعد السودانية لضمان دقة 100%."""
        rule_updates = parse_edit_intent_rules(user_text, current_spec)
        new_spec = copy.deepcopy(current_spec)
        llm_note = ""

        # إذا كان هناك API key نستخدم AI أيضاً لفهم التعديلات الحرة (مثل: "غير النص وخليه حماسي أكثر")
        if self.cfg.GROQ_API_KEY or self.cfg.OPENROUTER_API_KEY:
            sys_prompt = self._system_prompt(
                store_name,
                store_tagline,
                extra_context=(
                    "المالك يطلب تعديل الفيديو الحالي.\n"
                    "عدّل فقط الحقول التي طلبها المالك ولا تغير الباقي أبداً!\n"
                    "القيم المسموحة:\n"
                    f"- theme: {list(THEMES.keys())}\n"
                    "- avatar_style: ['saudi_robot','saudi_man','saudi_woman','hidden']\n"
                    "- avatar_side: ['right','left','center']\n"
                    "- avatar_scale: ['small','medium','large']\n"
                    "- logo_position: ['top_right','top_left','bottom_right','bottom_left','top_center','hidden']\n"
                    "- logo_scale: ['small','medium','large']\n"
                    "- subtitle_size: ['small','medium','large']\n"
                    "- subtitle_position: ['bottom','middle','top']\n"
                    "- music_style: ['oud_inspired','corporate','energetic','calm','none']\n"
                    "- music_volume: رقم بين 0.0 و 0.45\n"
                    "- voice_gender: ['male','female']\n"
                    "- voice_rate: مثل '-6%', '+4%', '+14%'\n"
                    "- product_scale: ['small','medium','large']\n"
                    "- حقول النص (بالسعودي دائماً): headline, badge, price, cta, script, caption, hashtags\n"
                    "أرجع JSON فقط:\n"
                    '{"updates": { ...الحقول المعدلة فقط... }, "reply_sudanese": "وصف مختصر بالسوداني شنو عدلت"}'
                ),
            )
            prompt = (
                f"المواصفات الحالية (JSON):\n{json.dumps(current_spec, ensure_ascii=False)}\n\n"
                f"طلب التعديل من المالك:\n{user_text}"
            )
            raw = await self.complete(
                [{"role": "system", "content": sys_prompt}, {"role": "user", "content": prompt}],
                json_mode=True,
                temperature=0.3,
                max_tokens=700,
            )
            parsed = extract_json_object(raw or "") if raw else None
            if parsed and isinstance(parsed.get("updates"), dict):
                allowed_vals = {
                    "theme": set(THEMES.keys()),
                    "avatar_style": {"saudi_robot", "saudi_man", "saudi_woman", "hidden"},
                    "avatar_side": {"right", "left", "center"},
                    "avatar_scale": {"small", "medium", "large"},
                    "logo_position": {"top_right", "top_left", "bottom_right", "bottom_left", "top_center", "hidden"},
                    "logo_scale": {"small", "medium", "large"},
                    "subtitle_size": {"small", "medium", "large"},
                    "subtitle_position": {"bottom", "middle", "top"},
                    "music_style": {"oud_inspired", "corporate", "energetic", "calm", "none"},
                    "voice_gender": {"male", "female"},
                    "product_scale": {"small", "medium", "large"},
                }
                for k, v in parsed["updates"].items():
                    if k in allowed_vals and v in allowed_vals[k]:
                        new_spec[k] = v
                    elif k == "music_volume":
                        try:
                            new_spec[k] = round(max(0.0, min(0.45, float(v))), 2)
                        except Exception:
                            pass
                    elif k == "voice_rate" and isinstance(v, str) and re.match(r"^[+-]?\d{1,2}%$", v.strip()):
                        new_spec[k] = v.strip()
                    elif k in ("headline", "badge", "price", "cta", "script", "caption", "hashtags") and isinstance(v, str):
                        new_spec[k] = strip_emojis(v.strip()) if k == "script" else v.strip()
                llm_note = str(parsed.get("reply_sudanese") or "").strip()

        # دمج قواعد اللهجة السودانية الصريحة كضمان نهائي للدقة
        for k, v in rule_updates.items():
            new_spec[k] = v

        return new_spec, llm_note

    async def suggest_trend_ideas(
        self,
        trends: List[Dict[str, str]],
        store_name: str,
        store_tagline: str,
    ) -> List[Dict[str, str]]:
        """يحوّل ترندات السعودية إلى 3 أفكار فيديو عملية للمتجر."""
        trend_lines = "\n".join(f"- {t['title']} ({t.get('source','')})" for t in trends[:10])
        if self.cfg.GROQ_API_KEY or self.cfg.OPENROUTER_API_KEY:
            sys_prompt = self._system_prompt(
                store_name,
                store_tagline,
                extra_context=(
                    "حول هذه الترندات السعودية إلى 3 أفكار فيديوهات قصيرة (9:16) مناسبة للمتجر.\n"
                    "أرجع JSON فقط بهذا الشكل:\n"
                    '{"ideas": [{"title": "عنوان الفكرة بالسوداني/العربي", "hook": "أول جملة خطافة بالسعودي", "angle": "شرح مختصر للزاوية التسويقية"}]}'
                ),
            )
            raw = await self.complete(
                [{"role": "system", "content": sys_prompt}, {"role": "user", "content": f"الترندات الحالية في السعودية:\n{trend_lines}"}],
                json_mode=True,
                temperature=0.75,
                max_tokens=700,
            )
            parsed = extract_json_object(raw or "") if raw else None
            if parsed and isinstance(parsed.get("ideas"), list) and parsed["ideas"]:
                out = []
                for item in parsed["ideas"][:3]:
                    if isinstance(item, dict) and item.get("title"):
                        out.append({
                            "title": str(item["title"]).strip()[:90],
                            "hook": str(item.get("hook") or "").strip()[:140],
                            "angle": str(item.get("angle") or "").strip()[:180],
                        })
                if out:
                    return out

        # بديل ذكي بدون API
        ideas = []
        for t in trends[:3]:
            tt = t["title"]
            ideas.append({
                "title": f"ربط منتج {store_name} بترند: {tt[:50]}",
                "hook": f"يا هلا والله! الكل اليوم يتكلم عن {tt[:40]}..",
                "angle": "فيديو قصير سريع بالأفتار يربط الترند السعودي بقيمة منتجك وعرضك الحالي.",
            })
        return ideas

    async def chat_reply(
        self,
        user_text: str,
        store_name: str,
        store_tagline: str,
        has_active_draft: bool = False,
    ) -> str:
        """محادثة ذكية طبيعية باللهجة السودانية مع تذكر السياق وذوق المالك."""
        extra = (
            "تذكّر: في مسودة فيديو حالية منتظرة قرار المالك. لا توهمو إنك عدّلتها الآن. "
            "لو كان بسأل أو بناقش تعديل، جاوبو واقترح عليه، وذكرو إنو لو عايز يطبقو يقول «أعدل» أو يضغط زر [عدل]."
            if has_active_draft
            else "لو المالك طلب فكرة أو سأل عن شغلك أو دردش معاك، رد عليه بود سوداني واضح وعملي."
        )
        history = self.memory.get_recent_chat(10)
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": self._system_prompt(store_name, store_tagline, extra)}
        ]
        for h in history:
            messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": user_text})

        res = await self.complete(messages, temperature=0.72, max_tokens=500)
        if res:
            return res

        # بديل محلي ودود إذا ما في مفاتيح AI بعد
        if has_active_draft:
            return (
                "سمعتك يا غالي! 🤝 حالياً ما مركّب مفتاح الذكاء الاصطناعي (GROQ_API_KEY أو OPENROUTER_API_KEY)، "
                "لكن كل أوامر الفيديو والتعديل والنشر شغالة تمام.\n"
                "لو عايز تعدل الفيديو الحالي، اضغط زر [عدل] أو اكتب مثلاً: «أعدل، ودي اللوغو شمال تحت وكبرو وخلي الخلفية ذهبي»."
            )
        return (
            "يا هلا بيك يا زول! أنا الحارس، جاهز أخدمك 24 ساعة. ✨\n"
            "• أرسل لي **صورة أي منتج** وأعمل ليك منها فيديو إعلاني سعودي كامل!\n"
            "• اكتب `/trends` عشان أفتش ليك ترندات السعودية وأقترح أفكار.\n"
            "• اكتب `/setlogo` عشان ترفع لوغو المتجر ويلبسو الأفتار.\n"
            "• ولما تضيف `GROQ_API_KEY` في Render حأبقى أذكى وأسولف معاك بتفاصيل أكبر!"
        )


# ==============================================================================
# 7. صائد الترندات السعودي (مجاني 100% بدون أي API Key)
# ==============================================================================

class TrendHunter:
    GOOGLE_TRENDS_SA = "https://trends.google.com/trending/rss?geo=SA"
    GOOGLE_NEWS_SA = "https://news.google.com/rss?hl=ar&gl=SA&ceid=SA:ar"
    # فلترة الأخبار الحساسة/المأساوية لتبقى أفكار الإعلانات آمنة للعلامة التجارية
    UNSAFE_KEYWORDS = (
        "attack", "war", "killed", "dead", "bomb", "missile", "strike", "terror",
        "funeral", "accident", "crash", "murder", "arrest", "houthis", "explosion",
        "وفاة", "مقتل", "قتل", "انفجار", "هجوم", "حرب", "صاروخ", "قصف", "حادث",
        "جريمة", "حوثي", "شهيد", "إصابة", "غارة", "انتحار", "زلزال", "فيضان",
    )

    @classmethod
    def _is_brand_safe(cls, title: str) -> bool:
        tl = title.lower()
        return not any(k in tl for k in cls.UNSAFE_KEYWORDS)

    @classmethod
    async def fetch_saudi_trends(cls, limit: int = 8) -> List[Dict[str, str]]:
        results: List[Dict[str, str]] = []
        seen = set()

        for url, source_label in (
            (cls.GOOGLE_TRENDS_SA, "ترندات جوجل السعودية"),
            (cls.GOOGLE_NEWS_SA, "أخبار السعودية"),
        ):
            try:
                async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
                    resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0 (AlHarisBot/1.0)"})
                if resp.status_code != 200 or not resp.text.strip():
                    continue
                root = ET.fromstring(resp.content)
                for item in root.findall(".//item"):
                    title_el = item.find("title")
                    title = (title_el.text or "").strip() if title_el is not None else ""
                    title = re.sub(r"\s*-\s*[^-]{2,40}$", "", title).strip() if "أخبار" in source_label else title
                    if title and len(title) >= 3 and title not in seen and cls._is_brand_safe(title):
                        seen.add(title)
                        results.append({"title": title[:90], "source": source_label})
                        if len(results) >= limit:
                            return results
            except Exception as e:
                logger.info("تعذر جلب %s مؤقتاً: %s", source_label, e)

        if not results:
            return FALLBACK_SAUDI_TRENDS[:limit]
        return results[:limit]


# ==============================================================================
# 8. محرك الصوت السعودي والموسيقى الخلفية (edge-tts + Groq Orpheus + gTTS + Synth)
# ==============================================================================

def find_ffmpeg_exe() -> str:
    if HAS_IMAGEIO_FFMPEG:
        try:
            exe = imageio_ffmpeg.get_ffmpeg_exe()
            if exe and os.path.exists(exe):
                return exe
        except Exception:
            pass
    sys_exe = shutil.which("ffmpeg")
    if sys_exe:
        return sys_exe
    raise RuntimeError("لم يتم العثور على ffmpeg! ثبّت مكتبة imageio-ffmpeg.")


class AudioEngine:
    def __init__(self, cfg: Config):
        self.cfg = cfg

    async def synthesize_voice(
        self,
        text: str,
        output_wav: Path,
        *,
        gender: str = "male",
        rate: str = "+4%",
    ) -> Tuple[float, List[Tuple[float, float, str]], str]:
        """
        يولّد صوتاً سعودياً طبيعياً ويعيد:
        (المدة بالثواني، قائمة توقيت الجمل/الترجمة، اسم المزود المستخدم)
        """
        clean_text = strip_emojis(text).strip() or "يا هلا والله، هذا عرضنا المميز اليوم!"
        raw_audio = output_wav.with_suffix(".tts_raw.mp3")
        raw_groq_wav = output_wav.with_suffix(".tts_groq.wav")
        ffmpeg_exe = find_ffmpeg_exe()
        sentence_timings: List[Tuple[float, float, str]] = []
        provider_used = "silent"

        # 1) الأساسي: Microsoft Edge Neural Saudi Voices (مجاني بدون بطاقة وبدون حد يومي)
        if HAS_EDGE_TTS:
            voice = self.cfg.TTS_VOICE_FEMALE if gender == "female" else self.cfg.TTS_VOICE_MALE
            safe_rate = rate if re.match(r"^[+-]\d{1,2}%$", rate or "") else "+4%"
            try:
                communicate = edge_tts.Communicate(clean_text, voice=voice, rate=safe_rate)
                word_events: List[Tuple[float, float, str]] = []
                with raw_audio.open("wb") as audio_file:
                    async for chunk in communicate.stream():
                        ctype = chunk.get("type")
                        if ctype == "audio":
                            audio_file.write(chunk["data"])
                        elif ctype == "WordBoundary":
                            off = float(chunk.get("offset", 0)) / 10_000_000.0
                            dur = float(chunk.get("duration", 0)) / 10_000_000.0
                            wtxt = str(chunk.get("text", "")).strip()
                            if wtxt:
                                word_events.append((off, off + max(0.08, dur), wtxt))
                if raw_audio.exists() and raw_audio.stat().st_size > 1000:
                    self._convert_to_wav(ffmpeg_exe, raw_audio, output_wav)
                    sentence_timings = self._group_words_to_subtitles(word_events)
                    provider_used = f"edge-tts ({voice})"
            except Exception as e:
                logger.warning("تعذر edge-tts، نجرب البديل السعودي: %s", e)

        # 2) البديل الأول: Groq Orpheus Arabic Saudi (صوت سعودي أصلي!)
        if provider_used == "silent" and self.cfg.GROQ_API_KEY:
            try:
                ok = await self._groq_saudi_tts(clean_text, raw_groq_wav, gender=gender, ffmpeg_exe=ffmpeg_exe)
                if ok and raw_groq_wav.exists() and raw_groq_wav.stat().st_size > 1000:
                    self._convert_to_wav(ffmpeg_exe, raw_groq_wav, output_wav)
                    provider_used = f"groq-orpheus-saudi"
            except Exception as e:
                logger.warning("تعذر Groq Orpheus TTS: %s", e)

        # 3) البديل الثاني: gTTS العربي المجاني
        if provider_used == "silent" and HAS_GTTS:
            try:
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, lambda: gTTS(text=clean_text, lang="ar").save(str(raw_audio)))
                if raw_audio.exists() and raw_audio.stat().st_size > 1000:
                    self._convert_to_wav(ffmpeg_exe, raw_audio, output_wav)
                    provider_used = "gTTS (ar)"
            except Exception as e:
                logger.warning("تعذر gTTS: %s", e)

        # 4) خط دفاع أخير: صمت نظيف حتى لا يتوقف تصدير الفيديو أبداً
        if provider_used == "silent" or not output_wav.exists():
            est_dur = max(6.0, min(20.0, len(clean_text.split()) * 0.45 + 1.5))
            self._write_silence_wav(output_wav, est_dur)

        # تنظيف الملفات المؤقتة
        for tmp in (raw_audio, raw_groq_wav):
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass

        duration = self.get_wav_duration(output_wav)
        if not sentence_timings:
            sentence_timings = self._split_text_evenly(clean_text, duration)
        return duration, sentence_timings, provider_used

    async def _groq_saudi_tts(self, text: str, out_wav: Path, *, gender: str, ffmpeg_exe: str) -> bool:
        voice = self.cfg.GROQ_TTS_VOICE_FEMALE if gender == "female" else self.cfg.GROQ_TTS_VOICE_MALE
        # Groq Orpheus حد النص الأقصى ~200 حرف للطلب الواحد، نقسمو بذكاء
        chunks = self._chunk_for_tts(text, max_chars=175)
        part_files: List[Path] = []
        headers = {"Authorization": f"Bearer {self.cfg.GROQ_API_KEY}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                for i, ch in enumerate(chunks):
                    payload = {
                        "model": self.cfg.GROQ_TTS_MODEL,
                        "input": ch,
                        "voice": voice,
                        "response_format": "wav",
                    }
                    resp = await client.post(
                        f"{self.cfg.GROQ_BASE_URL}/audio/speech", headers=headers, json=payload
                    )
                    if resp.status_code != 200:
                        return False
                    pf = out_wav.with_suffix(f".part{i}.wav")
                    pf.write_bytes(resp.content)
                    part_files.append(pf)
            if len(part_files) == 1:
                shutil.move(str(part_files[0]), str(out_wav))
                return True
            list_file = out_wav.with_suffix(".concat.txt")
            list_file.write_text("\n".join(f"file '{p.as_posix()}'" for p in part_files), encoding="utf-8")
            subprocess.run(
                [ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(out_wav)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            list_file.unlink(missing_ok=True)
            return True
        finally:
            for p in part_files:
                try:
                    p.unlink(missing_ok=True)
                except Exception:
                    pass

    @staticmethod
    def _chunk_for_tts(text: str, max_chars: int = 175) -> List[str]:
        parts = re.split(r"(?<=[.!؟،])\s+", text.strip())
        chunks: List[str] = []
        cur = ""
        for p in parts:
            if not p:
                continue
            if len(cur) + len(p) + 1 <= max_chars:
                cur = f"{cur} {p}".strip()
            else:
                if cur:
                    chunks.append(cur)
                cur = p[:max_chars]
        if cur:
            chunks.append(cur)
        return chunks or [text[:max_chars]]

    @staticmethod
    def _convert_to_wav(ffmpeg_exe: str, src: Path, dst: Path) -> None:
        subprocess.run(
            [
                ffmpeg_exe, "-y", "-i", str(src),
                "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le",
                str(dst),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    @staticmethod
    def _write_silence_wav(path: Path, duration: float, sr: int = 22050) -> None:
        n_samples = max(1, int(duration * sr))
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(b"\x00\x00" * n_samples)

    @staticmethod
    def get_wav_duration(path: Path) -> float:
        try:
            with wave.open(str(path), "rb") as wf:
                return wf.getnframes() / float(wf.getframerate() or 22050)
        except Exception:
            return 8.0

    @staticmethod
    def extract_amplitude_envelope(wav_path: Path, fps: int, total_frames: int) -> List[float]:
        """يستخرج طاقة الصوت لكل فريم لتحريك فم الأفتار بدقة مع الكلام الحقيقي."""
        try:
            with wave.open(str(wav_path), "rb") as wf:
                sr = wf.getframerate()
                ch = wf.getnchannels()
                sw = wf.getsampwidth()
                raw = wf.readframes(wf.getnframes())
            if sw != 2 or not raw:
                return [0.0] * total_frames
            samples = struct.unpack(f"<{len(raw) // 2}h", raw)
            if ch > 1:
                samples = samples[::ch]
            win = max(1, sr // max(1, fps))
            rms_vals: List[float] = []
            for f in range(total_frames):
                s = f * win
                e = min(len(samples), s + win)
                if s >= len(samples):
                    rms_vals.append(0.0)
                    continue
                chunk = samples[s:e]
                mean_sq = sum(x * x for x in chunk) / max(1, len(chunk))
                rms_vals.append(math.sqrt(mean_sq))
            peak = max(rms_vals) if rms_vals else 1.0
            if peak < 50.0:
                return [0.0] * total_frames
            norm = [min(1.0, (v / peak) ** 0.75) for v in rms_vals]
            # تنعيم خفيف للحركة الطبيعية
            smooth: List[float] = []
            for i, v in enumerate(norm):
                prev = norm[i - 1] if i > 0 else v
                nxt = norm[i + 1] if i + 1 < len(norm) else v
                smooth.append(round(0.25 * prev + 0.5 * v + 0.25 * nxt, 3))
            return smooth
        except Exception:
            return [0.35 if (i % 6 < 3) else 0.08 for i in range(total_frames)]

    @staticmethod
    def _group_words_to_subtitles(words: List[Tuple[float, float, str]], chunk_size: int = 5) -> List[Tuple[float, float, str]]:
        if not words:
            return []
        subs: List[Tuple[float, float, str]] = []
        buf: List[Tuple[float, float, str]] = []
        for item in words:
            buf.append(item)
            ends_punct = bool(re.search(r"[.!؟،,]$", item[2]))
            if len(buf) >= chunk_size or (ends_punct and len(buf) >= 3):
                subs.append((buf[0][0], buf[-1][1], " ".join(x[2] for x in buf)))
                buf = []
        if buf:
            subs.append((buf[0][0], buf[-1][1], " ".join(x[2] for x in buf)))
        return subs

    @staticmethod
    def _split_text_evenly(text: str, duration: float, words_per_chunk: int = 5) -> List[Tuple[float, float, str]]:
        words = text.split()
        if not words:
            return [(0.0, duration, "")]
        chunks = [" ".join(words[i : i + words_per_chunk]) for i in range(0, len(words), words_per_chunk)]
        total_chars = sum(max(1, len(c)) for c in chunks)
        t = 0.15
        usable = max(1.0, duration - 0.3)
        out: List[Tuple[float, float, str]] = []
        for c in chunks:
            d = usable * (max(1, len(c)) / total_chars)
            out.append((t, min(duration, t + d), c))
            t += d
        return out

    @staticmethod
    def synthesize_music(style: str, duration: float, out_wav: Path, sr: int = 22050) -> bool:
        """
        يولّد موسيقى خلفية نقية بدون حقوق نشر (Pure Python — صفر ملفات خارجية!).
        الأنماط: oud_inspired | corporate | energetic | calm | none
        """
        if style == "none" or duration <= 0.1:
            return False

        n_samples = int(duration * sr)
        buf = [0.0] * n_samples
        two_pi = 2.0 * math.pi

        if style == "oud_inspired":
            # مقام حجاز دافئ (عود إلكتروني ناعم + باد خفيف)
            scale = [220.0, 233.08, 277.18, 293.66, 329.63, 349.23, 415.30, 440.0]
            melody = [0, 3, 2, 1, 0, 2, 3, 4, 3, 2, 1, 0, 4, 5, 4, 3]
            step_sec = 0.42
            for idx in range(int(duration / step_sec) + 1):
                freq = scale[melody[idx % len(melody)]]
                start = int(idx * step_sec * sr)
                plen = int(0.85 * sr)
                for j in range(plen):
                    pos = start + j
                    if pos >= n_samples:
                        break
                    dt = j / sr
                    env = math.exp(-dt * 4.2) * (1.0 - math.exp(-dt * 80.0))
                    # نغمة وترية دافئة (توافقات)
                    s = (
                        0.60 * math.sin(two_pi * freq * dt)
                        + 0.25 * math.sin(two_pi * freq * 2.0 * dt) * math.exp(-dt * 6.0)
                        + 0.12 * math.sin(two_pi * freq * 3.0 * dt) * math.exp(-dt * 9.0)
                    )
                    buf[pos] += s * env * 0.40
                # نقرة إيقاع دافئة ناعمة كل نبضتين
                if idx % 2 == 0:
                    klen = int(0.18 * sr)
                    for j in range(klen):
                        pos = start + j
                        if pos >= n_samples:
                            break
                        dt = j / sr
                        kf = 95.0 * math.exp(-dt * 24.0) + 42.0
                        buf[pos] += math.sin(two_pi * kf * dt) * math.exp(-dt * 22.0) * 0.32
            # باد قرار ناعم (A2 + E3)
            for i in range(n_samples):
                t = i / sr
                pad = (math.sin(two_pi * 110.0 * t) + 0.5 * math.sin(two_pi * 164.81 * t)) * 0.08
                buf[i] += pad

        elif style == "energetic":
            # إيقاع عصري سريع وحماسي للإعلانات
            arp = [261.63, 329.63, 392.00, 523.25, 293.66, 349.23, 440.00, 587.33]
            beat = 0.25
            for idx in range(int(duration / beat) + 1):
                start = int(idx * beat * sr)
                freq = arp[idx % len(arp)]
                plen = int(0.28 * sr)
                for j in range(plen):
                    pos = start + j
                    if pos >= n_samples:
                        break
                    dt = j / sr
                    env = math.exp(-dt * 8.5)
                    buf[pos] += (0.7 * math.sin(two_pi * freq * dt) + 0.25 * math.sin(two_pi * freq * 2.0 * dt)) * env * 0.32
                if idx % 2 == 0:
                    for j in range(int(0.16 * sr)):
                        pos = start + j
                        if pos >= n_samples:
                            break
                        dt = j / sr
                        buf[pos] += math.sin(two_pi * (120.0 * math.exp(-dt * 28.0) + 45.0) * dt) * math.exp(-dt * 18.0) * 0.45

        elif style == "calm":
            # كوردات راقية وهادئة للمنتجات الفاخرة
            chords = [
                (220.00, 261.63, 329.63),
                (174.61, 220.00, 261.63),
                (196.00, 246.94, 293.66),
                (164.81, 196.00, 246.94),
            ]
            clen = 2.4
            for i in range(n_samples):
                t = i / sr
                ci = int(t / clen) % len(chords)
                lt = (t % clen) / clen
                cenv = math.sin(math.pi * lt) ** 0.55
                val = sum(math.sin(two_pi * f * t) for f in chords[ci]) / 3.0
                buf[i] += val * cenv * 0.32

        else:
            # corporate: مشرق وحديث ومناسب لكل المنتجات
            chords = [
                (261.63, 329.63, 392.00),
                (220.00, 261.63, 329.63),
                (174.61, 220.00, 261.63),
                (196.00, 246.94, 293.66),
            ]
            step = 0.5
            for idx in range(int(duration / step) + 1):
                start = int(idx * step * sr)
                chord = chords[(idx // 4) % len(chords)]
                note = chord[idx % 3]
                for j in range(int(0.55 * sr)):
                    pos = start + j
                    if pos >= n_samples:
                        break
                    dt = j / sr
                    env = math.exp(-dt * 5.0) * (1.0 - math.exp(-dt * 90.0))
                    buf[pos] += math.sin(two_pi * note * dt) * env * 0.34
                if idx % 2 == 0:
                    for j in range(int(0.14 * sr)):
                        pos = start + j
                        if pos >= n_samples:
                            break
                        dt = j / sr
                        buf[pos] += math.sin(two_pi * (88.0 * math.exp(-dt * 26.0) + 46.0) * dt) * math.exp(-dt * 22.0) * 0.25

        # تلاشي ناعم في البداية والنهاية
        fade_in = int(min(0.6, duration * 0.15) * sr)
        fade_out = int(min(1.0, duration * 0.20) * sr)
        peak = max(abs(x) for x in buf) or 1.0
        pcm = bytearray()
        for i, x in enumerate(buf):
            g = 1.0
            if i < fade_in:
                g = i / max(1, fade_in)
            elif i > n_samples - fade_out:
                g = max(0.0, (n_samples - i) / max(1, fade_out))
            sample = int(max(-1.0, min(1.0, (x / peak) * 0.85 * g)) * 32767)
            pcm.extend(struct.pack("<h", sample))

        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(bytes(pcm))
        return True

    @staticmethod
    def mix_voice_and_music(
        voice_wav: Path,
        music_wav: Optional[Path],
        out_wav: Path,
        music_volume: float = 0.16,
    ) -> Path:
        ffmpeg_exe = find_ffmpeg_exe()
        if not music_wav or not music_wav.exists() or music_volume <= 0.01:
            shutil.copyfile(voice_wav, out_wav)
            return out_wav
        vol = max(0.02, min(0.50, float(music_volume)))
        subprocess.run(
            [
                ffmpeg_exe, "-y",
                "-i", str(voice_wav),
                "-i", str(music_wav),
                "-filter_complex",
                f"[0:a]volume=1.08,apad=pad_dur=0.6[v];[1:a]volume={vol:.2f}[m];[v][m]amix=inputs=2:duration=first:dropout_transition=2[out]",
                "-map", "[out]",
                "-ar", "22050", "-ac", "1", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return out_wav


# ==============================================================================
# 9. استوديو الفيديو العمودي 9:16 (أفتار سعودي/روبوت لابس اللوغو + ترجمة RTL + منتج)
# ==============================================================================

class VideoStudio:
    def __init__(self, cfg: Config, audio_engine: AudioEngine):
        self.cfg = cfg
        self.audio = audio_engine
        self.font_path: Optional[Path] = None
        self.use_native_raqm: bool = bool(pil_features.check("raqm"))
        self._font_cache: Dict[int, ImageFont.FreeTypeFont] = {}

    def ensure_font(self) -> Optional[Path]:
        if self.font_path and self.font_path.exists():
            return self.font_path

        # 1) خط عربي محمّل مسبقاً داخل مجلد الخطوط
        for cand in sorted(self.cfg.fonts_dir.glob("*.ttf")):
            if cand.stat().st_size > 20_000:
                self.font_path = cand
                return cand

        # 2) محاولة تحميل خط عربي حديث (Cairo / Tajawal / IBM Plex)
        for url in self.cfg.FONT_URLS:
            fname = urllib.parse.unquote(url.split("/")[-1]).replace("[", "_").replace("]", "_").replace(",", "_")
            dst = self.cfg.fonts_dir / fname
            try:
                with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                    r = client.get(url)
                if r.status_code == 200 and len(r.content) > 20_000:
                    dst.write_bytes(r.content)
                    # التحقق إنو Pillow بقدر يفتحو
                    ImageFont.truetype(str(dst), 28)
                    self.font_path = dst
                    logger.info("تم تجهيز الخط العربي العصري: %s", dst.name)
                    return dst
            except Exception:
                try:
                    dst.unlink(missing_ok=True)
                except Exception:
                    pass

        # 3) بدائل النظام المضمونة على Ubuntu/Debian (Render)
        sys_candidates = [
            "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        for p in sys_candidates:
            fp = Path(p)
            if fp.exists():
                self.font_path = fp
                logger.info("استخدام خط النظام العربي: %s", fp)
                return fp
        return None

    def get_font(self, size: int) -> ImageFont.FreeTypeFont:
        size = max(12, int(size))
        if size in self._font_cache:
            return self._font_cache[size]
        fp = self.ensure_font()
        if fp:
            fnt = ImageFont.truetype(str(fp), size)
            # إذا كان الخط variable font، نختار وزن Bold (700) ونصفّر الميلان تلقائياً
            try:
                axes = fnt.get_variation_axes()
                if axes:
                    vals = []
                    for a in axes:
                        aname = a.get("name", "")
                        if isinstance(aname, bytes):
                            aname = aname.decode("utf-8", errors="ignore")
                        alow = aname.lower()
                        if "weight" in alow or "wght" in alow:
                            vals.append(min(a.get("maximum", 700), max(a.get("minimum", 400), 700)))
                        elif "slant" in alow or "slnt" in alow:
                            vals.append(0)
                        else:
                            vals.append(a.get("default", 0))
                    fnt.set_variation_by_axes(vals)
            except Exception:
                pass
            self._font_cache[size] = fnt
            return fnt
        return ImageFont.load_default()  # type: ignore

    def _shape_text(self, text: str) -> str:
        clean = strip_emojis(text or "")
        if not clean:
            return ""
        if self.use_native_raqm:
            return clean
        if HAS_ARABIC_RESHAPER:
            try:
                return get_display(arabic_reshaper.reshape(clean))
            except Exception:
                return clean
        return clean

    def _draw_ar_text(
        self,
        draw: ImageDraw.ImageDraw,
        xy: Tuple[float, float],
        text: str,
        font: ImageFont.FreeTypeFont,
        fill: Tuple[int, ...],
        anchor: str = "mm",
        stroke_width: int = 0,
        stroke_fill: Tuple[int, ...] = (0, 0, 0),
    ) -> None:
        shaped = self._shape_text(text)
        if not shaped:
            return
        kwargs: Dict[str, Any] = {
            "fill": fill,
            "font": font,
            "anchor": anchor,
            "stroke_width": stroke_width,
            "stroke_fill": stroke_fill,
        }
        if self.use_native_raqm:
            kwargs["direction"] = "rtl"
            kwargs["language"] = "ar"
        try:
            draw.text(xy, shaped, **kwargs)
        except Exception:
            kwargs.pop("direction", None)
            kwargs.pop("language", None)
            draw.text(xy, shaped, **kwargs)

    def _measure_ar_width(self, draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> float:
        shaped = self._shape_text(text)
        if not shaped:
            return 0.0
        try:
            kwargs: Dict[str, Any] = {"font": font}
            if self.use_native_raqm:
                kwargs["direction"] = "rtl"
                kwargs["language"] = "ar"
            bbox = draw.textbbox((0, 0), shaped, **kwargs)
            return float(bbox[2] - bbox[0])
        except Exception:
            return float(len(text) * (getattr(font, "size", 24) * 0.55))

    def _wrap_ar_text(self, draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: float) -> List[str]:
        words = strip_emojis(text).split()
        if not words:
            return []
        lines: List[str] = []
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip()
            if not cur or self._measure_ar_width(draw, cand, font) <= max_width:
                cur = cand
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def _prepare_logo(self, logo_path: Optional[str], store_name: str, theme: Dict[str, Tuple[int, int, int]]) -> Image.Image:
        """يجهز صورة اللوغو الشفافة أو يصنع شعار مونوغرام أنيق باسم المتجر إذا لم يُرفع لوغو بعد."""
        if logo_path and Path(logo_path).exists():
            try:
                im = Image.open(logo_path).convert("RGBA")
                im = ImageOps.contain(im, (300, 300), Image.Resampling.LANCZOS)
                return im
            except Exception as e:
                logger.warning("تعذر قراءة ملف اللوغو %s: %s", logo_path, e)

        # توليد شعار احترافي مؤقت باسم المتجر
        size = 240
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        accent = theme["accent"]
        card = theme["card"]
        d.ellipse((10, 10, size - 10, size - 10), fill=card + (245,), outline=accent + (255,), width=10)
        d.ellipse((28, 28, size - 28, size - 28), outline=accent + (130,), width=3)
        short = (store_name or "متجر").strip()
        if len(short) > 10:
            short = short.split()[0][:10]
        fnt = self.get_font(44 if len(short) <= 5 else 34)
        self._draw_ar_text(d, (size / 2, size / 2), short, fnt, accent + (255,), anchor="mm")
        return img

    def _make_base_gradient(self, w: int, h: int, theme: Dict[str, Tuple[int, int, int]]) -> Image.Image:
        top = theme["bg_top"]
        mid = theme["bg_mid"]
        bot = theme["bg_bot"]
        grad = Image.new("RGB", (1, h))
        px = grad.load()
        half = max(1, h // 2)
        for y in range(h):
            if y < half:
                t = y / float(half)
                c = tuple(int(top[i] + (mid[i] - top[i]) * t) for i in range(3))
            else:
                t = (y - half) / float(max(1, h - half))
                c = tuple(int(mid[i] + (bot[i] - mid[i]) * t) for i in range(3))
            px[0, y] = c
        return grad.resize((w, h), Image.Resampling.BILINEAR)

    def _prepare_product_card(
        self,
        product_path: Path,
        card_w: int,
        card_h: int,
        theme: Dict[str, Tuple[int, int, int]],
    ) -> Image.Image:
        """يبني صورة أساس نظيفة للمنتج داخل إطار استوديو راقٍ بظل ناعم."""
        im = ImageOps.exif_transpose(Image.open(product_path)).convert("RGB")
        # احتواء جميل داخل الإطار
        pad = 16
        inner_w = card_w - pad * 2
        inner_h = card_h - pad * 2
        # خلفية ضبابية ناعمة من نفس الصورة لتفادي الفراغات القاسية
        bg = ImageOps.fit(im, (inner_w, inner_h), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(18))
        fg = ImageOps.contain(im, (inner_w - 16, inner_h - 16), Image.Resampling.LANCZOS)
        # تظليل خفيف للخلفية الضبابية
        overlay = Image.new("RGBA", (inner_w, inner_h), (0, 0, 0, 55))
        bg = Image.alpha_composite(bg.convert("RGBA"), overlay)
        fx = (inner_w - fg.width) // 2
        fy = (inner_h - fg.height) // 2
        bg.paste(fg, (fx, fy))

        # قناع حواف مدورة
        mask = Image.new("L", (inner_w, inner_h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, inner_w, inner_h), radius=34, fill=255)

        card = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((4, 4, card_w - 4, card_h - 4), radius=42, fill=theme["card"] + (235,), outline=theme["accent"] + (235,), width=5)
        card.paste(bg, (pad, pad), mask)
        return card

    def _draw_logo_badge(self, frame: Image.Image, logo: Image.Image, size: int, pos: Tuple[int, int], theme: Dict[str, Tuple[int, int, int]]) -> None:
        """يرسم شعار المتجر داخل شارة دائرية/أنيقة واضحة على أي خلفية."""
        badge = Image.new("RGBA", (size + 18, size + 18), (0, 0, 0, 0))
        bd = ImageDraw.Draw(badge)
        bd.ellipse((2, 2, size + 15, size + 15), fill=(255, 255, 255, 240), outline=theme["accent"] + (255,), width=4)
        lg = ImageOps.contain(logo, (int(size * 0.80), int(size * 0.80)), Image.Resampling.LANCZOS)
        badge.alpha_composite(lg, ((badge.width - lg.width) // 2, (badge.height - lg.height) // 2))
        frame.alpha_composite(badge, pos)

    def _draw_avatar(
        self,
        frame: Image.Image,
        *,
        style: str,
        cx: int,
        base_y: int,
        scale: float,
        mouth_open: float,
        t: float,
        logo: Image.Image,
        theme: Dict[str, Tuple[int, int, int]],
    ) -> None:
        """
        يرسم أفتار متحرك أنيق (روبوت سعودي بالشماغ | شاب سعودي | سيدة سعودية)
        ولابس شعار المتجر بشكل بارز على الصدر + حركة تنفس + رمش عين + تحريك الفم مع الصوت!
        """
        if style == "hidden":
            return

        bob = int(math.sin(t * 3.1) * 5 * scale)
        blink = (t % 3.6) > 3.45
        aw = int(280 * scale)
        ah = int(340 * scale)
        canvas = Image.new("RGBA", (aw, ah), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)
        mx = aw // 2
        accent = theme["accent"]
        accent2 = theme["accent2"]

        def sc(v: float) -> int:
            return int(round(v * scale))

        # هالة طاقة خلف الأفتار تتفاعل مع الصوت
        glow_r = sc(108 + mouth_open * 16)
        glow_y = sc(142)
        d.ellipse((mx - glow_r, glow_y - glow_r, mx + glow_r, glow_y + glow_r), outline=accent + (int(80 + mouth_open * 110),), width=max(2, sc(3)))

        if style == "saudi_robot":
            # --- الروبوت السعودي العصري بالشماغ والعقال واللوغو على الصدر ---
            # الكتفين والجسم (أبيض معدني أنيق)
            d.rounded_rectangle((sc(42), sc(200), sc(238), sc(338)), radius=sc(48), fill=(244, 247, 252, 255), outline=accent + (255,), width=sc(4))
            # ياقة/شريط ذهبي
            d.rounded_rectangle((sc(88), sc(196), sc(192), sc(224)), radius=sc(12), fill=accent + (255,))
            # الشعار (اللوغو) على صدر الروبوت — واضح وبارز!
            chest_sz = sc(66)
            chest_box = Image.new("RGBA", (chest_sz, chest_sz), (0, 0, 0, 0))
            cd = ImageDraw.Draw(chest_box)
            cd.ellipse((1, 1, chest_sz - 2, chest_sz - 2), fill=(255, 255, 255, 255), outline=accent + (255,), width=max(2, sc(3)))
            lg = ImageOps.contain(logo, (int(chest_sz * 0.78), int(chest_sz * 0.78)), Image.Resampling.LANCZOS)
            chest_box.alpha_composite(lg, ((chest_sz - lg.width) // 2, (chest_sz - lg.height) // 2))
            canvas.alpha_composite(chest_box, (mx - chest_sz // 2, sc(240)))

            # أطراف الشماغ المنسدلة
            d.polygon([(sc(64), sc(98)), (sc(44), sc(232)), (sc(86), sc(215)), (sc(92), sc(115))], fill=(250, 248, 246, 255))
            d.polygon([(sc(216), sc(98)), (sc(236), sc(232)), (sc(194), sc(215)), (sc(188), sc(115))], fill=(250, 248, 246, 255))
            # نقش أحمر سعودي على الشماغ
            for k in range(6):
                ry = sc(120 + k * 17)
                d.line([(sc(52), ry), (sc(84), ry - sc(4))], fill=(186, 38, 46, 220), width=max(2, sc(4)))
                d.line([(sc(196), ry - sc(4)), (sc(228), ry)], fill=(186, 38, 46, 220), width=max(2, sc(4)))

            # الرأس (أبيض تقني)
            d.rounded_rectangle((sc(70), sc(74), sc(210), sc(196)), radius=sc(42), fill=(246, 248, 252, 255), outline=accent + (255,), width=sc(4))
            # شاشة الوجه الداكنة
            d.rounded_rectangle((sc(84), sc(96), sc(196), sc(180)), radius=sc(26), fill=(15, 25, 34, 255))

            # شماغ فوق الرأس + عقال أسود
            d.chord((sc(58), sc(26), sc(222), sc(142)), start=180, end=360, fill=(252, 250, 248, 255))
            for ox in range(sc(76), sc(208), sc(18)):
                d.line([(ox, sc(48)), (ox + sc(8), sc(84))], fill=(186, 38, 46, 230), width=max(2, sc(4)))
            # العقال الأسود المزدوج
            d.rounded_rectangle((sc(70), sc(56), sc(210), sc(74)), radius=sc(9), fill=(18, 18, 20, 255), outline=(65, 65, 70, 255), width=max(1, sc(2)))
            d.line([(sc(78), sc(65)), (sc(202), sc(65))], fill=(45, 45, 50, 255), width=max(1, sc(2)))

            # العيون LED المضيئة
            ey = sc(126)
            if blink:
                d.line([(sc(104), ey), (sc(126), ey)], fill=accent2 + (255,), width=max(3, sc(5)))
                d.line([(sc(154), ey), (sc(176), ey)], fill=accent2 + (255,), width=max(3, sc(5)))
            else:
                d.rounded_rectangle((sc(102), ey - sc(10), sc(128), ey + sc(10)), radius=sc(8), fill=accent2 + (255,))
                d.rounded_rectangle((sc(152), ey - sc(10), sc(178), ey + sc(10)), radius=sc(8), fill=accent2 + (255,))
                d.ellipse((sc(108), ey - sc(6), sc(116), ey + sc(2)), fill=(255, 255, 255, 220))
                d.ellipse((sc(158), ey - sc(6), sc(166), ey + sc(2)), fill=(255, 255, 255, 220))

            # فم LED صوتي متفاعل مع الصوت
            bar_count = 5
            bar_w = sc(8)
            gap = sc(5)
            total_bw = bar_count * bar_w + (bar_count - 1) * gap
            bx0 = mx - total_bw // 2
            by = sc(159)
            for bi in range(bar_count):
                shape_factor = 1.0 - abs(bi - 2) * 0.22
                bh = sc(4 + mouth_open * 18 * shape_factor + abs(math.sin(t * 14 + bi)) * mouth_open * 6)
                d.rounded_rectangle((bx0 + bi * (bar_w + gap), by - bh // 2, bx0 + bi * (bar_w + gap) + bar_w, by + bh // 2), radius=sc(4), fill=accent + (255,))

            # سماعات جانبية مضيئة
            d.rounded_rectangle((sc(56), sc(114), sc(72), sc(156)), radius=sc(7), fill=accent + (255,))
            d.rounded_rectangle((sc(208), sc(114), sc(224), sc(156)), radius=sc(7), fill=accent + (255,))

        elif style == "saudi_man":
            # --- شاب سعودي بالثوب الأبيض والشماغ والعقال واللوغو على صدره ---
            skin = (212, 164, 126, 255)
            # الثوب
            d.rounded_rectangle((sc(42), sc(196), sc(238), sc(338)), radius=sc(50), fill=(250, 250, 248, 255), outline=(215, 218, 216, 255), width=sc(3))
            # خط الثوب وأزرار
            d.line([(mx, sc(200)), (mx, sc(290))], fill=(215, 218, 216, 255), width=max(2, sc(3)))
            # لوغو المتجر كشارة رسمية على الصدر
            chest_sz = sc(60)
            chest_box = Image.new("RGBA", (chest_sz, chest_sz), (0, 0, 0, 0))
            cd = ImageDraw.Draw(chest_box)
            cd.ellipse((1, 1, chest_sz - 2, chest_sz - 2), fill=(255, 255, 255, 255), outline=accent + (255,), width=max(2, sc(3)))
            lg = ImageOps.contain(logo, (int(chest_sz * 0.78), int(chest_sz * 0.78)), Image.Resampling.LANCZOS)
            chest_box.alpha_composite(lg, ((chest_sz - lg.width) // 2, (chest_sz - lg.height) // 2))
            canvas.alpha_composite(chest_box, (sc(150), sc(238)))

            # الشماغ المنسدل على الجانبين
            d.polygon([(sc(64), sc(92)), (sc(40), sc(242)), (sc(88), sc(222)), (sc(92), sc(115))], fill=(250, 248, 246, 255))
            d.polygon([(sc(216), sc(92)), (sc(240), sc(242)), (sc(192), sc(222)), (sc(188), sc(115))], fill=(250, 248, 246, 255))
            for k in range(6):
                ry = sc(116 + k * 18)
                d.line([(sc(49), ry), (sc(84), ry - sc(3))], fill=(185, 36, 44, 225), width=max(2, sc(4)))
                d.line([(sc(196), ry - sc(3)), (sc(231), ry)], fill=(185, 36, 44, 225), width=max(2, sc(4)))

            # الرقبة والوجه
            d.rectangle((sc(122), sc(172), sc(158), sc(206)), fill=(196, 148, 112, 255))
            d.ellipse((sc(84), sc(74), sc(196), sc(188)), fill=skin)
            # اللحية الأنيقة
            d.chord((sc(86), sc(126), sc(194), sc(190)), start=0, end=180, fill=(42, 34, 30, 235))
            d.chord((sc(98), sc(136), sc(182), sc(174)), start=0, end=180, fill=skin)
            # الشماغ أعلى الرأس + العقال
            d.chord((sc(62), sc(26), sc(218), sc(138)), start=180, end=360, fill=(252, 250, 248, 255))
            for ox in range(sc(78), sc(205), sc(18)):
                d.line([(ox, sc(46)), (ox + sc(7), sc(84))], fill=(185, 36, 44, 225), width=max(2, sc(4)))
            d.rounded_rectangle((sc(72), sc(56), sc(208), sc(74)), radius=sc(9), fill=(18, 18, 20, 255))

            # العيون والحواجب
            ey = sc(122)
            d.line([(sc(104), ey - sc(16)), (sc(126), ey - sc(18))], fill=(40, 32, 28, 255), width=max(2, sc(4)))
            d.line([(sc(154), ey - sc(18)), (sc(176), ey - sc(16))], fill=(40, 32, 28, 255), width=max(2, sc(4)))
            if blink:
                d.line([(sc(106), ey), (sc(126), ey)], fill=(38, 30, 26, 255), width=max(2, sc(4)))
                d.line([(sc(154), ey), (sc(174), ey)], fill=(38, 30, 26, 255), width=max(2, sc(4)))
            else:
                d.ellipse((sc(108), ey - sc(7), sc(124), ey + sc(7)), fill=(32, 26, 24, 255))
                d.ellipse((sc(156), ey - sc(7), sc(172), ey + sc(7)), fill=(32, 26, 24, 255))
                d.ellipse((sc(111), ey - sc(4), sc(116), ey + sc(1)), fill=(255, 255, 255, 230))
                d.ellipse((sc(159), ey - sc(4), sc(164), ey + sc(1)), fill=(255, 255, 255, 230))
            # الفم المتحرك
            mh = sc(4 + mouth_open * 13)
            mw = sc(18 + mouth_open * 6)
            d.ellipse((mx - mw, sc(154) - mh // 2, mx + mw, sc(154) + mh // 2), fill=(120, 42, 42, 255))

        else:
            # --- أفتار سعودية محتشمة وأنيقة بعباءة وحجاب وتطريز ذهبي ولوغو المتجر ---
            skin = (224, 180, 146, 255)
            # العباءة
            d.rounded_rectangle((sc(42), sc(198), sc(238), sc(338)), radius=sc(52), fill=(26, 28, 36, 255), outline=accent + (235,), width=sc(3))
            # الحجاب الأنيق
            d.ellipse((sc(66), sc(42), sc(214), sc(232)), fill=(34, 36, 48, 255), outline=accent + (180,), width=sc(2))
            # الوجه
            d.ellipse((sc(90), sc(80), sc(190), sc(182)), fill=skin)
            # تطريز ذهبي بسيط على الحجاب
            d.arc((sc(72), sc(50), sc(208), sc(182)), start=195, end=345, fill=accent + (220,), width=max(2, sc(3)))
            # العيون
            ey = sc(126)
            if blink:
                d.line([(sc(108), ey), (sc(126), ey)], fill=(38, 28, 24, 255), width=max(2, sc(4)))
                d.line([(sc(154), ey), (sc(172), ey)], fill=(38, 28, 24, 255), width=max(2, sc(4)))
            else:
                d.ellipse((sc(110), ey - sc(7), sc(125), ey + sc(7)), fill=(32, 24, 22, 255))
                d.ellipse((sc(155), ey - sc(7), sc(170), ey + sc(7)), fill=(32, 24, 22, 255))
                d.ellipse((sc(113), ey - sc(4), sc(118), ey), fill=(255, 255, 255, 230))
                d.ellipse((sc(158), ey - sc(4), sc(163), ey), fill=(255, 255, 255, 230))
            # الفم المتحرك
            mh = sc(4 + mouth_open * 11)
            mw = sc(15 + mouth_open * 5)
            d.ellipse((mx - mw, sc(156) - mh // 2, mx + mw, sc(156) + mh // 2), fill=(178, 76, 86, 255))
            # شعار المتجر كدبوس ذهبي أنيق على الصدر
            chest_sz = sc(58)
            chest_box = Image.new("RGBA", (chest_sz, chest_sz), (0, 0, 0, 0))
            cd = ImageDraw.Draw(chest_box)
            cd.ellipse((1, 1, chest_sz - 2, chest_sz - 2), fill=(255, 255, 255, 255), outline=accent + (255,), width=max(2, sc(3)))
            lg = ImageOps.contain(logo, (int(chest_sz * 0.78), int(chest_sz * 0.78)), Image.Resampling.LANCZOS)
            chest_box.alpha_composite(lg, ((chest_sz - lg.width) // 2, (chest_sz - lg.height) // 2))
            canvas.alpha_composite(chest_box, (mx - chest_sz // 2, sc(248)))

        pos_x = cx - aw // 2
        pos_y = base_y - ah + bob
        frame.alpha_composite(canvas, (pos_x, pos_y))

    async def render_video(
        self,
        *,
        spec: Dict[str, Any],
        store_name: str,
        logo_path: Optional[str],
        product_image_path: Optional[Path],
        output_mp4: Path,
    ) -> Dict[str, Any]:
        """يجمع الصوت السعودي + الموسيقى + الفيديو العمودي 9:16 + الترجمة + الأفتار + اللوغو."""
        w = self.cfg.VIDEO_WIDTH
        h = self.cfg.VIDEO_HEIGHT
        fps = self.cfg.VIDEO_FPS
        theme = THEMES.get(spec.get("theme", "saudi_green"), THEMES["saudi_green"])

        work_dir = Path(tempfile.mkdtemp(prefix="alharis_render_"))
        voice_wav = work_dir / "voice.wav"
        music_wav = work_dir / "music.wav"
        mixed_wav = work_dir / "mixed.wav"

        try:
            # 1) توليد الصوت السعودي
            duration, subtitles, tts_provider = await self.audio.synthesize_voice(
                spec.get("script", DEFAULT_SPEC["script"]),
                voice_wav,
                gender=str(spec.get("voice_gender", "male")),
                rate=str(spec.get("voice_rate", "+4%")),
            )
            duration = max(4.5, min(35.0, duration + 0.6))
            total_frames = int(math.ceil(duration * fps))

            # 2) توليد الموسيقى الخلفية ودمجها
            music_style = str(spec.get("music_style", "oud_inspired"))
            music_vol = float(spec.get("music_volume", 0.16))
            has_music = False
            if music_style != "none" and music_vol > 0.01:
                has_music = self.audio.synthesize_music(music_style, duration + 0.5, music_wav)
            self.audio.mix_voice_and_music(voice_wav, music_wav if has_music else None, mixed_wav, music_vol)

            # 3) استخراج حركة الصوت لتزامن فم الأفتار (Lip-sync)
            env = self.audio.extract_amplitude_envelope(voice_wav, fps, total_frames)

            # 4) تجهيز الأصول الثابتة خارج الحلقة لسرعة فائقة
            base_bg = self._make_base_gradient(w, h, theme)
            logo_img = self._prepare_logo(logo_path, store_name, theme)

            prod_scale_map = {"small": 0.78, "medium": 0.90, "large": 0.98}
            p_mult = prod_scale_map.get(str(spec.get("product_scale", "medium")), 0.90)
            card_w = int(w * 0.80 * p_mult)
            card_h = int(h * 0.34 * p_mult)
            product_card: Optional[Image.Image] = None
            if product_image_path and product_image_path.exists():
                try:
                    product_card = self._prepare_product_card(product_image_path, card_w, card_h, theme)
                except Exception as e:
                    logger.warning("تعذر تجهيز بطاقة المنتج: %s", e)

            logo_sz_map = {"small": int(w * 0.10), "medium": int(w * 0.135), "large": int(w * 0.175)}
            logo_sz = logo_sz_map.get(str(spec.get("logo_scale", "medium")), int(w * 0.135))

            avatar_scale_map = {"small": 0.82, "medium": 1.0, "large": 1.18}
            av_scale = avatar_scale_map.get(str(spec.get("avatar_scale", "medium")), 1.0) * (w / 720.0)

            sub_size_map = {"small": int(w * 0.041), "medium": int(w * 0.049), "large": int(w * 0.058)}
            sub_font = self.get_font(sub_size_map.get(str(spec.get("subtitle_size", "medium")), 35))
            headline_font = self.get_font(int(w * 0.056))
            badge_font = self.get_font(int(w * 0.036))
            price_font = self.get_font(int(w * 0.046))
            brand_font = self.get_font(int(w * 0.034))
            cta_font = self.get_font(int(w * 0.035))

            # نقاط جزيئات ضوئية ناعمة متحركة
            sparkles = [(i * 97 % w, (i * 193) % h, 2 + (i % 4), 18 + (i % 24)) for i in range(18)]

            # 5) تشغيل FFmpeg لاستقبال الفريمات مباشرة (ذاكرة منخفضة جداً!)
            ffmpeg_exe = find_ffmpeg_exe()
            output_mp4.parent.mkdir(parents=True, exist_ok=True)
            cmd = [
                ffmpeg_exe, "-y",
                "-f", "rawvideo",
                "-vcodec", "rawvideo",
                "-pix_fmt", "rgb24",
                "-s", f"{w}x{h}",
                "-r", str(fps),
                "-i", "pipe:0",
                "-i", str(mixed_wav),
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "24",
                "-pix_fmt", "yuv420p",
                "-threads", "2",
                "-c:a", "aac",
                "-b:a", "128k",
                "-movflags", "+faststart",
                "-shortest",
                str(output_mp4),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            assert proc.stdin is not None

            # تحديد موضع اللوغو الجانبي (واضح بدون تداخل مع الترجمة)
            margin = int(w * 0.045)
            logo_pos_key = str(spec.get("logo_position", "top_right"))
            logo_coords = {
                "top_right": (w - logo_sz - margin - 18, margin + 12),
                "top_left": (margin, margin + 12),
                "bottom_right": (w - logo_sz - margin - 18, h - logo_sz - margin - 18),
                "bottom_left": (margin, h - logo_sz - margin - 18),
                "top_center": ((w - logo_sz - 18) // 2, margin + 12),
            }

            avatar_side = str(spec.get("avatar_side", "right"))
            avatar_cx = {
                "right": int(w * 0.72),
                "left": int(w * 0.28),
                "center": int(w * 0.50),
            }.get(avatar_side, int(w * 0.72))

            sub_pos_key = str(spec.get("subtitle_position", "bottom"))
            headline = str(spec.get("headline") or "").strip()
            badge_txt = str(spec.get("badge") or "").strip()
            price_txt = str(spec.get("price") or "").strip()
            cta_txt = str(spec.get("cta") or "").strip()

            sub_idx = 0
            for fi in range(total_frames):
                t = fi / float(fps)
                progress = fi / float(max(1, total_frames - 1))
                mouth = env[fi] if fi < len(env) else 0.0

                frame = base_bg.convert("RGBA")

                # طبقة إضاءة شفافة حقيقية (alpha_composite لضمان شفافية ناعمة في كل إصدارات Pillow)
                fx_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                fd = ImageDraw.Draw(fx_layer)
                ox1 = int(math.sin(t * 0.7) * w * 0.09)
                oy1 = int(math.cos(t * 0.5) * h * 0.035)
                fd.ellipse((w // 2 - 270 + ox1, -150 + oy1, w // 2 + 270 + ox1, 390 + oy1), fill=theme["accent"] + (34,))
                fd.ellipse((-190 - ox1, h - 520 - oy1, 350 - ox1, h + 110 - oy1), fill=theme["accent2"] + (28,))
                # حلقة ديكورية رفيعة
                fd.ellipse((w // 2 - 330 - ox1 // 2, int(h * 0.19), w // 2 + 330 - ox1 // 2, int(h * 0.19) + 660), outline=theme["accent"] + (28,), width=2)
                # جزيئات ضوء متحركة
                for sx, sy, sr_px, spd in sparkles:
                    py = int((sy - t * spd) % h)
                    alpha = int(55 + 48 * math.sin(t * 2.5 + sx))
                    fd.ellipse((sx - sr_px, py - sr_px, sx + sr_px, py + sr_px), fill=theme["accent2"] + (alpha,))
                frame = Image.alpha_composite(frame, fx_layer)

                d = ImageDraw.Draw(frame)

                # شريط إطاري ذهبي/مميز رفيع في الأعلى
                d.rectangle((0, 0, w, 10), fill=theme["accent"] + (255,))
                # شريط التقدم أسفل الفيديو
                d.rectangle((0, h - 10, int(w * progress), h), fill=theme["accent"] + (255,))

                # اسم المتجر في الشريط العلوي مع ظل خفيف أنيق
                brand_y = int(h * 0.068)
                self._draw_ar_text(d, (w // 2, brand_y + 2), store_name, brand_font, (0, 0, 0, 120), anchor="mm")
                self._draw_ar_text(d, (w // 2, brand_y), store_name, brand_font, theme["accent"] + (255,), anchor="mm")

                # شارة العرض/الجديد + العنوان الرئيسي
                y_cursor = int(h * 0.130)
                if badge_txt:
                    bw = self._measure_ar_width(d, badge_txt, badge_font) + 52
                    bx0 = (w - bw) / 2
                    d.rounded_rectangle((bx0, y_cursor - 25, bx0 + bw, y_cursor + 25), radius=25, fill=theme["accent"] + (255,))
                    self._draw_ar_text(d, (w // 2, y_cursor), badge_txt, badge_font, (16, 16, 18, 255), anchor="mm")
                    y_cursor += 62

                if headline:
                    hl_lines = self._wrap_ar_text(d, headline, headline_font, w * 0.84)[:2]
                    for ln in hl_lines:
                        self._draw_ar_text(d, (w // 2, y_cursor + 3), ln, headline_font, (0, 0, 0, 140), anchor="mm")
                        self._draw_ar_text(d, (w // 2, y_cursor), ln, headline_font, theme["text"] + (255,), anchor="mm")
                        y_cursor += int(headline_font.size * 1.40)

                # بطاقة المنتج (مع Ken Burns Zoom ناعم) أو بطاقة فكرة الترند
                card_top = max(y_cursor + 12, int(h * 0.240))
                if product_card is not None:
                    zoom = 1.0 + 0.045 * math.sin(progress * math.pi)
                    zw = int(product_card.width * zoom)
                    zh = int(product_card.height * zoom)
                    pc_zoomed = product_card.resize((zw, zh), Image.Resampling.BILINEAR)
                    px_card = (w - zw) // 2
                    py_card = card_top + (product_card.height - zh) // 2
                    frame.alpha_composite(pc_zoomed, (px_card, py_card))
                    after_card_y = card_top + product_card.height
                else:
                    # بطاقة نص إبداعية لفيديوهات الترند والأفكار
                    cw, ch = int(w * 0.84), int(h * 0.26)
                    cx0 = (w - cw) // 2
                    card_ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    cd_ov = ImageDraw.Draw(card_ov)
                    cd_ov.rounded_rectangle((cx0, card_top, cx0 + cw, card_top + ch), radius=36, fill=theme["card"] + (225,), outline=theme["accent"] + (220,), width=4)
                    frame = Image.alpha_composite(frame, card_ov)
                    d = ImageDraw.Draw(frame)
                    inner_txt = str(spec.get("caption") or spec.get("script") or "").splitlines()[0][:95]
                    ilines = self._wrap_ar_text(d, inner_txt, badge_font, cw - 60)[:3]
                    iy = card_top + ch // 2 - (len(ilines) - 1) * 26
                    for ln in ilines:
                        self._draw_ar_text(d, (w // 2, iy), ln, badge_font, theme["muted"] + (255,), anchor="mm")
                        iy += 50
                    after_card_y = card_top + ch

                d = ImageDraw.Draw(frame)

                # شارة السعر (إن وجدت)
                if price_txt:
                    pw = self._measure_ar_width(d, price_txt, price_font) + 56
                    px0 = int(w * 0.08) if avatar_side == "right" else int(w * 0.92 - pw)
                    py_mid = min(int(h * 0.65), after_card_y + 22)
                    d.rounded_rectangle((px0, py_mid - 30, px0 + pw, py_mid + 30), radius=30, fill=theme["accent2"] + (255,), outline=(255, 255, 255, 235), width=3)
                    self._draw_ar_text(d, (px0 + pw / 2, py_mid), price_txt, price_font, (12, 22, 18, 255), anchor="mm")

                # الأفتار السعودي / الروبوت لابس لوغو المتجر على صدره
                has_bottom_logo_now = logo_pos_key in ("bottom_left", "bottom_right")
                av_base_y = int(h * 0.755) if (has_bottom_logo_now and sub_pos_key == "bottom" and logo_sz >= int(w * 0.15)) else int(h * 0.815)
                self._draw_avatar(
                    frame,
                    style=str(spec.get("avatar_style", "saudi_robot")),
                    cx=avatar_cx,
                    base_y=av_base_y,
                    scale=av_scale,
                    mouth_open=mouth,
                    t=t,
                    logo=logo_img,
                    theme=theme,
                )

                # عبارة الطلب CTA
                d = ImageDraw.Draw(frame)
                if cta_txt and sub_pos_key != "bottom":
                    cw_cta = self._measure_ar_width(d, cta_txt, cta_font) + 50
                    d.rounded_rectangle(((w - cw_cta) / 2, int(h * 0.90) - 24, (w + cw_cta) / 2, int(h * 0.90) + 24), radius=24, fill=theme["accent"] + (255,))
                    self._draw_ar_text(d, (w // 2, int(h * 0.90)), cta_txt, cta_font, (16, 16, 18, 255), anchor="mm")
                elif cta_txt and progress > 0.68:
                    cw_cta = self._measure_ar_width(d, cta_txt, cta_font) + 50
                    cta_y = int(h * 0.95)
                    d.rounded_rectangle(((w - cw_cta) / 2, cta_y - 22, (w + cw_cta) / 2, cta_y + 22), radius=22, fill=theme["accent"] + (255,))
                    self._draw_ar_text(d, (w // 2, cta_y), cta_txt, cta_font, (16, 16, 18, 255), anchor="mm")

                # الترجمة العربية المتزامنة (Subtitles RTL) على طبقة شفافة أنيقة
                while sub_idx < len(subtitles) and t > subtitles[sub_idx][1] + 0.12:
                    sub_idx += 1
                active_sub = ""
                if sub_idx < len(subtitles) and t >= subtitles[sub_idx][0] - 0.15:
                    active_sub = subtitles[sub_idx][2]
                if active_sub:
                    # رفع الترجمة قليلاً إن كان هناك لوغو كبير في زاوية سفلية لمنع أي تداخل
                    has_bottom_logo = logo_pos_key in ("bottom_left", "bottom_right")
                    default_sub_y = int(h * 0.80) if (has_bottom_logo and logo_sz >= int(w * 0.15)) else int(h * 0.865)
                    sub_y = {"top": int(h * 0.21), "middle": int(h * 0.56), "bottom": default_sub_y}.get(sub_pos_key, default_sub_y)
                    max_sub_w = w * 0.72 if (has_bottom_logo and sub_pos_key == "bottom" and logo_sz >= int(w * 0.15)) else w * 0.82
                    slines = self._wrap_ar_text(d, active_sub, sub_font, max_sub_w)[:2]
                    line_h = int(sub_font.size * 1.40)
                    box_h = len(slines) * line_h + 30
                    max_lw = max(self._measure_ar_width(d, ln, sub_font) for ln in slines)
                    box_w = min(w * 0.90, max_lw + 56)
                    # إزاحة بسيطة ناحية الجهة الفارغة لو اللوغو أسفل اليمين أو الشمال
                    sub_cx = w // 2
                    if has_bottom_logo and sub_pos_key == "bottom" and logo_sz >= int(w * 0.15):
                        sub_cx = int(w * 0.57) if logo_pos_key == "bottom_left" else int(w * 0.43)
                    sub_ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    sd_ov = ImageDraw.Draw(sub_ov)
                    sd_ov.rounded_rectangle(
                        (sub_cx - box_w / 2, sub_y - box_h / 2, sub_cx + box_w / 2, sub_y + box_h / 2),
                        radius=26,
                        fill=theme["sub_bg"] + (228,),
                        outline=theme["accent"] + (245,),
                        width=3,
                    )
                    frame = Image.alpha_composite(frame, sub_ov)
                    d = ImageDraw.Draw(frame)
                    sy_cur = sub_y - (len(slines) - 1) * line_h / 2
                    for ln in slines:
                        self._draw_ar_text(d, (sub_cx, sy_cur), ln, sub_font, (255, 255, 255, 255), anchor="mm")
                        sy_cur += line_h

                # اللوغو الجانبي المتحكم بموقعه وحجمه (قانون التعديل!)
                if logo_pos_key in logo_coords:
                    self._draw_logo_badge(frame, logo_img, logo_sz, logo_coords[logo_pos_key], theme)

                proc.stdin.write(frame.convert("RGB").tobytes())

            proc.stdin.close()
            stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
            rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"فشل ترميز الفيديو FFmpeg (code {rc}): {stderr_out[-400:]}")

            return {
                "path": str(output_mp4),
                "duration": round(duration, 1),
                "width": w,
                "height": h,
                "fps": fps,
                "tts_provider": tts_provider,
                "has_music": has_music,
                "size_kb": round(output_mp4.stat().st_size / 1024, 1),
                "raqm": self.use_native_raqm,
            }
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)


# ==============================================================================
# 10. سيرفر HTTP خفيف لـ Render (Health Check + استضافة مؤقتة آمنة للريلز)
# ==============================================================================

class MediaTokenRegistry:
    """يدير روابط مؤقتة آمنة لملفات الفيديو كي يسحبها Instagram Graph API."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: Dict[str, Tuple[Path, float]] = {}

    def register(self, file_path: Path, ttl_sec: int = 900) -> str:
        token = f"{secrets.token_urlsafe(18)}.mp4"
        with self._lock:
            self._purge_locked()
            self._entries[token] = (file_path, time.time() + ttl_sec)
        return token

    def resolve(self, token: str) -> Optional[Path]:
        if not re.match(r"^[A-Za-z0-9_-]{12,64}\.mp4$", token or ""):
            return None
        with self._lock:
            self._purge_locked()
            entry = self._entries.get(token)
            if not entry:
                return None
            p, _ = entry
            return p if p.exists() else None

    def _purge_locked(self) -> None:
        now = time.time()
        dead = [k for k, (_, exp) in self._entries.items() if now > exp]
        for k in dead:
            self._entries.pop(k, None)


def start_health_server(cfg: Config, registry: MediaTokenRegistry) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return  # إبقاء السجلات نظيفة

        def do_GET(self) -> None:
            path = urllib.parse.urlparse(self.path).path
            if path in ("/", "/health", "/healthz"):
                payload = json.dumps(
                    {
                        "status": "ok",
                        "service": "Al-Haris الحارس",
                        "store": cfg.STORE_NAME,
                        "time": datetime.now(timezone.utc).isoformat(),
                    },
                    ensure_ascii=False,
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            if path.startswith("/media/"):
                token = path[len("/media/") :]
                fp = registry.resolve(token)
                if not fp:
                    self.send_response(404)
                    self.end_headers()
                    return
                size = fp.stat().st_size
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with fp.open("rb") as f:
                    shutil.copyfileobj(f, self.wfile)
                return

            self.send_response(404)
            self.end_headers()

    server = ThreadingHTTPServer(("0.0.0.0", cfg.PORT), Handler)
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    logger.info("سيرفر Health Check شغال على المنفذ %d", cfg.PORT)
    return server


# ==============================================================================
# 11. الناشر (قناة التليجرام + انستقرام ريلز عبر Meta Graph API)
# ==============================================================================

class Publisher:
    def __init__(self, cfg: Config, media_registry: MediaTokenRegistry):
        self.cfg = cfg
        self.media_registry = media_registry

    async def publish_telegram_channel(self, bot: Any, video_path: Path, full_caption: str) -> Tuple[bool, str]:
        if not self.cfg.CHANNEL_ID:
            return False, "قناة التليجرام ما مضافة بعد (أضف CHANNEL_ID في Render)."
        try:
            with video_path.open("rb") as vf:
                await bot.send_video(
                    chat_id=self.cfg.CHANNEL_ID,
                    video=vf,
                    caption=full_caption[:1024],
                    supports_streaming=True,
                )
            return True, f"تم النشر في قناة التليجرام ({self.cfg.CHANNEL_ID}) ✅"
        except Exception as e:
            return False, f"فشل النشر في قناة التليجرام: {e}"

    async def publish_instagram_reel(self, video_path: Path, full_caption: str) -> Tuple[bool, str]:
        if not self.cfg.IG_USER_ID or not self.cfg.IG_ACCESS_TOKEN:
            return False, "حساب انستقرام ما مربوط بعد (أضف IG_USER_ID و IG_ACCESS_TOKEN في Render)."
        if not self.cfg.PUBLIC_BASE_URL:
            return False, "رابط السيرفر العام ما مضاف (أضف PUBLIC_BASE_URL في Render عشان انستقرام يسحب الفيديو)."

        token = self.media_registry.register(video_path, ttl_sec=900)
        video_url = f"{self.cfg.PUBLIC_BASE_URL}/media/{token}"
        base = f"https://graph.facebook.com/{self.cfg.IG_API_VERSION}"

        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                # 1) إنشاء حاوية Reel
                r1 = await client.post(
                    f"{base}/{self.cfg.IG_USER_ID}/media",
                    data={
                        "media_type": "REELS",
                        "video_url": video_url,
                        "caption": full_caption[:2100],
                        "share_to_feed": "true",
                        "access_token": self.cfg.IG_ACCESS_TOKEN,
                    },
                )
                if r1.status_code != 200:
                    return False, f"خطأ إنشاء حاوية انستقرام: {r1.status_code} {r1.text[:220]}"
                container_id = r1.json().get("id")
                if not container_id:
                    return False, "لم يرجع انستقرام رقم حاوية (container_id)."

                # 2) انتظار معالجة الفيديو حتى FINISHED
                status_code = "IN_PROGRESS"
                for _ in range(18):
                    await asyncio.sleep(5)
                    r2 = await client.get(
                        f"{base}/{container_id}",
                        params={"fields": "status_code", "access_token": self.cfg.IG_ACCESS_TOKEN},
                    )
                    if r2.status_code == 200:
                        status_code = r2.json().get("status_code", "IN_PROGRESS")
                        if status_code == "FINISHED":
                            break
                        if status_code in ("ERROR", "EXPIRED"):
                            return False, f"فشلت معالجة الفيديو في انستقرام: {status_code}"

                if status_code != "FINISHED":
                    return False, f"تأخرت معالجة الفيديو في انستقرام (الحالة: {status_code})."

                # 3) النشر النهائي
                r3 = await client.post(
                    f"{base}/{self.cfg.IG_USER_ID}/media_publish",
                    data={"creation_id": container_id, "access_token": self.cfg.IG_ACCESS_TOKEN},
                )
                if r3.status_code != 200:
                    return False, f"خطأ نشر انستقرام: {r3.status_code} {r3.text[:220]}"
                return True, f"تم النشر في Instagram Reels ✅ (ID: {r3.json().get('id')})"
        except Exception as e:
            return False, f"فشل النشر في انستقرام: {e}"


# ==============================================================================
# 12. بوت التليجرام الرئيسي (الحارس)
# ==============================================================================

class AlHarisBot:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.memory = MemoryStore(cfg.db_path)
        self.brain = AIBrain(cfg, self.memory)
        self.audio = AudioEngine(cfg)
        self.studio = VideoStudio(cfg, self.audio)
        self.media_registry = MediaTokenRegistry()
        self.publisher = Publisher(cfg, self.media_registry)
        self._render_lock = asyncio.Lock()

    def get_store_name(self) -> str:
        return str(self.memory.get("store_name") or self.cfg.STORE_NAME or "متجرنا")

    def get_store_tagline(self) -> str:
        return str(self.memory.get("store_tagline") or self.cfg.STORE_TAGLINE or "جودة تليق فيك")

    async def get_logo_path(self) -> Optional[str]:
        saved = self.memory.get("logo_path")
        if saved and Path(str(saved)).exists():
            return str(saved)
        env_logo = self.cfg.STORE_LOGO_PATH
        if env_logo:
            if env_logo.startswith(("http://", "https://")):
                dst = self.cfg.assets_dir / "env_logo.png"
                try:
                    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                        r = await client.get(env_logo)
                    if r.status_code == 200 and len(r.content) > 200:
                        dst.write_bytes(r.content)
                        self.memory.set("logo_path", str(dst))
                        return str(dst)
                except Exception as e:
                    logger.warning("تعذر تحميل اللوغو من الرابط: %s", e)
            elif Path(env_logo).exists():
                return env_logo
        return None

    @staticmethod
    def preview_keyboard(draft_id: str) -> Any:
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup

        return InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("✅ انشر", callback_data=f"pub:{draft_id}"),
                    InlineKeyboardButton("✏️ عدل", callback_data=f"edit:{draft_id}"),
                    InlineKeyboardButton("❌ رفض", callback_data=f"rej:{draft_id}"),
                ]
            ]
        )

    @staticmethod
    def format_post_caption(spec: Dict[str, Any]) -> str:
        cap = str(spec.get("caption") or "").strip()
        tags = str(spec.get("hashtags") or "").strip()
        price = str(spec.get("price") or "").strip()
        parts = [cap]
        if price and price not in cap:
            parts.append(f"💰 السعر: {price}")
        if tags:
            parts.append(tags)
        return "\n\n".join(p for p in parts if p).strip()

    async def _check_owner(self, update: Any) -> bool:
        user = getattr(update, "effective_user", None)
        uid = getattr(user, "id", None)
        if not self.cfg.allowed_ids_set():
            logger.warning("تم رفض رسالة من ID=%s لأن OWNER_USER_ID غير مضبوط في Render!", uid)
            return False
        if not self.cfg.is_authorized(uid):
            logger.warning("محاولة وصول غير مصرح بها من ID=%s", uid)
            # مقفول على المالك فقط: لا يقبل من أي شخص آخر
            return False
        return True

    async def cmd_myid(self, update: Any, context: Any) -> None:
        user = update.effective_user
        if not user:
            return
        # يسمح بإظهار المعرف فقط إذا OWNER_USER_ID لم يُضبط بعد (لتسهيل الإعداد الأول) أو للمالك نفسه
        if not self.cfg.allowed_ids_set() or self.cfg.is_authorized(user.id):
            await update.effective_message.reply_text(
                f"🆔 رقم حسابك في التليجرام هو:\n`{user.id}`\n\n"
                "ضعه في Render كمتغير بيئة باسم `OWNER_USER_ID` عشان يقفل البوت عليك أنت وبس!",
                parse_mode="Markdown",
            )

    async def cmd_start(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        store = self.get_store_name()
        msg = (
            f"يا هلا والله بيك يا زول! 👋\n"
            f"أنا **الحارس** — مساعدك الذكي لإدارة إعلانات **{store}** 24 ساعة.\n\n"
            "• 📸 **حوّل صورة منتج لفيديو**: بس ارسل لي صورة أي منتج (وممكن تكتب اسم/سعر تحتها) وبعمل ليك فيديو إعلاني سعودي كامل بالأفتار واللوغو والموسيقى والترجمة!\n"
            "• 🔥 **ترندات السعودية**: `/trends` — أفتش الترندات وأقترح عليك 3 أفكار جاهزة للتنفيذ.\n"
            "• 🖼 **لوغو المتجر**: `/setlogo` — ارفع شعارك ويلبسو الأفتار في كل فيديو.\n"
            "• 🏪 **اسم المتجر**: `/setstore الاسم الجديد | الشعار`.\n"
            "• 🎨 **تذكّر ذوقي**: `/taste` — تشوف شنو حافظ من ذوقك، أو احفظ أي تعديل كافتراضي.\n"
            "• 📊 **الحالة والإعدادات**: `/status` و `/settings`.\n"
            "• ✏️ **قانون التعديل**: ما بعدّل شي إلا تقول «أعدل» أو تضغط زر [عدل]، وأي تعديل بوصف ليك شنو كان وشنو بقى.\n"
            "• 🔒 **الأمان**: ما بنشر براهو أبداً إلا تضغط زر [انشر]!"
        )
        await update.effective_message.reply_text(msg, parse_mode="Markdown")

    async def cmd_help(self, update: Any, context: Any) -> None:
        await self.cmd_start(update, context)

    async def cmd_status(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        st = self.memory.stats()
        logo = await self.get_logo_path()
        msg = (
            "📊 **حالة الحارس الآن:**\n"
            f"• المتجر: **{self.get_store_name()}**\n"
            f"• اللوغو: {'مرفوع ✅' if logo else 'مؤقت (ارسل /setlogo)'}\n"
            f"• Groq (الأساسي): {'مفعّل ✅' if self.cfg.GROQ_API_KEY else 'غير مضاف (GROQ_API_KEY)'}\n"
            f"• OpenRouter :free (الاحتياطي): {'مفعّل ✅' if self.cfg.OPENROUTER_API_KEY else 'غير مضاف (OPENROUTER_API_KEY)'}\n"
            f"• آخر موديل اشتغل: `{self.brain.last_provider_used}`\n"
            f"• قناة التليجرام: {self.cfg.CHANNEL_ID or 'غير مضافة (CHANNEL_ID)'}\n"
            f"• انستقرام ريلز: {'مربوط ✅' if (self.cfg.IG_USER_ID and self.cfg.IG_ACCESS_TOKEN) else 'غير مربوط بعد'}\n"
            f"• دقة الفيديو: `{self.cfg.VIDEO_WIDTH}x{self.cfg.VIDEO_HEIGHT}` @ `{self.cfg.VIDEO_FPS}fps`\n"
            f"• المسودات: {st['total']} (منشور: {st['published']} | منتظر: {st['preview']} | مرفوض: {st['rejected']})\n"
            f"• ملاحظات الذوق المحفوظة: {st['tastes']}"
        )
        await update.effective_message.reply_text(msg, parse_mode="Markdown")

    async def cmd_settings(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        pref = self.memory.get_preferred_spec()
        msg = (
            "⚙️ **إعداداتك الافتراضية الحالية (ذوقك):**\n"
            f"• الثيم: {_human_value('theme', pref['theme'])}\n"
            f"• الأفتار: {_human_value('avatar_style', pref['avatar_style'])} ({_human_value('avatar_side', pref['avatar_side'])})\n"
            f"• اللوغو: {_human_value('logo_position', pref['logo_position'])} ({_human_value('logo_scale', pref['logo_scale'])})\n"
            f"• الترجمة: {_human_value('subtitle_size', pref['subtitle_size'])} ({_human_value('subtitle_position', pref['subtitle_position'])})\n"
            f"• الموسيقى: {_human_value('music_style', pref['music_style'])} ({_human_value('music_volume', pref['music_volume'])})\n"
            f"• الصوت: {_human_value('voice_gender', pref['voice_gender'])}\n\n"
            "💡 لتغيير أي افتراضي قول مثلاً: «خلي الخلفية ذهبي افتراضي» أو «احفظ إعدادات الفيديو ده ذوقي»."
        )
        await update.effective_message.reply_text(msg, parse_mode="Markdown")

    async def cmd_setstore(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        raw = " ".join(context.args or []).strip()
        if not raw:
            await update.effective_message.reply_text(
                f"اسم المتجر الحالي: **{self.get_store_name()}**\n"
                f"الوصف الحالي: {self.get_store_tagline()}\n\n"
                "للتغيير اكتب:\n`/setstore متجر النخبة | فخامة تستحقها`",
                parse_mode="Markdown",
            )
            return
        if "|" in raw:
            name, tag = raw.split("|", 1)
            self.memory.set("store_name", name.strip())
            self.memory.set("store_tagline", tag.strip())
        else:
            self.memory.set("store_name", raw)
        await update.effective_message.reply_text(
            f"تمام! حفظت اسم المتجر: **{self.get_store_name()}** ✨\nالوصف: {self.get_store_tagline()}",
            parse_mode="Markdown",
        )

    async def cmd_setlogo(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        self.memory.set("awaiting_logo", True)
        await update.effective_message.reply_text(
            "تمام يا غالي! ارسل لي **صورة اللوغو** هسي (يفضل PNG بخلفية شفافة)، وحألبسو للأفتار طوالي في كل الفيديوهات القادمة 🎨"
        )

    async def cmd_taste(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        extra = " ".join(context.args or []).strip()
        if extra:
            self.memory.add_taste(extra)
            await update.effective_message.reply_text(f"حفظت ملاحظة ذوقك ✅: «{extra}»")
            return
        notes = self.memory.get_tastes(15)
        if not notes:
            await update.effective_message.reply_text(
                "لسه ما حفظت ملاحظات ذوق خاصة.\nتقدر تضيف بأمر:\n`/taste بحب الكلام القصير والحماسي`"
            )
            return
        txt = "🧠 **الأشياء المتذكرها من ذوقك:**\n" + "\n".join(f"• {n}" for n in notes)
        await update.effective_message.reply_text(txt, parse_mode="Markdown")

    async def cmd_cancel(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        self.memory.delete("awaiting_edit_draft_id")
        self.memory.delete("awaiting_logo")
        await update.effective_message.reply_text("تمام يا زول، لغيت الوضع الحالي. منتظرك!")

    async def cmd_trends(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup

        wait = await update.effective_message.reply_text("🔍 جاري البحث عن أحدث ترندات السعودية هسي...")
        trends = await TrendHunter.fetch_saudi_trends(8)
        self.memory.log_trends(trends)
        ideas = await self.brain.suggest_trend_ideas(trends, self.get_store_name(), self.get_store_tagline())
        self.memory.set("last_trend_ideas", ideas)

        lines = ["🔥 **أبرز ترندات السعودية اليوم:**"]
        for t in trends[:5]:
            lines.append(f"• {t['title']}")
        lines.append("\n💡 **3 أفكار فيديو مقترحة لمتجرك:**")
        buttons = []
        for idx, idea in enumerate(ideas, start=1):
            lines.append(f"\n**{idx}) {idea['title']}**\n_{idea.get('hook', '')}_\n{idea.get('angle', '')}")
            buttons.append([InlineKeyboardButton(f"🎬 اعمل فيديو الفكرة {idx}", callback_data=f"idea:{idx - 1}")])

        await wait.edit_text(
            "\n".join(lines)[:4000],
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    async def cmd_idea(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        topic = " ".join(context.args or []).strip()
        if not topic:
            await update.effective_message.reply_text("اكتب موضوع الفيديو بعد الأمر، مثلاً:\n`/idea عروض الشتاء على العطور`", parse_mode="Markdown")
            return
        await self._generate_and_send_preview(update.effective_chat.id, context.bot, image_path=None, user_note=topic, kind="custom")

    async def cmd_draft(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        draft = self.memory.get_active_draft()
        if not draft:
            await update.effective_message.reply_text("ما في مسودة منتظرة هسي. ارسل صورة منتج أو اكتب `/trends`!")
            return
        await self._send_preview_message(update.effective_chat.id, context.bot, draft, intro="دي آخر مسودة منتظرة قرارك 👇")

    async def handle_photo(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        msg = update.effective_message
        caption = (msg.caption or "").strip()
        awaiting_logo = bool(self.memory.get("awaiting_logo", False))
        looks_like_logo = awaiting_logo or any(w in caption.lower() for w in ("لوغو", "لوقو", "شعار", "logo"))

        photo = msg.photo[-1]
        tg_file = await context.bot.get_file(photo.file_id)

        if looks_like_logo:
            dst = self.cfg.assets_dir / f"logo_{uuid.uuid4().hex[:6]}.png"
            await tg_file.download_to_drive(custom_path=str(dst))
            self.memory.set("logo_path", str(dst))
            self.memory.delete("awaiting_logo")
            await msg.reply_text("جميل شديد! حفظت **لوغو المتجر الجديد** ✅ وحألبسو للأفتار في كل الفيديوهات الجاية.")
            return

        # الميزة الأساسية: تحويل صورة المنتج لفيديو إعلاني سعودي كامل!
        img_path = self.cfg.drafts_dir / f"product_{uuid.uuid4().hex[:8]}.jpg"
        await tg_file.download_to_drive(custom_path=str(img_path))
        await self._generate_and_send_preview(
            update.effective_chat.id,
            context.bot,
            image_path=img_path,
            user_note=caption,
            kind="product",
        )

    async def handle_document(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        msg = update.effective_message
        doc = msg.document
        if not doc or not (doc.mime_type or "").startswith("image/"):
            return
        caption = (msg.caption or "").strip()
        awaiting_logo = bool(self.memory.get("awaiting_logo", False))
        looks_like_logo = awaiting_logo or any(w in caption.lower() for w in ("لوغو", "لوقو", "شعار", "logo"))
        tg_file = await context.bot.get_file(doc.file_id)
        ext = Path(doc.file_name or "img.png").suffix or ".png"

        if looks_like_logo:
            dst = self.cfg.assets_dir / f"logo_{uuid.uuid4().hex[:6]}{ext}"
            await tg_file.download_to_drive(custom_path=str(dst))
            self.memory.set("logo_path", str(dst))
            self.memory.delete("awaiting_logo")
            await msg.reply_text("تمام! حفظت ملف اللوغو الشفاف ✅ وحألبسو للأفتار في الفيديوهات الجاية.")
            return

        img_path = self.cfg.drafts_dir / f"product_{uuid.uuid4().hex[:8]}{ext}"
        await tg_file.download_to_drive(custom_path=str(img_path))
        await self._generate_and_send_preview(
            update.effective_chat.id,
            context.bot,
            image_path=img_path,
            user_note=caption,
            kind="product",
        )

    async def handle_voice(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        msg = update.effective_message
        voice = msg.voice or msg.audio
        if not voice:
            return
        if not self.cfg.GROQ_API_KEY:
            await msg.reply_text("وصلني الفويس! بس عشان أفرّغ الصوت تلقائي أضف `GROQ_API_KEY` في Render — حالياً اكتب لي أمرك نصياً 🙏")
            return
        status = await msg.reply_text("🎧 جاري سماع رسالتك الصوتية...")
        tmp = self.cfg.drafts_dir / f"voice_{uuid.uuid4().hex[:8]}.ogg"
        try:
            tg_file = await context.bot.get_file(voice.file_id)
            await tg_file.download_to_drive(custom_path=str(tmp))
            text = await self.brain.transcribe_voice(tmp)
            if not text:
                await status.edit_text("معليش ما قدرت أفهم الصوت واضح، ممكن تعيدو أو تكتبو لي؟")
                return
            await status.edit_text(f"📝 فهمت منك: «{text}»")
            await self._process_text_message(update, context, text)
        finally:
            tmp.unlink(missing_ok=True)

    async def handle_text(self, update: Any, context: Any) -> None:
        if not await self._check_owner(update):
            return
        text = (update.effective_message.text or "").strip()
        if not text:
            return
        await self._process_text_message(update, context, text)

    async def _process_text_message(self, update: Any, context: Any, text: str) -> None:
        msg = update.effective_message
        self.memory.add_chat("user", text)

        # 1) لو المالك طلب حفظ ذوقو الحالي كافتراضي
        if any(p in text for p in ("احفظ ذوقي", "خليهو افتراضي", "احفظ ده ذوقي", "اعتمد ده افتراضي")):
            draft = self.memory.get_active_draft()
            if draft:
                self.memory.save_preferred_spec(draft["spec"])
                self.memory.add_taste(f"يفضل ثيم {_human_value('theme', draft['spec']['theme'])} ولوغو {_human_value('logo_position', draft['spec']['logo_position'])}")
                await msg.reply_text("حفظت إعدادات الفيديو ده كذوقك الافتراضي لكل الفيديوهات الجاية ✅")
                return

        # 2) أوامر سريعة طبيعية بالسوداني
        if any(p in text for p in ("شنو الترند", "ايش الترند", "فتش ترند", "هات ترند", "أفكار فيديو", "اقترح لي أفكار")):
            await self.cmd_trends(update, context)
            return

        # 3) التحقق من وضع التعديل (زر [عدل] أو أمر صريح 'أعدل'/'عدل')
        awaiting_id = self.memory.get("awaiting_edit_draft_id")
        if awaiting_id:
            draft = self.memory.get_draft(str(awaiting_id))
            if draft and draft["status"] == "preview":
                self.memory.delete("awaiting_edit_draft_id")
                await self._apply_edit_and_preview(update.effective_chat.id, context.bot, draft, text)
                return
            self.memory.delete("awaiting_edit_draft_id")

        if has_edit_trigger(text):
            draft = self.memory.get_active_draft()
            if not draft:
                await msg.reply_text("ما في فيديو مسودة جاهز للتعديل هسي يا زول. ارسل لي صورة منتج الأول وبجهز ليك واحد! 📸")
                return
            # لو قال "أعدل" فقط بدون تفاصيل
            stripped = re.sub(r"(أ?عدل|إعدل|تعديل|عدّل|الفيديو|الاعلان|الإعلان|لو سمحت|يا حارس)", "", text).strip(" ،,.!:")
            if len(stripped) < 3:
                self.memory.set("awaiting_edit_draft_id", draft["id"])
                await msg.reply_text(
                    "حاضر يا زول! أعدل شنو في الفيديو؟\n"
                    "مثال: «ودي اللوغو شمال تحت وكبرو وخلي الخلفية ذهبي والصوت بنت»"
                )
                return
            await self._apply_edit_and_preview(update.effective_chat.id, context.bot, draft, text)
            return

        # 4) لو طلب فيديو جديد نصياً بدون صورة
        if any(p in text for p in ("اعمل لي فيديو", "أعمل لي فيديو", "اعمل فيديو", "سوي فيديو", "اصنع فيديو")):
            await self._generate_and_send_preview(
                update.effective_chat.id, context.bot, image_path=None, user_note=text, kind="custom"
            )
            return

        # 5) دردشة ذكية متجاوبة (لا تعدل أي مسودة بدون أمر 'أعدل'!)
        has_draft = self.memory.get_active_draft() is not None
        reply = await self.brain.chat_reply(text, self.get_store_name(), self.get_store_tagline(), has_active_draft=has_draft)
        self.memory.add_chat("assistant", reply)
        await msg.reply_text(safe_truncate(reply))

    async def handle_callback(self, update: Any, context: Any) -> None:
        query = update.callback_query
        if not await self._check_owner(update):
            if query:
                await query.answer("هذا البوت خاص بالمالك فقط.", show_alert=True)
            return

        await query.answer()
        data = query.data or ""

        if data.startswith("idea:"):
            idx = int(data.split(":", 1)[1])
            ideas = self.memory.get("last_trend_ideas", []) or []
            if 0 <= idx < len(ideas):
                idea = ideas[idx]
                note = f"{idea['title']} — {idea.get('hook', '')} — {idea.get('angle', '')}"
                await self._generate_and_send_preview(query.message.chat_id, context.bot, image_path=None, user_note=note, kind="trend")
            else:
                await query.message.reply_text("الفكرة دي قديمة، اكتب `/trends` عشان أجيب ليك أفكار جديدة!")
            return

        if ":" not in data:
            return
        action, draft_id = data.split(":", 1)
        draft = self.memory.get_draft(draft_id)
        if not draft:
            await query.message.reply_text("ما لقيت المسودة دي.")
            return

        if action == "pub":
            if draft["status"] == "published":
                await query.message.reply_text("الفيديو ده اتنشر قبل كدا بالفعل ✅ (ما بكرّر النشر).")
                return
            if draft["status"] == "rejected":
                await query.message.reply_text("المسودة دي ملغية/مرفوضة. اعمل معاينة جديدة لو عايز تنشر.")
                return
            video_path = Path(draft["video_path"])
            if not video_path.exists():
                await query.message.reply_text("ملف الفيديو ما موجود على السيرفر (يمكن أعيد تشغيل Render). اعمل إعادة توليد للمعاينة.")
                return
            full_cap = self.format_post_caption(draft["spec"])
            status_msg = await query.message.reply_text("🚀 جاري النشر الآن...")
            tg_ok, tg_note = await self.publisher.publish_telegram_channel(context.bot, video_path, full_cap)
            ig_ok, ig_note = await self.publisher.publish_instagram_reel(video_path, full_cap)

            results = {"telegram": tg_ok, "telegram_note": tg_note, "instagram": ig_ok, "instagram_note": ig_note}
            if tg_ok or ig_ok:
                self.memory.update_draft(draft_id, status="published", published=results)
                self.memory.delete("awaiting_edit_draft_id")
            summary = f"📣 **نتيجة النشر:**\n• {tg_note}\n• {ig_note}"
            if not tg_ok and not ig_ok:
                summary += "\n\n💡 ما اتغيّر وضع المسودة؛ أول ما تضيف المتغيرات في Render اضغط [انشر] تاني!"
            await status_msg.edit_text(summary, parse_mode="Markdown")
            return

        if action == "edit":
            if draft["status"] != "preview":
                await query.message.reply_text("ما بقدر أعدل مسودة منشورة أو ملغية.")
                return
            self.memory.set("awaiting_edit_draft_id", draft_id)
            await query.message.reply_text(
                "✏️ **تمام يا غالي، جاهز للتعديل!**\n"
                "قولي عايز تعدّل شنو (بالسوداني عادي) وأنا بعملو ليك وبوريك **شنو كان وشنو بقى**:\n"
                "• مثال: «ودي اللوغو شمال تحت وكبرو»\n"
                "• مثال: «خلي الخلفية ذهبي والصوت بنت ووطي الموسيقى»\n"
                "• مثال: «غيّر السعر 149 ريال وخلي الخط كبير»",
                parse_mode="Markdown",
            )
            return

        if action == "rej":
            self.memory.update_draft(draft_id, status="rejected")
            self.memory.delete("awaiting_edit_draft_id")
            await query.message.reply_text("❌ تمام يا زول، لغيت المسودة وما نشرت شي.")

    async def _generate_and_send_preview(
        self,
        chat_id: int,
        bot: Any,
        *,
        image_path: Optional[Path],
        user_note: str,
        kind: str,
    ) -> None:
        progress = await bot.send_message(
            chat_id=chat_id,
            text="🎬 حاضر يا غالي! جاري تجهيز السيناريو السعودي + الصوت + الموسيقى + الفيديو العمودي 9:16 بالأفتار واللوغو...",
        )
        async with self._render_lock:
            try:
                base_spec = self.memory.get_preferred_spec()
                spec, owner_reply = await self.brain.analyze_product_and_script(
                    image_path=image_path,
                    user_note=user_note,
                    store_name=self.get_store_name(),
                    store_tagline=self.get_store_tagline(),
                    base_spec=base_spec,
                )
                logo_path = await self.get_logo_path()
                out_mp4 = self.cfg.drafts_dir / f"preview_{uuid.uuid4().hex[:8]}.mp4"
                render_info = await self.studio.render_video(
                    spec=spec,
                    store_name=self.get_store_name(),
                    logo_path=logo_path,
                    product_image_path=image_path,
                    output_mp4=out_mp4,
                )
                draft_id = self.memory.create_draft(
                    kind=kind,
                    spec=spec,
                    image_path=str(image_path) if image_path else None,
                    video_path=str(out_mp4),
                )
                draft = self.memory.get_draft(draft_id)
                assert draft is not None
                await progress.delete()
                intro = owner_reply or "جهزت ليك معاينة الإعلان السعودي! شوفها وقرر:"
                extra = f"⏱ المدة: {render_info['duration']}ث | 🎙 الصوت: {render_info['tts_provider']} | 🧠 {self.brain.last_provider_used}"
                await self._send_preview_message(chat_id, bot, draft, intro=f"{intro}\n_{extra}_")
            except Exception as e:
                logger.exception("خطأ في صناعة الفيديو")
                await progress.edit_text(f"معليش حصل خطأ أثناء تجهيز الفيديو: {e}")

    async def _apply_edit_and_preview(
        self,
        chat_id: int,
        bot: Any,
        draft: Dict[str, Any],
        edit_text: str,
    ) -> None:
        progress = await bot.send_message(chat_id=chat_id, text="✏️ حاضر، جاري تطبيق التعديل وتجهيز معاينة جديدة...")
        async with self._render_lock:
            try:
                old_spec = copy.deepcopy(draft["spec"])
                new_spec, llm_note = await self.brain.parse_edit_command(
                    user_text=edit_text,
                    current_spec=old_spec,
                    store_name=self.get_store_name(),
                    store_tagline=self.get_store_tagline(),
                )
                diff_text, changed_fields = build_diff_description(old_spec, new_spec)
                if not changed_fields:
                    await progress.edit_text(
                        "ما قدرت أحدد التعديل المطلوب بالضبط يا زول 🤔\n"
                        "مثال: «اللوغو يمين فوق وديهو شمال تحت وكبرو»، أو «غير الخلفية ذهبي»، أو «شيل الموسيقى»، أو «الصوت بنت»."
                    )
                    return

                logo_path = await self.get_logo_path()
                img_path = Path(draft["image_path"]) if draft.get("image_path") else None
                out_mp4 = self.cfg.drafts_dir / f"preview_{draft['id']}_v{len(draft['edit_history']) + 2}.mp4"
                await self.studio.render_video(
                    spec=new_spec,
                    store_name=self.get_store_name(),
                    logo_path=logo_path,
                    product_image_path=img_path if (img_path and img_path.exists()) else None,
                    output_mp4=out_mp4,
                )

                history = list(draft.get("edit_history") or [])
                history.append({"request": edit_text, "diff": diff_text, "at": datetime.now(timezone.utc).isoformat()})
                self.memory.update_draft(draft["id"], video_path=str(out_mp4), spec=new_spec, edit_history=history)
                self.memory.add_taste(f"آخر تعديل: {edit_text[:120]}")
                updated = self.memory.get_draft(draft["id"])
                assert updated is not None

                await progress.delete()
                intro = f"📝 **وصف التعديل (شنو كان وشنو بقى):**\n{diff_text}"
                if llm_note:
                    intro += f"\n\n{llm_note}"
                await self._send_preview_message(chat_id, bot, updated, intro=intro)
            except Exception as e:
                logger.exception("خطأ أثناء التعديل")
                await progress.edit_text(f"حصل خطأ أثناء التعديل: {e}")

    async def _send_preview_message(self, chat_id: int, bot: Any, draft: Dict[str, Any], intro: str = "") -> None:
        vp = Path(draft["video_path"])
        post_cap = self.format_post_caption(draft["spec"])
        caption_preview = (
            f"🎬 **معاينة المسودة #{draft['id']}**\n"
            f"{intro}\n\n"
            f"📢 **الوصف والكابشن (للنشر بالسعودي):**\n{post_cap}"
        )
        # حدود التليجرام لكابشن الفيديو 1024 حرف
        if len(caption_preview) > 980:
            caption_preview = caption_preview[:977] + "..."
        with vp.open("rb") as vf:
            await bot.send_video(
                chat_id=chat_id,
                video=vf,
                caption=caption_preview,
                supports_streaming=True,
                reply_markup=self.preview_keyboard(draft["id"]),
            )

    async def proactive_trend_loop(self, app: Any) -> None:
        """يرسل اقتراحات ترند دورية للمالك فقط — ممنوع ينشر براهو أبداً."""
        hours = self.cfg.AUTO_TREND_HOURS
        if hours <= 0 or not self.cfg.OWNER_USER_ID:
            return
        owner_id = int(self.cfg.OWNER_USER_ID.split(",")[0].strip())
        while True:
            await asyncio.sleep(hours * 3600)
            try:
                trends = await TrendHunter.fetch_saudi_trends(6)
                ideas = await self.brain.suggest_trend_ideas(trends, self.get_store_name(), self.get_store_tagline())
                self.memory.set("last_trend_ideas", ideas)
                from telegram import InlineKeyboardButton, InlineKeyboardMarkup

                lines = ["🔥 **اقتراحات ترند سعودي جديدة من الحارس:**"]
                btns = []
                for i, idea in enumerate(ideas, start=1):
                    lines.append(f"\n**{i}) {idea['title']}**\n_{idea.get('hook', '')}_")
                    btns.append([InlineKeyboardButton(f"🎬 اعمل فيديو الفكرة {i}", callback_data=f"idea:{i - 1}")])
                await app.bot.send_message(
                    chat_id=owner_id,
                    text="\n".join(lines),
                    parse_mode="Markdown",
                    reply_markup=InlineKeyboardMarkup(btns),
                )
            except Exception as e:
                logger.warning("تعذر إرسال اقتراح الترند الدوري: %s", e)

    def run(self) -> None:
        if not self.cfg.TELEGRAM_TOKEN:
            logger.error(
                "TELEGRAM_TOKEN غير موجود! أضف TELEGRAM_TOKEN في Environment Variables داخل Render.\n"
                "للاختبار المحلي بدون توكن شغّل: python3 alharis.py --selftest"
            )
            # تشغيل سيرفر الصحة حتى لو لم تُضف التوكنات بعد حتى لا يظهر Crash صامت على Render
            start_health_server(self.cfg, self.media_registry)
            logger.info("سيرفر الانتظار شغال... أضف TELEGRAM_TOKEN في Render وأعد التشغيل.")
            while True:
                time.sleep(60)

        from telegram.ext import (
            Application,
            CallbackQueryHandler,
            CommandHandler,
            MessageHandler,
            filters,
        )

        # تشغيل سيرفر HTTP لـ Render (Health Check + استضافة الريلز)
        start_health_server(self.cfg, self.media_registry)

        async def _post_init(app: Application) -> None:
            if self.cfg.AUTO_TREND_HOURS > 0 and self.cfg.OWNER_USER_ID:
                asyncio.create_task(self.proactive_trend_loop(app))
            logger.info(
                "🚀 الحارس انطلق! المتجر=%s | Groq=%s | OpenRouter=%s | Owner=%s",
                self.get_store_name(),
                bool(self.cfg.GROQ_API_KEY),
                bool(self.cfg.OPENROUTER_API_KEY),
                self.cfg.OWNER_USER_ID or "غير مضبوط (/myid)",
            )

        application = Application.builder().token(self.cfg.TELEGRAM_TOKEN).post_init(_post_init).build()
        application.add_handler(CommandHandler("myid", self.cmd_myid))
        application.add_handler(CommandHandler("start", self.cmd_start))
        application.add_handler(CommandHandler("help", self.cmd_help))
        application.add_handler(CommandHandler("status", self.cmd_status))
        application.add_handler(CommandHandler("settings", self.cmd_settings))
        application.add_handler(CommandHandler("setstore", self.cmd_setstore))
        application.add_handler(CommandHandler("setlogo", self.cmd_setlogo))
        application.add_handler(CommandHandler("taste", self.cmd_taste))
        application.add_handler(CommandHandler("trends", self.cmd_trends))
        application.add_handler(CommandHandler("idea", self.cmd_idea))
        application.add_handler(CommandHandler("draft", self.cmd_draft))
        application.add_handler(CommandHandler("cancel", self.cmd_cancel))
        application.add_handler(CallbackQueryHandler(self.handle_callback))
        application.add_handler(MessageHandler(filters.PHOTO, self.handle_photo))
        application.add_handler(MessageHandler(filters.Document.IMAGE, self.handle_document))
        application.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, self.handle_voice))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text))

        application.run_polling(drop_pending_updates=True)


# ==============================================================================
# 13. الاختبار الذاتي الشامل (--selftest) للتأكد من سلامة كل جزء قبل التسليم
# ==============================================================================

async def run_selftest() -> int:
    print("=" * 68)
    print("بدء الاختبار الشامل لبوت «الحارس» (alharis.py --selftest)")
    print("=" * 68)

    test_dir = Path(tempfile.mkdtemp(prefix="alharis_selftest_"))
    os.environ["DATA_DIR"] = str(test_dir)
    os.environ["OWNER_USER_ID"] = "123456789"
    os.environ["STORE_NAME"] = "متجر الفخامة"
    os.environ["PORT"] = "0"  # منفذ عشوائي حر

    cfg = Config()
    bot = AlHarisBot(cfg)

    # 1) اختبار الأمان (المالك فقط)
    assert cfg.is_authorized(123456789) is True, "يجب قبول المالك"
    assert cfg.is_authorized(999999999) is False, "يجب رفض أي زول تاني!"
    print("✅ [1/7] قفل الأمان (المالك فقط): نجح")

    # 2) اختبار الذاكرة الدائمة SQLite
    bot.memory.add_taste("يفضل الثيم الذهبي الفاخر")
    bot.memory.add_chat("user", "أهلاً يا حارس")
    assert "يفضل الثيم الذهبي الفاخر" in bot.memory.get_tastes()
    print("✅ [2/7] الذاكرة الدائمة SQLite: نجح")

    # 3) اختبار الخط العربي والتشكيل RTL
    fp = bot.studio.ensure_font()
    print(f"✅ [3/7] الخط العربي: {fp.name if fp else 'default'} | Pillow raqm={bot.studio.use_native_raqm}")

    # 4) اختبار قانون التعديل الصارم وفهم السوداني + وصف قبل/بعد
    assert has_edit_trigger("عدل الفيديو، اللوغو وديهو شمال تحت") is True
    assert has_edit_trigger("لو عدلنا بتفتكر أحلى؟") is False
    assert has_edit_trigger("رأيك شنو في السعر؟") is False

    old_spec = copy.deepcopy(DEFAULT_SPEC)
    new_spec, _ = await bot.brain.parse_edit_command(
        user_text="أعدل الفيديو، اللوغو وديهو شمال تحت وكبرو وخلي الخلفية ذهبي والصوت بنت ووطي الموسيقى والسعر 149 ريال",
        current_spec=old_spec,
        store_name="متجر الفخامة",
        store_tagline="جودة تليق فيك",
    )
    diff_text, changed = build_diff_description(old_spec, new_spec)
    assert new_spec["logo_position"] == "bottom_left"
    assert new_spec["logo_scale"] == "large"
    assert new_spec["theme"] == "luxury_gold"
    assert new_spec["voice_gender"] == "female"
    assert new_spec["price"] == "149 ريال"
    print("✅ [4/7] فهم اللهجة السودانية + قانون التعديل (قبل/بعد):")
    for line in diff_text.splitlines():
        print("   ", line)

    # 5) اختبار صائد الترندات السعودي (RSS مجاني)
    trends = await TrendHunter.fetch_saudi_trends(5)
    assert len(trends) > 0
    print(f"✅ [5/7] صائد الترندات السعودي: جلب {len(trends)} ترند (أول ترند: {trends[0]['title'][:50]})")

    # 6) إنشاء صورة منتج + لوغو تجريبي وتوليد فيديو إعلاني 9:16 حقيقي بصوت سعودي وموسيقى وترجمة!
    prod_img = test_dir / "sample_perfume.jpg"
    logo_img = test_dir / "sample_logo.png"
    _create_demo_assets(prod_img, logo_img)

    spec_v1 = copy.deepcopy(DEFAULT_SPEC)
    spec_v1["headline"] = "عطر العود الملكي الفاخر"
    spec_v1["badge"] = "الأكثر مبيعاً"
    spec_v1["price"] = "199 ريال"
    spec_v1["script"] = "يا هلا والله! اليوم جايبين لكم عطر العود الملكي الفاخر. ثبات عالي وفوحان يبيض الوجه. اطلبها الحين قبل نفاد الكمية!"

    out_v1 = Path("/home/antigravity/alharis_test_v1.mp4")
    info_v1 = await bot.studio.render_video(
        spec=spec_v1,
        store_name="متجر الفخامة",
        logo_path=str(logo_img),
        product_image_path=prod_img,
        output_mp4=out_v1,
    )
    assert out_v1.exists() and out_v1.stat().st_size > 20_000
    print(f"✅ [6/7] تحويل صورة منتج → فيديو 9:16 (النسخة 1): {out_v1.name} | {info_v1['width']}x{info_v1['height']} | {info_v1['duration']}s | {info_v1['size_kb']}KB | TTS={info_v1['tts_provider']} | music={info_v1['has_music']}")

    # 7) إعادة الرندر بعد تطبيق التعديل السوداني (النسخة 2) + اختبار سيرفر الصحة
    spec_v2 = copy.deepcopy(spec_v1)
    spec_v2["logo_position"] = new_spec["logo_position"]
    spec_v2["logo_scale"] = new_spec["logo_scale"]
    spec_v2["theme"] = new_spec["theme"]
    spec_v2["avatar_style"] = "saudi_man"
    spec_v2["price"] = "149 ريال"
    out_v2 = Path("/home/antigravity/alharis_test_v2_edited.mp4")
    info_v2 = await bot.studio.render_video(
        spec=spec_v2,
        store_name="متجر الفخامة",
        logo_path=str(logo_img),
        product_image_path=prod_img,
        output_mp4=out_v2,
    )
    assert out_v2.exists() and out_v2.stat().st_size > 20_000

    # فحص سيرفر الصحة + حماية المسار
    srv = start_health_server(cfg, bot.media_registry)
    port = srv.server_address[1]
    async with httpx.AsyncClient(timeout=5.0) as client:
        rh = await client.get(f"http://127.0.0.1:{port}/health")
        assert rh.status_code == 200 and rh.json().get("status") == "ok"
        rbad = await client.get(f"http://127.0.0.1:{port}/media/../../etc/passwd")
        assert rbad.status_code == 404
        tok = bot.media_registry.register(out_v1)
        rok = await client.get(f"http://127.0.0.1:{port}/media/{tok}")
        assert rok.status_code == 200 and len(rok.content) > 20_000
    srv.shutdown()

    # حفظ فريمات معاينة للتأكد البصري من الشكل والترجمة العربية
    ffmpeg_exe = find_ffmpeg_exe()
    subprocess.run(
        [ffmpeg_exe, "-y", "-ss", "2.5", "-i", str(out_v1), "-frames:v", "1", str(test_dir / "frame_v1.png")],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        [ffmpeg_exe, "-y", "-ss", "2.5", "-i", str(out_v2), "-frames:v", "1", str(test_dir / "frame_v2.png")],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    shutil.copyfile(test_dir / "frame_v1.png", "/home/antigravity/alharis_frame_v1.png")
    shutil.copyfile(test_dir / "frame_v2.png", "/home/antigravity/alharis_frame_v2.png")
    shutil.rmtree(test_dir, ignore_errors=True)

    print(f"✅ [7/7] نسخة التعديل ({out_v2.name}, {info_v2['size_kb']}KB) + سيرفر Render/Instagram الآمن: نجح!")
    print("=" * 68)
    print("🎉 كل الاختبارات السبعة نجحت 100%! البوت جاهز للرفع في GitHub وRender.")
    print("=" * 68)
    return 0


def _create_demo_assets(prod_path: Path, logo_path: Path) -> None:
    """ينشئ صورة عطر فاخرة تجريبية ولوغو شفاف للاختبار الذاتي فقط."""
    # صورة منتج عطر تجريبية أنيقة
    im = Image.new("RGB", (800, 800), (24, 22, 20))
    d = ImageDraw.Draw(im)
    for y in range(800):
        t = y / 800.0
        d.line([(0, y), (800, y)], fill=(int(22 + 35 * t), int(28 + 20 * t), int(24 + 10 * t)))
    d.ellipse((180, 120, 620, 560), fill=(52, 42, 26))
    # زجاجة عطر
    d.rounded_rectangle((280, 260, 520, 610), radius=34, fill=(215, 172, 78), outline=(255, 225, 138), width=6)
    d.rounded_rectangle((310, 310, 490, 540), radius=18, fill=(20, 38, 28), outline=(245, 205, 112), width=4)
    d.rounded_rectangle((355, 185, 445, 260), radius=12, fill=(38, 32, 22), outline=(235, 192, 92), width=4)
    d.rounded_rectangle((340, 155, 460, 190), radius=8, fill=(235, 192, 92))
    d.ellipse((220, 600, 580, 640), fill=(12, 10, 8))
    im.save(prod_path, format="JPEG", quality=92)

    # لوغو شفاف تجريبي
    lg = Image.new("RGBA", (260, 260), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lg)
    ld.ellipse((16, 16, 244, 244), fill=(10, 66, 46, 255), outline=(235, 192, 92, 255), width=12)
    ld.polygon([(130, 58), (168, 130), (130, 202), (92, 130)], fill=(235, 192, 92, 255))
    ld.ellipse((108, 108, 152, 152), fill=(10, 66, 46, 255))
    lg.save(logo_path, format="PNG")


def main() -> None:
    if "--selftest" in sys.argv:
        sys.exit(asyncio.run(run_selftest()))
    cfg = Config()
    bot = AlHarisBot(cfg)
    bot.run()


if __name__ == "__main__":
    main()
