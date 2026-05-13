"""
مسار RAG المتقدم (مقتبس من Colab final_groq.py):
- ورقة «qa» + «Raw Knowledge» في dataset_submission_ready.xlsx
- Bi-encoder + CrossEncoder (BGE reranker) + Groq للتوليد
- بدون حفظ تاريخ محادثة على الخادم بين الطلبات؛ يُمرَّر conversation اختيارياً من العميل.

التفعيل: USE_FINAL_UNIVERSITY_RAG=true في .env
يتطلب: GROQ_API_KEY، pandas، openpyxl، sentence-transformers، torch (لـ CrossEncoder)
"""

from __future__ import annotations

import logging
import os
from threading import Lock
from typing import Any, Optional

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from . import config as _bootstrap_config  # noqa: F401
from .groq_integration import GROQ_API_KEY, GROQ_CHAT_MODEL
from .paths import PROJECT_ROOT
from .translation_service import translate

logger = logging.getLogger(__name__)

_EXCEL_PATH = str(PROJECT_ROOT / "data" / "dataset_submission_ready.xlsx")
BI_ENCODER_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CROSS_ENCODER_MODEL = "BAAI/bge-reranker-v2-m3"

TOP_K_INITIAL = 15
TOP_K_FINAL = 3
FAQ_THRESHOLD = 0.86
RE_RANK_THRESHOLD = 0.22

_singleton: Optional["FinalUniversityRAG"] = None
_singleton_lock = Lock()


def _groq_client():
    if not GROQ_API_KEY:
        return None
    try:
        from groq import Groq

        return Groq(api_key=GROQ_API_KEY)
    except Exception as exc:
        logger.warning("Groq client unavailable: %s", exc)
        return None


def load_faq_and_knowledge(excel_path: str = _EXCEL_PATH) -> tuple[list[dict], list[dict]]:
    df_qa = pd.read_excel(excel_path, sheet_name="qa")
    df_rk = pd.read_excel(excel_path, sheet_name="Raw Knowledge")

    faq = [
        {
            "question": str(r["question"]),
            "answer": str(r["answer"]),
            "source": str(r.get("source_document", "") or ""),
        }
        for _, r in df_qa.iterrows()
        if pd.notna(r.get("question")) and pd.notna(r.get("answer"))
    ]

    knowledge = [
        {
            "text": str(r["clean_text"]),
            "searchable": f"{r.get('source_document', '')} {r.get('section_title', '')} {r['clean_text']}",
            "source": str(r.get("source_document", "") or ""),
        }
        for _, r in df_rk.iterrows()
        if pd.notna(r.get("clean_text"))
    ]
    return faq, knowledge


def _pack_advisory_style(
    *,
    answer_ar: str,
    ui_lang: str,
    query_original: str,
    query_ar: str,
    matched_question: str,
    category: str,
    source: str,
    answer_mode: str,
    similarity: float,
) -> dict[str, Any]:
    ul = "en" if (ui_lang or "ar").lower() == "en" else "ar"
    ar_ans = (answer_ar or "").strip()
    if ul == "en":
        primary = translate(ar_ans, "ar", "en") or ar_ans
        answer_en = primary
    else:
        primary = ar_ans
        answer_en = translate(ar_ans, "ar", "en") or ""

    return {
        "success": True,
        "answer": primary,
        "answer_ar": ar_ans,
        "answer_en": answer_en,
        "query": query_original,
        "query_ar": query_ar,
        "similarity": similarity,
        "matched_question": matched_question,
        "category": category,
        "source": source,
        "answer_mode": answer_mode,
    }


class FinalUniversityRAG:
    """محرك RAG: FAQ عالي التشابه ثم استرجاع Raw Knowledge مع إعادة ترتيب."""

    def __init__(self, faq: list[dict], knowledge: list[dict]):
        from sentence_transformers import CrossEncoder, SentenceTransformer

        self.faq = faq
        self.knowledge = knowledge
        self.client = _groq_client()
        if self.client is None:
            raise RuntimeError("GROQ_API_KEY غير مضبوط")

        logger.info("FinalUniversityRAG: loading bi-encoder %s", BI_ENCODER_MODEL)
        self.bi_encoder = SentenceTransformer(BI_ENCODER_MODEL)
        logger.info("FinalUniversityRAG: loading cross-encoder %s", CROSS_ENCODER_MODEL)
        self.cross_encoder = CrossEncoder(CROSS_ENCODER_MODEL)

        self.faq_emb = self.bi_encoder.encode(
            [f["question"] for f in faq], convert_to_numpy=True, normalize_embeddings=True
        )
        self.knw_emb = self.bi_encoder.encode(
            [k["searchable"] for k in knowledge], convert_to_numpy=True, normalize_embeddings=True
        )

    def _get_refined_query(self, query: str, conversation: Optional[list[dict]]) -> str:
        last_q = "لا يوجد"
        if conversation and len(conversation) >= 2:
            tail = conversation[-4:]
            parts = []
            for m in tail:
                role = (m.get("role") or "").strip()
                content = (m.get("content") or "").strip()
                if content:
                    parts.append(f"{role}: {content}")
            if parts:
                last_q = " | ".join(parts)

        prompt = f"""أنت خبير لغوي. قم بتصحيح السؤال التالي إملائياً وربطه بالسياق السابق إذا كان السؤال الحالي ناقصاً (مثل: 'كم سنة؟' تحول إلى 'كم سنة دراسة الدكتوراه؟').
السياق السابق: {last_q}
السؤال الحالي: {query}
أعد السؤال المصحح والمرتبط بالسياق فقط:"""

        try:
            res = self.client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model=GROQ_CHAT_MODEL,
                temperature=0,
                max_tokens=100,
            )
            return (res.choices[0].message.content or "").strip() or query
        except Exception as exc:
            logger.warning("query refinement failed: %s", exc)
            return query

    def answer(self, query: str, conversation: Optional[list[dict]] = None) -> dict[str, Any]:
        refined_query = self._get_refined_query(query, conversation)
        if refined_query != query:
            logger.info("FinalUniversityRAG refined query: %s -> %s", query[:80], refined_query[:80])

        q_emb = self.bi_encoder.encode([refined_query], convert_to_numpy=True, normalize_embeddings=True)
        faq_scores = cosine_similarity(q_emb, self.faq_emb)[0]
        if np.max(faq_scores) >= FAQ_THRESHOLD:
            best_i = int(np.argmax(faq_scores))
            ans = self.faq[best_i]["answer"]
            return {
                "mode": "FAQ",
                "answer": ans,
                "sources": ["الأسئلة الشائعة"],
                "matched_question": self.faq[best_i]["question"],
                "similarity": float(np.max(faq_scores)),
            }

        knw_scores = cosine_similarity(q_emb, self.knw_emb)[0]
        top_idx = np.argsort(knw_scores)[-TOP_K_INITIAL:]
        candidates = [self.knowledge[int(i)] for i in top_idx]

        cross_scores = self.cross_encoder.predict([[refined_query, c["text"]] for c in candidates])
        good_chunks = sorted(
            [dict(c, score=float(s)) for c, s in zip(candidates, cross_scores) if s >= RE_RANK_THRESHOLD],
            key=lambda x: x["score"],
            reverse=True,
        )[:TOP_K_FINAL]

        if not good_chunks:
            return {
                "mode": "Fallback",
                "answer": "عذراً، لم أجد تفاصيل دقيقة حول هذا الموضوع في الدليل الحالي.",
                "sources": [],
                "matched_question": "",
                "similarity": float(np.max(knw_scores)) if len(knw_scores) else 0.0,
            }

        context = "\n".join([f"- {c['text']} (المصدر: {c['source']})" for c in good_chunks])
        system_prompt = f"""أنت مرشد أكاديمي لجامعة اليرموك. أجب بناءً على النصوص فقط.
        قاعدة ذهبية: إذا سأل عن 'خدمات' أو 'تفاصيل' مرتبطة بموضوع سابق، استخدم النصوص المسترجعة لتوضيحها. إذا لم تذكر النصوص الخدمات، قل 'لم يذكر الدليل تفاصيل الخدمات'.
        النصوص:\n{context}"""

        msgs: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        if conversation:
            for m in conversation[-6:]:
                r = (m.get("role") or "").strip()
                c = (m.get("content") or "").strip()
                if r in ("user", "assistant") and c:
                    msgs.append({"role": r, "content": c})
        msgs.append({"role": "user", "content": refined_query})

        res = self.client.chat.completions.create(
            messages=msgs,
            model=GROQ_CHAT_MODEL,
            temperature=0.1,
        )
        final_ans = (res.choices[0].message.content or "").strip()
        return {
            "mode": "Advanced RAG",
            "answer": final_ans,
            "sources": [f"{c['source']} (دقة: {round(float(c['score']), 2)})" for c in good_chunks],
            "matched_question": good_chunks[0].get("text", "")[:200] + "…" if good_chunks else "",
            "similarity": float(good_chunks[0]["score"]) if good_chunks else 0.0,
        }


def get_final_university_rag() -> Optional[FinalUniversityRAG]:
    global _singleton
    with _singleton_lock:
        if _singleton is not None:
            return _singleton
        try:
            if not os.path.isfile(_EXCEL_PATH):
                logger.warning("FinalUniversityRAG: Excel not found at %s", _EXCEL_PATH)
                return None
            faq, knw = load_faq_and_knowledge(_EXCEL_PATH)
            if not faq:
                logger.warning("FinalUniversityRAG: empty FAQ")
                return None
            _singleton = FinalUniversityRAG(faq, knw)
            logger.info("FinalUniversityRAG ready (faq=%s, chunks=%s)", len(faq), len(knw))
            return _singleton
        except Exception as exc:
            logger.error("FinalUniversityRAG init failed: %s", exc, exc_info=True)
            return None


def try_final_university_rag_answer(
    question: str,
    query_ar: str,
    ui_lang: str,
    conversation: Optional[list[dict]] = None,
) -> Optional[dict[str, Any]]:
    """
    يُرجع قاموس جاهز لـ JSON مثل run_advisory_query أو None إن تعذّر المسار.
    query_ar: يُستخدم للاسترجاع والتصحيح (عربي).
    """
    rag = get_final_university_rag()
    if rag is None:
        return None
    try:
        raw = (question or "").strip()
        q = (query_ar or raw).strip()
        r = rag.answer(q, conversation=conversation)
        mode = str(r.get("mode", "final_rag"))
        ar_ans = str(r.get("answer", "")).strip()
        if not ar_ans:
            return None
        sources = r.get("sources") or []
        src_line = "; ".join(str(s) for s in sources[:5]) if sources else ""
        answer_mode = f"final_groq_{mode.lower().replace(' ', '_')}"
        return _pack_advisory_style(
            answer_ar=ar_ans,
            ui_lang=ui_lang,
            query_original=raw,
            query_ar=q,
            matched_question=str(r.get("matched_question", "—")),
            category=mode,
            source=src_line,
            answer_mode=answer_mode,
            similarity=float(r.get("similarity", 0.0)),
        )
    except Exception as exc:
        logger.error("try_final_university_rag_answer: %s", exc, exc_info=True)
        return None
