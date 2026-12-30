"""Unknown public facts may trigger one bounded web verification call."""
import json
from types import SimpleNamespace as NS
import pytest
from src.rag_engine import answer,may_verify_automatically,use_search
from src.vector_store import VectorStore

def result(text=None,*,needs=False,citations=False):
    messages=[] if text is None else [{"speaker":"ARIN","content":text}]
    steps=[]
    if citations:
        steps=[NS(type="model_output",content=[NS(annotations=[NS(type="url_citation",url="https://example.org/science",title="Simulated source")])])]
    return NS(status="completed",output_text=json.dumps({"messages":messages,"insufficient_evidence":not bool(messages),"needs_web":needs}),steps=steps)

def factory(calls,behavior):
    class Client:
        def create(self,**kwargs):
            calls.append(kwargs)
            from google.genai import interactions
            interactions.CreateModelInteraction.model_validate({k:v for k,v in kwargs.items() if k!="timeout"})
            return behavior(kwargs)
    return lambda key:NS(interactions=Client())

def test_unknown_fact_verification():
    calls=[]
    def behavior(kw):
        if "tools" not in kw:
            assert "needs_web=true" in kw["system_instruction"]
            return result(needs=True)
        return result("Mitosis adalah pembelahan sel.",citations=True)
    history=[{"role":"user","content":"aku sedih, ini catatan pribadi."}]
    r=answer("mitosis",store=VectorStore(),history=history,client_factory=factory(calls,behavior))
    assert len(calls)==2 and "tools" not in calls[0] and calls[1]["tools"]==[{"type":"google_search"}]
    data=json.loads(calls[1]["input"][0]["text"])
    assert data["question"]=="mitosis" and data["history"]==[] and "sources" not in data
    assert r["web_requested"] and r["web_found"] and not r["web_failed"]
    assert r["sources"][0]["id"]=="W1"
    assert "Mitosis" in r["messages"][0]["content"]

def test_no_search_for_known_short_topic():
    calls=[]
    r=answer("mitosis",store=VectorStore(),client_factory=factory(calls,lambda kw:result("Mitosis adalah pembelahan sel.")))
    assert len(calls)==1 and not r["web_requested"]

def test_verification_timeout_or_quota_leaves_honest_answer():
    calls=[]
    def behavior(kw):
        if "tools" in kw: raise TimeoutError()
        return result(needs=True)
    r=answer("mitosis",store=VectorStore(),client_factory=factory(calls,behavior))
    assert len(calls)==2 and r["web_failed"] and r["web_requested"] and not r["web_found"]
    assert "belum menemukan" in r["messages"][0]["content"]

@pytest.mark.parametrize("question,extra",[
    ("aku galau",{}),
    ("NIM saya 123456789012",{}),
    ("buat cerita tentang ikan",{}),
    ("buatkan gambar ikan",{}),
    ("generate video ikan",{}),
    ("berapa 125 * 4",{}),
    ("lihat ini",{"images":[("sample",b"image")]}),
    ("rangkum ini",{"document_keys":["pribadi.pdf"]}),
    ("mitosis",{"search":"Mati"})
])
def test_no_automatic_web_for_excluded_tasks(question,extra):
    calls=[]
    r=answer(question,store=VectorStore(),client_factory=factory(calls,lambda kw:result(needs=True)),**extra)
    assert len(calls)==1 and "tools" not in calls[0] and not r.get("web_requested")

def test_academic_mode_never_verifies_on_web():
    class LocalStore(VectorStore):
        def search(self,*args,**kwargs):
            return [{"source":"pedoman.pdf","source_key":"file:pedoman.pdf","page":2,"text":"Contoh aturan.","score":.91}]
    calls=[]
    r=answer("mitosis",store=LocalStore(),docs_only=True,allowed_sources={"file:pedoman.pdf"},client_factory=factory(calls,lambda kw:result(needs=True)))
    assert len(calls)==1 and "tools" not in calls[0] and not r.get("web_requested")

def test_generation_unavailable_but_images_readable():
    calls=[]
    r=answer("buatkan gambar ikan",store=VectorStore(),client_factory=factory(calls,lambda kw:result("Fitur itu belum tersedia.")))
    text=calls[0]["system_instruction"]
    assert "generasi gambar atau video belum tersedia" in text
    assert "tools" not in calls[0]
    assert calls[0]["response_format"]["mime_type"]=="application/json"

def test_known_local_evidence_precedes_automatic_search():
    class Store(VectorStore):
        def search(self,*args,**kwargs):
            return [{"source":"biologi.md","source_key":"file:biologi.md","page":1,
                "text":"Ikan mengambil oksigen menggunakan insang.","score":.91}]
    calls=[]
    r=answer("ikan bernapas dengan apa",store=Store(),client_factory=factory(calls,lambda kw:result("Insang [S1].")))
    assert len(calls)==1 and "tools" not in calls[0]
    assert r["sources"][0]["source"]=="biologi.md" and not r["web_requested"]

def test_verification_does_not_credit_passages_not_sent():
    class Store(VectorStore):
        def search(self,*args,**kwargs):
            return [{"source":"rutin.md","source_key":"file:rutin.md","page":1,
                "text":"Belajar setiap hari.","score":.81}]
    calls=[]
    def behavior(kw):
        return result("Fakta dari web [S1].",citations=True) if "tools" in kw else result(needs=True)
    r=answer("istilah publik",store=Store(),client_factory=factory(calls,behavior))
    assert len(calls)==2
    assert all(not s["id"].startswith("S") for s in r["sources"])
