import base64
import hashlib
import html
from pathlib import Path
import re
import streamlit as st

from src import chat_history as history
from src.accounts import Account as _Account
from src.auto_indexer import Indexer
from src.config import ASSETS, FRIENDS, KEY, MAX_FILE, MODES, MODEL, STORAGE as _ROOT_STORAGE
from src.friends import plan
from src.images import load_image, save_image
from src.loaders import EXTENSIONS, safe_url
from src.rag_engine import answer, is_followup
from src.session_ui import require_account, sign_out
from src.ui import (
    avatar,
    hero,
    loading,
    plain_markdown,
    speaker_avatar_url,
    speech,
    studio_banner,
    style,
    voice_recorder,
)
from src.vector_store import VectorStore

st.set_page_config(
    page_title="BloopAI",
    page_icon=str(ASSETS / "logo_icon.png") if (ASSETS / "logo_icon.png").is_file() else "👻",
    layout="wide",
    initial_sidebar_state="expanded",
)

MODE_META = {
    "SHINI": ("Ringkas & Cepat", "Tanya jawab singkat · Hemat kuota"),
    "ARIN": ("Seimbang", "Tugas harian · Penjelasan sedang"),
    "NINI": ("Analisis Dalam", "Riset & coding · Lebih detail"),
    "AMI": ("Maksimal & Detail", "Paling lengkap · Kuota paling cepat"),
}

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
LIMIT_DOCS = 10
LIMIT_IMAGES = 10
LIMIT_VIDEOS = 5

SPEAKER_HEX = {
    "SHINI": "#4fd1c5",
    "ARIN": "#60a5fa",
    "NINI": "#a78bfa",
    "AMI": "#f472b6",
}

STUDIO_PROMPTS = {
    "Lagu": "Buatkan lirik, struktur verse/chorus, tempo, dan prompt musik untuk lagu tentang: ",
    "Gambar": "Buatkan prompt gambar detail (gaya visual, pencahayaan, komposisi, rasio) untuk: ",
    "Video": "Buatkan storyboard adegan per detik, gerakan kamera, dan prompt video untuk: ",
}

STUDIO_BANNER_KEY = {
    "Lagu": "song",
    "Gambar": "image",
    "Video": "video",
}

STUDIO_OPTIONS = {
    "Lagu": {
        "primary_label": "Genre lagu",
        "primary": ["Pop", "Lo-Fi", "Indie", "Akustik", "EDM", "R&B", "Jazz", "Dangdut / Koplo"],
        "secondary_label": "Nuansa",
        "secondary": ["Santai", "Galau manis", "Semangat", "Dreamy", "Sinematik"],
        "placeholder": "Contoh: hujan sore di Jakarta, kangen rumah, beat buat nugas…",
        "ideas": [
            ("Hujan sore di kota", "Lagu tentang hujan sore di jalanan kota dan rasa kangen pulang."),
            ("Jingle pembuka", "Jingle ceria dan catchy buat opening podcast atau konten harian."),
            ("Beat malam nugas", "Instrumen santai buat fokus belajar dan ngoding tengah malam."),
        ],
    },
    "Gambar": {
        "primary_label": "Gaya gambar",
        "primary": ["3D Clay / Glass", "Ilustrasi Anime", "Cat Air", "Minimalis", "Sinematik", "Pixel Art", "Komik"],
        "secondary_label": "Nuansa",
        "secondary": ["Warm pastel", "Neon malam", "Clean studio", "Retro", "Dramatis"],
        "placeholder": "Contoh: kafe kecil saat gerimis, poster konser, meja kerja estetik…",
        "ideas": [
            ("Kafe gerimis", "Kafe kecil di gang sempit saat gerimis dengan lampu hangat."),
            ("Meja belajar", "Sudut meja belajar penuh catatan, lampu meja, dan minuman hangat."),
            ("Poster indie", "Poster konser indie minimalis dengan komposisi warna berani."),
        ],
    },
    "Video": {
        "primary_label": "Gaya video",
        "primary": ["Sinematik", "Animasi 3D", "Reels / TikTok 9:16", "Stop-Motion", "Dokumenter", "Lo-Fi Loop"],
        "secondary_label": "Nuansa",
        "secondary": ["Slow-mo", "Dinamis", "Handheld", "Estetik", "Warm"],
        "placeholder": "Contoh: teaser 15 detik, transisi sketsa ke hasil, drone senja…",
        "ideas": [
            ("Teaser 15 detik", "Teaser cepat 15 detik buka kado kejutan dengan transisi dramatis."),
            ("Sketsa ke hasil", "Transisi mulus dari sketsa pensil di kertas ke hasil akhir."),
            ("Senja di danau", "Shot drone sore hari di atas danau berkabut dengan pacing pelan."),
        ],
    },
}

LEARN_PRESETS = {
    "Konsep bertahap": "Jelaskan konsep ini dari dasar ke inti secara bertahap dengan analogi sederhana: ",
    "Ringkasan & poin": "Ringkas materi ini menjadi poin utama, definisi kunci, dan contoh singkat: ",
    "Latihan soal": "Buatkan 3 latihan soal bertingkat (mudah, sedang, menantang) beserta kunci jawaban singkat untuk: ",
}

ss = st.session_state
_in_login_page = bool(ss.get("show_login") and "account" not in ss)

is_guest = "account" not in ss
account = ss["account"] if not is_guest else _Account("guest", "Tamu")
STORAGE = (_ROOT_STORAGE / "guest") if is_guest else account.root
DATA = STORAGE / "data"
indexer = Indexer(DATA, STORAGE)
for d in (DATA, DATA / "uploads", STORAGE):
    d.mkdir(exist_ok=True, parents=True)


def _build_vector_store():
    records = []
    for method_name in ("load_records", "records", "chunks", "documents"):
        fn = getattr(indexer, method_name, None)
        if callable(fn):
            try:
                got = fn()
                if isinstance(got, (list, tuple)):
                    records = list(got)
                    break
            except Exception:
                pass
    try:
        return VectorStore(records)
    except TypeError:
        return VectorStore()


if "vector_store" not in ss or ss.get("store_root") != str(STORAGE):
    ss.vector_store = _build_vector_store()
    ss.store_root = str(STORAGE)
store = ss.vector_store

if "database" not in ss:
    ss.database = history.load(STORAGE, account.name)
    start = next((ch for ch in ss.database["chats"] if not ch["messages"]), None)
    if start is None:
        start = history.blank_chat()
        ss.database["chats"].insert(0, start)
    ss.active = start["id"]
    ss.mode = "ARIN"
    ss.friends = "ARIN"
    ss.search = "Otomatis"
    ss.model = MODEL
    ss.api_key = ""
    ss.docs_only = False
    ss.file_version = 0
    ss.profile_version = 0
    ss.error = ""
    ss.pending = ""

ss.setdefault("voice_version", 0)
ss.setdefault("panel", "Obrolan")
ss.setdefault("studio_kind", "Gambar")
ss.setdefault(
    "nav_view",
    "learn" if ss.get("docs_only") else ("studio_" + ss.get("studio_kind", "Gambar") if ss.get("panel") == "Studio" else "chat"),
)
ss.setdefault("search", "Otomatis")
ss.setdefault("academic_pdf", [])
ss.setdefault("staged_uploads", [])
ss.setdefault("learn_style", "Konsep bertahap")
if ss.get("friends") not in FRIENDS:
    ss.friends = ss.get("mode", "ARIN") if ss.get("mode") in FRIENDS else "ARIN"

voice_text = st.query_params.get("voice_text", "").strip()
if voice_text:
    ss.pending = voice_text
    st.query_params.pop("voice_text", None)

db = ss.database
profile = db["profile"]
profile.setdefault("name", account.name)
profile.setdefault("theme", "Gelap")
if profile.get("theme") not in ("Gelap", "Terang"):
    profile["theme"] = "Gelap"
for _pk in ("rail_theme_pick", "side_theme_pick"):
    if _pk in ss and ss[_pk] not in ("Gelap", "Terang"):
        ss[_pk] = profile["theme"]
profile.setdefault("font", "Normal")
profile.setdefault("simple", False)
profile.setdefault("animations", True)

# CSS utama (termasuk assets/styles.css dan sidebar_guard) cukup di-load SEKALI lewat style()
style(ss.mode, profile["theme"], profile["font"])

st.markdown(
    """
    <style>
        .main .block-container {
            display: block !important;
            min-height: auto !important;
            overflow-x: clip !important;
            max-width: 820px !important;
            margin-inline: auto !important;
        }

        /* 1. Rantai flexbox sidebar agar footer akun TIDAK PERNAH ke-crop saat zoom in */
        [data-testid="stSidebar"] {
            height: 100dvh !important;
            max-height: 100dvh !important;
            overflow: hidden !important;
        }
        [data-testid="stSidebar"] > div:first-child,
        [data-testid="stSidebarContent"] {
            display: flex !important;
            flex-direction: column !important;
            height: 100% !important;
            max-height: 100% !important;
            min-height: 0 !important;
            overflow: hidden !important;
        }
        [data-testid="stSidebarHeader"] {
            flex: 0 0 auto !important;
            min-height: 2.6rem !important;
            display: flex !important;
            justify-content: flex-end !important;
            align-items: center !important;
            padding: 0.25rem 0.5rem 0 !important;
            background: var(--side, #111724) !important;
            z-index: 999998 !important;
        }
        [data-testid="stSidebarUserContent"] {
            flex: 1 1 auto !important;
            min-height: 0 !important;
            display: flex !important;
            flex-direction: column !important;
            overflow: hidden !important;
            padding: 0 0.75rem 0.5rem 0.75rem !important;
        }
        [data-testid="stSidebarUserContent"] > div {
            flex: 1 1 auto !important;
            min-height: 0 !important;
            display: flex !important;
            flex-direction: column !important;
            overflow: hidden !important;
        }
        .st-key-sidebar_fixed_top {
            flex: 0 0 auto !important;
        }
        .st-key-side_scroll_area {
            flex: 1 1 auto !important;
            min-height: 0 !important;
            overflow-y: auto !important;
            overflow-x: hidden !important;
            padding-right: 0.15rem !important;
        }
        .st-key-sidebar_footer {
            flex: 0 0 auto !important;
            margin-top: auto !important;
            padding-top: 0.45rem !important;
            padding-bottom: 0.25rem !important;
            border-top: 1px solid var(--edge, #23324d) !important;
            background: var(--side, #111724) !important;
        }

        /* 2. Paksa tombol close/open sidebar selalu muncul & bisa diklik */
        [data-testid="stHeader"] {
            display: flex !important;
            visibility: visible !important;
            opacity: 1 !important;
            position: fixed !important;
            top: 0 !important;
            left: 0 !important;
            right: 0 !important;
            height: 3.2rem !important;
            background: transparent !important;
            pointer-events: none !important;
            z-index: 999990 !important;
        }
        [data-testid="stSidebarCollapseButton"],
        [data-testid="stSidebarCollapseButton"] button,
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="stSidebarCollapsedControl"] button,
        [data-testid="collapsedControl"],
        [data-testid="collapsedControl"] button,
        [data-testid="stExpandSidebarButton"],
        [data-testid="stExpandSidebarButton"] button,
        [data-testid="stSidebarHeader"] button {
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            visibility: visible !important;
            opacity: 1 !important;
            pointer-events: auto !important;
            z-index: 999999 !important;
            color: var(--fg, #f0f4ff) !important;
        }
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"],
        [data-testid="stExpandSidebarButton"] {
            position: fixed !important;
            top: 0.55rem !important;
            left: 0.65rem !important;
            width: 36px !important;
            height: 36px !important;
            border-radius: 10px !important;
            background: var(--surface, #161f30) !important;
            border: 1px solid var(--edge, #334158) !important;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.28) !important;
        }

        /* 3. Styling chat & studio yang sudah ada */
        [data-testid="stChatMessageAvatarCustom"],
        [data-testid="stChatMessageAvatarUser"],
        [data-testid="stChatMessageAvatarAssistant"],
        [data-testid="stChatMessage"] [data-testid="stImage"] {
            display: none !important;
        }
        [data-testid="stChatMessage"] {
            padding: 0.5rem 0.2rem !important;
            gap: 0 !important;
            background: transparent !important;
        }
        [data-testid="stChatMessageContent"] {
            max-width: 100% !important;
        }
        .studio-composer-wrap {
            max-width: 760px;
            margin: 0 auto;
        }
        .learn-banner {
            max-width: 740px;
            margin: 0 auto 0.85rem;
            padding: 0.85rem 1.05rem;
            border-radius: 1rem;
            background: color-mix(in srgb, var(--accent, #3b82f6) 10%, var(--surface, #111b2e));
            border: 1px solid color-mix(in srgb, var(--accent, #3b82f6) 28%, var(--edge, #23324d));
        }
        .learn-banner-title {
            font-size: 0.92rem;
            font-weight: 600;
            margin-bottom: 0.2rem;
        }
        .learn-banner-sub {
            font-size: 0.8rem;
            color: var(--muted, #94a3b8);
        }
        .composer-staged-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.35rem;
            padding: 0 0.5rem 0.38rem;
        }
        .composer-note {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            font-size: 0.76rem;
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            background: var(--surface, #111b2e);
            border: 1px solid var(--edge, #23324d);
            color: var(--fg, #e6edf7);
        }
        .mode-menu-title {
            font-size: 0.76rem;
            font-weight: 600;
            color: var(--muted, #94a3b8);
            padding: 0.05rem 0.1rem 0.3rem;
        }
        .mode-row-avatar {
            width: 24px;
            height: 24px;
            object-fit: contain;
            display: block;
            margin: 0 auto;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


_logo_icon = ASSETS / "logo_icon.png"
_logo_full = ASSETS / ("logo_full_light.png" if profile["theme"] == "Terang" else "logo_full_dark.png")


def save():
    history.save(db, STORAGE)


def new_chat(force_fresh=False):
    ss.panel = "Obrolan"
    ss.docs_only = False
    ss.nav_view = "chat"
    if not force_fresh:
        for ch in db["chats"]:
            if not ch["messages"]:
                ss.active = ch["id"]
                ss.error = ""
                return
    ch = history.blank_chat()
    db["chats"].insert(0, ch)
    ss.active = ch["id"]
    ss.error = ""
    save()


def chat():
    return next((c for c in db["chats"] if c["id"] == ss.active), db["chats"][0])


def choose_mode(name):
    ss.mode = name
    ss.friends = name


def _open_studio(kind):
    ss.studio_kind = kind
    ss.panel = "Studio"
    ss.docs_only = False
    ss.nav_view = f"studio_{kind}"


def safe_upload(upload):
    data = upload.getvalue()
    ext = Path(upload.name).suffix.lower()
    allowed = set(EXTENSIONS) | IMAGE_EXTS | VIDEO_EXTS
    if ext not in allowed:
        raise ValueError(f"Format file {ext or 'ini'} tidak didukung.")
    name = re.sub(r"[^\w.-]", "_", Path(upload.name).stem)[:65].strip("._") or "dokumen"
    digest = hashlib.sha256(data).hexdigest()[:10]
    path = DATA / "uploads" / (name + "_" + digest + ext)
    if not path.exists():
        path.write_bytes(data)
    rel = path.relative_to(DATA).as_posix()
    is_img = ext in IMAGE_EXTS
    is_vid = ext in VIDEO_EXTS
    saved_img = save_image(data, STORAGE, ext=ext) if is_img else None
    return {
        "name": upload.name,
        "rel": rel,
        "ext": ext,
        "is_img": is_img,
        "is_vid": is_vid,
        "image": saved_img,
    }


def show_sources(items, prefix):
    if not items:
        return
    with st.expander("Sumber jawaban"):
        for i, s in enumerate(items):
            with st.container(border=True):
                st.text(f"[{s['id']}] {s['source']}")
                if s.get("page"):
                    st.caption(f"Halaman PDF {s['page']}" + (f" · {s['chapter']}" if s.get("chapter") else ""))
                if s.get("excerpt"):
                    st.text(s["excerpt"])
                if safe_url(s.get("url", "")):
                    st.link_button("Buka sumber", s["url"], key=f"{prefix}_web_{i}")
                elif str(s.get("source_key", "")).startswith("file:"):
                    f = (DATA / s["source_key"][5:]).resolve()
                    if f.is_relative_to(DATA.resolve()) and f.is_file() and f.stat().st_size <= MAX_FILE:
                        st.download_button(
                            "Buka dokumen",
                            f.read_bytes(),
                            file_name=f.name,
                            key=f"{prefix}_{i}",
                            on_click="ignore",
                        )


def render_messages(messages):
    for i, m in enumerate(messages):
        role = m.get("role")
        content_md = plain_markdown(m.get("content", ""))
        if role == "user":
            safe_text = html.escape(content_md).replace("\n", "<br>")
            st.html(
                f'<div class="chat-msg-row is-user">'
                f'<div class="chat-bubble-user">{safe_text}</div>'
                f'</div>'
            )
            for pic in m.get("images", []):
                raw = load_image(pic["file"], STORAGE)
                if raw:
                    encoded = base64.b64encode(raw).decode("ascii")
                    st.html(
                        f'<div class="chat-msg-row is-user">'
                        f'<img src="data:image/jpeg;base64,{encoded}" '
                        f'style="max-width:100%;width:240px;border-radius:14px" alt="Lampiran">'
                        f'</div>'
                    )
            for doc in m.get("documents", []):
                st.html(
                    f'<div class="chat-msg-row is-user">'
                    f'<span class="composer-note">📎 {html.escape(doc)}</span>'
                    f'</div>'
                )
        else:
            speaker = (m.get("speaker") or ss.mode or "ARIN").upper()
            lvl = MODE_META.get(speaker, ("", ""))[0]
            hex_col = SPEAKER_HEX.get(speaker, "#60a5fa")
            av_url = speaker_avatar_url(speaker)
            badge_html = (
                f'<div class="chat-avatar-badge" style="--sp-color:{hex_col};">'
                f'<img src="{av_url}" alt="{html.escape(speaker)}">'
                f'</div>'
                if av_url
                else ""
            )
            label_txt = f"{speaker} · {lvl}" if lvl else speaker
            row_cols = st.columns([0.065, 0.935], vertical_alignment="top", gap="small")
            with row_cols[0]:
                st.html(
                    f'<div class="chat-msg-row is-assistant" style="--sp-color:{hex_col};">'
                    f'{badge_html}'
                    f'</div>'
                )
            with row_cols[1]:
                st.html(
                    f'<div class="chat-assistant-col" style="--sp-color:{hex_col};">'
                    f'<div class="chat-speaker-tag">{html.escape(label_txt)}</div>'
                    f'</div>'
                )
                with st.container(key=f"ai_bubble_{ss.active}_{i}", border=True):
                    st.markdown(content_md)
                for pic in m.get("images", []):
                    raw = load_image(pic["file"], STORAGE)
                    if raw:
                        encoded = base64.b64encode(raw).decode("ascii")
                        st.html(
                            f'<img src="data:image/jpeg;base64,{encoded}" '
                            f'style="max-width:100%;width:260px;border-radius:14px;margin-top:.35rem" alt="Lampiran">'
                        )
                for doc in m.get("documents", []):
                    st.caption("📎 " + doc)
                speech(m["content"], f"{ss.active}_{i}")
                if calc := m.get("calculation"):
                    with st.expander("Hasil kalkulator", expanded=True):
                        st.text(calc["detail"])
                        st.caption("Dihitung langsung dengan Python.")
                show_sources(m.get("sources", []), f"source_{i}")
                suggestions = m.get("web_suggestions", [])
                if suggestions:
                    st.caption("Google Search · Saran pencarian")
                    for k, suggestion in enumerate(suggestions):
                        if safe_url(suggestion.get("url", "")):
                            st.link_button(suggestion["title"], suggestion["url"], key=f"suggest_{i}_{k}")
                if m.get("web_failed"):
                    st.caption("Pencarian web tidak tersedia pada permintaan ini. Jawaban memakai pengetahuan umum atau sumber lokal.")
                elif m.get("web_requested") and not m.get("web_found"):
                    st.caption("Pencarian web diizinkan, tetapi kutipan web tidak dikembalikan. Jawaban belum terverifikasi web.")
                elif m.get("grounded") and not any(s.get("id", "").startswith("W") for s in m.get("sources", [])) and not suggestions:
                    st.caption("Tautan pencarian hanya tersedia pada sesi pencarian. Ulangi pertanyaan untuk memeriksa sumber terbaru.")


def _rail_go_chat():
    new_chat()


def _rail_toggle_academic():
    ss.panel = "Obrolan"
    ss.docs_only = not ss.docs_only
    ss.nav_view = "learn" if ss.docs_only else "chat"


def _sync_pref(field, source_key):
    val = ss[source_key]
    profile[field] = val
    for p in ("rail", "side"):
        k = f"{p}_{field}_pick"
        if k in ss and k != source_key:
            ss[k] = val
    save()


def _sync_search_pref(source_key):
    ss.search = ss[source_key]
    for p in ("rail", "side"):
        k = f"{p}_search_pick"
        if k in ss and k != source_key:
            ss[k] = ss.search


def _sync_academic_pdf_pref(source_key):
    ss.academic_pdf = list(ss[source_key])
    for p in ("rail", "side"):
        k = f"{p}_academic_pdf_pick"
        if k in ss and k != source_key:
            ss[k] = list(ss[source_key])


def _render_settings_menu(prefix):
    for field in ("theme", "font", "simple", "animations"):
        k = f"{prefix}_{field}_pick"
        if k not in ss:
            ss[k] = profile[field]
    st.html('<div class="settings-section-label">Akun</div>')
    _nm = st.text_input(
        "Nama profil",
        value=profile["name"],
        max_chars=40,
        key=f"{prefix}_name_ed",
        label_visibility="collapsed",
        placeholder="Nama profil",
    )
    if st.button("Simpan nama", icon=":material/person:", key=f"{prefix}_save_name", width="stretch"):
        profile["name"] = _nm.strip() or account.name
        save()
        st.rerun()
    if is_guest:
        if st.button("Masuk / Daftar", icon=":material/login:", key=f"{prefix}_login_btn", width="stretch"):
            ss.show_login = True
            st.rerun()
    else:
        st.button(
            "Keluar dari akun",
            icon=":material/logout:",
            key=f"{prefix}_logout_btn",
            on_click=sign_out,
            width="stretch",
        )

    st.html('<div class="settings-section-label">Preferensi</div>')
    st.selectbox(
        "Tema",
        ["Gelap", "Terang"],
        key=f"{prefix}_theme_pick",
        on_change=_sync_pref,
        args=("theme", f"{prefix}_theme_pick"),
    )
    st.selectbox(
        "Ukuran huruf",
        ["Normal", "Besar", "Sangat Besar"],
        key=f"{prefix}_font_pick",
        on_change=_sync_pref,
        args=("font", f"{prefix}_font_pick"),
    )
    st.toggle(
        "Bahasa sederhana",
        key=f"{prefix}_simple_pick",
        on_change=_sync_pref,
        args=("simple", f"{prefix}_simple_pick"),
    )
    st.toggle(
        "Animasi maskot",
        key=f"{prefix}_anim_pick",
        on_change=_sync_pref,
        args=("animations", f"{prefix}_anim_pick"),
    )

    st.html('<div class="settings-section-label">Sumber &amp; pencarian</div>')
    _search_key = f"{prefix}_search_pick"
    if _search_key not in ss:
        ss[_search_key] = ss.get("search", "Otomatis")
    st.selectbox(
        "Pencarian internet",
        ["Otomatis", "Selalu", "Mati"],
        key=_search_key,
        disabled=ss.docs_only,
        on_change=_sync_search_pref,
        args=(_search_key,),
    )
    _pdf_inv = {
        key: label
        for key, label in indexer.inventory()
        if key.startswith("file:") and key.lower().endswith(".pdf")
    }
    if _pdf_inv:
        _pdf_key = f"{prefix}_academic_pdf_pick"
        if _pdf_key not in ss:
            _default_pdfs = list(ss.get("academic_pdf", []))
            if not _default_pdfs and len(_pdf_inv) == 1:
                _default_pdfs = list(_pdf_inv)
            ss[_pdf_key] = [k for k in _default_pdfs if k in _pdf_inv]
        st.multiselect(
            "PDF pedoman akademik",
            list(_pdf_inv),
            format_func=lambda key: _pdf_inv[key],
            key=_pdf_key,
            on_change=_sync_academic_pdf_pref,
            args=(_pdf_key,),
        )

    st.html('<div class="settings-section-label">Data &amp; privasi</div>')
    st.caption("1. Pilih kedalaman · 2. Ketik atau lampirkan · 3. Baca jawaban & sumber.")
    if st.checkbox("Konfirmasi hapus semua riwayat", key=f"{prefix}_confirm_wipe"):
        if st.button("Hapus riwayat dan gambar", icon=":material/delete:", key=f"{prefix}_wipe_btn", width="stretch"):
            db["chats"] = []
            new_chat()
            media_dir = STORAGE / "media"
            if media_dir.exists():
                for f in media_dir.glob("*.jpg"):
                    f.unlink()
            save()
            st.rerun()


academic = bool(ss.docs_only)
academic_sources = list(ss.get("academic_pdf", [])) if academic else []
allowed_pdf_keys = [k[5:] for k in academic_sources if k.startswith("file:")]

_account_email = getattr(account, "email", "") or profile.get("email", "")
_sub_label = _account_email or ("Mode tamu" if is_guest else "Akun lokal")

with st.sidebar:
    with st.container(key="sidebar_fixed_top"):
        if _logo_full.is_file():
            with st.container(key="sidebar_logo_wrap"):
                st.image(str(_logo_full), width=116)
        else:
            st.markdown("## BloopAI")

        if _in_login_page:
            st.caption("Halaman akun lokal")
            if st.button("Kembali ke obrolan", icon=":material/arrow_back:", key="back_to_chat", width="stretch"):
                ss.show_login = False
                st.rerun()
        else:
            if is_guest:
                st.button(
                    "Masuk / Daftar",
                    key="open_login",
                    icon=":material/login:",
                    width="stretch",
                    on_click=lambda: ss.update(show_login=True),
                )
            st.button(
                "Percakapan baru",
                icon=":material/edit_square:",
                key="side_new_chat",
                type="primary" if ss.nav_view == "chat" else "secondary",
                width="stretch",
                on_click=new_chat,
            )
            st.button(
                "Belajar",
                icon=":material/school:",
                key="side_academic",
                type="primary" if ss.nav_view == "learn" else "secondary",
                width="stretch",
                on_click=_rail_toggle_academic,
            )
            st.caption("Studio")
            for kind, ic in (("Lagu", ":material/music_note:"), ("Gambar", ":material/image:"), ("Video", ":material/movie:")):
                st.button(
                    kind,
                    icon=ic,
                    key=f"side_studio_{kind.lower()}",
                    type="primary" if ss.nav_view == f"studio_{kind}" else "secondary",
                    width="stretch",
                    on_click=_open_studio,
                    args=(kind,),
                )

    if not _in_login_page:
        with st.container(key="side_scroll_area"):
            query = st.text_input(
                "Cari obrolan",
                placeholder="Cari obrolan…",
                label_visibility="collapsed",
                key="side_search_input",
            )
            for title, pinned in [("Disematkan", True), ("Semua", False)]:
                group = [
                    c for c in db["chats"]
                    if c.get("pinned", False) == pinned
                    and bool(c.get("messages"))
                    and query.casefold() in c["title"].casefold()
                ]
                if group:
                    st.caption(title)
                    for ch in group[:30]:
                        _active = ch["id"] == ss.active and ss.nav_view == "chat"
                        if st.button(
                            ch["title"],
                            key="open_" + ch["id"],
                            type="primary" if _active else "secondary",
                            width="stretch",
                        ):
                            ss.active = ch["id"]
                            ss.error = ""
                            ss.panel = "Obrolan"
                            ss.docs_only = False
                            ss.nav_view = "chat"
                            st.rerun()

        with st.container(key="sidebar_footer"):
            _initials = "".join(w[0].upper() for w in profile["name"].split()[:2]) or "P"
            _f_left, _f_right = st.columns([0.82, 0.18], vertical_alignment="center", gap="small")
            with _f_left:
                st.html(
                    f'<div class="sidebar-profile-row">'
                    f'<div class="rail-avatar">{_initials}</div>'
                    f'<div class="sidebar-profile-meta">'
                    f'<div class="sidebar-profile-name">{html.escape(profile["name"])}</div>'
                    f'<div class="sidebar-profile-sub">{html.escape(_sub_label)}</div>'
                    f'</div></div>'
                )
            with _f_right:
                with st.popover("", icon=":material/settings:", help="Pengaturan"):
                    _render_settings_menu("side")

with st.container(key="mini_rail"):
    if _logo_icon.is_file():
        st.html(
            f'<div class="rail-logo-wrap">'
            f'<img src="data:image/png;base64,{base64.b64encode(_logo_icon.read_bytes()).decode("ascii")}" alt="BloopAI">'
            f'</div>'
        )
    st.button("", key="rail_new", icon=":material/edit_square:", help="Obrolan baru", on_click=_rail_go_chat)
    st.button("", key="rail_academic", icon=":material/school:", help="Belajar (PDF)", on_click=_rail_toggle_academic)
    st.button("", key="rail_song", icon=":material/music_note:", help="Studio Lagu", on_click=_open_studio, args=("Lagu",))
    st.button("", key="rail_image", icon=":material/image:", help="Studio Gambar", on_click=_open_studio, args=("Gambar",))
    st.button("", key="rail_video", icon=":material/movie:", help="Studio Video", on_click=_open_studio, args=("Video",))
    with st.container(key="mini_rail_bottom"):
        with st.popover("", icon=":material/settings:", help="Pengaturan"):
            _render_settings_menu("rail")
        _rail_init = "".join(w[0].upper() for w in profile["name"].split()[:2]) or "P"
        st.html(f'<div class="rail-avatar" title="{html.escape(profile["name"])}">{_rail_init}</div>')

if _in_login_page:
    require_account()


@st.fragment(run_every=60)
def welcome():
    hero(profile["theme"], profile["animations"], profile["name"])


current = chat()
with st.container(key="top_chat_actions"):
    with st.popover("", icon=":material/more_vert:", help="Opsi obrolan"):
        if st.button("Lepas sematan" if current.get("pinned") else "Sematkan", icon=":material/push_pin:", key="top_pin", width="stretch"):
            current["pinned"] = not current.get("pinned", False)
            save()
            st.rerun()
        _new_title = st.text_input(
            "Ganti nama",
            value=current["title"],
            key="top_rename_input_" + current["id"],
            max_chars=100,
            label_visibility="collapsed",
            placeholder="Judul obrolan",
        )
        if st.button("Ganti nama", icon=":material/edit:", key="top_rename_btn", width="stretch"):
            current["title"] = _new_title.strip() or "Obrolan"
            save()
            st.rerun()
        if st.button("Hapus", icon=":material/delete:", key="top_delete_btn", width="stretch"):
            if len(db["chats"]) > 1:
                db["chats"].remove(current)
                new_chat()
            else:
                current["messages"] = []
                current["title"] = "Obrolan baru"
            save()
            st.rerun()

on_studio = ss.panel == "Studio"
if current["messages"] and not on_studio and not _in_login_page:
    render_messages(current["messages"])
stage = st.empty()
if not current["messages"] and not on_studio and not _in_login_page:
    with stage.container():
        welcome()

if on_studio and not _in_login_page:
    kind = ss.studio_kind
    cfg = STUDIO_OPTIONS.get(kind, STUDIO_OPTIONS["Gambar"])
    studio_banner(STUDIO_BANNER_KEY.get(kind, "image"), animate=profile["animations"])

    st.html('<div class="studio-composer-wrap">')
    c_opt1, c_opt2 = st.columns([1.25, 1], gap="small")
    with c_opt1:
        picked_primary = st.selectbox(cfg["primary_label"], cfg["primary"], key=f"studio_primary_{kind}")
    with c_opt2:
        picked_secondary = st.selectbox(cfg["secondary_label"], cfg["secondary"], key=f"studio_secondary_{kind}")

    topic_key = f"studio_topic_{kind}"
    ss.setdefault(topic_key, "")

    idea_cols = st.columns(len(cfg["ideas"]), gap="small")
    for idx, (chip_label, idea_text) in enumerate(cfg["ideas"]):
        if idea_cols[idx].button(f"💡 {chip_label}", key=f"studio_idea_{kind}_{idx}", width="stretch"):
            ss[topic_key] = idea_text
            st.rerun()

    topic_val = st.text_input(
        f"Ide / prompt {kind.lower()}",
        key=topic_key,
        placeholder=cfg["placeholder"],
        label_visibility="collapsed",
    )
    if st.button(f"Kirim ke obrolan ({kind})", key=f"studio_send_{kind}", type="primary", width="stretch"):
        base = STUDIO_PROMPTS.get(kind, "")
        detail = topic_val.strip() or "ide bebas"
        new_chat(force_fresh=True)
        ss.pending = f"{base}{detail} ({picked_primary}, {picked_secondary})"
        st.rerun()
    st.html("</div>")

if not _in_login_page and not on_studio:
    if academic:
        _pdf_count = len(ss.get("academic_pdf", []))
        _pdf_note = f"{_pdf_count} PDF pedoman dipilih" if _pdf_count else "Semua materi lokal terindeks"
        st.html(
            f'<div class="learn-banner">'
            f'<div class="learn-banner-title">Mode Belajar · Tutor Akademik</div>'
            f'<div class="learn-banner-sub">Jawaban diprioritaskan ke materi/PDF lokal tanpa pencarian internet bebas · {_pdf_note}</div>'
            f'</div>'
        )
        _lp_cols = st.columns(len(LEARN_PRESETS), gap="small")
        for _idx, (_lp_label, _lp_prefix) in enumerate(LEARN_PRESETS.items()):
            if _lp_cols[_idx].button(
                f"{'✓ ' if ss.learn_style == _lp_label else ''}{_lp_label}",
                key=f"learn_preset_{_idx}",
                type="primary" if ss.learn_style == _lp_label else "secondary",
                width="stretch",
            ):
                ss.learn_style = _lp_label
                st.rerun()

    with st.container(key="composer"):
        if ss.staged_uploads:
            chips = "".join(
                f'<span class="composer-note">'
                f'{"🖼️" if item.get("is_img") else ("🎬" if item.get("is_vid") else "📎")} '
                f'{html.escape(item["name"])}</span>'
                for item in ss.staged_uploads
            )
            st.html(f'<div class="composer-staged-row">{chips}</div>')

        _c_file, _c_input, _c_mode, _c_voice = st.columns(
            [0.065, 0.595, 0.25, 0.09],
            vertical_alignment="center",
            gap="small",
        )
        with _c_file:
            with st.container(key="composer_direct_upload"):
                all_exts = sorted(
                    {ext.lstrip(".") for ext in (set(EXTENSIONS) | IMAGE_EXTS | VIDEO_EXTS)}
                )
                uploads = st.file_uploader(
                    "+",
                    type=all_exts,
                    accept_multiple_files=True,
                    label_visibility="collapsed",
                    key=f"up_{ss.file_version}",
                )
                if uploads:
                    n_docs = sum(1 for f in uploads if Path(f.name).suffix.lower() not in (IMAGE_EXTS | VIDEO_EXTS))
                    n_imgs = sum(1 for f in uploads if Path(f.name).suffix.lower() in IMAGE_EXTS)
                    n_vids = sum(1 for f in uploads if Path(f.name).suffix.lower() in VIDEO_EXTS)

                    if n_docs > LIMIT_DOCS:
                        st.warning(f"Maksimal {LIMIT_DOCS} dokumen sekali kirim.")
                    elif n_imgs > LIMIT_IMAGES:
                        st.warning(f"Maksimal {LIMIT_IMAGES} gambar sekali kirim.")
                    elif n_vids > LIMIT_VIDEOS:
                        st.warning(f"Maksimal {LIMIT_VIDEOS} video sekali kirim.")
                    else:
                        staged = []
                        for up in uploads:
                            try:
                                staged.append(safe_upload(up))
                            except ValueError as exc:
                                st.warning(str(exc))
                        ss.staged_uploads = staged

        with _c_input:
            prompt = st.chat_input(
                "Tanya materi / minta latihan di Mode Belajar…" if academic else "Ketik pesan di BloopAI…",
                key=f"chat_in_{ss.voice_version}",
            )

        with _c_mode:
            _cur_mode = ss.mode if ss.mode in MODE_META else "ARIN"
            _cur_label, _cur_desc = MODE_META[_cur_mode]
            _cur_hex = SPEAKER_HEX.get(_cur_mode, "#60a5fa")
            _av_url = speaker_avatar_url(_cur_mode)
            _pill_css = (
                f'<style>'
                f'.st-key-modepicker{{--mode-hex:{_cur_hex};}}'
                f'.st-key-modepicker [data-testid="stPopoverButton"]{{'
                f'position:relative;padding-left:2.05rem!important;'
                f'border-color:color-mix(in srgb,{_cur_hex} 55%,var(--edge))!important;'
                f'background:color-mix(in srgb,{_cur_hex} 14%,var(--surface))!important;}}'
                + (
                    f'.st-key-modepicker [data-testid="stPopoverButton"]::before{{'
                    f'content:"";position:absolute;left:0.48rem;top:50%;transform:translateY(-50%);'
                    f'width:20px;height:20px;border-radius:50%;'
                    f'background:url("{_av_url}") center/contain no-repeat;}}'
                    if _av_url
                    else ""
                )
                + f'</style>'
            )
            st.html(_pill_css)
            with st.container(key="modepicker"):
                with st.popover(f"{_cur_mode} · {_cur_label}", width="stretch"):
                    st.html('<div class="mode-menu-title">Pilih kedalaman jawaban</div>')
                    for _m_name, (_m_lvl, _m_desc) in MODE_META.items():
                        _is_active = _m_name == _cur_mode
                        _row_av, _row_btn = st.columns([0.16, 0.84], vertical_alignment="center", gap="small")
                        _row_url = speaker_avatar_url(_m_name)
                        with _row_av:
                            if _row_url:
                                st.html(
                                    f'<img class="mode-row-avatar" src="{_row_url}" alt="{html.escape(_m_name)}">'
                                )
                        with _row_btn:
                            _btn_label = f"✓ {_m_lvl}" if _is_active else _m_lvl
                            if st.button(
                                _btn_label,
                                key=f"mode_pick_{_m_name}",
                                type="primary" if _is_active else "secondary",
                                width="stretch",
                            ):
                                choose_mode(_m_name)
                                st.rerun()
                            st.caption(_m_desc)

        with _c_voice:
            voice_recorder(key=f"voice_{ss.voice_version}")

    if ss.pending and not prompt:
        prompt = ss.pending
        ss.pending = ""

    if prompt:
        current = chat()
        if not current["messages"]:
            current["title"] = prompt[:48].strip() or "Obrolan baru"

        images_meta = []
        images_payload = []
        docs_meta = []
        doc_keys = []
        for item in ss.staged_uploads:
            if item.get("is_img") and item.get("image"):
                images_meta.append(item["image"])
                raw = load_image(item["image"]["file"], STORAGE)
                if raw:
                    images_payload.append((item["name"], raw))
            else:
                docs_meta.append(item["name"])
                if item.get("rel"):
                    doc_keys.append(item["rel"])

        effective_prompt = (
            f"{LEARN_PRESETS.get(ss.learn_style, '')}{prompt}"
            if academic and not prompt.startswith(tuple(LEARN_PRESETS.values()))
            else prompt
        )

        current["messages"].append(
            {
                "role": "user",
                "content": prompt,
                "images": images_meta,
                "documents": docs_meta,
            }
        )
        ss.staged_uploads = []
        ss.file_version += 1
        save()

        with stage.container():
            loading(ss.mode, profile["animations"])

        reply = answer(
            effective_prompt,
            store=store,
            history=current["messages"][:-1],
            images=images_payload,
            api_key=ss.api_key or KEY,
            model=ss.model,
            mode=ss.mode,
            friends=ss.friends,
            simple=profile["simple"],
            docs_only=academic,
            search="Mati" if academic else ss.search,
            document_keys=doc_keys,
            allowed_sources=allowed_pdf_keys if academic else None,
        )
        stage.empty()
        if isinstance(reply, dict):
            msgs = reply.get("messages") or []
            if msgs:
                for m in msgs:
                    m_copy = dict(m)
                    m_copy.setdefault("role", "assistant")
                    m_copy.setdefault("speaker", ss.mode)
                    if reply.get("sources"):
                        m_copy.setdefault("sources", reply["sources"])
                    if reply.get("calculation"):
                        m_copy.setdefault("calculation", reply["calculation"])
                    m_copy.setdefault("web_requested", reply.get("web_requested", False))
                    m_copy.setdefault("web_found", reply.get("web_found", False))
                    m_copy.setdefault("web_suggestions", reply.get("web_suggestions", []))
                    m_copy.setdefault("web_failed", reply.get("web_failed", False))
                    current["messages"].append(m_copy)
            else:
                current["messages"].append({"role": "assistant", "content": str(reply), "speaker": ss.mode})
        else:
            current["messages"].append({"role": "assistant", "content": str(reply), "speaker": ss.mode})
        save()
        st.rerun()
