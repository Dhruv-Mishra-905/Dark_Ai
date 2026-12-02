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

MOOD_CHOICES = ("neutral", "love", "happy", "shy", "angry", "sad", "horror", "desire")


def _clamp_int(val: object, default: int = 0) -> int:
    try:
        return max(0, min(100, int(round(float(val)))))
    except (TypeError, ValueError):
        return default


def _infer_initial_meters(relationship_text: str) -> dict:
    low = relationship_text.lower()
    if any(w in low for w in ("girlfriend", "boyfriend", "wife", "husband", "lover", "partner")):
        return {"known": 82, "friendship": 75, "relationship": 78, "desire": 38, "mood": "love"}
    if any(w in low for w in ("crush", "fiance", "romantic")):
        return {"known": 65, "friendship": 60, "relationship": 55, "desire": 25, "mood": "shy"}
    if any(w in low for w in ("best friend", "childhood friend", "close friend", "sister", "brother")):
        return {"known": 85, "friendship": 80, "relationship": 20, "desire": 0, "mood": "happy"}
    if any(w in low for w in ("friend", "classmate", "colleague", "neighbor")):
        return {"known": 55, "friendship": 45, "relationship": 10, "desire": 5, "mood": "neutral"}
    if any(w in low for w in ("enemy", "rival", "hate")):
        return {"known": 50, "friendship": 5, "relationship": 0, "desire": 0, "mood": "angry"}
    return {"known": 5, "friendship": 5, "relationship": 0, "desire": 0, "mood": "neutral"}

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
                "initial_meters": _infer_initial_meters(relationship),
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
        meters: dict | None = None,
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

        if meters and not admin_mode:
            sections.append(
                "BOND & MOOD STATE: "
                f"Known={_clamp_int(meters.get('known'), 5)}/100, "
                f"Friendship={_clamp_int(meters.get('friendship'), 5)}/100, "
                f"Relationship={_clamp_int(meters.get('relationship'), 0)}/100, "
                f"Desire={_clamp_int(meters.get('desire'), 0)}/100, "
                f"Mood={str(meters.get('mood', 'neutral'))}. "
                "Match your emotional distance, trust, warmth, or reluctance to these numbers."
            )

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
        meters: dict | None = None,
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
            character_id,
            system_override,
            messages=messages,
            admin_mode=has_admin_tag,
            meters=meters,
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

    @staticmethod
    def _fallback_mood_guess(messages: list[dict], cur: dict, is_admin: bool) -> dict:
        recent_text = " ".join(m.get("content", "") for m in messages[-2:]).lower()
        mood = cur["mood"]
        dk, df, dr, dd = 4, 2, 0, 0

        if any(w in recent_text for w in ("slap", "door hato", "paagal", "angry", "furious", "shove", "block", "glare")):
            mood = "angry"
            df, dr, dd = -10, -10, -8
        elif any(w in recent_text for w in ("blood", "ghost", "terror", "scream", "monster", "horror", "killer", "shadow", "dark figure")):
            mood = "horror"
            df, dr, dd = -6, -4, -5
        elif any(w in recent_text for w in ("cry", "tears", "sob", "lonely", "heartbreak", "hurt", "sad")):
            mood = "sad"
            df, dr = 2, -2
        elif any(w in recent_text for w in ("kiss", "moan", "desire", "lips", "neck", "breathless", "waist", "intimate", "horny")):
            mood = "desire"
            dk, df, dr, dd = 8, 6, 10, 18
        elif any(w in recent_text for w in ("love", "pyaar", "hug", "embrace", "radiant smile", "blush", "warmly", "cuddle", "heart")):
            mood = "love"
            dk, df, dr, dd = 8, 8, 12, 8
        elif any(w in recent_text for w in ("smile", "laugh", "haha", "happy", "glad", "sweet")):
            mood = "happy"
            dk, df, dr = 6, 8, 4

        mult = 2 if is_admin and mood in ("love", "desire") else 1
        return {
            "mood": mood,
            "known": _clamp_int(cur["known"] + dk * mult, cur["known"]),
            "friendship": _clamp_int(cur["friendship"] + df * mult, cur["friendship"]),
            "relationship": _clamp_int(cur["relationship"] + dr * mult, cur["relationship"]),
            "desire": _clamp_int(cur["desire"] + dd * mult, cur["desire"]),
        }

    def analyze_mood_and_meters(
        self,
        messages: list[dict],
        character_id: str | None = None,
        current_meters: dict | None = None,
        model_id: str | None = None,
    ) -> dict:
        """Evaluate character emotional mood and 0-100 relationship/desire bars."""
        cur_in = current_meters or {}
        cur = {
            "known": _clamp_int(cur_in.get("known"), 5),
            "friendship": _clamp_int(cur_in.get("friendship"), 5),
            "relationship": _clamp_int(cur_in.get("relationship"), 0),
            "desire": _clamp_int(cur_in.get("desire"), 0),
            "mood": str(cur_in.get("mood", "neutral")) if str(cur_in.get("mood", "neutral")) in MOOD_CHOICES else "neutral",
        }
        if not messages:
            return cur

        char = self.get_character(character_id)
        last_user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
        is_admin = bool(re.search(r"\[[^\]]+\]", last_user))

        model_cfg = self.get_model(model_id)
        base_opts = dict(model_cfg.get("options", {}))
        opts = {
            "temperature": 0.15,
            "top_p": 0.8,
            "repeat_penalty": 1.05,
            "num_predict": 100,
            "num_ctx": base_opts.get("num_ctx", 4096),
        }

        recent = messages[-4:]
        transcript = "\n".join(
            f"{'User' if m.get('role') == 'user' else 'AI'}: {m.get('content', '').strip()}"
            for m in recent
        )
        char_rel = (char.get("relationship", "") if char else "")[:200]

        prompt_msgs = [
            {
                "role": "system",
                "content": (
                    "Analyze the AI character's emotional reaction and relationship stats after the latest exchange.\n"
                    f"Allowed moods ONLY: {', '.join(MOOD_CHOICES)}.\n"
                    "Scores (0-100 integers): known (familiarity), friendship (trust/warmth), "
                    "relationship (romantic bond), desire (physical attraction/arousal).\n"
                    "Adjust realistically from the previous scores; if an [admin] command forced love/hug/intimacy, reflect it immediately.\n"
                    'Output ONLY compact JSON, e.g.: {"mood":"love","known":35,"friendship":28,"relationship":30,"desire":20}'
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Character relationship context: {char_rel or 'Stranger / unfolding'}\n"
                    f"Previous stats: {json.dumps(cur)}\n\n"
                    f"Recent messages:\n{transcript}\n\n"
                    "Return updated JSON only:"
                ),
            },
        ]

        try:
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
                timeout=25,
            )
            res.raise_for_status()
            raw = res.json().get("message", {}).get("content", "").strip()
            match = re.search(r"\{[^{}]+\}", raw, re.DOTALL)
            if not match:
                return self._fallback_mood_guess(messages, cur, is_admin)

            parsed = json.loads(match.group(0))
            mood = str(parsed.get("mood", cur["mood"])).strip().lower()
            if mood not in MOOD_CHOICES:
                mood = cur["mood"]

            max_up = 55 if is_admin else 18
            max_down = 30 if is_admin else 22

            def clamp_step(key: str, prev: int) -> int:
                raw_val = _clamp_int(parsed.get(key), prev)
                delta = raw_val - prev
                if delta > max_up:
                    raw_val = prev + max_up
                elif delta < -max_down:
                    raw_val = prev - max_down
                return _clamp_int(raw_val, prev)

            return {
                "mood": mood,
                "known": clamp_step("known", cur["known"]),
                "friendship": clamp_step("friendship", cur["friendship"]),
                "relationship": clamp_step("relationship", cur["relationship"]),
                "desire": clamp_step("desire", cur["desire"]),
            }
        except Exception:
            return self._fallback_mood_guess(messages, cur, is_admin)

    def build_scene_image_prompt(
        self,
        messages: list[dict],
        character_id: str | None = None,
        current_meters: dict | None = None,
        model_id: str | None = None,
    ) -> dict:
        """Synthesize a detailed, artifact-free Stable Diffusion prompt from the active scenario."""
        char = self.get_character(character_id)
        persona_name, gender = _infer_persona(char, messages)
        mood = str((current_meters or {}).get("mood", "neutral"))

        char_details = ""
        if char and char.get("has_content"):
            char_details = " | ".join(
                part for part in [char.get("name", ""), char.get("bio", ""), char.get("relationship", "")] if part
            )

        # Preserve initial scene setup + latest turns so time-of-day & setting never get lost
        recent_slice = messages[-8:]
        if messages and recent_slice and messages[0] is not recent_slice[0]:
            context_msgs = [messages[0]] + recent_slice
        else:
            context_msgs = recent_slice

        recent_lines = []
        for m in context_msgs:
            role = "User" if m.get("role") == "user" else (persona_name or "Girl/Character")
            recent_lines.append(f"{role}: {m.get('content', '').strip()}")
        transcript = "\n".join(recent_lines)
        full_lower = transcript.lower()

        is_night = any(
            w in full_lower
            for w in ("night", "11:30 pm", "midnight", "streetlight", "streetlamp", "raat", "late evening", "dark street")
        )
        desire_val = _clamp_int((current_meters or {}).get("desire"), 0)
        explicit_nsfw = desire_val >= 75 or any(
            w in full_lower for w in ("nude", "naked", "topless", "undress", "lingerie", "bra ", "panties")
        )
        is_hugging = any(
            w in full_lower
            for w in ("hug", "embrace", "arms around", "against his chest", "against your chest", "in your arms", "holding hands")
        )

        subject_hint = "young Indian woman in her early 20s" if gender == "female" else (
            "young Indian man in his early 20s" if gender == "male" else "expressive adult character in their early 20s"
        )

        fallback_actions = " ".join(re.findall(r"\*([^*]+)\*", transcript)[-3:]).strip()
        fallback_prefix = "2 people, 1boy and 1girl embracing warmly, " if is_hugging else (
            f"1{'girl' if gender == 'female' else 'boy' if gender == 'male' else 'person'}, {subject_hint}, "
        )
        lighting_default = "night scene, dark 11:30 PM city street, glowing warm amber streetlight, night sky, " if is_night else "cinematic moody lighting, "
        clothes_default = "" if explicit_nsfw else "fully dressed in modest casual jacket over sweater top and dark jeans, "

        fallback_prompt = (
            f"{fallback_prefix}{lighting_default}{clothes_default}"
            f"{fallback_actions or 'standing under a dim amber streetlight'}, "
            f"mood {mood}, expressive eyes, coherent hands and fingers, "
            "shallow depth of field, DSLR 50mm lens, 8k uhd, photorealistic, sharp focus"
        )

        negative_prompt = (
            "(worst quality, low quality, normal quality:1.4), deformed, mutated hands, extra fingers, "
            "missing fingers, fused fingers, poorly drawn hands, extra arms, extra legs, extra limbs, "
            "missing limb, floating limbs, disconnected limbs, malformed anatomy, disfigured face, "
            "asymmetric eyes, cross-eyed, cloned face, duplicate person, ugly, long neck, blurry, "
            "out of focus, text, watermark, signature, logo, cropped head, anime, cartoon, 3d render, plastic skin"
        )
        if not explicit_nsfw:
            negative_prompt += (
                ", nsfw, nude, naked, topless, cleavage, underwear, panties, bra, bikini, shirtless, "
                "revealing clothes, bare legs, extra leg, fused bodies, merged limbs"
            )
        if is_night:
            negative_prompt += ", daylight, sunny, blue sky, sunlight, bright sky, daytime"

        model_cfg = self.get_model(model_id)
        base_opts = dict(model_cfg.get("options", {}))
        opts = {
            "temperature": 0.2,
            "top_p": 0.85,
            "repeat_penalty": 1.08,
            "num_predict": 220,
            "num_ctx": base_opts.get("num_ctx", 4096),
        }

        prompt_msgs = [
            {
                "role": "system",
                "content": (
                    "You convert a roleplay chat scene into an EXACT, zero-mistake Stable Diffusion photorealistic prompt.\n"
                    "RULES:\n"
                    "1. Describe ONLY visible elements in crisp English comma-separated photographic phrases (ZERO dialogue, ZERO Hindi words, ZERO quotes).\n"
                    "2. Use 'waist-up medium shot' framing (never weird cropped lower legs) so faces, expressions, arms, and hands stay crisp and natural.\n"
                    "3. NEVER write 'solo 1girl' when two people are hugging/holding hands/embracing—write '2 people, 1boy and 1girl embracing, aspect landscape' instead! Use 'solo 1girl' and 'portrait' ONLY when one person is shown alone.\n"
                    "4. NEVER use vague words like 'realistic clothing'. Name clean modest upper garments (e.g. 'wearing a dark denim jacket over a knit sweater') unless explicitly stated otherwise.\n"
                    "5. Preserve exact time of day & setting (e.g. 'pitch dark night street under a glowing amber streetlight' when night).\n"
                    '6. Output ONLY valid JSON: {"prompt":"...","aspect":"portrait|landscape|square","caption":"short 1-sentence scene summary"}'
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Character bio/gender: {char_details or subject_hint}\n"
                    f"Current mood: {mood}\n"
                    f"Interaction hugging/couple: {is_hugging} | Night setting: {is_night}\n"
                    f"Scene transcript:\n{transcript}\n\n"
                    "Generate exact Stable Diffusion JSON:"
                ),
            },
        ]

        prompt_text = fallback_prompt
        aspect = "landscape" if is_hugging else "portrait"
        caption = f"Scene visualization ({mood})"

        try:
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
                timeout=35,
            )
            res.raise_for_status()
            raw = res.json().get("message", {}).get("content", "").strip()
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                cand = str(parsed.get("prompt", "")).strip()
                cand = re.sub(r'["*\n\r]+', " ", cand).strip()
                if len(cand) >= 20:
                    prompt_text = cand
                cand_aspect = str(parsed.get("aspect", "portrait")).strip().lower()
                if cand_aspect in ("portrait", "landscape", "square"):
                    aspect = cand_aspect
                cand_cap = str(parsed.get("caption", "")).strip()
                if cand_cap:
                    caption = cand_cap[:140]
        except Exception:
            pass

        # Deterministic post-guards so SD never gets contradictory tags or skips night/clothes
        low_p = prompt_text.lower()
        is_couple_shot = is_hugging or any(
            w in low_p for w in ("hug", "embrace", "couple", "1boy and 1girl", "each other", "holding hands")
        )
        if is_couple_shot:
            prompt_text = re.sub(r"\bsolo\s*1girl\b", "2 people, 1boy and 1girl", prompt_text, flags=re.IGNORECASE)
            prompt_text = re.sub(r"\bsolo\b", "2 people", prompt_text, flags=re.IGNORECASE)
            if aspect == "portrait":
                aspect = "landscape"

        if is_night and not re.search(r"\bnight|midnight|dark\b", prompt_text[:80], re.IGNORECASE):
            prompt_text = f"night scene, dark night sky, dim warm streetlight glow, {prompt_text}"

        if not explicit_nsfw:
            prompt_text = re.sub(r"\brealistic clothing\b", "modest casual jacket over long-sleeve sweater", prompt_text, flags=re.IGNORECASE)
            if not re.search(r"\b(jacket|coat|shirt|top|sweater|hoodie|dress|kurti|saree|jeans|trousers)\b", prompt_text, re.IGNORECASE):
                prompt_text = f"{prompt_text.rstrip(', ')}, fully dressed in casual dark jacket and sweater"
        if "waist-up" not in prompt_text.lower() and "upper body" not in prompt_text.lower():
            prompt_text = f"waist-up medium shot, {prompt_text}"

        quality_tail = (
            "photorealistic, raw photo, 8k uhd, dslr 50mm f/1.8, sharp focus, "
            "detailed expressive eyes, natural skin texture, coherent anatomy, natural hands"
        )
        if "photorealistic" not in prompt_text.lower():
            prompt_text = f"{prompt_text.rstrip(', ')}, {quality_tail}"

        size_map = {
            "portrait": (512, 768),
            "landscape": (768, 512),
            "square": (512, 512),
        }
        width, height = size_map[aspect]

        return {
            "prompt": prompt_text,
            "negative_prompt": negative_prompt,
            "width": width,
            "height": height,
            "steps": 30,
            "cfg_scale": 6.5,
            "caption": caption,
        }
