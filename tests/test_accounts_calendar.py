from datetime import datetime, timezone
from pathlib import Path
import secrets
import pytest
from src import accounts, chat_history, images, ui
from src.auto_indexer import Indexer
from src.config import ASSETS
from src.calendar_id import greeting, WIB

@pytest.mark.parametrize("day,label",[
    ("2026-12-25","Selamat Natal"),("2026-12-30","Selamat liburan"),
    ("2027-01-01","Selamat Tahun Baru"),("2027-01-04","Selamat datang"),
    ("2027-02-06","Selamat Tahun Baru Imlek"),("2026-02-17","Selamat Tahun Baru Imlek"),
    ("2027-03-10","Eid Mubarak"),("2027-03-11","Eid Mubarak"),
    ("2027-03-12","Selamat liburan"),("2026-03-21","Eid Mubarak"),
    ("2027-05-17","Selamat Iduladha"),("2027-07-11","Selamat datang")])
def test_greetings(day,label):
    t=datetime.fromisoformat(day).replace(tzinfo=WIB)
    assert greeting("Rara",t)==label+", RARA!"
    assert greeting("",t)==label+"!"

def test_rollover():
    assert greeting("A",datetime(2026,12,24,17,0,tzinfo=timezone.utc))=="Selamat Natal, A!"
    assert greeting("B",datetime(2026,12,24,16,59,tzinfo=timezone.utc))=="Selamat liburan, B!"

def test_accounts_do_not_share_files(tmp_path,monkeypatch):
    monkeypatch.setattr(accounts,"ACCOUNTS",tmp_path/"users.sqlite3")
    pw=secrets.token_urlsafe(22)
    a=accounts.register("satu","Eka",pw)
    b=accounts.register("dua","Eka",secrets.token_urlsafe(22))
    assert a.root!=b.root
    assert accounts.login("SATU",pw)==a
    with pytest.raises(ValueError):accounts.login("dua",pw)
    with pytest.raises(ValueError):accounts.register("Satu","Dua",pw)
    assert pw.encode() not in accounts.ACCOUNTS.read_bytes()
    db=chat_history.load(a.root,a.name)
    db["chats"][0]["messages"].append({"content":"privat"})
    chat_history.save(db,a.root)
    assert not chat_history.load(b.root,b.name)["chats"][0]["messages"]
    ia=Indexer(a.root/"data",a.root); ib=Indexer(b.root/"data",b.root)
    ia.data.mkdir()
    (ia.data/"file.txt").write_text("contoh")
    ia.manifest_path.write_text('{"items":{"file:file.txt":"x"}}')
    assert ia.inventory() and ia.manifest() and not ib.inventory() and not ib.manifest()
    saved=images.save_image((ASSETS/"mascot_master.webp").read_bytes(),a.root)
    assert images.load_image(saved,a.root) and images.load_image(saved,b.root) is None

def test_real_login_and_logout(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(accounts,"ACCOUNTS",tmp_path/"users.sqlite3")
    pw=secrets.token_urlsafe(22)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    assert not app.exception and not app.chat_input
    app.segmented_control(key="flow").set_value("Daftar").run()
    app.text_input(key="reg_display").set_value("Anisa")
    app.text_input(key="login_username").set_value("anisa")
    app.text_input(key="login_password").set_value(pw)
    app.text_input(key="reg_confirm").set_value(pw)
    app.button(key="submit_account").click().run()
    assert not app.exception and len(app.chat_input)==1
    assert app.session_state["database"]["profile"]["name"]=="Anisa"
    assert "ANISA!" in " ".join(e.proto.body for e in app.get("html"))
    app.segmented_control(key="panel").set_value("Tugas").run()
    app.text_input(key="task_text").set_value("Baca catatan")
    app.button(key="add_task").click().run()
    assert not app.exception and app.session_state["database"]["tasks"][0]["text"]=="Baca catatan"
    app.segmented_control(key="panel").set_value("Obrolan").run()
    assert len(app.chat_input)==1
    app.button(key="sign_out").click().run()
    assert not app.exception and not app.chat_input and "database" not in app.session_state
    app.text_input(key="login_username").set_value("anisa")
    app.text_input(key="login_password").set_value(pw)
    app.button(key="submit_account").click().run()
    assert not app.exception and app.session_state["account"].name=="Anisa"
    assert app.session_state["database"]["tasks"][0]["text"]=="Baca catatan"
