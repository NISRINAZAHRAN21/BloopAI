"""Coordinated Gemini answer, with one optional verification request for unknown facts."""
from dataclasses import asdict
from datetime import datetime, timezone
import base64
import json
import re
from urllib.parse import urlsplit
from bs4 import BeautifulSoup

from .config import FRIENDS, MODES, MODEL
from .friends import plan, instruction
from .calculator import calculate
from .loaders import safe_url

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "messages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "speaker": {"type": "string", "enum": list(FRIENDS)},
                    "content": {"type": "string"},
                },
                "required": ["speaker", "content"],
            },
        },
        "insufficient_evidence": {"type": "boolean"},
        "needs_web": {
            "type": "boolean",
            "description": "True hanya jika informasi faktual publik perlu diperiksa lewat web sebelum dapat dijawab dengan yakin.",
        },
    },
    "required": ["messages", "insufficient_evidence", "needs_web"],
}

DEPTH_HINTS = {
    "SHINI": "Jawab ringkas, langsung ke inti, hemat kata.",
    "ARIN": "Jawab jelas, terstruktur, dan seimbang antara singkat dan detail.",
    "NINI": "Berikan penjelasan mendalam, langkah/alasan runtut, dan contoh relevan.",
    "AMI": "Berikan analisis menyeluruh, pertimbangan edge case, dan ringkasan eksekusi.",
}

CURRENT = re.compile(
    r"\b(terbaru|terkini|hari ini|sekarang|saat ini|update|berita|cuaca|skor|jadwal pertandingan|kurs|versi terbaru)\b",
    re.I,
)
EXPLICIT_SEARCH = re.compile(
    r"\b(cari (?:di )?(?:internet|web|google|sumber)|cek fakta|verifikasi (?:sumber|fakta)|sumber resmi|search)\b",
    re.I,
)
FACTUAL = re.compile(
    r"\b(apa(?:kah)?|siapa(?:kah)?|kenapa|mengapa|bagaimana|berapa|kapan|di mana|dimana|jelaskan|pengertian|definisi|sejarah|pengetahuan|materi|proses|fungsi|fakta|perbedaan|bernapas|bernafas|nafas|napas|cuaca|skor|kurs|berita|rumus)\b",
    re.I,
)
PERSONAL = re.compile(
    r"\b(curhat|galau|sedih|kesepian|capek|patah hati|cemas|menangis|aku takut|aku bosan|mau cerita|ingin cerita|lagi sakit|sakit kepala|dengerin aku|didengarkan|ngobrol santai|temani aku)\b",
    re.I,
)
CREATIVE = re.compile(
    r"\b(buat(?:kan)? (?:cerita|puisi|pantun|lagu|dialog|jadwal|caption|surat|gambar|video|ilustrasi)|lanjut(?:kan)? (?:cerita|kisah|novel)|roleplay|bercanda|tebak-tebakan|generate (?:gambar|video|image)|gambar(?:kan)? (?:seekor|sebuah))\b",
    re.I,
)
CODE = re.compile(r"\b(koding|coding|debug|bug|buat(?:kan)? kode|buat(?:kan)? program|error python)\b", re.I)
REFERENTIAL = re.compile(
    r"\b(tadi|tersebut|sebelumnya|itu tadi|yang kedua|lanjutkan|lalu|kalau begitu|maksimalnya|batasnya|syaratnya|berapa lama(?:nya)?|berapa sks(?:nya)?)\b|\w+nya[?.! ]*$",
    re.I,
)
PRIVATE = re.compile(
    r"\b(?:password|kata sandi|pin atm|nomor rekening|api key|token rahasia|nik saya|nim saya|alamat rumah|nomor hp|nomor telepon)\b|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|\b\d{10,}\b",
    re.I,
)


def may_verify_automatically(question, *, has_images=False, calculation=None, has_documents=False):
    """Exclude personal content and tasks outside public fact checking."""
    return not (
        has_images
        or has_documents
        or calculation
        or PERSONAL.search(question)
        or CREATIVE.search(question)
        or PRIVATE.search(question)
        or (CODE.search(question) and not CURRENT.search(question))
    )


def web_needed(response):
    if getattr(response, "status", None) not in (None, "completed"):
        return False
    try:
        data = json.loads(getattr(response, "output_text", "") or "")
        return isinstance(data, dict) and data.get("needs_web") is True
    except (ValueError, TypeError):
        return False


def use_search(question, setting, *, has_images=False, calculation=None, has_documents=False):
    if setting == "Selalu":
        return True
    if setting != "Otomatis":
        return False
    if not may_verify_automatically(
        question,
        has_images=has_images,
        calculation=calculation,
        has_documents=has_documents,
    ):
        return False
    if EXPLICIT_SEARCH.search(question):
        return True
    return bool(
        FACTUAL.search(question)
        or (
            CURRENT.search(question)
            and re.search(
                r"\b(berita|cuaca|skor|jadwal|kurs|harga|versi|presiden|menteri|rilis|update)\b",
                question,
                re.I,
            )
        )
    )


def is_followup(question):
    return len(question.split()) <= 18 and bool(REFERENTIAL.search(question))


def sources_for(records):
    sources = []
    labels = {}
    parts = []
    for r in records:
        key = (r.get("source_key"), r.get("page"))
        if key not in labels:
            sid = "S" + str(len(sources) + 1)
            labels[key] = sid
            sources.append(
                {
                    "id": sid,
                    "source": r["source"],
                    "page": r.get("page"),
                    "chapter": r.get("chapter"),
                    "source_key": r.get("source_key"),
                    "url": r.get("url"),
                    "excerpt": r["text"][:480],
                }
            )
        parts.append(
            {
                "id": labels[key],
                "text": r["text"],
                "name": r["source"],
                "page": r.get("page"),
                "chapter": r.get("chapter"),
            }
        )
    return sources, parts


def parse_response(raw, p):
    try:
        data = json.loads(raw)
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("messages"), list)
            or type(data.get("insufficient_evidence")) is not bool
        ):
            raise ValueError()
        seen = set()
        valid = []
        for m in data["messages"]:
            name = m["speaker"]
            content = m["content"]
            if name not in FRIENDS or name in seen or not isinstance(content, str) or not content.strip():
                raise ValueError()
            seen.add(name)
            valid.append({"speaker": name, "content": content.strip(), "role": "assistant"})
        if data["insufficient_evidence"]:
            return []
        if not valid or len(valid) > 4:
            raise ValueError()
        if p.fixed:
            if seen != set(p.speakers):
                raise ValueError()
            valid = sorted(valid, key=lambda r: p.speakers.index(r["speaker"]))
        return valid
    except (ValueError, TypeError, KeyError):
        raise RuntimeError("Format jawaban Gemini belum lengkap. Coba ulangi atau gunakan mode lebih tinggi.") from None


def web_sources(response):
    out = []
    seen = set()
    for step in getattr(response, "steps", None) or []:
        if getattr(step, "type", None) != "model_output":
            continue
        for block in getattr(step, "content", None) or []:
            for a in getattr(block, "annotations", None) or []:
                u = getattr(a, "url", "")
                if getattr(a, "type", None) == "url_citation" and safe_url(u) and u not in seen:
                    seen.add(u)
                    out.append({"source": (getattr(a, "title", None) or u)[:200], "url": u, "id": f"W{len(out)+1}"})
    return out


def web_suggestions(response):
    """Extract the returned search suggestion label/link without injecting HTML."""
    out = []
    seen = set()
    for step in getattr(response, "steps", None) or []:
        if getattr(step, "type", None) != "google_search_result":
            continue
        for item in getattr(step, "result", None) or []:
            raw = item.get("search_suggestions", "") if isinstance(item, dict) else getattr(item, "search_suggestions", "")
            if not isinstance(raw, str):
                continue
            for anchor in BeautifulSoup(raw, "html.parser").find_all("a", href=True):
                url = anchor["href"]
                title = anchor.get_text(" ", strip=True)
                if not title or not safe_url(url):
                    continue
                host = urlsplit(url).hostname or ""
                if host not in {"google.com", "www.google.com"}:
                    continue
                if url not in seen:
                    out.append({"title": title, "url": url})
                    seen.add(url)
                if len(out) >= 5:
                    return out
    return out


def say(text, speaker="ARIN", calc=None):
    return {
        "messages": [{"role": "assistant", "speaker": speaker, "content": text, "grounded": False}],
        "sources": [],
        "calculation": asdict(calc) if calc else None,
    }


def transcribe_audio(
    audio_bytes: bytes,
    mime_type: str = "audio/webm",
    api_key: str = "",
    model: str = MODEL,
    client_factory=None,
) -> str:
    if not audio_bytes:
        return ""
    if not api_key and not client_factory:
        raise RuntimeError("Isi API key Gemini di Pengaturan Admin atau file .env terlebih dahulu.")
    client = client_factory(api_key) if client_factory else None
    if client is None:
        from google import genai

        client = genai.Client(api_key=api_key)
    try:
        response = client.interactions.create(
            model=model.removeprefix("models/"),
            input=[
                {
                    "type": "text",
                    "text": "Transkripsikan suara ini ke teks bahasa Indonesia atau Inggris apa adanya tanpa tambahan komentar.",
                },
                {
                    "type": "audio",
                    "mime_type": mime_type or "audio/webm",
                    "data": base64.b64encode(audio_bytes).decode("ascii"),
                },
            ],
            generation_config={"max_output_tokens": 512},
            store=False,
            timeout=60,
        )
        return (getattr(response, "output_text", "") or "").strip()
    finally:
        if hasattr(client, "close"):
            client.close()


def answer(
    question,
    *,
    store,
    history=(),
    images=(),
    api_key="",
    model=MODEL,
    mode="ARIN",
    friends="auto",
    simple=False,
    docs_only=False,
    search="Otomatis",
    document_keys=(),
    allowed_sources=None,
    client_factory=None,
):
    p = plan(question, friends, history)
    calc = calculate(question)
    mode_key = mode if mode in MODES else "ARIN"
    mode_config = MODES[mode_key]
    q = question
    if is_followup(question):
        last = next((m.get("content", "") for m in reversed(history) if m.get("role") == "user"), "")
        if last:
            q = last[:1500] + "\n" + question
    try:
        found = [
            r
            for r in store.search(q, mode_config.top_k, allowed_sources=allowed_sources if docs_only else None)
            if r["score"] >= 0.80
        ]
    except Exception:
        if docs_only:
            raise RuntimeError("Pencarian sumber lokal gagal. Pelajari ulang sumber.")
        found = []
    if document_keys and not docs_only:
        selected = set("file:" + key for key in document_keys)
        direct = [r for r in getattr(store, "records", ()) if r.get("source_key") in selected]
        preferred = []
        used = set()
        for key in selected:
            row = next((r for r in direct if r["source_key"] == key), None)
            if row is not None:
                preferred.append(row)
                used.add(id(row))
        preferred += [r for r in direct if id(r) not in used]
        found = (preferred + [r for r in found if r.get("source_key") not in selected])[: max(12, mode_config.top_k)]
    if docs_only and not found:
        return say("Informasi yang cukup belum ditemukan di sumber tersimpan.", p.speakers[0])
    if not api_key and not client_factory:
        if calc and not docs_only:
            return say("Aku sudah menghitungnya secara lokal.\n\n" + calc.detail, p.speakers[0], calc)
        raise RuntimeError("Isi API key Gemini di Pengaturan Admin atau file .env terlebih dahulu.")

    auto_allowed = (
        not docs_only
        and search == "Otomatis"
        and may_verify_automatically(
            question,
            has_images=bool(images),
            calculation=calc,
            has_documents=bool(document_keys),
        )
    )
    enable_web = not docs_only and use_search(
        question,
        search,
        has_images=bool(images),
        calculation=calc,
        has_documents=bool(document_keys),
    )
    local_sources, passages = sources_for(found)
    if auto_allowed and passages and not EXPLICIT_SEARCH.search(question) and not CURRENT.search(question):
        enable_web = False

    hist = [
        {"role": m.get("role"), "speaker": m.get("speaker"), "content": str(m.get("content", ""))[:7000]}
        for m in history[-36:]
        if not m.get("grounded")
    ]
    payload = {
        "question": question,
        "history": hist,
        "sources": passages,
        "verified_calculation": asdict(calc) if calc and not docs_only else None,
    }
    parts = [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]
    if not docs_only:
        for name, raw in images[-3:]:
            if raw:
                parts.extend(
                    [
                        {"type": "text", "text": "Lampiran gambar: " + name[:160]},
                        {"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(raw).decode("ascii")},
                    ]
                )

    gen_config = {"max_output_tokens": mode_config.tokens}
    model_name = model.removeprefix("models/")
    if model_name in {"gemini-helium", "gemini-4-hydrogen", "gemini-4-neon"}:
        gen_config["thinking_level"] = mode_config.level
    elif model_name == "gemini-4-carbon":
        gen_config["thinking_level"] = "high"

    base_instruction = instruction(p, mode_key, simple, docs_only)
    base_instruction += f"\nTarget kedalaman ({mode_key}): {DEPTH_HINTS.get(mode_key, DEPTH_HINTS['ARIN'])}"
    base_instruction += "\nRender file media langsung belum tersedia; bantu buatkan prompt, lirik, atau storyboard siap pakai."

    sys_inst = base_instruction
    if docs_only:
        sys_inst += (
            "\nRiwayat hanya untuk memahami rujukan pertanyaan, bukan bukti. Jawab hanya berdasarkan kutipan PDF terpilih, "
            "jangan memakai pengetahuan umum, gambar, atau web. Jika informasi tidak ditemukan, isi insufficient_evidence=true dan messages=[]."
        )
    sys_inst += (
        "\nRender file media langsung belum tersedia. Jika diminta membuat lagu, gambar, atau video, "
        "jelaskan singkat lalu berikan draf prompt/lirik/storyboard yang siap dipakai. "
        "Jika gambar dilampirkan, kamu dapat menjelaskan isi gambarnya."
    )

    web_instruction = (
        "\nUntuk fakta yang tidak cukup dijelaskan sumber lokal atau perlu verifikasi terbaru, gunakan Google Search. "
        "Utamakan situs resmi, pendidikan, atau referensi kredibel. Set needs_web=false setelah pencarian. "
        "Jangan mengaku mencari jika alat tidak digunakan. Jangan mengarang URL."
    )
    if is_followup(question):
        web_instruction += "\nJika meminta kelanjutan materi fakta, periksa kembali melalui pencarian web bila perlu."

    requested_web = enable_web
    kwargs = {
        "model": model_name,
        "input": parts,
        "system_instruction": sys_inst,
        "generation_config": dict(gen_config),
        "store": False,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": RESPONSE_SCHEMA},
    }
    if enable_web:
        kwargs["tools"] = [{"type": "google_search"}]
        kwargs["system_instruction"] += web_instruction
    elif auto_allowed:
        kwargs["system_instruction"] += (
            "\nJika pertanyaan berisi fakta publik yang belum kamu ketahui atau kamu belum memiliki bukti memadai, jangan menebak. "
            "Isi needs_web=true dan insufficient_evidence=true dengan messages kosong agar aplikasi memeriksa web. "
            "Jangan meminta web untuk pendapat, curhat, tugas kreatif atau data pribadi."
        )
    else:
        kwargs["system_instruction"] += "\nIsi needs_web=false karena pencarian web otomatis tidak diperlukan atau dinonaktifkan."

    def enable_verification(request):
        copied = dict(request)
        copied["generation_config"] = dict(gen_config)
        context = []
        if is_followup(question):
            last_user = next((m.get("content", "") for m in reversed(history) if m.get("role") == "user"), "")
            if last_user and may_verify_automatically(last_user):
                context = [{"role": "user", "content": last_user[:1500]}]
        copied["input"] = [{"type": "text", "text": json.dumps({"question": question, "history": context}, ensure_ascii=False)}]
        copied["tools"] = [{"type": "google_search"}]
        copied["system_instruction"] = base_instruction + web_instruction
        return copied

    if enable_web and auto_allowed and not passages:
        kwargs = enable_verification(kwargs)

    try:
        client = client_factory(api_key) if client_factory else None
        if client is None:
            from google import genai
            client = genai.Client(api_key=api_key)
        try:
            try:
                response = client.interactions.create(**kwargs, timeout=180)
            except Exception as first:
                status = getattr(first, "code", None) or getattr(first, "status_code", None)
                if not enable_web or status not in (400, 403, 429):
                    raise
                enable_web = False
                kwargs.pop("tools", None)
                kwargs["generation_config"] = dict(gen_config)
                kwargs["system_instruction"] = (
                    base_instruction
                    + "\nIsi needs_web=false. Pencarian internet tidak tersedia. Jangan mengaku melakukan pencarian web; jawab sesuai bukti lokal atau pengetahuan umum dan akui batasannya."
                )
                response = client.interactions.create(**kwargs, timeout=180)

            if auto_allowed and not requested_web and web_needed(response):
                requested_web = True
                verification = enable_verification(kwargs)
                try:
                    checked = client.interactions.create(**verification, timeout=180)
                    if getattr(checked, "status", None) in (None, "completed"):
                        response = checked
                        local_sources = []
                        enable_web = True
                    else:
                        enable_web = False
                except Exception:
                    enable_web = False
        finally:
            if hasattr(client, "close"):
                client.close()
    except Exception as e:
        status = getattr(e, "code", None) or getattr(e, "status_code", None)
        if status in (401, 403):
            message = "API key ditolak atau model tidak diizinkan."
        elif status == 429:
            message = "Kuota atau batas permintaan Gemini tercapai. Coba lagi nanti."
        elif status in (400, 404):
            message = "Model atau konfigurasi tidak tersedia untuk akun ini. Coba model Gemini Helium di Admin."
        else:
            message = "Gemini belum dapat dihubungi. Periksa koneksi, API key, dan status layanan."
        raise RuntimeError(message) from None

    if getattr(response, "status", None) not in (None, "completed"):
        raise RuntimeError("Jawaban Gemini belum selesai. Ulangi atau pilih mode lain.")

    messages = parse_response(getattr(response, "output_text", "") or "", p)
    if not messages:
        result = say("Aku belum menemukan bukti yang cukup untuk menjawab pertanyaan itu.", p.speakers[0])
        if requested_web:
            result.update(web_requested=True, web_found=False, web_failed=not enable_web, web_suggestions=[])
        return result

    cited = set(re.findall(r"\[(S\d+)\]", " ".join(m["content"] for m in messages)))
    shown = [s for s in local_sources if s["id"] in cited]
    if docs_only and (not shown or not cited.issubset({s["id"] for s in local_sources})):
        return say("Aku belum menemukan jawaban dengan kutipan sumber yang dapat diperiksa.", p.speakers[0])

    web = web_sources(response) if enable_web else []
    suggestions = web_suggestions(response) if enable_web else []
    if web or suggestions:
        now_iso = datetime.now(timezone.utc).isoformat()
        for m in messages:
            m["grounded"] = True
            m["grounded_at"] = now_iso

    return {
        "messages": messages,
        "sources": shown + web,
        "calculation": asdict(calc) if calc and not docs_only else None,
        "web_requested": requested_web,
        "web_found": bool(web),
        "web_suggestions": suggestions,
        "web_failed": requested_web and not enable_web,
    }
