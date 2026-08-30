#!/usr/bin/env python3
"""PHASE 1a — LA PREUVE SUR LES SESSIONS ARCHIVÉES, à l'octet près.

Le critère de la roadmap : « la politique actuelle devient PolicyV1 et
reproduit les résultats existants à l'octet près sur les 131 sessions ».
Le test d'or (tests/test_policy_v1.py) le prouve sur une batterie
synthétique ; ce script le prouve sur les VRAIES sessions, là où elles
vivent (le cache data/binance_5m.jsonl du VPS — ce conteneur de dev est
géo-bloqué et n'a pas les données).

MÉTHODE — rien n'est ré-implémenté (clause du 2026-08-15 : une lecture
dérivée REJOUE la fonction de production) :
  * les sessions viennent de `load_days` + `build_states21`, les setups
    des DÉTECTEURS de veto22 — la chaîne exacte du gate ;
  * l'ANCIEN walk est extrait de git (`git show PRE_POLICY_SHA:…`), pas
    recopié : le comparateur exécute le vrai code d'avant le refactor ;
  * chaque setup est rejoué 3 fois par variante de gestion — ancien
    walk(mgmt), nouveau walk(mgmt), nouveau walk(policy=PolicyV1(mgmt)) —
    et les trois sorties sont comparées par sérialisation JSON triée :
    l'octet près, pas une tolérance flottante.

SORTIE (principe de preuve : affirmation → observable → preuve →
horodatage) : le nombre de sessions, de setups et de comparaisons, le
sha256 du cache rejoué, zéro écart, l'horodatage UTC. Tout écart est
listé et le script sort en 1.

Lecture seule : ne fetch jamais, n'écrit rien. Usage (VPS) :
    PYTHONPATH=src ./.venv/bin/python analysis/policy_regression.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

REPO = Path(__file__).resolve().parent.parent

#: Le dernier commit AVANT le refactor PolicyV1 — le merge de la phase 0.
#: C'est ce replay.py-là que le comparateur exécute comme référence.
PRE_POLICY_SHA = "02e6a29181fae10ff653cfb783cba28551d8edcc"

#: Les variantes de gestion rejouées par setup : la forme du gate
#: (UNMANAGED), la forme produit (défauts), et les deux demi-règles.
MGMT_VARIANTS = (
    ("unmanaged", {"be_r": None, "scratch_h": None}),
    ("default", None),
    ("be-only", {"scratch_h": None}),
    ("scratch-only", {"be_r": None}),
)


def load_old_walk():
    """Le walk PRÉ-refactor, exécuté depuis git — jamais recopié."""
    out = subprocess.run(
        ["git", "show", f"{PRE_POLICY_SHA}:src/openinterests/intraday/replay.py"],
        cwd=REPO, capture_output=True, text=True, check=True)
    with tempfile.NamedTemporaryFile("w", suffix="_replay_old.py",
                                     delete=False) as fh:
        fh.write(out.stdout)
        path = fh.name
    spec = importlib.util.spec_from_file_location("replay_pre_policy", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.walk


def main() -> int:
    from openinterests.intraday.replay import walk as new_walk
    from openinterests.intraday.policy import PolicyV1
    from openinterests.intraday.context import build_states21
    from intraday_gate import load_days
    import veto22

    cache = REPO / "data" / "binance_5m.jsonl"
    if not cache.exists():
        print(f"policy_regression: {cache} absent — ce script tourne sur "
              "le VPS, où les sessions vivent. Rien à conclure ici.")
        return 1
    sha = hashlib.sha256(cache.read_bytes()).hexdigest()
    old_walk = load_old_walk()
    days = load_days(cache)
    states = build_states21(days)
    keys = sorted(states)

    setups = []
    for day in keys:
        candles = days[day]
        st = states[day]
        for fam, detect in sorted(veto22.DETECTORS.items()):
            for s in detect(candles, st):
                setups.append((fam, s, candles))

    diffs = []
    comparisons = 0
    for fam, s, tape in setups:
        for label, mgmt in MGMT_VARIANTS:
            want = json.dumps(old_walk(s, tape, s["expiry_ts"], mgmt=mgmt),
                              sort_keys=True)
            got_m = json.dumps(new_walk(s, tape, s["expiry_ts"], mgmt=mgmt),
                               sort_keys=True)
            got_p = json.dumps(new_walk(s, tape, s["expiry_ts"],
                                        policy=PolicyV1(mgmt)),
                               sort_keys=True)
            comparisons += 2
            if got_m != want or got_p != want:
                diffs.append((fam, label, s.get("ts"), want, got_m, got_p))

    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(f"# PolicyV1 regression — {stamp}")
    print(f"cache: {cache.name} sha256 {sha}")
    print(f"référence: walk de {PRE_POLICY_SHA[:12]} (extrait de git)")
    print(f"sessions: {len(keys)} · setups: {len(setups)} · "
          f"comparaisons: {comparisons}")
    if diffs:
        print(f"ÉCARTS: {len(diffs)} — le refactor NE reproduit PAS "
              "l'existant")
        for fam, label, ts, want, got_m, got_p in diffs[:20]:
            print(f"  {fam} · {label} · ts={ts}\n    ancien: {want}\n"
                  f"    mgmt:   {got_m}\n    policy: {got_p}")
        return 1
    print("ÉCARTS: 0 — PolicyV1 reproduit l'existant à l'octet près "
          "(critère 1a atteint sur ces sessions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
