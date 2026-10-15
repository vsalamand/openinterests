#!/usr/bin/env python3
"""LA COMMANDE OPÉRATEUR DE L'APPROBATION TELEGRAM — service, répétition, lecture.

    OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… OI_APPROVAL_DIR=/var/lib/openinterests/approval \\
        python scripts/machine/approval.py service
    python scripts/machine/approval.py proposer --sequence 1 --minutes 15
    python scripts/machine/approval.py lire --intention telegram-rehearsal-20260921-1
    python scripts/machine/approval.py etat

`MACHINE-V2.md` §2quinquies.8. Le verbe `service` est ce que l'unité
systemd exécute : reprise, puis long polling. Le verbe `proposer` envoie
une FICHE DE RÉPÉTITION — réseau et compte « none — rehearsal », taille
zéro, raison explicite : aucun ordre n'existe derrière elle et rien ne
saurait la consommer vers un exchange (aucun journal L1, aucun câblage
importé ici). Le verbe `lire` applique à une intention EXACTEMENT le
jugement que le runner canary applique en attendant une décision
(`consumable.juger`) : c'est la preuve que la décision durable est
reconnue par le runner, et pas seulement écrite.

Aucune valeur de secret n'est jamais imprimée. Codes de sortie : 0,
1 (décision non consommable, ou service arrêté sur rupture), 2 (refus nommé).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.execution import (      # noqa: E402
    ExecutionRefusal, client_id)
from openinterests.research.machine.l4 import consumable, registry  # noqa: E402
from openinterests.research.machine.l4 import service as S  # noqa: E402
from openinterests.research.machine.l4.emission import Emetteur  # noqa: E402
from openinterests.research.machine.l4.intention import sealed  # noqa: E402
from openinterests.research.machine.l4.proposal import Proposer  # noqa: E402
from openinterests.research.machine.l4.rendering import FORMAT_UTC  # noqa: E402
from openinterests.research.machine.l4.telegram_transport import (  # noqa: E402
    TransportTelegram)

#: La stratégie de la répétition : un nom qui dit ce qu'elle est.
REPETITION = "telegram-rehearsal"
AUCUN = "none — rehearsal, no order will be sent"


def fiche_de_repetition(*, sequence: int, ouverture: datetime,
                        minutes: float, coin: str = "BTC") -> dict:
    """La fiche scellée de la répétition — entière, honnête, sans ordre."""
    fin = ouverture + timedelta(minutes=minutes)
    jour = ouverture.strftime("%Y%m%d")
    return sealed({
        "account": "none — rehearsal", "coin": coin,
        "cloid": client_id(REPETITION, coin, sequence, "open"),
        "exposure_after": "0 — no order", "expected_return": "NOT DEFINED",
        "fees": AUCUN, "funded_capital": 0.0, "funding": "not read — rehearsal",
        "hash": "", "intention_id": f"{REPETITION}-{jour}-{sequence}",
        "limit_px": 0.0, "network": "none — rehearsal",
        "not_after": fin.strftime(FORMAT_UTC),
        "not_before": ouverture.strftime(FORMAT_UTC),
        "notional_estimate": 0.0, "objective": "prove the approval round-trip",
        "order_type": AUCUN, "quantity": 0.0,
        "reason": "REHEARSAL — real Telegram round-trip; no order will be sent",
        "risk_to_stop": "0 — no order", "side": "buy", "stop_rule": AUCUN,
        "unbounded_residual": "0 — no order",
    })


def _service(config, transport, *, maintenant) -> int:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(asctime)s %(levelname)s %(message)s")
    from openinterests.research.momentum_breakout import chart
    #: A CARD OPENED BEFORE ITS PICTURE WAITS FOR IT, bounded (Vincent, 2026-10-15): `chart.draw_now`
    service = S.Service(config, transport=transport, now=maintenant,
                        pause=__import__("time").sleep, draw=chart.draw_now)
    return service.executer()


def _proposer(args, config, transport, *, maintenant) -> int:
    repertoire = Path(config["repertoire"])
    ouverture = datetime.strptime(maintenant(), FORMAT_UTC).replace(
        tzinfo=timezone.utc)
    fiche = fiche_de_repetition(sequence=args.sequence, ouverture=ouverture,
                                minutes=args.minutes, coin=args.coin)
    proposeur = Proposer(repertoire / S.INTENTIONS, strategy_id=REPETITION)
    try:
        proposee = Emetteur(transport, proposeur, jeton=config["jeton"],
                            chat=config["chat"]).proposer(
            fiche, boundary=args.sequence, strategy_id=REPETITION)
    finally:
        proposeur.close()
    print(f"proposée {proposee['intention_id']} — message "
          f"{proposee['message_id']}, expire {proposee['not_after']}")
    return 0


def _lire(args, config, *, maintenant) -> int:
    repertoire = Path(config["repertoire"])
    verdict = consumable.juger(registry.read(repertoire / S.INTENTIONS),
                               registry.read(repertoire / S.DECISIONS),
                               args.intention, maintenant())
    if verdict["consommable"]:
        print(f"{args.intention} : consommable — décision "
              f"{verdict['decision']['event']} "
              f"({verdict['decision']['sha'][:12]}), publication "
              f"{verdict['publication']['sha'][:12]}, fenêtre "
              f"{verdict['decision']['not_before']} → "
              f"{verdict['decision']['not_after']}")
        return 0
    print(f"{args.intention} : non consommable — {verdict['raison']}")
    return 1


def _etat(config) -> int:
    repertoire = Path(config["repertoire"])
    for nom in (S.INTENTIONS, S.DECISIONS):
        etat = registry.read(repertoire / nom)
        derniers = [f"{l.get('event')}:{l.get('intention_id')}"
                    for l in etat["lines"][-5:]]
        print(f"{nom} : {etat['verdict']} — {len(etat['lines'])} lignes"
              f"{' — ' + etat['why'] if etat['why'] else ''}"
              f"{' — ' + ', '.join(derniers) if derniers else ''}")
    return 0


def main(argv=None, *, environ=None, transport=None,
         maintenant=S.maintenant_utc) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    verbes = parser.add_subparsers(dest="verbe", required=True)
    verbes.add_parser("service")
    p = verbes.add_parser("proposer")
    p.add_argument("--sequence", type=int, required=True)
    p.add_argument("--minutes", type=float, default=15.0)
    p.add_argument("--coin", default="BTC")
    verbes.add_parser("lire").add_argument("--intention", required=True)
    verbes.add_parser("etat")
    args = parser.parse_args(argv)
    environ = os.environ if environ is None else environ
    try:
        if args.verbe in ("lire", "etat"):
            #: LIRE N'EXIGE AUCUN JETON : la configuration complète le
            #: refuserait, et un lecteur n'a pas à porter un secret.
            config = {"repertoire": environ.get(S.REPERTOIRE, "")}
            if not config["repertoire"]:
                raise ExecutionRefusal(f"{S.REPERTOIRE} absent")
            return (_lire(args, config, maintenant=maintenant)
                    if args.verbe == "lire" else _etat(config))
        config = S.configuration(environ)
        transport = TransportTelegram() if transport is None else transport
        if args.verbe == "service":
            return _service(config, transport, maintenant=maintenant)
        return _proposer(args, config, transport, maintenant=maintenant)
    except ExecutionRefusal as exc:
        print(f"REFUS : {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":          # pragma: no cover - point d'entrée
    raise SystemExit(main())
