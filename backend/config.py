"""Central configuration with local defaults and environment overrides for deployment."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

AI_DIR = BASE_DIR / "backend" / "ai"
CHAT_AI_DIR = AI_DIR / "chat_ai"
CHAT_MODELS_DIR = CHAT_AI_DIR / "models"
CHAT_CHARS_DIR = CHAT_AI_DIR / "characters"
IMG_AI_DIR = AI_DIR / "img_ai"
IMG_MODELS_DIR = IMG_AI_DIR / "models"

OUTPUTS_DIR = Path(os.environ.get("AI_OUTPUTS_DIR", str(IMG_AI_DIR / "outputs")))
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "5000"))

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
DEFAULT_OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "story-llm")

FORGE_PORT = int(os.environ.get("FORGE_PORT", "7860"))
FORGE_URL = os.environ.get("FORGE_URL", f"http://127.0.0.1:{FORGE_PORT}").rstrip("/")
FORGE_DIR = IMG_AI_DIR / "Forge"
FORGE_WEBUI_DIR = FORGE_DIR / "webui"
FORGE_PYTHON = FORGE_DIR / "system" / "python" / "python.exe"

EXCLUSIVE_MODE = os.environ.get("EXCLUSIVE_MODE", "true").lower() in ("1", "true", "yes")
TRUST_PROXY = os.environ.get("TRUST_PROXY", "false").lower() in ("1", "true", "yes")


def _is_local_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def should_manage_local_processes() -> bool:
    """Manage local Ollama/Forge subprocesses only when configured or running locally."""
    raw = os.environ.get("MANAGE_LOCAL_PROCESSES", "auto").strip().lower()
    if raw in ("1", "true", "yes"):
        return True
    if raw in ("0", "false", "no"):
        return False
    return _is_local_url(OLLAMA_URL) and _is_local_url(FORGE_URL)
