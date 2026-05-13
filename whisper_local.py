"""
تفريغ صوتي محلي عبر OpenAI Whisper (مثل large-v3) — بديل عن Web Speech وعن Groq.
التثبيت الاختياري: pip install openai-whisper
متغير: WHISPER_LOCAL_MODEL (افتراضي: large-v3)
"""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

_MODEL = None
_MODEL_NAME = os.getenv("WHISPER_LOCAL_MODEL", "large-v3").strip() or "large-v3"


def whisper_local_available() -> bool:
    try:
        import whisper  # noqa: F401

        return True
    except Exception:
        return False


def _get_model():
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    try:
        import whisper
    except ImportError as exc:
        raise RuntimeError(
            "مكتبة openai-whisper غير مثبتة. نفّذ: pip install openai-whisper"
        ) from exc
    logger.info("Loading local Whisper model: %s (قد يستغرق وقتاً في أول مرة)", _MODEL_NAME)
    _MODEL = whisper.load_model(_MODEL_NAME)
    return _MODEL


def transcribe_audio_bytes_local(audio_bytes: bytes, filename: str = "recording.webm") -> str:
    """
    يحفظ المقطع في ملف مؤقت ويشغّل Whisper محلياً.
    """
    if not audio_bytes:
        raise RuntimeError("المقطع الصوتي فارغ")

    suffix = Path(filename or "rec.webm").suffix or ".webm"
    model = _get_model()

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        # لغة عربية تساعد الدقة مع اللهجات مقارنة بالترك تلقائي فقط
        lang_hint = os.getenv("WHISPER_LOCAL_LANGUAGE", "ar").strip() or "ar"
        result = model.transcribe(
            tmp_path,
            language=lang_hint if lang_hint not in ("auto", "") else None,
            fp16=False,
        )
        text = (result.get("text") or "").strip()
        return text
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
