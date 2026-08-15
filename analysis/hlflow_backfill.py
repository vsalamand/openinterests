#!/usr/bin/env python3
"""RECALCULER LES BUCKETS TRONQUÉS DEPUIS LE WAL BRUT.

    PYTHONPATH=src ./.venv/bin/python analysis/hlflow_backfill.py            # à blanc
    PYTHONPATH=src ./.venv/bin/python analysis/hlflow_backfill.py --write

Siège comex, 2026-08-15 : *« Ajouter un job de backfill unique sur les
708 buckets existants à partir du WAL brut, AVEC CHECKSUM, avant toute
mise en production. »*

CE QU'IL RÉPARE
---------------
`aggregate` déclarait un bucket clos à l'instant où sa fenêtre se
terminait, alors que le WAL n'est vidé que toutes les 30 s et que
l'agrégateur est un processus SÉPARÉ qui ne voit que le fichier. Chaque
bucket était figé sur ce que le fichier contenait au passage, et jamais
recalculé. Mesuré : couverture médiane **0,601** sur 708 buckets, min
0,003, max 1,000.

Le contrat de durabilité (`hlflow_ws.write_flushed`) ferme la fuite pour
l'avenir. Il ne répare rien du passé — et le passé est réparable, parce
que le WAL est un JOURNAL : chaque trade reçu y est, même ceux que le
bucket écrit à moitié n'a pas comptés.

POURQUOI UN CHECKSUM, ET POURQUOI IL EST LA MOITIÉ DU TRAVAIL
--------------------------------------------------------------
Réécrire un journal que d'autres lisent est le genre de commodité qui
casse en silence. Le checksum n'est donc pas décoratif : chaque bucket
recalculé est comparé à l'ancien, et le script REFUSE d'écrire si un
bucket recalculé est PIRE que celui qu'il remplace — moins de trades vus
que ce qui était déjà journalisé signifierait que le WAL a été tronqué,
et l'écraser détruirait la seule copie encore juste.

À BLANC PAR DÉFAUT. `--write` est explicite, et l'ancien fichier est
conservé en `.bak` avant tout remplacement : un backfill qu'on ne peut
pas défaire n'est pas un backfill, c'est un pari.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

_spec = importlib.util.spec_from_file_location(
    "hlflow_ws", REPO / "deploy" / "hlflow_ws.py")
ws = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ws)

from openinterests.intraday import hlflow            # noqa: E402


def checksum(rows: list) -> str:
    """L'empreinte d'un jeu de buckets — l'identité de la donnée, pas de
    son ordre d'écriture."""
    payload = json.dumps(sorted(rows, key=lambda r: r.get("t", 0)),
                         sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def load_rows(path: Path) -> list:
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue          # une ligne tronquée n'invalide pas le reste
    return rows


def recompute(coin: str, venue_counts: dict) -> list:
    """Les buckets tels que le WAL les décrit AUJOURD'HUI — c'est-à-dire
    complets, puisque le WAL porte tout ce qui a été reçu."""
    folded = hlflow.fold(load_rows(ws.wal_path(coin)))
    return [hlflow.row_for(w, r, venue_counts.get(w))
            for w, r in sorted(folded.items())]


def compare(old: list, new: list) -> dict:
    """Ce que le recalcul change, bucket par bucket — et surtout ce qu'il
    DÉGRADE, qui est le seul motif de refus."""
    by_t = {r.get("t"): r for r in old}
    improved, worse, added, same = [], [], [], 0
    for r in new:
        prev = by_t.get(r.get("t"))
        if prev is None:
            added.append(r)
            continue
        a, b = prev.get("seen") or 0, r.get("seen") or 0
        if b > a:
            improved.append((r.get("t"), a, b))
        elif b < a:
            worse.append((r.get("t"), a, b))
        else:
            same += 1
    return {"improved": improved, "worse": worse, "added": added,
            "same": same, "old_n": len(old), "new_n": len(new)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true",
                    help="remplace les fichiers (sauvegarde .bak d'abord)")
    ap.add_argument("--data", default=str(REPO / "data"))
    a = ap.parse_args(argv)
    data = Path(a.data)
    ws.REPO = data.parent if data.name == "data" else REPO

    books = sorted(p.name[len("hlwal_"):-len(".jsonl")]
                   for p in data.glob("hlwal_*.jsonl"))
    if not books:
        print("aucun WAL — rien à recalculer")
        return 0

    total_worse = 0
    for book in books:
        coin = book.replace("-", ":", 1) if "-" in book else book
        bpath = ws.bucket_path(coin)
        old = load_rows(bpath)
        # Les comptes de la venue vivent dans les buckets déjà écrits :
        # ils ne sont pas recalculables depuis le WAL, et les perdre
        # supprimerait le DÉNOMINATEUR de la couverture.
        venue = {r.get("t"): r.get("venue_trades") for r in old
                 if r.get("venue_trades") is not None}
        new = recompute(coin, venue)
        d = compare(old, new)
        total_worse += len(d["worse"])
        gain = ""
        if d["improved"]:
            before = sum(b for _, b, _ in d["improved"])
            after = sum(c for _, _, c in d["improved"])
            gain = f" · {before} → {after} trades sur {len(d['improved'])} buckets"
        print(f"{coin:16s} {d['old_n']:4d} → {d['new_n']:4d} buckets · "
              f"{len(d['improved'])} améliorés · {len(d['worse'])} DÉGRADÉS · "
              f"{d['same']} inchangés{gain}")
        print(f"                 sha {checksum(old)} → {checksum(new)}")
        if d["worse"]:
            print(f"  !! {len(d['worse'])} buckets recalculés voient MOINS de "
                  "trades que ceux déjà écrits — le WAL serait tronqué. "
                  "Rien n'est écrit pour ce book.")
            continue
        if a.write and (d["improved"] or d["added"]):
            shutil.copy2(bpath, bpath.with_suffix(".jsonl.bak")) if bpath.exists() else None
            tmp = bpath.with_suffix(".jsonl.new")
            tmp.write_text("".join(json.dumps(r, sort_keys=True) + "\n"
                                   for r in new), encoding="utf-8")
            tmp.replace(bpath)
            print(f"  écrit (ancien conservé en {bpath.name}.bak)")

    if not a.write:
        print("\nÀ BLANC — relancer avec --write pour appliquer.")
    return 1 if total_worse else 0


if __name__ == "__main__":
    raise SystemExit(main())
