"""
مسار المستشار: الافتراضي توليد الإجابة عبر Groq من سياق قاعدة المعرفة (RAG).
لإرجاع نص Excel حرفياً عند تشابه عالٍ، عيّن ADVISORY_VERBATIM_FAQ=true في البيئة أو .env
"""

from __future__ import annotations

import logging
import os
from typing import Any

from . import config as _bootstrap_config  # noqa: F401  # يحمّل .env قبل قراءة المتغيرات

from .answer_engine import MIN_SIMILARITY, get_engine, search_answer
from .groq_integration import generate_rag_answer_primary, groq_available
from .translation_service import translate

logger = logging.getLogger(__name__)


def _env_truthy(name: str, default: str = "false") -> bool:
    v = (os.getenv(name, default) or "").strip().lower()
    return v in ("1", "true", "yes", "on", "y")


def normalize_ui_lang(ui: str) -> str:
    x = (ui or "ar").lower().strip()
    return x if x in ("ar", "en") else "ar"


def prepare_query_ar(raw_question: str, ui_lang: str) -> str:
    """السؤال بالشكل العربي المستخدم للاسترجاع والبحث."""
    q = (raw_question or "").strip()
    if not q:
        return ""
    if ui_lang == "en":
        # نص مكتوب أو من صوت قد يكون إنجليزياً أو عربياً — اكتشاف تلقائي ثم توحيد إلى العربية
        ar = translate(q, "auto", "ar")
        return ar.strip() if ar.strip() else q
    return q


def _normalize_conversation(raw: list[dict] | None) -> list[dict] | None:
    if not raw or not isinstance(raw, list):
        return None
    out: list[dict] = []
    for m in raw[-24:]:
        if not isinstance(m, dict):
            continue
        role = str(m.get("role", "")).strip().lower()
        content = str(m.get("content", "")).strip()
        if role not in ("user", "assistant") or not content:
            continue
        out.append({"role": role, "content": content[:8000]})
    return out or None


def run_advisory_query(
    question: str,
    ui_lang: str,
    top_k: int = 1,
    conversation: list[dict] | None = None,
) -> dict[str, Any]:
    """
    ui_lang: لغة واجهة المستخدم (ar | en).
    عند en: يُترجم السؤال (نص أو صوت) للعربية للاسترجاع، يُجاب النموذج بالعربية، ثم تُعرض الإجابة مترجمة للإنجليزية.
    الافتراضي: Groq RAG؛ لإجابة حرفية من Excel عند تشابه قوي: ADVISORY_VERBATIM_FAQ=true
    conversation: اختياري — آخر أدوار {role, content} لمسار USE_FINAL_UNIVERSITY_RAG (Colab-style).

    لمسار لغة الإشارة استدعِ دائماً ui_lang='ar' وquestion عربي.
    """
    ul = normalize_ui_lang(ui_lang)
    q_ar = prepare_query_ar(question, ul)

    if not q_ar:
        return {"success": False, "error": "السؤال فارغ", "query": question}

    if _env_truthy("USE_FINAL_UNIVERSITY_RAG", "false"):
        from .final_university_rag import try_final_university_rag_answer

        fr = try_final_university_rag_answer(
            question.strip(),
            q_ar,
            ul,
            conversation=_normalize_conversation(conversation),
        )
        if fr is not None:
            return fr

    engine = get_engine()
    if not engine.ready:
        return {"success": False, "error": "المحرك غير جاهز", "query": question}

    en_aux = question.strip() if ul == "en" else None
    _rows, best_sim, best_idx, ctx_block = engine.retrieve_contexts(q_ar, k=5, query_en_aux=en_aux)
    if best_idx < 0:
        return {"success": False, "error": "تعذر استرجاع السياق", "query": question}

    row = engine.df.iloc[best_idx]
    matched_question = str(row[engine.q_col])
    category = str(row[engine.cat_col]) if engine.cat_col and engine.cat_col in row.index else ""
    source = str(row[engine.src_col]) if engine.src_col and engine.src_col in row.index else ""

    verbatim = _env_truthy("ADVISORY_VERBATIM_FAQ", "false")
    if verbatim and best_sim >= MIN_SIMILARITY:
        ar_verbatim = str(row[engine.a_col]).strip()
        if ar_verbatim:
            logger.info(
                "advisory: verbatim FAQ (ADVISORY_VERBATIM_FAQ, sim=%.2f >= min=%.2f)",
                best_sim,
                MIN_SIMILARITY,
            )
            return _pack_faq_result(
                ar_verbatim,
                ui_lang=ul,
                query_original=question.strip(),
                query_ar=q_ar,
                similarity=best_sim,
                matched_question=matched_question,
                category=category,
                source=source,
                answer_mode="faq",
            )

    if groq_available():
        # واجهة English: السؤال يُترجم للعربية للاسترجاع؛ النموذج يُجيب بالعربية ثم تُترجم الإجابة للإنجليزية في _pack_groq_result
        groq_ui = "ar" if ul == "en" else ul
        groq_txt = generate_rag_answer_primary(
            q_ar,
            ctx_block,
            best_sim,
            groq_ui,
            query_en_original=en_aux,
        )
        if groq_txt:
            return _pack_groq_result(
                groq_txt,
                ui_lang=ul,
                query_original=question.strip(),
                query_ar=q_ar,
                similarity=best_sim,
                matched_question=matched_question,
                category=category,
                source=source,
            )

    fb = search_answer(q_ar, top_k=top_k, query_en_aux=en_aux)
    if not fb.get("success"):
        return fb

    ar_ans = str(fb.get("answer", "")).strip()
    return _pack_faq_result(
        ar_ans,
        ui_lang=ul,
        query_original=question.strip(),
        query_ar=q_ar,
        similarity=float(fb.get("similarity", 0.0)),
        matched_question=str(fb.get("matched_question", matched_question)),
        category=str(fb.get("category", category)),
        source=str(fb.get("source", source)),
        answer_mode=str(fb.get("answer_mode", "faq")),
    )


def _pack_groq_result(
    groq_raw: str,
    *,
    ui_lang: str,
    query_original: str,
    query_ar: str,
    similarity: float,
    matched_question: str,
    category: str,
    source: str,
) -> dict[str, Any]:
    text = groq_raw.strip()
    if ui_lang == "en":
        # النموذج أُجبر على الإجابة بالعربية؛ العرض الأساسي بالإنجليزية بعد الترجمة
        answer_ar = text
        answer_en = translate(text, "ar", "en") or text
        primary = answer_en
    else:
        answer_ar = text
        answer_en = translate(text, "ar", "en") or ""
        primary = answer_ar

    return {
        "success": True,
        "answer": primary,
        "answer_ar": answer_ar,
        "answer_en": answer_en,
        "query": query_original,
        "query_ar": query_ar,
        "similarity": similarity,
        "matched_question": matched_question,
        "category": category,
        "source": source,
        "answer_mode": "groq_rag",
    }


def _pack_faq_result(
    ar_ans: str,
    *,
    ui_lang: str,
    query_original: str,
    query_ar: str,
    similarity: float,
    matched_question: str,
    category: str,
    source: str,
    answer_mode: str,
) -> dict[str, Any]:
    answer_ar = ar_ans
    if ui_lang == "en":
        primary = translate(ar_ans, "ar", "en") or ar_ans
        answer_en = primary
    else:
        primary = ar_ans
        answer_en = translate(ar_ans, "ar", "en") or ""

    return {
        "success": True,
        "answer": primary,
        "answer_ar": answer_ar,
        "answer_en": answer_en,
        "query": query_original,
        "query_ar": query_ar,
        "similarity": similarity,
        "matched_question": matched_question,
        "category": category,
        "source": source,
        "answer_mode": answer_mode,
    }
