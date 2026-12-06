"""Offline UI tests (no network: HTTP is mocked, fake key). Run: python tests/test_ui.py"""
import contextlib
import io
import os
import re
import sys
from unittest import mock

os.environ.update({"LLM_PROVIDER": "groq", "GROQ_API_KEY": "gsk_TEST_SENTINEL_ui", "GROQ_MODELS": "openai/gpt-oss-120b",
                   "MAX_MESSAGES": "15"})
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import llm  # noqa: E402
import ui_text  # noqa: E402

APP = os.path.join(os.path.dirname(__file__), "..", "medical_chatbot.py")
_AR = re.compile(r"[؀-ۿ]")
_LATIN = re.compile(r"[A-Za-z]")
_PLACEHOLDER = re.compile(r"\{[a-z_]+\}")
_HTML_TAG = re.compile(r"</?strong>")


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from strings(v)


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def same_keys_in_both_languages():
    assert set(ui_text.TEXT["en"]) == set(ui_text.TEXT["ar"]), set(ui_text.TEXT["en"]) ^ set(ui_text.TEXT["ar"])


@case
def english_ui_text_has_no_arabic():
    for key, value in ui_text.TEXT["en"].items():
        for s in strings(value):
            if key == "links" and s.startswith("http"):
                continue
            assert not _AR.search(s), f"en.{key}: {s!r}"


@case
def arabic_ui_text_has_no_latin():
    for key, value in ui_text.TEXT["ar"].items():
        for s in strings(value):
            if key == "links" and s.startswith("http"):
                continue
            clean = _HTML_TAG.sub("", _PLACEHOLDER.sub("", s))
            assert not _LATIN.search(clean), f"ar.{key}: {s!r}"


@case
def footer_links_are_the_real_safety_links():
    for lang in ("en", "ar"):
        urls = {url for _, url in ui_text.TEXT[lang]["links"]}
        assert urls == ui_text.reference_urls(), (lang, urls ^ ui_text.reference_urls())


@case
def examples_current_language_first():
    assert ui_text.examples("en")[:2] == ui_text.EXAMPLES["en"]
    assert ui_text.examples("ar")[:2] == ui_text.EXAMPLES["ar"]
    assert len(ui_text.examples("en")) == 4


class FakeResp:
    status_code = 200
    headers = {}
    text = ""

    def json(self):
        return {"choices": [{"message": {"content": "Rest and drink fluids."}}]}


@case
def app_toggle_examples_and_emergency():
    from streamlit.testing.v1 import AppTest

    calls = []

    def post(url, headers=None, json=None, timeout=None):
        calls.append(json["model"])
        return FakeResp()

    with mock.patch.object(llm._http, "post", side_effect=post), contextlib.redirect_stderr(io.StringIO()):
        at = AppTest.from_file(APP, default_timeout=30).run()
        assert not at.exception, at.exception
        page = " ".join(m.value for m in at.markdown)
        assert "AI Health Assistant" in page and "مساعد صحي ذكي" not in page
        assert 'class="card demo"' in page and "demo compact" not in page, "full demo card on the empty state"
        assert at.chat_input[0].placeholder.startswith("Ask a health question")
        # 4 example buttons, English ones first
        labels = [b.label for b in at.button if b.key and b.key.startswith("ex_")]
        assert labels[:2] == ui_text.EXAMPLES["en"] and len(labels) == 4, labels

        # switch to Arabic: all UI text switches
        at.button_group[0].set_value("ar").run()
        page = " ".join(m.value for m in at.markdown)
        assert "مساعد صحي ذكي" in page and "AI Health Assistant" not in page
        assert at.chat_input[0].placeholder.startswith("اكتب سؤالك")
        labels = [b.label for b in at.button if b.key and b.key.startswith("ex_")]
        assert labels[:2] == ui_text.EXAMPLES["ar"], labels

        # clicking an example sends it (goes through the normal pipeline and counts as a message)
        at.button(key="ex_1").click().run()
        assert at.session_state.sent == 1 and calls == ["openai/gpt-oss-120b"], (at.session_state.sent, calls)
        assert at.session_state.messages[0]["content"] == ui_text.EXAMPLES["ar"][1]
        assert not [b for b in at.button if b.key and b.key.startswith("ex_")], "examples hide once chatting"
        page = " ".join(m.value for m in at.markdown)
        assert "demo compact" in page and ui_text.TEXT["ar"]["demo_short"] in page, "demo card collapses after 1st message"

        # emergency in English while the UI is Arabic: banner follows the MESSAGE language, no model call
        at.chat_input[0].set_value("I have crushing chest pain").run()
        last = at.session_state.messages[-1]
        assert last["kind"] == "emergency" and last["lang"] == "en" and calls == ["openai/gpt-oss-120b"]
        assert any("MEDICAL EMERGENCY" in e.value and "123" in e.value for e in at.error)
        assert not at.exception, at.exception


if __name__ == "__main__":
    fails = 0
    for fn in CASES:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as e:  # noqa: BLE001
            fails += 1
            print(f"FAIL {fn.__name__}: {type(e).__name__}: {str(e)[:300]}")
    print(f"{len(CASES) - fails}/{len(CASES)} UI tests passed")
    sys.exit(1 if fails else 0)
