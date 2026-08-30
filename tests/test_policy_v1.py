"""PHASE 1a DE LA ROADMAP — la gestion extraite en objet politique.

Le critère est celui du document : `PolicyV1` reproduit les résultats
existants À L'OCTET PRÈS, et le test de non-régression a été écrit AVANT
le refactor — `tests/fixtures/walk_golden_v1.json` a été capturé en
exécutant le walk PRÉ-refactor (commit 02e6a29) sur la batterie
ci-dessous, puis committé tel quel. La batterie est régénérée ici depuis
le même seed : si le walk refactoré diverge d'un seul octet sur un seul
cas, ce fichier échoue. Le pendant sur données réelles (les sessions
archivées du VPS) est `analysis/policy_regression.py`.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from openinterests.intraday.policy import MGMT, PolicyV1
from openinterests.intraday.replay import walk

REPO = Path(__file__).resolve().parent.parent
GOLDEN = REPO / "tests" / "fixtures" / "walk_golden_v1.json"
SPAN = 300


def battery():
    """La batterie du fixture, régénérée à l'identique (même seed).

    Couverture mesurée à la capture : stop 102 · target 30 · scratch 23 ·
    be 7 · expiry 6 · open 23 — les six issues du walk, plus les règles
    désactivées (contrefactuel non géré), le trou de données enjambant la
    deadline du scratch, et le refus du risque nul.
    """
    rng = random.Random(20260830)
    cases = []
    mgmts = [None,
             {"be_r": None, "scratch_h": None},           # UNMANAGED
             {"be_r": 1.0, "scratch_h": None},
             {"be_r": None, "scratch_h": 3},
             {"be_r": 0.5, "be_offset_r": 0.0},
             {"scratch_min_r": 0.2, "scratch_h": 1}]
    for i in range(160):
        t0 = 1_756_000_000 + i * 7200
        direction = "long" if rng.random() < 0.5 else "short"
        entry = round(rng.uniform(50, 150), 2)
        risk = round(rng.uniform(0.5, 5.0), 2)
        sign = 1 if direction == "long" else -1
        stop = round(entry - sign * risk, 2)
        target = round(entry + sign * risk * rng.uniform(0.8, 3.5), 2)
        n = rng.randint(0, 90)
        candles, px = [], entry
        gap_at = rng.randint(10, 80) if rng.random() < 0.2 else None
        t = t0
        for k in range(n):
            if gap_at is not None and k == gap_at:
                t += SPAN * rng.randint(2, 40)
            o = px
            drift = rng.uniform(-0.9, 0.95) * risk * 0.6
            c = round(o + drift, 4)
            h = round(max(o, c) + rng.uniform(0, risk * 0.7), 4)
            lo = round(min(o, c) - rng.uniform(0, risk * 0.7), 4)
            candles.append({"t": t, "o": o, "h": h, "l": lo, "c": c})
            px = c
            t += SPAN
        expiry = t0 + rng.choice([3600, 4 * 3600, 12 * 3600,
                                  n * SPAN + SPAN, n * SPAN + 50 * SPAN])
        setup = {"direction": direction, "ts": t0, "entry": entry,
                 "stop": stop, "target": target}
        cases.append((setup, candles, expiry, mgmts[i % len(mgmts)]))
    for i in range(30):
        t0 = 1_757_000_000 + i * 7200
        direction = "long" if i % 2 else "short"
        sign = 1 if direction == "long" else -1
        entry, risk = 100.0, 10.0
        stop = round(entry - sign * risk, 2)
        target = round(entry + sign * risk * 2, 2)
        candles, px, t = [], entry, t0
        gap_at = 30 if i % 5 == 0 else None
        for k in range(60):
            if gap_at is not None and k == gap_at:
                t += SPAN * 48
            o = px
            c = round(o + rng.uniform(-0.4, 0.42), 4)
            h = round(max(o, c) + rng.uniform(0, 0.3), 4)
            lo = round(min(o, c) - rng.uniform(0, 0.3), 4)
            candles.append({"t": t, "o": o, "h": h, "l": lo, "c": c})
            px = c
            t += SPAN
        mgmt = [None, {"scratch_h": 1}, {"be_r": None},
                {"scratch_min_r": 0.01}][i % 4]
        cases.append(({"direction": direction, "ts": t0, "entry": entry,
                       "stop": stop, "target": target}, candles,
                      t0 + 12 * 3600, mgmt))
    cases.append(({"direction": "long", "ts": 0, "entry": 100.0,
                   "stop": 100.0, "target": 110.0}, [], 3600, None))
    return cases


def test_policy_v1_reproduces_the_pre_refactor_walk_byte_for_byte():
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    cases = battery()
    assert len(golden) == len(cases) == 191
    for i, ((setup, candles, expiry, mgmt), want) in \
            enumerate(zip(cases, golden)):
        got_mgmt = walk(setup, candles, expiry, mgmt=mgmt)
        got_pol = walk(setup, candles, expiry, policy=PolicyV1(mgmt))
        # à l'octet près : la comparaison passe par la sérialisation,
        # pas par une égalité flottante tolérante
        assert json.dumps(got_mgmt, sort_keys=True) \
            == json.dumps(want, sort_keys=True), f"case {i} (mgmt path)"
        assert json.dumps(got_pol, sort_keys=True) \
            == json.dumps(want, sort_keys=True), f"case {i} (policy path)"


def test_the_golden_covers_every_exit_kind():
    """Un test d'or qui ne visite jamais une branche ne la protège pas.
    Les six issues (et le cas ouvert) sont présentes dans le fixture —
    si une refonte de la batterie les perd, ce test le dit."""
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    kinds = {(r["exit_kind"] if r else "open") for r in golden}
    assert kinds == {"stop", "be", "scratch", "target", "expiry", "open"}


def test_policy_state_never_leaks_between_trades():
    """Une même instance rejoue des milliers de setups : l'état par trade
    vit dans `open()`, jamais dans l'instance. Un BE déclenché sur un
    trade ne doit pas exister au suivant."""
    pol = PolicyV1()
    st1 = pol.open(0)
    assert pol.stop_offset_r(st1, 1.5) == MGMT["be_offset_r"]
    assert st1["be_moved"] is True
    st2 = pol.open(0)
    assert st2["be_moved"] is False and pol.stop_kind(st2) == "stop"
    assert pol.stop_kind(st1) == "be"


def test_disabled_rules_still_disable():
    """Le contrat du contrefactuel non géré (veto22.UNMANAGED) : be_r ou
    scratch_h à None DÉSACTIVE la règle, comme la forme dict le faisait."""
    pol = PolicyV1({"be_r": None, "scratch_h": None})
    st = pol.open(1000)
    assert st["deadline"] == float("inf")
    assert pol.stop_offset_r(st, 99.0) is None
    assert pol.scratch_due(st, 10 ** 12) is False


def test_the_one_walk_stays_imported_by_gate_and_live():
    """Invariant 2 de la roadmap, épinglé : le gate (veto22) et le
    résolveur live importent LA MÊME fonction, et le walk ne porte aucune
    branche conditionnelle sur le mode."""
    veto = (REPO / "analysis" / "veto22.py").read_text(encoding="utf-8")
    resolver = (REPO / "src" / "openinterests" / "cards" /
                "resolver.py").read_text(encoding="utf-8")
    assert "from openinterests.intraday.replay import walk" in veto
    assert "from openinterests.intraday.replay import walk" in resolver
    replay = (REPO / "src" / "openinterests" / "intraday" /
              "replay.py").read_text(encoding="utf-8")
    for word in ("is_shadow", "OI_SHADOW", "mode", "live", "gate"):
        assert f'"{word}"' not in replay.split('"""', 2)[2], word
