"""LE RUNNER DE PREMIER CONTACT — quatre verbes sur la chaîne L1→L2→B→C.

Plan externe `docs/machine/PLAN-EXECUTION-EXTERNE.md` §4.1 ; brief
`docs/tranches/2026-09-09-runner-premier-contact.md`. **Hors ligne** : rien
ne se lance sans une autorisation séparée de Vincent.

Il COMPOSE ce qui existe et ne calcule rien. Invariant : toute sortie et
toute exception passent par `_safe` — un secret publié ne se dé-publie pas.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import flat_proven, identity_check, probe, recovery, transcript
from .execution import ExecutionRefusal, Journal, write_durably
from .probe_pilot import Pilot, modules_digest

#: Quatre, et pas de cinquième : ouvrir un successeur (§6.5) reste une
#: décision d'opérateur.
VERBS = ("identity", "dry-run", "run", "recover")

#: §6.4 — la voie d'incident constate : un verdict non probant y vaut
#: `BLOCK_TERMINAL`, jamais `ARMED`.
PROBES_LEFT = 0

#: Les verdicts du pilote, nommés pour être comparés.
NOT_RUN, RUN = "NOT_RUN", "RUN"

#: Ce qui ne sort jamais.
_SECRETS = ("HL_AGENT_KEY", "HL_PRIVATE_KEY", "HL_SECRET")


def _safe(text) -> str:
    """Le texte, moins la VALEUR de tout secret de l'environnement — le
    nom reste lisible, les fragments sont masqués aussi."""
    sortie = str(text)
    for nom in _SECRETS:
        valeur = os.environ.get(nom) or ""
        if len(valeur) >= 8:
            sortie = sortie.replace(valeur, f"<{nom} masqué>")
            sortie = sortie.replace(valeur.removeprefix("0x"),
                                    f"<{nom} masqué>")
    return sortie


def _say(*lines) -> None:
    for line in lines:
        print(_safe(line))


def _fail(why) -> int:
    print(_safe(f"REFUS: {why}"), file=sys.stderr)
    return 1


def _argument(argv, name, *, required=True) -> "str | None":
    """La valeur d'un argument nommé, ou un refus. Aucun défaut
    implicite : ce qui n'est pas nommé n'est pas supposé."""
    if name in argv:
        index = argv.index(name)
        if index + 1 < len(argv):
            return argv[index + 1]
    if required:
        raise ExecutionRefusal(f"argument obligatoire absent : {name}")
    return None


def _probe_of(argv):
    """La sonde, CONSTRUITE ICI et jamais reçue : un paramètre qui
    fournirait la preuve d'identité du code serait une porte."""
    return probe.Probe(candidate=_argument(argv, "--candidate"),
                       network=_argument(argv, "--network"),
                       account=_argument(argv, "--account"),
                       run=_argument(argv, "--run"))


def _pilot(argv, sonde, *, dry_run, withdrawal_amount=None):
    """Le pilote de B2, par arguments PUBLICS seulement : le câblage est
    construit par lui, dans l'ordre qui interdit un transport avant
    l'autorisation."""
    return Pilot(probe=sonde, authorization=_argument(argv, "--authorization"),
                 journal_path=_argument(argv, "--journal"),
                 attempt_root=_argument(argv, "--attempt-root"),
                 withdrawal_amount=withdrawal_amount, dry_run=dry_run)


def _identity(argv) -> int:
    """Verbe 1 — contrôle LOCAL, aucun appel réseau. Rend 0 sur le seul
    `LOCAL_IDENTITY_PASS` ; le verdict testnet est imprimé sans peser."""
    rapport = identity_check.check(env=dict(os.environ),
                                   derive=identity_check.default_derive)
    _say(*identity_check.report_lines(rapport))
    return 0 if rapport.get("local") == identity_check.LOCAL_PASS else 1


def _dry_run(argv) -> int:
    """Verbe 2 — épingles, identité et autorisation confrontées, SANS
    aucun câblage. Deux champs décident, jamais le texte de `why` : un
    refus et un essai sec rendent le même `verdict`."""
    rapport = _pilot(argv, _probe_of(argv), dry_run=True).run()
    _say(f"verdict={rapport['verdict']}", f"why={rapport.get('why')}",
         f"authorized={rapport.get('authorized')}")
    return 0 if (rapport["verdict"] == NOT_RUN
                 and rapport.get("authorized") is True) else 1


def _run(argv) -> int:
    """Verbe 3 — la campagne, puis la publication. Le montant n'a pas de
    défaut : l'inventer en ferait un fait du dépôt (dette D6)."""
    pilote = _pilot(argv, _probe_of(argv), dry_run=False,
                    withdrawal_amount=_amount(argv))
    rapport = pilote.run()
    _say(f"verdict={rapport['verdict']}", f"why={rapport.get('why')}",
         f"attempt={rapport.get('attempt')}", f"directory={pilote.directory}")
    if pilote.directory is not None:
        _publish(pilote.directory, rapport, _argument(argv, "--journal"))
    return 0 if rapport["verdict"] == RUN else 1


def _amount(argv) -> float:
    """Le montant, lu de `argv` et rendu NUMÉRIQUE — `Wiring` n'accepte
    que des nombres et juge ensuite ; ici, la seule conversion d'entrée."""
    brut = _argument(argv, "--withdraw-amount")
    try:
        return float(brut)
    except (TypeError, ValueError):
        raise ExecutionRefusal(
            f"--withdraw-amount inexploitable : {brut!r} — rien ne part sur "
            f"une valeur qu'on ne sait pas lire") from None


def _publish(directory, rapport, journal_path) -> None:
    """Les quatre fichiers qu'un run terminé laisse, par la primitive
    durable du noyau.

    Invariant : la copie du journal est celle que le transcript a ANCRÉE —
    tronquée à `journal_len`, son empreinte est le dernier `journal_sha`
    publié, jamais le fichier tel qu'il est maintenant.
    """
    directory = Path(directory)
    write_durably(directory / "report.json",
                  json.dumps(rapport, ensure_ascii=False, indent=1,
                             sort_keys=True, default=str) + "\n")
    write_durably(directory / "verdict.json",
                  json.dumps({"verdict": rapport.get("verdict"),
                              "why": rapport.get("why"),
                              "attempt": rapport.get("attempt")},
                             ensure_ascii=False, indent=1,
                             sort_keys=True, default=str) + "\n")
    chemin, ancre = directory / "transcript.jsonl", 0
    if chemin.is_file():
        lignes = transcript.read(chemin)["lines"]
        ancre = lignes[-1].get("journal_len", 0) if lignes else 0
    brut = Path(journal_path).read_bytes() \
        if Path(journal_path).is_file() else b""
    write_durably(directory / "journal.jsonl",
                  brut[:ancre].decode("utf-8", "replace"))


def _recover(argv) -> int:
    """Verbe 4 — VOIE D'INCIDENT, jamais une étape du chemin nominal.
    Ordre fail-closed : genesis confronté AVANT tout appel, queue tronquée
    isolée et publiée, puis verdict relu des fichiers."""
    sonde = _probe_of(argv)
    directory = Path(_argument(argv, "--directory"))
    journal = Path(_argument(argv, "--journal"))

    manque = _diverges(directory, sonde)
    if manque:
        return _fail(f"genesis divergent, aucun appel : {manque}")

    isole = Journal(journal).quarantine_torn_tail()
    if isole:
        _say(f"journal: fin illisible isolée -> {isole}")

    rendu = recovery.recover(directory=directory, journal_path=journal,
                             transport=_transport_of(sonde),
                             plan=sonde.plan, candidate=sonde.label)
    _say(f"recover: {rendu['state']} · {rendu.get('why')}")
    verdict = flat_proven.verdict(directory=directory, journal_path=journal,
                                  plan=sonde.plan, probes_left=PROBES_LEFT)
    _say(f"verdict={verdict['state']}", f"why={verdict.get('why')}")
    return 0 if verdict["state"] == flat_proven.FLAT_PROVEN else 1


def _diverges(directory, sonde) -> "str | None":
    """Le `genesis` rompu décrit-il CETTE tentative, sous CE code ? Rend
    les écarts, ou `None`. Précède le premier appel."""
    mesures = recovery.broken_measures(directory)
    genesis = mesures.get("genesis")
    if genesis is None:
        return mesures.get("why", f"aucun genesis lisible en {directory}")
    attendu = {"run": sonde.run, "account": sonde.account,
               "network": sonde.network, "code_sha256": sonde.commit,
               "plan_sha256": sonde.plan_sha256}
    ecarts = [f"{clef}: {genesis.get(clef)!r} != {valeur!r}"
              for clef, valeur in attendu.items()
              if genesis.get(clef) != valeur]
    return " ; ".join(ecarts) if ecarts else None


def _transport_of(sonde):
    """Le transport de la reprise, par le câblage du pilote — la même
    frontière que la campagne, sans montant : une reprise ne retire rien."""
    from .probe_pilot import Wiring as _Cablage
    return _Cablage(network=sonde.network,
                    account_address=sonde.account).transport


VERB_TABLE = {"identity": _identity, "dry-run": _dry_run, "run": _run,
              "recover": _recover}


def main(argv=None) -> int:
    """Le point d'entrée. Un verbe inconnu REFUSE et nomme l'usage."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("--help-verbs", "-h", "--help"):
        _say(f"verbes: {' '.join(VERBS)}",
             f"modules empreints: {len(modules_digest())}")
        return 0 if argv else 1
    verbe = argv[0]
    if verbe not in VERB_TABLE:
        return _fail(f"verbe inconnu : {verbe} — verbes: {' '.join(VERBS)}")
    try:
        return VERB_TABLE[verbe](argv[1:])
    except ExecutionRefusal as exc:
        return _fail(exc)
    except Exception as exc:                                  # noqa: BLE001
        # Même une exception inattendue passe par le filtre.
        return _fail(f"{type(exc).__name__}: {_safe(exc)}")


if __name__ == "__main__":                       # pragma: no cover — CLI
    raise SystemExit(main())
