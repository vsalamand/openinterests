"""PAPER IS ISOLATED FROM EVERY REAL ORDER PATH — proven, not assumed.

1. A paper fiche, proposed, APPROVED AND PUBLISHED in the shared registries,
   is refused by the real order boundary (`ApprovedOrderRunner.envoyer`)
   before any effect: no `consommée`, no signer asked for, no transport
   touched — even when the transport claims to be `paper` itself, which is
   exactly what the network comparison alone would let through.
2. The paper package imports no order transport, no wiring, no SDK and no
   writer of the decisions journal.
3. The pilot refuses to run next to anything that names a key.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import approved_order as AO
from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4.approval_click import DECISION_APPROUVEE
from openinterests.research.machine.l4.deciding import Decideur
from openinterests.research.machine.l4.intention import sealed
from openinterests.research.machine.l4.proposal import Proposer
from openinterests.simulation import derive as dv
from openinterests.research.paper.model import L4_STRATEGY, driver, utc
from openinterests.simulation.pilot import PilotRefusal, refuse_keys

T = 1_790_078_460
PAPIER = Path(__file__).resolve().parents[1] / "src/openinterests/research/paper"
#: THE PAPER MODULES MOVED BY THE CODE ORGANISATION'S STEP 2 (`docs/machine/ORG-STEP-2.md`): still the paper
#: package's, still guarded
MOVED = [*sorted((PAPIER.parents[1] / "simulation").glob("*.py")), PAPIER.parents[1] / "market" / "hl_info.py",
         #: and its dashboard, moved to `app/` by step 3 (`docs/machine/ORG-STEP-3.md`); its pilot is `simulation/`'s
         PAPIER.parents[1] / "app" / "dashboard.py"]


class Espion:
    """A transport that only answers its two identity fields. Any other use —
    a signer, an order, a snapshot — is recorded and fails the scene."""

    def __init__(self, network):
        self.network = network
        self.account_address = "paper — no order account, no key"
        self.appels = []

    def __getattr__(self, nom):
        self.__dict__.setdefault("appels", []).append(nom)
        raise AssertionError(f"the real order path touched the transport: {nom}")


def _accord_papier(tmp_path):
    intentions = tmp_path / "approval/intentions.jsonl"
    decisions = tmp_path / "approval/decisions.jsonl"
    execution = tmp_path / "paper/execution-paper.jsonl"
    execution.parent.mkdir(parents=True)
    execution.touch()
    sig = {"n": 7, "side": 1, "close_ref": "100000", "expires": T + 3600,
           "reason": "EMA 20 crossed above EMA 50 · 1h close 100 000",
           "driver": driver()}
    fiche = sealed(dv.fiche_of(sig, now_ts=T, fees=None))
    proposeur = Proposer(intentions, strategy_id=L4_STRATEGY)
    proposee = proposeur.propose(fiche, boundary=7, message_id=11)
    proposeur.close()
    decideur = Decideur(decisions, now=lambda: utc(T + 60))
    decideur.enregistrer({"verdict": DECISION_APPROUVEE, "proposition": proposee})
    decideur.close()
    return intentions, decisions, execution, proposee


@pytest.mark.parametrize("reseau", ["paper", "mainnet", "testnet"])
def test_a_paper_fiche_is_refused_by_the_real_order_boundary_before_any_effect(
        tmp_path, reseau):
    intentions, decisions, execution, proposee = _accord_papier(tmp_path)
    avant = intentions.read_bytes()
    espion = Espion(reseau)
    runner = AO.ApprovedOrderRunner(intentions, decisions_path=decisions,
                                    journal_path=execution, transport=espion,
                                    now=lambda: utc(T + 120))
    try:
        with pytest.raises(ExecutionRefusal, match="fiche paper"):
            runner.envoyer(proposee["intention_id"], boundary=7)
    finally:
        runner.close()
    assert intentions.read_bytes() == avant
    assert espion.appels == []
    assert execution.read_bytes() == b""


def test_the_same_approval_is_consumable_for_paper_only(tmp_path):
    """The guard is what refuses: the approval itself is valid and
    consumable — the pilot consumes it, the order boundary never does."""
    from openinterests.research.machine.l4.consumable import juger
    intentions, decisions, _execution, proposee = _accord_papier(tmp_path)
    verdict = juger(registry.read(intentions), registry.read(decisions),
                    proposee["intention_id"], utc(T + 120))
    assert verdict["consommable"] is True


INTERDITS = ("hl_transport", "wiring", "hyperliquid", "eth_account",
             "approved_order", "deciding", "publication", "canary",
             "probe", "safety", "recovery", "control_tower")


def test_the_paper_package_imports_no_order_path_and_no_decision_writer():
    for fichier in [*sorted(PAPIER.glob("*.py")), *MOVED]:
        arbre = ast.parse(fichier.read_text())
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.ImportFrom):
                noms = [noeud.module or ""] + [a.name for a in noeud.names]
            elif isinstance(noeud, ast.Import):
                noms = [a.name for a in noeud.names]
            else:
                continue
            for nom in noms:
                assert not any(x in nom for x in INTERDITS), (fichier.name, nom)
                assert nom != "Recorder", (fichier.name, nom)


def test_the_pilot_refuses_to_run_next_to_a_key():
    refuse_keys({"OI_TG_TOKEN_AGENT": "x", "OI_PAPER_ACCOUNT": "0xabc",
                 "PATH": "/usr/bin"})
    for nom in ("HL_AGENT_KEY_MAINNET", "OI_PRIVATE_KEY", "WALLET_SECRET"):
        with pytest.raises(PilotRefusal, match="never runs next to a key"):
            refuse_keys({nom: "…"})
