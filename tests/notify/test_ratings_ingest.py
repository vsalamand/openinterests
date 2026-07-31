from __future__ import annotations

from openinterests.notify import ratings_ingest
from openinterests.notify.ratings_ingest import parse_rating


def test_parse_rating_note():
    assert parse_rating("4 story too long") == {"rating": 4, "note": "story too long"}


def test_parse_rating_no_note():
    assert parse_rating("3") == {"rating": 3, "note": None}


def test_parse_legacy_two_scores_keeps_first_drops_second():
    assert parse_rating("4 5 story too long") == {"rating": 4, "note": "story too long"}
    assert parse_rating("3 2") == {"rating": 3, "note": None}


def test_parse_note_starting_with_big_number_is_kept():
    assert parse_rating("4 2026 vibes") == {"rating": 4, "note": "2026 vibes"}


def test_parse_held():
    assert parse_rating("held 4") == {"held_up": 4}
    assert parse_rating("held up 5") == {"held_up": 5}


def test_parse_junk_returns_none():
    assert parse_rating("hello there") is None
    assert parse_rating("") is None
    assert parse_rating("   ") is None
    assert parse_rating(None) is None


def test_parse_out_of_range_returns_none():
    assert parse_rating("6 nope") is None
    assert parse_rating("0 3") is None
    assert parse_rating("held 6") is None
    assert parse_rating("held 0") is None


def _getter_factory(updates):
    seen = {}

    def getter(token, offset=None):
        seen["offset"] = offset
        return updates
    return getter, seen


def test_ingest_two_replies_correct_run_ids_and_offset():
    updates = [
        {"update_id": 100, "message": {"text": "4 5 great", "date": 1700000000}},
        {"update_id": 101, "message": {"text": "held 3", "date": 1700000100}},
    ]
    getter, seen = _getter_factory(updates)
    records, new_offset = ratings_ingest.ingest(
        "tok", since_offset=None, latest_run_id="RUN_TODAY",
        prev_run_id="RUN_YDAY", getter=getter,
    )
    assert new_offset == 101
    assert len(records) == 2
    worth = [r for r in records if "rating" in r][0]
    held = [r for r in records if "held_up" in r][0]
    assert worth["run_id"] == "RUN_TODAY"
    assert worth["ts"] == 1700000000
    assert held["run_id"] == "RUN_YDAY"
    assert seen["offset"] is None  # no since_offset -> no offset param


def test_ingest_threads_offset_plus_one():
    getter, seen = _getter_factory([])
    records, new_offset = ratings_ingest.ingest(
        "tok", since_offset=101, latest_run_id="R", prev_run_id="P", getter=getter,
    )
    assert seen["offset"] == 102
    assert records == []
    assert new_offset == 101  # unchanged when nothing new


def test_ingest_second_run_with_new_offset_ingests_nothing():
    updates = [
        {"update_id": 100, "message": {"text": "4 5 great", "date": 1}},
    ]
    getter1, _ = _getter_factory(updates)
    _, off1 = ratings_ingest.ingest(
        "tok", since_offset=None, latest_run_id="R", prev_run_id="P", getter=getter1)
    assert off1 == 100
    # Second run: the server (given offset off1+1) returns nothing new.
    getter2, seen2 = _getter_factory([])
    recs2, off2 = ratings_ingest.ingest(
        "tok", since_offset=off1, latest_run_id="R", prev_run_id="P", getter=getter2)
    assert seen2["offset"] == 101
    assert recs2 == []
    assert off2 == 100


def test_ingest_skips_junk_replies():
    updates = [
        {"update_id": 5, "message": {"text": "lol nice bot"}},
        {"update_id": 6, "message": {"text": "5 5"}},
    ]
    getter, _ = _getter_factory(updates)
    records, new_offset = ratings_ingest.ingest(
        "tok", since_offset=None, latest_run_id="R", prev_run_id="P",
        ts="2026-07-22T06:30Z", getter=getter)
    assert len(records) == 1
    assert records[0]["ts"] == "2026-07-22T06:30Z"  # fallback ts when no date
    assert new_offset == 6


def test_parse_half_scores():
    assert parse_rating("3.5 getting close") == {"rating": 3.5, "note": "getting close"}
    assert parse_rating("4.5") == {"rating": 4.5, "note": None}


# --- Multi-asset attribution (2026-07-31: one chat, many briefs) --------------

def _upd(uid, text, reply_to=None):
    msg = {"text": text, "date": 1785479400}
    if reply_to is not None:
        msg["reply_to_message"] = {"message_id": reply_to}
    return {"update_id": uid, "message": msg}


def test_reply_to_attributes_the_exact_brief():
    records, off = ratings_ingest.ingest(
        "t", since_offset=None, latest_run_id="2026-07-31-ETH",
        prev_run_id="2026-07-31-BTC-checkin",
        message_map={42: "2026-07-31-BTC-checkin", 43: "2026-07-31-ETH"},
        getter=lambda token, offset=None: [_upd(9, "4 clean check", reply_to=42)])
    assert records[0]["run_id"] == "2026-07-31-BTC-checkin"
    assert records[0]["rating"] == 4 and off == 9


def test_asset_prefix_routes_to_that_assets_latest_run():
    by_asset = {"BTC": ("2026-07-31-BTC-checkin", "2026-07-30-BTC"),
                "ETH": ("2026-07-31-ETH", None)}
    records, _ = ratings_ingest.ingest(
        "t", since_offset=None, latest_run_id="2026-07-31-ETH",
        prev_run_id="2026-07-31-BTC-checkin", run_ids_by_asset=by_asset,
        getter=lambda token, offset=None: [
            _upd(1, "eth 3 collapsed VA"),
            _upd(2, "BTC held 4"),          # held -> that asset's PREV run
            _upd(3, "5 great"),             # bare -> latest overall
        ])
    assert [r["run_id"] for r in records] == [
        "2026-07-31-ETH", "2026-07-30-BTC", "2026-07-31-ETH"]
    assert records[0]["note"] == "collapsed VA"
    assert records[1]["held_up"] == 4


def test_unknown_prefix_falls_through_to_plain_parse():
    # "held 4" starts with a word too — it must stay the held path, and an
    # unknown token ("sol 4") is not silently mis-attributed.
    records, _ = ratings_ingest.ingest(
        "t", since_offset=None, latest_run_id="L", prev_run_id="P",
        run_ids_by_asset={"BTC": ("b", None)},
        getter=lambda token, offset=None: [
            _upd(1, "held 4"), _upd(2, "sol 4 nice")])
    assert records[0]["run_id"] == "P" and records[0]["held_up"] == 4
    assert len(records) == 1  # "sol 4 nice" parses as no rating -> skipped
