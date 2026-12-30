"""Store unchanged source vectors; commit a manifest only after an index is written."""
import hashlib
import json
import re
from pathlib import Path
import uuid
from datetime import datetime, timezone
import numpy as np
from filelock import FileLock
from .config import DATA, STORAGE, E5, MAX_FILE
from .loaders import EXTENSIONS, load_file, load_url, safe_url
from .text_processing import chunk
from .vector_store import VectorStore, embed_passages

MANIFEST = STORAGE / "manifest.json"
URLS = DATA / "daftar_situs.txt"


def atomic_text(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(path)
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise


class Indexer:
    def __init__(self, data, storage, manifest_path=None, url_path=None):
        self.data = Path(data)
        self.storage = Path(storage)
        self.manifest_path = Path(manifest_path) if manifest_path else self.storage / "manifest.json"
        self.url_path = Path(url_path) if url_path else self.data / "daftar_situs.txt"

    def urls(self):
        if not self.url_path.exists():
            return []
        return list(
            dict.fromkeys(
                s.strip()
                for s in self.url_path.read_text(encoding="utf-8-sig").splitlines()
                if s.strip() and not s.lstrip().startswith("#")
            )
        )[:100]

    def files(self):
        if not self.data.exists():
            return []
        base = self.data.resolve()
        return sorted(
            p
            for p in self.data.rglob("*")
            if p.is_file()
            and not p.is_symlink()
            and p.suffix.lower() in EXTENSIONS
            and p.name not in (self.url_path.name, "daftar_situs.example.txt")
            and p.resolve().is_relative_to(base)
        )[:200]

    def inventory(self):
        return [("file:" + p.relative_to(self.data).as_posix(), p.name) for p in self.files()] + [
            ("url:" + u, u) for u in self.urls()
        ]

    def manifest(self):
        try:
            data = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def add_urls(self, new):
        good = [u.strip() for u in new if u.strip() and safe_url(u.strip())]
        bad = [u for u in new if u.strip() and not safe_url(u.strip())]
        merged = dict.fromkeys(self.urls() + good)
        atomic_text(self.url_path, "\n".join(merged) + ("\n" if merged else ""))
        return bad

    def remove(self, source):
        if source.startswith("file:"):
            p = (self.data / source[5:]).resolve()
            if p not in [f.resolve() for f in self.files()]:
                raise ValueError("Sumber tidak ditemukan.")
            p.unlink()
        elif source.startswith("url:"):
            remaining = [u for u in self.urls() if u != source[4:]]
            atomic_text(self.url_path, "\n".join(remaining) + ("\n" if remaining else ""))
        else:
            raise ValueError("Sumber tidak valid.")

    def sync(self, force=False):
        self.data.mkdir(parents=True, exist_ok=True)
        self.storage.mkdir(parents=True, exist_ok=True)
        with FileLock(str(self.storage / "index.lock"), timeout=180):
            items = {}
            for p in self.files():
                key = "file:" + p.relative_to(self.data).as_posix()
                size = p.stat().st_size
                stamp = str(size)
                if size <= MAX_FILE:
                    stamp = hashlib.sha256(p.read_bytes()).hexdigest()
                items[key] = stamp
            for u in self.urls():
                items["url:" + u] = u

            prior = self.manifest()
            signature = E5 + "|e5-v3-500-50-mean-window"
            old_records = prior.get("records", [])
            old = VectorStore()
            compatible = prior.get("signature") == signature and isinstance(old_records, list)
            if compatible:
                try:
                    index_name = prior.get("index", "")
                    if old_records and not re.fullmatch(r"index-[a-f0-9]{32}\.faiss", index_name):
                        raise ValueError("Manifest rusak.")
                    if old_records:
                        old = VectorStore.load(old_records, self.storage / index_name)
                except (OSError, ValueError, RuntimeError):
                    compatible = False

            if compatible and not force and prior.get("items") == items:
                return old, prior

            records = []
            matrices = []
            errors = {}
            reused = 0
            learned = 0
            old_entries = prior.get("entries", {}) if compatible else {}
            entries = {}

            for source, stamp in items.items():
                previous = old_entries.get(source, {}) if isinstance(old_entries, dict) else {}
                start = previous.get("start", -1)
                count = previous.get("count", 0)
                if (
                    not force
                    and previous.get("stamp") == stamp
                    and isinstance(start, int)
                    and isinstance(count, int)
                    and count > 0
                    and old.index is not None
                    and start >= 0
                    and start + count <= old.count
                ):
                    entries[source] = {"start": len(records), "count": count, "stamp": stamp}
                    records.extend(old.records[start : start + count])
                    matrices.append(old.index.reconstruct_n(start, count))
                    reused += 1
                    continue
                try:
                    if source.startswith("file:"):
                        sections = load_file(self.data / source[5:])
                    else:
                        sections = load_url(source[4:])
                    parts = chunk([{**r, "source_key": source} for r in sections])
                    if not parts:
                        raise ValueError("Sumber kosong.")
                    matrix = embed_passages([r["text"] for r in parts])
                    entries[source] = {"start": len(records), "count": len(parts), "stamp": stamp}
                    records.extend(parts)
                    matrices.append(matrix)
                    learned += 1
                except Exception as e:
                    errors[source] = str(e)[:300]

            # Do not cache a transient embedding failure as an empty successful index.
            if errors and not records and items:
                prior_errors = {"errors": errors, "learned": learned, "reused": reused, "records": []}
                return VectorStore(), prior_errors

            store = VectorStore.build(records, np.concatenate(matrices) if matrices else None)
            name = f"index-{uuid.uuid4().hex}.faiss" if records else ""
            if records:
                store.save(self.storage / name)
            state = {
                "signature": signature,
                "items": items,
                "entries": entries,
                "records": records,
                "errors": errors,
                "index": name,
                "learned": learned,
                "reused": reused,
                "built_at": datetime.now(timezone.utc).isoformat(),
            }
            atomic_text(self.manifest_path, json.dumps(state, ensure_ascii=False))
            if name:
                for p in self.storage.glob("index-*.faiss"):
                    if p.name != name:
                        try:
                            p.unlink()
                        except OSError:
                            pass
            return store, state


# Standalone prebuild_index.py only. Running sessions create an Indexer per account.
def sync(force=False):
    return Indexer(DATA, STORAGE, MANIFEST, URLS).sync(force)


def inventory():
    return Indexer(DATA, STORAGE, MANIFEST, URLS).inventory()


def manifest():
    return Indexer(DATA, STORAGE, MANIFEST, URLS).manifest()
