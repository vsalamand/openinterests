#!/usr/bin/env python3
"""LA COMMANDE OPÉRATEUR DU CANARY — plan, préparation, déroulé. Testnet seul.

    python scripts/machine/canary.py plan --run r1 --network testnet \\
        --account 0x… --instrument BTC --sz-decimals 5 \\
        --mark 117000.0 --mark-read-at 2026-09-18T10:00:00Z \\
        --taker 0.00045 --taker-read-at 2026-09-18T10:00:00Z \\
        --approver policy:<sha> --out /srv/canary/r1/CANARY-PLAN.json
    python scripts/machine/canary.py preparer --plan … --go … --repertoire …
    python scripts/machine/probe_unblock.py --journal …/execution.jsonl \\
        --candidate canary-r1 --run r1 --why "GO de Vincent du <date>"
    python scripts/machine/canary.py derouler --plan … --go … \\
        --repertoire … --politique … --retrait 1 --ecart-s 5

Brief `docs/tranches/2026-09-18-repeter-le-canary-hors-ligne.md`. Le
désarmement reste la commande opérateur séparée. Le déroulé est celui de
`canary_account.derouler` : gardé de bout en bout, rapport publié même
dégradé — sauf sur un GO refusé, qui remonte tel quel et ne publie rien.
Le mainnet est refusé ici : il exige un GO distinct et une révision de
cette commande. Aucune valeur de secret n'est jamais imprimée.

Codes de sortie : 0 pour PASS ou NON OUVERT, 1 pour FAIL ou NON TERMINÉ,
2 pour un refus nommé.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.execution import (      # noqa: E402
    ExecutionRefusal, write_durably)
from openinterests.research.machine.l4 import canary_plan    # noqa: E402
from openinterests.research.machine.l4.canary_account import derouler  # noqa: E402
from openinterests.research.machine.l4.canary_policy import (  # noqa: E402
    PolitiqueScriptee)
from openinterests.research.machine.l4.canary_run import (   # noqa: E402
    DECISIONS, CanaryRun)
from openinterests.research.machine.l4.rendering import FORMAT_UTC  # noqa: E402


def _plan(args) -> dict:
    lecture = lambda valeur, date, source: {                   # noqa: E731
        "value": valeur, "read_at": date, "source": source}
    plan = canary_plan.construire(
        run=args.run, network=args.network, account=args.account,
        instrument=args.instrument, sz_decimals=args.sz_decimals,
        mark=lecture(args.mark, args.mark_read_at, "metaAndAssetCtxs"),
        taker_fee=lecture(args.taker, args.taker_read_at, "barème Hyperliquid"),
        approver=args.approver)
    write_durably(args.out, json.dumps(plan, sort_keys=True, indent=1) + "\n")
    print(f"plan {args.run} : {canary_plan.empreinte(plan)} → {args.out}")
    return plan


def _lire(chemin, quoi):
    """Un fichier JSON de l'opérateur ; illisible, c'est un refus NOMMÉ."""
    try:
        return json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ExecutionRefusal(f"{quoi} {chemin} illisible — "
                               f"{type(exc).__name__}: {exc}") from exc


def _run(args, cablage, now) -> CanaryRun:
    plan = _lire(args.plan, "plan")
    if not isinstance(plan, dict):
        raise ExecutionRefusal(f"plan {args.plan} : un objet JSON attendu")
    if plan.get("network") != "testnet":
        raise ExecutionRefusal("cette commande ne s'exécute que sur testnet — "
                               "le mainnet exige un GO distinct et sa révision")
    if cablage is None:
        from openinterests.research.machine.wiring import Wiring
        cablage = Wiring(network="testnet", account_address=plan["account"],
                         withdrawal_amount=args.retrait)
    return CanaryRun(plan=plan, go_path=args.go, repertoire=args.repertoire,
                     transport=cablage.transport,
                     withdrawal=cablage.withdrawal, now=now)


def main(argv=None, *, cablage=None, now=time.time, pause=time.sleep) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    verbes = parser.add_subparsers(dest="verbe", required=True)
    p = verbes.add_parser("plan")
    for nom in ("run", "network", "account", "instrument", "mark-read-at",
                "taker-read-at", "approver", "out"):
        p.add_argument(f"--{nom}", required=True)
    p.add_argument("--sz-decimals", type=int, required=True)
    p.add_argument("--mark", type=float, required=True)
    p.add_argument("--taker", type=float, required=True)
    for verbe in ("preparer", "derouler"):
        v = verbes.add_parser(verbe)
        for nom in ("plan", "go", "repertoire"):
            v.add_argument(f"--{nom}", required=True)
        v.add_argument("--retrait", type=float, default=None)
    d = verbes.choices["derouler"]
    d.add_argument("--politique", required=True)
    d.add_argument("--ecart-s", type=float, required=True)
    d.add_argument("--cadence-s", type=float, default=60.0)
    args = parser.parse_args(argv)
    try:
        if args.verbe == "plan":
            _plan(args)
            return 0
        run = _run(args, cablage, now)
        if args.verbe == "preparer":
            try:
                cible = run.preparer()
            finally:
                run.fermer()
            print(f"préparé et armé ; désarmement à écrire par l'opérateur : "
                  f"--candidate {cible['candidate']} --run {cible['run']}")
            return 0
        regle = _lire(args.politique, "politique")
        politique = PolitiqueScriptee(
            regle, plan=run.plan, decisions_path=run.repertoire / DECISIONS,
            now=lambda: datetime.fromtimestamp(now(), tz=timezone.utc)
            .strftime(FORMAT_UTC), noter=run._noter)
        try:
            rapport = derouler(run, annoncer=politique, pause=pause,
                               cadence_s=args.cadence_s, ecart_s=args.ecart_s)
        finally:
            politique.fermer()
        print(f"verdict {rapport['verdict']} ; rapport {rapport['sha256']}")
        return 0 if rapport["verdict"] in ("PASS", "NON OUVERT") else 1
    except ExecutionRefusal as exc:
        print(f"REFUS : {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":          # pragma: no cover - point d'entrée
    raise SystemExit(main())
