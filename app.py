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
from src.config import ASSETS, FRIENDS, KEY, MAX_FILE, MODES, MODEL, MODELS, STORAGE as _ROOT_STORAGE
from src.friends import plan
from src.images import load_image, save_image
from src.loaders import EXTENSIONS, safe_url
from src.rag_engine import answer, is_followup, transcribe_audio
from src.session_ui import require_account, sign_out
from src.ui import avatar, hero, loading, plain_markdown, speech, style, voice_recorder
from src.vector_store import VectorStore

st.set_page_config(
    page_title="BloopAI",
    page_icon=str(ASSETS / "logo_icon.png") if (ASSETS / "logo_icon.png").is_file() else "👻",
    layout="wide",
    initial_sidebar_state="expanded",
)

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
    ss.friends = "auto"
    ss.search = "Otomatis"
    ss.model = MODEL
    ss.api_key = ""
    ss.docs_only = False
    ss.file_version = 0
    ss.profile_version = 0
    ss.error = ""
    ss.pending = ""

ss.setdefault("voice_version", 0)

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

# CSS gaya Gemini: sidebar & tombol buka/tutup selalu responsif, tanpa crop
st.markdown(
    """
    <style>
        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div,
        [data-testid="stSidebarContent"] {
            display: flex !important;
            visibility: visible !important;
            opacity: 1 !important;
        }
        [data-testid="stSidebar"] img {
            max-width: 100% !important;
            height: auto !important;
            object-fit: contain !important;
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
        .main .block-container {
            display: block !important;
            min-height: auto !important;
            overflow-x: clip !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

_logo_icon = ASSETS / "logo_icon.png"
_logo_full = ASSETS / ("logo_full_light.png" if profile["theme"] == "Terang" else "logo_full_dark.png")


def save():
    history.save(db, STORAGE)


def new_chat():
    ss.panel = "Obrolan"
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


def _transcribe_clip(clip):
    raw = clip.getvalue() if hasattr(clip, "getvalue") else bytes(clip)
    if not raw:
        return None
    digest = hashlib.sha256(raw).hexdigest()
    if ss.get("last_audio_digest") == digest:
        return None
    active_key = ss.api_key.strip() or KEY
    if not active_key:
        st.warning("Isi API key Gemini di Pengaturan Admin atau file .env untuk transkripsi audio.")
        return None
    mime = getattr(clip, "type", None) or "audio/wav"
    try:
        with st.spinner("Mentranskripsikan suara…"):
            text = transcribe_audio(
                raw,
                mime_type=mime,
                api_key=active_key,
                model=ss.model or MODEL,
            )
    except Exception as exc:
        st.warning(str(exc) or "Gagal mentranskripsikan suara.")
        return None
    ss.last_audio_digest = digest
    ss.voice_version += 1
    if text:
        ss.pending = text
        st.rerun()
    return None


def sync_ui(force=False):
    try:
        _, manifest = indexer.sync(force)
        st.success(f"{len(manifest.get('entries', {}))} sumber siap digunakan.")
        for name, error in manifest.get("errors", {}).items():
            st.warning(f"{name} — {error}")
    except Exception:
        st.error("Pengetahuan lokal belum berhasil diperbarui. Periksa koneksi model embedding.")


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
        with st.chat_message("user" if role == "user" else "assistant", avatar=avatar(m.get("speaker"))):
            if role == "assistant":
                st.markdown("**" + m["speaker"] + "**")
                st.caption(FRIENDS[m["speaker"]].title)
            st.markdown(plain_markdown(m.get("content", "")))
            for pic in m.get("images", []):
                raw = load_image(pic["file"], STORAGE)
                if raw:
                    encoded = base64.b64encode(raw).decode("ascii")
                    st.html(
                        f'<img src="data:image/jpeg;base64,{encoded}" '
                        f'style="max-width:100%;width:300px;border-radius:16px" alt="Lampiran">'
                    )
            for doc in m.get("documents", []):
                st.caption("📎 " + doc)
            if role == "assistant":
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


def _rail_go_tasks():
    ss.panel = "Tugas"


def _rail_toggle_academic():
    ss.docs_only = not ss.docs_only


def _sync_pref(field, source_key):
    val = ss[source_key]
    profile[field] = val
    for p in ("rail", "side"):
        k = f"{p}_{field}_pick"
        if k in ss and k != source_key:
            ss[k] = val
    save()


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

    st.html('<div class="settings-section-label">Data &amp; privasi</div>')
    st.caption("1. Pilih mode Berpikir · 2. Ketik atau lampirkan gambar · 3. Baca jawaban & sumber.")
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


academic = False
academic_sources = []

_account_email = getattr(account, "email", "") or profile.get("email", "")
_sub_label = _account_email or ("Mode tamu" if is_guest else "Akun lokal")

with st.sidebar:
    if _logo_full.is_file():
        with st.container(key="sidebar_logo_wrap"):
            st.image(str(_logo_full), width=124)
    else:
        st.markdown("## BloopAI")

    if _in_login_page:
        st.caption("Halaman akun lokal")
        if st.button("Kembali ke obrolan", icon=":material/arrow_back:", key="back_to_chat", width="stretch"):
            ss.show_login = False
            st.rerun()
    else:
        st.button("Percakapan baru", icon=":material/edit_square:", key="side_new_chat", type="primary", width="stretch", on_click=new_chat)
        st.button("Mode & Teman", icon=":material/grid_view:", key="side_modes", width="stretch", on_click=lambda: ss.update(panel="Obrolan"))
        st.button("Tugas", icon=":material/schedule:", key="side_tasks", width="stretch", on_click=_rail_go_tasks)
        st.button("Pelajar (PDF)", icon=":material/school:", key="side_academic", width="stretch", on_click=_rail_toggle_academic)

        query = st.text_input("Cari obrolan", placeholder="Cari riwayat", label_visibility="collapsed")
        for title, pinned in [("Disematkan", True), ("Semua", False)]:
            group = [
                c for c in db["chats"]
                if c.get("pinned", False) == pinned and query.casefold() in c["title"].casefold()
            ]
            if group:
                st.caption(title)
                for ch in group[:30]:
                    if st.button(ch["title"], key="open_" + ch["id"], icon=":material/chat_bubble_outline:", width="stretch"):
                        ss.active = ch["id"]
                        ss.error = ""
                        ss.panel = "Obrolan"
                        st.rerun()

        current = chat()
        with st.popover("Kelola obrolan", icon=":material/more_horiz:", width="stretch"):
            title = st.text_input("Judul", current["title"], key="title_" + current["id"], max_chars=100)
            if st.button("Simpan judul", key="rename"):
                current["title"] = title.strip() or "Obrolan"
                save()
                st.rerun()
            if st.button("Lepas sematan" if current.get("pinned") else "Sematkan"):
                current["pinned"] = not current.get("pinned", False)
                save()
                st.rerun()
            if st.checkbox("Konfirmasi hapus obrolan", key="confirm_" + current["id"]):
                if st.button("Hapus obrolan ini"):
                    db["chats"].remove(current)
                    new_chat()
                    save()
                    st.rerun()

        with st.expander("Pengaturan Admin", icon=":material/settings:"):
            st.caption("Sumber pribadi akun ini")
            st.text_input("API key Gemini", type="password", key="api_key", placeholder="Gunakan key dari .env atau isi di sini")
            st.caption("API key .env tersedia." if KEY else "API key diperlukan untuk percakapan AI.")
            model_options = list(dict.fromkeys([*MODELS, "gemini-4-carbon", "ID model lain"]))
            selected_model = st.selectbox(
                "Model Gemini",
                model_options,
                index=model_options.index(ss.model) if ss.model in model_options else len(model_options) - 1,
                key="model_select",
            )
            ss.model = (
                st.text_input("ID model", value=ss.model if ss.model not in model_options else "", key="custom_model").strip()
                if selected_model == "ID model lain"
                else selected_model
            )
            st.selectbox(
                "Pencarian internet",
                ["Otomatis", "Selalu", "Mati"],
                key="search",
                disabled=ss.docs_only,
                help="Otomatis untuk fakta publik dan verifikasi bila Gemini belum yakin. Google dapat memproses pertanyaan dan konteks. Tidak digunakan saat uji akademik.",
            )
            docs = st.file_uploader(
                "Tambah sumber dokumen",
                type=["pdf", "docx", "txt", "md", "csv"],
                accept_multiple_files=True,
                key="docs" + str(ss.file_version),
            )
            if st.button("Pelajari dokumen", disabled=not docs, width="stretch"):
                try:
                    for file in docs:
                        safe_upload(file)
                    with st.spinner("Mempelajari dokumen…"):
                        sync_ui()
                except Exception as e:
                    st.error(str(e))
            urls = st.text_area("Situs web (satu URL per baris)", placeholder="https://contoh.id/artikel")
            if st.button("Pelajari situs", disabled=not urls.strip(), width="stretch"):
                bad = indexer.add_urls(urls.splitlines())
                if bad:
                    st.warning("Beberapa URL tidak valid dan dilewati.")
                with st.spinner("Mempelajari situs…"):
                    sync_ui()
            entries = indexer.inventory()
            st.caption(f"{len(entries)} sumber tersimpan")
            manifest = indexer.manifest()
            if manifest.get("errors"):
                st.warning(f"{len(manifest['errors'])} sumber bermasalah. Gunakan Pelajari ulang untuk mencoba kembali.")
            if entries:
                options = dict(entries)
                choice = st.selectbox("Pilih sumber", list(options), format_func=lambda x: options[x])
                if st.button("Hapus sumber terpilih"):
                    indexer.remove(choice)
                    with st.spinner("Memperbarui pengetahuan…"):
                        sync_ui()
                    ss.file_version += 1
                    st.rerun()
            if st.button("Pelajari ulang semua sumber", width="stretch"):
                with st.spinner("Membangun pengetahuan…"):
                    sync_ui(True)

        with st.expander("Sumber jawaban", expanded=ss.docs_only):
            academic = st.toggle(
                "Mode uji akademik · PDF saja",
                key="docs_only",
                help="Jawaban dibatasi pada PDF pedoman akademik yang dipilih. Situs, sumber lain, gambar, dan pengetahuan umum tidak digunakan.",
            )
            if academic:
                pdf_options = {
                    key: label
                    for key, label in indexer.inventory()
                    if key.startswith("file:") and key.lower().endswith(".pdf")
                }
                academic_sources = st.multiselect(
                    "PDF pedoman akademik",
                    list(pdf_options),
                    default=list(pdf_options) if len(pdf_options) == 1 else [],
                    format_func=lambda key: pdf_options[key],
                    key="academic_pdf",
                )
                if not academic_sources:
                    st.info("Unggah PDF pedoman akademik di Pengaturan Admin, lalu pilih PDF di sini.")
                else:
                    st.caption("Uji akademik aktif · sumber hanya PDF terpilih · internet mati")
            else:
                st.caption("Mode umum · dokumen, pengetahuan umum, dan pencarian internet sesuai pengaturan")

        st.divider()
        if is_guest:
            if st.button("Masuk / Daftar", key="open_login", icon=":material/login:", width="stretch"):
                ss.show_login = True
                st.rerun()
        else:
            st.button("Keluar dari akun", key="sign_out", icon=":material/logout:", on_click=sign_out, width="stretch")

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
    st.button("", key="rail_search", icon=":material/search:", help="Cari obrolan", on_click=lambda: ss.update(panel="Obrolan"))
    st.button("", key="rail_modes", icon=":material/grid_view:", help="Mode & Teman", on_click=lambda: ss.update(panel="Obrolan"))
    st.button("", key="rail_tasks", icon=":material/schedule:", help="Tugas & Riwayat", on_click=_rail_go_tasks)
    st.button("", key="rail_academic", icon=":material/school:", help="Mode uji akademik (PDF)", on_click=_rail_toggle_academic)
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

on_tasks = ss.get("panel") == "Tugas"
if current["messages"] and not on_tasks:
    render_messages(current["messages"])
stage = st.empty()
if not current["messages"] and not on_tasks:
    with stage.container():
        welcome()

submission = None
_stop_slot = None
if on_tasks:
    st.html('<h2 class="tasks-page-title">Tugas saya</h2>')
else:
    if ss.error:
        st.warning(ss.error)
        if current["messages"] and current["messages"][-1]["role"] == "user":
            if st.button("Coba jawab lagi", icon=":material/refresh:"):
                ss.pending_retry = True
    voice_recorder(
        key=f"composer_{ss.voice_version}",
        lang="id-ID",
        on_transcript=_transcribe_clip,
    )
    with st.container(key="composer"):
        _c_in, _c_mode, _c_stop = st.columns([5.0, 1.25, 0.65], vertical_alignment="center", gap="small")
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
            with st.container(key="modepicker"):
                with st.popover(f"{ss.mode}", width="stretch", help="Pilih mode berpikir & teman"):
                    st.caption("Kedalaman jawaban")
                    for n, mode in MODES.items():
                        _is_active = ss.mode == n
                        a, b = st.columns([1, 4], vertical_alignment="center")
                        with a:
                            st.image(avatar(n), width=52)
                        with b:
                            st.button(
                                f"{n} · {mode.label}" + ("  •  Aktif" if _is_active else ""),
                                width="stretch",
                                key="mode_" + n,
                                type="primary" if _is_active else "secondary",
                                icon=":material/check_circle:" if _is_active else None,
                                on_click=choose_mode,
                                args=(n,),
                            )
                    st.caption("Teman yang menjawab")
                    friend_options = {"auto": "Otomatis", "all": "Berempat", **{n: n + " saja" for n in FRIENDS}}
                    st.selectbox(
                        "Teman yang menjawab",
                        list(friend_options),
                        format_func=friend_options.get,
                        key="friends",
                        label_visibility="collapsed",
                    )
        with _c_stop:
            _stop_slot = st.empty()
    if academic:
        st.html('<div class="composer-note">Jawaban wajib merujuk pada PDF terpilih.</div>')
    else:
        st.html('<div class="composer-note">Tanpa login bisa langsung chat. Untuk unggah gambar, klik Masuk / Daftar di sidebar. Jawaban AI bisa keliru.</div>')

ss.setdefault("panel", "Obrolan")
with st.container(key="workspace_tabs"):
    _tc1, _tc2 = st.columns(2, gap="small")
    with _tc1:
        if st.button(
            "Obrolan",
            key="tab_obrolan",
            icon=":material/chat_bubble_outline:",
            type="primary" if ss.panel == "Obrolan" else "secondary",
            width="stretch",
        ):
            ss.panel = "Obrolan"
            st.rerun()
    with _tc2:
        if st.button(
            "Tugas",
            key="tab_tugas",
            icon=":material/task_alt:",
            type="primary" if ss.panel == "Tugas" else "secondary",
            width="stretch",
        ):
            ss.panel = "Tugas"
            st.rerun()

panel = ss.panel
if panel == "Tugas":
    tasks = db.setdefault("tasks", [])
    with st.form("new_task", clear_on_submit=True):
        todo = st.text_input("Tugas baru", placeholder="Tulis tugas…", max_chars=400, key="task_text")
        if st.form_submit_button("Tambah tugas", key="add_task") and todo.strip():
            tasks.insert(0, {"id": uuid4().hex, "text": todo.strip(), "done": False})
            save()
            st.rerun()
    for t in list(tasks):
        mark, caption, delete = st.columns([1, 8, 1], vertical_alignment="center")
        with mark:
            done = st.checkbox("Selesai", value=t["done"], label_visibility="collapsed", key="done_" + t["id"])
            if done != t["done"]:
                t["done"] = done
                save()
        with caption:
            st.text(t["text"])
        with delete:
            if st.button("Hapus", key="drop_" + t["id"], icon=":material/delete:"):
                tasks.remove(t)
                save()
                st.rerun()
elif not current["messages"]:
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
        if _stop_slot is not None:
            with _stop_slot.container(key="stop_slot"):
                if st.button("", key="stop_gen_btn", icon=":material/stop:", help="Hentikan / jeda jawaban"):
                    ss.is_generating = False
                    st.rerun()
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
