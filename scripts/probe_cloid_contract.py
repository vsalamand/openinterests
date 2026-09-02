#!/usr/bin/env python3
"""SONDE ISOLÉE — `openOrders` rend-il le `cloid` d'un ordre placé avec ?

    PYTHONPATH=src python3 scripts/probe_cloid_contract.py --testnet

TESTNET UNIQUEMENT. Aucun chemin vers le mainnet n'existe ici, et le
transport en refuserait un sans consentement explicite.

POURQUOI CETTE SONDE EXISTE. Toute la réconciliation retrouve les ordres
par leur `cloid`. Si l'API ne le renvoie pas dans `openOrders`, un ordre
VIVANT serait lu comme disparu, donc résolu en « jamais abouti », donc
déclaré plat alors qu'il ne l'est pas. C'est l'hypothèse la plus lourde de
tout l'exécuteur, et elle n'était pas vérifiée.

Elle place un ordre limite très loin du marché — donc non exécutable —,
relit la liste, enregistre la fixture, puis ANNULE. Ce qu'elle ouvre, elle
le referme.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.research.machine import hl_transport as HL   # noqa: E402

FIXTURE = REPO / "tests" / "fixtures" / "hl-testnet-openorders.json"

CLEANUP_ATTEMPTS = 5          # BORNÉ. Une sonde ne boucle jamais sans fin.


def residue(tx) -> dict:
    """Ce qui reste chez l'exchange, RELU chez lui — jamais déduit de la
    réponse d'annulation.

    Une annulation acceptée n'est pas une annulation constatée : c'est
    exactement la confusion qui laisserait un ordre vivant derrière une
    sonde « réussie ». Le seul témoin admis est l'état de l'exchange.
    """
    orders = tx.open_orders() or []
    positions = [p for p in (tx.positions() or [])
                 if float((p.get("position") or {}).get("szi", 0) or 0) != 0]
    return {"orders": orders, "positions": positions}


def cleanup(tx, cloid, attempts=CLEANUP_ATTEMPTS, pause=time.sleep,
            log=print) -> dict:
    """Annule, PUIS relit. Borné, bruyant, jamais optimiste.

    Une erreur d'annulation ne devient jamais un succès : elle est
    collectée et rapportée, et seule une relecture vide conclut.
    """
    errors, left = [], None
    for n in range(1, attempts + 1):
        try:
            tx.cancel(cloid)
        except Exception as e:                            # noqa: BLE001
            errors.append(f"annulation, tentative {n} : {e}")
        try:
            left = residue(tx)
        except Exception as e:                            # noqa: BLE001
            # Relecture impossible = état INDÉTERMINÉ, jamais « propre ».
            errors.append(f"relecture, tentative {n} : {e}")
            left = None
        if left is not None and not left["orders"] and not left["positions"]:
            return {"clean": True, "attempts": n, "errors": errors,
                    "left": left}
        if n < attempts:
            pause(min(2 ** (n - 1), 8))
    return {"clean": False, "attempts": attempts, "errors": errors,
            "left": left}


def report_dirty(rep, tx, cloid, log=print) -> None:
    """L'échec est BRUYANT et porte de quoi nettoyer à la main."""
    log("ÉCHEC DE NETTOYAGE — la sonde laisse un état derrière elle.")
    log(f"  réseau            : {tx.network}")
    log(f"  compte            : {tx.account_address}")
    log(f"  cloid de la sonde : {cloid}")
    log(f"  tentatives        : {rep['attempts']}")
    left = rep.get("left")
    if left is None:
        log("  état exchange     : INDÉTERMINÉ (relecture impossible)")
    else:
        log(f"  ordres restants   : {json.dumps(left['orders'])}")
        log(f"  positions ouvertes: {json.dumps(left['positions'])}")
    for e in rep["errors"]:
        log(f"  ! {e}")
    log("  À FAIRE À LA MAIN : annuler ces ordres et remettre à plat ces "
        "positions sur le TESTNET avant toute nouvelle sonde.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--testnet", action="store_true", required=True,
                    help="le seul réseau permis — il se déclare")
    ap.parse_args(argv)
    tx = HL.HyperliquidTransport("testnet")
    cloid = "0x" + f"{int(time.time()):032x}"[-32:]
    placed, verdict = False, 1
    try:
        ack = tx._ex().order("BTC", True, 0.001, 1000.0,
                             {"limit": {"tif": "Gtc"}}, cloid=cloid)
        if HL.hl_error(ack) is not None:
            print(f"ordre refusé : {HL.hl_error(ack)}")
            return 1
        placed = True
        rows = tx.open_orders() or []
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
        got = [r for r in rows if str(r.get("cloid", "")).lower()
               == cloid.lower()]
        print(f"lignes: {len(rows)} | portant NOTRE cloid: {len(got)}")
        print("CONTRAT " + ("VÉRIFIÉ" if got else "NON VÉRIFIÉ"))
        verdict = 0 if got else 1
    finally:
        if placed:
            rep = cleanup(tx, cloid)
            if rep["clean"]:
                print(f"nettoyage constaté chez l'exchange "
                      f"({rep['attempts']} tentative(s))")
            else:
                report_dirty(rep, tx, cloid)
                verdict = 1
    return verdict


if __name__ == "__main__":
    raise SystemExit(main())
