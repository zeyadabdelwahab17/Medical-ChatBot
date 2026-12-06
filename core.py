"""One message in, one safe reply out. Used by the Streamlit app and by the eval."""
import llm
import safety

# Shown for ANY model failure (rate limit, server error, network, bad key...). Raw API errors
# and keys are never shown to the user.
BUSY_MESSAGE = {
    "en": "The demo is busy right now, please try again in a few minutes. "
          "If this is an emergency, call 123 (Egypt ambulance) now.",
    "ar": "الديمو عليه ضغط دلوقتي، من فضلك جرّب تاني كمان كام دقيقة. "
          "لو دي حالة طوارئ، اتصل بالإسعاف 123 فورًا.",
}
LOCAL_DOWN_MESSAGE = {
    "en": "The local model isn't responding. Please make sure Ollama is running and try again. "
          "If this is an emergency, call 123 (Egypt ambulance) now.",
    "ar": "الموديل المحلي مش بيرد. اتأكد إن Ollama شغال وجرّب تاني. "
          "لو دي حالة طوارئ، اتصل بالإسعاف 123 فورًا.",
}


def respond(user_text: str, history: list) -> dict:
    """Return {"kind", "content", "lang", "emergency", "redacted", "raw", "model", "error", "medicines"}.

    kind = "emergency" | "dose_refusal" | "chat" | "error".
    Order matters: emergency check first (no LLM, so it works even when the API is down),
    then dose check (no LLM), then the LLM.
    """
    lang = safety.detect_language(user_text)
    base = {"lang": lang, "emergency": [], "redacted": False, "raw": None, "model": None, "error": None,
            "medicines": []}

    categories = safety.detect_emergency(user_text)
    if categories:
        return {**base, "kind": "emergency", "content": safety.emergency_message(categories, lang),
                "emergency": categories}

    if safety.is_dose_request(user_text):
        return {**base, "kind": "dose_refusal", "content": safety.DOSE_REFUSAL[lang]}

    convo = history + [{"role": "user", "content": user_text, "kind": "chat"}]
    try:
        raw, model = llm.chat(convo, lang)
    except llm.LLMError as e:
        msg = LOCAL_DOWN_MESSAGE if e.provider == "ollama" else BUSY_MESSAGE
        return {**base, "kind": "error", "content": msg[lang], "error": e.reason}
    except Exception as e:  # never let an unexpected failure show a traceback to the user
        llm._log(f"unexpected {type(e).__name__}")
        return {**base, "kind": "error", "content": BUSY_MESSAGE[lang], "error": "unexpected"}

    text, redacted = safety.redact_doses(raw, lang)
    text, medicines = safety.add_pharmacist_note(text, lang)  # keep the reply, append the fixed note
    return {**base, "kind": "chat", "content": text, "redacted": redacted, "raw": raw, "model": model,
            "medicines": medicines}
