"""
نموذج التعرف على لغة الإشارة العربية
يستخدم MediaPipe لاستخراج نقاط اليد وSVM للتصنيف
"""

import os
from pathlib import Path

import joblib
import numpy as np

_ROOT = Path(__file__).resolve().parent.parent

# أسماء الحروف العربية المدعومة
ARABIC_LETTERS = [
    'أ', 'ب', 'ت', 'ث', 'ج', 'ح', 'خ',
    'د', 'ذ', 'ر', 'ز', 'س', 'ش', 'ص',
    'ض', 'ط', 'ظ', 'ع', 'غ', 'ف', 'ق',
    'ك', 'ل', 'م', 'ن', 'ه', 'و', 'ي'
]

# مسار ملف النموذج المحفوظ (مجلد model/ في جذر المستودع)
MODEL_PATH = str(_ROOT / "model" / "sign_model.joblib")
LABEL_PATH = str(_ROOT / "model" / "labels.joblib")


def normalize_landmarks(landmarks):
    """
    تطبيع نقاط اليد الـ21 نسبةً إلى مركز المعصم
    يعيد مصفوفة مسطحة بطول 63 (21 نقطة × 3 إحداثيات)
    """
    # استخراج إحداثيات المعصم (النقطة 0) كمرجع
    wrist = landmarks[0]
    normalized = []

    for lm in landmarks:
        # تطبيع كل نقطة بطرح إحداثيات المعصم
        normalized.extend([
            lm.x - wrist.x,
            lm.y - wrist.y,
            lm.z - wrist.z
        ])

    return np.array(normalized)


def load_model():
    """
    تحميل النموذج والتسميات من الملفات المحفوظة
    يعيد (classifier, label_encoder) أو (None, None) إن لم يوجد
    """
    if os.path.exists(MODEL_PATH) and os.path.exists(LABEL_PATH):
        classifier = joblib.load(MODEL_PATH)
        label_encoder = joblib.load(LABEL_PATH)
        return classifier, label_encoder
    return None, None


def predict_sign(landmarks, classifier, label_encoder):
    """
    التنبؤ بالحرف من نقاط اليد
    المدخل: قائمة نقاط landmark من MediaPipe
    المخرج: (الحرف المتوقع، درجة الثقة)
    """
    # تطبيع النقاط
    features = normalize_landmarks(landmarks).reshape(1, -1)

    # الحصول على التنبؤ ودرجة الثقة
    pred_encoded = classifier.predict(features)[0]
    probabilities = classifier.predict_proba(features)[0]
    confidence = float(np.max(probabilities))

    # تحويل الترميز إلى الحرف العربي
    letter = label_encoder.inverse_transform([pred_encoded])[0]

    return letter, confidence
