"""
مخطط تدريب نموذج هجين (تسلسل إطارات ROI + LSTM) فوق نفس مدخلات MobileNetV2.

المدخل المتوقع للنموذج المحفوظ letter_cnn_lstm.h5:
  (None, T, 224, 224, 3)  — T مثلاً 12 إطاراً متتابعاً من مقطع فيديو قصير.

يتطلب مجلد بيانات فيديو/إطارات مُوسومة بالحرف (مشروع مستقبلي). هذا الملف يوضح
البنية المقترحة ويمكن توسيعه لاحقاً لقراءة TFRecords أو مجلدات إطارات.

تشغيل تجريبي لبناء النموذج فقط (بدون تدريب حقيقي):
  python scripts/train_cnn_lstm_sign.py --build-only
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = _ROOT / "models"
LABELS_PATH = _ROOT / "data" / "labels.json"
OUT_PATH = MODEL_DIR / "letter_cnn_lstm.h5"
DEFAULT_SEQ = 12
IMG = 224

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def load_num_classes() -> int:
    if LABELS_PATH.is_file():
        try:
            data = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
            labels = data.get("labels") or []
            if isinstance(labels, list) and labels:
                return len(labels)
        except Exception as exc:
            logger.warning("تعذّر قراءة labels.json: %s", exc)
    return 28


def build_model(num_classes: int, seq_len: int):
    import tensorflow as tf

    base = tf.keras.applications.MobileNetV2(
        include_top=False,
        weights="imagenet",
        input_shape=(IMG, IMG, 3),
        pooling="avg",
    )
    base.trainable = False

    inp = tf.keras.Input(shape=(seq_len, IMG, IMG, 3))
    x = tf.keras.layers.TimeDistributed(base)(inp)
    x = tf.keras.layers.LSTM(96, dropout=0.2)(x)
    x = tf.keras.layers.Dense(128, activation="relu")(x)
    out = tf.keras.layers.Dense(num_classes, activation="softmax")(x)
    return tf.keras.Model(inp, out)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-only", action="store_true", help="حفظ البنية فقط بدون تدريب")
    parser.add_argument("--seq", type=int, default=DEFAULT_SEQ, help="طول تسلسل الإطارات")
    args = parser.parse_args()
    seq_len = max(4, int(args.seq))

    os.makedirs(MODEL_DIR, exist_ok=True)
    n = load_num_classes()
    logger.info("عدد الفئات: %s | طول التسلسل: %s", n, seq_len)

    model = build_model(n, seq_len)
    model.summary()

    if args.build_only:
        model.save(OUT_PATH)
        logger.info("تم حفظ هيكل النموذج في: %s (بدون تدريب — استبدله بعد التدريب الحقيقي)", OUT_PATH)
        return

    logger.info(
        "لم يُضف مسار بيانات فيديو بعد. استخدم --build-only أو وسّع السكربت "
        "لتحميل تسلسلات إطارات موسومة ثم model.fit(...)."
    )


if __name__ == "__main__":
    main()
