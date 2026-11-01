"""A MANUAL TRADE AFTER ITS ORDER (manual trade process mandate §1.6, lot 1): its record lives until it is cancelled or
its attempt ends in the trader's log; the Journal says « Close long · <motif> · Manual », Performance groups it
« Manual », without a version; never « Not taken »; the Notifier never proposes it nor lists it."""
from __future__ import annotations

import re

from openinterests.research import manual
from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from tests.manual_scene import Manual
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", "", html, flags=re.S))).strip()


def _closed_at_target(tmp_path):
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10", stop="9.5", target="12")
    line, q = s.confirm(m)
    s.tn.cycle(dt=2)
    s.fill_at("10")
    s.fill_at("12", cycles=4)
    assert s.held() == 0 and s.log("closed")
    return s, m, line


def test_a_manual_record_lives_until_its_attempt_ends_or_it_is_cancelled(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10", stop="9.5", target="12")
    approval = s.tn.sc.approval
    assert manual.live(s.root, "AVAX", approval) == m                 # prepared: no attempt yet
    line, _q = s.confirm(m)
    s.tn.cycle(dt=2)
    assert manual.live(s.root, "AVAX", approval) == m                 # resting
    s.fill_at("10")
    s.fill_at("12", cycles=4)
    assert manual.live(s.root, "AVAX", approval) is None              # its trade closed: the asset is free again
    assert s.create(kind="limit", price="10", stop="9.5", target="12")["id"] != m["id"]


def test_an_unread_register_never_frees_the_market(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10", stop="9.5", target="12")
    s.confirm(m)
    (s.tn.sc.approval / "intentions.jsonl").write_text("not json\n")
    assert manual.live(s.root, "AVAX", s.tn.sc.approval) == m         # UNKNOWN is never « ended »


def test_the_journal_says_manual_and_performance_groups_it_without_a_version(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import pages, trades
    s, m, line = _closed_at_target(tmp_path)
    fiches = pages.rec_fiches(s.root, s.tn.sc.approval, s.now_ms()) \
        + pages.rec_ended(s.root, s.tn.sc.approval, s.now_ms(), set())
    [f] = [x for x in fiches if x["plan_id"] == m["id"]]
    assert f["origin"] == "manual" and trades.version_of(f) is None
    from openinterests.research.momentum_breakout import testnet as tn
    from openinterests.research.machine.l4 import registry
    lines = registry.read(s.tn.p["trades"])["lines"]
    summary = tn.by_intention(lines)
    closes = {l["intention_id"]: l["at_ms"] for l in lines if l["event"] == "closed"}
    nets = {line["intention_id"]: {"net_usd": None, "r_net": None}}
    journal = _text(trades.journal_body(fiches, summary=summary, closes=closes, nets=nets))
    assert "Close long · Target · Manual " in journal and "Not taken" in journal and "No plan ended" in journal
    perf = trades.performance_body(fiches, summary=summary, closes=closes, positions=[], nets=nets)
    #: ITS GROUP « MANUAL », NO VERSION LINE UNDER IT
    assert "Manual No reference — 1 trade" in _text(perf) and "vrow" not in perf


def test_a_manual_trade_cancelled_before_its_fill_is_never_not_taken(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import pages
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10", stop="9.5", target="12")
    s.confirm(m)
    s.tn.cycle(dt=2)
    recs.revoke(s.root, m["id"], at_ms=s.now_ms())
    for _ in range(3):
        s.tn.cycle()
    ended = pages.rec_ended(s.root, s.tn.sc.approval, s.now_ms(), set())
    assert [f for f in ended if f["plan_id"] == m["id"]] == []


def test_the_notifier_never_proposes_nor_lists_a_manual_trade(tmp_path, sdk_types):
    from tests.test_momentum_notify import CHAT, JETON
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10", stop="9.5", target="12")
    s.confirm(m)
    sc = s.tn.sc
    before = len(sc.double.envoyes)
    out = rt.Notifier(root=sc.root, approval_dir=sc.approval, transport=sc.double, jeton=JETON, chat=CHAT,
                      now_ms=s.now_ms(), testnet_info=s.tn.book.http).run()
    assert (out["lists"], out["proposed"], out["refreshed"], out["errors"]) == ([], [], [], [])
    assert len(sc.double.envoyes) == before
    assert [e for e in recs.events_of(sc.root, m["id"]) if e.get("kind") == "not proposed"] == []
