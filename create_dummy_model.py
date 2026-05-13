import json
import logging
import os
from pathlib import Path

logging.getLogger("tensorflow").setLevel(logging.ERROR)
import tensorflow as tf

_ROOT = Path(__file__).resolve().parent.parent


def create_dummy():
    models_dir = str(_ROOT / "models")
    os.makedirs(models_dir, exist_ok=True)
    model_path = os.path.join(models_dir, "letter_model.h5")

    labels_path = str(_ROOT / "data" / "labels.json")
    if os.path.exists(labels_path):
        with open(labels_path, 'r', encoding='utf-8') as f:
            labels = json.load(f)
            num_classes = len(labels)
    else:
        num_classes = 28 # الحروف العربية

    print(f"Jari insha' namuzaj iftiradi yahtawi ala {num_classes} fi'a...")
    
    # بناء نموذج خفيف مشابه للهيكل المتوقع (لكن بدون تدريب حقيقي)
    base_model = tf.keras.applications.MobileNetV2(
        weights=None,  # لا نحمل أوزان ImageNet لتسريع العملية
        include_top=False,
        input_shape=(224, 224, 3)
    )
    
    x = base_model.output
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dense(128, activation='relu')(x)
    x = tf.keras.layers.Dropout(0.2)(x)
    predictions = tf.keras.layers.Dense(num_classes, activation='softmax')(x)
    
    model = tf.keras.models.Model(inputs=base_model.input, outputs=predictions)
    
    model.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])
    
    print("Saving model to:", model_path)
    model.save(model_path)
    print("Model created successfully!")

    # نموذج تسلسلي CNN+LSTM الافتراضي
    lstm_path = os.path.join(models_dir, "letter_cnn_lstm.h5")
    print(f"Jari insha' namuzaj tasulsuli (CNN+LSTM) iftiradi...")
    
    seq_input = tf.keras.layers.Input(shape=(5, 224, 224, 3))
    
    # شبكة CNN مصغرة لتطبيقها على كل إطار زمني
    cnn_base = tf.keras.applications.MobileNetV2(
        weights=None, include_top=False, input_shape=(224, 224, 3)
    )
    # تجميد أو تقليل حجم النموذج لتسريع الحفظ (نموذج افتراضي)
    cnn_out = tf.keras.layers.GlobalAveragePooling2D()(cnn_base.output)
    cnn_model = tf.keras.models.Model(inputs=cnn_base.input, outputs=cnn_out)

    x_seq = tf.keras.layers.TimeDistributed(cnn_model)(seq_input)
    x_seq = tf.keras.layers.LSTM(64)(x_seq)
    predictions_seq = tf.keras.layers.Dense(num_classes, activation='softmax')(x_seq)
    
    seq_model = tf.keras.models.Model(inputs=seq_input, outputs=predictions_seq)
    seq_model.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])
    
    print("Saving sequence model to:", lstm_path)
    seq_model.save(lstm_path)
    print("Sequence model created successfully!")

if __name__ == '__main__':
    create_dummy()
