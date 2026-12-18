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

PACKAGED = Path(cm.HERE) / "v0001.json"
TABLE = cb.REVIEWS / cb.SOURCE
CAT = cm.load()


def test_ad68_the_packaged_version_is_the_table_s_s1_rows_when_the_clone_is_here():
    if not TABLE.is_file():
        pytest.skip(f"the reviews clone is absent here ({TABLE}): the table is compared on the Mac that holds it")
    built = cb.build(TABLE.read_text(encoding="utf-8"))
    kept = json.loads(PACKAGED.read_text(encoding="utf-8"))
    assert {k: v for k, v in kept.items() if k != "source"} == {k: v for k, v in built.items() if k != "source"}
    rows = {(r["id"], r["horizon"]): r for r in cb.table(TABLE.read_text(encoding="utf-8"))}
    for r in kept["rows"]:
        for h in r["horizons"]:
            src = rows.get((r["id"], h)) or rows[(r["id"], "both")]
            assert r["colour"] == src["colour"] and r["family"] == src["family"]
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
    assert CAT.version == "v0001" and CAT.ids == tuple(i for i in CAT.ids if i in cb.S1 + cb.STATUS)
    assert set(CAT.ids) == set(cb.S1 + cb.STATUS)
    assert CAT.families == cb.FAMILIES


#: THE VALIDATED TABLE'S OWN ROWS PAST 40 CHARACTERS ON ITS EXAMPLE (counted 2026-12-18): kept word for word (« Il faut
#: faire toujours au plus simple », no word changed here), said to Mary for the table's next round; any other row past
#: 40 fails
OVER_40 = {("I3", "swing", "short"): 42, ("T2", "intraday", "long"): 43, ("T2", "intraday", "short"): 43,
           ("T5", "swing", "long"): 43, ("T5", "swing", "short"): 43, ("G5", "swing", "long"): 42,
           ("G5", "swing", "short"): 42}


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
            #: « right behind » SAYS A PLACE (G11's « Liquidation right behind stop »), never that the trade is right
            words = words.replace("right behind", "")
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
    assert cm.load(person_dir=tmp_path).version == "v0001"
    (tmp_path / "catalogue").mkdir()
    (tmp_path / "catalogue" / "current.json").write_text(json.dumps(dict(CAT.doc, version="v0002")))
    assert cm.load(person_dir=tmp_path).version == "v0002"
    assert cm.load("v0001", person_dir=tmp_path).version == "v0001"
