"""Project root resolution: all runtime paths are relative to the repo root (parent of `backend`)."""

from __future__ import annotations

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
