"""Session boundaries for the local application."""
from pathlib import Path
import base64
import streamlit as st
from . import accounts
from .ui import hero, style

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def _load_logo_data_uri() -> str | None:
    """Load BloopAI logo as a data URI for centered responsive rendering."""
    for name in ("logo_full_dark.png", "logo_full_light.png", "logo_icon.png"):
        path = _ASSETS_DIR / name
        if path.exists():
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            return f"data:image/png;base64,{encoded}"
    return None


def _inject_login_styles() -> None:
    """Responsive glassmorphism card while keeping sidebar toggle clickable."""
    st.markdown(
        """
        <style>
            [data-testid="stToolbar"],
            [data-testid="stDecoration"],
            [data-testid="stStatusWidget"],
            #MainMenu,
            footer {
                display: none !important;
            }

            /* Header transparan agar tombol sidebar tetap bisa diklik */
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
                z-index: 100000 !important;
            }

            [data-testid="stHeader"] > * {
                pointer-events: auto !important;
            }

            /* Sidebar & tombol buka/tutup tetap tampil, responsif, dan bisa diklik */
            [data-testid="stSidebar"],
            [data-testid="stSidebar"] > div,
            [data-testid="stSidebarContent"],
            [data-testid="stSidebarCollapsedControl"],
            [data-testid="collapsedControl"],
            [data-testid="stExpandSidebarButton"],
            [data-testid="stSidebarCollapseButton"],
            [data-testid="stSidebarCollapseButton"] button {
                display: flex !important;
                visibility: visible !important;
                opacity: 1 !important;
                pointer-events: auto !important;
                z-index: 100001 !important;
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
                background: var(--surface) !important;
                border: 1px solid var(--edge) !important;
                box-shadow: 0 4px 14px rgba(0, 0, 0, 0.28) !important;
            }

            /* Sembunyikan mini_rail di halaman login agar tidak tumpang tindih */
            .st-key-mini_rail,
            .st-key-mini_rail_bottom {
                display: none !important;
            }

            .stApp {
                overflow-x: hidden;
            }

            .block-container {
                max-width: min(920px, 94vw) !important;
                min-height: 100dvh;
                display: flex;
                flex-direction: column;
                justify-content: center;
                padding: clamp(1.3rem, 3.8vh, 2.5rem) clamp(0.85rem, 3.2vw, 2.2rem) !important;
                overflow-x: clip !important;
            }

            .bloop-auth-shell {
                width: 100%;
                max-width: min(460px, 100%);
                margin: 0 auto 0.6rem auto;
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 0.45rem;
            }

            .bloop-brand-top {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                padding: 0.42rem 0.95rem;
                border-radius: 999px;
                background: var(--glass);
                border: 1px solid var(--edge);
                box-shadow: var(--shadow);
            }

            .bloop-brand-top img {
                max-height: clamp(28px, 4.2vw, 38px);
                width: auto;
                max-width: min(200px, 58vw);
                object-fit: contain;
                display: block;
            }

            .bloop-brand-title {
                font-size: clamp(1.05rem, 2.5vw, 1.35rem);
                font-weight: 700;
                letter-spacing: 0.02em;
                color: var(--fg);
            }

            .st-key-access {
                width: 100%;
                max-width: min(460px, 100%);
                margin: 0.35rem auto 0 auto !important;
                padding: clamp(0.95rem, 2.8vw, 1.65rem) !important;
                border-radius: 22px !important;
                background: color-mix(in srgb, var(--surface) 82%, var(--glass)) !important;
                backdrop-filter: blur(18px) saturate(150%);
                -webkit-backdrop-filter: blur(18px) saturate(150%);
                border: 1px solid var(--edge) !important;
                box-shadow: var(--shadow);
            }

            .st-key-access [data-testid="stForm"] {
                border: none !important;
                padding: 0.2rem 0 0 0 !important;
                background: transparent !important;
            }

            /* Segmented control Masuk / Daftar selaras tema (anti-putih polos) */
            .st-key-access [data-testid="stSegmentedControl"] button,
            .st-key-access [data-baseweb="button-group"] button {
                background: var(--glass) !important;
                color: var(--fg) !important;
                border: 1px solid var(--edge) !important;
                border-radius: 12px !important;
                font-size: 0.88rem !important;
                font-weight: 600 !important;
                transition: background 0.16s ease, border-color 0.16s ease, color 0.16s ease !important;
            }
            .st-key-access [data-testid="stSegmentedControl"] button:hover,
            .st-key-access [data-baseweb="button-group"] button:hover {
                background: color-mix(in srgb, var(--accent) 18%, var(--surface)) !important;
                border-color: var(--accent) !important;
                color: var(--fg) !important;
            }
            .st-key-access [data-testid="stSegmentedControl"] button[aria-pressed="true"],
            .st-key-access [data-testid="stSegmentedControl"] button[aria-checked="true"],
            .st-key-access [data-baseweb="button-group"] button[aria-pressed="true"],
            .st-key-access [data-baseweb="button-group"] button[aria-checked="true"] {
                background: color-mix(in srgb, var(--accent) 30%, var(--surface)) !important;
                border: 1.5px solid var(--accent) !important;
                color: var(--fg) !important;
                box-shadow: 0 0 0 1px color-mix(in srgb, var(--accent) 35%, transparent) !important;
            }

            .st-key-access [data-baseweb="input"] > div,
            .st-key-access input {
                border-radius: 13px !important;
                font-size: clamp(0.9rem, 1.05vw, 0.98rem) !important;
                background: var(--surface) !important;
                color: var(--fg) !important;
                border-color: var(--edge) !important;
                transition: border-color 0.2s ease, box-shadow 0.2s ease;
            }

            .st-key-access input:focus {
                border-color: var(--accent) !important;
                box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 28%, transparent) !important;
            }

            .st-key-access button[kind="primary"] {
                border-radius: 13px !important;
                min-height: 42px;
                font-weight: 600;
                letter-spacing: 0.01em;
                background: color-mix(in srgb, var(--accent) 30%, var(--surface)) !important;
                color: var(--fg) !important;
                border: 1.5px solid var(--accent) !important;
                box-shadow: 0 8px 22px color-mix(in srgb, var(--accent) 22%, transparent);
            }

            .st-key-access button[kind="primary"]:hover,
            .st-key-access button[kind="primary"]:active {
                background: color-mix(in srgb, var(--accent) 42%, var(--surface)) !important;
                border-color: var(--accent) !important;
                color: var(--fg) !important;
                transform: translateY(-1px);
            }

            .bloop-auth-note {
                text-align: center;
                font-size: 0.78rem;
                color: var(--muted);
                margin-top: 0.7rem;
                margin-bottom: 0;
            }

            @media (max-width: 640px) {
                .block-container {
                    justify-content: flex-start;
                    padding: 1rem 0.75rem 2rem !important;
                }

                .st-key-access {
                    border-radius: 18px !important;
                }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def sign_out():
    for key in list(st.session_state):
        del st.session_state[key]


def require_account():
    ss = st.session_state
    if "account" in ss:
        return ss.account

    current_theme = (
        ss.get("database", {}).get("profile", {}).get("theme")
        if isinstance(ss.get("database"), dict)
        else "Gelap"
    )
    if current_theme not in ("Gelap", "Terang"):
        current_theme = "Gelap"

    style(ss.get("mode", "ARIN"), current_theme, "Normal")
    _inject_login_styles()

    logo_uri = _load_logo_data_uri()
    brand_html = (
        f'<img src="{logo_uri}" alt="BloopAI logo" />'
        if logo_uri
        else '<span class="bloop-brand-title">BloopAI</span>'
    )
    st.markdown(
        f'<div class="bloop-auth-shell"><div class="bloop-brand-top">{brand_html}</div></div>',
        unsafe_allow_html=True,
    )

    hero(theme=current_theme)

    with st.container(key="access"):
        form = st.segmented_control(
            "Akun BloopAI",
            ["Masuk", "Daftar"],
            default="Masuk",
            key="flow",
            label_visibility="collapsed",
            width="stretch",
        )
        signup = form == "Daftar"
        with st.form("account_form", clear_on_submit=True):
            display = (
                st.text_input("Nama sapaan", max_chars=40, key="reg_display")
                if signup
                else ""
            )
            email = st.text_input(
                "Email",
                placeholder="nama@email.com",
                key="login_email",
                max_chars=120,
                autocomplete="email",
            )
            password = st.text_input(
                "Kata sandi",
                type="password",
                key="login_password",
                max_chars=128,
                autocomplete="new-password" if signup else "current-password",
            )
            if signup:
                st.caption("Gunakan minimal 15 karakter. Coba rangkaian beberapa kata.")
                confirm = st.text_input(
                    "Ulangi kata sandi",
                    type="password",
                    key="reg_confirm",
                    max_chars=128,
                    autocomplete="new-password",
                )
            if st.form_submit_button(
                "Buat akun" if signup else "Masuk",
                type="primary",
                width="stretch",
                key="submit_account",
            ):
                try:
                    cleaned_email = email.strip()
                    if signup and confirm != password:
                        raise ValueError("Kedua kata sandi belum sama.")
                    acc = (
                        accounts.register(cleaned_email, display, password)
                        if signup
                        else accounts.login(cleaned_email, password)
                    )
                    if not getattr(acc, "email", None):
                        try:
                            setattr(acc, "email", cleaned_email)
                        except Exception:
                            pass
                    ss.account = acc
                    if isinstance(ss.get("database"), dict):
                        ss["database"].setdefault("profile", {})["email"] = cleaned_email
                    ss.show_login = False
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        st.markdown(
            '<p class="bloop-auth-note">Akun ini tersimpan di instalasi BloopAI lokal.</p>',
            unsafe_allow_html=True,
        )
    st.stop()
