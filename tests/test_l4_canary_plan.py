"""GELER LE PLAN DU CANARY — `docs/history/tranches/2026-09-17-geler-le-plan-du-canary.md`.

Fonctions de valeurs vers des valeurs, et un GO lu sur un vrai fichier.
"""
from __future__ import annotations

import json
from decimal import Decimal

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import canary_plan as CP

LU = "2026-09-17T10:00:00Z"
AVANT, PENDANT, APRES = (1789639200.0 - 1, 1789639200.0 + 60,
                         1789639200.0 + 3601)      # 2026-09-17T10:00:00Z


def _lecture(valeur, source="metaAndAssetCtxs"):
    return {"value": valeur, "read_at": LU, "source": source}


def _plan(**change):
    valeurs = dict(run="r1", network="testnet", account="0x" + "c2" * 20,
                   instrument="BTC", sz_decimals=5,
                   mark=_lecture(117000.0), taker_fee=_lecture(0.00045,
                                                               "barème"),
                   approver="policy:" + "a" * 64)
    valeurs.update(change)
    return CP.construire(**valeurs)


def _go(tmp_path, plan, **change):
    go = {"run": plan["run"], "plan_sha256": CP.empreinte(plan),
          "modules_sha256": CP.modules_digest(), "deposit_amount": 25,
          "not_before": "2026-09-17T10:00:00Z",
          "not_after": "2026-09-17T11:00:00Z"}
    go.update(change)
    chemin = tmp_path / "GO.json"
    chemin.write_text(json.dumps(go), encoding="utf-8")
    return chemin


# --- la dérivation

@pytest.mark.parametrize("prix,dec,attendu", [
    ("117000", 5, "0.00009"),      # 10,53 $ : 0,00008 ferait 9,36 $
    ("2000", 4, "0.0050"),         # 10 $ pile : le seuil est inclus
    ("3.3", 0, "4"),               # entier : 13,2 $
    ("0.999", 2, "10.02"),         # 10,00998 $
])
def test_the_quantity_is_the_smallest_step_reaching_ten_dollars(
        prix, dec, attendu):
    quantite = CP.quantite_minimale(Decimal(prix), dec)
    assert quantite == Decimal(attendu)
    assert quantite * Decimal(prix) >= 10
    assert (quantite - Decimal(1).scaleb(-dec)) * Decimal(prix) < 10


def test_the_capital_is_the_frozen_formula_rounded_up():
    # 10,53 × (1 + 0,0009 + 0,001) + 10,53 = 21,080007 → 22
    assert CP.capital_minimal(Decimal("10.53"), Decimal("0.00045")) == 22
    # 10 × 1,002 + 10 = 20,02 → 21 ; 5 × 1,001 + 5 = 10,005 → 11
    assert CP.capital_minimal(Decimal(10), Decimal("0.0005")) == 21
    assert CP.capital_minimal(Decimal(5), Decimal(0)) == 11
    assert CP.capital_minimal(Decimal(10), Decimal(0)) == 21
    # Exact à l'entier : 1000 × 2,001 = 2001, le coût de clôture compte.
    assert CP.capital_minimal(Decimal(1000), Decimal(0)) == 2001
    # Les frais comptent DEUX fois : 10 × 2,501 = 25,01 → 26 (et non 23).
    assert CP.capital_minimal(Decimal(10), Decimal("0.25")) == 26


def test_a_conforming_plan_carries_its_derivation_and_its_frozen_rules():
    plan = _plan()
    assert (plan["quantity"], plan["e_max"], plan["b_canary"]) == (
        "0.00009", "10.530000", 22)
    assert plan["strategy_id"] == "canary-r1" and plan["exploratory"] is True
    assert (plan["side"], plan["leverage"], plan["margin"]) == (
        "buy", 1, "cross")
    assert (plan["window_minutes"], plan["proposals_max"],
            plan["openings_max"], plan["round_trip_max_h"]) == (10, 3, 2, 24)
    assert plan["stop"]["pct"] == "0.02" and plan["cap_usd"] == 50
    assert plan["sequence"][0] == "armer" and "mise_a_plat" in plan["sequence"]
    assert plan["mark"] == _lecture(117000.0)
    assert len(CP.empreinte(plan)) == 64


def test_the_hash_moves_with_any_field():
    assert CP.empreinte(_plan()) == CP.empreinte(_plan())
    assert CP.empreinte(_plan()) != CP.empreinte(_plan(run="r2"))
    assert CP.empreinte(_plan()) != CP.empreinte(
        _plan(mark=_lecture(117000.0, "autre source")))


def test_above_the_cap_the_canary_is_not_executable():
    """Un pas de 1 BTC à 117 000 $ : 234 016 $ — aucun plan n'existe."""
    with pytest.raises(ExecutionRefusal, match="INEXÉCUTABLE sous plafond"):
        _plan(sz_decimals=0)
    # 25 × 1,0019 + 25 = 50,0475 → 51 : juste au-dessus
    with pytest.raises(ExecutionRefusal, match="INEXÉCUTABLE"):
        _plan(mark=_lecture(25.0), sz_decimals=0)
    # 24,9 × 2,0019 = 49,847… → 50 : le plafond est inclus
    assert _plan(mark=_lecture(24.9), sz_decimals=0)["b_canary"] == 50


@pytest.mark.parametrize("change,motif", [
    ({"network": "Testnet"}, "se déclare"),
    ({"network": None}, "se déclare"),
    ({"run": ""}, "run vide"),
    ({"account": None}, "account vide"),
    ({"instrument": ""}, "instrument vide"),
    ({"sz_decimals": 7}, "hors de 0..6"),
    ({"sz_decimals": -1}, "hors de 0..6"),
    ({"sz_decimals": True}, "hors de 0..6"),
    ({"approver": "vincent"}, "approbateur"),
    ({"approver": "policy:"}, "approbateur"),
    ({"approver": None}, "approbateur"),
    ({"network": "mainnet"}, "refus structurel"),
    ({"mark": _lecture(0)}, "prix de marque illisible"),
    ({"mark": _lecture(float("nan"))}, "prix de marque illisible"),
    ({"mark": {"value": 1.0, "read_at": LU}}, "n'est pas une lecture"),
    ({"mark": {"value": 1.0, "read_at": "2026-09-17", "source": "x"}},
     "illisible"),
    ({"taker_fee": _lecture(0.00045, "")}, "frais taker illisible"),
])
def test_an_unreadable_input_gives_no_plan(change, motif):
    with pytest.raises(ExecutionRefusal, match=motif):
        _plan(**change)


def test_a_mainnet_plan_needs_a_human_approver():
    plan = _plan(network="mainnet", approver="telegram:12345")
    assert plan["network"] == "mainnet"


def test_the_modules_digest_covers_the_l4_layer_and_what_it_borrows():
    digest = CP.modules_digest()
    assert "l4/canary_plan.py" in digest and "l4/approved_order.py" in digest
    assert {f"{n}" for n in CP.MODULES_L1_L3} <= set(digest)
    assert all(len(v) == 64 for v in digest.values())


# --- le feu vert

def test_a_conforming_go_opens_the_run(tmp_path):
    plan = _plan()
    lu = CP.lire_go(_go(tmp_path, plan), plan=plan, maintenant=PENDANT)
    assert lu["solde_attendu"] == 25 and lu["go"]["run"] == "r1"


def test_a_deposit_equal_to_the_derived_capital_is_enough(tmp_path):
    plan = _plan()
    assert CP.lire_go(_go(tmp_path, plan, deposit_amount=22), plan=plan,
                      maintenant=PENDANT)["solde_attendu"] == 22


def test_a_follow_up_run_deposits_nothing_and_declares_its_balance(tmp_path):
    plan = _plan()
    chemin = _go(tmp_path, plan, deposit_amount=0, previous_run="r0",
                 expected_balance=24.87)
    assert CP.lire_go(chemin, plan=plan,
                      maintenant=PENDANT)["solde_attendu"] == 24.87


@pytest.mark.parametrize("change,motif", [
    ({"plan_sha256": "0" * 64}, "empreinte du GO"),
    ({"modules_sha256": {}}, "autre code"),
    ({"run": "r2"}, "autre run"),
    ({"deposit_amount": 51}, "hors de 0..50"),
    ({"deposit_amount": -1}, "hors de 0..50"),
    ({"deposit_amount": True}, "hors de 0..50"),
    ({"deposit_amount": float("inf")}, "hors de 0..50"),
    ({"deposit_amount": "25"}, "hors de 0..50"),
    ({"deposit_amount": 21}, "sous B_canary"),
    ({"extra": 1}, "un champ de trop"),
    ({"not_before": "2026-09-17T11:00:00Z"}, "illisible ou vide"),
    ({"not_after": "demain"}, "illisible ou vide"),
    ({"not_after": "2026-9-17T11:00:00Z"}, "illisible ou vide"),
    ({"deposit_amount": float("nan")}, "hors de 0..50"),
    ({"previous_run": "r0"}, "un champ de trop"),
    ({"deposit_amount": 5, "previous_run": "r0", "expected_balance": 30},
     "run de suite"),
    ({"deposit_amount": 0, "previous_run": "r1", "expected_balance": 30},
     "run de suite"),
    ({"deposit_amount": 0, "previous_run": "", "expected_balance": 30},
     "run de suite"),
    ({"deposit_amount": 0, "previous_run": 3, "expected_balance": 30},
     "run de suite"),
    ({"deposit_amount": 0, "previous_run": "r0", "expected_balance": "30"},
     "run de suite"),
    ({"deposit_amount": 0, "previous_run": "r0", "expected_balance": 12},
     "sous B_canary"),
])
def test_a_divergent_go_refuses_the_run(tmp_path, change, motif):
    plan = _plan()
    with pytest.raises(ExecutionRefusal, match=motif):
        CP.lire_go(_go(tmp_path, plan, **change), plan=plan,
                   maintenant=PENDANT)


@pytest.mark.parametrize("maintenant", [AVANT, APRES])
def test_a_go_outside_its_window_refuses_the_run(tmp_path, maintenant):
    plan = _plan()
    with pytest.raises(ExecutionRefusal, match="hors de sa fenêtre"):
        CP.lire_go(_go(tmp_path, plan), plan=plan, maintenant=maintenant)
    assert CP.lire_go(_go(tmp_path, plan), plan=plan,
                      maintenant=1789639200.0)["solde_attendu"] == 25


@pytest.mark.parametrize("contenu", ["", "{", "[]", "null"])
def test_an_absent_or_unreadable_go_refuses_the_run(tmp_path, contenu):
    plan = _plan()
    with pytest.raises(ExecutionRefusal, match="GO absent ou illisible"):
        CP.lire_go(tmp_path / "absent.json", plan=plan, maintenant=PENDANT)
    chemin = tmp_path / "GO.json"
    chemin.write_text(contenu, encoding="utf-8")
    with pytest.raises(ExecutionRefusal):
        CP.lire_go(chemin, plan=plan, maintenant=PENDANT)
