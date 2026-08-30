"""LA POLITIQUE DE GESTION, EXTRAITE EN OBJET — phase 1a de la roadmap
(docs/PRODUIT-ROADMAP.md).

Pourquoi l'extraction : la phase 4 comparera des politiques de gestion
(prise partielle, trailing, cible fixe…) par rejeu apparié, et la phase 2
a montré que leur CLASSEMENT dépend de la friction. Tant que la gestion
vivait codée en dur dans la boucle de `replay.walk`, « comparer deux
politiques » voulait dire dupliquer le walk — le défaut des jumeaux, dans
l'instrument central. La politique devient un OBJET passé en argument ;
le walk reste l'unique fonction de résolution importée par le gate et
par le live (invariant 2 — rien ne bouge là).

`PolicyV1` est la gestion actuelle, à l'identique : BE — stop déplacé à
entry+0.1R sur une CLÔTURE 5m à/at-delà de entry+1R ; time-scratch —
sortie au marché si aucune clôture 5m ≥ entry+0.5R dans les 3 h (fenêtre
stricte : une clôture après un trou de données enjambant la deadline ne
peut pas annuler rétroactivement le scratch dû). Ordre intrabar figé :
stop, puis scratch, puis target, puis déplacement du BE. Le critère
d'acceptation de la phase 1a est la reproduction À L'OCTET PRÈS des
résultats existants sur les sessions archivées — test d'or capturé AVANT
le refactor (tests/fixtures/walk_golden_v1.json) et rejeu comparatif sur
le VPS (analysis/policy_regression.py).

L'ÉTAT PAR TRADE EST EXPLICITE, jamais caché dans l'instance : une même
politique rejoue des milliers de setups, et un état d'instance qui fuit
d'un trade au suivant serait un défaut indétectable par un test unitaire
sur un seul setup.
"""
from __future__ import annotations

#: The experimental management constants (INTRADAY-V2-SPEC rounds 1-2).
#: Historically lived in replay.py; replay re-exports them so existing
#: imports keep working.
MGMT = {"be_r": 1.0, "be_offset_r": 0.1, "scratch_h": 3, "scratch_min_r": 0.5}


class PolicyV1:
    """The intraday-2.0 management, byte-for-byte.

    `mgmt` keeps the exact override semantics the dict form had —
    `{**MGMT, **(mgmt or {})}`, where `be_r`/`scratch_h` set to None
    DISABLE the rule (the unmanaged counterfactual the assumption audit
    and veto22 compare against). `walk(mgmt=...)` still works and builds
    exactly this object; new callers pass `policy=` directly.
    """

    name = "policy-v1"

    def __init__(self, mgmt: "dict | None" = None):
        self.m = {**MGMT, **(mgmt or {})}

    def open(self, t0: int) -> dict:
        """Per-trade state, at the fill."""
        m = self.m
        return {"be_moved": False, "reached_min": False,
                "deadline": (t0 + m["scratch_h"] * 3600
                             if m.get("scratch_h") is not None
                             else float("inf"))}

    def note_close(self, st: dict, r_close: float, end: int) -> None:
        """Every 5m close, BEFORE the exit checks — the strict window:
        only a close inside the deadline can pay the scratch debt."""
        if r_close >= self.m["scratch_min_r"] and end <= st["deadline"]:
            st["reached_min"] = True

    def stop_kind(self, st: dict) -> str:
        """What a stop hit is called once the policy may have moved it."""
        return "be" if st["be_moved"] else "stop"

    def scratch_due(self, st: dict, end: int) -> bool:
        return not st["reached_min"] and end >= st["deadline"]

    def stop_offset_r(self, st: dict, r_close: float) -> "float | None":
        """R-offset of a new stop from entry after this close, or None.
        Checked AFTER the target — the intrabar order is the contract."""
        if not st["be_moved"] and self.m.get("be_r") is not None \
                and r_close >= self.m["be_r"]:
            st["be_moved"] = True
            return self.m["be_offset_r"]
        return None
