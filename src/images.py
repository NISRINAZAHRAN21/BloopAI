"""Validate images through Pillow, strip metadata and prepare limited-size JPEGs for Gemini."""
from pathlib import Path
from PIL import Image, ImageOps
import io
import hashlib
from .config import STORAGE, MAX_IMAGE
def prepare(raw):
    if len(raw)>MAX_IMAGE:
        raise ValueError("Ukuran gambar maksimal 6 MB.")
    with Image.open(io.BytesIO(raw)) as im:
        if im.width*im.height>24_000_000: raise ValueError("Resolusi gambar terlalu besar.")
        if im.format not in {"PNG","JPEG","WEBP"}: raise ValueError("Gunakan PNG, JPG atau WEBP.")
        im=ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1800,1800))
        out=io.BytesIO()
        im.save(out,"JPEG",quality=90)
    return out.getvalue()

def save_image(raw,storage=STORAGE):
    body=prepare(raw)
    folder=storage/"media"; folder.mkdir(parents=True,exist_ok=True)
    name=hashlib.sha256(body).hexdigest()+".jpg"
    (folder/name).write_bytes(body)
    return name

def load_image(name,storage=STORAGE):
    import re
    if not isinstance(name,str) or not re.fullmatch(r"[a-f0-9]{64}\.jpg",name): return None
    path=storage/"media"/name
    return path.read_bytes() if path.is_file() else None
