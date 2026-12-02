"""
Local AI Studio — Application Entry Point
=========================================
Connects frontend/, backend/, and backend/ai/ (chat_ai + img_ai) into one
deployable web server.

Run locally:
    py -3 D:\\AI\\app.py

Deploy (WSGI, single worker with threads so mode state stays consistent):
    gunicorn -w 1 --threads 8 -b 0.0.0.0:5000 app:app
"""

from __future__ import annotations

import atexit
import signal
import socket
import sys

sys.dont_write_bytecode = True

from flask import Flask, jsonify, request
from werkzeug.middleware.proxy_fix import ProxyFix

from backend import config
from backend.ai.chat_ai.service import ChatAIService
from backend.ai.img_ai.service import ImageAIService
from backend.manager import BackendManager
from backend.routes import create_api_blueprint


def create_app() -> tuple[Flask, BackendManager]:
    chat_service = ChatAIService(
        models_dir=config.CHAT_MODELS_DIR,
        characters_dir=config.CHAT_CHARS_DIR,
        ollama_url=config.OLLAMA_URL,
    )
    img_service = ImageAIService(
        models_dir=config.IMG_MODELS_DIR,
        outputs_dir=config.OUTPUTS_DIR,
        forge_url=config.FORGE_URL,
    )
    manager = BackendManager(chat_service=chat_service)

    flask_app = Flask(
        __name__,
        static_folder=str(config.FRONTEND_DIR),
        static_url_path="",
    )
    flask_app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    if config.TRUST_PROXY:
        flask_app.wsgi_app = ProxyFix(
            flask_app.wsgi_app, x_for=1, x_proto=1, x_host=1
        )

    @flask_app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": f"API route not found: {request.path}"}), 404
        return err

    @flask_app.errorhandler(405)
    def handle_405(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Method not allowed."}), 405
        return err

    @flask_app.errorhandler(500)
    def handle_500(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error."}), 500
        return err

    flask_app.register_blueprint(
        create_api_blueprint(manager=manager, chat_service=chat_service, img_service=img_service)
    )
    return flask_app, manager


app, manager = create_app()


def _cleanup(*_args) -> None:
    manager.shutdown()


atexit.register(_cleanup)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, lambda *a: (_cleanup(), sys.exit(0)))
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *a: (_cleanup(), sys.exit(0)))

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if probe.connect_ex((config.HOST, config.PORT)) == 0:
            print(
                f"ERROR: Port {config.PORT} on {config.HOST} is already in use.\n"
                "Stop the older app.py terminal (Ctrl+C) first, or set PORT=5001."
            )
            sys.exit(1)

    print("=" * 60)
    print("  Local AI Studio")
    print(f"  Open in browser: http://{config.HOST}:{config.PORT}")
    print("  Press Ctrl+C to stop server and unload background models.")
    print("=" * 60)
    app.run(
        host=config.HOST,
        port=config.PORT,
        debug=False,
        threaded=True,
        use_reloader=False,
    )
