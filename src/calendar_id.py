"""Use the official Indonesian calendar before consulting a later-year feed."""
from datetime import datetime, timezone, timedelta
from functools import lru_cache
import json
from urllib.parse import urlparse
from urllib.request import urlopen
from .config import ASSETS

WIB = timezone(timedelta(hours=7))


def _load_calendar() -> dict:
    path = ASSETS / "kalender.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    return {
        "feed": str(data.get("feed") or "").strip(),
        "matches": data.get("matches") if isinstance(data.get("matches"), dict) else {},
        "events": data.get("events") if isinstance(data.get("events"), dict) else {},
        "fixed": data.get("fixed") if isinstance(data.get("fixed"), dict) else {},
        "leave": set(data.get("leave") or ()),
        "breaks": [
            tuple(pair)
            for pair in (data.get("breaks") or ())
            if isinstance(pair, (list, tuple)) and len(pair) == 2
        ],
        "verified": set(data.get("verified") or ()),
    }


CAL = _load_calendar()


def _is_safe_feed_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


@lru_cache(maxsize=16)
def remote_label(key: str, _bucket: int = 0) -> str:
    feed_url = CAL["feed"]
    if not _is_safe_feed_url(feed_url):
        return ""
    try:
        with urlopen(feed_url, timeout=3) as response:
            payload = json.loads(response.read(512000).decode("utf-8", errors="replace"))
        if not isinstance(payload, dict):
            return ""
        entry = payload.get(key, {})
        summary = entry.get("summary", "").casefold() if isinstance(entry, dict) else ""
        if summary:
            for marker, label in CAL["matches"].items():
                if str(marker).casefold() in summary:
                    return str(label)
            return "Selamat liburan"
    except (OSError, ValueError, AttributeError, TypeError):
        return ""
    return ""


def _format_name(name: str) -> str:
    cleaned = " ".join((name or "").split())
    if not cleaned:
        return ""
    if len(cleaned) > 28:
        cleaned = cleaned[:27].rstrip() + "…"
    return cleaned.title() if cleaned.isupper() or cleaned.islower() else cleaned


def greeting(name: str = "", now=None) -> str:
    current = (now or datetime.now(WIB)).astimezone(WIB)
    day = current.date().isoformat()
    label = CAL["events"].get(day) or CAL["fixed"].get(day[5:])
    if not label and (
        day in CAL["leave"] or any(start <= day <= end for start, end in CAL["breaks"])
    ):
        label = "Selamat liburan"
    if not label and current.year not in CAL["verified"]:
        label = remote_label(day, current.hour // 6)
    base = str(label or "Selamat datang").strip()
    display_name = _format_name(name)
    return f"{base}, {display_name}!" if display_name else f"{base}!"
