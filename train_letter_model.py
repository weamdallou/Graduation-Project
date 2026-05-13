"""
سكريبت تدريب نموذج CNN للتعرف على حروف لغة الإشارة العربية
يستخدم MobileNetV2 مع Transfer Learning
الاستخدام: python train_letter_model.py
"""

import json
import logging
import os
import zipfile
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parent.parent

# ========================
# إعدادات التدريب
# ========================
DATASET_DIR = str(_ROOT / "data" / "rgb_arabic_sign")
MODEL_DIR = str(_ROOT / "models")
MODEL_PATH = os.path.join(MODEL_DIR, "letter_model.h5")
LABELS_PATH = str(_ROOT / "data" / "labels.json")
IMG_SIZE     = 224
BATCH_SIZE   = 32
EPOCHS_FINE  = 20      # أطوار الضبط الدقيق
EPOCHS_HEAD  = 5       # أطوار تدريب الرأس أولاً
LEARNING_RATE = 1e-4
SEED         = 42

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger(__name__)

os.makedirs(MODEL_DIR, exist_ok=True)


# ========================
# 1. تنزيل مجموعة البيانات
# ========================

def download_dataset():
    """
    تنزيل مجموعة البيانات من Kaggle
    يتطلب وجود ملف ~/.kaggle/kaggle.json
    """
    if os.path.exists(DATASET_DIR) and os.listdir(DATASET_DIR):
        logger.info("✅ مجموعة البيانات موجودة بالفعل")
        return True
    try:
        import kaggle
        logger.info("⬇️  تنزيل مجموعة البيانات من Kaggle...")
        os.makedirs(DATASET_DIR, exist_ok=True)
        kaggle.api.authenticate()
        kaggle.api.dataset_download_files(
            'muhammadalbrham/rgb-arabic-alphabets-sign-language-dataset',
            path=DATASET_DIR,
            unzip=True,
            quiet=False
        )
        logger.info("✅ اكتمل التنزيل")
        return True
    except Exception as e:
        logger.error(f"❌ فشل التنزيل: {e}")
        logger.info("💡 قم بتنزيل المجموعة يدوياً ووضعها في: " + DATASET_DIR)
        return False


# ========================
# 2. بناء مولّدات البيانات
# ========================

def build_data_generators(data_dir: str):
    """
    بناء مولّدات TensorFlow للتدريب والتحقق
    مع زيادة البيانات التلقائية
    """
    import tensorflow as tf

    # طبقة معالجة مسبقة لـ MobileNetV2
    preprocess = tf.keras.applications.mobilenet_v2.preprocess_input

    # مولّد التدريب مع زيادة البيانات
    train_gen = tf.keras.preprocessing.image.ImageDataGenerator(
        preprocessing_function=preprocess,
        validation_split=0.2,
        rotation_range=15,
        width_shift_range=0.1,
        height_shift_range=0.1,
        horizontal_flip=False,   # لا نعكس — الإشارات لها اتجاه
        zoom_range=0.15,
        brightness_range=(0.8, 1.2)
    )

    train_flow = train_gen.flow_from_directory(
        data_dir,
        target_size=(IMG_SIZE, IMG_SIZE),
        batch_size=BATCH_SIZE,
        class_mode='categorical',
        subset='training',
        shuffle=True,
        seed=SEED
    )
    val_flow = train_gen.flow_from_directory(
        data_dir,
        target_size=(IMG_SIZE, IMG_SIZE),
        batch_size=BATCH_SIZE,
        class_mode='categorical',
        subset='validation',
        shuffle=False,
        seed=SEED
    )
    return train_flow, val_flow


# ========================
# 3. بناء النموذج
# ========================

def build_model(num_classes: int):
    """
    بناء نموذج MobileNetV2 مع Transfer Learning
    """
    import tensorflow as tf

    # القاعدة المُدرَّبة مسبقاً
    base_model = tf.keras.applications.MobileNetV2(
        input_shape=(IMG_SIZE, IMG_SIZE, 3),
        include_top=False,
        weights='imagenet'
    )
    base_model.trainable = False  # تجميد في المرحلة الأولى

    # بناء الرأس المخصص
    inputs  = tf.keras.Input(shape=(IMG_SIZE, IMG_SIZE, 3))
    x       = base_model(inputs, training=False)
    x       = tf.keras.layers.GlobalAveragePooling2D()(x)
    x       = tf.keras.layers.BatchNormalization()(x)
    x       = tf.keras.layers.Dense(256, activation='relu')(x)
    x       = tf.keras.layers.Dropout(0.4)(x)
    outputs = tf.keras.layers.Dense(num_classes, activation='softmax')(x)

    model = tf.keras.Model(inputs, outputs)
    return model, base_model


# ========================
# 4. الدالة الرئيسية
# ========================

def main():
    import tensorflow as tf

    logger.info("=" * 55)
    logger.info("  🤖 تدريب نموذج التعرف على حروف الإشارة العربية")
    logger.info("=" * 55)

    # تنزيل البيانات
    if not download_dataset():
        logger.error("أوقف التنفيذ. لا توجد بيانات للتدريب.")
        return

    # البحث عن مجلد الصور
    data_dir = DATASET_DIR
    # بعض مجموعات Kaggle تضع الصور في مجلد فرعي
    for sub in os.listdir(DATASET_DIR):
        sub_path = os.path.join(DATASET_DIR, sub)
        if os.path.isdir(sub_path) and len(os.listdir(sub_path)) > 5:
            data_dir = sub_path
            break

    logger.info(f"📂 مجلد البيانات: {data_dir}")

    # بناء مولّدات البيانات
    train_gen, val_gen = build_data_generators(data_dir)
    num_classes = len(train_gen.class_indices)
    logger.info(f"📊 عدد الفئات: {num_classes}")

    # حفظ خريطة الفئات
    class_map = {v: k for k, v in train_gen.class_indices.items()}
    labels    = [class_map[i] for i in range(num_classes)]

    with open(LABELS_PATH, 'r', encoding='utf-8') as f:
        label_data = json.load(f)
    label_data['labels']      = labels
    label_data['num_classes'] = num_classes
    with open(LABELS_PATH, 'w', encoding='utf-8') as f:
        json.dump(label_data, f, ensure_ascii=False, indent=2)

    # بناء النموذج
    model, base_model = build_model(num_classes)
    model.summary()

    # ===== المرحلة 1: تدريب الرأس فقط =====
    logger.info("\n🔄 المرحلة 1: تدريب رأس الشبكة...")
    model.compile(
        optimizer=tf.keras.optimizers.Adam(1e-3),
        loss='categorical_crossentropy',
        metrics=['accuracy']
    )
    callbacks_1 = [
        tf.keras.callbacks.EarlyStopping(patience=3, restore_best_weights=True),
        tf.keras.callbacks.ReduceLROnPlateau(factor=0.5, patience=2)
    ]
    model.fit(train_gen, validation_data=val_gen, epochs=EPOCHS_HEAD, callbacks=callbacks_1)

    # ===== المرحلة 2: ضبط دقيق للنموذج كله =====
    logger.info("\n🔄 المرحلة 2: الضبط الدقيق (Fine-tuning)...")
    base_model.trainable = True
    # تجميد الطبقات الأولى والسماح بالأخيرة 50
    for layer in base_model.layers[:-50]:
        layer.trainable = False

    model.compile(
        optimizer=tf.keras.optimizers.Adam(LEARNING_RATE),
        loss='categorical_crossentropy',
        metrics=['accuracy']
    )
    callbacks_2 = [
        tf.keras.callbacks.EarlyStopping(patience=5, restore_best_weights=True),
        tf.keras.callbacks.ModelCheckpoint(MODEL_PATH, save_best_only=True, verbose=1),
        tf.keras.callbacks.ReduceLROnPlateau(factor=0.3, patience=3)
    ]
    history = model.fit(
        train_gen, validation_data=val_gen,
        epochs=EPOCHS_FINE, callbacks=callbacks_2
    )

    # تقييم نهائي
    loss, acc = model.evaluate(val_gen, verbose=0)
    logger.info(f"\n🎉 الدقة النهائية: {acc:.2%} | الخسارة: {loss:.4f}")
    logger.info(f"✅ تم حفظ النموذج في: {MODEL_PATH}")


if __name__ == '__main__':
    main()
