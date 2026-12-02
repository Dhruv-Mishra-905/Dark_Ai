"""Chat AI service — manages chat models, roleplay characters, and Ollama streaming."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

import requests


def _read_clean_text(path: Path) -> str:
    """Read a text file while stripping `#` comment lines."""
    if not path.exists():
        return ""
    lines = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if raw.lstrip().startswith("#"):
            continue
        lines.append(raw)
    return "\n".join(lines).strip()


class ChatAIService:
    """Loads chat models and character profiles and streams replies from Ollama."""

    def __init__(self, models_dir: Path, characters_dir: Path, ollama_url: str) -> None:
        self.models_dir = models_dir
        self.characters_dir = characters_dir
        self.ollama_url = ollama_url.rstrip("/")

    def list_models(self) -> list[dict]:
        models: list[dict] = []
        if not self.models_dir.exists():
            return models
        for path in sorted(self.models_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                data.setdefault("id", path.stem)
                data.setdefault("name", data["id"])
                models.append(data)
            except Exception:
                continue
        return models

    def get_model(self, model_id: str | None = None) -> dict:
        models = self.list_models()
        if model_id:
            for model in models:
                if model.get("id") == model_id or model.get("ollama_model") == model_id:
                    return model
        if models:
            return models[0]
        return {
            "id": "story-llm",
            "name": "story-llm",
            "ollama_model": "story-llm",
            "modelfile_path": "models/Modelfile.txt",
            "options": {
                "temperature": 0.78,
                "top_p": 0.90,
                "repeat_penalty": 1.15,
                "repeat_last_n": 128,
                "num_predict": 400,
                "num_ctx": 8192,
            },
            "think": False,
        }

    def list_characters(self) -> list[dict]:
        characters: list[dict] = []
        if not self.characters_dir.exists():
            return characters

        for char_dir in sorted(self.characters_dir.iterdir()):
            if not char_dir.is_dir() or char_dir.name.startswith("."):
                continue

            profile: dict = {}
            profile_path = char_dir / "profile.json"
            if profile_path.exists():
                try:
                    profile = json.loads(profile_path.read_text(encoding="utf-8"))
                except Exception:
                    profile = {}

            bio = _read_clean_text(char_dir / "bio.txt")
            behavior = _read_clean_text(char_dir / "behavior.txt")
            talk_style = _read_clean_text(char_dir / "talk_style.txt")

            display_name = (
                profile.get("name")
                or char_dir.name.replace("_", " ").replace("-", " ").title()
            )
            characters.append({
                "id": char_dir.name,
                "name": display_name,
                "tagline": profile.get("tagline", ""),
                "greeting": profile.get("greeting", ""),
                "bio": bio,
                "behavior": behavior,
                "talk_style": talk_style,
                "has_content": bool(bio or behavior or talk_style),
            })

        return characters

    def get_character(self, char_id: str | None) -> dict | None:
        if not char_id:
            return None
        for char in self.list_characters():
            if char["id"] == char_id:
                return char
        return None

    def build_system_prompt(
        self, char_id: str | None = None, custom_override: str = ""
    ) -> str:
        sections: list[str] = []
        char = self.get_character(char_id)
        if char:
            if char["bio"]:
                sections.append(f"CHARACTER BIO:\n{char['bio']}")
            if char["behavior"]:
                sections.append(f"BEHAVIOR:\n{char['behavior']}")
            if char["talk_style"]:
                sections.append(f"TALK STYLE:\n{char['talk_style']}")
        if custom_override.strip():
            sections.append(custom_override.strip())
        return "\n\n".join(sections).strip()

    def stream_chat(
        self,
        messages: list[dict],
        model_id: str | None = None,
        character_id: str | None = None,
        system_override: str = "",
        temperature: float | None = None,
        num_predict: int | None = None,
    ) -> Iterator[str]:
        model_cfg = self.get_model(model_id)
        opts = dict(model_cfg.get("options", {}))
        if temperature is not None:
            opts["temperature"] = float(temperature)
        if num_predict is not None:
            opts["num_predict"] = int(num_predict)

        assembled_system = self.build_system_prompt(character_id, system_override)
        payload_messages = list(messages)
        if assembled_system and payload_messages[0].get("role") != "system":
            payload_messages.insert(0, {"role": "system", "content": assembled_system})

        upstream = None
        try:
            upstream = requests.post(
                f"{self.ollama_url}/api/chat",
                json={
                    "model": model_cfg.get("ollama_model", "story-llm"),
                    "messages": payload_messages,
                    "stream": True,
                    "think": bool(model_cfg.get("think", False)),
                    "keep_alive": "15m",
                    "options": opts,
                },
                stream=True,
                timeout=180,
            )
            upstream.raise_for_status()

            for raw_line in upstream.iter_lines(decode_unicode=True):
                if not raw_line:
                    continue
                chunk = json.loads(raw_line)
                token = chunk.get("message", {}).get("content", "")
                done = bool(chunk.get("done"))
                if token:
                    yield json.dumps({"token": token}) + "\n"
                if done:
                    yield json.dumps({"done": True}) + "\n"
                    break
        finally:
            if upstream is not None:
                upstream.close()
