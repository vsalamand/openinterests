"""THE PACKAGED CATALOGUE (epic-pre-order-review, S1.3; technical design 2.0.0, AD-62, AD-68, AT-15): `v0001.json` holds
S1's rows of the validated `97-pre-order-review/CATALOGUE.md` and nothing else, each id's words, colour, horizons and
40-character limit equal to the table's; its slots give the table's words back with the table's figures; no word, mark
or colour says the trade is right (PO-REQ-49, 50, 69).

The table lives in the private reviews clone: compared there when the clone is present (this Mac), the rest everywhere."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from openinterests.preorder import catalogue as cm
from scripts import catalogue_build as cb

TABLE = cb.REVIEWS / cb.SOURCE
CAT = cm.load()


@pytest.mark.parametrize("version", sorted(cb.VERSIONS))
def test_ad68_each_packaged_version_is_the_table_s_rows_of_its_slices_when_the_clone_is_here(version):
    """Each version against the table AT ITS OWN COMMIT (`cb.SOURCES`): a later table's words never rewrite a version
    a record names (PRD 4.5 moved G1's and T2's words after v0002 was packaged)."""
    text = cb.source_text(version)
    if text is None:
        pytest.skip(f"the reviews clone or {cb.SOURCES[version]} is absent here: compared on the Mac that holds it")
    built = cb.build(text, version=version)
    kept = json.loads((Path(cm.HERE) / f"{version}.json").read_text(encoding="utf-8"))
    assert kept["source"]["commit"] == cb.SOURCES[version]
    assert {k: v for k, v in kept.items() if k != "source"} == {k: v for k, v in built.items() if k != "source"}
    rows = {(r["id"], r["horizon"]): r for r in cb.table(text)}
    for r in kept["rows"]:
        for h in r["horizons"]:
            src = rows.get((r["id"], h)) or rows[(r["id"], "both")]
            #: A ROW THE VERSION KEEPS RECORDED ONLY (v0004's G7 and T3, AD-99; v0005's, AD-121) is « trace », the
            #: table's colour else
            traced = {"v0004": cb.TRACE_V0004, "v0005": cb.TRACE_V0005, "v0006": cb.TRACE_V0006,
                      "v0007": cb.TRACE_V0007}.get(version, ())
            want = "trace" if r["id"] in traced else src["colour"]
            assert r["colour"] == want and r["family"] == src["family"]
            #: v0006'S WORDS VALIDATED AFTER THE TABLE (round 29: G14, C1, the tick), the builder's own record of them
            src = dict(src, **(cb.WORDS_V0006.get((r["id"], src["horizon"]), {}) if version >= "v0006" else {}))
            for side in ("long", "short"):
                assert r["text"][side]["left"] == src[f"{side}_left"]
                assert r["text"][side]["right"] in src[f"{side}_right"]


def test_a_single_pivot_is_named_by_its_3_day_extreme_never_a_swing_low():
    """The table's « Pools and obstacles » (2026-12-18): « 3-day low », « 3-day high », never « Swing low »."""
    assert (CAT.level_name("pivot_low"), CAT.level_name("pivot_high")) == ("3-day low", "3-day high")
    assert "Swing low" not in json.dumps(CAT.doc) and "Swing high" not in json.dumps(CAT.doc)
    if TABLE.is_file():
        text = TABLE.read_text(encoding="utf-8")
        assert "« 3-day low » or « 3-day high »" in text


def test_ad62_v0001_holds_s1_s_facts_and_the_status_rows_only():
    v1 = cm.load("v0001")
    assert v1.version == "v0001" and v1.ids == tuple(i for i in v1.ids if i in cb.S1 + cb.STATUS)
    assert set(v1.ids) == set(cb.S1 + cb.STATUS)
    assert v1.families == cb.FAMILIES


def test_ad62_v0002_is_served_s1_s_rows_unchanged_and_s2_s_added_d11_left_to_s5():
    """Design 2.1.0 §9: S2 adds its facts without touching a word, colour or place of S1's; D11 moves to S5 (Markets
    keeps no per-candle taker volume)."""
    v1, v2 = cm.load("v0001"), cm.load("v0002")
    assert set(v2.ids) == set(cb.S1 + cb.S2 + cb.STATUS) and "D11" not in v2.ids
    first = {(r["id"], tuple(r["horizons"])): r for r in v1.rows}
    assert [r for r in v2.rows if (r["id"], tuple(r["horizons"])) in first] == list(v1.rows)
    assert (v2.combined, v2.repeats, v2.levels, v2.families) == (v1.combined, v1.repeats, v1.levels, v1.families)


def test_v0003_is_served_prd_4_5_s_words_for_g1_and_t2_and_profile_added():
    """S3 (design 2.3.0, AD-80, AD-82; PRD 4.5): G1 « Target too close » with its market proof and its R proof; T2's
    proof the price alone, its swing title the average's days; PROFILE in the Profile family; every other row of
    v0002 unchanged."""
    v2, v3 = cm.load("v0002"), cm.load("v0003")
    #: SERVED UNTIL v0004 (S5.5, `tests/test_preorder_v0004.py`), then v0005 (S6 and S7, `tests/test_preorder_v0005.py`),
    #: then v0006 (S8, below), then v0007 (S9, `tests/test_preorder_v0007.py`)
    assert CAT.version == cm.PACKAGED == cb.VERSION == "v0007"
    assert set(v3.ids) == set(cb.S1 + cb.S2 + cb.S3 + cb.STATUS)
    g1 = v3.row("G1", "swing")
    assert v3.words(g1, "long", {"x": "0.6"}, right_kind="market") == ("Target too close", "0.6× a day's move")
    assert v3.words(g1, "long", {"x": "0.6", "r": "−4.5", "n": "8"}, right_kind="r") == (
        "Target too close", "−4.5R on 8 trades")
    t2 = v3.row("T2", "swing")
    assert v3.words(t2, "long", {"price": "$678.50", "days": "200"}, left_kind="average") == (
        "200-day average before target", "$678.50")
    assert v3.words(t2, "short", {"price": "$650.80"}, left_kind="level") == ("Low before target", "$650.80")
    p = v3.row("PROFILE", "swing")
    assert p["family"] == "Profile" and p["colour"] == "amber"
    assert v3.words(p, "long", {"name": "Opening 13–21 UTC", "usd": "−$259.38", "n": "70"}, right_kind="usd") == (
        "Opening 13–21 UTC", "−$259.38 on 70 trades")
    assert v3.words(p, "long", {"name": "Opening 13–21 UTC", "r": "−35.5", "n": "70"}, right_kind="r") == (
        "Opening 13–21 UTC", "−35.5R on 70 trades")
    #: A RECORD OF v0002 READ AGAIN: its words its own (« Too short for you »), a proof kind it lacks its row's own
    assert v2.words(v2.row("G1", "swing"), "long", {"x": "0.6", "r": "−4.5", "n": "8"}, right_kind="r") == (
        "Too short for you", "0.6× a day's move")
    moved = {"G1", "T2"}
    old = {(r["id"], tuple(r["horizons"])): r for r in v2.rows if r["id"] not in moved}
    assert [r for r in v3.rows if (r["id"], tuple(r["horizons"])) in old] == list(old.values())


def test_at66_v0006_is_v0005_s_rows_but_g13_shown_g14_and_c1_in_momentum_after_trend_c1_white():
    """Design 2.9.0, AD-123 (AT-66): built from the table at 6e77d7dc; v0005's rows byte for byte but G13's colour, the
    tick's words and their place numbers, shifted past the four Momentum rows the table inserts after Trend (the
    rank's order among them unchanged); `combined` G4 over D2 and G13; C1 white, shown since round 29 (Vincent's
    « ok », 2026-12-22), whose words G14, C1 and the tick take."""
    v5, v6 = cm.load("v0005"), cm.load("v0006")
    assert cb.SOURCES["v0006"] == "6e77d7dc2deb3f477ef13a5e9444542a9521bd47"
    rows5 = {(r["id"], tuple(r["horizons"])): r for r in v5.rows}
    rows6 = {(r["id"], tuple(r["horizons"])): r for r in v6.rows}
    for k, r in rows5.items():
        if k[0] == "G13":
            assert {x: v for x, v in rows6[k].items() if x not in ("colour", "trace_only", "order")} == {
                x: v for x, v in r.items() if x not in ("colour", "trace_only", "order")}
            assert (r["colour"], r["trace_only"], rows6[k]["colour"], rows6[k]["trace_only"]) == (
                "trace", True, "amber", False)
            continue
        if k[0] == "NOTHING":
            #: ROUND 29'S TICK: « ✓ Nothing against your long », « your short », in place of « ✓ Nothing flagged »
            assert (r["text"]["long"]["left"], rows6[k]["text"]["long"]["left"], rows6[k]["text"]["short"]["left"]) == (
                "✓ Nothing flagged", "✓ Nothing against your long", "✓ Nothing against your short")
            assert {x: v for x, v in rows6[k].items() if x not in ("left", "text", "order")} == {
                x: v for x, v in r.items() if x not in ("left", "text", "order")}
            continue
        assert json.dumps(dict(rows6[k], order=0), sort_keys=True) == json.dumps(dict(r, order=0), sort_keys=True), k
    assert sorted(rows5, key=lambda k: rows5[k]["order"]) == sorted(rows5, key=lambda k: rows6[k]["order"])
    new = {k for k in rows6} - set(rows5)
    assert new == {("G14", ("intraday",)), ("G14", ("swing",)), ("C1", ("intraday",)), ("C1", ("swing",))}
    assert {rows6[k]["family"] for k in new} == {"Momentum"}
    assert v6.families.index("Momentum") == v6.families.index("Trend") + 1
    assert v6.families.index("Momentum") < v6.families.index("Levels")
    assert [f for f in v6.families if f != "Momentum"] == list(v5.families)
    assert v6.combined == dict(v5.combined, G4=("D2", "G13"))
    assert cb.TRACE_V0006 == cb.TRACE_V0005
    assert {(k[0], rows6[k]["colour"], rows6[k]["trace_only"]) for k in new} == {("G14", "amber", False),
                                                                               ("C1", "white", False)}
    #: ROUND 29'S WORDS (reviews d15ab3ca): the side, RSI, « div » and the unit; the second pivot by its standard word
    words = {(k[0], k[1][0], s): (rows6[k]["text"][s]["left"], rows6[k]["text"][s]["right"])
             for k in new for s in ("long", "short")}
    assert words == {("G14", "intraday", "long"): ("Bearish RSI div 4h", "Higher high $655.76"),
                     ("G14", "intraday", "short"): ("Bullish RSI div 4h", "Lower low $612.62"),
                     ("G14", "swing", "long"): ("Bearish RSI div 1D", "Higher high $673.20"),
                     ("G14", "swing", "short"): ("Bullish RSI div 1D", "Lower low $650.80"),
                     ("C1", "intraday", "long"): ("Bullish RSI div 4h", "Lower low $612.62"),
                     ("C1", "intraday", "short"): ("Bearish RSI div 4h", "Higher high $655.76"),
                     ("C1", "swing", "long"): ("Bullish RSI div 1D", "Lower low $650.80"),
                     ("C1", "swing", "short"): ("Bearish RSI div 1D", "Higher high $673.20")}
    assert v6.doc["source"]["words"]["commit"] == "d15ab3cac9092776fb8db9512d304a6485227cc3"
    assert v6.status(cm.NOTHING, side="short") == ("✓ Nothing against your short", "")
    assert v5.status(cm.NOTHING, side="short") == ("✓ Nothing flagged", "")
    assert v6.doc["reads"] == v5.doc["reads"] and v6.doc["thresholds_packaged"] == v5.doc["thresholds_packaged"]


def test_po_req_92_no_answer_ever_colours_c1():
    """PRD 4.6, PO-REQ-92: C1, a reading row, is never proposed to his week's question nor moved by an answer."""
    assert not cm.answerable("C1@swing") and not cm.answerable("C1@intraday") and cm.answerable("G14@swing")
    doc = json.loads(json.dumps(cm.load("v0006").doc))
    decided = {"C1@swing": {"state": "shown"}, "C1@intraday": {"state": "shown"}}
    cm.split_decided(doc, decided)
    cm.apply_decided(doc, decided)
    assert {(r["colour"], r["trace_only"]) for r in doc["rows"] if r["id"] == "C1"} == {("white", False)}
    trace = {"C1@swing": {"state": "trace"}, "C1@intraday": {"state": "trace"}}
    cm.split_decided(doc, trace)
    cm.apply_decided(doc, trace)
    assert {(r["colour"], r["trace_only"]) for r in doc["rows"] if r["id"] == "C1"} == {("white", False)}


#: THE VALIDATED TABLE'S OWN ROWS PAST 40 CHARACTERS ON ITS EXAMPLE (counted 2026-12-18; T2's within 40 from v0003):
#: kept word for word (« Il faut faire toujours au plus simple », no word changed here), said to Mary for the table's
#: next round; any other row past 40 fails
OVER_40 = {("I3", "swing", "short"): 42, ("T5", "swing", "long"): 43, ("T5", "swing", "short"): 43,
           ("G5", "swing", "long"): 42, ("G5", "swing", "short"): 42,
           #: v0005 (design 2.8.0, AD-113, pass 2 finding 2): I6 swing's example « $650 to $671 this week », a limit said
           ("I6", "swing", "long"): 41, ("I6", "swing", "short"): 41}


@pytest.mark.parametrize("row", CAT.rows, ids=lambda r: f"{r['id']}-{'+'.join(r['horizons'])}")
def test_each_row_s_slots_give_the_table_s_words_back_within_40_characters(row):
    for side in ("long", "short"):
        left, right = CAT.words(row, side, row["example"][side])
        assert (left, right) == (row["text"][side]["left"], row["text"][side]["right"])
        known = OVER_40.get((row["id"], row["horizons"][0], side))
        assert len(left) + len(right) == known if known else len(left) + len(right) <= CAT.max_chars, (left, right)


#: THE WORDS THAT WOULD SAY THE TRADE IS RIGHT, OR TELL HIM WHAT TO DO (PO-REQ-49, PO-REQ-50; AT-15)
FORBIDDEN = ("right", "safe", "good", "clear", "recommended", "recommend", "buy", "sell", "should", "go", "ok",
             "confirmed", "valid", "great", "strong buy", "enter", "take")


def test_at15_no_word_says_the_trade_is_right_and_no_row_is_green():
    for r in CAT.rows:
        assert r["colour"] in ("red", "amber", "white", "trace")
        for side in ("long", "short"):
            words = f"{r['text'][side]['left']} {r['text'][side]['right']} {r['left'][side]} {r['right'][side]}"
            #: « right behind » SAYS A PLACE (G11's « Liquidation right behind stop »), never that the trade is right;
            #: « you buy », « you sell » SAY THE ORDER'S OWN SIDE against the flow (D8's « This hour, you buy », validated
            #: round 28), never tell him to buy; « sell at », « buy at » SAY A RESTING ORDER'S SIDE AND PRICE (T3's « $1.1M
            #: sell at $669.40 », validated round 28, v0004)
            words = words.replace("right behind", "").replace("you buy", "").replace("you sell", "")
            words = words.replace(" sell at ", " ").replace(" buy at ", " ")
            for w in FORBIDDEN:
                assert not re.search(rf"(?<![\w']){re.escape(w)}(?![\w'])", words.lower()), (r["id"], w, words)
    assert "green" not in json.dumps(CAT.doc).lower()


def test_red_only_in_the_stop_family_and_for_ur2_status_rows_white():
    for r in CAT.rows:
        if r["colour"] == "red":
            assert r["family"] == "Stop" or r["id"] == "UR-2", r["id"]
        if r["family"] == "Checks" or r["id"] == "NO-TARGET":
            assert r["colour"] == "white"


def test_the_builder_refuses_words_its_slots_do_not_give_back():
    with pytest.raises(cb.CatalogueError):
        cb.slotted("0.5x an hour's move", cb.RIGHT["I1"])
    assert cb.slotted("6 lows at $656.60", cb.RIGHT["I2"]) == ("{level} at {price}",
                                                               {"level": "6 lows", "price": "$656.60"})


def test_a_person_s_current_version_is_read_first_else_the_packaged_one(tmp_path):
    p = cm.PACKAGED
    assert cm.load(person_dir=tmp_path).version == p
    (tmp_path / "catalogue").mkdir()
    (tmp_path / "catalogue" / "current.json").write_text(json.dumps(dict(CAT.doc, version=f"{p}.0001", base=p)))
    assert cm.load(person_dir=tmp_path).version == f"{p}.0001"
    assert cm.load("v0001", person_dir=tmp_path).version == "v0001"
    #: A VERSION BUILT ON AN OLDER PACKAGED ONE is not served (S3, AD-78): the packaged one until the night builds again
    #: (v0004 packaged, a person's v0003.NNNN serves v0004 until the night's next version)
    import os
    (tmp_path / "catalogue" / "current.json").write_text(json.dumps(dict(CAT.doc, version="v0003.0004", base="v0003")))
    os.utime(tmp_path / "catalogue" / "current.json", ns=(1, 1))
    assert cm.load(person_dir=tmp_path).version == p
