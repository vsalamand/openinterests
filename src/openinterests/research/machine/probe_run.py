"""LE RUNNER DE PREMIER CONTACT — quatre verbes, et rien de réimplémenté.

Plan externe `docs/machine/PLAN-EXECUTION-EXTERNE.md` §4.1 ; brief
`docs/tranches/2026-09-09-runner-premier-contact.md`. Mandat Vincent
2026-09-09, **hors ligne** : ce module n'ouvre ni le testnet ni l'accès aux
secrets, et rien ne se lance sans une autorisation séparée de Vincent.

POURQUOI CE MODULE EXISTE
--------------------------
Le plan nomme l'étape 4 depuis des semaines et dit lui-même : « l'étape 4
n'existe pas encore ». Toute la chaîne L1 → L2 → B → C est construite et
prouvée hors ligne, et **rien ne sait la lancer**.

CE QU'IL NE REFAIT PAS — les cinq BLOCKER du runner rejeté
------------------------------------------------------------
F1 le pilote ne consultait pas le témoin · F2 il écrivait une SECONDE mise
à plat · F3 ses scénarios étaient injectables · F7 son `dry_run` rendait
`RUN` · F8 sa sonde était injectée avec la preuve d'identité du code. Ici :
la mise à plat est `Safety`, les scénarios sont `PROCEDURES` de `Pilot`, le
mode sec ne construit aucun transport, et **la sonde est construite, jamais
reçue**. Le runner compose ; il ne calcule pas.

AUCUN SECRET NE SORT
---------------------
Toute sortie et toute exception passent par `_safe`. Une trace qui imprime
une clé la publie dans un journal de CI, et un secret publié ne se
dé-publie pas.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from . import flat_proven, identity_check, probe, recovery
from .execution import ExecutionRefusal, Journal
from .probe_pilot import Pilot, modules_digest
from .wiring import Wiring

#: Les quatre verbes, et il n'y en a pas de cinquième. `replay` n'en est
#: PAS un : ouvrir un successeur (§6.5) est une décision d'opérateur, et en
#: faire une commande en ferait un réflexe.
VERBS = ("identity", "dry-run", "run", "recover")

#: §6.4 — la voie d'incident ne sonde pas, elle CONSTATE. Un verdict non
#: probant y vaut `BLOCK_TERMINAL`, jamais `ARMED` : un incident qui se
#: refermerait sur « on verra » n'est pas un incident traité.
PROBES_LEFT = 0

#: Ce que le runner ne doit jamais laisser sortir, quelle que soit la voie.
_SECRETS = ("HL_AGENT_KEY", "HL_PRIVATE_KEY", "HL_SECRET")


def _safe(text) -> str:
    """Le texte, moins toute valeur de secret présente dans l'environnement.

    On masque la VALEUR, pas le nom : un message qui dit « HL_AGENT_KEY
    manque » est utile, un message qui dit sa valeur est une fuite. Les
    fragments comptent aussi — une clé tronquée reste une clé partielle.
    """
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
    """Un argument nommé, ou un refus. Aucun défaut implicite : ce qui n'est
    pas nommé n'est pas supposé — surtout pas un réseau ou un montant."""
    if name in argv:
        index = argv.index(name)
        if index + 1 < len(argv):
            return argv[index + 1]
    if required:
        raise ExecutionRefusal(f"argument obligatoire absent : {name}")
    return None


def _probe_of(argv):
    """LA SONDE EST CONSTRUITE ICI, JAMAIS REÇUE (F8).

    Un paramètre qui fournirait ce que le rapport publie comme preuve
    d'identité du code n'est pas un seam de test, c'est une porte : il
    suffirait de passer un `commit` de forme correcte pour publier une
    mesure rattachée à un code qui n'a pas tourné.
    """
    return probe.Probe(candidate=_argument(argv, "--candidate"),
                       network=_argument(argv, "--network"),
                       account=_argument(argv, "--account"))


def _identity(argv) -> int:
    """Verbe 1 — contrôle LOCAL, aucun appel réseau.

    Le seam de dérivation est EXIGÉ par `identity_check` : il ne charge pas
    de bibliothèque de son propre chef. `default_derive` est la vraie
    dérivation — un calcul LOCAL, sans réseau ni signature — et `check`
    refuse avant de l'appeler sur une valeur non validée. Ce verbe ne signe
    rien, n'ouvre aucun transport et n'appelle personne.
    """
    rapport = identity_check.check(env=dict(os.environ),
                                   derive=identity_check.default_derive)
    _say(*identity_check.report_lines(rapport))
    depend = identity_check.check_dependencies()
    _say(*[f"deps: {w}" for w in depend["why"]] or ["deps: épingles tenues"])
    return 0 if rapport.get("outcome") == identity_check.LOCAL_PASS \
        and depend["ok"] else 1


def _pilot(argv, sonde, *, dry_run):
    """Le pilote de B2, câblé — et RIEN d'autre n'exécute la campagne."""
    return Pilot(probe=sonde, authorization=_argument(argv, "--authorization"),
                 journal_path=_argument(argv, "--journal"),
                 attempt_root=_argument(argv, "--attempt-root"),
                 dry_run=dry_run)


def _dry_run(argv) -> int:
    """Verbe 2 — épingles, identité et autorisation confrontées, SANS
    construire aucun transport (F7).

    `Pilot.dry_run` refuse avant la construction du câblage : « un essai qui
    ouvrirait le transport juste pour voir aurait déjà pu envoyer quelque
    chose ». Le verdict rendu n'est jamais celui d'une campagne.
    """
    rapport = _pilot(argv, _probe_of(argv), dry_run=True).run()
    _say(f"outcome={rapport['outcome']}", f"why={rapport.get('why')}")
    return 0 if rapport["outcome"] != "authorized" else 1


def _run(argv) -> int:
    """Verbe 3 — la campagne, réseau, run, compte, autorisation et montant
    EXPLICITEMENT fournis. Le montant n'a pas de défaut : l'inventer en
    ferait un fait du dépôt (dette D6, fixée au GO externe)."""
    sonde = _probe_of(argv)
    montant = _argument(argv, "--withdraw-amount")
    transport = Wiring(network=sonde.network, account_address=sonde.account,
                       withdraw_amount=montant).transport
    pilote = _pilot(argv, sonde, dry_run=False)
    pilote._http = pilote._signer = transport
    rapport = pilote.run()
    _say(f"outcome={rapport['outcome']}", f"why={rapport.get('why')}")
    return 0 if rapport["outcome"] == "RUN" else 1


def _recover(argv) -> int:
    """Verbe 4 — VOIE D'INCIDENT, et jamais une étape du chemin nominal.

    L'ordre est fail-closed et il est le contrat : le `genesis` rompu est
    confronté à ce que l'autorisation décrit AVANT tout appel ; la queue de
    journal tronquée est isolée et PUBLIÉE ; la reprise et le verdict
    suivent. Un verdict relu des fichiers est rendu même quand une lecture
    de clôture échoue — c'est justement là qu'il compte.
    """
    sonde = _probe_of(argv)
    directory = Path(_argument(argv, "--directory"))
    journal = Path(_argument(argv, "--journal"))

    manque = _diverges(directory, sonde)
    if manque:
        return _fail(f"genesis divergent, aucun appel : {manque}")

    isole = Journal(journal).quarantine_torn_tail()
    if isole:
        # ELLE DÉCRIT UN ORDRE PEUT-ÊTRE PARTI. La taire ferait croire le
        # coin libre et autoriserait un second envoi.
        _say(f"journal: fin illisible isolée -> {isole}")

    double = Wiring(network=sonde.network,
                    account_address=sonde.account).transport
    rendu = recovery.recover(directory=directory, journal_path=journal,
                             transport=double, plan=sonde.plan,
                             candidate=sonde.label)
    _say(f"recover: {rendu['state']} · {rendu.get('why')}")
    verdict = flat_proven.verdict(directory=directory, journal_path=journal,
                                  plan=sonde.plan, probes_left=PROBES_LEFT)
    _say(f"verdict={verdict['state']}", f"why={verdict.get('why')}")
    return 0 if verdict["state"] == flat_proven.FLAT_PROVEN else 1


def _diverges(directory, sonde) -> "str | None":
    """Le `genesis` rompu décrit-il CETTE tentative, sous CE code ?

    Une reprise lancée sur la mauvaise tentative, ou au mauvais commit,
    publierait une mesure rattachée à un code qui n'a pas tourné. Le
    contrôle porte sur le run, le compte, le réseau, le commit et les
    modules autorisés — et il précède le premier appel.
    """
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
        # MÊME UNE EXCEPTION INATTENDUE PASSE PAR LE FILTRE : une trace
        # nue imprimerait l'environnement du processus, secrets compris.
        return _fail(f"{type(exc).__name__}: {_safe(exc)}")


if __name__ == "__main__":                       # pragma: no cover — CLI
    raise SystemExit(main())
