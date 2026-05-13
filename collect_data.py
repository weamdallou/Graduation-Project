"""
سكريبت جمع بيانات التدريب لنظام التعرف على لغة الإشارة العربية
يستخدم MediaPipe لاستخراج نقاط اليد ويحفظها في ملفات numpy
الاستخدام: python collect_data.py
"""

import json
import os
import sys
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

_TRAIN_DIR = Path(__file__).resolve().parent
_ROOT = _TRAIN_DIR.parent
sys.path.insert(0, str(_TRAIN_DIR))
from model import ARABIC_LETTERS, normalize_landmarks  # noqa: E402

# ========================
# إعدادات جمع البيانات
# ========================
SAMPLES_PER_LETTER = 200   # عدد العينات لكل حرف
DATA_DIR = str(_ROOT / "data")  # مجلد حفظ البيانات

# تهيئة MediaPipe للكشف عن اليد
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.5
)


def setup_directories():
    """إنشاء مجلدات البيانات إن لم تكن موجودة"""
    os.makedirs(DATA_DIR, exist_ok=True)
    for letter in ARABIC_LETTERS:
        # استخدام الترميز الآمن لاسم المجلد
        safe_name = f"letter_{ARABIC_LETTERS.index(letter):02d}"
        os.makedirs(os.path.join(DATA_DIR, safe_name), exist_ok=True)
    print("✅ تم إنشاء مجلدات البيانات")


def save_letter_mapping():
    """حفظ خريطة الأرقام والحروف لاستخدامها لاحقاً"""
    mapping = {f"letter_{i:02d}": letter for i, letter in enumerate(ARABIC_LETTERS)}
    with open(os.path.join(DATA_DIR, 'letter_mapping.json'), 'w', encoding='utf-8') as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)
    print("✅ تم حفظ خريطة الحروف")


def collect_for_letter(letter_idx, letter):
    """
    جمع عينات لحرف واحد
    المدخل: رقم الحرف واسمه العربي
    """
    safe_name = f"letter_{letter_idx:02d}"
    save_dir = os.path.join(DATA_DIR, safe_name)
    existing = len([f for f in os.listdir(save_dir) if f.endswith('.npy')])

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌ خطأ: لا يمكن فتح الكاميرا")
        return

    samples_collected = existing
    collecting = False

    print(f"\n📌 جمع بيانات الحرف: {letter} ({existing}/{SAMPLES_PER_LETTER} موجود)")
    print("اضغط SPACE للبدء، Q للخروج")

    while samples_collected < SAMPLES_PER_LETTER:
        ret, frame = cap.read()
        if not ret:
            break

        # عكس الصورة لتصبح مرآة
        frame = cv2.flip(frame, 1)
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # معالجة اليد
        results = hands.process(frame_rgb)

        # رسم معلومات الجمع
        cv2.putText(frame, f"Collecting: {letter}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        cv2.putText(frame, f"Samples: {samples_collected}/{SAMPLES_PER_LETTER}", (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 0), 2)

        if collecting:
            cv2.putText(frame, "COLLECTING...", (10, 110),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        # رسم نقاط اليد إن وُجدت
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

                # حفظ العينة إن كان الجمع نشطاً
                if collecting:
                    features = normalize_landmarks(hand_landmarks.landmark)
                    filename = os.path.join(save_dir, f"sample_{samples_collected:04d}.npy")
                    np.save(filename, features)
                    samples_collected += 1

        cv2.imshow(f'جمع البيانات - {letter}', frame)
        key = cv2.waitKey(1) & 0xFF

        if key == ord(' '):
            collecting = not collecting  # تبديل حالة الجمع
        elif key == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    print(f"✅ تم جمع {samples_collected} عينة للحرف {letter}")


def main():
    """الدالة الرئيسية لجمع البيانات"""
    print("=" * 50)
    print("  نظام جمع بيانات لغة الإشارة العربية")
    print("=" * 50)

    setup_directories()
    save_letter_mapping()

    print("\nالحروف المتاحة:")
    for i, letter in enumerate(ARABIC_LETTERS):
        print(f"  {i}: {letter}")

    print("\nأدخل رقم الحرف الذي تريد جمع بياناته (أو 'all' للكل):")
    choice = input(">>> ").strip()

    if choice == 'all':
        for i, letter in enumerate(ARABIC_LETTERS):
            collect_for_letter(i, letter)
    elif choice.isdigit() and 0 <= int(choice) < len(ARABIC_LETTERS):
        idx = int(choice)
        collect_for_letter(idx, ARABIC_LETTERS[idx])
    else:
        print("❌ اختيار غير صحيح")


if __name__ == '__main__':
    main()
