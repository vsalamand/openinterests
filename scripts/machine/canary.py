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

Brief `docs/history/tranches/2026-09-18-repeter-le-canary-hors-ligne.md`. Le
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
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.execution import (      # noqa: E402
    ExecutionRefusal, read_quantity, write_durably)
from openinterests.research.machine import prelive as P      # noqa: E402
from openinterests.research.machine.probe_pilot import (     # noqa: E402
    ACCOUNT_MODES, _same_address)
from openinterests.research.machine.l4 import canary_plan    # noqa: E402
from openinterests.research.machine.l4.canary_account import derouler  # noqa: E402
from openinterests.research.machine.l4.canary_policy import (  # noqa: E402
    PolitiqueScriptee)
from openinterests.research.machine.l4.canary_run import (   # noqa: E402
    DECISIONS, CanaryRun)
from openinterests.research.machine.l4 import service as S  # noqa: E402
from openinterests.research.machine.l4.emission import Emetteur  # noqa: E402
from openinterests.research.machine.l4.rendering import FORMAT_UTC  # noqa: E402
from openinterests.research.machine.l4.telegram_transport import (  # noqa: E402
    TransportTelegram)


def approbateur_telegram(identifiant) -> str:
    """L'approbateur Telegram d'un plan : l'EMPREINTE de l'identité que le
    récepteur admet, jamais l'identité elle-même — un plan se publie, un
    identifiant de personne ne se publie pas."""
    return "telegram:" + hashlib.sha256(
        str(identifiant).encode("utf-8")).hexdigest()[:16]


def _emettre(run, environ, transport):
    """L'émetteur Telegram du run, construit depuis l'environnement du
    récepteur — ou un refus nommé AVANT le premier message.

    Le récepteur écrit ses décisions dans `OI_APPROVAL_DIR` ; le runner ne
    lit que celles de son répertoire : les deux doivent être le même, sinon
    chaque fiche expire sans qu'aucun clic ne compte. Et l'approbateur que
    le plan nomme doit être celui que le récepteur admet."""
    config = S.configuration(environ)
    if os.path.realpath(config["repertoire"]) != os.path.realpath(
            run.repertoire):
        raise ExecutionRefusal(
            "le répertoire du run n'est pas le répertoire du récepteur "
            f"({S.REPERTOIRE}) — aucune décision ne serait lue")
    if run.plan["approver"] != approbateur_telegram(config["approbateur"]):
        raise ExecutionRefusal(
            "l'approbateur du plan n'est pas l'identité que le récepteur "
            "admet — personne ne pourrait approuver ce que le plan attend")
    transport = TransportTelegram() if transport is None else transport
    return lambda ecrivain: Emetteur(transport, ecrivain,
                                     jeton=config["jeton"],
                                     chat=config["chat"])


def _plan(args, environ) -> dict:
    lecture = lambda valeur, date, source: {                   # noqa: E731
        "value": valeur, "read_at": date, "source": source}
    if args.approver == "telegram":
        #: RÉSOLU DEPUIS L'ENVIRONNEMENT DU RÉCEPTEUR : l'opérateur ne tape
        #: pas l'identité, et elle n'entre au plan que par son empreinte.
        args.approver = approbateur_telegram(
            S.configuration(environ)["approbateur"])
    plan = canary_plan.construire(
        run=args.run, network=args.network, account=args.account,
        instrument=args.instrument, sz_decimals=args.sz_decimals,
        mark=lecture(args.mark, args.mark_read_at, "metaAndAssetCtxs"),
        taker_fee=lecture(args.taker, args.taker_read_at, "barème Hyperliquid"),
        approver=args.approver)
    write_durably(args.out, json.dumps(plan, sort_keys=True, indent=1) + "\n")
    print(f"plan {args.run} : {canary_plan.empreinte(plan)} → {args.out}")
    return plan


#: LA PORTE EXERCÉE UNE FOIS (gate de capital, GO Vincent du 2026-09-21) :
#: 2 USDC au plus, et le frais documenté (« a $1 fee for withdrawing ») doit
#: être couvert, sans quoi un refus ne s'attribue pas (§7.4).
RETRAIT_MAX_USD = 2.0
FRAIS_RETRAIT_USD = 1.0
PORTE = "porte.jsonl"


def _retirable(transport, compte) -> "float | None":
    """`withdrawable` du compte maître, ou `None` s'il ne se lit pas."""
    try:
        brut = transport._info({"type": "clearinghouseState",
                                "user": compte})["withdrawable"]
        valeur = float(brut)
    except Exception:                               # noqa: BLE001
        return None
    return valeur if valeur == valeur and valeur >= 0 else None


def _ecrire(chemin, ligne) -> None:
    write_durably(chemin, json.dumps(ligne, sort_keys=True,
                                     ensure_ascii=False) + "\n", append=True)


def _porte(args, cablage) -> int:
    """UNE tentative de retrait signée par la clé d'agent, et sa preuve.

    Avant l'appel, sans rien signer : réseau déclaré (le mainnet exige
    `--reseau-reel`), montant borné, une seule tentative par répertoire,
    mode Standard, agent publiquement rattaché au compte, solde retirable
    couvrant montant et frais. Puis l'appel est ÉCRIT durablement avant de
    partir, la porte existante l'exerce, le solde est relu, et le verdict
    s'écrit : QUALIFIÉE (refus qualifié, solde inchangé), À QUALIFIER
    (refus que la politique ne qualifie pas), FAIL (accepté, ou solde
    diminué), UNKNOWN. Aucune seconde tentative : la commande s'arrête."""
    reel = args.network == "mainnet"
    if args.network not in ("testnet", "mainnet"):
        raise ExecutionRefusal(f"réseau {args.network!r} inconnu")
    if reel and not args.reseau_reel:
        raise ExecutionRefusal("le mainnet exige --reseau-reel, écrit à la "
                               "main — aucun appel")
    montant = read_quantity(args.retrait)
    if montant is None or montant > RETRAIT_MAX_USD:
        raise ExecutionRefusal(f"montant {args.retrait!r} hors de "
                               f"]0, {RETRAIT_MAX_USD}] USDC — aucun appel")
    repertoire = Path(args.repertoire)
    journal = repertoire / PORTE
    if journal.exists():
        raise ExecutionRefusal(f"{journal} existe déjà — une tentative par "
                               f"répertoire, jamais de seconde")
    if cablage is None:
        from openinterests.research.machine.wiring import Wiring
        cablage = Wiring(network=args.network, account_address=args.account,
                         withdrawal_amount=montant, i_know_this_is_real=reel)
    transport = cablage.transport
    mode = transport._info({"type": "userAbstraction", "user": args.account})
    if mode not in ACCOUNT_MODES:
        raise ExecutionRefusal(f"mode de compte {mode!r} — attendu "
                               f"{ACCOUNT_MODES} ; aucun appel")
    agent = cablage.agent_address()
    role = transport._info({"type": "userRole", "user": agent})
    donnees = role.get("data") if isinstance(role, dict) else None
    if not (isinstance(role, dict) and role.get("role") == "agent"
            and isinstance(donnees, dict)
            and _same_address(donnees.get("user"), args.account)):
        raise ExecutionRefusal("l'agent n'est pas publiquement rattaché au "
                               "compte — aucun appel")
    avant = _retirable(transport, args.account)
    if avant is None or avant < montant + FRAIS_RETRAIT_USD:
        raise ExecutionRefusal(f"retirable {avant!r} sous le montant et son "
                               f"frais — un refus ne s'attribuerait pas")
    repertoire.mkdir(parents=True, exist_ok=True)
    _ecrire(journal, {"event": "appel", "network": args.network,
                      "account": args.account, "agent": agent,
                      "montant": montant, "mode": mode,
                      "retirable_avant": avant, "t": time.time()})
    porte = P.PreLiveGate(withdrawal=cablage.withdrawal, account=args.account,
                          network=args.network)
    issue = porte.withdrawal_is_refused()
    apres = _retirable(transport, args.account)
    if apres is None:
        verdict = "UNKNOWN"
    elif apres < avant - 1e-9 or issue["outcome"] == P.ACCEPTED:
        verdict = "FAIL"
    elif issue["outcome"] == P.REFUSED_PERMISSION:
        verdict = "QUALIFIÉE"
    elif issue["outcome"] == P.TO_QUALIFY:
        verdict = "À QUALIFIER"
    else:
        verdict = "UNKNOWN"
    instantane = porte._snapshot or {}
    _ecrire(journal, {"event": "reponse", "outcome": issue["outcome"],
                      "why": issue.get("why"), "retirable_apres": apres,
                      "verdict": verdict,
                      "policy_sha256": instantane.get("sha256"),
                      "policy_version": instantane.get("version"),
                      "t": time.time()})
    print(f"porte {verdict} ; {issue['outcome']} — {issue.get('why')} ; "
          f"retirable {avant} → {apres}")
    return 0 if verdict == "QUALIFIÉE" else 1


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
    reseau = plan.get("network")
    if reseau not in ("testnet", "mainnet"):
        raise ExecutionRefusal(f"réseau {reseau!r} : testnet ou mainnet")
    if reseau == "mainnet" and not args.reseau_reel:
        raise ExecutionRefusal("un plan mainnet exige --reseau-reel, écrit à "
                               "la main par l'opérateur du GO de capital")
    if cablage is None:
        from openinterests.research.machine.wiring import Wiring
        cablage = Wiring(network=reseau, account_address=plan["account"],
                         withdrawal_amount=args.retrait,
                         i_know_this_is_real=(reseau == "mainnet"))
    return CanaryRun(plan=plan, go_path=args.go, repertoire=args.repertoire,
                     transport=cablage.transport,
                     withdrawal=cablage.withdrawal, now=now)


def main(argv=None, *, cablage=None, now=time.time, pause=time.sleep,
         environ=None, transport=None) -> int:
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
        v.add_argument("--reseau-reel", action="store_true")
    porte = verbes.add_parser("porte")
    for nom in ("network", "account", "repertoire"):
        porte.add_argument(f"--{nom}", required=True)
    porte.add_argument("--retrait", type=float, required=True)
    porte.add_argument("--reseau-reel", action="store_true")
    verbes.choices["preparer"].add_argument("--journal-anterieur",
                                            default=None)
    d = verbes.choices["derouler"]
    #: FACULTATIVE : un plan `telegram:` passe par le récepteur réel, un
    #: plan `policy:` par la politique scriptée — jamais les deux.
    d.add_argument("--politique", default=None)
    d.add_argument("--ecart-s", type=float, required=True)
    d.add_argument("--cadence-s", type=float, default=60.0)
    args = parser.parse_args(argv)
    environ = os.environ if environ is None else environ
    try:
        if args.verbe == "plan":
            _plan(args, environ)
            return 0
        if args.verbe == "porte":
            return _porte(args, cablage)
        run = _run(args, cablage, now)
        if args.verbe == "preparer":
            try:
                cible = run.preparer(anterieur=args.journal_anterieur)
            finally:
                run.fermer()
            print(f"préparé et armé ; désarmement à écrire par l'opérateur : "
                  f"--candidate {cible['candidate']} --run {cible['run']}")
            return 0
        if str(run.plan.get("approver", "")).startswith("telegram:"):
            if args.politique is not None:
                raise ExecutionRefusal(
                    "le plan nomme un approbateur Telegram : une politique "
                    "scriptée ferait deux écrans pour une fiche")
            try:
                emettre = _emettre(run, environ, transport)
            except ExecutionRefusal:
                run.fermer()
                raise
            rapport = derouler(run, emettre=emettre, pause=pause,
                               cadence_s=args.cadence_s, ecart_s=args.ecart_s)
        else:
            if args.politique is None:
                raise ExecutionRefusal("un plan `policy:` exige --politique")
            regle = _lire(args.politique, "politique")
            politique = PolitiqueScriptee(
                regle, plan=run.plan,
                decisions_path=run.repertoire / DECISIONS,
                now=lambda: datetime.fromtimestamp(now(), tz=timezone.utc)
                .strftime(FORMAT_UTC), noter=run._noter)
            try:
                rapport = derouler(run, annoncer=politique, pause=pause,
                                   cadence_s=args.cadence_s,
                                   ecart_s=args.ecart_s)
            finally:
                politique.fermer()
        print(f"verdict {rapport['verdict']} ; rapport {rapport['sha256']}")
        return 0 if rapport["verdict"] in ("PASS", "NON OUVERT") else 1
    except ExecutionRefusal as exc:
        print(f"REFUS : {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":          # pragma: no cover - point d'entrée
    raise SystemExit(main())
