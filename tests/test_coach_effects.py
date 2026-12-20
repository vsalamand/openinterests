"""THE LOOP'S EFFECTS AND VERSIONS (epic-pre-order-review PO-REQ-88 to PO-REQ-94, PO-REQ-97; coach spine AD-61;
technical design 2.2.0, AD-77, AD-78; `coach.effects`, `coach.versions`): the difference of mean R shrunk by k = 15,
combined over a person's accounts by their effective samples; ranks for the selection; the Stop family's colours within
the frame, I2's red band never; a threshold one step when both periods agree; never a removal, a word or a trace row."""
from __future__ import annotations

import json
from decimal import Decimal as D

from openinterests.coach import effects as fx
from openinterests.coach import versions as V
from openinterests.preorder import catalogue as cm

NOW = 1_797_000_000_000
DAY = 86_400_000


def row(r, fired=(), ran=(), horizon="swing", colours=None, closed_ms=NOW - DAY):
    return {"k": f"t{r}", "review": "reviewed", "r": str(r), "closed_ms": closed_ms, "entries": 1,
            "reviews": [{"cloid": "c", "horizon": horizon, "fired": list(fired), "ran": list(ran),
                         "colours": colours or {}}]}


def test_the_effect_is_the_difference_of_mean_r_shrunk_by_its_effective_sample():
    """Account A's I1 (n₁ 8, n₀ 13, diff −0.81 R): kept about −0.20 R (technical design 2.2.0, §10)."""
    rows = [row("-1.0", fired=["I1"])] * 8 + [row("-0.19", ran=["I1"])] * 13
    got = fx.observe(fx.samples(rows))["I1@swing"]
    assert (got["n1"], got["n0"], got["diff"]) == (8, 13, D("-0.81"))
    kept = fx.combine({"A": fx.observe(fx.samples(rows))})["I1@swing"]["kept"]
    assert kept.quantize(D("0.01")) == D("-0.20")
    assert fx.shrink(D(0), D(-1)) == 0 and fx.shrink(D(5), None) == 0


def test_a_unit_is_a_fact_and_a_horizon_i2_by_its_band_a_fact_fired_never_also_in_the_others():
    rows = [row("-1", fired=["I2", "I1"], ran=["I1", "I3"], colours={"I2": "amber"}, horizon="intraday"),
            row("1", ran=["I2"], horizon="intraday")]
    (a, b) = fx.samples(rows)
    assert a["fired"] == {"I2:amber@intraday", "I1@intraday"} and a["ran"] == {"I3@intraday"}
    assert b["ran"] == {"I2:red@intraday", "I2:amber@intraday"}
    assert fx.samples([dict(row("1"), review="not read")]) == []


def test_a_replayed_original_enters_the_fired_group_of_the_facts_it_showed():
    got = fx.samples([], [{"horizon": "swing", "shown": ["I1"], "r": "-1", "t_ms": NOW}, {"shown": ["I1"], "r": None}])
    assert got == [{"fired": {"I1@swing"}, "ran": set(), "r": D(-1), "closed_ms": NOW, "source": "replay"}]


def test_two_accounts_are_combined_by_their_effective_samples():
    a = fx.observe(fx.samples([row("-1", fired=["I1"])] * 10 + [row("0", ran=["I1"])] * 10))
    b = fx.observe(fx.samples([row("1", fired=["I1"])] * 2 + [row("0", ran=["I1"])] * 2))
    got = fx.combine({"A": a, "B": b})["I1@swing"]
    assert got["n"] == D(6) and got["diff"] == (D(5) * -1 + D(1) * 1) / 6
    assert (got["n1"], got["n0"]) == (12, 12) and set(got["accounts"]) == {"A", "B"}


def test_k_is_re_estimated_by_the_method_of_moments_only_once_ten_units_have_twenty_fires_held_in_10_to_30():
    few = {f"F{i}@swing": {"n1": 20, "n0": 20, "diff": D(i) / 10, "n": D(10)} for i in range(9)}
    assert fx.estimate_k(few, D(1)) == fx.K
    many = {f"F{i}@swing": {"n1": 20, "n0": 20, "diff": D(i - 5), "n": D(10)} for i in range(10)}
    assert fx.K_MIN <= fx.estimate_k(many, D(1)) <= fx.K_MAX
    flat = {f"F{i}@swing": {"n1": 20, "n0": 20, "diff": D(0), "n": D(10)} for i in range(10)}
    assert fx.estimate_k(flat, D(1)) == fx.K_MAX


# -- the versions ---------------------------------------------------------------------------------------------------------

def packaged():
    return json.loads((cm.HERE / f"{cm.PACKAGED}.json").read_text())


def effect(kept, n1=40, n0=40):
    return {"kept": D(kept), "diff": D(kept), "n": D(20), "n1": n1, "n0": n0, "accounts": {}}


def stop_row(doc, fid, h):
    return next(r for r in doc["rows"] if r["id"] == fid and h in r["horizons"])


def test_a_version_ranks_every_unit_and_says_each_change_with_its_samples():
    doc, proposals = V.next_version(packaged(), None, {"I1@swing": effect("-0.2", 8, 13)}, now_ms=NOW)
    assert doc["version"] == f"{cm.PACKAGED}.0001" and doc["base"] == cm.PACKAGED and doc["ranks"] == {"I1@swing": "-0.20"}
    assert [c["kind"] for c in doc["changes"]] == ["base", "rank"] and doc["changes"][1]["n1"] == 8
    again, _p = V.next_version(packaged(), doc, {"I1@swing": effect("-0.2", 8, 13)}, now_ms=NOW + DAY)
    assert again is None                                           # nothing changed: no version written
    third, _p = V.next_version(packaged(), doc, {"I1@swing": effect("-0.3", 9, 13)}, now_ms=NOW + DAY)
    assert third["version"] == f"{cm.PACKAGED}.0002"


def test_colours_move_in_the_stop_family_only_at_30_fires_i2_by_its_amber_band_its_red_band_never():
    effects = {"I1@swing": effect("-0.6"), "I3@swing": effect("-0.6", n1=29), "I2:amber@swing": effect("-0.7"),
               "I2:red@swing": effect("0.9"), "D7@swing": effect("-2")}
    doc, _p = V.next_version(packaged(), None, effects, now_ms=NOW)
    assert stop_row(doc, "I1", "swing")["colour"] == "red" and stop_row(doc, "I1", "intraday")["colour"] == "amber"
    assert stop_row(doc, "I3", "swing")["colour"] == "amber"                            # 29 fires: not yet
    i2 = stop_row(doc, "I2", "swing")
    assert i2["colour"] == "red" and i2["band_colours"] == {"amber": "red"}
    before = {(r["id"], tuple(r["horizons"])): (r["colour"], r["trace_only"], r["left"]) for r in packaged()["rows"]
              if r["family"] != V.STOP_FAMILY}
    after = {(r["id"], tuple(r["horizons"])): (r["colour"], r["trace_only"], r["left"]) for r in doc["rows"]
             if r["family"] != V.STOP_FAMILY}
    assert before == after and {r["id"] for r in doc["rows"]} == {r["id"] for r in packaged()["rows"]}
    back, _p = V.next_version(packaged(), doc, dict(effects, **{"I1@swing": effect("-0.3")}), now_ms=NOW + DAY)
    assert stop_row(back, "I1", "swing")["colour"] == "amber"
    held, _p = V.next_version(packaged(), doc, dict(effects, **{"I1@swing": effect("-0.4")}), now_ms=NOW + DAY)
    assert stop_row(held, "I1", "swing")["colour"] == "red"                             # −0.4: between the bounds


def test_a_shown_fact_that_does_not_cost_is_a_proposal_never_an_act():
    doc, proposals = V.next_version(packaged(), None, {"I1@swing": effect("0.1")}, now_ms=NOW)
    assert proposals == [{"kind": "to trace", "unit": "I1@swing", "kept": "0.10", "n1": 40, "n0": 40, "diff": "0.10",
                          "w1": None, "w0": None, "since_ms": None}]
    assert stop_row(doc, "I1", "swing")["trace_only"] is False


def test_a_new_packaged_version_starts_a_new_base_nothing_carried():
    doc, _p = V.next_version(packaged(), None, {"I1@swing": effect("-0.6")}, now_ms=NOW)
    newer = dict(packaged(), version="v0099")
    got, _p = V.next_version(newer, doc, {"I1@swing": effect("-0.6", n1=5)}, now_ms=NOW + DAY)
    assert got["version"] == "v0099.0001" and stop_row(got, "I1", "swing")["colour"] == "amber"


def points(cost_below, n=100, split_ms=NOW - 9 * 7 * DAY):
    """Stops from 0.1 to 1.0 ATR; trades with a stop under `cost_below` lose 1 R, the others win 0.5 R; half before the
    last 8 weeks, half within."""
    out = []
    for i in range(n):
        v = D(i % 10 + 1) / 10
        out.append({"value": v, "r": D(-1) if v < cost_below else D("0.5"), "closed_ms": split_ms if i // 10 % 2 else NOW,
                    "account": "A"})
    return out


def test_a_threshold_moves_one_step_when_both_periods_agree_within_four_steps_and_40_percent_of_entries():
    got = V.threshold_step("I1_ATR_1H", "swing", points(D("0.45")), now=D("0.25"), packaged=D("0.5"), now_ms=NOW,
                           moved_ms=None)
    assert (got["before"], got["after"], got["n1"], got["of"]) == ("0.25", "0.50", 40, 100)
    assert V.threshold_step("I1_ATR_1H", "swing", points(D("0.45")), now=D("0.25"), packaged=D("0.5"), now_ms=NOW,
                            moved_ms=NOW - DAY) is None                                # once a week
    assert V.threshold_step("I1_ATR_1H", "swing", points(D("0.75")), now=D("1.5"), packaged=D("0.5"), now_ms=NOW,
                            moved_ms=None) is None                                     # 4 steps at most, 40 % at most
    assert V.threshold_step("I1_ATR_1H", "swing", points(D("0.25")), now=D("0.25"), packaged=D("0.5"), now_ms=NOW,
                            moved_ms=None) is None                                     # no better step
    doc, _p = V.next_version(packaged(), None, {}, now_ms=NOW, steps=[got])
    assert doc["thresholds"] == {"I1_ATR_1H@swing": "0.50"} and doc["changes"][-1]["kind"] == "threshold"
    assert set(V.MOVABLE) == {"I1_ATR_1H"}


# -- the review reads the person's version ------------------------------------------------------------------------------

def test_the_review_reads_the_person_s_version_its_threshold_its_band_colour_and_its_ranks(tmp_path):
    from tests.test_preorder_facts import evaluate, level, ticket, world
    from openinterests.coach import person
    from openinterests.market import horizon as hz
    from openinterests.preorder.select import select
    from tests.test_preorder_facts import account

    def facts(order, m, cat):
        h = hz.read(order.get("target"), order["entry"], m["atr"]["1d"], order.get("style"))
        return {f["id"]: f for f in evaluate(order, m, account(), h, cat)}
    doc, _p = V.next_version(packaged(), None, {"I2:amber@swing": effect("-0.7"), "I1@swing": effect("0.2", n1=5),
                                                "I3@swing": effect("-0.1", n1=5), "T5@swing": effect("-0.4", n1=5)},
                             now_ms=NOW, steps=[{"rule": "I1_ATR_1H", "horizon": "swing", "before": "1",
                                                 "after": "0.25", "kept": "-0.3", "n1": 20, "of": 60, "test": "x"}])
    where = person.folder(tmp_path, "testnet", "0xAbC", path=tmp_path / "none.json")
    assert where == tmp_path / "testnet" / "coach" / "0xabc"
    V.write(where, doc)
    cat = cm.load(person_dir=where)
    assert cat.version == doc["version"] and cm.load(doc["version"], person_dir=where).version == doc["version"]
    assert V.current(where)["version"] == doc["version"]
    #: I1 at 0.4× an hour's move: fired at the packaged 0.45× (v0004), not at the person's 0.25×
    tight = ticket(stop="661.2")
    assert facts(tight, world(), cm.load())["I1"]["fired"] and not facts(tight, world(), cat)["I1"]["fired"]
    #: I2 in its amber band: red for this person, its band recorded
    pooled = world(levels=[level("PWL", "641.3")])
    i2 = facts(ticket(stop="642"), pooled, cat)["I2"]
    assert (i2["colour"], i2["values"]["band"]) == ("red", "amber")
    assert facts(ticket(stop="642"), pooled, cm.load())["I2"]["colour"] == "amber"
    #: THE RANKS: one fact per family, the costlier for this person (I3 before I1, the table's order reversed)
    def amber(fid):
        return {"id": fid, "horizon": "swing", "applicable": True, "read": True, "fired": True, "colour": "amber",
                "figures": {"x": "0.5", "level": "PWL", "price": "$1"}, "values": {}, "levels": [], "unread": [],
                "left_kind": None}
    assert cat.rank("I3", "swing") == D("-0.10") and cat.rank("I1", "swing") == D("0.20")
    assert cat.rank("I2", "swing", "amber") == D("-0.70") and cat.rank("I2", "swing", "red") == 0
    assert [r["id"] for r in select([amber("I1"), amber("I3")], cat, side="long")["rows"]] == ["I3"]
    assert [r["id"] for r in select([amber("I1"), amber("I3")], cm.load(), side="long")["rows"]] == ["I1"]


def test_a_person_s_version_only_moves_weights_a_damaged_one_serves_the_packaged_never_a_failed_review(tmp_path):
    import os
    doc, _p = V.next_version(packaged(), None, {"I1@swing": effect("-0.6")}, now_ms=NOW)
    for r in doc["rows"]:
        r["left"] = {"long": "Anything", "short": "Anything"}                  # words never read from his file
    doc["rows"] = [r for r in doc["rows"] if r["id"] != "D7"]                  # nor its rows
    doc["thresholds"] = {"I1_ATR_1H@swing": "x", "I1_ATR_1H@intraday": "-1"}
    stop_row(doc, "I2", "swing")["colour"] = "amber"                           # I2's red band never moved
    V.write(tmp_path, doc)
    cat = cm.load(person_dir=tmp_path)
    assert cat.version == doc["version"] and cat.row("I1", "swing")["colour"] == "red"
    assert cat.row("I1", "swing")["left"] == cm.load().row("I1", "swing")["left"] and cat.row("D7", "swing")
    assert cat.row("I2", "swing")["colour"] == "red" and cat.doc["thresholds"] == {}
    current = tmp_path / "catalogue" / "current.json"
    #: A DAMAGED FILE ON THE SERVED VERSION (its overlay fails) and one on an older base (not served): the packaged one
    p = cm.PACKAGED
    for damaged in ("", "{", "[]", json.dumps({"version": 3}), json.dumps({"version": "v0003.0009", "base": "v0003",
                                                                            "rows": 7, "ranks": "x"}),
                    json.dumps({"version": f"{p}.0009", "base": p, "rows": 7, "ranks": "x"})):
        current.write_text(damaged)
        os.utime(current, ns=(len(damaged) + 10, len(damaged) + 10))
        got = cm.load(person_dir=tmp_path)
        assert got.version == p and got.row("I1", "swing") is not None
    assert cm.load("v0002.0042", person_dir=tmp_path).version == "v0002"         # a record's version gone: its base


def test_an_effect_unknown_is_never_a_proposal():
    _doc, proposals = V.next_version(packaged(), None, {"I1@swing": dict(effect("0"), n0=0, diff=None)}, now_ms=NOW)
    assert proposals == []


def test_a_person_file_names_one_person_s_accounts_else_each_account_its_own(tmp_path):
    from openinterests.coach import person
    f = tmp_path / "person.json"
    f.write_text(json.dumps({"person": "vincent", "accounts": ["0xAA", "0xbb"]}))
    assert person.of("0xaa", f) == "vincent" and person.of("0xcc", f) == "0xcc"
    assert person.accounts("vincent", f) == ["0xaa", "0xbb"] and person.accounts("0xcc", f) == ["0xcc"]
    f.write_text("{")
    assert person.of("0xaa", f) == "0xaa"
    f.write_text(json.dumps([{"person": "vincent", "accounts": ["0xaa"]}]))
    assert person.of("0xaa", f) == "0xaa"
    f.write_text(json.dumps({"person": "../x", "accounts": ["0xaa"]}))
    assert person.of("0xaa", f) == "0xaa"


# -- S5, the week's question (technical design 2.6.0, AD-105, AD-106) ----------------------------------------------------

COMBINED = cm.load().combined


def test_a_simple_fact_counts_in_neither_group_when_its_combined_fact_fired_in_the_same_review():
    """Mary's count on D4 (99-pre-order-review-s5): `select` drops D4 under D1 or D8, so its effect never counts those
    reviews, fired or not; without its combined fact it counts as served."""
    rows = [row("-1", fired=["D1", "D4"]), row("-1", fired=["D8"], ran=["D4"]), row("-1", fired=["D4"]),
            row("1", ran=["D4", "D1"])]
    a, b, c, d = fx.samples(rows, combined=COMBINED)
    assert a["fired"] == {"D1@swing"} and "D4@swing" not in a["ran"]
    assert "D4@swing" not in b["fired"] | b["ran"] and c["fired"] == {"D4@swing"} and "D4@swing" in d["ran"]
    got = fx.observe(fx.samples(rows, combined=COMBINED))["D4@swing"]
    assert (got["n1"], got["n0"]) == (1, 1)
    assert fx.observe(fx.samples(rows))["D4@swing"]["n1"] == 2                        # without the rule: as served
    replay = fx.samples([], [{"horizon": "swing", "shown": ["D1", "D4"], "r": "-1", "t_ms": NOW}], combined=COMBINED)
    assert replay[0]["fired"] == {"D1@swing"}
    assert fx.in_unit(rows[0], "D4@swing", COMBINED) is False and fx.in_unit(rows[2], "D4@swing", COMBINED) is True
    assert fx.in_unit(rows[3], "D4@swing", COMBINED) is False and fx.in_unit(rows[0], "D1@swing", COMBINED) is True
    assert fx.in_unit(row("-1", fired=["T5"], horizon="intraday"), "T5@swing", COMBINED) is False


def test_each_group_counts_its_wins_its_replays_and_its_first_close_combined_over_the_accounts():
    """« Won 40/103 with it, 9/17 without », « since Dec 18 »: wins are R above 0, an unfilled replay (R 0) never one."""
    a_rows = [row("1", fired=["T5"], closed_ms=NOW - 5 * DAY), row("-1", fired=["T5"]), row("0.5", ran=["T5"]),
              row("-0.2", ran=["T5"], closed_ms=NOW - 9 * DAY)]
    a_rep = [{"horizon": "swing", "shown": ["T5"], "r": "0", "t_ms": NOW - 2 * DAY},
             {"horizon": "swing", "shown": ["T5"], "r": "2", "t_ms": NOW - 3 * DAY}]
    a = fx.observe(fx.samples(a_rows, a_rep))["T5@swing"]
    assert (a["n1"], a["w1"], a["replays1"], a["n0"], a["w0"], a["first_ms"]) == (4, 2, 2, 2, 1, NOW - 9 * DAY)
    b = fx.observe(fx.samples([row("1", fired=["T5"], closed_ms=NOW - 20 * DAY), row("-1", ran=["T5"])]))
    lone = fx.observe(fx.samples([row("1", fired=["T5"], closed_ms=NOW - 40 * DAY)]))
    got = fx.combine({"A": {"T5@swing": a}, "B": b, "C": lone})["T5@swing"]
    #: THE WINS ON THE SAME SAMPLES AS THE COUNTS (review of 52cf52e9): C's lone win in n1 and in w1
    assert (got["n1"], got["w1"], got["n0"], got["w0"], got["replays1"], got["first_ms"]) == (
        6, 4, 3, 1, 2, NOW - 40 * DAY)
    kept = fx.plain({"T5@swing": got})["T5@swing"]
    assert (kept["w1"], kept["w0"], kept["replays1"], kept["first_ms"]) == (4, 1, 2, NOW - 40 * DAY)
    assert fx.fires_after(fx.samples(a_rows, a_rep), "T5@swing", NOW - 4 * DAY) == 3


def test_a_proposal_carries_its_seen_gap_its_wins_and_its_first_day():
    e = dict(effect("-0.35", 103, 17), diff=D("-0.7"), w1=40, w0=9, first_ms=NOW - 70 * DAY)
    _doc, proposals = V.next_version(packaged(), None, {"T5@intraday": e}, now_ms=NOW)
    assert proposals == [{"kind": "trace costs", "unit": "T5@intraday", "kept": "-0.35", "n1": 103, "n0": 17,
                          "diff": "-0.70", "w1": 40, "w0": 9, "since_ms": NOW - 70 * DAY}]
