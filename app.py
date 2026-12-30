import base64
import hashlib
import html
from pathlib import Path
import re
from uuid import uuid4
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
    "SHINI": ("Hemat", "Cepat · Limit aman"),
    "ARIN": ("Biasa", "Sedang · Seimbang"),
    "NINI": ("Tinggi", "Kompleks · Limit lebih cepat"),
    "AMI": ("Sangat Tinggi", "Maksimal · Limit paling cepat"),
}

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

ss = st.session_state
_in_login_page = bool(ss.get("show_login") and "account" not in ss)

is_guest = "account" not in ss
account = ss["account"] if not is_guest else _Account("guest", "Tamu")
STORAGE = (_ROOT_STORAGE / "guest") if is_guest else account.root
DATA = STORAGE / "data"
indexer = Indexer(DATA, STORAGE)
for d in (DATA, DATA / "uploads", STORAGE):
    d.mkdir(exist_ok=True, parents=True)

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
ss.setdefault("nav_view", "learn" if ss.get("docs_only") else ("studio_" + ss.get("studio_kind", "Gambar") if ss.get("panel") == "Studio" else "chat"))
ss.setdefault("search", "Otomatis")
ss.setdefault("academic_pdf", [])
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

style(ss.mode, profile["theme"], profile["font"])

st.markdown(
    """
    <style>
        /* Sidebar dasar: flex kolom penuh agar footer akun bisa diam di bawah */
        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div,
        [data-testid="stSidebarContent"] {
            display: flex !important;
            flex-direction: column !important;
            visibility: visible !important;
            opacity: 1 !important;
        }
        [data-testid="stSidebar"] > div {
            height: 100vh !important;
            max-height: 100vh !important;
            overflow: hidden !important;
        }
        [data-testid="stSidebarContent"] {
            flex: 1 1 auto !important;
            overflow-y: auto !important;
            padding-bottom: 5.5rem !important;
        }
        [data-testid="stSidebar"] img {
            max-width: 100% !important;
            height: auto !important;
            object-fit: contain !important;
        }

        /* Logo bloopAI di tengah sidebar */
        .st-key-sidebar_logo_wrap {
            display: flex !important;
            justify-content: center !important;
            align-items: center !important;
            width: 100% !important;
            margin-bottom: 0.35rem !important;
        }
        .st-key-sidebar_logo_wrap [data-testid="stImage"],
        .st-key-sidebar_logo_wrap [data-testid="stImage"] > div {
            display: flex !important;
            justify-content: center !important;
            width: 100% !important;
        }

        /* Semua tombol & item menu di sidebar rata kiri seperti Gemini */
        [data-testid="stSidebar"] .stButton button,
        [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"],
        [data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {
            justify-content: flex-start !important;
            text-align: left !important;
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
        }
        [data-testid="stSidebar"] .stButton button > div,
        [data-testid="stSidebar"] .stButton button p {
            justify-content: flex-start !important;
            text-align: left !important;
            width: 100% !important;
        }
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
            text-align: left !important;
        }

        /* Footer akun tetap di paling bawah, tidak ikut ter-scroll */
        .st-key-sidebar_footer {
            position: fixed !important;
            bottom: 0 !important;
            left: 0 !important;
            width: 18rem !important;
            max-width: 100% !important;
            z-index: 9999 !important;
            padding: 0.65rem 0.85rem 0.75rem !important;
            background: var(--side, #111724) !important;
            border-top: 1px solid var(--edge, #334158) !important;
            box-sizing: border-box !important;
        }
        [data-testid="stSidebar"][aria-expanded="false"] .st-key-sidebar_footer {
            display: none !important;
        }

        [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapseButton"],
        [data-testid="stSidebarCollapseButton"] button {
            display: flex !important;
            visibility: visible !important;
            opacity: 1 !important;
            pointer-events: auto !important;
            z-index: 100000 !important;
        }
        [data-testid="stSidebar"][aria-expanded="true"] ~ .stApp .st-key-mini_rail,
        section[data-testid="stSidebar"][aria-expanded="true"] + div .st-key-mini_rail {
            display: none !important;
        }

        /* Area utama tetap rapi di tengah; saat sidebar ditutup otomatis geser ke tengah penuh */
        .main .block-container {
            display: block !important;
            min-height: auto !important;
            overflow-x: clip !important;
            max-width: 860px !important;
            margin-left: auto !important;
            margin-right: auto !important;
            transition: max-width .22s ease, padding .22s ease, margin .22s ease;
        }
        [data-testid="stSidebar"][aria-expanded="false"] ~ [data-testid="stAppViewContainer"] [data-testid="stMain"],
        body:has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stMain"] {
            margin-left: 0 !important;
            width: 100% !important;
            display: flex !important;
            justify-content: center !important;
        }
        [data-testid="stSidebar"][aria-expanded="false"] ~ .stApp .main .block-container,
        section[data-testid="stSidebar"][aria-expanded="false"] + div .main .block-container,
        body:has([data-testid="stSidebar"][aria-expanded="false"]) .main .block-container {
            width: 100% !important;
            max-width: 860px !important;
            margin-left: auto !important;
            margin-right: auto !important;
            padding-left: 1.25rem !important;
            padding-right: 1.25rem !important;
        }
        body:has([data-testid="stSidebar"][aria-expanded="false"]) .st-key-composer,
        body:has([data-testid="stSidebar"][aria-expanded="false"]) .studio-chat-stage,
        body:has([data-testid="stSidebar"][aria-expanded="false"]) .studio-composer-wrap,
        body:has([data-testid="stSidebar"][aria-expanded="false"]) .composer-note {
            max-width: 820px !important;
            margin-left: auto !important;
            margin-right: auto !important;
        }
        @media (max-width: 768px) {
            body:has([data-testid="stSidebar"][aria-expanded="false"]) .main .block-container {
                max-width: 100% !important;
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
            }
        }

        [data-testid="stChatMessageAvatarCustom"],
        [data-testid="stChatMessageAvatarUser"],
        [data-testid="stChatMessageAvatarAssistant"],
        [data-testid="stChatMessage"] [data-testid="stImage"] {
            display: none !important;
        }
        [data-testid="stChatMessage"] {
            padding: 0.65rem 0.25rem !important;
            gap: 0 !important;
            background: transparent !important;
        }
        [data-testid="stChatMessageContent"] {
            max-width: 100% !important;
        }
        .studio-composer-wrap {
            max-width: 780px;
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
    if ext not in EXTENSIONS or len(data) > MAX_FILE:
        raise ValueError("Format dokumen tidak didukung atau lebih dari 20 MB.")
    name = re.sub(r"[^\w.-]", "_", Path(upload.name).stem)[:65].strip("._") or "dokumen"
    digest = hashlib.sha256(data).hexdigest()[:10]
    path = DATA / "uploads" / (name + "_" + digest + ext)
    if not path.exists():
        path.write_bytes(data)
    return path.relative_to(DATA).as_posix()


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
                        f'style="max-width:100%;width:280px;border-radius:16px" alt="Lampiran">'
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
            row_cols = st.columns([0.08, 0.92], vertical_alignment="top", gap="small")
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
                with st.container(key=f"ai_bubble_{ss.active}_{i}"):
                    st.markdown(content_md)
                st.html(
                    f'<style>'
                    f'.st-key-ai_bubble_{ss.active}_{i}{{'
                    f'max-width:min(860px,100%);padding:.82rem 1.08rem;'
                    f'border-radius:6px 20px 20px 20px;'
                    f'background:color-mix(in srgb,{hex_col} 9%,var(--glass));'
                    f'border:1px solid color-mix(in srgb,{hex_col} 30%,var(--edge));'
                    f'box-shadow:var(--shadow);}}'
                    f'</style>'
                )
                for pic in m.get("images", []):
                    raw = load_image(pic["file"], STORAGE)
                    if raw:
                        encoded = base64.b64encode(raw).decode("ascii")
                        st.html(
                            f'<img src="data:image/jpeg;base64,{encoded}" '
                            f'style="max-width:100%;width:300px;border-radius:16px;margin-top:.35rem" alt="Lampiran">'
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

_account_email = getattr(account, "email", "") or profile.get("email", "")
_sub_label = _account_email or ("Mode tamu" if is_guest else "Akun lokal")

with st.sidebar:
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

        query = st.text_input("Cari obrolan", placeholder="Cari obrolan…", label_visibility="collapsed", key="side_search_input")
        for title, pinned in [("Disematkan", True), ("Semua", False)]:
            group = [
                c for c in db["chats"]
                if c.get("pinned", False) == pinned
                and (c.get("messages") or c["id"] == ss.active)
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

        if is_guest:
            st.button("Masuk / Daftar", key="open_login", icon=":material/login:", width="stretch", on_click=lambda: ss.update(show_login=True))

        with st.container(key="sidebar_footer"):
            _fc1, _fc2 = st.columns([4.4, 1], vertical_alignment="center")
            _initials = "".join(w[0].upper() for w in profile["name"].split()[:2]) or "P"
            with _fc1:
                st.html(
                    f'<div class="sidebar-profile-row">'
                    f'<div class="rail-avatar">{_initials}</div>'
                    f'<div class="sidebar-profile-meta">'
                    f'<div class="sidebar-profile-name">{html.escape(profile["name"])}</div>'
                    f'<div class="sidebar-profile-sub">{html.escape(_sub_label)}</div>'
                    f'</div></div>'
                )
            with _fc2:
                with st.popover("", icon=":material/settings:", help="Pengaturan"):
                    _render_settings_menu("side")

if _in_login_page:
    require_account()

with st.container(key="mini_rail"):
    if _logo_icon.is_file():
        st.image(str(_logo_icon), width=34)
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
if current["messages"] and not on_studio:
    render_messages(current["messages"])
stage = st.empty()
if not current["messages"] and not on_studio:
    with stage.container():
        welcome()

submission = None
if on_studio:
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
        ss.pending = f"{base}{detail} | {cfg['primary_label']}: {picked_primary} | {cfg['secondary_label']}: {picked_secondary}"
        st.rerun()
    st.html('</div>')
else:
    if ss.error:
        st.warning(ss.error)
        if current["messages"] and current["messages"][-1]["role"] == "user":
            if st.button("Coba jawab lagi", icon=":material/refresh:"):
                ss.pending_retry = True
    with st.container(key="composer"):
        _c_in, _c_mode, _c_mic = st.columns([5.8, 1.25, 0.55], vertical_alignment="center", gap="small")
        with _c_in:
            if academic:
                submission = st.chat_input("Tanyakan isi pedoman akademik…", key="academic_message", max_chars=20000)
            else:
                submission = st.chat_input(
                    "Tanya BloopAI",
                    key="message",
                    accept_file="multiple",
                    file_type=["png", "jpg", "jpeg", "webp", "pdf", "docx", "txt", "md", "csv"],
                    max_chars=20000,
                    max_upload_size=20,
                )
        with _c_mode:
            cur_lvl = MODE_META.get(ss.mode, ("Biasa", ""))[0]
            with st.container(key="modepicker"):
                with st.popover(f"{cur_lvl}", width="stretch", help="Pilih tingkat kedalaman & limit"):
                    st.caption("Tingkat kedalaman & limit")
                    for n, mode in MODES.items():
                        _is_active = ss.mode == n
                        lvl, note = MODE_META.get(n, (mode.label, ""))
                        a, b = st.columns([1, 4], vertical_alignment="center")
                        with a:
                            st.image(avatar(n), width=46)
                        with b:
                            st.button(
                                f"{lvl}" + (" · Aktif" if _is_active else ""),
                                help=f"{n} — {note}",
                                width="stretch",
                                key="mode_" + n,
                                type="primary" if _is_active else "secondary",
                                icon=":material/check_circle:" if _is_active else None,
                                on_click=choose_mode,
                                args=(n,),
                            )
        with _c_mic:
            with st.container(key="mic_inline_slot"):
                voice_recorder(key=f"composer_{ss.voice_version}", lang="id-ID")
    if academic:
        st.html('<div class="composer-note">Jawaban wajib merujuk pada PDF terpilih.</div>')
    else:
        st.html('<div class="composer-note">Tanpa login bisa langsung chat. Untuk unggah gambar, klik Masuk / Daftar di sidebar. Jawaban AI bisa keliru.</div>')

    if not current["messages"]:
        with st.expander("Ide obrolan"):
            suggestions = st.columns(3)
            for c, label, prompt in zip(
                suggestions,
                ["Cerita sehari-hari", "Bantu belajar", "Ajak semua teman"],
                ["Aku mau ngobrol santai.", "Bantu aku membuat jadwal belajar.", "Halo, kalian semua! Kenalan yuk!"],
            ):
                with c:
                    if st.button(label, width="stretch"):
                        ss.pending = prompt

prompt = None
uploaded = []
if submission is not None:
    if isinstance(submission, str):
        prompt = submission
    else:
        prompt = submission.text
        uploaded = submission.files
elif ss.pending:
    prompt = ss.pending
    ss.pending = ""

retry = ss.pop("pending_retry", False)
if prompt is not None or retry:
    ss.error = ""
    if not retry:
        images = []
        documents = []
        errors = []
        for f in uploaded:
            try:
                if Path(f.name).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                    if is_guest:
                        errors.append("Silakan Masuk / Daftar dulu untuk mengunggah gambar.")
                    else:
                        images.append({"name": f.name, "file": save_image(f.getvalue(), STORAGE)})
                else:
                    documents.append(safe_upload(f))
            except Exception:
                errors.append(f"{f.name} tidak dapat dibaca.")
        if errors:
            st.warning(" ".join(errors))
        prompt = prompt.strip() or ("Tolong jelaskan lampiran ini." if images or documents else "")
        if not prompt:
            st.stop()
        current["messages"].append({"role": "user", "content": prompt, "images": images, "documents": documents})
        if current["title"] == "Obrolan baru":
            current["title"] = prompt[:45] + ("…" if len(prompt) > 45 else "")
        save()
    m = current["messages"][-1]
    try:
        if ss.docs_only and not academic_sources:
            raise RuntimeError("Pilih PDF pedoman akademik terlebih dahulu.")
        question = m["content"]
        if m.get("documents"):
            question += "\nLampiran dokumen: " + ", ".join(m["documents"])
        speakers = plan(question, ss.friends, current["messages"][:-1]).speakers
        stage.empty()
        with stage.container():
            if not retry:
                render_messages([m])
            loading(speakers, profile["animations"])
        try:
            store, state = indexer.sync()
            if ss.docs_only and any(k in state.get("errors", {}) for k in academic_sources):
                raise RuntimeError("PDF terpilih belum berhasil dipelajari.")
        except Exception:
            if ss.docs_only:
                raise RuntimeError("Sumber lokal belum siap. Coba pelajari ulang di Admin.")
            store = VectorStore()
        previous_images = m.get("images", [])
        if not previous_images and (is_followup(m["content"]) or re.search(r"\b(gambar|foto|screenshot)\b", m["content"], re.I)):
            previous_images = next((item["images"] for item in reversed(current["messages"][:-1]) if item.get("images")), [])
        pictures = [] if ss.docs_only else [(pic["name"], load_image(pic["file"], STORAGE)) for pic in previous_images[-3:]]
        result = answer(
            question,
            store=store,
            history=current["messages"][:-1],
            images=pictures,
            api_key=ss.api_key.strip() or KEY,
            model=ss.model or MODEL,
            mode=ss.mode,
            friends=ss.friends,
            simple=profile["simple"],
            docs_only=ss.docs_only,
            search=ss.search,
            document_keys=m.get("documents", []),
            allowed_sources=set(academic_sources) if ss.docs_only else None,
        )
        replies = result["messages"]
        for field in ("sources", "calculation", "web_requested", "web_found", "web_suggestions", "web_failed"):
            if field in result:
                replies[-1][field] = result[field]
        current["messages"].extend(replies)
        save()
        st.rerun()
    except Exception as ex:
        ss.error = str(ex) or "Terjadi kesalahan saat memproses jawaban."
        st.rerun()
