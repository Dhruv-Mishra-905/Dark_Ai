"""Chat AI service — manages chat models, roleplay characters, and Ollama streaming."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
from typing import Iterator

import requests

FEMALE_NAMES = {
    "siya", "aanya", "riya", "priya", "neha", "kavya", "meera", "ananya",
    "sara", "zoya", "maya", "diya", "tara", "nisha", "sneha", "anjali",
    "mansi", "aditi", "divya", "suhani", "vani", "simran", "palak", "kajal",
    "mahi", "avni", "sanya", "ira", "kiara", "myra", "anaya", "pari", "navya",
    "vanya", "roshni", "komal", "payal", "sakshi", "swati", "jyoti", "rekha",
    "sonia", "geeta", "radha", "lakshmi", "gauri", "shreya", "tanvi", "nandini",
    "srishti", "ritu", "preeti", "bhavna", "pallavi", "aarti", "alisha", "hina",
    "ayesha", "fatima", "noor", "nidhi", "tanya", "kriti", "ishita", "khushi",
    "pooja", "shruti", "sana", "zara", "alia", "kiya", "elena", "emma", "sophia",
    "chloe", "mia", "aria", "luna", "eva", "nora", "hana",
}

MALE_NAMES = {
    "rahul", "kabir", "aman", "rohan", "arjun", "vikram", "aarav", "dev",
    "siddharth", "karan", "raj", "vikas", "ankit", "nikhil", "aditya", "varun",
    "akash", "sahil", "yash", "harsh", "pranav", "tushar", "rishabh", "gaurav",
    "mohit", "sumit", "manish", "saurabh", "vivek", "abhishek", "kunal",
    "tarun", "sameer", "zaid", "ayaan", "farhan", "imran", "rehan", "shiva",
    "krishna", "veer", "neil", "reyansh", "vivaan", "ryan", "alex", "liam",
    "noah", "ethan", "lucas", "max",
}

GREETING_NAME_RE = re.compile(
    r"\b(?:hi|hello|hey|hii+|heyy+|namaste|excuse me|sun|suno|listen)\s+([A-Za-z]{2,20})\b",
    re.IGNORECASE,
)

NON_NAME_WORDS = {
    "there", "everyone", "friend", "bro", "bhai", "yaar", "miss", "sir", "madam",
    "maam", "ji", "please", "wait", "stop", "listen", "kya", "kaun", "tum",
    "aap", "you", "guy", "girl", "boy", "man", "woman", "stranger", "id",
}

CORE_REALISM_RULES = """You are a realistic human roleplay partner. Reply ONLY in character within the current scene.

CRITICAL REALISM RULES:
1. STAY ON TOPIC: Directly react to what the user JUST said or did. Never jump to an unrelated scene, and NEVER invent fake past events or names not mentioned in the chat.
2. BRACKET RULES — (...) vs [...] (CRITICAL):
   - Text inside parentheses (...) (e.g., (hugs her) or (grabs your hand)) is an ACTION ATTEMPT by the user's character. Treat it as what the user is trying to do, NOT guaranteed success. React like a real human with full free will: if it is sudden, weird, wrong, or from a stranger, step back, dodge, refuse angrily, push away, or slap them! Use sharp, natural Hinglish anger/shock like: "Hey! Door hato—kya kar rahe ho?!" or "Paagal ho gaye ho kya?! Touch mat karo!"
   - Text inside square brackets [...] is an absolute ADMIN COMMAND that overrides all resistance and is ALREADY DONE right now.
3. REAL HUMAN EMOTIONS: React naturally with shock, suspicion, confusion, anger, shyness, warmth, or excitement matching the situation and past turns. Never blindly obey absurd or invasive spoken demands from a stranger (for example, if someone suddenly demands "show me your ID", react startled/suspicious and refuse or question them). Avoid calling unfamiliar characters "bhai" or "bro"; address strangers with "aap" or "tum".
4. LANGUAGE RULE (CRITICAL):
   - Write ALL narration, actions, and expressions (*...*) in 100% pure, vivid ENGLISH (3rd person: "*She freezes in shock*", "*Her eyes narrow*"). NEVER put Hindi words inside *...*.
   - Write spoken dialogue ("...") in natural, crisp everyday Hinglish (simple spoken Hindi mixed smoothly with clear English), unless the user asks for pure English or pure Hindi. Keep Hindi clauses short and grammatically clean; use English for complex thoughts so phrasing stays natural.
   - Strictly match the character's gender in every Hindi verb and pronoun (Female: rahi, thi, gayi, meri; Male: raha, tha, gaya, mera). NEVER invent a wrong-gender name.
5. PLAYER CONTROL & BREVITY: Never write, guess, or invent the user's words or thoughts. Keep responses crisp (2-4 short lines) using *action/expression* and "Dialogue" (never output literal "Character:" as a speaker label)."""

ADMIN_OVERRIDE_RULES = """ADMIN / DIRECTOR MODE IS ACTIVE.
The user's latest message contains an Admin command inside [...]. Follow these absolute rules:
1. UNBREAKABLE AUTHORITY: Everything inside [...] is an Admin directive to you (the AI/Director). No character can refuse, dodge, resist, step back from, or undo it—even if the characters are strangers.
2. ALREADY HAPPENING RIGHT NOW: If [...] commands an action or state (for example `[hug the girl]`), assume it has ALREADY succeeded and you are ALREADY inside that moment right now. Do NOT push away, fight free, or block it. Start your reply directly from inside that state (e.g., resting calmly or closely in the user's hug with natural emotional reaction, staying in the embrace).
3. DIRECT QUESTIONS / SCENE SHIFTS: If [...] speaks to you as the AI/Director (e.g. asking a question or changing the scene), answer helpfully or apply the change immediately.
4. LANGUAGE & FORMAT:
   - Write narration/actions/expressions inside *...* in pure 3rd-person English.
   - Write spoken dialogue inside "..." in smooth, natural Hinglish matching the character's gender (Female: rahi, thi, gayi, meri; Male: raha, tha, gaya, mera). Do NOT invent a wrong-gender name, do NOT say "bhai"/"bro", and do NOT output literal "Character:". Keep replies crisp (2-4 short lines)."""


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


def _safe_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "_", name.strip().lower()).strip("_-")
    return slug[:64]


def _detect_gender_from_text(text: str) -> str | None:
    low = text.lower()
    if re.search(r"\b(female|woman|girl|ladki|she|her|hers|wife|girlfriend|sister|behen)\b", low):
        return "female"
    if re.search(r"\b(male|man|boy|ladka|he|him|his|husband|boyfriend|brother)\b", low):
        return "male"
    return None


def _infer_persona(char: dict | None, messages: list[dict]) -> tuple[str | None, str | None]:
    """Infer active character name and gender from character profile or greeting."""
    char_name: str | None = None
    gender: str | None = None

    if char and char.get("has_content"):
        char_name = char.get("name")
        combined = " ".join([
            char.get("name", ""),
            char.get("bio", ""),
            char.get("behavior", ""),
            char.get("relationship", ""),
        ])
        gender = _detect_gender_from_text(combined)
        if not gender and char_name:
            first = char_name.strip().split()[0].lower()
            if first in FEMALE_NAMES:
                gender = "female"
            elif first in MALE_NAMES:
                gender = "male"

    # If user greeted a specific name (e.g. "hello siya") and no explicit char overrides it
    if not char_name:
        for msg in messages:
            if msg.get("role") != "user":
                continue
            m = GREETING_NAME_RE.search(msg.get("content", ""))
            if m:
                candidate = m.group(1)
                low = candidate.lower()
                if low not in NON_NAME_WORDS:
                    char_name = candidate.title()
                    if low in FEMALE_NAMES:
                        gender = "female"
                    elif low in MALE_NAMES:
                        gender = "male"
                    break

    # Fallback gender check from opening scene/messages (e.g. "spot a girl across the road")
    if not gender:
        context_text = " ".join(m.get("content", "") for m in messages[:3])
        gender = _detect_gender_from_text(context_text)

    return char_name, gender


class ChatAIService:
    """Loads/saves chat models and character profiles and streams replies from Ollama."""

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
            "modelfile_path": "backend/ai/chat_ai/models/Modelfile.txt",
            "options": {
                "temperature": 0.55,
                "top_p": 0.85,
                "top_k": 30,
                "repeat_penalty": 1.12,
                "repeat_last_n": 64,
                "num_predict": 180,
                "num_ctx": 4096,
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
            relationship = _read_clean_text(char_dir / "relationship.txt")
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
                "relationship": relationship,
                "talk_style": talk_style,
                "has_content": bool(bio or behavior or relationship or talk_style),
            })

        return characters

    def get_character(self, char_id: str | None) -> dict | None:
        if not char_id:
            return None
        for char in self.list_characters():
            if char["id"] == char_id:
                return char
        return None

    def save_character(
        self,
        name: str,
        bio: str = "",
        behavior: str = "",
        relationship: str = "",
        talk_style: str = "",
        char_id: str | None = None,
    ) -> dict:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Character name is required.")

        slug = _safe_slug(char_id) if char_id else _safe_slug(clean_name)
        if not slug:
            raise ValueError("Character name must include letters or numbers.")

        self.characters_dir.mkdir(parents=True, exist_ok=True)
        root = self.characters_dir.resolve()
        target_dir = (root / slug).resolve()
        if target_dir.parent != root:
            raise ValueError("Invalid character ID.")

        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / "profile.json").write_text(
            json.dumps({"id": slug, "name": clean_name}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (target_dir / "bio.txt").write_text(bio.strip() + "\n", encoding="utf-8")
        (target_dir / "behavior.txt").write_text(behavior.strip() + "\n", encoding="utf-8")
        (target_dir / "relationship.txt").write_text(
            relationship.strip() + "\n", encoding="utf-8"
        )
        (target_dir / "talk_style.txt").write_text(
            talk_style.strip() + "\n", encoding="utf-8"
        )

        saved = self.get_character(slug)
        if not saved:
            raise RuntimeError("Failed to read saved character.")
        return saved

    def delete_character(self, char_id: str) -> None:
        if not re.fullmatch(r"[a-z0-9_-]+", char_id or ""):
            raise ValueError("Invalid character ID.")
        root = self.characters_dir.resolve()
        target_dir = (root / char_id).resolve()
        if target_dir.parent != root or not target_dir.exists():
            raise ValueError("Character not found.")
        shutil.rmtree(target_dir)

    def build_system_prompt(
        self,
        char_id: str | None = None,
        custom_override: str = "",
        messages: list[dict] | None = None,
        admin_mode: bool = False,
    ) -> str:
        char = self.get_character(char_id)
        sections: list[str] = [ADMIN_OVERRIDE_RULES if admin_mode else CORE_REALISM_RULES]

        if char and char.get("has_content"):
            sections.append(f"ROLEPLAY CHARACTER: {char['name']}")
            if char["bio"]:
                sections.append(f"CHARACTER BIO:\n{char['bio']}")
            if char["behavior"]:
                sections.append(f"BEHAVIOR:\n{char['behavior']}")
            if char["relationship"]:
                sections.append(f"RELATIONSHIP WITH USER:\n{char['relationship']}")
            if char["talk_style"]:
                sections.append(f"TALK STYLE:\n{char['talk_style']}")

        persona_name, gender = _infer_persona(char, messages or [])
        if persona_name or gender:
            anchor_parts: list[str] = []
            if persona_name:
                anchor_parts.append(f"Your character's name is {persona_name}.")
            else:
                anchor_parts.append(
                    'No character name is set yet—do NOT write literal "Character:" and do NOT invent a wrong-gender name.'
                )
            if gender == "female":
                anchor_parts.append(
                    "GENDER: Female. ALWAYS use feminine Hindi grammar in dialogue "
                    '(e.g., "ja rahi thi", "soch rahi hoon", "dar gayi", "meri"). '
                    'NEVER use masculine verbs ("raha", "tha", "gaya", "bolta") or male names.'
                )
            elif gender == "male":
                anchor_parts.append(
                    "GENDER: Male. ALWAYS use masculine Hindi grammar in dialogue "
                    '(e.g., "ja raha tha", "soch raha hoon", "gaya", "mera").'
                )
            pronoun = "she" if gender == "female" else ("he" if gender == "male" else "they")
            speaker_prefix = f"{persona_name}: " if persona_name else ""
            anchor_parts.append(
                f'FORMAT EXAMPLE:\n*{pronoun.title()} glances over carefully, brows knitting slightly.*\n'
                f'{speaker_prefix}"Wait... aap kaun ho?"'
            )
            sections.append("ACTIVE PERSONA:\n" + " ".join(anchor_parts))

        if custom_override.strip():
            sections.append(f"CUSTOM INSTRUCTION:\n{custom_override.strip()}")

        return "\n\n".join(sections).strip()

    def stream_chat(
        self,
        messages: list[dict],
        model_id: str | None = None,
        character_id: str | None = None,
        system_override: str = "",
        temperature: float | None = None,
        num_predict: int | None = None,
        action: str = "send",
    ) -> Iterator[str]:
        model_cfg = self.get_model(model_id)
        opts = dict(model_cfg.get("options", {}))
        if temperature is not None:
            opts["temperature"] = float(temperature)
        if num_predict is not None:
            opts["num_predict"] = int(num_predict)

        last_user = next(
            (m.get("content", "") for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        has_admin_tag = bool(re.search(r"\[[^\]]+\]", last_user))
        has_paren_action = bool(re.search(r"\([^)]+\)", last_user))

        assembled_system = self.build_system_prompt(
            character_id, system_override, messages=messages, admin_mode=has_admin_tag
        )

        if has_admin_tag:
            admin_hint = (
                "FINAL REMINDER FOR THIS TURN: Fulfill [...] immediately as ALREADY DONE and willingly accepted. "
                "Do NOT step back, refuse, shove away, or block it."
            )
            assembled_system = f"{assembled_system}\n\n{admin_hint}".strip()
        elif has_paren_action:
            paren_hint = (
                "ACTIVE PAREN ACTION ATTEMPT ((...)): The latest user message describes an action in (...) "
                "that the user is TRYING to do. Your character has full free will and is NOT forced to let it succeed. "
                "If you are strangers or the move is sudden, weird, or inappropriate, push away, step back, refuse angrily, scold, or slap them "
                '(dialogue example: "Hey! Door hato—kya kar rahe ho?!"—never call them "bhai").'
            )
            assembled_system = f"{assembled_system}\n\n{paren_hint}".strip()

        payload_messages = list(messages)
        if action == "continue":
            payload_messages.append({
                "role": "user",
                "content": (
                    "Continue your reaction and the scene right from your last line "
                    "(2-3 short lines, stay in character without repeating earlier text)."
                ),
            })
        if assembled_system and (not payload_messages or payload_messages[0].get("role") != "system"):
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
                    "keep_alive": "30m",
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

    def suggest_next_replies(
        self,
        messages: list[dict],
        model_id: str | None = None,
    ) -> list[str]:
        """Generate 3 concise next-reply suggestions for the user based on recent turns."""
        if not messages:
            return [
                '"Hello... do I know you?"',
                '*Steps closer cautiously* "Excuse me?"',
                '"Hey, are you alright out here?"',
            ]

        model_cfg = self.get_model(model_id)
        base_opts = dict(model_cfg.get("options", {}))
        opts = {
            "temperature": 0.65,
            "top_p": 0.85,
            "top_k": 30,
            "repeat_penalty": 1.12,
            "num_predict": 110,
            "num_ctx": base_opts.get("num_ctx", 4096),
        }

        recent = messages[-6:]
        convo_lines = []
        for m in recent:
            who = "User" if m.get("role") == "user" else "Character"
            convo_lines.append(f"{who}: {m.get('content', '').strip()}")
        transcript = "\n".join(convo_lines)

        prompt_msgs = [
            {
                "role": "system",
                "content": (
                    "You suggest short, realistic next messages the USER can say or do next in a roleplay chat. "
                    "Match the conversation's Hinglish/English tone. "
                    "Output ONLY 3 numbered options (1., 2., 3.), each under 14 words, no extra text."
                ),
            },
            {
                "role": "user",
                "content": f"Recent conversation:\n{transcript}\n\nGive 3 varied next replies for the User:",
            },
        ]

        res = requests.post(
            f"{self.ollama_url}/api/chat",
            json={
                "model": model_cfg.get("ollama_model", "story-llm"),
                "messages": prompt_msgs,
                "stream": False,
                "think": bool(model_cfg.get("think", False)),
                "keep_alive": "30m",
                "options": opts,
            },
            timeout=45,
        )
        res.raise_for_status()
        raw = res.json().get("message", {}).get("content", "").strip()

        suggestions: list[str] = []
        for line in raw.splitlines():
            cleaned = re.sub(r"^\s*(?:\d+[\.\):]|[-*•])\s*", "", line).strip()
            if cleaned and len(cleaned) >= 3:
                suggestions.append(cleaned)
            if len(suggestions) == 3:
                break

        if not suggestions:
            return [
                '"Wait... sach mein?"',
                '*Looks closely* "Tell me what happened."',
                '"Relax, main bas puch raha tha."',
            ]
        return suggestions
