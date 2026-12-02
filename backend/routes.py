"""Flask HTTP routes connecting frontend UI with Chat AI, Image AI, and lifecycle manager."""

from __future__ import annotations

import json
import time

from flask import (
    Blueprint,
    Response,
    jsonify,
    request,
    send_from_directory,
    stream_with_context,
)

from backend import config
from backend.ai.chat_ai.service import ChatAIService
from backend.ai.img_ai.service import ImageAIService
from backend.manager import BackendManager


def create_api_blueprint(
    manager: BackendManager,
    chat_service: ChatAIService,
    img_service: ImageAIService,
) -> Blueprint:
    bp = Blueprint("api", __name__)

    @bp.get("/")
    def index():
        return send_from_directory(config.FRONTEND_DIR, "index.html")

    @bp.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @bp.get("/api/meta")
    def api_meta():
        return jsonify({
            "chat_models": chat_service.list_models(),
            "characters": chat_service.list_characters(),
            "img_models": img_service.list_models(),
        })

    @bp.post("/api/characters")
    def api_save_character():
        data = request.get_json(silent=True) or {}
        try:
            saved = chat_service.save_character(
                name=data.get("name", ""),
                bio=data.get("bio", ""),
                behavior=data.get("behavior", ""),
                relationship=data.get("relationship", ""),
                talk_style=data.get("talk_style", ""),
                char_id=data.get("char_id") or None,
            )
            return jsonify({
                "character": saved,
                "characters": chat_service.list_characters(),
            }), 201
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @bp.delete("/api/characters/<char_id>")
    def api_delete_character(char_id: str):
        try:
            chat_service.delete_character(char_id)
            return jsonify({"characters": chat_service.list_characters()})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @bp.get("/api/status")
    def api_status():
        return jsonify(manager.get_status())

    @bp.post("/api/mode")
    def api_mode():
        data = request.get_json(silent=True) or {}
        mode = data.get("mode", "none")
        model_id = data.get("model_id")
        try:
            return jsonify(manager.switch_mode(mode, model_id=model_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/chat")
    def api_chat():
        data = request.get_json(silent=True) or {}
        messages = data.get("messages") or []
        if not messages:
            return jsonify({"error": "Messages cannot be empty."}), 400

        model_id = data.get("model_id")
        character_id = data.get("character_id")
        system_override = data.get("system_prompt", "")
        temperature = data.get("temperature")
        num_predict = data.get("num_predict")
        action = data.get("action", "send")
        meters = data.get("meters")

        try:
            manager.ensure_chat_ready_sync(model_id)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

        def generate():
            try:
                with manager.lock:
                    if manager.active_mode == "chat":
                        manager.state = "ready"
                        manager.detail = (
                            f"Only {manager.active_chat_model} is running in background."
                        )
                yield from chat_service.stream_chat(
                    messages=messages,
                    model_id=model_id,
                    character_id=character_id,
                    system_override=system_override,
                    temperature=temperature,
                    num_predict=num_predict,
                    action=action,
                    meters=meters,
                )
            except Exception as exc:
                with manager.lock:
                    manager.state = "idle"
                yield json.dumps({"error": str(exc)}) + "\n"

        return Response(
            stream_with_context(generate()),
            mimetype="application/x-ndjson",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @bp.post("/api/chat/suggest")
    def api_chat_suggest():
        data = request.get_json(silent=True) or {}
        messages = data.get("messages") or []
        model_id = data.get("model_id")
        try:
            manager.ensure_chat_ready_sync(model_id)
            suggestions = chat_service.suggest_next_replies(
                messages=messages,
                model_id=model_id,
            )
            return jsonify({"suggestions": suggestions})
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @bp.post("/api/chat/mood")
    def api_chat_mood():
        data = request.get_json(silent=True) or {}
        messages = data.get("messages") or []
        character_id = data.get("character_id")
        meters = data.get("meters") or {}
        model_id = data.get("model_id")
        try:
            manager.ensure_chat_ready_sync(model_id)
            updated = chat_service.analyze_mood_and_meters(
                messages=messages,
                character_id=character_id,
                current_meters=meters,
                model_id=model_id,
            )
            return jsonify(updated)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @bp.post("/api/chat/scene-prompt")
    def api_chat_scene_prompt():
        data = request.get_json(silent=True) or {}
        messages = data.get("messages") or []
        if not messages:
            return jsonify({"error": "Start a scene first before creating a scene image."}), 400
        character_id = data.get("character_id")
        meters = data.get("meters") or {}
        model_id = data.get("model_id")
        try:
            manager.ensure_chat_ready_sync(model_id)
            spec = chat_service.build_scene_image_prompt(
                messages=messages,
                character_id=character_id,
                current_meters=meters,
                model_id=model_id,
            )
            return jsonify(spec)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @bp.get("/api/image/progress")
    def api_image_progress():
        if not manager.is_forge_up():
            return jsonify({"progress": 0.0})
        return jsonify({"progress": img_service.get_progress()})

    @bp.post("/api/image/generate")
    def api_image_generate():
        data = request.get_json(silent=True) or {}
        prompt = (data.get("prompt") or "").strip()
        if not prompt:
            return jsonify({"error": "Prompt cannot be empty."}), 400

        status = manager.switch_mode("image")
        if status.get("state") == "starting":
            deadline = time.time() + 180
            while time.time() < deadline:
                cur = manager.get_status()
                if cur["state"] == "ready":
                    break
                if cur["state"] == "error":
                    return jsonify({"error": cur["detail"]}), 500
                time.sleep(0.8)
            else:
                return jsonify({"error": "Timed out waiting for Forge to start."}), 504
        elif status.get("state") == "error":
            return jsonify({"error": status["detail"]}), 500

        try:
            result = img_service.generate(
                prompt=prompt,
                model_id=data.get("model_id"),
                negative_prompt=data.get("negative_prompt"),
                steps=data.get("steps"),
                width=data.get("width"),
                height=data.get("height"),
                cfg_scale=data.get("cfg_scale"),
                seed=data.get("seed"),
            )
            return jsonify(result)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 502

    @bp.get("/outputs/<path:filename>")
    def serve_output(filename: str):
        return send_from_directory(config.OUTPUTS_DIR, filename)

    return bp
