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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--testnet", action="store_true", required=True,
                    help="le seul réseau permis — il se déclare")
    ap.parse_args(argv)
    tx = HL.HyperliquidTransport("testnet")
    cloid = "0x" + f"{int(time.time()):032x}"[-32:]
    placed = False
    try:
        ack = tx._ex().order("BTC", True, 0.001, 1000.0,
                             {"limit": {"tif": "Gtc"}}, cloid=cloid)
        if HL.hl_error(ack) is not None:
            print(f"ordre refusé : {HL.hl_error(ack)}")
            return 1
        placed = True
        rows = tx.info({"type": "openOrders", "user": tx.account_address}) or []
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
        got = [r for r in rows if str(r.get("cloid", "")).lower()
               == cloid.lower()]
        print(f"lignes: {len(rows)} | portant NOTRE cloid: {len(got)}")
        print("CONTRAT " + ("VÉRIFIÉ" if got else "NON VÉRIFIÉ"))
        return 0 if got else 1
    finally:
        if placed:
            try:
                tx.cancel(cloid)
                print("ordre de sonde annulé")
            except Exception as e:                       # noqa: BLE001
                print(f"ATTENTION — annulation échouée ({e}) : un ordre de "
                      "sonde reste ouvert sur le TESTNET, à retirer à la main")


if __name__ == "__main__":
    raise SystemExit(main())
