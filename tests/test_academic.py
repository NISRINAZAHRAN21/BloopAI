"""Report acceptance tests. The PDF is synthetic, never a real campus policy."""
import base64
import json
import shutil
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from src import auto_indexer
from src.config import ASSETS,FRIENDS,MODES
from src.images import prepare
from src.loaders import load_file
from src.vector_store import VectorStore
from src.rag_engine import answer,use_search
from src.chat_history import sanitized_history

PDF=Path(__file__).parent/"fixtures"/"pedoman_simulasi.pdf"
def response(messages,insufficient=False,steps=None):
    return NS(status="completed",output_text=json.dumps({"messages":messages,"insufficient_evidence":insufficient}),steps=steps or [])
def factory(make,recorded):
    class Mock:
        def create(self,**kw):
            recorded.append(kw)
            from google.genai import interactions
            request={k:v for k,v in kw.items() if k!="timeout"}
            interactions.CreateModelInteraction.model_validate(request)
            return make(kw)
    return lambda key:NS(interactions=Mock())

@pytest.mark.parametrize("q",[
    "ikan nafas dengan apa",
    "ikan bernafas dengan apa?",
    "apa itu fotosintesis",
    "siapa presiden sekarang",
    "jelaskan sejarah Indonesia"
])
def test_facts_search(q):
    assert use_search(q,"Otomatis")

@pytest.mark.parametrize("q",[
    "aku sedang galau, apa pendapatmu hari ini?",
    "aku bosan hari ini",
    "buatkan cerita tentang hantu lucu",
    "bantu debug python error ini"
])
def test_personal_or_creative_not_searched(q):
    assert not use_search(q,"Otomatis")

def test_pdf_extraction():
    records=load_file(PDF)
    assert len(records)==4
    assert records[1]["page"]==2
    assert records[1]["chapter"]=="BAB II BEBAN STUDI"
    assert "22 SKS" in records[1]["text"]
    for r in records:
        assert "PEDOMAN SIMULASI | DOKUMEN UJI FIKTIF" not in r["text"]
        assert "KHUSUS PENGUJIAN PROGRAM, BUKAN ATURAN KAMPUS" not in r["text"]

def test_google_search_citations():
    calls=[]
    steps=[NS(type="google_search_result",result=[NS(search_suggestions='<a href="https://www.google.com/search?q=ikan+insang">ikan insang</a>')]),
           NS(type="model_output",content=[NS(annotations=[NS(type="url_citation",url="https://example.org/biology",title="Contoh referensi biologi")])])]
    make=lambda kw:response([{"speaker":"ARIN","content":"Sebagian besar ikan bernapas menggunakan insang."}],steps=steps)
    r=answer("ikan nafas dengan apa",store=VectorStore(),client_factory=factory(make,calls))
    assert calls[0]["tools"]==[{"type":"google_search"}]
    assert r["web_found"] and r["sources"][0]["url"]=="https://example.org/biology"
    assert r["web_suggestions"][0]["title"]=="ikan insang"
    # Sources here are a mock of the API response; not actual web results.
    assert r["messages"][0]["grounded"]

def test_web_history_not_indexed_or_persisted_as_links():
    saved=sanitized_history({"chats":[{"messages":[{"content":"Jawaban","grounded":True,
      "grounded_at":datetime.now(timezone.utc).isoformat(),"sources":[{"id":"W1","url":"https://example.org"}],"web_suggestions":[{"title":"x"}]}]}]})
    msg=saved["chats"][0]["messages"][0]
    assert msg["content"]=="Jawaban" and msg["sources"]==[] and "web_suggestions" not in msg

def test_web_failure_fallback():
    calls=[]
    class SearchDenied(Exception):
        code=429
    def make(kw):
        if "tools" in kw: raise SearchDenied()
        return response([{"speaker":"ARIN","content":"Sebagian besar ikan menggunakan insang."}])
    r=answer("ikan nafas dengan apa",store=VectorStore(),client_factory=factory(make,calls))
    assert len(calls)==2 and r["web_failed"] and r["web_requested"] and not r["web_found"]

@pytest.mark.parametrize("mode",list(MODES))
def test_all_mode_requests(mode):
    calls=[]
    make=lambda kw:response([{"speaker":mode,"content":"Halo."}])
    r=answer("Halo",store=VectorStore(),mode=mode,friends=mode,client_factory=factory(make,calls))
    assert calls[0]["generation_config"]["thinking_level"]==MODES[mode].level
    assert r["messages"][0]["speaker"]==mode

def test_real_image_payload():
    calls=[]
    img=prepare((ASSETS/"mascot_master.webp").read_bytes())
    make=lambda kw:response([{"speaker":"ARIN","content":"Gambar menampilkan beberapa karakter."}])
    answer("Apa isi gambar?",store=VectorStore(),images=[("maskot.webp",img)],client_factory=factory(make,calls))
    part=calls[0]["input"][-1]
    assert part["mime_type"]=="image/jpeg" and base64.b64decode(part["data"])==img
    assert "tools" not in calls[0]

@pytest.mark.integration
def test_four_dosen_scenarios(tmp_path,monkeypatch):
    data=tmp_path/"data";store_path=tmp_path/"store";data.mkdir();store_path.mkdir()
    for name,path in [("DATA",data),("STORAGE",store_path),("MANIFEST",store_path/"manifest.json"),("URLS",data/"daftar_situs.txt")]:
        monkeypatch.setattr(auto_indexer,name,path)
    shutil.copyfile(PDF,data/PDF.name)
    (data/"pengetahuan_umum.txt").write_text("Ikan bernapas dengan menggunakan insang. Sebagian ikan juga mempunyai alat pernapasan tambahan.",encoding="utf-8")
    store,manifest=auto_indexer.sync()
    selected={"file:"+PDF.name}
    assert len(manifest["entries"])==2
    calls=[]
    # 1 & 2. Real retrieval for explicit and paraphrased questions, mock model validates final response wiring.
    for q in ["Berapa SKS maksimum beban studi semester reguler?", "Paling banyak berapa satuan kredit yang boleh diambil mahasiswa dalam semester biasa?"]:
        top=store.search(q,1,allowed_sources=selected)
        assert top[0]["page"]==2 and top[0]["score"]>=.80
        make=lambda kw:response([{"speaker":"NINI","content":"Dalam simulasi, maksimum 22 SKS [S1]."}])
        result=answer(q,store=store,mode="NINI",friends="NINI",docs_only=True,allowed_sources=selected,client_factory=factory(make,calls))
        assert "22 SKS" in result["messages"][0]["content"]
        assert result["sources"][0]["page"]==2
        assert "tools" not in calls[-1]
        ctx=json.loads(calls[-1]["input"][0]["text"])
        assert all(s["name"]==PDF.name for s in ctx["sources"])
    # 3. An unrelated fact exists in another file but must not enter the academic scope.
    make=lambda kw:response([],True)
    previous=len(calls)
    result=answer("ikan nafas dengan apa",store=store,docs_only=True,allowed_sources=selected,client_factory=factory(make,calls))
    assert "belum menemukan" in result["messages"][0]["content"] or "belum ditemukan" in result["messages"][0]["content"]
    assert not result["sources"]
    if len(calls)>previous:
        assert "tools" not in calls[-1]
        assert all(s["name"]==PDF.name for s in json.loads(calls[-1]["input"][0]["text"])["sources"])
    # 4. Context from the previous turn enriches scoped retrieval.
    history=[{"role":"user","content":"Batas beban studi semester reguler berapa SKS?"},{"role":"assistant","speaker":"NINI","content":"22 SKS."}]
    make=lambda kw:response([{"speaker":"NINI","content":"Batasnya 22 SKS [S1]."}])
    result=answer("Kalau batasnya berapa?",store=store,history=history,docs_only=True,friends="NINI",allowed_sources=selected,client_factory=factory(make,calls))
    assert "22 SKS" in result["messages"][0]["content"]
    assert result["sources"][0]["page"]==2
    assert json.loads(calls[-1]["input"][0]["text"])["history"][0]["content"]==history[0]["content"]
