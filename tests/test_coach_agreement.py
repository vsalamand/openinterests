"""THE REVIEW'S AGREEMENT WITH SPOTTING AND THE DIGEST'S « Spotting: » LINE (epic-pre-order-review, PRD 4.5 « The
spotting link », PO-REQ-98, PO-REQ-99, PO-REQ-102, PO-REQ-103; technical design 2.4.0, AD-89, AD-90: AT-28 to AT-31)."""
from __future__ import annotations

import ast
import datetime as dt
import json
from pathlib import Path

from openinterests.coach import agreement as ag
from openinterests.coach import night, week
from openinterests.preorder import catalogue as cm
from openinterests.spotting import detect as sd
from openinterests.spotting import store
from openinterests.spotting import typical as tp

CAT = cm.load()
H = 3_600_000


def _ms(*args) -> int:
    return int(dt.datetime(*args, tzinfo=dt.timezone.utc).timestamp() * 1000)


#: THE WEEK OF 7 TO 13 DECEMBER 2026, its digest Monday 14 Dec
START, END = _ms(2026, 12, 7), _ms(2026, 12, 14)


def ev(coin, kind, close_ms, move=sd.UP) -> dict:
    return {"id": sd.event_id(coin, kind, ["PDL"], close_ms), "coin": coin, "kind": kind, "close_ms": close_ms,
            "levels": [{"name": "PDL", "price": "100"}], "close": "105",
            "extreme": None if kind == sd.FUNDING_FLIP else "98", "move": None if kind == sd.FUNDING_FLIP else move}


def tl(e, side, *, shown=(), fired=(), skipped=None) -> dict:
    """A typical order's line as S4.1 writes it, its facts and rows reduced to what the agreement reads."""
    rows = [{"id": f, "left": "x", "right": "y", "colour": "amber"} for f in shown]
    return {"v": 1, "t_ms": e["close_ms"] + 300_000, "event_id": e["id"], "coin": e["coin"], "kind": e["kind"],
            "close_ms": e["close_ms"], "side": side, "skipped": skipped, "catalogue": CAT.version,
            "facts": [] if skipped else [{"id": f, "fired": True} for f in {*fired, *shown}],
            "shown": rows or ([] if skipped else [{"id": cm.NOTHING, "colour": "white"}]),
            "dropped": [], "flagged": bool(rows)}


def week_of_five():
    """AT-29's week: two level events reviewed, one flagged by D1; a flip whose Long D1 flags, its Short not; a flip
    whose Short has no stop level and whose Long G4 flags; a level event with no line (a run stopped)."""
    a = ev("ETH", sd.RECLAIM, START + 10 * H)
    b = ev("SOL", sd.BREAK_HOLD, START + 20 * H, move=sd.DOWN)
    c = ev("BTC", sd.FUNDING_FLIP, START + 30 * H)
    d = ev("ZEC", sd.FUNDING_FLIP, START + 40 * H)
    e = ev("AAVE", sd.RECLAIM, START + 50 * H)
    lines = [tl(a, "long", fired=("T5",)), tl(b, "short", shown=("D1",)),
             tl(c, "long", shown=("D1",)), tl(c, "short", fired=("D1",)),
             tl(d, "long", shown=("G4",)), tl(d, "short", skipped=tp.NO_STOP_LEVEL)]
    return [a, b, c, d, e], lines


# -- AT-29: the line ----------------------------------------------------------------------------------------------------

def test_at29_the_line_counts_alerts_a_flip_flagged_on_one_side_included():
    events, lines = week_of_five()
    doc = ag.shares(events, lines, START, END, CAT)
    assert (doc["events"], doc["would_show"], doc["not_reviewed"]) == (5, 3, 1)
    assert doc["top"] == {"id": "D1", "title": "Shorts piling in", "events": 2}
    assert ag.line(doc) == "Spotting: 5 alerts, 3 would have shown a row, 2 of them Shorts piling in, 1 not reviewed"
    assert doc["line"] == ag.line(doc)


def test_at29_one_alert_none_flagged_says_no_of_them_and_a_map_not_built_is_not_reviewed_never_flagged():
    e = ev("ETH", sd.RECLAIM, START + H)
    assert ag.line(ag.shares([e], [tl(e, "long")], START, END, CAT)) == "Spotting: 1 alert, 0 would have shown a row"
    broken = tl(e, "long", skipped=f"{tp.MAP_NOT_BUILT}: OSError: no candles")
    doc = ag.shares([e], [broken], START, END, CAT)
    assert (doc["would_show"], doc["not_reviewed"], doc["reviewed"]) == (0, 1, 0)
    assert ag.line(doc) == "Spotting: 1 alert, 0 would have shown a row, 1 not reviewed"


def test_a_fact_unread_never_counts_as_nothing_to_show_nor_in_its_own_shares():
    """ADVERSARIAL REVIEW OF #1801: a series past the review's bound leaves its facts unread. A review that showed nothing
    with a fact unread is not reviewed (nothing says that fact would not have shown a row); one that showed a row is
    reviewed; each fact's shares only over the reviews that read it."""
    def unread(x, fid="T5"):
        x["facts"].append({"id": fid, "fired": False, "unread": ["Profile"]})
        return x
    a = ev("ETH", sd.RECLAIM, START + H)
    b = ev("SOL", sd.RECLAIM, START + 2 * H)
    c = ev("BTC", sd.RECLAIM, START + 3 * H)
    lines = [unread(tl(a, "long")), unread(tl(b, "long", shown=("D1",))), tl(c, "long", fired=("T5",))]
    doc = ag.shares([a, b, c], lines, START, END, CAT)
    assert (doc["events"], doc["reviewed"], doc["would_show"], doc["not_reviewed"]) == (3, 2, 1, 1)
    k = doc["kinds"][sd.RECLAIM]
    assert (k["reviewed"], k["not_reviewed"], k["would_show"]) == (2, 1, 1)
    #: T5 READ ONCE (c, fired), UNREAD IN b: 1 of 1; D1 SHOWN IN b, read in both: 1 of 2
    assert k["facts"]["T5"]["fired_share"] == 1.0 and k["facts"]["D1"]["shown_share"] == 0.5
    assert doc["line"] == "Spotting: 3 alerts, 1 would have shown a row, 1 of them Shorts piling in, 1 not reviewed"


def test_the_window_is_the_events_close_from_its_start_to_before_its_end():
    inside, before, after = ev("ETH", sd.RECLAIM, START), ev("ETH", sd.RECLAIM, START - H), ev("ETH", sd.RECLAIM, END)
    assert ag.shares([inside, before, after], [], START, END, CAT)["events"] == 1


# -- AT-30: per kind and fact -------------------------------------------------------------------------------------------

def test_at30_the_flip_s_sides_apart_per_fact_fired_and_shown_over_the_reviewed_orders():
    events, lines = week_of_five()
    k = ag.shares(events, lines, START, END, CAT)["kinds"]
    assert {name: (x["orders"], x["no_order"], x["reviewed"], x["not_reviewed"], x["would_show"])
            for name, x in k.items()} == {
        "reclaim": (2, 0, 1, 1, 0), "break_hold": (1, 0, 1, 0, 1),
        "flip, long": (2, 0, 2, 0, 2), "flip, short": (1, 1, 1, 0, 0)}
    assert k["flip, long"]["facts"] == {
        "D1": {"fired": 1, "shown": 1, "fired_share": 0.5, "shown_share": 0.5},
        "G4": {"fired": 1, "shown": 1, "fired_share": 0.5, "shown_share": 0.5}}
    #: FIRED, NOT SHOWN: the flip's Short
    assert k["flip, short"]["facts"]["D1"] == {"fired": 1, "shown": 0, "fired_share": 1.0, "shown_share": 0.0}


def test_at30_each_flagged_typical_order_is_listed_with_its_event_and_facts():
    events, lines = week_of_five()
    got = ag.shares(events, lines, START, END, CAT)["disagreements"]
    assert [(x["coin"], x["kind"], x["side"], x["shown"]) for x in got] == [
        ("SOL", "break_hold", "short", ["D1"]), ("BTC", "funding_flip", "long", ["D1"]),
        ("ZEC", "funding_flip", "long", ["G4"])]
    assert got[0]["event_id"] == events[1]["id"] and got[0]["close_ms"] == events[1]["close_ms"]


# -- AT-28: apart from his trades ---------------------------------------------------------------------------------------

def test_at28_only_the_agreement_and_the_night_read_the_typical_orders_in_coach():
    coach = Path(night.__file__).parent
    readers = set()
    for path in sorted(coach.glob("*.py")):
        tree = ast.parse(path.read_text())
        names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        names |= {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        text = path.read_text()
        if names & {"typical_in", "typical_path", "write_typical"} or "typical-" in text:
            readers.add(path.name)
    assert readers == {"night.py"}
    #: THE AGREEMENT READS THE LINES IT IS GIVEN, NEVER A FILE
    assert "open(" not in Path(ag.__file__).read_text()


def test_at28_no_r_no_net_no_price_in_the_agreement():
    events, lines = week_of_five()
    text = json.dumps(ag.shares(events, lines, START, END, CAT))
    for word in ('"r"', '"net', '"usd', '"one_r"', '"outcome"', '"entry"', '"exit"', '"price"', '"won"'):
        assert word not in text, word


# -- AT-31: the week's file, read by the digest ---------------------------------------------------------------------

def test_at31_the_night_s_week_file_holds_spotting_and_its_line_last(tmp_path):
    events, lines = week_of_five()
    store.write_events(tmp_path, events)
    store.write_typical(tmp_path, lines)
    a = "0x" + "a" * 40
    accounts = {a: {"lines": [], "entries": [], "rows": []}}
    person = tmp_path / "testnet" / "coach" / a
    night.files(person, accounts, now_ms=_ms(2026, 12, 14, 0, 20), spotting_root=tmp_path)
    doc = json.loads((person / "week-2026-W50.json").read_text())
    assert doc["spotting"]["events"] == 5 and doc["lines"][-1] == doc["spotting"]["line"]
    assert doc["lines"][-1] == "Spotting: 5 alerts, 3 would have shown a row, 2 of them Shorts piling in, 1 not reviewed"
    #: THE MONTH'S FILE HOLDS NONE; WITHOUT SPOTTING'S ROOT, THE WEEK NONE
    month = json.loads(next(person.glob("month-*.json")).read_text())
    assert "spotting" not in month and not any(x.startswith("Spotting:") for x in month["lines"])
    night.files(person, accounts, now_ms=_ms(2026, 12, 14, 0, 20))
    assert "spotting" not in json.loads((person / "week-2026-W50.json").read_text())


def test_at31_a_week_without_an_alert_says_no_spotting_line():
    doc = {"start_ms": START, "end_ms": END, "accounts": {}, "spotting": ag.shares([], [], START, END, CAT)}
    assert week.week_lines(doc) == []


def test_at31_the_digest_prints_the_spotting_line_as_written(tmp_path):
    from tests.test_daily_digest import KIT, WEEK_LINES, Coach, D
    said = WEEK_LINES + ["Spotting: 5 alerts, 3 would have shown a row, 2 of them Shorts piling in, 1 not reviewed"]
    machine = Coach({"week-2026-W50": {"name": "2026-W50", "lines": said}})
    week_text, _ = D.review_lines(dt.date(2026, 12, 14), run=machine, cache=tmp_path / "r.json", config=KIT)
    assert week_text.splitlines()[-1] == said[-1]
