"""Application configuration and environment loading."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "ZAIKABOX" / "HTML"
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.environ.get("ZAIKABOX_DB_PATH", str(DATA_DIR / "zaikabox.db")))


def _load_env_file(env_path: Path) -> None:
    """Load key=value pairs from a .env file into os.environ if unset."""
    if not env_path.is_file():
        return
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(dotenv_path=env_path, override=False)
        return
    except ImportError:
        pass

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_env_file(BASE_DIR / ".env")
_load_env_file(BASE_DIR / ".env.local")


def get_gemini_api_key() -> str:
    """Return the configured Gemini API key (never exposed to frontend)."""
    key = (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or ""
    ).strip()
    placeholder = "your_gemini_" + "api_key_here"
    if key in {placeholder, "YOUR_GEMINI_API_KEY"}:
        return ""
    return key


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def get_gemini_model() -> str:
    """Return the Gemini model name to use for recipe generation."""
    return os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
