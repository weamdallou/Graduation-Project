"""
سكريبت تدريب نموذج التعرف على لغة الإشارة العربية
يقرأ البيانات المجمعة ويدرّب مصنّف SVM ويحفظه
الاستخدام: python train_model.py
"""

import json
import os
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.svm import SVC

_TRAIN_DIR = Path(__file__).resolve().parent
_ROOT = _TRAIN_DIR.parent
sys.path.insert(0, str(_TRAIN_DIR))
from model import ARABIC_LETTERS  # noqa: E402

# ========================
# إعدادات التدريب
# ========================
DATA_DIR = str(_ROOT / "data")
MODEL_DIR = str(_ROOT / "model")
MODEL_PATH = os.path.join(MODEL_DIR, 'sign_model.joblib')
LABEL_PATH = os.path.join(MODEL_DIR, 'labels.joblib')
TEST_SIZE = 0.2     # 20% للاختبار
RANDOM_STATE = 42   # لإمكانية إعادة الإنتاج


def load_training_data():
    """
    تحميل جميع بيانات التدريب من مجلد data
    يعيد (X, y) حيث X المميزات و y التسميات
    """
    X = []  # مصفوفة المميزات
    y = []  # قائمة التسميات

    # قراءة خريطة الحروف
    mapping_path = os.path.join(DATA_DIR, 'letter_mapping.json')
    if not os.path.exists(mapping_path):
        print("❌ لا توجد خريطة حروف. شغّل collect_data.py أولاً")
        return None, None

    with open(mapping_path, 'r', encoding='utf-8') as f:
        letter_mapping = json.load(f)

    total_samples = 0

    for folder_name, letter in letter_mapping.items():
        folder_path = os.path.join(DATA_DIR, folder_name)
        if not os.path.exists(folder_path):
            continue

        # قراءة جميع ملفات npy في المجلد
        npy_files = [f for f in os.listdir(folder_path) if f.endswith('.npy')]

        if len(npy_files) == 0:
            print(f"  ⚠️  لا توجد بيانات للحرف {letter}")
            continue

        for npy_file in npy_files:
            filepath = os.path.join(folder_path, npy_file)
            features = np.load(filepath)
            X.append(features)
            y.append(letter)

        total_samples += len(npy_files)
        print(f"  ✅ {letter}: {len(npy_files)} عينة")

    print(f"\n📊 إجمالي العينات: {total_samples}")
    return np.array(X), np.array(y)


def train_model():
    """
    الدالة الرئيسية لتدريب النموذج
    """
    print("=" * 50)
    print("  تدريب نموذج التعرف على لغة الإشارة")
    print("=" * 50)

    # تحميل البيانات
    print("\n📂 تحميل بيانات التدريب...")
    X, y = load_training_data()

    if X is None or len(X) == 0:
        print("❌ لا توجد بيانات كافية للتدريب")
        return

    # ترميز التسميات
    label_encoder = LabelEncoder()
    y_encoded = label_encoder.fit_transform(y)

    # تقسيم البيانات
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_encoded,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y_encoded
    )
    print(f"\n🔄 تقسيم البيانات:")
    print(f"  التدريب: {len(X_train)} عينة")
    print(f"  الاختبار: {len(X_test)} عينة")

    # تدريب مصنّف SVM
    print("\n🤖 تدريب النموذج (SVM مع kernel=rbf)...")
    classifier = SVC(
        kernel='rbf',           # دالة النواة الشعاعية لتمييز أفضل
        C=10,                   # معامل التنظيم
        gamma='scale',          # ضبط تلقائي لـ gamma
        probability=True,       # للحصول على درجات الثقة
        random_state=RANDOM_STATE
    )
    classifier.fit(X_train, y_train)

    # تقييم النموذج
    print("\n📈 تقييم النموذج:")
    y_pred = classifier.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    print(f"  الدقة: {accuracy:.2%}")

    # تقرير مفصل
    class_names = label_encoder.classes_
    print("\n" + classification_report(
        y_test, y_pred,
        target_names=class_names,
        zero_division=0
    ))

    # حفظ النموذج
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(classifier, MODEL_PATH)
    joblib.dump(label_encoder, LABEL_PATH)

    print(f"✅ تم حفظ النموذج في: {MODEL_PATH}")
    print(f"✅ تم حفظ التسميات في: {LABEL_PATH}")
    print(f"\n🎉 اكتمل التدريب بدقة {accuracy:.2%}")


if __name__ == '__main__':
    train_model()
