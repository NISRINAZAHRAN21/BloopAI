import json
from types import SimpleNamespace as NS
from pathlib import Path
from unittest.mock import patch
import pytest
from src.calculator import calculate, exact
from src.config import FRIENDS, MODES, ASSETS
from src.friends import plan
from src.rag_engine import answer, parse_response
from src.vector_store import VectorStore
from src.images import prepare
from src.loaders import safe_url,_public_address
from src.text_processing import chunk

@pytest.mark.parametrize("q,result",[
 ("125 * 4 + 10","510"),("20% dari 150.000","30000"),("Harga Rp250.000 diskon 20%","200000"),
 ("diskon 20% dari Rp 250.000","200000"),("harga Rp100.000 pajak 11%","111000"),("2 km ke m","2000"),
 ("hitung 0,1 + 0,2","0.3"),("hitung (2+3)*4","20"),("hitung -2^2","-4"),
 ("hitung bunga sederhana modal Rp1.000.000 suku bunga 10% selama 2 tahun","1200000"),
 ("rata-rata: 2; 4; 6","4"),("median dari 1, 3, 10, 12","6.5"),("persentase kenaikan dari 40 menjadi 50","25")
])
def test_calculations(q,result): assert calculate(q).result==result

@pytest.mark.parametrize("q",["tahun 2001","12-12-2026","hitung 1/0","10^900000","__import__('os')","diskon 20% dan 10%"])
def test_nonmath(q): assert calculate(q) is None

@pytest.mark.parametrize("q,speaker",[("aku galau","SHINI"),("ayo mabar game","NINI"),("coding Python error","AMI"),("aku bosan","ARIN"),("minta pendapat bijak","NINI")])
def test_router(q,speaker): assert plan(q).speakers[0]==speaker

@pytest.mark.parametrize("name",list(FRIENDS))
def test_everyone_can_listen(name):
    p=plan(name+", aku cuma mau didengar, jangan kasih solusi")
    assert p.speakers==(name,) and p.listen

def test_group():
    assert set(plan("semuanya").speakers)==set(FRIENDS)
    assert set(plan("aku mau kalian semua cerita",history=[]).speakers)==set(FRIENDS)
    assert set(plan("halo",setting="all").speakers)==set(FRIENDS)
    assert MODES["SHINI"].tokens<MODES["AMI"].tokens

def test_unsafe_url():
    for u in ["javascript:alert(1)","file:///etc/passwd","https://x@y.com","http://a.com:22","https://example.com/ broken"]:
        assert not safe_url(u)
    with pytest.raises(ValueError):_public_address("127.0.0.1",80)

def test_images():
    assert prepare((ASSETS/"mascot_master.webp").read_bytes()).startswith(b"\xff\xd8")
    with pytest.raises(Exception):prepare(b"invalid")

def test_chunks():
    data=chunk([{"text":" ".join("w"+str(i) for i in range(1000))}])
    assert [len(r["text"].split()) for r in data]==[500,500,100]
    assert data[0]["text"].split()[-50:]==data[1]["text"].split()[:50]

def test_mock_gemini_group():
    recorded={}
    class Mock:
        def create(self,**kw):
            recorded.update(kw)
            return NS(status="completed",output_text=json.dumps({"messages":[{"speaker":n,"content":"Aku dengar."} for n in FRIENDS],"insufficient_evidence":False}),steps=[])
    r=answer("semuanya",store=VectorStore(),client_factory=lambda k:NS(interactions=Mock()),mode="AMI",images=[("foto",b"image")],search="Mati")
    assert len(r["messages"])==4 and recorded["generation_config"]["thinking_level"]=="xhigh"
    assert recorded["input"][-1]["type"]=="image" and recorded["store"] is False
    # Real SDK can validate the serialized request shape.
    from google.genai import interactions
    m=interactions.CreateModelInteraction.model_validate(recorded)
    assert m.model=="gemini-helium"

def test_docs_only_guard():
    result=answer("jelaskan sejarah",store=VectorStore(),docs_only=True)
    assert "belum ditemukan" in result["messages"][0]["content"]

def test_no_key_calculation():
    r=answer("20% dari 150.000",store=VectorStore())
    assert r["calculation"]["result"]=="30000"

def test_invalid_response():
    with pytest.raises(RuntimeError):
        parse_response('{"messages":[{"speaker":"BAD","content":"a"}],"insufficient_evidence":false}',plan("hi"))
