"""
التعرف على حروف لغة الإشارة العربية: MediaPipe Hands + نموذج Keras.

- يستخدم نموذج letter_model المدرب بواسطة train_letter_model.py (MobileNetV2 على صورة مقطوعة من اليد).
- يمكن أيضًا تحميل نموذج يتوقع 63 قيمًا (خصائص إحداثيات) إذا كان شكل مدخل النموذج (None, 63).
- تنعيم زمني: تُجمّع احتمالات softmax لعدة إطارات متتالية مع أوزان للإطارات الأحدث (أكثر استقراراً من إطار واحد).
- نموذج اختياري letter_cnn_lstm.h5: إدخال (batch, time, H, W, C) — CNN عبر TimeDistributed ثم LSTM (انظر scripts/train_cnn_lstm_sign.py).
"""

from __future__ import annotations

import json
import logging
import os
from collections import deque
from typing import Any

import cv2
import numpy as np

from .paths import PROJECT_ROOT

try:
    import mediapipe as mp
except ImportError:  # pragma: no cover
    mp = None  # type: ignore[misc, assignment]

logger = logging.getLogger(__name__)

_BASE_ROOT = str(PROJECT_ROOT)
DEFAULT_MODEL_PATH = os.path.join(_BASE_ROOT, "models", "letter_model.h5")
SEQUENCE_MODEL_PATH = os.path.join(_BASE_ROOT, "models", "letter_cnn_lstm.h5")
LABELS_PATH = os.path.join(_BASE_ROOT, "data", "labels.json")
IMG_SIZE = 224
# نافذة تنعيم احتمالات softmax عبر الزمن (تحسين الاستقرار دون نموذج LSTM مدرّب)
TEMPORAL_SOFTMAX_WINDOW = max(3, int(os.getenv("SIGN_TEMPORAL_SOFTMAX_WINDOW", "14")))


class SignRecognizer:
    """
    استخراج 21×3 معلمًا مرسومًا على الإطار، والتنبؤ بالحرف باستخدام نموذج Keras المناسب.
    """

    def __init__(self, model_path: str = DEFAULT_MODEL_PATH):
        self.model_path = model_path
        self.labels = self._load_labels()
        self.model = self._load_model(model_path)
        self.input_kind: str | None = "none"

        self._softmax_buffer: deque[np.ndarray] = deque(maxlen=TEMPORAL_SOFTMAX_WINDOW)
        self._roi_buffer: deque[np.ndarray] = deque(maxlen=32)
        self.sequence_model, self._seq_len, self._seq_is_image = self._load_sequence_model()

        self._mp_hands = None
        self._mp_drawing = None
        self._mp_styles = None
        self.hands = None
        self._init_mediapipe()

    def _load_labels(self) -> list[str]:
        if os.path.exists(LABELS_PATH):
            try:
                with open(LABELS_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    labels = data.get("labels", [])
                    if isinstance(labels, list) and labels:
                        return [str(x) for x in labels]
            except Exception as exc:
                logger.warning("Failed to load labels.json: %s", exc)

        return [
            "أ", "ب", "ت", "ث", "ج", "ح", "خ",
            "د", "ذ", "ر", "ز", "س", "ش", "ص",
            "ض", "ط", "ظ", "ع", "غ", "ف", "ق",
            "ك", "ل", "م", "ن", "ه", "و", "ي",
        ]

    def _init_mediapipe(self) -> None:
        if mp is None or not hasattr(mp, "solutions"):
            logger.warning("MediaPipe غير متاح أو تالف — وضع الإشارة معطّل حتى يُصلح التثبيت.")
            return
        try:
            self._mp_hands = mp.solutions.hands
            self._mp_drawing = mp.solutions.drawing_utils
            self._mp_styles = mp.solutions.drawing_styles
            self.hands = self._mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                min_detection_confidence=0.6,
                min_tracking_confidence=0.5,
                model_complexity=1,
            )
        except Exception as exc:
            logger.warning("فشل تهيئة MediaPipe Hands: %s", exc)
            self._mp_hands = self._mp_drawing = self._mp_styles = None
            self.hands = None

    @staticmethod
    def _infer_input_kind(model) -> str:
        sh = getattr(model, "input_shape", None)
        if sh is None or len(sh) < 2:
            return "image"
        # (None, H, W, C)
        if len(sh) == 4 and sh[-1] in (1, 3):
            return "image"
        # (None, N) لميزات مسطحة
        if len(sh) == 2:
            feat_n = int(sh[1])
            if feat_n in (63, 126):
                return "landmarks"
        return "image"

    def _load_sequence_model(self) -> tuple[Any, int, bool]:
        """
        نموذج اختياري CNN+LSTM أو مشابه يتوقع دفعة إطارات: (None, T, H, W, C).
        ضع الملف في models/letter_cnn_lstm.h5 بعد التدريب (انظر scripts/train_cnn_lstm_sign.py).
        """
        if not os.path.exists(SEQUENCE_MODEL_PATH):
            return None, 0, False
        try:
            import tensorflow as tf

            try:
                tf.keras.config.enable_unsafe_deserialization()
            except Exception:
                pass
            m = None
            for kwargs in ({"compile": False, "safe_mode": False}, {"compile": False}, {}):
                try:
                    m = tf.keras.models.load_model(SEQUENCE_MODEL_PATH, **kwargs)
                    break
                except TypeError:
                    continue
                except Exception as exc:
                    logger.warning("Sequence model load attempt failed: %s", exc)
                    continue
            if m is None:
                return None, 0, False
            sh = getattr(m, "input_shape", None)
            if not sh or len(sh) != 5:
                logger.warning(
                    "letter_cnn_lstm.h5 يجب أن يكون مدخله (batch, time, H, W, C) — تم تجاهله."
                )
                return None, 0, False
            t = int(sh[1] or 0)
            if t < 2:
                logger.warning("طول التسلسل في نموذج letter_cnn_lstm غير صالح — تم تجاهله.")
                return None, 0, False
            logger.info("Loaded temporal sign model (CNN+LSTM): %s, seq_len=%s", SEQUENCE_MODEL_PATH, t)
            return m, t, True
        except Exception as exc:
            logger.warning("Could not load sequence sign model: %s", exc)
            return None, 0, False

    @staticmethod
    def _weighted_temporal_softmax(frames: list[np.ndarray]) -> np.ndarray:
        """دمج احتمالات عدة إطارات بأوزان تزيد للإطارات الأحدث."""
        if not frames:
            return np.array([], dtype=np.float32)
        stacked = np.stack(frames, axis=0)
        n = stacked.shape[0]
        w = np.linspace(0.55, 1.0, n, dtype=np.float64)
        w /= w.sum()
        return np.dot(w, stacked).astype(np.float32)

    def _load_model(self, model_path: str):
        if not os.path.exists(model_path):
            logger.warning("Model not found at: %s", model_path)
            return None
        try:
            import tensorflow as tf

            try:
                tf.keras.config.enable_unsafe_deserialization()  # Keras 3 + نماذج .h5 قديمة
            except Exception:
                pass

            model = None
            last_err: Exception | None = None
            for kwargs in (
                {"compile": False, "safe_mode": False},
                {"compile": False},
                {},
            ):
                try:
                    model = tf.keras.models.load_model(model_path, **kwargs)
                    break
                except TypeError:
                    continue
                except Exception as e:
                    last_err = e
                    continue
            if model is None:
                raise last_err or RuntimeError("تعذّر تحميل نموذج الإشارة")

            self.input_kind = self._infer_input_kind(model)
            logger.info("Sign model loaded (%s input): %s", self.input_kind, model_path)
            return model
        except Exception as exc:
            logger.error("Failed to load model: %s", exc)
            self.input_kind = None
            return None

    def is_model_ready(self) -> bool:
        return self.model is not None

    @staticmethod
    def _extract_landmarks(hand_landmarks) -> np.ndarray:
        wrist = hand_landmarks.landmark[0]
        features = []
        for lm in hand_landmarks.landmark:
            features.extend([lm.x - wrist.x, lm.y - wrist.y, lm.z - wrist.z])
        return np.array(features, dtype=np.float32)

    @staticmethod
    def _crop_hand_roi(frame: np.ndarray, hand_landmarks) -> np.ndarray | None:
        h, w = frame.shape[:2]
        xs = [lm.x for lm in hand_landmarks.landmark]
        ys = [lm.y for lm in hand_landmarks.landmark]
        margin = 0.15
        x1 = max(0, int((min(xs) - margin) * w))
        y1 = max(0, int((min(ys) - margin) * h))
        x2 = min(w, int((max(xs) + margin) * w))
        y2 = min(h, int((max(ys) + margin) * h))
        if x2 <= x1 or y2 <= y1:
            return None
        roi = frame[y1:y2, x1:x2]
        roi = cv2.resize(roi, (IMG_SIZE, IMG_SIZE))
        return roi.astype(np.float32)

    def predict(self, frame: np.ndarray) -> dict[str, Any]:
        result: dict[str, Any] = {
            "letter": "",
            "confidence": 0.0,
            "hand_detected": False,
            "error": "",
        }

        if self.hands is None:
            result["error"] = "mediapipe_unavailable"
            return result

        # ضبط إضاءة الصورة تلقائياً باستخدام CLAHE لتحسين الاكتشاف في الإضاءة السيئة
        try:
            lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
            cl = clahe.apply(l)
            limg = cv2.merge((cl, a, b))
            frame_enhanced = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)
        except Exception:
            frame_enhanced = frame

        frame_rgb = cv2.cvtColor(frame_enhanced, cv2.COLOR_BGR2RGB)
        detection = self.hands.process(frame_rgb)
        if not detection.multi_hand_landmarks:
            result["error"] = "no_hand_detected"
            self._softmax_buffer.clear()
            self._roi_buffer.clear()
            return result

        hand_lm = detection.multi_hand_landmarks[0]
        result["hand_detected"] = True

        if self._mp_drawing and self._mp_hands and self._mp_styles:
            self._mp_drawing.draw_landmarks(
                frame,
                hand_lm,
                self._mp_hands.HAND_CONNECTIONS,
                self._mp_styles.get_default_hand_landmarks_style(),
                self._mp_styles.get_default_hand_connections_style(),
            )

        if not self.model:
            result["error"] = "model_not_loaded"
            return result

        try:
            import tensorflow as tf
            from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

            kind = self.input_kind or self._infer_input_kind(self.model)

            if kind == "image":
                roi = self._crop_hand_roi(frame, hand_lm)
                if roi is None:
                    result["error"] = "roi_empty"
                    return result
                batch = np.expand_dims(roi, axis=0)
                batch = preprocess_input(batch)
                frame_probs = self.model.predict(batch, verbose=0)[0].astype(np.float32)
                self._softmax_buffer.append(frame_probs.copy())

                predictions = self._weighted_temporal_softmax(list(self._softmax_buffer))
                result["temporal_frames"] = len(self._softmax_buffer)
                result["temporal_fusion"] = True

                if self.sequence_model is not None and self._seq_is_image and self._seq_len >= 2:
                    self._roi_buffer.append(batch[0].copy())
                    if len(self._roi_buffer) >= self._seq_len:
                        seq = np.stack(list(self._roi_buffer)[-self._seq_len :], axis=0)
                        seq_b = np.expand_dims(seq, axis=0)
                        predictions = self.sequence_model.predict(seq_b, verbose=0)[0].astype(np.float32)
                        result["sequence_model"] = True
                        result["temporal_fusion"] = False
                    else:
                        result["sequence_warmup"] = True
                        result["sequence_frames"] = len(self._roi_buffer)
            else:
                features = self._extract_landmarks(hand_lm).reshape(1, -1)
                frame_probs = self.model.predict(features, verbose=0)[0].astype(np.float32)
                self._softmax_buffer.append(frame_probs.copy())
                predictions = self._weighted_temporal_softmax(list(self._softmax_buffer))
                result["temporal_frames"] = len(self._softmax_buffer)
                result["temporal_fusion"] = True

            best_idx = int(np.argmax(predictions))
            letter = self.labels[best_idx] if best_idx < len(self.labels) else ""
            result["letter"] = letter
            result["confidence"] = float(predictions[best_idx])
        except Exception as exc:
            logger.error("Prediction error: %s", exc)
            result["error"] = "prediction_failed"
        return result


_default_recognizer: SignRecognizer | None = None


def _get_default_recognizer() -> SignRecognizer:
    global _default_recognizer
    if _default_recognizer is None:
        _default_recognizer = SignRecognizer()
    return _default_recognizer


def predict_from_frame(frame: np.ndarray) -> dict[str, Any]:
    return _get_default_recognizer().predict(frame)


def is_model_ready() -> bool:
    return _get_default_recognizer().is_model_ready()
