"""Account-specific local history; never persist search suggestions or grounded links."""
import copy
import json
from uuid import uuid4
from datetime import datetime,timezone,timedelta
from .config import STORAGE
from .auto_indexer import atomic_text
PATH=STORAGE/"chats.json"

def blank_chat():
    return {"id":uuid4().hex,"title":"Obrolan baru","messages":[],"pinned":False,"date":datetime.now().isoformat()}

def sanitized_history(value):
    """Store grounded text only for the user's history, within retention limit."""
    saved=copy.deepcopy(value)
    cutoff=datetime.now(timezone.utc)-timedelta(days=729)
    for chat in saved.get("chats",[]):
        for m in chat.get("messages",[]):
            m.pop("web_suggestions",None)
            if "sources" in m:
                m["sources"]=[s for s in m["sources"] if not s.get("id","").startswith("W")]
            if m.get("grounded"):
                try:
                    stamp=datetime.fromisoformat(m.get("grounded_at",""))
                    expired=stamp<cutoff
                except (ValueError,TypeError):
                    expired=True
                if expired:
                    m["content"]="Jawaban pencarian web lama telah dihapus. Tanyakan kembali untuk informasi baru."
    return saved

def load(folder=None, name="Pengguna"):
    path=folder/"chats.json" if folder is not None else PATH
    try:
        value=json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value,dict) and isinstance(value.get("chats"),list):
            cleaned=sanitized_history(value)
            if cleaned!=value:atomic_text(path,json.dumps(cleaned,ensure_ascii=False))
            return cleaned
    except (OSError,ValueError):
        pass
    return {"profile":{"name":name,"theme":"Gelap","font":"Normal","simple":False},"chats":[blank_chat()]}

def save(value,folder=None):
    path=folder/"chats.json" if folder is not None else PATH
    path.parent.mkdir(exist_ok=True,parents=True)
    atomic_text(path,json.dumps(sanitized_history(value),ensure_ascii=False))
