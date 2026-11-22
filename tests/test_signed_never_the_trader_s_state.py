"""A SIGNED SESSION NEVER READS THE TRADER'S STATE AS ITS OWN (Testnet switch, live 2026-11-19 — the family of #1432).

The operator's account folder holds what the trader wrote for it: its manual records (plan A2, lot L2) and the minute's
render's « what Markets says of each market » (`markets-states.json`). The trader stopped, a record it never ended stays
« under way » forever: on the switch's VPS Markets said « BTC · Long » for Vincent, its row opening the trader's trade
#327, and the idea that trade came from stayed « taken ». On a signed session:

- an idea is taken by the account's own signed entries (`orders.state`: what each entry opened and journaled, its idea
  carried from the ticket's « Use this plan ») — never by a trader's manual record;
- Markets' words and rows are none of the trader's render — as for any other beta account, which has no such file.

The trader's own path — its account while there is a trader — reads both as today, byte for byte."""
from __future__ import annotations

import json

import pytest

from openinterests.account import request as R
from openinterests.orders import relay as RL, sequences as S, state as ST
from openinterests.ideas import trade_ideas as ideas
from openinterests.orders import manual
from openinterests.account import files as af
from openinterests.app import pages
from tests.test_account_routes import A, desk_scene, sdk_types  # noqa: F401

pytestmark = pytest.mark.real_account
COIN = "COINA"
STUCK, SIGNED = "idea-of-the-trader-s-stuck-trade", "idea-of-a-signed-entry"
WORDS = {"words": {COIN: "Long"}, "hrefs": {COIN: "/trade/327"}, "plans": {}}


def _trader_s_files(s):
    """In the operator's folder: the trader's manual trade on COINA, from an idea, its end never written; and the
    minute's render's words of it."""
    desk = s.tn.sc.service.web
    with af.serving(A):
        root = desk.service._momentum
        m = manual.create(root, coin=COIN, direction="long", entry={"kind": "market", "price": "3.45"}, stop="3.2",
                          target="3.9", now_ms=s.tn.sc.t * 1000, approval_dir=desk.service._approval_dir)
        path = manual.folder(root) / f"{m['id']}.json"
        path.write_text(json.dumps(dict(m, idea={"idea": STUCK, "strategy": "s", "name": "n"})))
        (af.mine(root) / af.MARKET_STATES).write_text(json.dumps(WORDS))
    return root


@pytest.fixture
def signed(monkeypatch):
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    monkeypatch.setenv(RL.ENV, "testnet")                  # signed trading configured, as the switch's `session.env`


def test_a_signed_session_s_ideas_are_taken_by_its_own_entries_never_the_trader_s_record(desk_scene, signed):
    root = _trader_s_files(desk_scene)
    approval = desk_scene.tn.sc.service.web.service._approval_dir
    with af.serving(A):
        assert ideas.taken(root, approval) == set()
        #: AN ENTRY OF ITS OWN, FROM AN IDEA, OPENED AND JOURNALED IN THE SAME WRITE (`state.put`)
        own = ST.State(root, A, "testnet")
        seq = S.entry({"coin": COIN, "long": True, "qty": "3", "limit": "3.5", "stop": "3.2", "target": "3.9",
                       "leverage": 5, "quote": "q", "idea": SIGNED}, 1_000)
        assert own.begin(seq)
        assert own.put(None, was=seq, say=S.PLACED[0], opened=(COIN, RL.opened_record(dict(seq, at=1_000))))
        assert ideas.taken(root, approval) == {SIGNED}
        #: ITS POSITION CLOSED: still taken, as a trader's filled trade is
        own.set_opened(COIN, None)
        assert ideas.taken(root, approval) == {SIGNED}
        #: OUT OF THE RELAY'S LATEST ENTRIES, STILL IN ITS DURABLE JOURNAL (Codex's review of 4addba96): still taken
        from openinterests.orders import journal
        doc = json.loads(own.path.read_text())
        key, rec = next(iter(doc.pop("journal").items()))
        own.path.write_text(json.dumps(doc))
        journal._save(root, A, "testnet", {key: dict(rec, status=journal.RECONCILED)})
        assert ideas.taken(root, approval) == {SIGNED}
        #: ITS JOURNAL JUDGED IT NEVER FILLED: the idea given back, as a trader's order ended without a fill
        journal._save(root, A, "testnet", {key: dict(rec, status=journal.NOT_FILLED)})
        assert ideas.taken(root, approval) == set()


def test_a_signed_session_reads_no_word_of_the_trader_s_render(desk_scene, signed):
    from openinterests.ideas.strategies import ideas_page
    root = _trader_s_files(desk_scene)
    approval = desk_scene.tn.sc.service.web.service._approval_dir
    with af.serving(A):
        part = pages.account_part(root, approval)
        assert part["markets"]["states"] == {} and part["markets"]["hrefs"] == {}
        assert ideas_page._states(root) == {}
        assert "/trade/327" not in (desk_scene.tn.sc.service.web.asset_pane("coina")["html"] or "")


def test_the_trader_s_own_path_reads_both_as_today(desk_scene, monkeypatch):
    from openinterests.ideas.strategies import ideas_page
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(RL.ENV, "testnet")
    monkeypatch.delenv(R.NO_TRADER_ENV, raising=False)
    root = _trader_s_files(desk_scene)
    approval = desk_scene.tn.sc.service.web.service._approval_dir
    with af.serving(A):
        assert ideas.taken(root, approval) == {STUCK}
        part = pages.account_part(root, approval)
        assert part["markets"]["states"] == WORDS["words"] and part["markets"]["hrefs"] == WORDS["hrefs"]
        assert ideas_page._states(root) == WORDS["words"]


def test_an_entry_keeps_the_idea_it_came_from():
    seq = S.entry({"coin": COIN, "long": True, "qty": "3", "limit": "3.5", "stop": "3.2", "target": "3.9",
                   "leverage": 5, "quote": "q", "idea": SIGNED}, 1_000)
    assert RL.opened_record(dict(seq, at=1_000))["idea"] == SIGNED
    del seq["idea"]
    assert "idea" not in RL.opened_record(dict(seq, at=1_000))

