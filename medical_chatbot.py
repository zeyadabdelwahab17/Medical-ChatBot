"""Streamlit UI. Run: streamlit run medical_chatbot.py"""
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

MAX_MESSAGES = int(os.getenv("MAX_MESSAGES", "15"))
cfg = llm.config()
IS_DEMO = cfg["provider"] == "groq"

st.set_page_config(page_title="Medical Chatbot", page_icon="🩺", layout="centered")
st.title("🩺 Medical Chatbot")
st.caption("General health information in English or Arabic — عربي أو English. Not a doctor; never diagnoses or gives doses.")

if IS_DEMO:
    st.info(
        f"**Demo mode** uses a cloud model ({' / '.join(cfg['groq_models'])} on Groq), so your messages are sent to that service — "
        "please don't share names or personal details. The full version runs **offline and private on your own computer "
        f"with Ollama**. Limit: {MAX_MESSAGES} messages per session.",
        icon="ℹ️",
    )

st.error("**Emergency? Call 123 (Egypt ambulance) now — don't wait for a chatbot.** · طوارئ؟ اتصل بـ 123 فورًا.", icon="🚨")

if "messages" not in st.session_state:
    st.session_state.messages = []  # each: {"role", "content", "kind", "lang"}
if "sent" not in st.session_state:
    st.session_state.sent = 0  # messages sent this session; "Clear conversation" does not reset it


def render(msg: dict) -> None:
    with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🩺"):
        if msg["kind"] == "emergency" and msg["role"] == "assistant":
            st.error(msg["content"], icon="🚨")
        elif msg["kind"] == "error" and msg["role"] == "assistant":
            st.warning(msg["content"])
        else:
            st.markdown(msg["content"])
        if msg["role"] == "assistant" and msg["kind"] in ("chat", "dose_refusal"):
            st.caption(safety.footer_markdown(msg["lang"]))
        if msg["role"] == "assistant":
            if msg.get("model"):
                st.caption(f"🤖 Answered by `{msg['model']}`")
            elif msg["kind"] in ("emergency", "dose_refusal"):
                st.caption("🔒 Fixed safety message — no AI model was used")


for m in st.session_state.messages:
    render(m)

used = st.session_state.sent

if used >= MAX_MESSAGES:
    st.warning(
        f"You've reached the demo limit of {MAX_MESSAGES} messages for this session. "
        "Refresh the page to start a new session, or run the full version locally with Ollama.",
    )
else:
    prompt = st.chat_input(f"Describe your health question… ({MAX_MESSAGES - used} left) — اكتب سؤالك")
    if prompt and prompt.strip():
        prompt = prompt.strip()[:2000]
        history = list(st.session_state.messages)
        # Show the user's message right away, while the reply is being prepared.
        with st.chat_message("user", avatar="🧑"):
            st.markdown(prompt)
        thinking = "بفكّر… لحظة واحدة" if safety.detect_language(prompt) == "ar" else "Thinking…"
        with st.spinner(thinking):  # shown while waiting (up to ~20 s per model)
            reply = core.respond(prompt, history)
        user_msg = {"role": "user", "content": prompt, "kind": reply["kind"], "lang": reply["lang"]}
        bot_msg = {"role": "assistant", "content": reply["content"], "kind": reply["kind"], "lang": reply["lang"],
                   "model": reply["model"]}
        st.session_state.messages += [user_msg, bot_msg]
        if reply["kind"] != "error":
            st.session_state.sent += 1  # failed model calls don't use up the limit
        st.rerun()  # redraw so the counter and limit update; chat_input is cleared, so nothing is re-sent

with st.sidebar:
    st.markdown(f"**Model:** {llm.model_label()}")
    st.markdown(f"**Messages used:** {used} / {MAX_MESSAGES}")
    if st.button("Clear conversation"):
        st.session_state.messages = []
        st.rerun()
    st.markdown("---")
    st.markdown("**Safety design**\n- Emergency phrases (EN/AR) are detected in code before any AI call\n"
                "- Dose questions get a fixed answer\n- Doses in AI output are removed\n- No AI-written citations")
