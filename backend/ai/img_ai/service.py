"""Image AI service — manages image model configs and Forge txt2img API calls."""

from __future__ import annotations

import base64
from datetime import datetime
import json
from pathlib import Path
import time

import requests


class ImageAIService:
    """Loads image generation model configs and calls Forge txt2img API."""

    def __init__(self, models_dir: Path, outputs_dir: Path, forge_url: str) -> None:
        self.models_dir = models_dir
        self.outputs_dir = outputs_dir
        self.forge_url = forge_url.rstrip("/")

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
                if model.get("id") == model_id:
                    return model
        if models:
            return models[0]
        return {
            "id": "realistic_vision_v6",
            "name": "Realistic Vision V6.0 FP16",
            "defaults": {
                "sampler_name": "DPM++ 2M Karras",
                "steps": 25,
                "width": 512,
                "height": 512,
                "cfg_scale": 6.5,
                "negative_prompt": "",
            },
        }

    def get_progress(self) -> float:
        try:
            r = requests.get(f"{self.forge_url}/sdapi/v1/progress", timeout=2)
            if r.status_code == 200:
                return float(r.json().get("progress", 0.0))
        except Exception:
            pass
        return 0.0

    def generate(
        self,
        prompt: str,
        model_id: str | None = None,
        negative_prompt: str | None = None,
        steps: int | None = None,
        width: int | None = None,
        height: int | None = None,
        cfg_scale: float | None = None,
        seed: int | None = None,
    ) -> dict:
        model_cfg = self.get_model(model_id)
        defaults = model_cfg.get("defaults", {})

        payload = {
            "prompt": prompt,
            "negative_prompt": (
                negative_prompt
                if negative_prompt is not None
                else defaults.get("negative_prompt", "")
            ),
            "steps": int(steps if steps is not None else defaults.get("steps", 25)),
            "width": int(width if width is not None else defaults.get("width", 512)),
            "height": int(height if height is not None else defaults.get("height", 512)),
            "cfg_scale": float(
                cfg_scale if cfg_scale is not None else defaults.get("cfg_scale", 6.5)
            ),
            "batch_size": 1,
            "sampler_name": defaults.get("sampler_name", "DPM++ 2M Karras"),
            "seed": int(seed if seed is not None else -1),
        }

        self.outputs_dir.mkdir(parents=True, exist_ok=True)
        started = time.time()
        res = requests.post(
            f"{self.forge_url}/sdapi/v1/txt2img", json=payload, timeout=300
        )
        elapsed = round(time.time() - started, 2)

        if res.status_code != 200:
            raise RuntimeError(f"Forge error {res.status_code}: {res.text[:300]}")

        body = res.json()
        images = body.get("images") or []
        if not images:
            raise RuntimeError("Forge returned no image.")

        filename = f"img_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')[:-3]}.png"
        out_path = self.outputs_dir / filename
        out_path.write_bytes(base64.b64decode(images[0]))

        seed_used = payload["seed"]
        try:
            info = json.loads(body.get("info") or "{}")
            if "seed" in info:
                seed_used = info["seed"]
        except Exception:
            pass

        return {
            "image_url": f"/outputs/{filename}",
            "filename": filename,
            "elapsed": elapsed,
            "seed": seed_used,
            "width": payload["width"],
            "height": payload["height"],
        }
