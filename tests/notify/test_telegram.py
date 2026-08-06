from __future__ import annotations

import pytest

from openinterests.notify import telegram

TOKEN = "123456:AAAA-secret-bot-token"


def test_send_message_url_and_payload():
    calls = []

    def poster(url, payload):
        calls.append((url, payload))
        return {"ok": True, "result": {"message_id": 1}}

    res = telegram.send_message(TOKEN, 42, "hello world", poster=poster)
    assert res == {"ok": True, "result": {"message_id": 1}}
    assert len(calls) == 1
    url, payload = calls[0]
    assert url == f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    assert payload["chat_id"] == 42
    assert payload["text"] == "hello world"
    assert payload["parse_mode"] == "HTML"
    assert payload["disable_web_page_preview"] is True


def test_send_message_splits_long_text_into_chunks_under_cap():
    calls = []

    def poster(url, payload):
        calls.append(payload["text"])
        return {"ok": True}

    telegram.send_message(TOKEN, 1, "x" * 9000, poster=poster)
    assert len(calls) == 3
    for chunk in calls:
        assert len(chunk) <= 4000
    assert sum(len(c) for c in calls) == 9000


def test_send_message_splits_on_paragraph_boundaries():
    calls = []

    def poster(url, payload):
        calls.append(payload["text"])
        return {"ok": True}

    para = "a" * 2500
    telegram.send_message(TOKEN, 1, para + "\n\n" + para + "\n\n" + para, poster=poster)
    assert len(calls) >= 2
    for chunk in calls:
        assert len(chunk) <= 4000


def test_send_message_never_leaks_token_in_raised_error():
    def poster(url, payload):
        raise RuntimeError("upstream boom")

    with pytest.raises(RuntimeError) as ei:
        telegram.send_message(TOKEN, 1, "hi", poster=poster)
    assert TOKEN not in str(ei.value)


def test_default_post_error_omits_token():
    # _post must not embed the url (which carries the token) in its error.
    with pytest.raises(telegram.TelegramError) as ei:
        telegram._post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                       {"x": 1}, timeout=0.001)
    assert TOKEN not in str(ei.value)


def test_chunks_balance_tags_across_split():
    from openinterests.notify.telegram import _split_chunks
    # An italic pair straddling the split boundary: each chunk must be valid.
    long_para = "x" * 3990
    text = long_para + "\n\n<i>caveat spanning far " + "y" * 100 + "</i>"
    chunks = _split_chunks(text)
    assert len(chunks) >= 2
    for ch in chunks:
        assert ch.count("<i>") == ch.count("</i>")
        assert ch.count("<b>") == ch.count("</b>")


def test_strip_html_removes_italics_too():
    from openinterests.notify.telegram import _strip_html
    assert _strip_html("<b>x</b> <i>y</i>") == "x y"


def test_long_brief_splits_at_the_appendix_not_mid_sentence():
    """Reader 2026-08-06: a brief over the cap used to be cut at an
    arbitrary paragraph, so message 1 ended mid-plan. When an expandable
    appendix exists, the decision travels whole in message 1."""
    from openinterests.notify.telegram import _split_chunks
    body = ("A" * 3500 + "\n\nAction: flat.\n\n"
            "<blockquote expandable>detail " + "B" * 900 + "</blockquote>")
    chunks = _split_chunks(body)
    assert len(chunks) == 2
    assert chunks[0].endswith("Action: flat.")
    assert chunks[1].startswith("<blockquote expandable>")
