"""Use the official Indonesian calendar before consulting a later-year feed."""
from datetime import datetime, timezone, timedelta
from functools import lru_cache
import json
from urllib.request import urlopen
from .config import ASSETS

WIB = timezone(timedelta(hours=7))
CAL = json.loads((ASSETS/"kalender.json").read_text(encoding="utf-8"))

@lru_cache(maxsize=8)
def remote_label(key, hour):
    try:
        with urlopen(CAL["feed"], timeout=3) as response:
            entry = json.loads(response.read(512000)).get(key,{}).get("summary","").casefold()
        if entry:
            return next((label for marker,label in CAL["matches"].items() if marker in entry),"Selamat liburan")
    except (OSError,ValueError,AttributeError,TypeError):
        pass
    return ""

def greeting(name="", now=None):
    current=(now or datetime.now(WIB)).astimezone(WIB)
    day=current.date().isoformat()
    label=CAL["events"].get(day) or CAL["fixed"].get(day[5:])
    if not label and (day in CAL["leave"] or any(start<=day<=end for start,end in CAL["breaks"])):
        label="Selamat liburan"
    if not label and current.year not in CAL["verified"]:
        label=remote_label(day,current.hour)
    return (label or "Selamat datang") + (", "+name.strip().upper() if name.strip() else "")+"!"
