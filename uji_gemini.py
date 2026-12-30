"""Opt-in LIVE API checks. Uses the user's Gemini key and may consume quota.

Run: python uji_gemini.py
Optional: python uji_gemini.py --pdf "data/pedoman.pdf" --question "..." --expected "..."
"""
import argparse
from pathlib import Path
from src.config import KEY, MODEL, ASSETS, FRIENDS, MODES
from src.rag_engine import answer
from src.vector_store import VectorStore
from src.images import prepare
from src.text_processing import chunk
from src.loaders import load_file

def run():
    parser=argparse.ArgumentParser(description="Uji koneksi Gemini dan fitur BloopAI (memakai kuota API).")
    parser.add_argument("--pdf",type=Path,help="Gunakan PDF pedoman akademik asli untuk pengujian")
    parser.add_argument("--question",help="Pertanyaan yang jawabannya ada pada PDF asli")
    parser.add_argument("--expected",help="Kata atau frasa jawaban benar sesuai isi PDF asli")
    args=parser.parse_args()
    if (args.pdf or args.question or args.expected) and not (args.pdf and args.question and args.expected):
        parser.error("--pdf, --question, dan --expected harus diisi bersama")
    if not KEY:
        print("Belum ada GEMINI_API_KEY di .env. Isi key sebelum menjalankan uji langsung.")
        return 2
    failures=0
    def check(label,fn):
        nonlocal failures
        try:
            ok,info=fn()
            print(("LULUS" if ok else "PERIKSA")+" | "+label+" | "+info)
            failures+=not ok
        except Exception as exc:
            failures+=1; print("GAGAL | "+label+" | "+str(exc))
    def call(q,**kw):
        return answer(q,store=VectorStore(),api_key=KEY,model=MODEL,**kw)
    def mode_check(mode):
        r=call("Sapa aku dengan satu kalimat.",mode=mode,friends=mode,search="Mati")
        ok=len(r["messages"])==1 and r["messages"][0]["speaker"]==mode
        return ok,r["messages"][0]["speaker"]
    for n in MODES:
        check("Mode "+n,lambda n=n:mode_check(n))
    def group():
        r=call("Aku ingin ide belajar dari kalian semua, satu kalimat per teman.",mode="ARIN",friends="all",search="Mati")
        names=[m["speaker"] for m in r["messages"]]
        return set(names)==set(FRIENDS),", ".join(names)
    check("Berempat",group)
    def emotional():
        r=call("SHINI, hari ini aku galau, aku hanya ingin didengar dulu.",mode="ARIN",search="Otomatis")
        return r["messages"][0]["speaker"]=="SHINI" and not r.get("web_requested"),r["messages"][0]["content"][:160]
    check("Teman ngobrol, tanpa pencarian",emotional)
    def image():
        jpg=prepare((ASSETS/"mascot_master.webp").read_bytes())
        r=call("Berapa karakter hantu pada gambar? Sebutkan namanya jika terbaca.",images=[("maskot.webp",jpg)],mode="NINI",friends="NINI")
        text=r["messages"][0]["content"]
        # Human still checks correctness of visual explanation.
        return all(n in text.upper() for n in FRIENDS) and ("4" in text or "empat" in text.casefold()),text[:250]
    check("Pembacaan gambar asli",image)
    def knowledge():
        r=call("Ikan umumnya bernapas dengan organ apa? Periksa sumber yang kredibel jika tersedia.",mode="ARIN")
        text=r["messages"][0]["content"]
        # A correct ungrounded answer is still useful, but mark the web test incomplete.
        return "insang" in text.casefold() and r.get("web_found",False),("Kutipan web tersedia. " if r.get("web_found") else "Kutipan web belum tersedia. ")+text[:180]
    check("Pembelajaran umum dan pencarian web",knowledge)
    if args.pdf:
        def academic():
            key="file:"+args.pdf.name
            passages=chunk([{**r,"source_key":key} for r in load_file(args.pdf)])
            store=VectorStore.build(passages)
            r=answer(args.question,store=store,docs_only=True,allowed_sources={key},api_key=KEY,model=MODEL)
            combined=" ".join(m["content"] for m in r["messages"])
            ok=args.expected.casefold() in combined.casefold() and bool(r.get("sources"))
            return ok,combined[:200]+" | Halaman: "+str([s.get("page") for s in r.get("sources",[])])
        check("Pedoman asli: pertanyaan sesuai dokumen",academic)
    print(f"\n{failures} uji perlu ditinjau. Pemeriksaan isi jawaban secara manual tetap diperlukan.")
    return int(bool(failures))

if __name__=="__main__":
    raise SystemExit(run())
