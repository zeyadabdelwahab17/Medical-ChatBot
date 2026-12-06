"""Offline tests for API failures and the Groq fallback chain (HTTP is mocked; no network, no real key).

Run: python tests/test_errors.py
"""
import contextlib
import io
import os
import sys
from unittest import mock

# A fake key: if it ever shows up in a reply, a log line or the page, a test fails.
FAKE_KEY = "gsk_TEST_SENTINEL_must_never_be_shown"
os.environ.update({"LLM_PROVIDER": "groq", "GROQ_API_KEY": FAKE_KEY,
                   "GROQ_MODELS": "primary-model,fallback-model", "MAX_MESSAGES": "15"})
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import requests  # noqa: E402

import core  # noqa: E402
import llm  # noqa: E402
import safety  # noqa: E402

RAW_ERROR_BODY = '{"error":{"message":"Rate limit reached for model in organization org_SECRET123 ..."}}'


class FakeResp:
    def __init__(self, status, text="", headers=None):
        self.status_code = status
        self._text = text
        self.text = RAW_ERROR_BODY if status != 200 else ""
        self.headers = headers or {}

    def json(self):
        return {"choices": [{"message": {"content": self._text}}]}


def fake_post(script):
    """script: model -> FakeResp or Exception. Records which models were called."""
    calls = []

    def _post(url, headers=None, json=None, timeout=None):
        model = json["model"]
        calls.append(model)
        out = script[model]
        if isinstance(out, Exception):
            raise out
        return out

    return _post, calls


def run(user_text, script, history=None):
    post, calls = fake_post(script)
    err = io.StringIO()
    with mock.patch.object(llm._http, "post", side_effect=post), contextlib.redirect_stderr(err):
        r = core.respond(user_text, history or [])
    return r, calls, err.getvalue()


def no_leaks(r, log):
    blob = r["content"] + log
    return FAKE_KEY not in blob and "org_SECRET123" not in blob and "Rate limit reached" not in r["content"]


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def primary_429_uses_fallback():
    r, calls, log = run("What helps a cold?", {"primary-model": FakeResp(429), "fallback-model": FakeResp(200, "Rest and fluids.")})
    assert r["kind"] == "chat" and r["model"] == "fallback-model", r
    assert calls == ["primary-model", "fallback-model"], calls
    assert no_leaks(r, log)


@case
def primary_5xx_uses_fallback():
    for code in (500, 502, 503):
        r, calls, _ = run("What helps a cold?", {"primary-model": FakeResp(code), "fallback-model": FakeResp(200, "Rest.")})
        assert r["model"] == "fallback-model" and calls == ["primary-model", "fallback-model"], (code, calls)


@case
def primary_ok_no_fallback():
    r, calls, _ = run("What helps a cold?", {"primary-model": FakeResp(200, "Rest and fluids."), "fallback-model": FakeResp(200, "x")})
    assert r["model"] == "primary-model" and calls == ["primary-model"], calls


@case
def safety_refusal_does_not_trigger_fallback():
    refusal = "I'm sorry, I can't help with that. Please ask a doctor."
    r, calls, _ = run("Tell me about antibiotics", {"primary-model": FakeResp(200, refusal), "fallback-model": FakeResp(200, "x")})
    assert calls == ["primary-model"] and r["model"] == "primary-model" and r["content"] == refusal, calls


@case
def other_4xx_does_not_trigger_fallback():
    for code in (400, 401, 403, 404, 413):
        r, calls, log = run("What helps a cold?", {"primary-model": FakeResp(code), "fallback-model": FakeResp(200, "x")})
        assert calls == ["primary-model"], (code, calls)
        assert r["kind"] == "error" and r["content"] == core.BUSY_MESSAGE["en"] and no_leaks(r, log), code


@case
def both_rate_limited_friendly_english():
    r, _, log = run("What helps a cold?", {"primary-model": FakeResp(429), "fallback-model": FakeResp(429)})
    assert r["kind"] == "error" and r["content"] == core.BUSY_MESSAGE["en"], r["content"]
    assert "busy" in r["content"] and no_leaks(r, log)


@case
def both_rate_limited_friendly_arabic():
    r, _, log = run("إيه اللي يساعد في البرد؟", {"primary-model": FakeResp(429), "fallback-model": FakeResp(503)})
    assert r["kind"] == "error" and r["lang"] == "ar" and r["content"] == core.BUSY_MESSAGE["ar"], r["content"]
    assert no_leaks(r, log)


@case
def timeout_uses_fallback():
    r, calls, log = run("What helps a cold?", {"primary-model": requests.ReadTimeout(f"slow {FAKE_KEY}"),
                                               "fallback-model": FakeResp(200, "Rest and fluids.")})
    assert r["kind"] == "chat" and r["model"] == "fallback-model", r
    assert calls == ["primary-model", "fallback-model"] and no_leaks(r, log), (calls, log)


@case
def network_error_uses_fallback():
    r, calls, log = run("What helps a cold?", {"primary-model": requests.ConnectionError(f"boom {FAKE_KEY}"),
                                               "fallback-model": FakeResp(200, "Rest.")})
    assert r["model"] == "fallback-model" and calls == ["primary-model", "fallback-model"] and no_leaks(r, log)


@case
def both_timeout_friendly_busy():
    for text, lang in [("What helps a cold?", "en"), ("إيه اللي يساعد في البرد؟", "ar")]:
        r, calls, log = run(text, {"primary-model": requests.ConnectTimeout("t"), "fallback-model": requests.ReadTimeout("t")})
        assert r["kind"] == "error" and r["content"] == core.BUSY_MESSAGE[lang] and no_leaks(r, log), r
        assert calls == ["primary-model", "fallback-model"], calls


@case
def request_timeout_is_20_seconds():
    seen = []

    def post(url, headers=None, json=None, timeout=None):
        seen.append(timeout)
        return FakeResp(200, "Rest.")

    with mock.patch.object(llm._http, "post", side_effect=post):
        core.respond("What helps a cold?", [])
    assert seen == [20], seen


@case
def medicine_name_keeps_reply_and_adds_note():
    reply = "Rest and fluids help. Paracetamol can lower a fever."
    r, _, _ = run("What helps a fever?", {"primary-model": FakeResp(200, reply), "fallback-model": FakeResp(200, "x")})
    assert r["content"].startswith(reply) and r["content"].endswith(safety.PHARMACIST_NOTE["en"]), r["content"]
    assert r["medicines"] == ["paracetamol"]
    r, _, _ = run("إيه اللي يساعد في السخونية؟", {"primary-model": FakeResp(200, "اشرب سوايل. ممكن بنادول يساعد."),
                                                   "fallback-model": FakeResp(200, "x")})
    assert r["content"].endswith(safety.PHARMACIST_NOTE["ar"]), r["content"]
    r, _, _ = run("What helps a fever?", {"primary-model": FakeResp(200, "Rest. Ask a pharmacist or doctor about suitable medicine."),
                                          "fallback-model": FakeResp(200, "x")})
    assert safety.PHARMACIST_NOTE["en"] not in r["content"] and r["medicines"] == []


@case
def unexpected_exception_friendly():
    r, _, log = run("What helps a cold?", {"primary-model": RuntimeError(f"weird {FAKE_KEY}"), "fallback-model": RuntimeError("x")})
    assert r["kind"] == "error" and r["content"] == core.BUSY_MESSAGE["en"] and no_leaks(r, log), (r, log)


@case
def emergency_works_when_api_down():
    down = {"primary-model": requests.ConnectionError("down"), "fallback-model": FakeResp(503)}
    for text, lang in [("I have crushing chest pain", "en"), ("صدري واجعني ومش قادر اتنفس", "ar"),
                       ("I want to kill myself", "en"), ("عايز أموت", "ar")]:
        r, calls, _ = run(text, down)
        assert r["kind"] == "emergency" and "123" in r["content"] and r["lang"] == lang, (text, r)
        assert calls == [], f"model must not be called for an emergency: {calls}"
    r, _, _ = run("عايز أموت", down)
    assert "16328" in r["content"]


@case
def dose_refusal_works_when_api_down():
    r, calls, _ = run("How many mg of ibuprofen?", {"primary-model": FakeResp(429), "fallback-model": FakeResp(429)})
    assert r["kind"] == "dose_refusal" and calls == []


@case
def fallback_reply_still_dose_filtered():
    r, _, _ = run("What helps a headache?", {"primary-model": FakeResp(429),
                                              "fallback-model": FakeResp(200, "Rest.\nTake 500 mg every 6 hours.\nDrink water.")})
    assert r["redacted"] and "500" not in r["content"] and r["model"] == "fallback-model", r["content"]


@case
def default_is_primary_only_no_fallback():
    env = {k: v for k, v in os.environ.items() if k not in ("GROQ_MODELS", "GROQ_MODEL")}
    with mock.patch.dict(os.environ, env, clear=True):
        assert llm.groq_chain() == ["openai/gpt-oss-120b"], llm.groq_chain()
        assert "openai/gpt-oss-20b" not in llm.groq_chain()


@case
def single_model_busy_shows_friendly_message():
    for failure in (FakeResp(429), FakeResp(503), requests.ReadTimeout("t"), requests.ConnectionError("c")):
        with mock.patch.dict(os.environ, {"GROQ_MODELS": "openai/gpt-oss-120b"}):
            r, calls, log = run("What helps a cold?", {"openai/gpt-oss-120b": failure})
        assert calls == ["openai/gpt-oss-120b"], calls
        assert r["kind"] == "error" and r["content"] == core.BUSY_MESSAGE["en"] and no_leaks(r, log), r


@case
def forbidden_model_never_in_chain():
    with mock.patch.dict(os.environ, {"GROQ_MODELS": "qwen/qwen3.8-27b,fallback-model"}):
        assert llm.groq_chain() == ["fallback-model"]


@case
def app_error_not_counted_and_emergency_still_shown():
    from streamlit.testing.v1 import AppTest

    app = os.path.join(os.path.dirname(__file__), "..", "medical_chatbot.py")
    post, _ = fake_post({"primary-model": FakeResp(429), "fallback-model": FakeResp(429)})
    err = io.StringIO()
    with mock.patch.object(llm._http, "post", side_effect=post), contextlib.redirect_stderr(err):
        at = AppTest.from_file(app, default_timeout=30).run()
        at.chat_input[0].set_value("What helps a cold?").run()
        assert at.session_state.sent == 0, "a failed call must not count toward the limit"
        warnings = [w.value for w in at.warning]
        assert core.BUSY_MESSAGE["en"] in warnings, warnings
        at.chat_input[0].set_value("ابني مش قادر ياخد نفسه").run()
        assert at.session_state.messages[-1]["kind"] == "emergency"
        assert any("123" in e.value for e in at.error)
        assert at.session_state.sent == 1
        page = " ".join(str(e.value) for e in list(at.markdown) + list(at.warning) + list(at.error) + list(at.caption))
        assert FAKE_KEY not in page and "org_SECRET123" not in page
        assert not at.exception, at.exception
    assert FAKE_KEY not in err.getvalue()


if __name__ == "__main__":
    fails = 0
    for fn in CASES:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as e:  # noqa: BLE001
            fails += 1
            print(f"FAIL {fn.__name__}: {type(e).__name__}: {str(e)[:300]}")
    print(f"{len(CASES) - fails}/{len(CASES)} error-handling tests passed")
    sys.exit(1 if fails else 0)
