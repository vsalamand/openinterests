"""THE VOLATILITY IS READ AT THE QUOTATION AND FROZEN WITH IT (capital contract R6 §2.2: « La volatilité est lue à la
cotation et gelée avec elle »; framing 61 §5.1, S5). The asset's daily volatility the quote Confirm accepts was sized
with — a number, or unreadable (None) — is recorded with that quote and reused unchanged at the send and at every check
of the order resting: the Daily candle changing at 00:00 UTC (a new ATR, or the day's candle not kept yet) never
resizes, refuses nor cancels an order the daily move bounds. An order confirmed before the rule, its quote without a
frozen volatility, keeps the behaviour it was confirmed under (a rule deployed never judges an earlier order).

The scene: the manual trade on the Testnet double (`tests/manual_scene.Manual`), its Profile's tolerated drawdown at
10 % so that the targeted daily move ($10,000 × 10 % ÷ 2.5 ÷ √365 = $20.94) binds the size below the max loss's."""
from __future__ import annotations

import json
from decimal import ROUND_DOWN, Decimal as D

import pytest

from openinterests.research.momentum_breakout import profile
from openinterests.orders import quotes
from tests.manual_scene import Manual
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

NO_LONGER = "the profile no longer gives the sealed size"


@pytest.fixture
def vol(monkeypatch):
    """The asset's daily volatility as `profile._volatility` reads it now — the test changes it as the Daily candle
    would at 00:00 UTC."""
    box = {"v": D("0.04")}
    monkeypatch.setattr(profile, "_volatility", lambda root, coin, now_ms: box["v"])
    return box


def daily(v, px) -> D:
    """The size the targeted daily move gives at `px` for a daily volatility `v`, AVAX's two decimals, rounded down."""
    return (profile.daily_target(D("10000"), D("10")) / (D(str(px)) * v)).quantize(D("0.01"), rounding=ROUND_DOWN)


def _scene(tmp_path) -> Manual:
    from tests.profile_scene import set_profile
    s = Manual(tmp_path, mark="10.5")
    set_profile(s.root, "10000", risk=("usd", "50"), drawdown="10")
    return s


def _confirmed(tmp_path):
    s = _scene(tmp_path)
    m = s.create(kind="limit", price="10", stop="9.5", target="12")
    line, q = s.confirm(m)
    return s, line, q


def _resting(tmp_path):
    s, line, q = _confirmed(tmp_path)
    s.tn.cycle(dt=2)
    #: BOUND BY THE DAILY MOVE: 20.94 / (10 × 4 %) = 52.34, under the max loss's 50 / 0.5 = 100
    assert D(q["qty"]) == daily(D("0.04"), "10") == D("52.34")
    assert _held_on_book(s, line) == D("52.34")
    return s, line, q


def _held_on_book(s, line) -> "D | None":
    got = [o for o in s.tn.book.resting.values() if o["cloid"] == line["cloid"]]
    return D(str(got[0]["sz"])) if got else None


def _cancels(s):
    return [l["why"] for l in s.log("entry_cancel")]


def _unfrozen(s) -> None:
    """A QUOTE RECORDED BEFORE THE RULE: its lines carry no volatility."""
    p = s.tn.sc.approval / quotes.FILE
    lines = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    p.write_text("".join(json.dumps({k: v for k, v in l.items() if k != "vol_1d"}, sort_keys=True) + "\n"
                         for l in lines))


# (a) The order resting survives the Daily candle changing.

def test_a_resting_order_bound_by_the_daily_move_survives_the_volatility_changing_after_confirm(tmp_path, sdk_types,
                                                                                               vol):
    s, line, q = _resting(tmp_path)
    #: THE NEXT DAY'S CANDLE: another ATR — the live size would be 41.87
    vol["v"] = D("0.05")
    for _ in range(4):
        s.tn.cycle()
    assert _cancels(s) == []
    assert _held_on_book(s, line) == D(q["qty"]) == D("52.34")
    #: THE DAY'S CANDLE NOT KEPT YET: no volatility readable — the live size would be the max loss's 100
    vol["v"] = None
    for _ in range(4):
        s.tn.cycle()
    assert _cancels(s) == []
    assert _held_on_book(s, line) == D("52.34")
    assert not [c for c in s.tn.book.calls if c["verb"] == "cancel" and c.get("cloid") == line["cloid"]]


# (b) The send uses the frozen value.

@pytest.mark.parametrize("later", [D("0.05"), None])
def test_the_send_uses_the_volatility_frozen_with_the_quote(tmp_path, sdk_types, vol, later):
    s, line, q = _confirmed(tmp_path)
    vol["v"] = later                                    # changed between Confirm and the send
    s.tn.cycle(dt=2)
    assert s.log("no_trade") == []
    [sent] = s.log("sent")
    assert D(sent["quantity"]) == D(q["qty"]) == D("52.34")
    assert _held_on_book(s, line) == D("52.34")


# (c) The quotation records the volatility, None included.

@pytest.mark.parametrize("at_quote, said", [(D("0.04"), "0.04"), (None, None)])
def test_the_quote_records_the_volatility_it_was_sized_with_none_included(tmp_path, sdk_types, vol, at_quote, said):
    vol["v"] = at_quote
    s, line, q = _confirmed(tmp_path)
    shown = quotes.last(s.tn.sc.approval, line["intention_id"], quotes.SHOWN)
    assert "vol_1d" in shown and shown["vol_1d"] == said
    assert "vol_1d" in q and q["vol_1d"] == said
    #: unreadable: the daily move does not bound it — the max loss's 100, never a guessed volatility
    assert D(q["qty"]) == (D("52.34") if said else D("100"))


# (d) Control: an order confirmed before the rule keeps today's behaviour.

def test_an_order_resting_whose_quote_froze_no_volatility_is_still_cancelled_as_before(tmp_path, sdk_types, vol):
    s, line, q = _resting(tmp_path)
    _unfrozen(s)
    vol["v"] = D("0.05")
    for _ in range(4):
        s.tn.cycle()
    assert len(_cancels(s)) == 1 and _cancels(s)[0] == f"{NO_LONGER} 52.34"


def test_a_send_whose_quote_froze_no_volatility_still_asks_to_confirm_again(tmp_path, sdk_types, vol):
    s, line, q = _confirmed(tmp_path)
    _unfrozen(s)
    vol["v"] = D("0.05")
    s.tn.cycle(dt=2)
    assert s.log("sent") == []
    [no] = s.log("no_trade")
    assert no["why"] == "the size at the limit is now 41.87, not 52.34 — confirm again"


# (e) An order modified on the book: the volatility its new size was read with is frozen with the change.

def test_a_modified_order_keeps_the_volatility_its_change_was_sized_with(tmp_path, sdk_types, vol):
    from tests.profile_scene import set_profile
    from tests.test_asset_page import _confirmed as placed, scene
    from tests.test_trader_modify import _ask, _book, _log
    s = scene(tmp_path)
    set_profile(s.root, "10000", risk=("usd", "50"), drawdown="10")
    vol["v"] = D("0.02")
    plan_id = placed(s)
    #: entry 10.2, stop 10: 20.94 / (10.2 × 2 %) = 102.63, under the max loss's 50 / 0.2 = 250
    assert [sz for trig, _px, sz, _c in _book(s) if not trig] == [daily(D("0.02"), "10.2")] == [D("102.63")]
    vol["v"] = D("0.025")
    moved = daily(D("0.025"), "10.2")                   # 82.10, under the max loss's 50 / 0.3 = 166.66
    _ask(s, plan_id, stop="9.9", quantity=str(moved))
    s.tn.cycle()
    [m] = _log(s, "entry_modified")
    assert D(m["quantity"]) == moved and m["vol_1d"] == "0.025"
    vol["v"] = D("0.03")                                # the next Daily candle: the live size would be 68.42
    for _ in range(4):
        s.tn.cycle()
    assert not _log(s, "entry_cancel")
    assert [sz for trig, _px, sz, _c in _book(s)] == [moved, moved]


# (f) Codex adversarial review: Confirm checks the shown quote on ITS volatility, never on one read since.

@pytest.mark.parametrize("later", [D("0.05"), None], ids=["changed", "unreadable"])
def test_confirm_keeps_the_shown_quote_when_the_volatility_changed_since(tmp_path, sdk_types, vol, later):
    from openinterests.research.machine.l4.approval_click import DECISION_APPROUVEE
    from openinterests.research import recommendations_telegram as rt
    from tests.test_momentum_testnet_trader import ACCOUNT
    s = _scene(tmp_path)
    m = s.create(kind="limit", price="10", stop="9.5", target="12")
    sc = s.tn.sc
    line = rt.propose_manual(sc.root, sc.approval, m, account=ACCOUNT, sz_decimals=2, now_ms=s.now_ms())
    shown = sc.service.coter(line, "show")
    assert shown["ok"] and D(shown["quote"]["qty"]) == D("52.34")
    vol["v"] = later                                       # the Daily candle changed between Approve and Confirm
    sc.service._decideur.enregistrer({"verdict": DECISION_APPROUVEE, "proposition": line})
    got = sc.service.coter(line, "confirm")
    assert got["ok"], got
    assert D(got["quote"]["qty"]) == D("52.34") and got["quote"]["vol_1d"] == "0.04"


def test_confirm_of_a_shown_quote_without_frozen_volatility_still_reads_it_now(tmp_path, sdk_types, vol):
    """Control: a quote shown before the rule keeps today's behaviour — the volatility read now decides."""
    from openinterests.research.machine.l4.approval_click import DECISION_APPROUVEE
    from openinterests.research import recommendations_telegram as rt
    from tests.test_momentum_testnet_trader import ACCOUNT
    s = _scene(tmp_path)
    m = s.create(kind="limit", price="10", stop="9.5", target="12")
    sc = s.tn.sc
    line = rt.propose_manual(sc.root, sc.approval, m, account=ACCOUNT, sz_decimals=2, now_ms=s.now_ms())
    assert sc.service.coter(line, "show")["ok"]
    _unfrozen(s)
    vol["v"] = D("0.05")
    sc.service._decideur.enregistrer({"verdict": DECISION_APPROUVEE, "proposition": line})
    got = sc.service.coter(line, "confirm")
    assert not got["ok"] or D(got["quote"]["qty"]) != D("52.34")
