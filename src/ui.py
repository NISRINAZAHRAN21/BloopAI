"""Trusted visual markup and browser speech. User/AI text never becomes raw HTML."""
import base64
import html
from pathlib import Path
import re
import streamlit as st
from streamlit import runtime
from .config import ASSETS, FRIENDS
from .calendar_id import greeting


STUDIO_DIRS = {
    "song": "lagu",
    "image": "gambar",
    "video": "video",
}

STUDIO_META = {
    "song": {
        "title": "Studio Lagu",
        "subtitle": "Pilih genre, kasih ide lirik atau nuansa, lalu lempar ke obrolan baru.",
        "cast": (
            ("SHINI", "Biola", "lagu_shini_biola.png", "pos-scatter-1"),
            ("ARIN", "Drum", "lagu_arin_drum.png", "pos-scatter-2"),
            ("NINI", "Synth", "lagu_nini_synth.png", "pos-scatter-3"),
            ("AMI", "Mic", "lagu_ami_mic.png", "pos-scatter-4"),
        ),
    },
    "image": {
        "title": "Studio Gambar",
        "subtitle": "Tentukan gaya visualnya, tulis deskripsi, langsung jadi draf prompt.",
        "cast": (
            ("SHINI", "Kanvas", "gambar_shini_kanvas.png", "pos-scatter-1"),
            ("NINI", "Sketsa", "gambar_nini_sketsa.png", "pos-scatter-2"),
            ("AMI", "Monitor", "gambar_ami_monitor.png", "pos-scatter-3"),
            ("ARIN", "Tablet", "gambar_arin_tablet.png", "pos-scatter-4"),
        ),
    },
    "video": {
        "title": "Studio Video",
        "subtitle": "Atur gaya shot dan durasi, susun konsep adegan bareng tim.",
        "cast": (
            ("SHINI", "Clapper", "video_shini_clapper.png", "pos-scatter-1"),
            ("NINI", "Lampu", "video_nini_lampu.png", "pos-scatter-2"),
            ("AMI", "Naskah", "video_ami_naskah.png", "pos-scatter-3"),
            ("ARIN", "Kamera", "video_arin_kamera.png", "pos-scatter-4"),
        ),
    },
}


def avatar(name):
    if name not in FRIENDS:
        return None
    portrait = ASSETS / "gambar" / f"{name.title()}_3D.png"
    return str(portrait if portrait.is_file() else ASSETS / f"{name.lower()}.png")


def speaker_avatar_url(name):
    key = (name or "").upper()
    if key not in FRIENDS:
        key = "ARIN"
    idle_path = ASSETS / "idle" / f"{key.lower()}_idle.png"
    if idle_path.is_file():
        return _media_url(idle_path, "image/png")
    portrait = avatar(key)
    if portrait and Path(portrait).is_file():
        return _media_url(Path(portrait), "image/png")
    return ""


def _media_url(path, mime):
    """Serve only the selected local assets, without inlining videos on each rerun."""
    manager = runtime.get_instance().media_file_mgr
    url = manager.add(str(path), mime, f"mascot-{path.name}")
    return html.escape(url, quote=True)


THEMES = {
    "Terang": ("#f7f8fc", "#ffffffeb", "#182239", "#536178", "#d5dceb", "#ffffff", "#eef2f8"),
    "Gelap": ("#0b0e18", "#161d2ced", "#f0f4ff", "#b8c6dc", "#334158", "#161f30", "#111724"),
}


def style(mode, theme, font):
    if theme not in THEMES:
        theme = "Gelap"
    if mode not in FRIENDS:
        mode = "ARIN"
    dark = theme != "Terang"
    bg, glass, fg, muted, border, surface, sidebar = THEMES[theme]
    accent = FRIENDS[mode].dark if dark else FRIENDS[mode].color
    scale = {"Normal": "15px", "Besar": "17px", "Sangat Besar": "19.5px"}[font]
    shadow = "0 14px 34px rgba(2, 6, 23, 0.42)" if dark else "0 12px 32px rgba(28, 40, 72, 0.10)"
    vars_css = (
        f":root{{"
        f"--bg:{bg};--glass:{glass};--fg:{fg};--muted:{muted};"
        f"--edge:{border};--surface:{surface};--side:{sidebar};"
        f"--accent:{accent};--base-size:{scale};"
        f"--shadow:{shadow};"
        f"color-scheme:{'dark' if dark else 'light'};"
        f"}}"
    )
    if dark:
        night = (
            ".stApp, [data-testid=stMain], [data-testid=stAppViewContainer] {"
            "background:radial-gradient(ellipse at 51% 88%,#1b306b,transparent 78%),"
            "linear-gradient(160deg,#090b12,#111a35) !important;"
            "color:var(--fg) !important;"
            "}"
            "[data-testid=stBottom], [data-testid=stBottom] > div,"
            "[data-testid=stChatInputContainer] {"
            "background:transparent !important;"
            "}"
            "[data-testid=stChatMessage],"
            "[data-testid=stChatMessage] > div,"
            "[data-testid=stChatMessageContent] {"
            "background:transparent !important;"
            "color:var(--fg) !important;"
            "}"
        )
    else:
        night = (
            ".stApp, [data-testid=stMain], [data-testid=stAppViewContainer] {"
            "background:radial-gradient(ellipse at 50% 0%,#e8effd,transparent 55%),"
            "linear-gradient(180deg,#f7f8fc,#f2f5fb) !important;"
            "color:var(--fg) !important;"
            "}"
            "[data-testid=stBottom], [data-testid=stBottom] > div,"
            "[data-testid=stChatInputContainer] {"
            "background:transparent !important;"
            "}"
            "[data-testid=stChatMessage],"
            "[data-testid=stChatMessage] > div,"
            "[data-testid=stChatMessageContent] {"
            "background:transparent !important;"
            "color:var(--fg) !important;"
            "}"
        )
    gemini_bar = (
        ".hero{max-width:100%;overflow:visible;padding-inline:clamp(0.25rem,2vw,1rem);}"
        ".hero h1{max-width:100%;overflow-wrap:anywhere;}"
        ".mascot-idle-frame img,.welcome-still,.welcome-art img,.friend-portrait{"
        "max-width:100%;height:auto;object-fit:contain;}"
        ".friends-cluster{display:flex;flex-wrap:wrap;justify-content:center;gap:0.65rem;max-width:100%;}"
        ".st-key-composer [data-testid=stHorizontalBlock]{"
        "position:relative;align-items:center;gap:0.35rem;"
        "background:var(--surface);border:1px solid var(--edge);border-radius:999px;"
        "padding:0.28rem 0.45rem 0.28rem 0.55rem;box-shadow:var(--shadow);}"
        ".st-key-composer [data-testid=stChatInput],"
        ".st-key-composer [data-testid=stChatInput] > div{"
        "background:transparent !important;border:none !important;box-shadow:none !important;}"
        ".st-key-modepicker button{"
        "border-radius:999px !important;border:1px solid transparent !important;"
        "background:transparent !important;font-weight:600 !important;}"
        ".st-key-mic_inline_slot{display:flex;align-items:center;}"
        ".st-key-mic_inline_slot iframe{height:40px !important;min-height:40px !important;width:46px !important;}"
        ".record-tools-inline{display:flex;align-items:center;justify-content:center;height:38px;}"
        ".record-tools-inline button{"
        "width:36px;height:36px;border-radius:999px;border:1px solid var(--edge);"
        "background:transparent;color:var(--fg);cursor:pointer;font-size:16px;"
        "display:inline-flex;align-items:center;justify-content:center;transition:all .15s ease;}"
        ".record-tools-inline button:hover{background:rgba(124,92,255,.18);border-color:var(--accent);}"
        ".record-tools-inline button.is-recording{"
        "background:rgba(239,68,68,.22);border-color:#ef4444;color:#fecaca;}"
        ".studio-chat-stage{display:flex;flex-direction:column;align-items:center;gap:.35rem;margin:.25rem auto .75rem;max-width:780px;}"
        ".studio-chat-title{margin:0;font-size:clamp(1.35rem,2.4vw,1.9rem);font-weight:700;text-align:center;}"
        ".studio-chat-sub{margin:0;font-size:.88rem;color:var(--muted);text-align:center;}"
        ".studio-scatter{position:relative;width:100%;height:190px;overflow:visible;}"
        ".studio-deco{position:absolute;display:flex;flex-direction:column;align-items:center;pointer-events:none;}"
        ".studio-art-frame{position:relative;width:92px;height:88px;display:flex;align-items:center;justify-content:center;transform-origin:center bottom;}"
        ".studio-art-frame img{display:block;width:100%;height:100%;object-fit:contain;filter:drop-shadow(0 10px 18px rgba(0,0,0,.32));}"
        ".studio-deco .bounce-frame{width:64px;height:64px;}"
        ".studio-deco.pos-scatter-1{left:4%;top:14px;}"
        ".studio-deco.pos-scatter-2{left:27%;bottom:8px;}"
        ".studio-deco.pos-scatter-3{right:26%;top:6px;}"
        ".studio-deco.pos-scatter-4{right:3%;bottom:16px;}"
        ".studio-bounce-shini{animation:studio-bounce-a 2.3s ease-in-out infinite;}"
        ".studio-bounce-arin{animation:studio-bounce-b 2.0s ease-in-out -0.5s infinite;}"
        ".studio-bounce-nini{animation:studio-bounce-c 2.6s ease-in-out -1.1s infinite;}"
        ".studio-bounce-ami{animation:studio-bounce-d 1.9s ease-in-out -0.25s infinite;}"
        "@keyframes studio-bounce-a{0%,100%{transform:translate(0,0) rotate(-6deg) scale(1,1);}50%{transform:translate(5px,-15px) rotate(-1deg) scale(1.05,.95);}}"
        "@keyframes studio-bounce-b{0%,100%{transform:translate(0,0) rotate(5deg) scale(1,1);}50%{transform:translate(-5px,-17px) rotate(0deg) scale(1.06,.94);}}"
        "@keyframes studio-bounce-c{0%,100%{transform:translate(0,0) rotate(-4deg) scale(1,1);}50%{transform:translate(4px,-14px) rotate(2deg) scale(1.04,.96);}}"
        "@keyframes studio-bounce-d{0%,100%{transform:translate(0,0) rotate(7deg) scale(1,1);}50%{transform:translate(-6px,-18px) rotate(2deg) scale(1.07,.93);}}"
        "@media (max-width:680px){"
        ".studio-scatter{height:auto;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.5rem;}"
        ".studio-deco{position:relative;left:auto !important;right:auto !important;top:auto !important;bottom:auto !important;}"
        ".studio-art-frame{width:76px;height:72px;}"
        "}"
    )
    fix_contrast = (
        "[data-testid=stChatMessageAvatarCustom],"
        "[data-testid=stChatMessageAvatarUser],"
        "[data-testid=stChatMessageAvatarAssistant],"
        "[data-testid=stChatMessage] [data-testid=stImage]{"
        "display:none !important;}"
        "[data-testid=stChatMessage]{padding:0.65rem 0.25rem !important;gap:0 !important;}"
        "[data-testid=stSidebar] [data-testid=stExpander],"
        "[data-testid=stSidebar] [data-testid=stExpander] > details,"
        "[data-testid=stSidebar] [data-testid=stExpander] details > div{"
        "background:var(--surface) !important;color:var(--fg) !important;"
        "border-color:var(--edge) !important;max-width:100% !important;box-sizing:border-box !important;}"
        "[data-testid=stSidebar] [data-baseweb=select] > div{"
        "background:var(--bg) !important;color:var(--fg) !important;border-color:var(--edge) !important;}"
        "[data-testid=stPopover] [role=listbox],[data-testid=stPopover] ul,ul[role=listbox]{"
        "background:var(--surface) !important;color:var(--fg) !important;}"
        "[role=option]{background:var(--surface) !important;color:var(--fg) !important;}"
        "[data-testid=stPopover] [aria-selected=true],[role=option][aria-selected=true],[role=option]:hover{"
        "background:color-mix(in srgb,var(--accent) 24%,var(--surface)) !important;color:var(--fg) !important;}"
        "[data-testid=stForm] button,[data-testid=stFormSubmitButton] button{"
        "background:var(--accent) !important;color:#ffffff !important;border:none !important;opacity:1 !important;}"
        ".tasks-page-title,[data-testid=stForm]{"
        "max-width:720px;}"
    )
    chat_bubbles = (
        ".chat-msg-row{display:flex;width:100%;margin:.45rem 0;}"
        ".chat-msg-row.is-user{justify-content:flex-end;}"
        ".chat-msg-row.is-assistant{justify-content:flex-start;align-items:flex-start;gap:.65rem;}"
        ".chat-avatar-badge{flex:0 0 44px;width:44px;height:44px;border-radius:14px;"
        "display:flex;align-items:center;justify-content:center;"
        "border:1px solid color-mix(in srgb,var(--sp-color,var(--accent)) 48%,var(--edge));"
        "background:radial-gradient(circle at 30% 25%,color-mix(in srgb,var(--sp-color,var(--accent)) 30%,transparent),var(--surface));"
        "box-shadow:0 8px 18px rgba(0,0,0,.22);margin-top:.12rem;}"
        ".chat-avatar-badge img{width:36px;height:36px;object-fit:contain;display:block;}"
        ".chat-assistant-col{flex:1 1 auto;min-width:0;max-width:min(820px,100%);}"
        ".chat-speaker-tag{display:inline-flex;align-items:center;gap:.35rem;"
        "font-size:.74rem;font-weight:700;letter-spacing:.01em;"
        "color:color-mix(in srgb,var(--sp-color,var(--accent)) 78%,var(--fg));"
        "margin-bottom:.28rem;}"
        ".chat-bubble-user{max-width:min(76%,540px);padding:.72rem 1.05rem;"
        "border-radius:20px 20px 6px 20px;"
        "background:color-mix(in srgb,var(--accent) 20%,var(--surface));"
        "border:1px solid color-mix(in srgb,var(--accent) 42%,var(--edge));"
        "color:var(--fg);box-shadow:var(--shadow);line-height:1.55;}"
        ".chat-bubble-ai{padding:.85rem 1.1rem;border-radius:6px 20px 20px 20px;"
        "background:color-mix(in srgb,var(--sp-color,var(--accent)) 9%,var(--glass));"
        "border:1px solid color-mix(in srgb,var(--sp-color,var(--accent)) 30%,var(--edge));"
        "color:var(--fg);box-shadow:var(--shadow);line-height:1.6;}"
        "[data-testid=stChatMessage]{display:none !important;}"
    )
    sidebar_guard = (
        "[data-testid=stHeader]{"
        "position:fixed !important;top:0 !important;left:0 !important;right:0 !important;"
        "height:3.2rem !important;background:transparent !important;pointer-events:none !important;z-index:1200 !important;overflow:visible !important;}"
        "[data-testid=stSidebarHeader]{"
        "position:sticky !important;top:0 !important;z-index:1300 !important;"
        "display:flex !important;justify-content:flex-end !important;align-items:center !important;"
        "padding:0.45rem 0.55rem 0.1rem !important;background:var(--side) !important;pointer-events:auto !important;}"
        "[data-testid=stSidebarCollapseButton],[data-testid=stSidebarCollapseButton] > button,"
        "[data-testid=stSidebarCollapsedControl],[data-testid=stSidebarCollapsedControl] > button,"
        "[data-testid=stExpandSidebarButton],[data-testid=stExpandSidebarButton] > button,"
        "[data-testid=stSidebarHeader] button,"
        "button[aria-label*='sidebar' i],button[title*='sidebar' i]{"
        "display:inline-flex !important;align-items:center !important;justify-content:center !important;"
        "opacity:1 !important;visibility:visible !important;pointer-events:auto !important;z-index:1350 !important;}"
        "[data-testid=stSidebarCollapsedControl],[data-testid=stExpandSidebarButton]{"
        "position:fixed !important;top:0.55rem !important;left:0.65rem !important;"
        "width:36px !important;height:36px !important;border-radius:10px !important;"
        "background:var(--surface) !important;border:1px solid var(--edge) !important;}"
        "[data-testid=stSidebar] [data-testid=stButton] > button[kind=secondary],"
        ".st-key-side_scroll_area [data-testid=stButton] > button[kind=secondary]{"
        "background:transparent !important;border-color:transparent !important;}"
    )

    base_css_path = ASSETS / "styles.css"
    base_css = base_css_path.read_text(encoding="utf-8") if base_css_path.is_file() else ""
    st.html(
        f'<style id="bloop-theme-style">{vars_css}{night}{gemini_bar}{fix_contrast}{chat_bubbles}{base_css}{sidebar_guard}</style>'
    )


def hero(theme="Gelap", animate=True, name=""):
    idle_order = ("SHINI", "ARIN", "NINI", "AMI")
    idle_files = [ASSETS / "idle" / f"{n.lower()}_idle.png" for n in idle_order]
    gif = ASSETS / "gif" / "BlooperAI_Kejar-kejaran.gif"
    optional = ASSETS / ("bloopai_light.png" if theme == "Terang" else "bloopai_dark.png")
    if animate and all(p.is_file() for p in idle_files):
        items = []
        for n, p in zip(idle_order, idle_files):
            url = _media_url(p, "image/png")
            key = n.lower()
            mask = f"-webkit-mask-image:url(&quot;{url}&quot;);mask-image:url(&quot;{url}&quot;)"
            items.append(
                f'<div class="mascot-idle-frame {key}-idle" aria-label="{n}">'
                f'<img src="{url}" alt="{n} dari BloopAI">'
                f'<div class="glass-sheen" style="{mask}"></div>'
                f'</div>'
            )
        visual = (
            '<div class="bloop-idle-row" role="img" '
            f'aria-label="Shini, Arin, Nini, dan Ami dari BloopAI">{"".join(items)}</div>'
        )
    elif animate and gif.is_file():
        animated = _media_url(gif, "image/gif")
        still = _media_url(ASSETS / "mascot_master.webp", "image/webp")
        visual = (
            f'<picture class="welcome-art">'
            f'<source media="(prefers-reduced-motion: reduce)" srcset="{still}">'
            f'<img src="{animated}" alt="Shini, Arin, Nini, dan Ami dari BloopAI">'
            f'</picture>'
        )
    elif optional.is_file():
        visual = f'<img class="welcome-still" src="{_media_url(optional, "image/png")}" alt="BloopAI">'
    else:
        photos = "".join(
            f'<img class="friend-portrait portrait-{n.lower()}" '
            f'src="{_media_url(Path(avatar(n)), "image/png")}" alt="{n}">'
            for n in FRIENDS
        )
        visual = f'<div class="friends-cluster">{photos}</div>'
    label = html.escape(greeting(name))
    st.html(f'<div class="hero"><h1>{label}</h1>{visual}</div>')


def studio_banner(kind, animate=True):
    meta = STUDIO_META.get(kind, STUDIO_META["song"])
    folder = STUDIO_DIRS.get(kind, kind)
    decorations = []
    for name, role, filename, pos_cls in meta["cast"]:
        studio_path = ASSETS / "studio" / folder / filename
        idle_path = ASSETS / "idle" / f"{name.lower()}_idle.png"
        avatar_path = avatar(name)
        key = name.lower()
        if studio_path.is_file():
            src_path = studio_path
            frame_cls = f"studio-art-frame studio-bounce-{key}" if animate else "studio-art-frame"
        else:
            src_path = idle_path if (animate and idle_path.is_file()) else (Path(avatar_path) if avatar_path else None)
            frame_cls = f"bounce-frame jump-{key}" if animate else "bounce-frame"
        if not src_path or not src_path.is_file():
            continue
        mime = "image/png" if src_path.suffix.lower() == ".png" else "image/webp"
        url = _media_url(src_path, mime)
        mask = f"-webkit-mask-image:url(&quot;{url}&quot;);mask-image:url(&quot;{url}&quot;)"
        sheen = f'<div class="glass-sheen" style="{mask}"></div>' if animate and studio_path.is_file() else ""
        decorations.append(
            f'<div class="studio-deco {pos_cls}">'
            f'<div class="{frame_cls}"><img src="{url}" alt="{html.escape(name)} - {html.escape(role)}">{sheen}</div>'
            f'</div>'
        )
    st.html(
        f'<div class="studio-chat-stage">'
        f'<h2 class="studio-chat-title">{html.escape(meta["title"])}</h2>'
        f'<p class="studio-chat-sub">{html.escape(meta["subtitle"])}</p>'
        f'<div class="studio-scatter">{"".join(decorations)}</div>'
        f'</div>'
    )


def _loading_mascot(name, animate):
    poster = _media_url(Path(avatar(name)), "image/png")
    sources = []
    if animate:
        for ext in ("webm", "mp4"):
            path = ASSETS / "video" / f"{name.title()}_Loading.{ext}"
            if path.is_file():
                url = _media_url(path, f"video/{ext}")
                sources.append(
                    f'<source src="{url}" type="video/{ext}" media="(prefers-reduced-motion: no-preference)">'
                )
    if not sources:
        return f'<img src="{poster}" alt="">'
    return (
        f'<video poster="{poster}" autoplay muted loop playsinline aria-hidden="true">'
        + "".join(sources)
        + "</video>"
    )


def loading(speakers, animate=True):
    order = ("SHINI", "ARIN", "NINI", "AMI")
    names = [n for n in order if n in speakers and n in FRIENDS]
    if not names:
        names = [n for n in speakers if n in FRIENDS]
    label = names[0].title() if len(names) == 1 else "BloopAI &amp; Friends"
    idle_files = {n: ASSETS / "idle" / f"{n.lower()}_idle.png" for n in names}
    if animate and names and all(p.is_file() for p in idle_files.values()):
        items = []
        for n in names:
            url = _media_url(idle_files[n], "image/png")
            key = n.lower()
            mask = f"-webkit-mask-image:url(&quot;{url}&quot;);mask-image:url(&quot;{url}&quot;)"
            items.append(
                f'<div class="bounce-slot">'
                f'<div class="bounce-frame jump-{key}" aria-hidden="true">'
                f'<img src="{url}" alt="">'
                f'<div class="glass-sheen" style="{mask}"></div>'
                f'</div></div>'
            )
        cls = "bloop-bounce-row is-single" if len(names) == 1 else "bloop-bounce-row"
        st.html(
            f'<div class="bloop-loading-inline" role="status">'
            f'<div class="{cls}">{"".join(items)}</div>'
            f'<span class="bloop-loading-text">{label} sedang menyiapkan jawaban…</span>'
            f'</div>'
        )
        return
    visuals = "".join(_loading_mascot(n, animate) for n in names)
    st.html(
        f'<div class="mascot-loading" role="status">'
        f'<div class="loading-friends">{visuals}</div>'
        f'<span>{label} sedang menyiapkan jawaban…</span></div>'
    )


def speech(content, key, minimal=False):
    if minimal:
        return
    encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")
    safe_id = re.sub(r"[^a-z0-9_]", "", key.lower())
    st.html(
        f"""<div class="speech-tools" id="voice-{safe_id}">
    <button type="button" data-speak aria-label="Bacakan jawaban">🔊 Bacakan</button>
    <button type="button" data-stop aria-label="Hentikan bacaan">⏹ Stop</button><span role="status"></span></div>
    <script>(()=>{{const root=document.getElementById("voice-{safe_id}");if(!root||root.dataset.init)return;root.dataset.init="1";
    const label=root.querySelector('[role=status]');
    const val=new TextDecoder().decode(Uint8Array.from(atob("{encoded}"),x=>x.charCodeAt(0)));
    root.querySelector('[data-speak]').onclick=()=>{{if(!window.speechSynthesis){{label.textContent="Suara tidak didukung.";return;}}
    window.speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(val);u.lang="id-ID";
    const v=window.speechSynthesis.getVoices().find(v=>v.lang.toLowerCase().startsWith("id"));if(v)u.voice=v;
    u.onstart=()=>label.textContent="Membaca…";u.onend=()=>label.textContent="Selesai";u.onerror=()=>label.textContent="Pembacaan berhenti.";window.speechSynthesis.speak(u);}};
    root.querySelector('[data-stop]').onclick=()=>{{if(window.speechSynthesis)window.speechSynthesis.cancel();label.textContent="Berhenti";}};
    }})();</script>"""
    )


def voice_recorder(key="composer", lang="id-ID"):
    """Compact Gemini-style mic button with DOM fill + voice_text query fallback."""
    safe_id = re.sub(r"[^a-z0-9_]", "", key.lower())
    safe_lang = html.escape(lang, quote=True)
    st.html(
        f"""<div class="record-tools-inline" id="rec-{safe_id}">
    <button type="button" data-record title="Rekam suara" aria-label="Rekam suara">🎙️</button></div>
    <script>(()=>{{const root=document.getElementById("rec-{safe_id}");if(!root||root.dataset.init)return;root.dataset.init="1";
    const btn=root.querySelector('[data-record]');
    const SR=window.SpeechRecognition||window.webkitSpeechRecognition||(window.parent&&(window.parent.SpeechRecognition||window.parent.webkitSpeechRecognition));
    if(!SR){{btn.disabled=true;btn.title="Browser belum mendukung rekam suara";return;}}
    const rec=new SR();rec.lang="{safe_lang}";rec.interimResults=true;rec.continuous=false;
    let listening=false;let finalText="";
    const findArea=()=>{{
      const roots=[document];
      try{{if(window.parent&&window.parent.document)roots.push(window.parent.document);}}catch(_){{}}
      for(const d of roots){{
        const el=d.querySelector('[data-testid="stChatInputTextArea"], [data-testid="stChatInput"] textarea, textarea');
        if(el)return el;
      }}
      return null;
    }};
    const applyToComposer=(text,commit=false)=>{{
      const area=findArea();
      if(area){{
        try{{
          const win=area.ownerDocument.defaultView||window;
          const setter=Object.getOwnPropertyDescriptor(win.HTMLTextAreaElement.prototype,"value")?.set;
          if(setter)setter.call(area,text);else area.value=text;
          area.dispatchEvent(new Event("input",{{bubbles:true}}));
          area.dispatchEvent(new Event("change",{{bubbles:true}}));
          area.focus();
          return;
        }}catch(_){{}}
      }}
      if(commit){{
        try{{
          const u=new URL(window.parent.location.href);
          u.searchParams.set("voice_text",text);
          window.parent.location.replace(u.toString());
        }}catch(_){{}}
      }}
    }};
    const resetBtn=(title)=>{{
      listening=false;btn.classList.remove("is-recording");btn.textContent="🎙️";
      if(title)btn.title=title;
    }};
    btn.onclick=()=>{{
      if(!listening){{
        finalText="";listening=true;btn.classList.add("is-recording");btn.textContent="⏹";btn.title="Mendengarkan… klik untuk stop";
        try{{rec.start();}}catch(err){{resetBtn("Gagal mulai rekam: "+(err&&err.message||"cek izin mic"));}}
      }}else{{
        try{{rec.stop();}}catch(_){{resetBtn();}}
      }}
    }};
    rec.onresult=(e)=>{{
      let interim="";
      for(let i=e.resultIndex;i<e.results.length;i++){{
        const t=e.results[i][0].transcript;
        if(e.results[i].isFinal)finalText+=t;else interim+=t;
      }}
      const combined=(finalText+interim).trim();
      if(combined)applyToComposer(combined,false);
    }};
    rec.onerror=(e)=>{{
      const msg=e.error==="not-allowed"?"Izin mikrofon ditolak browser"
        :e.error==="audio-capture"?"Mikrofon tidak terdeteksi"
        :e.error==="network"?"Speech API butuh koneksi/HTTPS":"Gagal merekam suara: "+e.error;
      resetBtn(msg);
    }};
    rec.onend=()=>{{
      const done=finalText.trim();
      resetBtn("Rekam suara");
      if(done)applyToComposer(done,true);
    }};
    }})();</script>"""
    )


def plain_markdown(text):
    return re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"[Gambar: \1]", text)
