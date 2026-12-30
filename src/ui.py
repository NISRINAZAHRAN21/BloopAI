"""Trusted visual markup and browser speech. User/AI text never becomes raw HTML."""
import base64
import html
from pathlib import Path
import re
import streamlit as st
from streamlit import runtime
from .config import ASSETS, FRIENDS
from .calendar_id import greeting


STUDIO_META = {
    "song": {
        "title": "Studio Lagu",
        "badge": "🎵 Studio Kreatif",
        "subtitle": "Arin & Ami siap racik beat, lirik, dan nuansa lagu sebelum masuk ke obrolan.",
        "cast": (
            ("ARIN", "DJ / Beat", "🎧"),
            ("AMI", "Synth / Hook", "🎹"),
            ("SHINI", "Chime / Vocal", "✨"),
        ),
        "frames": (),
    },
    "image": {
        "title": "Studio Gambar",
        "badge": "🎨 Studio Kreatif",
        "subtitle": "Tiap karakter pegang media beda—dari kanvas lukis, monitor edit, kertas sketsa, sampai tablet.",
        "cast": (
            ("SHINI", "Kanvas Lukis", "🖌️"),
            ("AMI", "Edit Komputer", "🖥️"),
            ("NINI", "Sketsa Kertas", "📄"),
            ("ARIN", "Tablet / Pad", "✏️"),
        ),
        "frames": (),
    },
    "video": {
        "title": "Studio Video",
        "badge": "🎬 Studio Kreatif",
        "subtitle": "Diakalin jadi blok storyboard 3 adegan—opening, highlight, dan outro—biar alurnya kebayang.",
        "cast": (
            ("SHINI", "Scene 1 · Buka", "00:00"),
            ("ARIN", "Scene 2 · Gerak", "00:05"),
            ("NINI", "Scene 3 · Twist", "00:10"),
            ("AMI", "Scene 4 · Tutup", "00:14"),
        ),
        "frames": (
            ("Opening", "Shot lebar + judul"),
            ("Highlight", "Zoom karakter & aksi"),
            ("Outro", "Cut transisi + CTA"),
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
        ".studio-hero{display:flex;flex-direction:column;gap:.9rem;"
        "padding:1.05rem 1.25rem;border-radius:1.3rem;border:1px solid var(--edge);"
        "background:linear-gradient(135deg,color-mix(in srgb,var(--accent) 16%,var(--surface)),var(--glass));"
        "margin-bottom:1rem;}"
        ".studio-hero-top{display:flex;align-items:center;justify-content:space-between;gap:1rem;flex-wrap:wrap;}"
        ".studio-hero-badge{display:inline-block;font-size:.76rem;font-weight:600;"
        "padding:.2rem .65rem;border-radius:999px;border:1px solid var(--edge);"
        "background:color-mix(in srgb,var(--accent) 14%,transparent);margin-bottom:.4rem;}"
        ".studio-hero-copy h2{margin:0 0 .25rem;font-size:1.35rem;}"
        ".studio-hero-copy p{margin:0;color:var(--muted);font-size:.9rem;}"
        ".studio-cast-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));gap:.55rem;width:100%;}"
        ".studio-cast-card{position:relative;display:flex;flex-direction:column;align-items:center;gap:.25rem;"
        "padding:.5rem .45rem .45rem;border-radius:1rem;border:1px solid var(--edge);"
        "background:color-mix(in srgb,var(--surface) 78%,transparent);}"
        ".studio-cast-tool{position:absolute;top:.35rem;right:.42rem;font-size:.72rem;font-weight:600;"
        "color:var(--muted);background:color-mix(in srgb,var(--bg) 65%,transparent);"
        "padding:.08rem .38rem;border-radius:999px;border:1px solid var(--edge);}"
        ".studio-cast-card .bounce-frame{width:54px;height:54px;}"
        ".studio-cast-name{font-size:.78rem;color:var(--fg);font-weight:700;}"
        ".studio-cast-role{font-size:.7rem;color:var(--muted);text-align:center;line-height:1.2;}"
        ".studio-hero-image .studio-cast-card{border-style:dashed;}"
        ".studio-storyboard{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.5rem;}"
        ".studio-shot{position:relative;overflow:hidden;padding:.55rem .7rem;border-radius:.9rem;"
        "border:1px solid var(--edge);background:color-mix(in srgb,var(--bg) 55%,var(--surface));}"
        ".studio-shot strong{display:block;font-size:.78rem;color:var(--fg);}"
        ".studio-shot span{display:block;font-size:.71rem;color:var(--muted);}"
        ".studio-shot::after{content:'';position:absolute;left:0;bottom:0;height:3px;width:35%;"
        "background:var(--accent);animation:studio-playhead 3.2s ease-in-out infinite;}"
        ".studio-shot:nth-child(2)::after{animation-delay:.9s;}"
        ".studio-shot:nth-child(3)::after{animation-delay:1.8s;}"
        "@keyframes studio-playhead{0%{width:0;opacity:.35;}50%{width:100%;opacity:1;}100%{width:100%;opacity:0;}}"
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
    cards = []
    for n, role, tool in meta["cast"]:
        idle_path = ASSETS / "idle" / f"{n.lower()}_idle.png"
        avatar_path = avatar(n)
        src_path = idle_path if (animate and idle_path.is_file()) else (Path(avatar_path) if avatar_path else None)
        if src_path and src_path.is_file():
            mime = "image/png" if src_path.suffix.lower() == ".png" else "image/webp"
            url = _media_url(src_path, mime)
            key = n.lower()
            anim_cls = f"bounce-frame jump-{key}" if animate else "bounce-frame"
            cards.append(
                f'<div class="studio-cast-card">'
                f'<span class="studio-cast-tool">{html.escape(tool)}</span>'
                f'<div class="{anim_cls}"><img src="{url}" alt="{html.escape(n)}"></div>'
                f'<span class="studio-cast-name">{html.escape(n.title())}</span>'
                f'<span class="studio-cast-role">{html.escape(role)}</span>'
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
        f'<div class="studio-hero-top">'
        f'<div class="studio-hero-copy">'
        f'<div class="studio-hero-badge">{html.escape(meta["badge"])}</div>'
        f'<h2>{html.escape(meta["title"])}</h2>'
        f'<p>{html.escape(meta["subtitle"])}</p>'
        f'</div>'
        f'</div>'
        f'<div class="studio-cast-row">{"".join(cards)}</div>'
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
