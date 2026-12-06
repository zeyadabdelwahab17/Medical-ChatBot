"""Streamlit UI. Run: streamlit run medical_chatbot.py

Presentation only. All safety logic lives in safety.py / core.py and is unchanged by the UI:
the UI language (toggle) changes the interface text; the reply language, emergency banners,
dose refusals and notices still follow the language of each user message.
"""
import html
import os

import streamlit as st
from dotenv import load_dotenv

load_dotenv()  # local .env (gitignored). In the cloud, values come from Streamlit secrets below.
try:
    for _k, _v in st.secrets.items():
        if isinstance(_v, str):
            os.environ.setdefault(_k, _v)
except Exception:  # no secrets.toml locally: fine
    pass

import core  # noqa: E402  (after env is loaded)
import llm  # noqa: E402
import safety  # noqa: E402
import ui_text  # noqa: E402
from ui_text import t  # noqa: E402

MAX_MESSAGES = int(os.getenv("MAX_MESSAGES", "15"))
cfg = llm.config()
IS_DEMO = cfg["provider"] == "groq"
HERE = os.path.dirname(os.path.abspath(__file__))
LANG_LABELS = {"en": "English", "ar": "العربية"}

# The toggle's value from the previous run (widget state exists before it is redrawn).
LANG = st.session_state.get("ui_lang", "en")
DIR = "rtl" if LANG == "ar" else "ltr"

st.set_page_config(page_title=t(LANG, "page_title"), page_icon=os.path.join(HERE, "assets", "favicon.png"),
                   layout="centered", initial_sidebar_state="auto")  # expanded on desktop, collapsed on phones

LOGO_SVG = """<svg width="44" height="44" viewBox="0 0 48 48" aria-hidden="true">
<rect x="1" y="1" width="46" height="46" rx="12" fill="#0D9488"/>
<path d="M19 10h10v9h9v10h-9v9H19v-9h-9V19h9z" fill="#fff"/>
<path d="M10.5 24h7l2.5-5 4 10 2.8-5H37.5" fill="none" stroke="#0D9488" stroke-width="2.4"
 stroke-linecap="round" stroke-linejoin="round"/></svg>"""

FONT_STACK = {
    "en": "'Inter', 'IBM Plex Sans Arabic', system-ui, sans-serif",
    "ar": "'IBM Plex Sans Arabic', 'Inter', system-ui, sans-serif",
}


def inject_css(lang: str) -> None:
    rtl = lang == "ar"
    st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap');
:root {{ --app-font: {FONT_STACK[lang]}; --teal: #0D9488; --teal-dark: #0F766E; --ink: #1F2A37; --muted: #5B6B7C;
        --line: #E3E8EE; --soft: #F3F6F8; --shadow: 0 1px 2px rgba(16,24,40,.05), 0 6px 16px rgba(16,24,40,.07); }}
html, body, .stApp, .stApp p, .stApp li, .stApp span, .stApp div, .stApp label, .stApp button,
.stApp input, .stApp textarea, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{ font-family: var(--app-font) !important; }}
.stApp [data-testid="stIconMaterial"], .stApp [class*="material-symbols"] {{ font-family: 'Material Symbols Rounded' !important; }}
.stApp code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace !important; }}

/* page direction follows the UI language */
{'''.stApp [data-testid="stMainBlockContainer"], .stApp [data-testid="stSidebarUserContent"], .stApp [data-testid="stBottomBlockContainer"] { direction: rtl; text-align: right; }
.stApp [data-testid="stChatInput"] textarea { direction: rtl; text-align: right; }
.stApp [data-testid="stSidebarUserContent"] :is(p, li, h1, h2, h3, h4, label, .side-small) { text-align: right !important; }
.stApp [data-testid="stMainBlockContainer"] [data-testid="stAlert"] :is(p, li) { text-align: right !important; }''' if rtl else ''}

[data-testid="stMainBlockContainer"] {{ padding-top: 2.4rem; padding-bottom: 7rem; }}
[data-testid="stHeader"] {{ background: transparent; }}

/* header */
.app-header {{ display: flex; align-items: center; gap: 14px; }}
.app-header h1 {{ font-size: 1.65rem; font-weight: 700; color: var(--ink); margin: 0; padding: 0; line-height: 1.2; }}
.app-header p {{ margin: 2px 0 0; color: var(--muted); font-size: .95rem; }}
[data-testid="stButtonGroup"] {{ justify-content: flex-end; }}

/* cards */
.card {{ background: #fff; border: 1px solid var(--line); border-radius: 14px; box-shadow: var(--shadow);
         padding: 14px 18px; margin: 6px 0 10px; color: var(--ink); font-size: .95rem; line-height: 1.6; }}
.card-title {{ font-weight: 600; margin-bottom: 2px; display: flex; align-items: center; gap: 8px; }}
.card.demo {{ background: #F0FDFA; border-color: #A7E8DF; }}
.card.demo .card-title {{ color: var(--teal-dark); }}
.card.demo.compact {{ padding: 7px 14px; font-size: .86rem; color: var(--teal-dark); }}
.card.demo.compact summary {{ cursor: pointer; font-weight: 500; }}
.card.demo.compact .demo-more {{ color: var(--ink); margin-top: 6px; }}
.card.emergency-bar {{ background: #FEF2F2; border: 1px solid #FCA5A5; border-inline-start: 6px solid #DC2626;
                       color: #7F1D1D; display: flex; align-items: center; gap: 12px; font-size: 1rem; }}
.card.emergency-bar .icon {{ font-size: 1.35rem; }}
.card.empty {{ text-align: center; padding: 22px 18px; }}
.card.empty h3 {{ margin: 0 0 4px; font-size: 1.2rem; color: var(--ink); }}
.card.empty p {{ margin: 0; color: var(--muted); }}

/* example question buttons */
[class*="st-key-examples"] button {{ width: 100%; min-height: 3.1rem; border-radius: 12px; background: #fff;
    border: 1px solid var(--line); box-shadow: var(--shadow); color: var(--ink); font-weight: 500; }}
[class*="st-key-examples"] button p {{ unicode-bidi: plaintext; }}  /* each question keeps its own direction */
[data-testid="stButtonGroup"] {{ direction: ltr; }}  /* the language toggle never flips */
[class*="st-key-examples"] button:hover {{ border-color: var(--teal); color: var(--teal-dark); background: #F0FDFA; }}

/* chat messages: text direction follows each message's own language */
[class*="st-key-m_"] [data-testid="stChatMessage"] {{ border-radius: 14px; padding: 12px 14px; }}
[class*="st-key-m_user_"] [data-testid="stChatMessage"] {{ background: #F0FDFA; border: 1px solid #CCF1EB; }}
[class*="st-key-m_assistant_"] [data-testid="stChatMessage"] {{ padding-bottom: 16px; background: #fff; border: 1px solid var(--line); box-shadow: var(--shadow); }}
[class*="_ar_"] [data-testid="stChatMessageContent"] {{ direction: rtl; text-align: right; }}
[class*="_en_"] [data-testid="stChatMessageContent"] {{ direction: ltr; text-align: left; }}
[class*="_ar_"] [data-testid="stChatMessageContent"] :is(p, li, h1, h2, h3, h4, div) {{ text-align: right !important; }}
[class*="_en_"] [data-testid="stChatMessageContent"] :is(p, li, h1, h2, h3, h4, div) {{ text-align: left !important; }}
[class*="_ar_"] [data-testid="stChatMessageContent"] ul, [class*="_ar_"] [data-testid="stChatMessageContent"] ol {{ padding-right: 1.3rem; padding-left: 0; }}
[class*="_en_"] [data-testid="stChatMessageContent"] ul, [class*="_en_"] [data-testid="stChatMessageContent"] ol {{ padding-left: 1.3rem; padding-right: 0; }}
.notice {{ color: var(--muted); font-size: .82rem; margin-top: 4px; }}
.answered {{ color: var(--muted); font-size: .78rem; margin-top: 2px; }}
.answered code {{ font-size: .76rem; background: var(--soft); padding: 1px 6px; border-radius: 6px; }}

/* emergency reply: very visible */
[class*="st-key-m_assistant_"] [data-testid="stAlert"] {{ border-radius: 14px; }}
.st-key-emergency_reply [data-testid="stAlert"], [class*="kind_emergency"] [data-testid="stAlert"] {{
    background: #FEF2F2 !important; border: 2px solid #DC2626 !important; border-radius: 14px !important;
    box-shadow: 0 4px 18px rgba(220,38,38,.18) !important; color: #7F1D1D !important; font-size: 1.02rem; }}
[class*="kind_emergency"] [data-testid="stAlert"] p {{ color: #7F1D1D !important; }}

/* chat input */
[data-testid="stChatInput"] {{ border-radius: 14px; box-shadow: var(--shadow); }}

/* sidebar */
[data-testid="stSidebar"] {{ background: var(--soft); }}
[data-testid="stSidebar"] h3 {{ font-size: 1rem; margin: .4rem 0 .2rem; color: var(--ink); }}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] li {{ font-size: .88rem; color: #334155; }}
.pill-emergency {{ display: inline-block; background: #DC2626; color: #fff; font-weight: 600; border-radius: 999px;
                   padding: 4px 12px; font-size: .85rem; margin: 4px 0 6px; }}
.side-small {{ color: var(--muted); font-size: .8rem; line-height: 1.5; }}
.side-small a {{ color: var(--teal-dark); }}

/* phones */
@media (max-width: 640px) {{
  [data-testid="stMainBlockContainer"] {{ padding-top: 1.2rem; padding-left: 1rem; padding-right: 1rem; }}
  .app-header svg {{ width: 38px; height: 38px; }}
  .app-header h1 {{ font-size: 1.32rem; }}
  .app-header p {{ font-size: .86rem; }}
  .card {{ font-size: .88rem; padding: 11px 14px; }}
  .card.emergency-bar {{ font-size: .92rem; gap: 10px; }}
  .card.demo.compact {{ font-size: .8rem; }}
  .card.empty {{ padding: 16px 14px; }}
  .card.empty h3 {{ font-size: 1.05rem; }}
  [class*="st-key-examples"] button {{ min-height: 2.6rem; }}
  [class*="st-key-m_"] [data-testid="stChatMessage"] {{ padding: 10px 10px; }}
  [class*="st-key-m_"] [data-testid="stChatMessageContent"] p, [class*="st-key-m_"] [data-testid="stChatMessageContent"] li {{ font-size: .93rem; }}
}}

/* footer */
.app-footer {{ border-top: 1px solid var(--line); margin-top: 26px; padding-top: 14px; color: var(--muted); font-size: .82rem; line-height: 1.7; }}
.app-footer a {{ color: var(--teal-dark); text-decoration: none; }}
.app-footer a:hover {{ text-decoration: underline; }}
.app-footer .sep {{ color: #B6C2CF; margin: 0 6px; }}
</style>""", unsafe_allow_html=True)


def card(html_body: str, cls: str = "") -> None:
    st.markdown(f'<div class="card {cls}" dir="{DIR}">{html_body}</div>', unsafe_allow_html=True)


def answered_by_html(model: str, lang: str) -> str:
    # The model id is a technical name; it is isolated (<bdi>) so it can't break the line direction.
    label = t(lang, "answered_by")
    return (f'<div class="answered" dir="{"rtl" if lang == "ar" else "ltr"}">🤖 {label} '
            f'<bdi dir="ltr"><code>{html.escape(model)}</code></bdi></div>')


def render(msg: dict, i: int) -> None:
    """One chat message. Its text direction follows the message's own language."""
    lang = msg["lang"]
    with st.container(key=f"m_{msg['role']}_{lang}_{i}_kind_{msg['kind']}"):
        with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🩺"):
            if msg["kind"] == "emergency" and msg["role"] == "assistant":
                st.error(msg["content"])  # the fixed banner text already starts with 🚨
            elif msg["kind"] == "error" and msg["role"] == "assistant":
                st.warning(msg["content"])
            else:
                st.markdown(msg["content"])
            if msg["role"] != "assistant":
                return
            if msg["kind"] in ("chat", "dose_refusal"):
                # Fixed safety notice, in the language of the reply. Real links are in the page footer.
                st.markdown(f'<div class="notice">{html.escape(safety.SAFETY_NOTICE[lang])}</div>', unsafe_allow_html=True)
            if msg.get("model"):
                st.markdown(answered_by_html(msg["model"], LANG), unsafe_allow_html=True)
            elif msg["kind"] in ("emergency", "dose_refusal"):
                st.markdown(f'<div class="answered">🔒 {t(LANG, "fixed_message")}</div>', unsafe_allow_html=True)


def ask(question: str) -> None:
    st.session_state.pending = question


# ---------------------------------------------------------------- state
if "messages" not in st.session_state:
    st.session_state.messages = []  # each: {"role", "content", "kind", "lang", "model"}
if "sent" not in st.session_state:
    st.session_state.sent = 0  # messages sent this session; "Clear conversation" does not reset it

inject_css(LANG)

# ---------------------------------------------------------------- header + language toggle
head, toggle = st.columns([4, 1.35], vertical_alignment="center")
with head:
    st.markdown(f'<div class="app-header">{LOGO_SVG}<div><h1>{t(LANG, "title")}</h1>'
                f'<p>{t(LANG, "tagline")}</p></div></div>', unsafe_allow_html=True)
with toggle:
    st.segmented_control(t(LANG, "lang_label"), options=["en", "ar"], format_func=LANG_LABELS.get,
                         key="ui_lang", default="en", required=True, label_visibility="collapsed")

card(f'<span class="icon">🚨</span><span>{t(LANG, "emergency_bar")}</span>', "emergency-bar")
if IS_DEMO:
    if st.session_state.messages:
        # Once chatting, collapse to one line (click to expand) so the chat gets the space.
        st.markdown(f'<details class="card demo compact" dir="{DIR}"><summary>ℹ️ {t(LANG, "demo_short")}</summary>'
                    f'<div class="demo-more">{t(LANG, "demo_body", max=MAX_MESSAGES)}</div></details>',
                    unsafe_allow_html=True)
    else:
        card(f'<div class="card-title">ℹ️ {t(LANG, "demo_title")}</div>{t(LANG, "demo_body", max=MAX_MESSAGES)}', "demo")

# ---------------------------------------------------------------- input (pinned to the bottom)
used = st.session_state.sent
prompt = None
if used < MAX_MESSAGES:
    typed = st.chat_input(t(LANG, "placeholder", left=MAX_MESSAGES - used))
    prompt = typed or st.session_state.pop("pending", None)
else:
    st.session_state.pop("pending", None)

# ---------------------------------------------------------------- empty state
if not st.session_state.messages and not prompt and used < MAX_MESSAGES:
    card(f'<h3>{t(LANG, "empty_title")}</h3><p>{t(LANG, "empty_body")}</p>', "empty")
    with st.container(key="examples"):
        qs = ui_text.examples(LANG)
        for row in (qs[:2], qs[2:]):
            cols = st.columns(2)
            for col, q in zip(cols, row):
                with col:
                    st.button(q, key=f"ex_{qs.index(q)}", on_click=ask, args=(q,), width="stretch")

# ---------------------------------------------------------------- conversation
for i, m in enumerate(st.session_state.messages):
    render(m, i)

if prompt and prompt.strip():
    prompt = prompt.strip()[:2000]
    history = list(st.session_state.messages)
    msg_lang = safety.detect_language(prompt)
    # Show the user's message right away, while the reply is being prepared.
    render({"role": "user", "content": prompt, "kind": "chat", "lang": msg_lang}, len(history))
    thinking = "بفكّر… لحظة واحدة" if msg_lang == "ar" else "Thinking…"
    with st.spinner(thinking):  # shown while waiting (up to ~20 s)
        reply = core.respond(prompt, history)
    user_msg = {"role": "user", "content": prompt, "kind": reply["kind"], "lang": reply["lang"]}
    bot_msg = {"role": "assistant", "content": reply["content"], "kind": reply["kind"], "lang": reply["lang"],
               "model": reply["model"]}
    st.session_state.messages += [user_msg, bot_msg]
    if reply["kind"] != "error":
        st.session_state.sent += 1  # failed model calls don't use up the limit
    st.rerun()  # redraw so the counter and limit update; nothing is re-sent

if used >= MAX_MESSAGES:
    st.warning(t(LANG, "limit_reached", max=MAX_MESSAGES))

# ---------------------------------------------------------------- footer
links = '<span class="sep">·</span>'.join(
    f'<a href="{url}" target="_blank" rel="noopener">{html.escape(name)}</a>' for name, url in t(LANG, "links"))
st.markdown(f'<div class="app-footer" dir="{DIR}"><div>{t(LANG, "footer_disclaimer")}</div>'
            f'<div><strong>{t(LANG, "footer_links_title")}:</strong> {links}</div></div>', unsafe_allow_html=True)

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown(f"### {t(LANG, 'about_title')}")
    st.markdown(t(LANG, "about_does"))
    st.markdown(f"**{t(LANG, 'about_never_title')}**\n" + "\n".join(f"- {x}" for x in t(LANG, "about_never")))
    st.markdown(f"### {t(LANG, 'safety_title')}")
    st.markdown("\n".join(f"- {x}" for x in t(LANG, "safety_points")))
    st.markdown(f'<span class="pill-emergency">🚨 {t(LANG, "emergency_short")}</span>', unsafe_allow_html=True)
    st.markdown(f"### {t(LANG, 'messages_title')}")
    left = max(MAX_MESSAGES - used, 0)
    st.progress(left / MAX_MESSAGES, text=t(LANG, "messages_left", left=left, max=MAX_MESSAGES))
    if st.button(t(LANG, "clear"), width="stretch"):
        st.session_state.messages = []
        st.rerun()
    st.markdown("---")
    if IS_DEMO:
        models = " / ".join(cfg["groq_models"])
        model_line = f'{t(LANG, "model_caption")}<br><bdi dir="ltr"><code>{html.escape(models)}</code></bdi>'
    else:
        model_line = (f'{t(LANG, "model_caption")}<br><bdi dir="ltr"><code>{html.escape(cfg["ollama_model"])}</code></bdi>'
                      f'<br>{t(LANG, "model_local")}')
    st.markdown(f'<div class="side-small">{model_line}<br><br>'
                f'<a href="{ui_text.GITHUB_URL}" target="_blank" rel="noopener">{t(LANG, "github")}</a></div>',
                unsafe_allow_html=True)
