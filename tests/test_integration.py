"""Use a real local E5/FAISS index. No Gemini key needed."""
import pytest
import numpy as np
from src import auto_indexer
from src.vector_store import VectorStore
from src.rag_engine import use_search

def test_search_selection():
    assert not use_search("aku sedih hari ini","Otomatis")
    assert use_search("siapa presiden sekarang?","Otomatis")
    assert use_search("skor pertandingan","Otomatis")
    assert not use_search("berita terbaru","Mati")

@pytest.mark.integration
def test_real_index_and_manifest(tmp_path,monkeypatch):
    data=tmp_path/"data"; storage=tmp_path/"storage"
    data.mkdir(); storage.mkdir()
    monkeypatch.setattr(auto_indexer,"DATA",data)
    monkeypatch.setattr(auto_indexer,"STORAGE",storage)
    monkeypatch.setattr(auto_indexer,"MANIFEST",storage/"manifest.json")
    monkeypatch.setattr(auto_indexer,"URLS",data/"daftar_situs.txt")
    (data/"rutinitas.md").write_text("Rutinitas pagi antara lain sarapan dan minum air sebelum berangkat kuliah.",encoding="utf-8")
    (data/"sejarah.md").write_text("Majapahit adalah kerajaan Hindu-Buddha di Nusantara dengan pusat kekuasaan di Jawa Timur.",encoding="utf-8")
    store,m=auto_indexer.sync()
    assert store.count==2 and m["learned"]==2
    res=store.search("Apa kegiatan rutinitas pagi?")
    assert res[0]["source"]=="rutinitas.md"
    store2,m2=auto_indexer.sync()
    assert m2["index"]==m["index"]
    (data/"tambahan.txt").write_text("Ikan hidup di air dan menggunakan insang untuk bernapas.",encoding="utf-8")
    store3,m3=auto_indexer.sync()
    assert store3.count==3 and m3["reused"]==2 and m3["learned"]==1
    # Removing a source removes the vectors without re-embedding remaining records.
    (data/"sejarah.md").unlink()
    store4,m4=auto_indexer.sync()
    assert store4.count==2 and m4["reused"]==2
    assert all(r["source"]!="sejarah.md" for r in store4.records)
