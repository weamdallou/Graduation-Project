"""
ترجمة: Google (deep_translator) أو نماذج Marian عبر transformers (خصوصية أفضل عند التشغيل المحلي).

TRANSLATION_BACKEND=auto|google|marian
  auto: يحاول Marian عند توفر transformers + torch، وإلا Google.
"""

from __future__ import annotations

import logging
import os
import threading
from collections import OrderedDict
from typing import Any, Final

logger = logging.getLogger(__name__)

_MAX_ENTRIES: Final[int] = int(os.getenv("TRANSLATION_CACHE_SIZE", "512"))
_TRANSLATION_BACKEND = (os.getenv("TRANSLATION_BACKEND") or "marian").lower().strip()

_CACHE: "OrderedDict[tuple[str, str, str], str]" = OrderedDict()
_LOCK = threading.Lock()

_MARIAN_PIPE: dict[tuple[str, str], Any] = {}

try:
    from deep_translator import GoogleTranslator
except Exception:  # pragma: no cover
    GoogleTranslator = None  # type: ignore[misc, assignment]

_MARIAN_MODELS: dict[tuple[str, str], str] = {
    ("ar", "en"): "Helsinki-NLP/opus-mt-ar-en",
    ("en", "ar"): "Helsinki-NLP/opus-mt-en-ar",
}


def _transformers_available() -> bool:
    try:
        import transformers  # noqa: F401
        import torch  # noqa: F401

        return True
    except Exception:
        return False


def _get_marian_pipe(src: str, tgt: str):
    key = (src, tgt)
    if key in _MARIAN_PIPE:
        return _MARIAN_PIPE[key]
    model_id = _MARIAN_MODELS.get(key)
    if not model_id:
        return None
    try:
        from transformers import pipeline

        pipe = pipeline("translation", model=model_id, tokenizer=model_id)
        _MARIAN_PIPE[key] = pipe
        return pipe
    except Exception as exc:
        logger.warning("Marian pipeline init failed (%s→%s): %s", src, tgt, exc)
        return None


def _marian_translate(text: str, src: str, tgt: str) -> str | None:
    pipe = _get_marian_pipe(src, tgt)
    if pipe is None:
        return None
    try:
        out = pipe(text)
        if isinstance(out, list) and out:
            chunk = out[0]
            if isinstance(chunk, dict) and "translation_text" in chunk:
                return str(chunk["translation_text"]).strip()
        if isinstance(out, dict) and "translation_text" in out:
            return str(out["translation_text"]).strip()
    except Exception as exc:
        logger.warning("Marian translate failed: %s", exc)
    return None


def _norm(s: str) -> str:
    return " ".join((s or "").strip().split())


def _detect_source_lang(t: str) -> str:
    """تخمين بسيط عربي/إنجليزي إذا كان source=auto."""
    if not t:
        return "en"
    arabic_chars = sum(1 for c in t if "\u0600" <= c <= "\u06FF")
    if arabic_chars >= 2:
        return "ar"
    return "en"


def translate(text: str, source: str, target: str) -> str:
    """
    ترجمة النص من source إلى target (رموز لغة ISO: ar, en, ...).
    """
    src = (source or "auto").lower().strip()
    tgt = (target or "auto").lower().strip()
    t = _norm(text)
    if src == "auto":
        src = _detect_source_lang(t)
    if not t or src == tgt:
        return text

    key = (t, src, tgt)
    with _LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]

    out: str | None = None
    backend = _TRANSLATION_BACKEND

    use_marian = backend == "marian" or (backend == "auto" and _transformers_available() and (src, tgt) in _MARIAN_MODELS)
    if use_marian and (src, tgt) in _MARIAN_MODELS:
        out = _marian_translate(t, src, tgt)

    if out is None and GoogleTranslator is not None:
        try:
            raw = GoogleTranslator(source=src, target=tgt).translate(t)
            out = raw.strip() if isinstance(raw, str) else str(raw)
        except Exception as exc:
            logger.warning("Translation failed %s→%s: %s", src, tgt, exc)

    if out is None:
        if GoogleTranslator is None:
            logger.warning("لا توجد خدمة ترجمة متاحة لهذا الاتجاه (%s→%s)", src, tgt)
        return text

    with _LOCK:
        _CACHE[key] = out
        _CACHE.move_to_end(key)
        while len(_CACHE) > _MAX_ENTRIES:
            _CACHE.popitem(last=False)
    return out


def translation_backend_info() -> dict[str, Any]:
    """لـ /api/health — ما الذي يُستخدم فعلياً."""
    return {
        "configured": _TRANSLATION_BACKEND,
        "marian_available": _transformers_available() and (("ar", "en") in _MARIAN_MODELS),
        "google_available": GoogleTranslator is not None,
    }
