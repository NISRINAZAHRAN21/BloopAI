"""Check the packaged artwork, animated welcome and missing-media behavior."""
from pathlib import Path

from PIL import Image
from src import ui
from src.config import ASSETS, FRIENDS


def test_packaged_media(monkeypatch):
    monkeypatch.setattr(ui, "_media_url", lambda path, mime: path.name)
    rendered = []
    monkeypatch.setattr(ui.st, "html", rendered.append)
    ui.hero()
    assert "bloop-idle-row" in rendered[-1]
    for name in ("shini", "arin", "nini", "ami"):
        sprite = ASSETS / "idle" / f"{name}_idle.png"
        assert sprite.name in rendered[-1]
        with Image.open(sprite) as img:
            assert img.mode == "RGBA"
    ui.loading(FRIENDS)
    assert "bloop-loading-inline" in rendered[-1]
    assert rendered[-1].count("bounce-frame") == len(FRIENDS)
    for name in FRIENDS:
        portrait = Path(ui.avatar(name))
        assert portrait == ASSETS / "gambar" / f"{name.title()}_3D.png"
        with Image.open(portrait) as img:
            img.verify()
        video = ui._loading_mascot(name, True)
        assert video.index(f"{name.title()}_Loading.webm") < video.index(f"{name.title()}_Loading.mp4")
        assert "autoplay muted loop playsinline" in video
    ui.hero(animate=False)
    assert ".gif" not in rendered[-1] and rendered[-1].count("friend-portrait") == 4
    ui.loading(["AMI"], animate=False)
    assert "Ami_3D.png" in rendered[-1] and "<video" not in rendered[-1]


def test_missing_media(monkeypatch, tmp_path):
    monkeypatch.setattr(ui, "ASSETS", tmp_path)
    monkeypatch.setattr(ui, "_media_url", lambda path, mime: path.name)
    rendered = []
    monkeypatch.setattr(ui.st, "html", rendered.append)
    ui.hero()
    assert "friends-cluster" in rendered[-1]
    assert ui.avatar("unknown") is None
    assert Path(ui.avatar("NINI")) == tmp_path / "nini.png"
    assert ui._loading_mascot("NINI", True).startswith("<img")
    (tmp_path / "video").mkdir()
    (tmp_path / "video" / "Nini_Loading.mp4").touch()
    video = ui._loading_mascot("NINI", True)
    assert "Nini_Loading.mp4" in video and "webm" not in video
