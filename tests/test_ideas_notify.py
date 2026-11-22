"""TRADE IDEAS, LOT G (`docs/machine/IDEAS-MANDATE.md` §5.6): a useful notification per new idea, never twice — its
market, its side, its thesis and a link to its card — through the existing recaps and their per-strategy switch; no
Approve, no order; the notifications page lists the active strategies with their side and unit."""
from __future__ import annotations

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.ideas import recaps
from tests.test_ideas_judge import C, H4, _born
from tests.test_ideas_judge import NOW as NOW_ISO
from tests.account_scene import mine


@pytest.fixture
def root(tmp_path):
    ideas.install(tmp_path, now_iso=NOW_ISO)
    book = _born()
    second = dict(next(iter(book["ideas"].values())), id="short-x", coin="BTC", strategy="short-build-up-breakdown",
                  name="Short build-up · Breakdown", direction="short", close_ms=C)
    book["ideas"]["short-x"] = second
    ideas.save(tmp_path, book, now_ms=C)
    return tmp_path


def test_one_message_per_close_a_line_per_new_idea_never_twice(root):
    sent = []
    got = ideas.notify(root, now_ms=C + 600_000, send=sent.append, url="https://oi.example")
    assert sorted(got) == ["short-x", f"spot-bid-breakout-X-{C}"] and len(sent) == 1
    text = sent[0]
    assert text.splitlines()[0] == "<b>New ideas · 4H close 13:00</b>"
    assert "<b>X</b> · Long · Spot bid · Breakout · <a href=\"https://oi.example/asset/x/?idea=spot-bid-breakout-X-" in text
    assert "<b>BTC</b> · Short · Short build-up · Breakdown" in text
    assert "Approve" not in text
    assert ideas.notify(root, now_ms=C + 660_000, send=sent.append, url=None) == [] and len(sent) == 1


def test_a_strategy_unfollowed_is_never_sent_a_former_left_out_list_no_longer_read(root):
    """Was « a strategy left out of the recaps is never sent »: Follow is the one setting (Vincent,
    2026-11-14: « Unfollow retire du Playbook et coupe les notifications »). A per-strategy list saved before is not read; Unfollow cuts."""
    import json
    from openinterests.ideas.strategies import store
    (mine(root) / "profile.json").write_text(json.dumps({"notifications": dict(recaps.DEFAULT,
                                                                         excluded=["short-build-up-breakdown"])}))
    store.unfollow(root, "spot-bid-breakout", now=NOW_ISO)
    assert ideas.notify(root, now_ms=C + 600_000, send=lambda t: None, url=None) == ["short-x"]


def test_a_message_refused_marks_nothing_and_is_sent_again(root):
    def down(text):
        raise OSError("telegram down")
    with pytest.raises(OSError):
        ideas.notify(root, now_ms=C + 600_000, send=down, url=None)
    assert ideas.notified(root) == {}
    assert len(ideas.notify(root, now_ms=C + 660_000, send=lambda t: None, url=None)) == 2


def test_an_ended_or_taken_idea_is_never_sent(root, monkeypatch):
    monkeypatch.setattr(ideas, "taken", lambda root_, ad=None: {"short-x"})
    book = ideas.load(root)
    book["ideas"][f"spot-bid-breakout-X-{C}"]["end"] = {"reason": "stop", "at_ms": C}
    ideas.save(root, book, now_ms=C)
    assert ideas.notify(root, now_ms=C + 600_000, send=lambda t: None, url=None) == []


def test_at_chosen_times_one_recap_at_the_slot_due_only(root, monkeypatch):
    recaps.write(root, dict(recaps.DEFAULT, mode="times", times=["08:00"]), at_ms=C - 10 * H4)
    sent = []
    monkeypatch.setattr(recaps, "due", lambda prefs, **k: None)
    assert ideas.notify(root, now_ms=C + 600_000, send=sent.append, url=None) == [] and sent == []
    monkeypatch.setattr(recaps, "due", lambda prefs, **k: {"hm": "08:00", "key": "k", "at_ms": C, "earlier": []})
    assert len(ideas.notify(root, now_ms=C + 600_000, send=sent.append, url=None)) == 2
    assert sent[0].splitlines()[0] == "<b>New ideas · Recap 08:00</b>"


def test_the_notifications_page_lists_no_strategy_follow_is_the_one_setting(root):
    """Was « the notifications page lists the active strategies with side and unit », each with its « In recaps »
    switch: gone (ONE FOLLOW SETTING, Vincent 2026-11-14) — the strategies in the recaps are those followed."""
    from openinterests.app import notifications_page
    page = next(iter(notifications_page.render(root).values()))
    assert "data-strategies" not in page and "In recaps" not in page and "Spot bid · Breakout" not in page



def test_on_testnet_an_idea_it_does_not_trade_is_never_in_a_recap(root):
    sent = []
    assert ideas.notify(root, now_ms=C + 600_000, send=sent.append, url=None, traded=frozenset({"BTC"})) == ["short-x"]
    assert "<b>X</b>" not in sent[0]



def test_telegram_carries_another_owner_s_strategy_only_while_the_operator_follows_it(root):
    """Plan A4, lot 2 (mandate §1 ter, point 2): a strategy in service of another owner is in no recap until the
    operator's Follow; archived by its owner after, it leaves the recaps — never one the operator did not choose."""
    import json
    from openinterests.ideas.strategies import store
    path = root / store.ROOT_NAME / "short-build-up-breakdown" / "strategy.json"
    path.write_text(json.dumps(dict(json.loads(path.read_text()), owner="someone-else")))
    store.unfollow(root, "short-build-up-breakdown", now=NOW_ISO)
    got = ideas.notify(root, now_ms=C + 600_000, send=lambda t: None, url=None)
    assert got == [f"spot-bid-breakout-X-{C}"]
    store.follow(root, "short-build-up-breakdown", now=NOW_ISO)
    assert ideas.notify(root, now_ms=C + 660_000, send=lambda t: None, url=None) == ["short-x"]
    book = ideas.load(root)
    book["ideas"]["short-y"] = dict(book["ideas"]["short-x"], id="short-y", coin="ETH")
    ideas.save(root, book, now_ms=C)
    path.write_text(json.dumps(dict(json.loads(path.read_text()), archived_at=NOW_ISO)))   # its owner's archive
    assert ideas.notify(root, now_ms=C + 720_000, send=lambda t: None, url=None) == []
