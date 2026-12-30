"""Session boundaries for the local application."""
import streamlit as st
from . import accounts
from .ui import hero,style

def sign_out():
    for key in list(st.session_state):
        del st.session_state[key]

def require_account():
    ss=st.session_state
    if "account" in ss:
        return ss.account
    style("ARIN","Gelap","Normal")
    hero()
    _l, _mid, _r = st.columns([1, 2.2, 1])
    with _mid:
        with st.container(key="access"):
            form=st.segmented_control("Akun BloopAI",["Masuk","Daftar"],default="Masuk",key="flow",label_visibility="collapsed",width="stretch")
            signup=form=="Daftar"
            with st.form("account_form",clear_on_submit=True):
                display=st.text_input("Nama sapaan",max_chars=40,key="reg_display") if signup else ""
                username=st.text_input("Nama pengguna",key="login_username",max_chars=32,autocomplete="username")
                password=st.text_input("Kata sandi",type="password",key="login_password",max_chars=128,autocomplete="new-password" if signup else "current-password")
                if signup:
                    st.caption("Gunakan minimal 15 karakter. Coba rangkaian beberapa kata.")
                    confirm=st.text_input("Ulangi kata sandi",type="password",key="reg_confirm",max_chars=128,autocomplete="new-password")
                if st.form_submit_button("Buat akun" if signup else "Masuk",type="primary",width="stretch",key="submit_account"):
                    try:
                        if signup and confirm!=password:
                            raise ValueError("Kedua kata sandi belum sama.")
                        ss.account=accounts.register(username,display,password) if signup else accounts.login(username,password)
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
            st.caption("Akun ini tersimpan di instalasi BloopAI lokal.")
    st.stop()
