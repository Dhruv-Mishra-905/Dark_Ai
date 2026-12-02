# Dark AI — Local AI Studio

Simple web app with two modes (**Chat** and **Image Gen**). Only the active AI runs in the background so your GPU VRAM stays free.

## Project Structure

```text
app.py                              # Main entry point (connects frontend + backend)
requirements.txt                    # Python dependencies
README.md                           # This guide
frontend/
  index.html                        # Web UI layout
  styles.css                        # Light/dark styles
  app.js                            # UI interactions & streaming client
backend/
  config.py                         # Settings & environment variables
  manager.py                        # Exclusive Chat vs Image Gen background manager
  routes.py                         # API endpoints
  ai/
    chat_ai/
      models/                       # Chat model configs, Modelfile, and GGUF model
      characters/                   # Roleplay characters (bio.txt, behavior.txt, relationship.txt, talk_style.txt)
      service.py                    # Chat streaming service
    img_ai/
      models/                       # Image model JSON configs
      outputs/                      # Generated PNG images
      Forge/                        # Local Stable Diffusion Forge runtime (Image AI only)
      service.py                    # Forge image generation service
```

## Run Locally

```powershell
pip install -r requirements.txt
py -3 app.py
```

Open **http://127.0.0.1:5000** in your browser.

> Note: Large model weights (`*.gguf`, `*.safetensors`) and the local `backend/ai/img_ai/Forge/` runtime are excluded from Git via `.gitignore` because they exceed GitHub's 100 MB file limit.

## Add a Roleplay Character

- Click **Create Character** in the navbar (or `+` next to the Character picker) to enter **Name**, **Bio**, **Behaviour**, **Relationship**, and **Talk Style** directly from the web UI, **or**:
1. Copy `backend/ai/chat_ai/characters/example_character/` and rename it to your character's name.
2. Edit `bio.txt`, `behavior.txt`, `relationship.txt`, and `talk_style.txt` (lines starting with `#` are ignored).
3. Refresh the web page and pick the character from the **Character** dropdown.

## Deployment Notes

- Install dependencies: `pip install -r requirements.txt`
- Run with Gunicorn (keep `-w 1` with `--threads` so background mode state stays shared):
  ```bash
  gunicorn -w 1 --threads 8 -b 0.0.0.0:5000 app:app
  ```
- Environment variables (optional):
  - `HOST` (default `127.0.0.1`), `PORT` (default `5000`)
  - `OLLAMA_URL` (default `http://127.0.0.1:11434`)
  - `FORGE_URL` (default `http://127.0.0.1:7860`)
  - `MANAGE_LOCAL_PROCESSES` (`auto` / `true` / `false`) — set `false` when pointing to remote GPU containers
  - `EXCLUSIVE_MODE` (`true` / `false`) — unload inactive model when switching modes
  - `TRUST_PROXY` (`true` / `false`) — enable behind Nginx/reverse proxy
  - `AI_OUTPUTS_DIR` — custom folder for generated images
- Health check endpoint: `GET /health`
