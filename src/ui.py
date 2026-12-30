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
        "badge": "🎵 Hiasan Panggung",
        "subtitle": "Formasi band mini buat pemanis sebelum kirim ide lagu.",
        "cast": (
            ("SHINI", "Biola", "lagu_shini_biola.png", "pos-left-back"),
            ("ARIN", "Drum", "lagu_arin_drum.png", "pos-mid-left"),
            ("NINI", "Synth", "lagu_nini_synth.png", "pos-mid-right"),
            ("AMI", "Mic", "lagu_ami_mic.png", "pos-right-front"),
        ),
        "frames": (),
    },
    "image": {
        "title": "Studio Gambar",
        "badge": "🎨 Pojok Karya",
        "subtitle": "Karakter tersebar di sudut karya masing-masing sebagai hiasan.",
        "cast": (
            ("SHINI", "Kanvas", "gambar_shini_kanvas.png", "pos-left-back"),
            ("NINI", "Sketsa", "gambar_nini_sketsa.png", "pos-mid-left"),
            ("AMI", "Monitor", "gambar_ami_monitor.png", "pos-mid-right"),
            ("ARIN", "Tablet", "gambar_arin_tablet.png", "pos-right-front"),
        ),
        "frames": (),
    },
    "video": {
        "title": "Studio Video",
        "badge": "🎬 Set Syuting",
        "subtitle": "Suasana set kecil dengan properti syuting di tiap sudut.",
        "cast": (
            ("SHINI", "Clapper", "video_shini_clapper.png", "pos-left-back"),
            ("NINI", "Lampu", "video_nini_lampu.png", "pos-mid-left"),
            ("AMI", "Naskah", "video_ami_naskah.png", "pos-mid-right"),
            ("ARIN", "Kamera", "video_arin_kamera.png", "pos-right-front"),
        ),
        "frames": (
            ("Opening", "00:00 · Shot lebar"),
            ("Highlight", "00:05 · Zoom aksi"),
            ("Outro", "00:12 · Cut & tutup"),
        ),
    },
}


def avatar(name):
    if name not in FRIENDS:
        return None
    portrait = ASSETS / "gambar" / f"{name.title()}_3D.png"
    return str(portrait if portrait.is_file() else ASSETS / f"{name.lower()}.png")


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
        ".studio-hero{display:flex;flex-direction:column;gap:.85rem;"
        "padding:1.05rem 1.25rem 1.15rem;border-radius:1.35rem;border:1px solid var(--edge);"
        "background:radial-gradient(circle at 86% 78%,color-mix(in srgb,var(--accent) 22%,transparent),transparent 55%),"
        "linear-gradient(145deg,color-mix(in srgb,var(--accent) 10%,var(--surface)),var(--glass));"
        "margin-bottom:1rem;position:relative;overflow:hidden;}"
        ".studio-hero-badge{display:inline-block;font-size:.74rem;font-weight:600;"
        "padding:.18rem .6rem;border-radius:999px;border:1px solid var(--edge);"
        "background:color-mix(in srgb,var(--accent) 14%,transparent);margin-bottom:.35rem;}"
        ".studio-hero-copy h2{margin:0 0 .2rem;font-size:1.32rem;}"
        ".studio-hero-copy p{margin:0;color:var(--muted);font-size:.88rem;}"
        ".studio-stage{position:relative;display:flex;align-items:flex-end;justify-content:space-between;"
        "gap:.4rem;min-height:142px;padding:1.1rem .4rem .25rem;}"
        ".studio-stage::after{content:'';position:absolute;left:4%;right:4%;bottom:0;height:2px;"
        "background:linear-gradient(90deg,transparent,color-mix(in srgb,var(--edge) 85%,transparent),transparent);}"
        ".studio-deco{position:relative;display:flex;flex-direction:column;align-items:center;"
        "background:transparent;border:none;padding:0;}"
        ".studio-art-frame{position:relative;width:118px;height:108px;display:flex;align-items:flex-end;"
        "justify-content:center;background:transparent;transform-origin:center bottom;will-change:transform;}"
        ".studio-art-frame img{display:block;width:100%;height:100%;object-fit:contain;"
        "filter:drop-shadow(0 10px 18px rgba(0,0,0,.28));pointer-events:none;user-select:none;}"
        ".studio-deco.pos-right-front .studio-art-frame{width:132px;height:118px;}"
        ".studio-deco .bounce-frame{width:76px;height:76px;}"
        ".studio-deco-label{margin-top:.2rem;font-size:.7rem;color:var(--muted);font-weight:600;white-space:nowrap;}"
        ".studio-deco.pos-left-back{transform:translateY(-10px) rotate(-5deg);}"
        ".studio-deco.pos-mid-left{transform:translateY(3px) rotate(-2deg);}"
        ".studio-deco.pos-mid-right{transform:translateY(-5px) rotate(3deg);}"
        ".studio-deco.pos-right-front{transform:translateY(7px) scale(1.06) rotate(4deg);z-index:2;}"
        ".studio-motion-shini{animation:studio-float-shini 5.4s ease-in-out infinite;}"
        ".studio-motion-arin{animation:studio-float-arin 4.7s ease-in-out -1.2s infinite;}"
        ".studio-motion-nini{animation:studio-float-nini 6.1s ease-in-out -2.8s infinite;}"
        ".studio-motion-ami{animation:studio-float-ami 4.2s ease-in-out -0.7s infinite;}"
        "@keyframes studio-float-shini{0%,100%{transform:translateY(0) scale(1,1);}30%{transform:translateY(-6px) scale(1.015,.985);}65%{transform:translateY(-2px) scale(.99,1.018);}}"
        "@keyframes studio-float-arin{0%,100%{transform:translateY(0) scale(1,1);}25%{transform:translateY(-7px) scale(1.022,.978);}55%{transform:translateY(0) scale(.985,1.02);}}"
        "@keyframes studio-float-nini{0%,100%{transform:translateY(0) scale(1,1);}35%{transform:translateY(-5px) scale(1.014,.986);}70%{transform:translateY(-8px) scale(.992,1.014);}}"
        "@keyframes studio-float-ami{0%,100%{transform:translateY(0) scale(1,1);}20%{transform:translateY(-8px) scale(1.024,.976);}50%{transform:translateY(-2px) scale(.988,1.02);}}"
        ".studio-storyboard{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.5rem;margin-top:.15rem;}"
        ".studio-shot{position:relative;overflow:hidden;padding:.5rem .65rem;border-radius:.85rem;"
        "border:1px solid var(--edge);background:color-mix(in srgb,var(--bg) 52%,var(--surface));}"
        ".studio-shot strong{display:block;font-size:.76rem;color:var(--fg);}"
        ".studio-shot span{display:block;font-size:.7rem;color:var(--muted);}"
        ".studio-shot::after{content:'';position:absolute;left:0;bottom:0;height:3px;width:35%;"
        "background:var(--accent);animation:studio-playhead 3.2s ease-in-out infinite;}"
        ".studio-shot:nth-child(2)::after{animation-delay:.9s;}"
        ".studio-shot:nth-child(3)::after{animation-delay:1.8s;}"
        "@keyframes studio-playhead{0%{width:0;opacity:.35;}50%{width:100%;opacity:1;}100%{width:100%;opacity:0;}}"
        "@media (max-width:680px){"
        ".studio-stage{flex-wrap:wrap;justify-content:center;gap:.85rem;}"
        ".studio-art-frame,.studio-deco.pos-right-front .studio-art-frame{width:92px;height:86px;}"
        ".studio-deco .bounce-frame{width:62px;height:62px;}"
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
    base_css_path = ASSETS / "styles.css"
    base_css = base_css_path.read_text(encoding="utf-8") if base_css_path.is_file() else ""
    st.html(
        f'<style id="bloop-theme-style">{vars_css}{base_css}{night}{gemini_bar}{fix_contrast}</style>'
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
            frame_cls = f"studio-art-frame studio-motion-{key}" if animate else "studio-art-frame"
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
            f'<span class="studio-deco-label">{html.escape(name.title())} · {html.escape(role)}</span>'
            f'</div>'
        )
    shots_html = ""
    if meta["frames"]:
        shots = "".join(
            f'<div class="studio-shot"><strong>{html.escape(label)}</strong><span>{html.escape(desc)}</span></div>'
            for label, desc in meta["frames"]
        )
        shots_html = f'<div class="studio-storyboard">{shots}</div>'
    st.html(
        f'<div class="studio-hero studio-hero-{html.escape(kind)}">'
        f'<div class="studio-hero-copy">'
        f'<div class="studio-hero-badge">{html.escape(meta["badge"])}</div>'
        f'<h2>{html.escape(meta["title"])}</h2>'
        f'<p>{html.escape(meta["subtitle"])}</p>'
        f'</div>'
        f'<div class="studio-stage">{"".join(decorations)}</div>'
        f'{shots_html}'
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
    }})();</script>""",
        unsafe_allow_javascript=True,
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
    }})();</script>""",
        unsafe_allow_javascript=True,
    )


def plain_markdown(text):
    return re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"[Gambar: \1]", text)
