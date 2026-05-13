import os

from dotenv import load_dotenv

from .paths import PROJECT_ROOT

_BASE_DIR = str(PROJECT_ROOT)
load_dotenv(dotenv_path=str(PROJECT_ROOT / ".env"), override=False)
load_dotenv(override=False)


def _resolve_path(path: str) -> str:
    if not path:
        return path
    if os.path.isabs(path):
        return path
    return os.path.normpath(os.path.join(_BASE_DIR, path))


def _env_bool(name: str, default: bool = False) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on", "y")


def _env_int(name: str, default: int, min_v: int | None = None, max_v: int | None = None) -> int:
    try:
        v = int(os.getenv(name, str(default)))
    except Exception:
        v = default
    if min_v is not None:
        v = max(min_v, v)
    if max_v is not None:
        v = min(max_v, v)
    return v


def _env_float(name: str, default: float, min_v: float | None = None, max_v: float | None = None) -> float:
    try:
        v = float(os.getenv(name, str(default)))
    except Exception:
        v = default
    if min_v is not None:
        v = max(min_v, v)
    if max_v is not None:
        v = min(max_v, v)
    return v


EXCEL_PATH = _resolve_path(os.getenv("EXCEL_PATH", os.path.join("data", "dataset_submission_ready.xlsx")))

TOP_K = _env_int("TOP_K", 15, 3, 40)
FAQ_SIMILARITY_THRESHOLD = _env_float("FAQ_SIMILARITY_THRESHOLD", 0.36, 0.0, 1.0)
FAQ_FUZZY_THRESHOLD = _env_int("FAQ_FUZZY_THRESHOLD", 50, 0, 100)
LOW_CONFIDENCE_THRESHOLD = _env_float("LOW_CONFIDENCE_THRESHOLD", 0.30, 0.0, 1.0)

SKIP_TRANSLATION = _env_bool("SKIP_TRANSLATION", False)
ANSWER_CACHE_MAX = _env_int("ANSWER_CACHE_MAX", 512, 32, 10000)

CHUNK_SIZE = _env_int("CHUNK_SIZE", 900, 100, 4000)
CHUNK_OVERLAP = _env_int("CHUNK_OVERLAP", 150, 0, 1000)
if CHUNK_OVERLAP >= CHUNK_SIZE:
    CHUNK_OVERLAP = CHUNK_SIZE - 1

LOG_DIR = os.path.join(_BASE_DIR, "logs")
LOG_CSV = os.path.join(LOG_DIR, "chat_logs.csv")

EMBED_MODEL = os.getenv(
    "EMBED_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)