"""CRITERION ROLES (swing product mandate, lot 6a): a NEW version may give each criterion a role — `context`,
`trigger` or `abstain` — in the event/condition table's own terms (`roles`): a trigger is an event, context and
abstain are conditions. A version without roles reads and fingerprints exactly as before; the evaluation is
unchanged, every criterion must pass. An abstain criterion is WRITTEN AS THE CRITERION THAT MUST PASS — « abstains
when ADX 14 · 1D over 25 » is stored `m.adx · 1D · below 25` (docs/strategies/README.md) — so passing means « not in
the abstention condition »; failing, it blocks the recommendation and its reason says it abstains."""
from __future__ import annotations

import copy

import pytest

from openinterests.research.strategies import document as doc, evaluate as ev, momentum, roles
from tests.test_strategies_evaluate import crit, reading

#: Momentum v6's fingerprint, as the production store and every v6 recommendation hold it (2026-10-14)
V6_SHA = "5347708599bade8cf3ceff5204b71999ae2a888cc229d973684a7aaf5ea3edef"
#: Momentum v6 re-expressed with roles: its filters as context, A-B-C the trigger, its three ceilings abstentions
V6_ROLES = ("context", "context", "context", "context", "trigger", "abstain", "abstain", "context", "abstain")


def with_roles(d, rs=V6_ROLES):
    d = copy.deepcopy(d)
    for c, r in zip(d["selection"]["criteria"], rs):
        c["role"] = r
    return d


def test_an_existing_version_keeps_its_fingerprint_and_has_no_role():
    assert doc.fingerprint(momentum.version(6)) == V6_SHA
    assert not any("role" in c for v in momentum.versions() for c in v["selection"]["criteria"])
    assert all(roles.declared(c) is None for c in momentum.version(6)["selection"]["criteria"])


def test_a_new_version_with_roles_conforms_and_is_a_new_fingerprint():
    v7 = with_roles(momentum.version(6))
    assert doc.validate(v7) == [] and doc.fingerprint(v7) != V6_SHA
    assert [roles.declared(c) for c in v7["selection"]["criteria"]] == list(V6_ROLES)


@pytest.mark.parametrize("index, role, said", [
    (4, "context", "$.selection.criteria[4].role: 'context' not in ['trigger']"),       # A-B-C is an event
    (2, "trigger", "$.selection.criteria[2].role: 'trigger' not in ['context', 'abstain']"),
    (0, "abstain", "$.selection.criteria[0].role: 'abstain' not in ['context']"),       # a close vs its EMA: not exact
    (1, "abstain", "$.selection.criteria[1].role: 'abstain' not in ['context']"),       # « between »: no single complement
    (7, "abstain", "$.selection.criteria[7].role: 'abstain' not in ['context']"),       # « rising »: no exact complement
    (2, "veto", "$.selection.criteria[2].role: 'veto' not in ['context', 'abstain']")])
def test_a_role_must_fit_the_criterion_s_kind(index, role, said):
    v7 = with_roles(momentum.version(6))
    v7["selection"]["criteria"][index]["role"] = role
    assert said in doc.validate(v7)


def test_roles_are_all_or_none():
    v7 = with_roles(momentum.version(6))
    del v7["selection"]["criteria"][3]["role"]
    assert "$.selection.criteria[3].role: every criterion of a version with roles has one" in doc.validate(v7)


def test_fill_gives_each_criterion_without_a_role_its_default_once_one_has_a_role():
    cs = copy.deepcopy(momentum.version(6)["selection"]["criteria"])
    assert roles.fill(copy.deepcopy(cs)) == cs                                # no role anywhere: untouched
    cs[5]["role"] = "abstain"
    cs[7]["role"] = "abstain"                                                  # not allowed on « rising »
    got = [c["role"] for c in roles.fill(cs)]
    assert got == ["context"] * 4 + ["trigger", "abstain", "context", "context", "context"]


def _adx_only(below: str) -> dict:
    d = copy.deepcopy(momentum.version(6))
    d["selection"]["criteria"] = [crit("daily.adx", "below", below, n="14")]
    return d


def test_an_abstain_criterion_in_its_abstention_condition_blocks_with_a_readable_reason():
    """ADX 14 Daily stored « below 20 »: the reading's ADX is above it — the strategy abstains."""
    assert float(ev.judge(crit("daily.adx", "above", "0", n="14"), reading()).value) > 20
    before = ev.evaluate(_adx_only("20"), reading())
    out = ev.evaluate(with_roles(_adx_only("20"), ("abstain",)), reading())
    assert not out["selected"] and out["first"].state == ev.FAIL == before["first"].state
    assert before["first"].reason == "ADX ≤ 20"                                 # without a role: as before
    assert out["first"].reason == "abstains · ADX D ≥ 20"
    out = ev.evaluate(with_roles(_adx_only("99"), ("abstain",)), reading())
    assert out["selected"] and out["first"] is None                             # not in the condition: passes


def test_an_abstain_criterion_undecidable_blocks_as_unknown_never_as_a_pass():
    out = ev.evaluate(with_roles(_adx_only("20"), ("abstain",)), reading(daily="daily history incomplete"))
    assert not out["selected"] and out["first"].state == ev.UNDECIDABLE
    assert out["first"].reason == "daily history incomplete"


@pytest.mark.parametrize("c, said", [
    (crit("daily.adx", "above", "22", n="14"), "ADX D ≤ 22"),
    (crit("4h.change_24h", "at_most", "0.30"), "Δ 24h > +30 %"),
    (crit("ctx.funding", "below", "0.0001"), "Funding ≥ 0.01 %/h"),
    (crit("m.change", "at_least", "-0.12", window="24h"), "Δ 24h < −12 %"),
    (crit("m.adx", "below", "25", window="1D"), "ADX D ≥ 25"),
    (crit("m.funding", "below", "0.0003", window="24h avg"), "Funding 24h avg ≥ 0.03 %/h")])
def test_an_abstention_reads_as_the_exact_complement_of_what_is_stored(c, said):
    from openinterests.research.strategies import trade_top
    assert "abstain" in roles.allowed(c) and trade_top.abstains_when(c) == said
    assert roles.flip(roles.flip(c)) == c                                       # the author's form ↔ the stored one


@pytest.mark.parametrize("c", [
    crit("m.change", "between", "-0.12", "0.12", window="24h"), crit("m.close_vs_ema", "closes_above", n="200", window="1D"),
    crit("m.ema_vs_ema", "fast_above", fast="21", slow="50", window="1D"), crit("ctx.oi_vs_72h", "rising")])
def test_no_abstention_without_an_exact_complement_in_the_catalogue(c):
    assert roles.allowed(c) == ("context",)
