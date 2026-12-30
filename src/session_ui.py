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
            [data-testid="stHeader"],
            [data-testid="stToolbar"],
            [data-testid="stDecoration"],
            [data-testid="stStatusWidget"],
            #MainMenu,
            footer {
                display: none !important;
            }

            /* Sidebar & tombol buka/tutup tetap tampil dan bisa diklik */
            [data-testid="stSidebar"],
            [data-testid="stSidebar"] > div,
            [data-testid="stSidebarContent"],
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

            [data-testid="stSidebar"] {
                width: 280px !important;
                min-width: 280px !important;
                max-width: 320px !important;
                overflow: visible !important;
            }

            /* Sembunyikan mini_rail di halaman login agar tidak tumpang tindih */
            .st-key-mini_rail {
                display: none !important;
            }

            .stApp {
                overflow-x: hidden;
            }

            .block-container {
                max-width: 100% !important;
                min-height: 100dvh;
                display: flex;
                flex-direction: column;
                justify-content: center;
                padding: clamp(1rem, 3.5vh, 2.25rem) clamp(1rem, 4vw, 2.5rem) !important;
                overflow-x: clip !important;
            }

            .bloop-auth-shell {
                width: 100%;
                max-width: 460px;
                margin: 0 auto 0.65rem auto;
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 0.45rem;
            }

            .bloop-brand-top {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                padding: 0.45rem 1rem;
                border-radius: 999px;
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.14);
                box-shadow: 0 10px 30px rgba(2, 6, 23, 0.25);
            }

            .bloop-brand-top img {
                max-height: clamp(32px, 5vw, 42px);
                width: auto;
                max-width: min(220px, 65vw);
                object-fit: contain;
                display: block;
            }

            .bloop-brand-title {
                font-size: clamp(1.15rem, 3vw, 1.45rem);
                font-weight: 700;
                letter-spacing: 0.02em;
                color: #f8fafc;
            }

            .st-key-access {
                width: 100%;
                max-width: 460px;
                margin: 0.35rem auto 0 auto !important;
                padding: clamp(1.15rem, 3.5vw, 1.85rem) !important;
                border-radius: 24px !important;
                background: linear-gradient(
                    160deg,
                    rgba(30, 41, 59, 0.76) 0%,
                    rgba(15, 23, 42, 0.66) 100%
                ) !important;
                backdrop-filter: blur(18px) saturate(150%);
                -webkit-backdrop-filter: blur(18px) saturate(150%);
                border: 1px solid rgba(255, 255, 255, 0.18) !important;
                box-shadow:
                    0 24px 60px rgba(2, 6, 23, 0.5),
                    inset 0 1px 0 rgba(255, 255, 255, 0.14);
            }

            .st-key-access [data-testid="stForm"] {
                border: none !important;
                padding: 0.25rem 0 0 0 !important;
                background: transparent !important;
            }

            .st-key-access [data-baseweb="input"] > div,
            .st-key-access input {
                border-radius: 14px !important;
                font-size: 16px !important;
                transition: border-color 0.2s ease, box-shadow 0.2s ease;
            }

            .st-key-access input:focus {
                box-shadow: 0 0 0 3px rgba(168, 85, 247, 0.25) !important;
            }

            .st-key-access button[kind="primary"] {
                border-radius: 14px !important;
                min-height: 46px;
                font-weight: 600;
                letter-spacing: 0.01em;
                background: linear-gradient(135deg, #93c5fd 0%, #c4b5fd 55%, #f9a8d4 100%) !important;
                color: #0f172a !important;
                border: none !important;
                box-shadow: 0 10px 24px rgba(147, 197, 253, 0.24);
            }

            .st-key-access button[kind="primary"]:hover {
                filter: brightness(1.05);
                transform: translateY(-1px);
            }

            .bloop-auth-note {
                text-align: center;
                font-size: 0.8rem;
                color: rgba(226, 232, 240, 0.72);
                margin-top: 0.75rem;
                margin-bottom: 0;
            }

            @media (max-width: 480px) {
                .block-container {
                    justify-content: flex-start;
                    padding-top: 1rem !important;
                }

                .st-key-access {
                    border-radius: 20px !important;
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
                    ss.show_login = False
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        st.markdown(
            '<p class="bloop-auth-note">Akun ini tersimpan di instalasi BloopAI lokal.</p>',
            unsafe_allow_html=True,
        )
    st.stop()
