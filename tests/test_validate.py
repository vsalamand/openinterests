from __future__ import annotations
import copy
import json
from pathlib import Path

from openinterests.read import read_from_dict, load_read
from openinterests.validate import (
    validate_structure, validate_provenance, validate_reconciliation, validate_read,
)

FIX = Path(__file__).resolve().parent / "fixtures"
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))

GOOD = {
    "meta": {"asset": "BTC", "timestamp": "2026-07-16T12:28Z", "lens": "auction-market",
             "cadence": "daily-pre-asia", "state_path": "data/x-state.json",
             "lexicon_version": "0.5", "datetime_display": "d", "frame_note": "AMT frame",
             "dominant_block": "Auction-market holds today.",
             "promotion_check": "Options promotes on an IV inversion.",
             "change_note": "Dip to 63,843 held above the 63,700 trigger."},
    "bias": "Balance",
    "validity": {"snapshot": "S.", "horizon": "H.", "spot_display": "Spot $64,146."},
    "verdict": {"prose": "Balancing on the weekly point of control at 64,100.",
                "atoms": [{"value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc"}]},
    "bias_check": [
        {"prose": "Bear case: funding still reads rich at 0.0044% per 8h.",
         "atoms": [{"value": 0.0044, "display": "0.0044", "pointer": "perps.funding_8h_pct"}]},
        {"prose": "Bull case: the dip to 63,843 held above the trigger.",
         "atoms": [{"value": 63843, "display": "63,843", "pointer": "structure.day_low"}]},
    ],
    "story": [
        {"prose": "Dip to 63,843 held.",
         "atoms": [{"value": 63843, "display": "63,843", "pointer": "structure.day_low"}]},
        {"prose": "OI down 3.1% in 24h.",
         "atoms": [{"value": 3.1, "display": "3.1", "pointer": "perps.oi_d24h_pct"}]},
    ],
    "levels": [
        {"direction": "up",
         "trigger": {"value": 65450, "display": "65,450", "pointer": "levels.bull_trigger_usd"},
         "distance_pct": {"value": 2.0, "display": "2.0", "pointer": "derived.dist_up_pct"},
         "spot_ref": {"value": 64146, "display": "64,146", "pointer": "structure.spot_usd"},
         "prose_chain": "Buying >= 1,000 BTC.",
         "guardrail": "4-hour candle close.",
         "atoms": [{"value": 1000, "display": "1,000", "pointer": "levels.spot_buy_confirm_btc"}]},
        {"direction": "down",
         "trigger": {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"},
         "distance_pct": {"value": 0.7, "display": "0.7", "pointer": "derived.dist_dn_pct"},
         "spot_ref": {"value": 64146, "display": "64,146", "pointer": "structure.spot_usd"},
         "prose_chain": "Stops near 63,700.",
         "guardrail": "A magnet is not a target.",
         "atoms": []},
    ],
    "visuals": [],
}


def test_good_read_passes():
    read = read_from_dict(GOOD)
    assert validate_structure(read) == []
    assert validate_provenance(read, STATE) == []
    assert validate_reconciliation(read) == []
    assert validate_read(read, STATE) == []


def test_missing_down_level_fails_structure():
    d = copy.deepcopy(GOOD)
    d["levels"] = [d["levels"][0]]  # only "up"
    errs = validate_structure(read_from_dict(d))
    assert any("down" in e for e in errs)


def test_mislabeled_atom_fails_provenance():
    d = copy.deepcopy(GOOD)
    # value 64100 is real, but point it at a field holding a different value
    d["verdict"]["atoms"][0]["pointer"] = "structure.pdh"  # 65590, not 64100
    errs = validate_provenance(read_from_dict(d), STATE)
    assert any("trace" in e for e in errs)


def test_rendered_display_not_in_state_fails_provenance():
    d = copy.deepcopy(GOOD)
    # value 64100 matches the pointer, but the RENDERED display "63,000" is not in state
    d["verdict"]["atoms"][0] = {"value": 64100, "display": "63,000", "pointer": "structure.vp_week.poc"}
    errs = validate_provenance(read_from_dict(d), STATE)
    assert any("trace" in e for e in errs)


def test_unresolvable_pointer_fails_provenance():
    d = copy.deepcopy(GOOD)
    d["verdict"]["atoms"][0]["pointer"] = "structure.does_not_exist"
    errs = validate_provenance(read_from_dict(d), STATE)
    assert any("does not resolve" in e for e in errs)


def test_undeclared_prose_number_fails_reconciliation():
    d = copy.deepcopy(GOOD)
    d["story"][0]["prose"] = "Dip to 63,843 held; funding 0.0044% per 8h."  # 0.0044 not declared
    errs = validate_reconciliation(read_from_dict(d))
    assert any("0.0044" in e for e in errs)


def test_golden_read_is_valid():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert validate_read(read, STATE) == []


def test_too_few_bias_check_fails_structure():
    d = copy.deepcopy(GOOD)
    d["bias_check"] = [d["bias_check"][0]]  # only one
    errs = validate_structure(read_from_dict(d))
    assert any("bias_check" in e and ">= 2" in e for e in errs)


def test_bias_check_atom_unresolvable_fails_provenance():
    d = copy.deepcopy(GOOD)
    d["bias_check"][0]["atoms"][0]["pointer"] = "perps.does_not_exist"
    errs = validate_provenance(read_from_dict(d), STATE)
    assert any("does not resolve" in e for e in errs)


def test_untraced_number_in_counter_argument_fails_reconciliation():
    d = copy.deepcopy(GOOD)
    # 0.0012 appears in prose but is not a declared atom of this block
    d["bias_check"][0]["prose"] = "Bear case: funding 0.0044% vs 0.0012% on the venue."
    errs = validate_reconciliation(read_from_dict(d))
    assert any("0.0012" in e and "bias_check[0]" in e for e in errs)


def test_empty_change_note_fails_structure():
    d = copy.deepcopy(GOOD)
    d["meta"]["change_note"] = "   "
    errs = validate_structure(read_from_dict(d))
    assert any("change_note" in e for e in errs)


def test_change_note_number_matching_no_atom_fails_reconciliation():
    d = copy.deepcopy(GOOD)
    # 62,222 is not any declared atom anywhere in the read
    d["meta"]["change_note"] = "OI trimmed as price probed 62,222."
    errs = validate_reconciliation(read_from_dict(d))
    assert any("62,222" in e and "change_note" in e for e in errs)


def test_lite_profile_allows_empty_bias_check_full_rejects():
    d = copy.deepcopy(GOOD)
    d["bias_check"] = []  # zero blocks; everything else valid
    read = read_from_dict(d)
    # full (default) still requires >= 2 bias_check blocks
    assert any("bias_check" in e and ">= 2" in e for e in validate_read(read, STATE))
    assert any("bias_check" in e and ">= 2" in e for e in validate_read(read, STATE, profile="full"))
    # lite skips only that check -> valid
    assert validate_read(read, STATE, profile="lite") == []
    assert not any("bias_check" in e for e in validate_structure(read, profile="lite"))


def test_lite_profile_still_enforces_provenance():
    d = copy.deepcopy(GOOD)
    d["bias_check"] = []
    d["verdict"]["atoms"][0]["pointer"] = "structure.does_not_exist"  # unresolvable
    read = read_from_dict(d)
    errs = validate_read(read, STATE, profile="lite")
    assert any("does not resolve" in e for e in errs)


def test_lite_profile_validates_present_bias_check_atoms():
    # bias_check present in lite: count not required, but atoms still validated.
    d = copy.deepcopy(GOOD)
    d["bias_check"] = [d["bias_check"][0]]  # a single block (would fail count under full)
    d["bias_check"][0]["atoms"][0]["pointer"] = "perps.does_not_exist"
    read = read_from_dict(d)
    errs = validate_read(read, STATE, profile="lite")
    assert not any(">= 2" in e for e in errs)  # count relaxed
    assert any("does not resolve" in e for e in errs)  # atoms still traced


def test_change_note_number_matching_any_atom_passes_reconciliation():
    d = copy.deepcopy(GOOD)
    # 65,450 is declared as the up-level trigger — union reconciliation accepts it
    d["meta"]["change_note"] = "The 65,450 breakout became the lighter path."
    errs = validate_reconciliation(read_from_dict(d))
    assert not any("change_note" in e for e in errs)


# --- Integrity gate (panel 2026-07-31, first ETH brief) -----------------------

def _six(day, close):
    return [{"t": day + i * 14400, "c": close, "h": close, "l": close}
            for i in range(6)]


def test_integrity_rejects_identical_triggers():
    from openinterests.validate import validate_integrity
    bad = copy.deepcopy(GOOD)
    bad["levels"][1]["trigger"] = dict(bad["levels"][0]["trigger"])
    v = validate_integrity(read_from_dict(bad), STATE)
    assert any("no real no-trade zone" in x and "[integrity]" in x for x in v)


def test_integrity_rejects_inverted_and_near_zero_zones():
    # Audit 2026-08-03: exact equality was the only check — an INVERTED pair
    # (down trigger above the up trigger) or a 0.01%-wide zone slipped through.
    from openinterests.validate import validate_integrity
    inverted = copy.deepcopy(GOOD)
    up = float(inverted["levels"][0]["trigger"]["value"])
    inverted["levels"][1]["trigger"]["value"] = up + 100  # down above up
    v = validate_integrity(read_from_dict(inverted), STATE)
    assert any("no real no-trade zone" in x for x in v)

    near = copy.deepcopy(GOOD)
    near["levels"][1]["trigger"]["value"] = up - 0.5  # collapsed width
    v = validate_integrity(read_from_dict(near), STATE)
    assert any("no real no-trade zone" in x for x in v)


def test_integrity_rejects_trigger_already_closed_beyond():
    from openinterests.validate import validate_integrity
    # Tactical cadence (GOOD is daily-pre-asia): judged on the last 4-HOUR
    # close — 66,000 above the 65,450 up trigger rejects.
    state = copy.deepcopy(STATE)
    state["structure"]["last_4h_closes"] = [64200, 64227, 66000]
    v = validate_integrity(read_from_dict(GOOD), state)
    assert any("already satisfied" in x and "4-hour" in x for x in v)
    # Swing cadence: judged on the last complete DAILY close.
    swing = copy.deepcopy(GOOD)
    swing["meta"]["cadence"] = "swing-2x-week"
    state2 = copy.deepcopy(STATE)
    state2["series"] = {"candles_4h": _six(0, 64000) + _six(86400, 66000)}
    v2 = validate_integrity(read_from_dict(swing), state2)
    assert any("already satisfied" in x and "daily" in x for x in v2)
    # An overnight daily close beyond the trigger must NOT reject a tactical
    # plan whose 4h closes are back inside — the false-reject the cadence
    # split exists to avoid.
    state3 = copy.deepcopy(STATE)
    state3["series"] = {"candles_4h": _six(0, 64000) + _six(86400, 66000)}
    state3["structure"]["last_4h_closes"] = [64200, 64227, 64121]
    assert validate_integrity(read_from_dict(GOOD), state3) == []


def test_integrity_rejects_btc_units_in_non_btc_brief():
    from openinterests.validate import validate_integrity
    eth = copy.deepcopy(GOOD)
    eth["meta"]["asset"] = "ETH"
    eth["story"][1]["prose"] = "Spot CVD sits at -689.6 BTC over 24h."
    v = validate_integrity(read_from_dict(eth), STATE)
    assert any("BTC units" in x for x in v)
    # The same sentence in a BTC brief is fine.
    v_btc = validate_integrity(read_from_dict(GOOD), STATE)
    assert not any("BTC units" in x for x in v_btc)


def test_generation_artefacts_are_rejected_before_publication():
    """2026-08-06: a published brief carried '…between the two walls.query.fo
    removeme'. Every gate check asked 'is this number real?'; none asked
    'is this text?'."""
    from openinterests.validate import validate_artefacts
    from openinterests.read import read_from_dict
    import json as _json
    base = _json.loads(_json.dumps(GOOD))
    base["verdict"]["prose"] = ("The session is coiled between the two "
                                "walls.query.fo removeme")
    v = validate_artefacts(read_from_dict(base))
    assert v and "artefact" in v[0]
    assert "removeme" in " ".join(v) or "query.fo" in " ".join(v)


def test_clean_prose_passes_the_artefact_check():
    from openinterests.validate import validate_artefacts
    from openinterests.read import read_from_dict
    import json as _json
    assert validate_artefacts(read_from_dict(_json.loads(_json.dumps(GOOD)))) == []


# --------------------------------------------------- non-numeric state facts
# 2026-08-13→14: NO brief shipped for two days. Every generation died on
#     [provenance] display «2026-08-14» does not trace to state at
#     «options.front_expiry_date» (state holds 2026-08-14)
# — the same string on both sides. `matches` coerces the state value with
# float(), which raises on a date and fails closed, so a date atom could
# never trace. The prompt ASKS for that atom ("citing the date"), and the
# clause fires when the front expiry is within 2 days: a losing case that
# arrives on its own schedule, with a $0.73 generation burned each time.

def _state_with_expiry(date="2026-08-14"):
    st = copy.deepcopy(STATE)
    st.setdefault("options", {})["front_expiry_date"] = date
    return st


def _read_citing_expiry(display="2026-08-14"):
    d = copy.deepcopy(GOOD)
    d["story"][0]["prose"] = (
        "The front expiry settles 2026-08-14, so pinning is context, not "
        "a direction.")
    d["story"][0]["atoms"] = [
        {"value": 0, "display": display, "pointer": "options.front_expiry_date"}]
    return read_from_dict(d)


def test_a_cited_expiry_date_traces_to_state():
    """The production case, verbatim. Before the fix this returned one
    violation and the gate rejected the brief."""
    assert validate_provenance(_read_citing_expiry(), _state_with_expiry()) == []


def test_a_cited_date_is_not_reconciled_as_three_numbers():
    """The year skip masks «2026» and leaves «-08» and «-14» behind as
    prose numbers nobody declared — fixing provenance alone would have
    moved the same block one check to the right."""
    assert validate_reconciliation(_read_citing_expiry()) == []


def test_a_wrong_date_still_fails_provenance():
    """NON-RÉGRESSION, pas preuve du correctif — et c'est le seul des
    sept dans ce cas. Il passait DÉJÀ avant (l'ancien code rejetait
    TOUTE date, y compris la bonne, via le crash de `float()`), donc il
    ne démontre rien du fix : il garde la porte fermée pendant qu'on
    l'élargit. Le nommer autrement le ferait compter comme preuve
    (constat [Q5] du gate)."""
    errs = validate_provenance(_read_citing_expiry("2026-08-15"),
                               _state_with_expiry("2026-08-14"))
    assert any("trace" in e for e in errs)


def test_a_pointer_holding_null_fails_provenance():
    """front_expiry_date is None when Deribit serves no expiry. A hole is
    not text: «None» must never match a display."""
    errs = validate_provenance(_read_citing_expiry("None"),
                               _state_with_expiry(None))
    assert any("holds no value" in e for e in errs)


import pytest


@pytest.mark.parametrize(
    "field", ["trigger", "first_target", "invalidation",
              "distance_pct", "spot_ref"])
def test_a_text_atom_can_never_back_a_level_number(field):
    """A level's atoms are read as floats by the renderer and hashed into
    the cards. Loosening provenance for prose must not let a date price a
    plan — that would render a number nobody declared.

    EVERY FIELD THE DOCSTRING CLAIMS TO PROTECT, not just the trigger:
    the gate found that `_geometry_atoms` named five and one was tested,
    so a date could still have priced a TARGET or a STOP with nothing
    to see it."""
    d = copy.deepcopy(GOOD)
    d["levels"][0][field] = {
        "value": 64100, "display": "2026-08-14",
        "pointer": "options.front_expiry_date"}
    errs = validate_provenance(read_from_dict(d), _state_with_expiry())
    assert any("holds no number" in e for e in errs), errs


def test_lint_does_not_reconcile_a_date_as_a_body_number():
    """Twin surface: scripts/brief_lint.py scans the RENDERED brief with
    its own skip-list. It only ever passed a date by accident — some
    unrelated 8 or 14 in the facts file within half a unit."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "brief_lint_dates",
        Path(__file__).resolve().parent.parent / "scripts" / "brief_lint.py")
    bl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bl)
    assert bl.body_numbers("The front expiry settles 2026-08-14.") == []
    # and a real number in the same sentence is still harvested
    assert [n[0] for n in bl.body_numbers(
        "Front expiry 2026-08-14, max pain 63,000.")] == ["63,000"]


def test_the_whole_gate_passes_a_brief_that_cites_its_expiry():
    """The composite the pipeline actually calls. Provenance and
    reconciliation each rejected the date on their own; the run only
    ships if EVERY check clears the same read at once."""
    assert validate_read(_read_citing_expiry(), _state_with_expiry()) == []
