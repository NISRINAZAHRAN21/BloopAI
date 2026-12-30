"""Account-specific local history; never persist search suggestions or grounded links."""
import copy
import json
from uuid import uuid4
from datetime import datetime, timezone, timedelta
from .config import STORAGE, THEMES
from .auto_indexer import atomic_text

PATH = STORAGE / "chats.json"


def blank_chat():
    return {
        "id": uuid4().hex,
        "title": "Obrolan baru",
        "messages": [],
        "pinned": False,
        "date": datetime.now().isoformat(),
    }


def _normalize_profile(raw_profile, default_name="Pengguna"):
    prof = dict(raw_profile) if isinstance(raw_profile, dict) else {}
    name = str(prof.get("name") or default_name).strip() or default_name
    theme = prof.get("theme")
    if theme not in THEMES:
        theme = "Gelap"
    font = prof.get("font")
    if font not in ("Normal", "Besar", "Sangat Besar"):
        font = "Normal"
    prof["name"] = name
    prof["email"] = str(prof.get("email") or "").strip()
    prof["theme"] = theme
    prof["font"] = font
    prof["simple"] = bool(prof.get("simple", False))
    prof["animations"] = bool(prof.get("animations", True))
    return prof


def sanitized_history(value, default_name="Pengguna"):
    """Store grounded text only for the user's history, within retention limit."""
    saved = copy.deepcopy(value) if isinstance(value, dict) else {}
    saved["profile"] = _normalize_profile(saved.get("profile"), default_name=default_name)
    cutoff = datetime.now(timezone.utc) - timedelta(days=729)
    for chat in saved.get("chats", []):
        for m in chat.get("messages", []):
            m.pop("web_suggestions", None)
            if "sources" in m:
                m["sources"] = [s for s in m["sources"] if not s.get("id", "").startswith("W")]
            if m.get("grounded"):
                try:
                    stamp = datetime.fromisoformat(m.get("grounded_at", ""))
                    if stamp.tzinfo is None:
                        stamp = stamp.replace(tzinfo=timezone.utc)
                    expired = stamp < cutoff
                except (ValueError, TypeError):
                    expired = True
                if expired:
                    m["content"] = "Jawaban pencarian web lama telah dihapus. Tanyakan kembali untuk informasi baru."
    return saved


def load(folder=None, name="Pengguna"):
    path = folder / "chats.json" if folder is not None else PATH
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, dict) and isinstance(value.get("chats"), list):
            cleaned = sanitized_history(value, default_name=name)
            if cleaned != value:
                atomic_text(path, json.dumps(cleaned, ensure_ascii=False, indent=2))
            return cleaned
    except (OSError, ValueError):
        pass
    return {
        "profile": _normalize_profile({}, default_name=name),
        "chats": [blank_chat()],
    }


def save(value, folder=None):
    path = folder / "chats.json" if folder is not None else PATH
    path.parent.mkdir(exist_ok=True, parents=True)
    default_name = (
        value.get("profile", {}).get("name")
        if isinstance(value, dict)
        else "Pengguna"
    ) or "Pengguna"
    atomic_text(
        path,
        json.dumps(
            sanitized_history(value, default_name=default_name),
            ensure_ascii=False,
            indent=2,
        ),
    )
