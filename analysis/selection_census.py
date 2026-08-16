#!/usr/bin/env python3
"""Le recensement de l'étape 4 — POURQUOI zéro carte sélectionnée.

    PYTHONPATH=src ./.venv/bin/python analysis/selection_census.py \
        --journal data/filtered_cards.jsonl

Comex du 2026-08-16 (4 voix sur 4, docs/consult/2026-08-16-next-after-
measure-first-answers.md) : le fait alarmant de la première lecture
d'étape 7 n'est pas les trois étapes non mesurées, c'est **la sélection
à zéro carte** contre un plancher de 8 par côté. La première réponse
convergée : journaliser la raison de rejet de chaque carte candidate —
une lecture pure sur les journaux existants — et instrumenter
l'indépendance des fills AVANT tout ajout d'instrument.

DEUX RÈGLES STRUCTURELLES, héritées des incidents qui les ont payées :

* **La règle est REJOUÉE, jamais réimplémentée** (2026-08-15, le
  −0.432R retiré en une heure) : `select_verdict` est importée de
  `detect22` et appelée sur les axes que chaque carte `raw` porte. Une
  carte sans axes journalisés est IRRÉPLAYABLE et comptée comme telle —
  deviner mesurerait autre chose en ayant l'air d'une mesure.
* **Le n effectif est un MINORANT prudent** (siège Risk : `LINK_MIN_N`
  trivialement satisfait par des cartes non indépendantes) : deux
  cartes du même actif dont les fenêtres émission→résolution se
  chevauchent sont comptées dans le MÊME cluster. La fenêtre majore le
  chevauchement réel des positions, donc le compte de clusters minore
  le n indépendant — l'erreur est du côté qui protège.

Un recensement, pas une décision : aucun seuil n'est proposé ici. Tout
seuil qui refuse appartient à Vincent (clause du 2026-08-12).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.intraday.detect22 import (  # noqa: E402
    MIN_JUDGEABLE, select_verdict)

#: Les libellés des raisons, UNE seule fois. `select_verdict` rend
#: (selected, reason, n_judged) avec reason None à la fois pour une
#: sélection et pour une part sous la barre — le booléen les sépare.
SELECTED = "sélectionnée"
VETO = "veto structure"
INSUFFICIENT = f"données insuffisantes (< {MIN_JUDGEABLE} axes jugeables)"
BELOW_SHARE = "part sous la barre (score < 4/6 des axes jugés)"
IRREPLAYABLE = "axes non journalisés — irréplayable"


def _parse_ts(iso: str) -> "int | None":
    try:
        return int(datetime.fromisoformat(
            str(iso).replace("Z", "+00:00")).timestamp())
    except (ValueError, TypeError):
        return None


def load_cards(journal: Path) -> list:
    """Une entrée par carte émise, la résolution jointe quand elle existe."""
    cards, resolved = {}, {}
    with open(journal, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("event") == "emitted" and ev.get("card"):
                c = ev["card"]
                ctx = c.get("context") or {}
                cards[c.get("card_id")] = {
                    "card_id": c.get("card_id"),
                    "asset": c.get("asset"),
                    "ruleset": c.get("ruleset"),
                    "arm": ctx.get("arm"),
                    "family": ctx.get("family"),
                    "sel_score": ctx.get("sel_score"),
                    "sel_axes": ctx.get("sel_axes"),
                    "start": _parse_ts(c.get("created_at")),
                }
            elif ev.get("event") == "resolved":
                resolved[ev.get("card_id")] = {
                    "end": _parse_ts(ev.get("ts")),
                    "filled": ev.get("entry_ref") is not None,
                }
    out = []
    for cid, row in cards.items():
        row.update(resolved.get(cid, {"end": None, "filled": False}))
        out.append(row)
    return out


def reason_for(card: dict) -> str:
    """Le verdict de la RÈGLE DE PRODUCTION sur cette carte, en clair."""
    axes = card.get("sel_axes")
    score = card.get("sel_score")
    if not isinstance(axes, dict) or score is None:
        return IRREPLAYABLE
    selected, reason, _n = select_verdict(score, axes)
    if selected:
        return SELECTED
    if reason == "structure veto":
        return VETO
    if reason and reason.startswith("insufficient"):
        return INSUFFICIENT
    return BELOW_SHARE


def census(cards: list) -> dict:
    """{ruleset: {raison: n}} sur le bras `raw` seulement.

    Le null est déterministe (jamais scoré) ; le jumeau `selected` est
    une archive d'émission — compter l'un ou l'autre doublerait ou
    fausserait la population, la classe numérateur/dénominateur.
    """
    out: dict = {}
    for c in cards:
        if c.get("arm") != "raw":
            continue
        rs = c.get("ruleset") or "?"
        out.setdefault(rs, {})
        r = reason_for(c)
        out[rs][r] = out[rs].get(r, 0) + 1
    return out


def clusters(cards: list) -> dict:
    """{asset: (n_nominal, n_effectif)} sur les cartes REMPLIES du bras
    raw — les seules qui portent un R que `LINK_MIN_N` comptera."""
    by_asset: dict = {}
    for c in cards:
        if c.get("arm") != "raw" or not c.get("filled"):
            continue
        if c.get("start") is None or c.get("end") is None:
            continue
        by_asset.setdefault(c["asset"], []).append((c["start"], c["end"]))
    out = {}
    for asset, spans in by_asset.items():
        spans.sort()
        n_eff, reach = 0, None
        for start, end in spans:
            if reach is None or start > reach:
                n_eff += 1
                reach = end
            else:
                reach = max(reach, end)
        out[asset] = (len(spans), n_eff)
    return out


def load_dropped(path: Path) -> dict:
    """{raison: n} du journal des morts `axis_gate` — l'amont du funnel."""
    if not path.exists():
        return {}
    out: dict = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        r = row.get("reason") or "?"
        out[r] = out.get(r, 0) + 1
    return out


def render(cen: dict, clus: dict, dropped: dict, *, today: str,
           seal: str) -> str:
    out = ["# Recensement de la sélection — étape 4", "",
           "**Un recensement, pas une décision.** La règle rejouée est "
           "`select_verdict`, importée — jamais réimplémentée. Aucun "
           "seuil n'est proposé ici : tout seuil qui refuse appartient "
           "à Vincent.", "",
           f"Set scellé : coupure **{today}**, journal sha256 `{seal}`.",
           ""]
    out.append("## Le funnel amont — morts `axis_gate` (jamais scorées)")
    out.append("")
    if dropped:
        for reason, n in sorted(dropped.items(), key=lambda kv: -kv[1]):
            out.append(f"- {reason} : {n}")
    else:
        out.append("- journal absent ou vide — aucune mort enregistrée "
                   "depuis la création du journal (2026-08-15)")
    out.append("")
    out.append("## Pourquoi les cartes `raw` ne sont pas sélectionnées")
    out.append("")
    out.append("| ruleset | raison | n |")
    out.append("|---|---|---|")
    for rs in sorted(cen):
        for reason, n in sorted(cen[rs].items(), key=lambda kv: -kv[1]):
            out.append(f"| {rs} | {reason} | {n} |")
    if not cen:
        out.append("| — | aucune carte raw au journal | 0 |")
    out.append("")
    out.append("## Indépendance des fills (siège Risk, avant tout "
               "ajout d'instrument)")
    out.append("")
    out.append("Deux cartes du même actif dont les fenêtres "
               "émission→résolution se chevauchent comptent pour UN "
               "cluster : le n effectif ci-dessous MINORE le n "
               "indépendant, et c'est lui qu'il faut regarder avant de "
               "croire un plancher `LINK_MIN_N` atteint.")
    out.append("")
    out.append("| actif | n nominal (fills) | n effectif (clusters) |")
    out.append("|---|---|---|")
    tot_n = tot_e = 0
    for asset in sorted(clus):
        n, e = clus[asset]
        tot_n += n
        tot_e += e
        out.append(f"| {asset} | {n} | {e} |")
    out.append(f"| **total** | **{tot_n}** | **{tot_e}** |")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--journal", default=str(REPO / "data" /
                                             "filtered_cards.jsonl"))
    ap.add_argument("--dropped", default=None,
                    help="défaut : dropped_axis_gate.jsonl à côté du "
                         "journal")
    ap.add_argument("--briefs", default=str(REPO / "briefs"))
    ap.add_argument("--today", default=None)
    a = ap.parse_args(argv)

    jp = Path(a.journal)
    today = a.today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    raw = jp.read_bytes() if jp.exists() else b""
    seal = hashlib.sha256(raw).hexdigest()[:16]
    cards = load_cards(jp) if jp.exists() else []
    dropped_path = Path(a.dropped) if a.dropped else \
        jp.parent / "dropped_axis_gate.jsonl"
    text = render(census(cards), clusters(cards),
                  load_dropped(dropped_path), today=today, seal=seal)
    print(text)
    out = Path(a.briefs) / f"{today}-selection.md"
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    except OSError as e:
        # PAS DE `|| true` NULLE PART SUR CE CHEMIN : un recensement qui
        # ne s'écrit pas doit se voir (même doctrine que l'étape 7).
        print(f"!! RECENSEMENT NON ÉCRIT ({type(e).__name__}) — le "
              f"rapport n'existe que dans ce log")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
