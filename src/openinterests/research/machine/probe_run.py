"""LE RUNNER DE PREMIER CONTACT — cinq verbes sur la chaîne L1→L2→B→C.

Plan externe `docs/history/machine/PLAN-EXECUTION-EXTERNE.md` §4.1 ; brief
`docs/history/tranches/2026-09-09-runner-premier-contact.md`. **Hors ligne** : rien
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
from .execution import (ExecutionRefusal, Journal, read_quantity,
                        write_durably)
from .probe_pilot import Pilot, modules_digest, read_restart_declaration

#: Cinq, et pas de sixième : ouvrir un successeur (§6.5) reste une
#: décision d'opérateur. `restart` est le redémarrage PROVOQUÉ avec position
#: ouverte (addendum 1.8 §3) : il ouvre, déclare, et meurt ; `recover` le
#: reprend et publie la mesure.
VERBS = ("identity", "dry-run", "run", "recover", "restart")

#: LE RUN DE REDÉMARRAGE PORTE SES PROPRES IDENTITÉS : un candidat suffixé,
#: comme le rejeu de §6.5 suffixe un successeur. Le même candidat que la
#: campagne ferait partir les mêmes `cloid` sur le même compte.
RESTART_SUFFIX = "@redemarrage"

#: LA MORT DU PROCESSUS, injectable pour les tests et pour rien d'autre.
_DIE = os._exit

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
    """La valeur d'un argument nommé, ou un refus : aucun défaut
    implicite."""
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


def _pilot(argv, sonde, *, dry_run, withdrawal_amount=None, **extra):
    """Le pilote de B2, par arguments PUBLICS : le câblage est construit
    par lui, après l'autorisation."""
    return Pilot(probe=sonde, authorization=_argument(argv, "--authorization"),
                 journal_path=_argument(argv, "--journal"),
                 attempt_root=_argument(argv, "--attempt-root"),
                 withdrawal_amount=withdrawal_amount, dry_run=dry_run,
                 **extra)


def _identity(argv) -> int:
    """Verbe 1 — contrôle LOCAL, aucun appel réseau. Rend 0 sur le seul
    `LOCAL_IDENTITY_PASS` ; le verdict testnet est imprimé sans peser."""
    rapport = identity_check.check(env=dict(os.environ),
                                   derive=identity_check.default_derive)
    _say(*identity_check.report_lines(rapport))
    return 0 if rapport.get("local") == identity_check.LOCAL_PASS else 1


def _dry_run(argv) -> int:
    """Verbe 2 — épingles, identité et autorisation confrontées, SANS
    câblage. Deux champs décident, jamais le texte de `why`."""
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
    """Le montant, lu de `argv` et validé par `read_quantity`, seule
    politique de quantité du dépôt : aucune comparaison n'est écrite ici."""
    brut = _argument(argv, "--withdraw-amount")
    try:
        montant = read_quantity(float(brut))
    except (TypeError, ValueError):
        montant = None
    if montant is None:
        raise ExecutionRefusal(
            f"--withdraw-amount inexploitable : {brut!r} — rien ne part sur "
            f"une valeur qu'on ne sait pas lire")
    return montant


def _publish(directory, rapport, journal_path) -> None:
    """Les quatre fichiers qu'un run laisse, par la primitive durable.

    Invariant : la copie du journal est celle que le transcript a ANCRÉE —
    tronquée à `journal_len`, son empreinte est le dernier `journal_sha`.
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
    # LA DÉCLARATION DE REDÉMARRAGE EST RELUE ET CONFRONTÉE, APRÈS la
    # reprise et le verdict — elle ne conditionne ni l'un ni l'autre. Sa
    # seule présence ne prouvait rien : un fichier vide, altéré ou copié
    # dans une tentative ordinaire publiait `restart: true` (verdict de
    # revue du 2026-09-20).
    rompu = transcript.read(directory / "transcript.jsonl")["lines"]
    declaration = read_restart_declaration(
        directory, probe=sonde, genesis=rompu[0] if rompu else None,
        lines=rompu)
    _say(f"restart={declaration['state']}", f"restart_why={declaration['why']}")
    # LA MESURE EST PUBLIÉE SUR LE DISQUE, à côté des transcripts : un
    # verdict qui ne vivrait que dans un terminal disparaîtrait avec lui,
    # et pour le redémarrage provoqué, ce verdict EST la mesure.
    write_durably(directory / "verdict.json",
                  json.dumps({"verdict": verdict["state"],
                              "why": verdict.get("why"),
                              "attempt": directory.name,
                              "recovered": rendu.get("recovered"),
                              "restart": declaration["established"],
                              "restart_declaration": declaration["state"],
                              "restart_why": declaration["why"]},
                             ensure_ascii=False, indent=1,
                             sort_keys=True, default=str) + "\n")
    return 0 if verdict["state"] == flat_proven.FLAT_PROVEN else 1


def _restart(argv) -> int:
    """Verbe 5 — LE REDÉMARRAGE PROVOQUÉ (addendum 1.8 §3). Il ne rend
    jamais 0 : le processus meurt avec `RESTART_EXIT_CODE` ; toute sortie
    ordinaire du pilote est un redémarrage qui n'a pas eu lieu."""
    candidat = _argument(argv, "--candidate")
    if not candidat.endswith(RESTART_SUFFIX):
        return _fail(f"le candidat d'un redémarrage porte le suffixe "
                     f"{RESTART_SUFFIX} — ses identités ne sont jamais "
                     f"celles de la campagne")
    pilote = _pilot(argv, _probe_of(argv), dry_run=False, die=_die)
    rapport = pilote.run(restart=True)
    _say(f"verdict={rapport['verdict']}", f"why={rapport.get('why')}",
         f"attempt={rapport.get('attempt')}", f"directory={pilote.directory}")
    if pilote.directory is not None:
        _publish(pilote.directory, rapport, _argument(argv, "--journal"))
    return 1


def _die(code) -> None:
    """Dire où l'on meurt, PUIS mourir — sans `finally`, sans mise à plat :
    l'état laissé est celui d'une panne, et c'est la mesure."""
    _say(f"restart: le processus meurt ici, position ouverte — lancer "
         f"`recover` sur la tentative ; code de sortie {code}")
    sys.stdout.flush()
    _DIE(code)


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
              "recover": _recover, "restart": _restart}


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
