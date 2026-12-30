"""Streamlit widget smoke test. Writes only to pytest temporary storage."""
from pathlib import Path
from src import accounts,auto_indexer,config
from src.vector_store import VectorStore

def test_app_controls_and_local_calculation(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(accounts,"ACCOUNTS",tmp_path/"users.sqlite3")
    monkeypatch.setattr(auto_indexer.Indexer,"sync",lambda self,force=False:(VectorStore(),{}))
    monkeypatch.setattr(auto_indexer.Indexer,"inventory",lambda self:[])
    monkeypatch.setattr(auto_indexer.Indexer,"manifest",lambda self:{})
    monkeypatch.setattr(config,"KEY","")
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=40)
    app.session_state["account"]=accounts.Account("a"*32,"Dara")
    app.run()
    assert not app.exception
    app.button(key="mode_AMI").click().run()
    assert app.session_state["mode"]=="AMI"
    app.selectbox(key="theme_pick").select("Terang").run()
    assert app.session_state["database"]["profile"]["theme"]=="Terang"
    app.selectbox(key="friends").select("all").run()
    assert app.session_state["friends"]=="all"
    app.chat_input[0].set_value("20% dari 150.000").run()
    assert not app.exception
    last=app.session_state["database"]["chats"][0]["messages"][-1]
    assert last["calculation"]["result"]=="30000"
    assert last["role"]=="assistant"

def test_academic_scope_widget(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(accounts,"ACCOUNTS",tmp_path/"users.sqlite3")
    monkeypatch.setattr(auto_indexer.Indexer,"sync",lambda self,force=False:(VectorStore(),{}))
    monkeypatch.setattr(auto_indexer.Indexer,"inventory",lambda self:[("file:pedoman.pdf","pedoman.pdf"),("file:rutin.md","rutin.md")])
    monkeypatch.setattr(auto_indexer.Indexer,"manifest",lambda self:{})
    monkeypatch.setattr(config,"KEY","")
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=40)
    app.session_state["account"]=accounts.Account("a"*32,"Dara")
    app.run()
    app.toggle(key="docs_only").set_value(True).run()
    assert not app.exception and app.session_state["docs_only"]
    assert app.multiselect(key="academic_pdf").options==["pedoman.pdf"]
    assert app.multiselect(key="academic_pdf").value==["file:pedoman.pdf"]
    app.chat_input[0].set_value("ikan nafas dengan apa").run()
    assert not app.exception
    msg=app.session_state["database"]["chats"][0]["messages"][-1]
    assert "belum ditemukan" in msg["content"]
