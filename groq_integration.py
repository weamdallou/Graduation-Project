"""
Groq: Whisper للتفريغ الصوتي + نموذج محادثة لتوليد إجابة مع سياق المستشار الجامعي.
يتطلب GROQ_API_KEY في المتغيرات البيئة أو ملف .env في sign_lang أو مجلد المشروع الأب.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

from .paths import PROJECT_ROOT

logger = logging.getLogger(__name__)

_BACKEND = Path(__file__).resolve().parent
_ROOT = PROJECT_ROOT
for env_path in (_BACKEND / ".env", _ROOT / ".env"):
    if env_path.is_file():
        load_dotenv(env_path)

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_CHAT_MODEL = os.getenv(
    "GROQ_MODEL",
    os.getenv("GROQ_CHAT_MODEL", "llama-3.3-70b-versatile"),
).strip()
GROQ_WHISPER_MODEL = os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3").strip()

_groq_client: Any = None


def groq_available() -> bool:
    return bool(GROQ_API_KEY)


def _client():
    global _groq_client
    if _groq_client is not None:
        return _groq_client
    if not GROQ_API_KEY:
        return None
    try:
        from groq import Groq

        _groq_client = Groq(api_key=GROQ_API_KEY)
        return _groq_client
    except Exception as exc:
        logger.warning("Groq client init failed: %s", exc)
        return None


def transcribe_audio_bytes(audio_bytes: bytes, filename: str = "recording.webm") -> str:
    """
    Converts speech to text using Groq Whisper.
    Raises RuntimeError إن لم يكن المفتاح موجودًا أو فشل الطلب.
    """
    client = _client()
    if client is None:
        raise RuntimeError("GROQ_API_KEY غير مضبوط — لا يمكن استخدام Whisper عبر Groq.")

    fname = filename or "recording.webm"
    try:
        tr = client.audio.transcriptions.create(
            file=(fname, audio_bytes),
            model=GROQ_WHISPER_MODEL,
        )
        text = (getattr(tr, "text", None) or "").strip()
        return text
    except Exception as exc:
        logger.error("Groq Whisper failed: %s", exc)
        raise RuntimeError(f"فشل تفريغ الصوت عبر Groq: {exc}") from exc


def generate_rag_answer_primary(
    query_ar: str,
    contexts_block: str,
    best_similarity: float,
    ui_lang: str = "ar",
    query_en_original: str | None = None,
) -> Optional[str]:
    """
    إجابة RAG عبر Groq.
    ui_lang=ar: موجّه عربي والإجابة بالعربية (يُستخدم أيضاً عند واجهة English بعد ترجمة السؤال).
    ui_lang=en: موجّه إنجليزي (نادر؛ المسار الموصى به للواجهة الإنجليزية هو ui_lang=ar ثم ترجمة الإجابة).
    query_en_original: السؤال بالإنجليزية كما أدخله المستخدم — يُدرَج في الموجّه العربي عند الترجمة EN→AR.
    """
    client = _client()
    if client is None:
        return None

    ui = (ui_lang or "ar").lower().strip()
    if ui not in ("ar", "en"):
        ui = "ar"

    if ui == "en":
        q_en = (query_en_original or "").strip()
        weak = best_similarity < (0.65 if q_en else 0.45)
        weak_note = (
            "\nWarning: weak match to the database — quote only what the excerpts state; "
            "if they do not address the question, say the knowledge base does not contain this and do not guess.\n"
            if weak
            else ""
        )
        en_block = (
            f"Student's exact question (English):\n{q_en}\n\n"
            if q_en
            else ""
        )
        ar_norm = (
            f"Retrieval query (Arabic / normalized for search):\n{query_ar.strip()}\n\n"
            if q_en
            else f"Student question (for retrieval, Arabic form):\n{query_ar.strip()}\n\n"
        )
        prompt = (
            "You are the «Smart University Advisor» for Yarmouk University (Jordan). "
            "Answer ONLY in clear, concise English.\n"
            "The knowledge base excerpts below are in Arabic (Q&A). Use them faithfully; "
            "do not invent regulations. If the excerpts do not address the student's question "
            "(especially the English question above), say clearly that this topic is not covered "
            "in the provided excerpts and suggest contacting student affairs or the official website. "
            "Do not answer a different topic (e.g. stipends) if the question is about cheating, exams, or discipline.\n"
            f"(Approx. best match score vs database: {best_similarity:.0%})"
            f"{weak_note}\n\n"
            "=== Knowledge base (Arabic) ===\n"
            f"{contexts_block}\n"
            "=== End ===\n\n"
            f"{en_block}"
            f"{ar_norm}"
            "Your answer in English:"
        )
    else:
        q_en = (query_en_original or "").strip()
        weak = best_similarity < (0.65 if q_en else 0.45)
        weak_note = (
            "\nتنبيه: تطابق السؤال مع المقتطفات ضعيف — اقتصر على ما ورد حرفياً في السياق؛ "
            "إن لم يُجب المقتطف عن السؤال فقل بوضوح أن المعلومة غير واردة في القاعدة ولا تخمّن.\n"
            if weak
            else ""
        )
        if q_en:
            q_block = (
                f"سؤال الطالب الأصلي بالإنجليزية:\n{q_en}\n\n"
                f"المعنى العربي المستخدم في الاسترجاع من القاعدة:\n{query_ar.strip()}\n\n"
            )
        else:
            q_block = f"سؤال الطالب:\n{query_ar.strip()}\n\n"
        prompt = (
            "أنت «المستشار الجامعي الذكي» لجامعة اليرموك. أجِب بالعربية الفصحى المبسطة ومختصرة فقط.\n"
            "استند إلى «سياق قاعدة المعرفة» أدناه. إذا لم يكفِ السياق، وضّح ذلك واقترح مراجعة شؤون الطلاب "
            "أو الموقع الرسمي دون اختلاق.\n"
            f"(أقوى تشابه تقريبي: {best_similarity:.0%})"
            f"{weak_note}\n\n"
            "=== سياق قاعدة المعرفة ===\n"
            f"{contexts_block}\n"
            "=== نهاية السياق ===\n\n"
            f"{q_block}"
            "الإجابة بالعربية فقط (لا تكتب بالإنجليزية):"
        )

    try:
        resp = client.chat.completions.create(
            model=GROQ_CHAT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        msg = resp.choices[0].message
        content = (getattr(msg, "content", None) or "").strip()
        return content or None
    except Exception as exc:
        logger.warning("Groq RAG completion failed: %s", exc)
        return None


def generate_advisory_answer(
    query_ar: str,
    contexts_block: str,
    best_similarity: float,
) -> Optional[str]:
    """
    توليد إجابة عربية باستخدام سياقات مستخرجة من قاعدة المعرفة عند ضعف تطابق الـ FAQ.
    """
    client = _client()
    if client is None:
        return None

    return generate_rag_answer_primary(query_ar, contexts_block, best_similarity, "ar")
