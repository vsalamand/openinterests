"""THE PREPARED ENTRY'S SCENE (Mainnet readiness plan, M3, lot P4): the three journeys Vincent validated on their real
screens (UX-P, 2026-10-21, f746af9a) — A, a limit resting from Confirm (COINB); B, sent at once after its trigger
(COINA); C, a limit placed after its trigger (COINC) — on the path scene and the strict Testnet double. `journeys`
plays them through the desk, as the page's buttons do, and returns every Telegram text they make."""
from __future__ import annotations

import json
from decimal import Decimal as D

H = 3_600_000
H4 = 4 * H


def _target(order) -> dict:
    """The wait's Target as the engine writes it — B's from its cap 3.535 on the 3.50 level's grid, C's from its
    limit (`composer.at_limit`) — never a figure written by hand."""
    from openinterests.research.momentum_breakout import plans
    from openinterests.research.strategies import composer
    two = {"price": "0", "kind": "2 R"}
    if order is not None:
        return composer.at_limit("long", order["price"], "3.18", two, 0)
    return dict(two, price=str(composer.r_target(True, D("3.535"), D("3.18"), "2", plans.price_step(D("3.50"), 0))))


def wait_of(r, coin, cfg, *, now_ms, order=None):
    from openinterests.research import recommendations as recs
    r = {k: v for k, v in r.items() if k != "order"}                     # a wait's order is its own: B none, C its limit
    w = dict(r, id=f"{r['strategy']['id']}--{coin}-{cfg}-w", instrument=coin, status="waiting",
             entry=dict(r["entry"], reference_price="3.50", worst_entry="3.535"),
             #: THE ENGINE'S OWN TARGET (option b, Vincent 2026-10-30): B 2 R from its cap, C 2 R from its limit
             target=_target(order),
             events=[{"at": r["issued_at"], "kind": "waiting"}],
             configuration={"id": cfg, "kind": "structure", "timeframe": "Daily", "invalidation": [],
                            "confirmed_ms": now_ms - 2 * 86_400_000,
                            "structure": {"origin": "3.10", "origin_at": now_ms - 9 * 86_400_000, "entry": "3.50",
                                          "entry_at": now_ms - 5 * 86_400_000, "low": "3.18",
                                          "low_at": now_ms - 2 * 86_400_000}},
             trigger={"timeframe": "1h", "signal_close_ms": now_ms - 2 * 86_400_000, "abc_timeframe": "Daily",
                      "abc": [{"name": "A", "price": "3.10", "t_ms": now_ms - 9 * 86_400_000},
                              {"name": "B", "price": "3.50", "t_ms": now_ms - 5 * 86_400_000},
                              {"name": "C", "price": "3.18", "t_ms": now_ms - 2 * 86_400_000}]},
             waiting={"level": "3.50", "element": "m.breakout_high", "at_ms": now_ms, "words": "1H close > 6-candle high",
                      "timeframe": "1h", "invalid": "Daily close < C"},
             **({"order": order} if order else {}))
    return w


def scene(tmp_path):
    from openinterests.research import recommendations as recs
    from openinterests.research.momentum_breakout import chart
    from tests.test_parcours_common import Path_, _capture
    s = Path_(tmp_path)
    sc, book = s.tn.sc, s.tn.book
    book.szd["COINC"], book.marks["COINC"] = 0, D("3.45")
    if hasattr(book, "max_leverage"):
        book.max_leverage.setdefault("COINC", book.max_leverage.get("COINB", 10))
    s.tn.main.mids["COINC"] = "3.45"
    _capture(sc.root, sc.t * 1000 - 30_000, COINA="3.45", COINB="3.45", COINC="3.45")
    close = (sc.t * 1000 // H4) * H4
    bars = [{"t": close - (60 - i) * H4, "o": "3.3", "h": "3.5", "l": "3.2", "c": str(D("3.3") + D(i) / 400)}
            for i in range(60)]
    chart.save_candles(sc.root, {"COINA": bars, "COINB": bars, "COINC": bars}, close_ms=close)
    (sc.root / recs.DIR / f"{s.recs['momentum']['id']}.json").unlink()
    #: A VERSION ON ITS UNITS' CLOSES, as every version that waits for a trigger: Daily A-B-C, entry on the 1H
    from tests.test_strategies_arming import b_doc
    d = b_doc()
    st = s.recs["other"]["strategy"]
    d.update(id=st["id"], name=st["name"], version=st["version"])
    (sc.root / "strategies" / st["id"] / f"v{st['version']}.json").write_text(json.dumps(d))
    a = dict(s.recs["other"], order={"kind": "limit", "price": "3.40"})
    s.write(a)
    s.recs = {"other": a}
    now = sc.t * 1000
    b = wait_of(a, "COINA", "cfgB", now_ms=now)
    c = wait_of(a, "COINC", "cfgC", now_ms=now, order={"kind": "limit", "price": "3.50", "rests_ms": 48 * H})
    recs.write_waiting(sc.root, b)
    recs.write_waiting(sc.root, c)
    rows = [{"coin": x, "strategy": a["strategy"]["name"], "strategy_id": a["strategy"]["id"], "pair": "Daily → 1H",
             "waits": "1H close > 6-candle high", "invalidation": "Daily close < C",
             "until_ms": now + 9 * 86_400_000, "unit": "Daily", "step_ms": 86_400_000} for x in ("COINA", "COINC")]
    (sc.root / recs.DIR / "watching.json").write_text(json.dumps({"rows": rows}))
    return s, a, b, c


def _telegram_at_approve(s) -> tuple:
    """The card first sent (the responder's initial screen) and the confirmation it became."""
    from openinterests.research.machine.l4 import registry
    r = s.tn.sc.service.repondeur
    lines = [l for l in registry.read(s.tn.sc.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]
    [confirm] = [m["text"] for m in s.tn.sc.double.envoyes.values() if "Confirm #" in m["text"]]
    return r._ecran_initial(lines[-1]), confirm


def _decide(s, d, rec_id, out, name):
    assert d.press(rec_id, "approve")["ok"]
    out[f"prepared-card-{name}"], out[f"prepared-confirm-{name}"] = _telegram_at_approve(s)
    got = d.press(rec_id, "confirm", quote_at=d.state(rec_id)["quote"]["id"])
    assert got["ok"], got


def journeys(tmp_path) -> dict:
    """Every Telegram text of the three journeys, by state."""
    from openinterests.research import recommendations as recs
    s, a, b, c = scene(tmp_path / "abc")
    sc, out = s.tn.sc, {}
    s.propose()
    d = s.desk()
    out["prepared-list-limit"] = next(m["text"] for m in sc.double.envoyes.values() if "Markets ›" in m["text"])
    assert d.press(a["id"], "entry_use", value="3.35")["ok"]
    _decide(s, d, a["id"], out, "a")
    for _ in range(2):
        s.tn.cycle()
    _decide(s, d, b["id"], out, "b")
    out["prepared-decided-b"] = next(m["text"] for m in sc.double.envoyes.values() if "COINA · prepared" in m["text"])
    _decide(s, d, c["id"], out, "c")
    out["prepared-decided-c"] = next(m["text"] for m in sc.double.envoyes.values() if "COINC · prepared" in m["text"])
    sc.t += 120
    s.tn.book.marks["COINC"] = D("3.58")
    s.tn.main.mids["COINC"] = "3.58"
    for w in (b, c):
        [x] = [y for y in recs.waiting(sc.root) if y["id"] == w["id"]]
        x["events"].append({"at": "t", "kind": "triggered", "close_ms": sc.t * 1000 - 60_000})
        recs.write_waiting(sc.root, x)
    for _ in range(3):
        s.tn.cycle()
    s.tn.book.fill_part(s.proposal(a["id"])["cloid"], 100)
    s.tn.cycle()
    assert d.press(c["id"], "cancel")["ok"]
    for _ in range(3):
        s.tn.cycle()
    out["prepared-cycle-partly-filled"] = next(m for m in s.tn.sent if "COINB · Partly filled" in m)
    out["prepared-cycle-position-open"] = next(m for m in s.tn.sent if "COINA · Position open" in m)
    out["prepared-cycle-cancelled"] = next(m for m in s.tn.sent if "COINC · Cancelled" in m)
    #: A WAIT ON B (M3, revision 4): its trigger read by its threshold, its card and its confirmation at Approve
    s, a, b, c = scene(tmp_path / "level")
    w = dict(b, waiting=dict(b["waiting"], words="1H close > B", level="3.50", sealed=True, kind="b", name="B",
                             index=1, origin_ms=s.tn.sc.t * 1000 - 5 * 86_400_000))
    recs.write_waiting(s.tn.sc.root, w)
    s.propose()
    d = s.desk()
    assert d.press(b["id"], "approve")["ok"]
    out["prepared-card-b-level"], out["prepared-confirm-b-level"] = _telegram_at_approve(s)
    #: B cancelled before its trigger: its card folded, nothing was placed
    s, a, b, c = scene(tmp_path / "cancel")
    s.propose()
    d = s.desk()
    assert d.press(b["id"], "approve")["ok"]
    assert d.press(b["id"], "confirm", quote_at=d.state(b["id"])["quote"]["id"])["ok"]
    assert d.press(b["id"], "cancel")["ok"]
    out["prepared-card-cancelled"] = next(m["text"] for m in s.tn.sc.double.envoyes.values() if "· cancelled" in m["text"])
    return out
