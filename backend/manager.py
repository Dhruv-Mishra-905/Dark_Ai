"""Background AI engine manager ensuring exclusive Chat vs Image Gen execution."""

from __future__ import annotations

from collections import deque
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

import requests

from backend import config
from backend.ai.chat_ai.service import ChatAIService


def _win_no_window_flag() -> int:
    if os.name == "nt":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def _terminate_process_tree(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=_win_no_window_flag(),
                timeout=8,
            )
        else:
            proc.terminate()
            proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _find_ollama_bin() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found
    candidate = Path.home() / "AppData" / "Local" / "Programs" / "Ollama" / "ollama.exe"
    if candidate.exists():
        return str(candidate)
    return None


class BackendManager:
    """Coordinates exclusive GPU/background lifecycle between Chat AI and Image AI."""

    def __init__(self, chat_service: ChatAIService) -> None:
        self.chat_service = chat_service
        self.lock = threading.RLock()
        self.active_mode = "none"  # "none" | "chat" | "image"
        self.state = "idle"        # "idle" | "starting" | "ready" | "error"
        self.detail = "Choose Chat or Image Gen to start."
        self.active_chat_model = config.DEFAULT_OLLAMA_MODEL
        self.epoch = 0

        self.ollama_proc: subprocess.Popen | None = None
        self.forge_proc: subprocess.Popen | None = None
        self.forge_logs: deque[str] = deque(maxlen=40)

    def is_ollama_up(self) -> bool:
        try:
            r = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=1.5)
            return r.status_code == 200
        except Exception:
            return False

    def get_ollama_ps(self) -> list[dict]:
        try:
            r = requests.get(f"{config.OLLAMA_URL}/api/ps", timeout=1.5)
            if r.status_code == 200:
                return r.json().get("models", [])
        except Exception:
            pass
        return []

    def is_forge_up(self) -> bool:
        try:
            r = requests.get(f"{config.FORGE_URL}/sdapi/v1/sd-models", timeout=1.5)
            return r.status_code == 200
        except Exception:
            return False

    def _unload_ollama_models(self) -> None:
        if self.is_ollama_up():
            for model in self.get_ollama_ps():
                name = model.get("name") or model.get("model")
                if not name:
                    continue
                try:
                    requests.post(
                        f"{config.OLLAMA_URL}/api/chat",
                        json={"model": name, "keep_alive": 0},
                        timeout=8,
                    )
                except Exception:
                    pass
        if self.ollama_proc is not None:
            _terminate_process_tree(self.ollama_proc)
            self.ollama_proc = None

    def _stop_forge(self) -> None:
        if self.forge_proc is not None:
            _terminate_process_tree(self.forge_proc)
            self.forge_proc = None
        elif self.is_forge_up():
            try:
                requests.post(f"{config.FORGE_URL}/sdapi/v1/unload-checkpoint", timeout=4)
            except Exception:
                pass

    def ensure_ollama_running(self) -> None:
        if self.is_ollama_up():
            return
        if not config.should_manage_local_processes():
            raise RuntimeError(f"Ollama API is unreachable at {config.OLLAMA_URL}.")
        ollama_bin = _find_ollama_bin()
        if not ollama_bin:
            raise RuntimeError("Ollama executable not found. Please install or launch Ollama.")
        self.ollama_proc = subprocess.Popen(
            [ollama_bin, "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_win_no_window_flag(),
        )
        deadline = time.time() + 20
        while time.time() < deadline:
            if self.is_ollama_up():
                return
            if self.ollama_proc.poll() is not None:
                raise RuntimeError("Ollama server exited unexpectedly while starting.")
            time.sleep(0.4)
        raise RuntimeError(f"Timed out waiting for Ollama server at {config.OLLAMA_URL}.")

    def ensure_chat_model_exists(self, model_id: str | None = None) -> str:
        model_cfg = self.chat_service.get_model(model_id)
        ollama_name = model_cfg.get("ollama_model", config.DEFAULT_OLLAMA_MODEL)

        r = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=5)
        r.raise_for_status()
        names = {m.get("name", "") for m in r.json().get("models", [])}
        if ollama_name in names or f"{ollama_name}:latest" in names:
            return ollama_name

        rel_modelfile = model_cfg.get("modelfile_path")
        modelfile_path = (config.BASE_DIR / rel_modelfile) if rel_modelfile else None
        if modelfile_path and modelfile_path.exists() and config.should_manage_local_processes():
            ollama_bin = _find_ollama_bin()
            if ollama_bin:
                res = subprocess.run(
                    [ollama_bin, "create", ollama_name, "-f", str(modelfile_path)],
                    capture_output=True,
                    text=True,
                    creationflags=_win_no_window_flag(),
                    timeout=120,
                )
                if res.returncode == 0:
                    return ollama_name
                raise RuntimeError(f"Failed to create '{ollama_name}': {res.stderr.strip()}")

        raise RuntimeError(f"Ollama model '{ollama_name}' is not available.")

    def _start_chat_worker(self, epoch: int, model_id: str | None) -> None:
        try:
            self.ensure_ollama_running()
            with self.lock:
                if epoch != self.epoch:
                    return
                self.detail = "Checking chat model..."
            ollama_name = self.ensure_chat_model_exists(model_id)
            model_cfg = self.chat_service.get_model(model_id)
            num_ctx = model_cfg.get("options", {}).get("num_ctx", 4096)
            with self.lock:
                if epoch != self.epoch:
                    return
                self.active_chat_model = ollama_name
                self.detail = f"Loading {ollama_name} into memory..."
            r = requests.post(
                f"{config.OLLAMA_URL}/api/chat",
                json={
                    "model": ollama_name,
                    "messages": [],
                    "keep_alive": "30m",
                    "options": {"num_ctx": num_ctx},
                },
                timeout=90,
            )
            r.raise_for_status()
            with self.lock:
                if epoch != self.epoch:
                    return
                self.state = "ready"
                self.detail = f"Only {ollama_name} is running in background."
        except Exception as exc:
            with self.lock:
                if epoch != self.epoch:
                    return
                self.state = "error"
                self.detail = f"Chat startup failed: {exc}"

    def _drain_forge_logs(self, proc: subprocess.Popen) -> None:
        if proc.stdout is None:
            return
        try:
            for line in iter(proc.stdout.readline, ""):
                cleaned = line.rstrip()
                if cleaned:
                    self.forge_logs.append(cleaned)
        except Exception:
            pass

    def _start_image_worker(self, epoch: int) -> None:
        try:
            if not self.is_forge_up():
                if not config.should_manage_local_processes() or not config.FORGE_PYTHON.exists():
                    raise RuntimeError(
                        f"Forge API is unreachable at {config.FORGE_URL}."
                    )

                env = os.environ.copy()
                system_dir = config.FORGE_DIR / "system"
                env["PATH"] = (
                    f"{system_dir / 'git' / 'bin'};"
                    f"{system_dir / 'python'};"
                    f"{system_dir / 'python' / 'Scripts'};"
                    f"{env.get('PATH', '')}"
                )
                env["PY_LIBS"] = (
                    f"{system_dir / 'python' / 'Scripts' / 'Lib'};"
                    f"{system_dir / 'python' / 'Scripts' / 'Lib' / 'site-packages'}"
                )
                env["PY_PIP"] = str(system_dir / "python" / "Scripts")
                env["SKIP_VENV"] = "1"
                env["TRANSFORMERS_CACHE"] = str(system_dir / "transformers-cache")

                with self.lock:
                    if epoch != self.epoch:
                        return
                    self.forge_logs.clear()
                    proc = subprocess.Popen(
                        [
                            str(config.FORGE_PYTHON),
                            "launch.py",
                            "--nowebui",
                            "--port",
                            str(config.FORGE_PORT),
                            "--skip-prepare-environment",
                        ],
                        cwd=str(config.FORGE_WEBUI_DIR),
                        env=env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        errors="replace",
                        creationflags=_win_no_window_flag(),
                    )
                    self.forge_proc = proc

                threading.Thread(
                    target=self._drain_forge_logs, args=(proc,), daemon=True
                ).start()

                deadline = time.time() + 180
                while time.time() < deadline:
                    with self.lock:
                        if epoch != self.epoch:
                            return
                        proc_ref = self.forge_proc
                    if proc_ref is not None and proc_ref.poll() is not None:
                        tail = " | ".join(list(self.forge_logs)[-4:])
                        raise RuntimeError(
                            f"Forge exited (code {proc_ref.returncode}). {tail}".strip()
                        )
                    if self.is_forge_up():
                        break
                    time.sleep(0.8)
                else:
                    raise RuntimeError(f"Timed out waiting for Forge API at {config.FORGE_URL}.")

            with self.lock:
                if epoch != self.epoch:
                    return
                self.state = "ready"
                self.detail = "Only Forge Image Gen is running in background."
        except Exception as exc:
            with self.lock:
                if epoch != self.epoch:
                    return
                self.state = "error"
                self.detail = f"Image Gen startup failed: {exc}"

    def switch_mode(self, target_mode: str, model_id: str | None = None) -> dict:
        if target_mode not in ("none", "chat", "image"):
            raise ValueError(f"Unsupported mode: {target_mode}")

        with self.lock:
            if (
                target_mode == self.active_mode
                and self.state in ("starting", "ready")
                and (model_id is None or model_id == self.active_chat_model)
            ):
                return self.get_status()

            self.epoch += 1
            epoch = self.epoch
            self.active_mode = target_mode

            if target_mode == "none":
                self.state = "idle"
                self.detail = "All background models stopped."
                self._stop_forge()
                self._unload_ollama_models()
                return self.get_status()

            if target_mode == "chat":
                if config.EXCLUSIVE_MODE:
                    self._stop_forge()
                self.state = "starting"
                self.detail = "Stopping Image Gen and starting Chat AI..."
                threading.Thread(
                    target=self._start_chat_worker, args=(epoch, model_id), daemon=True
                ).start()
                return self.get_status()

            # target_mode == "image"
            if config.EXCLUSIVE_MODE:
                self._unload_ollama_models()
            self.state = "starting"
            self.detail = "Unloaded Chat AI; starting Forge Image Gen..."
            threading.Thread(
                target=self._start_image_worker, args=(epoch,), daemon=True
            ).start()
            return self.get_status()

    def ensure_chat_ready_sync(self, model_id: str | None = None) -> None:
        model_cfg = self.chat_service.get_model(model_id)
        target_name = model_cfg.get("ollama_model", config.DEFAULT_OLLAMA_MODEL)
        with self.lock:
            if (
                self.active_mode == "chat"
                and self.state == "ready"
                and self.active_chat_model == target_name
            ):
                return
            if self.active_mode != "chat":
                if config.EXCLUSIVE_MODE:
                    self._stop_forge()
                self.active_mode = "chat"
                self.state = "starting"
                self.detail = "Switching to Chat AI..."
                self.epoch += 1
        self.ensure_ollama_running()
        ollama_name = self.ensure_chat_model_exists(model_id)
        with self.lock:
            self.active_chat_model = ollama_name

    def get_status(self) -> dict:
        with self.lock:
            loaded = self.get_ollama_ps()
            chat_loaded = len(loaded) > 0
            chat_vram_mb = round(sum(m.get("size_vram", 0) for m in loaded) / (1024 * 1024))
            forge_alive = (
                self.forge_proc is not None and self.forge_proc.poll() is None
            ) or self.is_forge_up()

            return {
                "active_mode": self.active_mode,
                "state": self.state,
                "detail": self.detail,
                "chat_running": chat_loaded,
                "chat_vram_mb": chat_vram_mb,
                "forge_running": forge_alive,
                "forge_log_tail": list(self.forge_logs)[-6:],
            }

    def shutdown(self) -> None:
        with self.lock:
            self.epoch += 1
            self.active_mode = "none"
            self._stop_forge()
            self._unload_ollama_models()
