"""
مولّد فيديو لغة الإشارة للإجابات النصية
يدمج فيديوهات الكلمات المسجلة مسبقاً أو يُهجّئ الكلمات حرفاً حرفاً
"""

import json
import logging
import os
import re
import tempfile
import time

import cv2
import numpy as np

from .paths import PROJECT_ROOT

logger = logging.getLogger(__name__)

# ========================
# مسارات الفيديو
# ========================
_BASE_ROOT = str(PROJECT_ROOT)
WORDS_DIR = os.path.join(_BASE_ROOT, "static", "sign_videos")
LETTERS_DIR = os.path.join(_BASE_ROOT, "static", "sign_videos", "letters")
OUTPUT_DIR = os.path.join(_BASE_ROOT, "static", "generated_videos")
LABELS_PATH = os.path.join(_BASE_ROOT, "data", "labels.json")

LETTER_DURATION  = 0.8    # مدة عرض كل حرف بالثانية
FPS              = 24
FRAME_SIZE       = (640, 480)
FONT             = cv2.FONT_HERSHEY_SIMPLEX

# تحميل خريطة الحروف
with open(LABELS_PATH, 'r', encoding='utf-8') as f:
    _label_data = json.load(f)
LATIN_MAP = _label_data.get('latin_map', {})

os.makedirs(OUTPUT_DIR, exist_ok=True)


# ========================
# دوال مساعدة
# ========================

def _get_word_video(word: str) -> str | None:
    """
    البحث عن فيديو كلمة مسجل مسبقاً
    يعيد المسار الكامل أو None إن لم يوجد
    """
    for ext in ('.mp4', '.avi', '.webm'):
        path = os.path.join(WORDS_DIR, f"{word}{ext}")
        if os.path.exists(path):
            return path
    return None


def _get_letter_video(letter: str) -> str | None:
    """
    البحث عن فيديو حرف مسجل مسبقاً
    """
    latin = LATIN_MAP.get(letter, letter)
    for name in (letter, latin):
        for ext in ('.mp4', '.avi', '.webm'):
            path = os.path.join(LETTERS_DIR, f"{name}{ext}")
            if os.path.exists(path):
                return path
    return None


def _letter_frames(letter: str) -> list[np.ndarray]:
    """
    إنشاء إطارات تُعبّر عن حرف واحد:
    - إن وُجد فيديو للحرف: استخراج إطاراته
    - وإلا: إنشاء إطارات نصية بسيطة
    """
    frames = []
    video_path = _get_letter_video(letter)

    if video_path:
        # قراءة الفيديو المسجل
        cap = cv2.VideoCapture(video_path)
        while cap.isOpened():
            ret, frm = cap.read()
            if not ret:
                break
            frm = cv2.resize(frm, FRAME_SIZE)
            frames.append(frm)
        cap.release()

    # إن لم يوجد فيديو أو لم تُقرأ إطارات
    if not frames:
        num_frames = int(FPS * LETTER_DURATION)
        for i in range(num_frames):
            # خلفية داكنة أنيقة
            bg = np.zeros((*FRAME_SIZE[::-1], 3), dtype=np.uint8)
            bg[:] = (30, 30, 50)

            # رسم دائرة خلفية للحرف
            center = (FRAME_SIZE[0] // 2, FRAME_SIZE[1] // 2)
            # تأثير نبض بسيط
            radius = 100 + int(10 * np.sin(i * 0.3))
            cv2.circle(bg, center, radius, (70, 100, 180), -1)
            cv2.circle(bg, center, radius + 5, (100, 140, 220), 3)

            # كتابة اسم الحرف
            text = letter
            text_size = cv2.getTextSize(text, FONT, 4, 5)[0]
            tx = center[0] - text_size[0] // 2
            ty = center[1] + text_size[1] // 2
            cv2.putText(bg, text, (tx, ty), FONT, 4, (255, 255, 255), 5)

            # شريط تقدم سفلي
            progress = i / num_frames
            bar_w = int(FRAME_SIZE[0] * progress)
            cv2.rectangle(bg, (0, FRAME_SIZE[1] - 8), (bar_w, FRAME_SIZE[1]), (100, 200, 100), -1)

            frames.append(bg)

    return frames


def _tokenize_arabic(text: str) -> list[str]:
    """
    تقسيم النص العربي إلى كلمات مع تنظيف
    """
    text = re.sub(r'[^\u0600-\u06FF\s]', '', text)
    words = [w.strip() for w in text.split() if w.strip()]
    return words


def generate_video_for_text(text: str) -> str | None:
    """
    توليد فيديو إشارة لنص عربي كامل
    المدخل : النص العربي
    المخرج : مسار ملف MP4 الناتج أو None عند الفشل
    """
    words = _tokenize_arabic(text)
    if not words:
        logger.warning("⚠️  النص فارغ بعد التنظيف")
        return None

    # اسم ملف فريد بالوقت
    timestamp   = int(time.time())
    output_path = os.path.join(OUTPUT_DIR, f"answer_{timestamp}.mp4")
    fourcc      = cv2.VideoWriter_fourcc(*'mp4v')
    writer      = cv2.VideoWriter(output_path, fourcc, FPS, FRAME_SIZE)

    try:
        for word in words:
            word_video = _get_word_video(word)

            if word_video:
                # ===== استخدام فيديو الكلمة المسجل =====
                cap = cv2.VideoCapture(word_video)
                while cap.isOpened():
                    ret, frm = cap.read()
                    if not ret:
                        break
                    frm = cv2.resize(frm, FRAME_SIZE)
                    writer.write(frm)
                cap.release()
            else:
                # ===== تهجئة الكلمة حرفاً حرفاً =====
                logger.info(f"📝 تهجئة الكلمة: {word}")
                for letter in word:
                    letter_frames = _letter_frames(letter)
                    for frm in letter_frames:
                        # إضافة اسم الكلمة والحرف
                        overlay = frm.copy()
                        cv2.putText(overlay, f"كلمة: {word}", (10, 30), FONT, 0.7, (200, 200, 200), 2)
                        cv2.putText(overlay, f"حرف: {letter}", (10, 65), FONT, 0.7, (150, 220, 150), 2)
                        writer.write(overlay)

                # إطارات فراغ بين الكلمات
                gap_frames = int(FPS * 0.3)
                blank = np.zeros((*FRAME_SIZE[::-1], 3), dtype=np.uint8)
                blank[:] = (20, 20, 35)
                for _ in range(gap_frames):
                    writer.write(blank)

    except Exception as e:
        logger.error(f"❌ خطأ في توليد الفيديو: {e}")
        writer.release()
        return None
    finally:
        writer.release()

    logger.info(f"✅ تم حفظ الفيديو: {output_path}")
    return output_path


def get_video_url(video_path: str) -> str:
    """
    تحويل المسار المطلق إلى URL نسبي للمتصفح
    """
    static_root = os.path.join(_BASE_ROOT, "static")
    rel = os.path.relpath(video_path, static_root)
    return "/static/" + rel.replace(os.sep, "/")
