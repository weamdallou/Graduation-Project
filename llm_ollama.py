from typing import List
import logging
import os
import requests
from langdetect import detect

try:
    from deep_translator import GoogleTranslator
except ImportError:
    GoogleTranslator = None

try:
    from .config import OLLAMA_MODEL, OLLAMA_URL  # type: ignore[attr-defined]
except Exception:
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")


logger = logging.getLogger(__name__)


CONTEXT_LEAK_MARKERS = (
    "\nContext:",
    "\nRetrieved context:",
    "\nRetrieved Context:",
    "\nSource text:",
    "\nSources:",
    "\nFAQ:",
)


def detect_lang(text: str) -> str:
    try:
        return "ar" if detect((text or "").strip()).startswith("ar") else "en"
    except Exception:
        return "ar"


def _translate_with_google(text: str, source: str, target: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    if GoogleTranslator is None:
        logger.error("deep-translator is not installed; cannot translate source=%s target=%s", source, target)
        return text
    try:
        logger.info("GoogleTranslator translation start source=%s target=%s chars=%s", source, target, len(text))
        translated = GoogleTranslator(source=source, target=target).translate(text)
        translated = (translated or "").strip()
        logger.info("GoogleTranslator translation finished source=%s target=%s chars=%s", source, target, len(translated))
        return translated or text
    except Exception:
        logger.exception("GoogleTranslator translation failed source=%s target=%s chars=%s", source, target, len(text))
        return text


def translate_en_to_ar(text: str) -> str:
    return _translate_with_google(text, "en", "ar")


def translate_ar_to_en(text: str) -> str:
    return _translate_with_google(text, "ar", "en")


def _clean_generated_answer(text: str) -> str:
    text = (text or "").strip()
    for marker in CONTEXT_LEAK_MARKERS:
        idx = text.find(marker)
        if idx > 0:
            text = text[:idx].strip()
    lines = []
    seen = set()
    for line in text.splitlines():
        clean_line = " ".join(line.split())
        if not clean_line:
            if lines and lines[-1]:
                lines.append("")
            continue
        key = clean_line.lower()
        if key in seen:
            continue
        seen.add(key)
        lines.append(line.strip())
    return "\n".join(lines).strip()


def _call_ollama(prompt: str, temperature: float = 0.1, num_predict: int = 120, timeout: int = 90) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_predict": num_predict,
            "num_ctx": 2048
        },
        "keep_alive": "15m"
    }
    logger.info(
        "Ollama request start model=%s url=%s prompt_chars=%s timeout=%ss",
        OLLAMA_MODEL,
        OLLAMA_URL,
        len(prompt or ""),
        timeout,
    )
    try:
        r = requests.post(f"{OLLAMA_URL}/api/generate", json=payload, timeout=timeout)
        logger.info("Ollama request status=%s response_bytes=%s", r.status_code, len(r.content or b""))
        r.raise_for_status()
        return r.json().get("response", "").strip()
    except requests.Timeout:
        logger.exception("Ollama request timed out timeout=%ss model=%s", timeout, OLLAMA_MODEL)
        raise
    except requests.RequestException:
        logger.exception("Ollama request failed model=%s url=%s", OLLAMA_MODEL, OLLAMA_URL)
        raise
    except Exception:
        logger.exception("Ollama response parsing failed model=%s", OLLAMA_MODEL)
        raise


def translate_to_ar(text: str) -> str:
    return translate_en_to_ar(text)


def generate_answer(question: str, contexts: List[str], output_lang: str) -> str:
    lang_name = "Arabic" if output_lang == "ar" else "English"
    clean_contexts = [c for c in contexts if c and str(c).strip()]
    if not clean_contexts:
        logger.warning("Ollama generation called with empty context output_lang=%s", output_lang)
    context_block = "\n\n".join(f"- {c}" for c in clean_contexts[:3]) if clean_contexts else "- No context found."

    prompt = f"""
You are Yarmouk University Assistant.

Rules:
1) Use ONLY the provided context.
2) If context is insufficient, clearly say you're not sure and advise contacting official university administration.
3) Respond in {lang_name} only.
4) Keep answer concise and accurate.
5) Do not invent numbers, rules, or dates.
6) If the context is in another language, translate the factual meaning accurately without adding new facts.
7) Preserve university names, numbers, dates, percentages, conditions, and procedure names exactly.
8) Start with the direct answer. Use one short paragraph by default.
9) Use bullets only when there are multiple distinct conditions or steps.
10) Merge repeated or overlapping policy statements; mention each rule or condition once.
11) Avoid legal-style repetition and long quoted passages.
12) Do not append, quote, or dump the raw context. Use it only to ground the answer.
13) Do not include headings such as "Context", "Retrieved context", or "Source text".
14) Keep the answer short unless the user explicitly asks for details.
15) If several retrieved passages say the same thing, synthesize one clean statement.

Question:
{question}

Context:
{context_block}
"""

    try:
        out = _call_ollama(prompt, temperature=0.1, num_predict=120, timeout=90)
        if out:
            return _clean_generated_answer(out)
        logger.warning("Ollama returned empty generation output output_lang=%s context_count=%s", output_lang, len(clean_contexts))
    except requests.Timeout:
        logger.exception("Ollama answer generation timed out output_lang=%s context_count=%s", output_lang, len(clean_contexts))
    except Exception:
        logger.exception("Ollama answer generation failed output_lang=%s context_count=%s", output_lang, len(clean_contexts))

    return "تعذر توليد إجابة الآن." if output_lang == "ar" else "Unable to generate an answer right now."
