#!/usr/bin/env python3
"""LA CALIBRATION PAR AXE — exploratoire, recalibrée chaque dimanche.

    PYTHONPATH=src ./.venv/bin/python analysis/axis_calibration.py

PHASE 3 (docs/PLAN-FINIR.md), sous l'arbitrage de Vincent (2026-08-16 :
*« ok avec ta proposition de calibrer maintenant et recalibrer chaque
semaine »*) et les verrous du comex du même jour (4 voix sur 4,
docs/consult/2026-08-16-weekly-cadence-phase3-answers.md).

CE QUE C'EST : la règle de sélection actuelle (6 axes, part de 4/6,
veto de structure) a été CHOISIE, jamais mesurée. Ce script mesure —
axe par axe, en R/trade net de frictions — ce que chaque axe ordonne
réellement sur le groupe test résolu. C'est un INSTRUMENT DE LECTURE
SANS DROIT D'ACTION : aucune règle n'en sort directement. Une règle
candidate ne naît qu'en s'inscrivant au registre
(`docs/PREREGISTRATIONS.jsonl`), jugée sur cartes postérieures — et un
seul candidat actif à la fois.

CE QU'IL REFUSE, ET C'EST LA CONDITION DU COMEX :

- **Jamais de poids ajustés.** Sous N < 40 par axe, ajuster des poids
  sur ~15 cartes est du sur-ajustement garanti (Claude, 3/5 : «
  interdiction explicite »). Ce script ne calcule que des CONTRÔLES DE
  SIGNE : R moyen côté favorable contre côté hostile, avec un IC
  bootstrap déterministe. Il n'existe aucun chemin de code qui produise
  un poids.
- **Le set est SCELLÉ.** Chaque rapport porte la date de coupure et le
  hash du journal lu — la lecture est vérifiable après coup, et
  l'étanchéité avec un futur jugement out-of-sample est assertable
  (`max(ts_calibration) < min(ts_jugement)` vit dans `prereg.eligible`,
  déjà testé).
- **La multiplicité se paie.** Les six axes sont six regards, facturés
  au dénominateur partagé (`analysis/denominator.py`) le jour où cette
  calibration est entrée en service.

L'uplift (différence de moyennes) est invariant à la friction — la
constante s'annule — mais les moyennes affichées sont NETTES
(FRICTION_R importée, jamais recopiée), parce que la métrique déclarée
au registre est le R/trade net.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.intraday.replay import FRICTION_R      # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "r_attribution", REPO / "analysis" / "r_attribution.py")
ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ra)

#: Répétitions du bootstrap, et sa graine — DÉTERMINISTE : deux
#: exécutions sur le même journal rendent le même IC, sinon la lecture
#: dominicale n'est pas rejouable.
BOOT_N = 2000
BOOT_SEED = 0

#: Quantiles de l'intervalle rendu (IC 95 %).
CI_LO, CI_HI = 0.025, 0.975


def rows_for_calibration(path: Path) -> list:
    """Le groupe test résolu portant ses axes — la population déclarée.

    `emitted_arm == "raw"` : le groupe test brut, jamais les doublons ni
    le groupe contrôle. Une carte sans axes journalisés est écartée (la
    règle n'est pas rejouable sans eux — même exclusion que le
    registre) ; une carte gamma-bloquée n'a pas d'axes, donc sort ici
    aussi, ce qui est le bon dénominateur : elle n'a jamais été jugée.
    """
    rows = ra.load_rows(path, extra={"sel_score": "sel_score",
                                     "sel_axes": "sel_axes"})
    return [r for r in rows
            if r.get("arm") == "raw"
            and isinstance(r.get("sel_axes"), dict)
            and r.get("r") is not None]


def _mean(xs: list) -> "float | None":
    return (sum(xs) / len(xs)) if xs else None


def _bootstrap_ci(true_side: list, false_side: list,
                  n: int = BOOT_N, seed: int = BOOT_SEED) -> tuple:
    """IC 95 % de l'uplift (différence de moyennes), par rééchantillon.

    Graine fixe : la lecture est un artefact rejouable, pas un tirage.
    """
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        t = [rng.choice(true_side) for _ in true_side]
        f = [rng.choice(false_side) for _ in false_side]
        diffs.append(_mean(t) - _mean(f))
    diffs.sort()
    return (diffs[int(CI_LO * n)], diffs[int(min(CI_HI * n, n - 1))])


def calibrate(rows: list) -> dict:
    """{axe: {n_true, n_false, mean_true_net, mean_false_net, uplift,
    ci_lo, ci_hi, readable}} — des contrôles de signe, rien d'autre.

    Un axe est LISIBLE quand ses deux côtés portent au moins
    `LINK_MIN_N` résolutions — le même plancher que la chaîne du R,
    jamais un plancher propre à ce script.
    """
    axes = sorted({k for r in rows for k in (r.get("sel_axes") or {})})
    out = {}
    for axis in axes:
        true_side = [r["r"] for r in rows
                     if (r.get("sel_axes") or {}).get(axis) is True]
        false_side = [r["r"] for r in rows
                      if (r.get("sel_axes") or {}).get(axis) is False]
        entry = {"n_true": len(true_side), "n_false": len(false_side),
                 "mean_true_net": (None if not true_side
                                   else _mean(true_side) - FRICTION_R),
                 "mean_false_net": (None if not false_side
                                    else _mean(false_side) - FRICTION_R),
                 "uplift": None, "ci_lo": None, "ci_hi": None,
                 "readable": (len(true_side) >= ra.LINK_MIN_N
                              and len(false_side) >= ra.LINK_MIN_N)}
        if true_side and false_side:
            entry["uplift"] = _mean(true_side) - _mean(false_side)
            entry["ci_lo"], entry["ci_hi"] = _bootstrap_ci(true_side,
                                                           false_side)
        out[axis] = entry
    return out


def _fmt(v) -> str:
    return "—" if v is None else f"{v:+.3f}"


def render(result: dict, rows_n: int, today: str, seal: str) -> str:
    lines = [
        "# Calibration par axe — EXPLORATOIRE",
        "",
        "**Ce rapport ne décide rien.** C'est un instrument de lecture "
        "sans droit d'action : une règle candidate ne naît qu'en "
        "s'inscrivant au registre, jugée sur cartes postérieures, un "
        "seul candidat actif à la fois (comex 2026-08-16, 4/4).",
        "",
        f"Set scellé : coupure **{today}**, {rows_n} cartes du groupe "
        f"test portant leurs axes, journal sha256 `{seal}`.",
        "",
        "| axe | n vrai | n faux | R net (vrai) | R net (faux) | uplift "
        "| IC 95 % | lecture |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for axis, e in result.items():
        ci = ("—" if e["ci_lo"] is None
              else f"[{e['ci_lo']:+.2f}, {e['ci_hi']:+.2f}]")
        status = ("lisible" if e["readable"] else
                  f"**pas une lecture** (n < {ra.LINK_MIN_N} par côté)")
        lines.append(
            f"| {axis} | {e['n_true']} | {e['n_false']} | "
            f"{_fmt(e['mean_true_net'])} | {_fmt(e['mean_false_net'])} | "
            f"{_fmt(e['uplift'])} | {ci} | {status} |")
    lines += [
        "",
        f"Moyennes NETTES de friction ({FRICTION_R:.2f}R, importée) ; "
        "l'uplift est invariant à la friction. Aucun poids n'est ajusté "
        "— des contrôles de signe, c'est la condition du comex sous "
        "N < 40 par axe. Les six regards sont facturés au dénominateur "
        "partagé (analysis/denominator.py).",
    ]
    return "\n".join(lines) + "\n"


def report_path(briefs_dir, today: str) -> Path:
    return Path(briefs_dir) / f"{today}-calibration.md"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--journal", default="data/filtered_cards.jsonl")
    ap.add_argument("--briefs", default=str(REPO / "briefs"))
    ap.add_argument("--today", default=None)
    a = ap.parse_args(argv)
    today = a.today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    jp = Path(a.journal)
    if not jp.is_absolute():
        jp = REPO / jp
    seal = (hashlib.sha256(jp.read_bytes()).hexdigest()[:16]
            if jp.exists() else "absent")
    rows = rows_for_calibration(jp)
    text = render(calibrate(rows), len(rows), today, seal)
    print(text)
    try:
        path = report_path(a.briefs, today)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"écrit : {path}")
    except OSError as e:  # noqa: BLE001
        print(f"!! rapport NON écrit ({type(e).__name__}: {e})")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
