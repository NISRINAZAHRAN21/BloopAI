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
    """Apply responsive glassmorphism styling and hide default Streamlit chrome."""
    st.markdown(
        """
        <style>
            [data-testid="stHeader"],
            [data-testid="stToolbar"],
            [data-testid="stDecoration"],
            #MainMenu,
            footer {
                display: none !important;
                visibility: hidden !important;
            }

            .block-container {
                max-width: 100% !important;
                padding-top: clamp(1.25rem, 4vh, 2.5rem) !important;
                padding-bottom: clamp(1.5rem, 4vh, 3rem) !important;
                padding-left: clamp(0.75rem, 4vw, 2rem) !important;
                padding-right: clamp(0.75rem, 4vw, 2rem) !important;
            }

            .bloop-auth-shell {
                width: 100%;
                max-width: 460px;
                margin: 0 auto 1rem auto;
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 0.5rem;
            }

            .bloop-brand-top {
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 0.6rem;
                margin-bottom: 0.35rem;
            }

            .bloop-brand-top img {
                max-height: clamp(34px, 6vw, 46px);
                width: auto;
                max-width: min(240px, 70vw);
                object-fit: contain;
                display: block;
            }

            .bloop-brand-title {
                font-size: clamp(1.2rem, 3vw, 1.5rem);
                font-weight: 700;
                letter-spacing: 0.02em;
                color: #f8fafc;
            }

            .st-key-access {
                width: 100%;
                max-width: 460px;
                margin: 0 auto !important;
                padding: clamp(1.1rem, 3.5vw, 1.75rem) !important;
                border-radius: 22px !important;
                background: rgba(15, 23, 42, 0.58) !important;
                backdrop-filter: blur(16px) saturate(140%);
                -webkit-backdrop-filter: blur(16px) saturate(140%);
                border: 1px solid rgba(255, 255, 255, 0.16) !important;
                box-shadow: 0 20px 50px rgba(2, 6, 23, 0.45);
            }

            .st-key-access [data-testid="stForm"] {
                border: none !important;
                padding: 0 !important;
                background: transparent !important;
            }

            .st-key-access [data-baseweb="input"] > div,
            .st-key-access input {
                border-radius: 12px !important;
                font-size: 16px !important; /* Mencegah auto-zoom di iOS/HP */
            }

            .st-key-access button[kind="primary"] {
                border-radius: 12px !important;
                min-height: 44px;
                font-weight: 600;
            }

            .bloop-auth-note {
                text-align: center;
                font-size: 0.8rem;
                opacity: 0.78;
                margin-top: 0.65rem;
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

    style("ARIN", "Gelap", "Normal")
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

    hero()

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
            username = st.text_input(
                "Nama pengguna",
                key="login_username",
                max_chars=32,
                autocomplete="username",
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
                    if signup and confirm != password:
                        raise ValueError("Kedua kata sandi belum sama.")
                    ss.account = (
                        accounts.register(username, display, password)
                        if signup
                        else accounts.login(username, password)
                    )
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        st.markdown(
            '<p class="bloop-auth-note">Akun ini tersimpan di instalasi BloopAI lokal.</p>',
            unsafe_allow_html=True,
        )
    st.stop()
