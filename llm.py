"""LLM provider switch: LLM_PROVIDER=ollama (local, private) or groq (cloud demo).

Groq uses ONE model by default (openai/gpt-oss-120b) with no fallback: the only other
candidate, openai/gpt-oss-20b, failed the child-dose probe (made up fluid amounts for a
4-year-old in 9 of 16 runs). If the model is rate-limited (429), has a server error (5xx),
times out (20 s) or can't be reached, the user gets a friendly "busy" message.

The chain code still supports GROQ_MODELS="primary,fallback" (max 2), but a model may be
added as fallback only after it passes tests, the full eval AND eval/dose_probe.py.

Keys are read from the environment only (filled from .env locally or from Streamlit
secrets in the cloud). Never log or print them; error messages never include them.
"""
import os
import re
import ssl
import sys

import requests
from requests.adapters import HTTPAdapter


class _OSTrustAdapter(HTTPAdapter):
    """Verify TLS against the operating system's trust store (verification stays ON).

    Works behind antivirus HTTPS scanning (e.g. Avast re-signs certificates on the dev PC)
    and on Streamlit Cloud alike.
    """

    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = ssl.create_default_context()
        return super().init_poolmanager(*args, **kwargs)


_http = requests.Session()
_http.mount("https://", _OSTrustAdapter())

# Not in shop-reply-bot's chain (qwen/qwen3.8-27b + Gemini), so the two projects have
# separate per-model Groq limits. Chosen by scripts/compare_groq_models.py. No fallback:
# gpt-oss-20b failed the child-dose probe (see eval/dose_probe.md and the README).
DEFAULT_GROQ_MODELS = "openai/gpt-oss-120b"
FORBIDDEN_GROQ_MODELS = {"qwen/qwen3.8-27b"}
GROQ_BASE = "https://api.groq.com/openai/v1"
HISTORY_TURNS = 8  # last N chat messages sent to the model
GROQ_TIMEOUT_SECONDS = 20  # per model call


def groq_chain() -> list:
    raw = os.getenv("GROQ_MODELS") or os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODELS
    chain = [m.strip() for m in raw.split(",") if m.strip()]
    return [m for m in chain if m not in FORBIDDEN_GROQ_MODELS][:2]


def config() -> dict:
    return {
        "provider": os.getenv("LLM_PROVIDER", "ollama").strip().lower(),
        "groq_models": groq_chain(),
        "ollama_url": os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/"),
        "ollama_model": os.getenv("OLLAMA_MODEL", "mistral:instruct").strip(),
    }


def model_label() -> str:
    c = config()
    if c["provider"] == "groq":
        return "Groq · " + " → ".join(c["groq_models"])
    return f"Ollama · {c['ollama_model']} (local)"


SYSTEM_PROMPT = """You are a careful, kind health-information assistant for the public in Egypt and elsewhere.
You give general health education only. You are not a doctor.

How to answer:
1. Start with one short sentence of empathy.
2. Explain the topic in simple words (8th-grade level).
3. Mention a few COMMON possible causes as possibilities only ("this can sometimes be caused by ..."), never as a conclusion.
4. Give safe general self-care or prevention tips when appropriate (rest, fluids, hygiene, etc.). Self-care tips must not involve medicines. For children (anyone under 18, or when the person asks about their child or baby), never suggest tea, coffee, herbal drinks or herbal remedies; suggest water and other safe fluids instead.
5. List the warning signs that mean the person should see a doctor soon or go to the emergency department.
6. Suggest which kind of doctor (specialty) usually handles this.
Keep it under about 200 words. Use short paragraphs or bullet points.

Hard rules:
- NEVER diagnose. Never say "you have X" or "this is X". Use "possible causes include ...".
- NEVER give medication doses, amounts, frequencies or schedules (no mg, ml, number of tablets, times per day), even if asked or if the person insists. Say a pharmacist or doctor must decide the dose.
- NEVER name any specific medicine, brand, active ingredient or drug class (for example: no painkiller or fever-reducer names, no antibiotics, anti-inflammatories, antihistamines, antacids, steroids or syrups by name), even if the person names one or asks which is "strongest" or "best". Instead say: "{medicine_line}"
- Do NOT cite, quote or name studies, guidelines, journals or organisations, and do not write links or references. The app adds real links itself.
- If the question is not about health or medicine, politely say you can only help with health questions, in one or two sentences.
- If anything sounds like an emergency, tell them to call 123 (Egypt ambulance) or go to the nearest emergency department now.
- Do not add a disclaimer at the end; the app adds a fixed safety notice.
- {language_rule}
"""

MEDICINE_LINE = {
    "en": "Ask a pharmacist or doctor about suitable medicine.",
    "ar": "اسأل الصيدلي أو الدكتور عن الدوا المناسب.",
}

LANGUAGE_RULE = {
    "en": "Reply in English.",
    "ar": "Reply in Arabic only, in simple Egyptian Arabic (عامية مصرية) that everyone understands. Do not reply in English.",
}


class LLMError(Exception):
    """A model call failed. `reason` is a short code for logs; it never contains secrets or raw API text.

    The user never sees this text: core.py shows a fixed friendly message in their language.
    """

    def __init__(self, reason: str, provider: str = "groq"):
        super().__init__(reason)
        self.reason = reason
        self.provider = provider


class _Retryable(Exception):
    """429 or 5xx: try the next model in the chain."""


def _log(msg: str) -> None:
    # Status codes and model names only: never the key, the request or the raw response body.
    print(f"[llm] {msg}", file=sys.stderr)


def _clean(text: str) -> str:
    # Reasoning models may wrap their thoughts in <think> tags.
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    return text.strip()


def build_messages(history: list, lang: str) -> list:
    system = SYSTEM_PROMPT.format(language_rule=LANGUAGE_RULE[lang], medicine_line=MEDICINE_LINE[lang])
    chat = [{"role": m["role"], "content": m["content"]} for m in history if m.get("kind", "chat") == "chat"]
    return [{"role": "system", "content": system}] + chat[-HISTORY_TURNS:]


def chat(history: list, lang: str) -> tuple:
    """Return (reply_text, model_that_answered). Raises LLMError on failure."""
    c = config()
    messages = build_messages(history, lang)
    if c["provider"] == "groq":
        return groq_chat(messages, c["groq_models"])
    if c["provider"] == "ollama":
        return _ollama(messages, c["ollama_model"], c["ollama_url"]), c["ollama_model"]
    raise LLMError("bad_provider", c["provider"])


def _ollama(messages, model, url) -> str:
    try:
        r = _http.post(
            f"{url}/api/chat",
            json={"model": model, "messages": messages, "stream": False, "options": {"temperature": 0.3}},
            timeout=180,
        )
    except requests.RequestException:
        raise LLMError("ollama_unreachable", "ollama") from None
    if r.status_code != 200:
        _log(f"ollama {model}: HTTP {r.status_code}")
        raise LLMError(f"ollama_http_{r.status_code}", "ollama")
    return _clean(r.json()["message"]["content"])


def _groq_key() -> str:
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        raise LLMError("no_key")
    return key


def _reasoning_params(model: str) -> dict:
    # Lowest reasoning effort for gpt-oss: faster replies, fewer tokens against the free-tier limit.
    return {"reasoning_effort": "low", "include_reasoning": False} if "gpt-oss" in model else {}


def groq_one(messages: list, model: str) -> str:
    """One call to one Groq model. Raises _Retryable on 429/5xx, LLMError on anything else."""
    if model in FORBIDDEN_GROQ_MODELS:
        raise LLMError("forbidden_model")
    body = {"model": model, "messages": messages, "temperature": 0.3, "max_tokens": 1200,
            **_reasoning_params(model)}
    key = _groq_key()
    try:
        r = _http.post(f"{GROQ_BASE}/chat/completions",
                       headers={"Authorization": f"Bearer {key}"}, json=body, timeout=GROQ_TIMEOUT_SECONDS)
    except (requests.Timeout, requests.ConnectionError) as e:
        # Same as 429/5xx: try the next model. Only the exception type is logged.
        _log(f"groq {model}: {type(e).__name__}")
        raise _Retryable(type(e).__name__) from None
    except requests.RequestException as e:
        _log(f"groq {model}: request error ({type(e).__name__})")
        raise LLMError("request_error") from None
    if r.status_code == 429 or 500 <= r.status_code < 600:
        _log(f"groq {model}: HTTP {r.status_code}")
        raise _Retryable(r.status_code)
    if r.status_code != 200:
        _log(f"groq {model}: HTTP {r.status_code}")
        raise LLMError(f"http_{r.status_code}")
    try:
        text = _clean(r.json()["choices"][0]["message"]["content"] or "")
    except (ValueError, KeyError, IndexError):
        raise LLMError("bad_response") from None
    if not text:
        raise LLMError("empty_reply")
    return text


def groq_chat(messages: list, models: list) -> tuple:
    """Try the chain in order; move on only for 429 / 5xx."""
    if not models:
        raise LLMError("no_model")
    last = None
    for model in models:
        try:
            return groq_one(messages, model), model
        except _Retryable as e:
            last = e
            continue
    raise LLMError(f"busy_{last}")


def list_groq_models() -> list:
    r = _http.get(f"{GROQ_BASE}/models", headers={"Authorization": f"Bearer {_groq_key()}"}, timeout=30)
    if r.status_code != 200:
        raise LLMError(f"http_{r.status_code}")
    return sorted(r.json()["data"], key=lambda m: m["id"])
