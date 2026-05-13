import re
from difflib import SequenceMatcher
from typing import Any, List


ARABIC_CHARS = re.compile(r"[\u0600-\u06ff]")
ARABIC_DIACRITICS = re.compile(r"[\u0617-\u061a\u064b-\u065f\u0670]")
MULTI_SPACE = re.compile(r"\s+")
PUNCTUATION = re.compile(r"[^\w\s]", re.UNICODE)
ARABIC_TATWEEL = "\u0640"
ENGLISH_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "can", "could", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "me", "my", "of", "on",
    "or", "please", "should", "the", "to", "what", "when", "where", "who",
    "why", "with", "would", "you",
}
ARABIC_STOPWORDS = {
    "\u0627\u0646\u0627", "\u0627\u0646\u0647", "\u0627\u0644\u0649", "\u0627\u0644\u064a",
    "\u0627\u0645", "\u0627\u0648", "\u0627\u064a", "\u0628\u062f\u064a",
    "\u0628\u062f\u0643", "\u0628\u0633", "\u0628\u0634\u0643\u0644",
    "\u0628\u0644\u064a\u0632", "\u062d\u0627\u0628", "\u0639\u0646",
    "\u0639\u0644\u0649", "\u0639\u0644\u064a", "\u0641\u064a",
    "\u0643\u064a\u0641", "\u0644\u0627", "\u0644\u0648",
    "\u0644\u0648\u0633\u0645\u062d\u062a", "\u0645\u0627", "\u0645\u062a\u0649",
    "\u0645\u0646", "\u0645\u0645\u0643\u0646", "\u0647\u0644",
    "\u0648", "\u0648\u0627\u064a\u0634", "\u0648\u0634", "\u064a\u0627",
    "\u064a\u0639\u0646\u064a",
}


def clean_text(text: Any) -> str:
    if text is None:
        return ""
    try:
        if text != text:
            return ""
    except Exception:
        pass
    text = str(text).strip()
    text = MULTI_SPACE.sub(" ", text)
    return text


def has_arabic(text: Any) -> bool:
    return bool(ARABIC_CHARS.search(clean_text(text)))


def detect_language(text: Any) -> str:
    text = clean_text(text)
    if not text:
        return "unknown"

    arabic_count = sum(1 for ch in text if "\u0600" <= ch <= "\u06ff")
    latin_count = sum(1 for ch in text if ("a" <= ch.lower() <= "z"))

    if arabic_count > latin_count:
        return "ar"
    if latin_count > 0:
        return "en"
    if arabic_count > 0:
        return "ar"
    return "unknown"


def normalize_arabic(text: Any, normalize_taa_marbuta: bool = False) -> str:
    text = clean_text(text).lower()
    if not text:
        return ""

    text = ARABIC_DIACRITICS.sub("", text)
    text = text.replace(ARABIC_TATWEEL, "")
    replacements = {
        "\u0623": "\u0627",
        "\u0625": "\u0627",
        "\u0622": "\u0627",
        "\u0649": "\u064a",
        "\u0624": "\u0648",
        "\u0626": "\u064a",
    }
    if normalize_taa_marbuta:
        replacements["\u0629"] = "\u0647"

    for src, dst in replacements.items():
        text = text.replace(src, dst)

    text = MULTI_SPACE.sub(" ", text).strip()
    return text


def normalize_english(text: Any) -> str:
    text = clean_text(text).lower()
    text = MULTI_SPACE.sub(" ", text).strip()
    return text


def normalize_text(text: Any) -> str:
    text = clean_text(text)
    if not text:
        return ""
    if has_arabic(text):
        return normalize_arabic(text)
    return normalize_english(text)


def normalize_search_text(text: Any) -> str:
    text = clean_text(text).lower()
    if not text:
        return ""
    text = normalize_arabic(text, normalize_taa_marbuta=True) if has_arabic(text) else normalize_english(text)
    text = PUNCTUATION.sub(" ", text)
    text = MULTI_SPACE.sub(" ", text).strip()
    return text


def search_tokens(text: Any, remove_stopwords: bool = True) -> List[str]:
    normalized = normalize_search_text(text)
    if not normalized:
        return []

    tokens = [token for token in normalized.split() if len(token) >= 2]
    if not remove_stopwords:
        return tokens

    if has_arabic(normalized):
        stopwords = ARABIC_STOPWORDS
    else:
        stopwords = ENGLISH_STOPWORDS
    return [token for token in tokens if token not in stopwords]


def fuzzy_token_overlap(query: Any, text: Any, min_ratio: float = 0.84) -> float:
    query_tokens = search_tokens(query)
    text_tokens = search_tokens(text)
    if not query_tokens or not text_tokens:
        return 0.0

    text_token_set = set(text_tokens)
    matched = 0
    for query_token in query_tokens:
        if query_token in text_token_set:
            matched += 1
            continue
        if any(SequenceMatcher(None, query_token, token).ratio() >= min_ratio for token in text_token_set):
            matched += 1

    recall = matched / len(query_tokens)
    precision = matched / len(text_token_set)
    return min(1.0, (0.78 * recall) + (0.22 * precision))


def chunk_text(text: Any, chunk_size: int = 900, overlap: int = 150) -> List[str]:
    text = clean_text(text)
    if not text:
        return []

    chunk_size = max(1, int(chunk_size))
    overlap = max(0, int(overlap))
    if overlap >= chunk_size:
        overlap = chunk_size - 1

    chunks = []
    start = 0
    n = len(text)

    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            boundary = max(text.rfind(".", start, end), text.rfind("\n", start, end), text.rfind(" ", start, end))
            if boundary > start + max(80, chunk_size // 3):
                end = boundary

        part = text[start:end].strip()
        if part:
            chunks.append(part)

        if end >= n:
            break
        start = max(0, end - overlap)

    return chunks
