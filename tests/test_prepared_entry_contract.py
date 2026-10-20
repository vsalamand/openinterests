"""THE PREPARED ENTRY'S SEALED FIELDS (Mainnet readiness plan, M3, lot P1; ratified by Vincent 2026-10-19).

Three fields are added to the sealed sheet, and only three: `order` (« once » | « limit »), `tif` (« Ioc » | « Gtc »)
and `send_after` (the entry unit's close that passes the version's Entry criterion, for one armed configuration).
ABSENT, THE PATH IS TODAY'S IMMEDIATE ONE, BYTE FOR BYTE: same fields, same hash. The immediate path has one
representation only — the absence — so a sheet cannot say « once · Ioc » without a send condition. The three cases:
A (a limit resting from Confirm), B (once, after the trigger), C (a limit placed after the trigger).
"""
from __future__ import annotations

import copy

import pytest

from openinterests.research.machine.l4 import intention as I
from tests.test_l4_intention import REFERENCE

AFTER = {"timeframe": "1h", "configuration": "brk-ETH-1h-1792440000000"}


@pytest.fixture
def fiche():
    return copy.deepcopy(REFERENCE)


def _with(fiche, **extra):
    return {**fiche, **extra}


def test_absent_the_sheet_and_its_hash_are_todays():
    """The immediate path is unchanged byte for byte: the reference sheet's hash, computed before M3, still holds."""
    sealed = I.sealed(copy.deepcopy(REFERENCE))
    assert set(sealed) == set(I.FIELDS)
    assert sealed["hash"] == I.canonical_hash({k: v for k, v in REFERENCE.items() if k != "hash"})
    assert I.validate(sealed) == ()


@pytest.mark.parametrize("extra", [
    {"order": "limit", "tif": "Gtc"},                                   # A · a limit resting from Confirm
    {"order": "once", "tif": "Ioc", "send_after": AFTER},               # B · once, after the trigger
    {"order": "limit", "tif": "Gtc", "send_after": AFTER},              # C · a limit placed after the trigger
])
def test_the_three_prepared_cases_are_sealed_and_hashed(fiche, extra):
    sealed = I.sealed(_with(fiche, **extra))
    assert I.validate(sealed) == ()
    assert sealed["hash"] == I.canonical_hash(sealed)
    for name, value in extra.items():                                   # each field is IN the hash
        other = dict(sealed)
        other[name] = {"order": "limit" if value == "once" else "once", "tif": "Gtc" if value == "Ioc" else "Ioc",
                       "send_after": {**AFTER, "timeframe": "4h"}}[name]
        assert I.canonical_hash(other) != sealed["hash"]


@pytest.mark.parametrize("extra, why", [
    ({"order": "once", "tif": "Ioc"}, "the immediate path is the absence"),
    ({"order": "limit"}, "absent de la fiche : 'tif'"),
    ({"tif": "Gtc"}, "absent de la fiche : 'order'"),
    ({"send_after": AFTER}, "absent de la fiche : 'order'"),
    ({"order": "limit", "tif": "Ioc"}, "a limit rests: Gtc"),
    ({"order": "once", "tif": "Gtc", "send_after": AFTER}, "once is Ioc"),
    ({"order": "market", "tif": "Ioc", "send_after": AFTER}, "'order'"),
    ({"order": "limit", "tif": "Alo"}, "'tif'"),
    ({"order": "limit", "tif": "Gtc", "send_after": {"timeframe": "1h"}}, "'send_after'"),
    ({"order": "limit", "tif": "Gtc", "send_after": {**AFTER, "extra": 1}}, "'send_after'"),
    ({"order": "limit", "tif": "Gtc", "send_after": {**AFTER, "configuration": ""}}, "'send_after'"),
    ({"order": "limit", "tif": "Gtc", "send_after": "1h"}, "'send_after'"),
])
def test_an_incoherent_prepared_sheet_is_refused_by_name(fiche, extra, why):
    refusals = I.validate(_with(fiche, **extra))
    assert refusals and any(why in r for r in refusals), refusals
    with pytest.raises(ValueError):
        I.sealed(_with(fiche, **extra))


def test_a_fourth_field_stays_outside_the_whitelist(fiche):
    refusals = I.validate(_with(fiche, order="limit", tif="Gtc", rests="12h"))
    assert any("'rests'" in r for r in refusals)


@pytest.mark.parametrize("extra", [
    {"order": "limit", "tif": "Gtc"},
    {"order": "limit", "tif": "Gtc", "send_after": AFTER},
])
def test_a_prepared_sheet_is_read_back_whole_where_the_sheet_is_verified(fiche, extra):
    """The places that recompute the sheet's hash read the prepared fields too: a sealed prepared sheet is not
    refused as altered, and an altered prepared field is."""
    from openinterests.research.machine.l4 import rendering
    from openinterests.research.machine.execution import ExecutionRefusal
    proposee = {**I.sealed(_with(fiche, **extra)), "strategy_id": "momentum-breakout-swing"}
    shown = rendering._verifiee(proposee)
    assert shown["intention_id"] == fiche["intention_id"]
    with pytest.raises(ExecutionRefusal):
        rendering._verifiee({**proposee, "tif": "Ioc" if proposee["tif"] == "Gtc" else "Gtc"})
