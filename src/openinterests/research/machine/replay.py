"""LE REJEU DÉTERMINISTE — §6.5, et il ne part que d'une preuve relue.

Contrat de preuve L3 v1.2 consolidé **§6.5**, borné par l'**addendum 1.5**
(`a7849983…`). Unité C, troisième et dernier morceau ; brief
`docs/history/tranches/2026-09-09-rejeu-deterministe.md`.

C1b sait dire `FLAT_PROVEN` ; personne ne savait s'en servir. Sans ce
module, une tentative rompue prouvée plate reste un cul-de-sac : la
campagne s'arrête sur un verdict favorable que rien ne consomme.

IL OUVRE, IL N'EXÉCUTE PAS. L'exécution reste `Pilot.run` : une
autorisation qu'un programme s'accorde lui-même n'est plus une
autorisation (dette D5 du brief). Ouvrir n'appelle donc rien.

LE VERDICT SE RELIT, IL NE SE REÇOIT PAS. `replay` n'a aucun paramètre de
verdict, et c'est délibéré : l'appelant le plus motivé à en fournir un est
celui qui veut rejouer. La preuve vient du lecteur de C1b, sur les octets.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import flat_proven, probe, recovery
from .appendonly import append_validated
from .execution import ExecutionRefusal, write_durably

#: Le registre des tentatives du run — append-only, à la racine. §6.5 exige
#: que la tentative rompue soit « comptée dans la liste des tentatives ».
REGISTRY = "attempts.jsonl"

#: Le statut publié DANS le répertoire de la tentative rompue.
STATUS = "status.json"

#: §6.5 — le seul statut que ce module écrit. Une tentative rompue le
#: reste : rien ne la repasse jamais probante.
BROKEN = "rompue"


def _numbered(name) -> "tuple | None":
    """Le préfixe et le rang d'un identifiant de tentative, ou rien.

    Un identifiant qu'on ne sait pas incrémenter ne se devine pas : le
    rejeu refuse plutôt que d'inventer un nom de répertoire.
    """
    prefixe, _, rang = str(name).rpartition("-")
    return (prefixe, int(rang)) if prefixe and rang.isdigit() else None


def _entries(path) -> list:
    if not Path(path).is_file():
        return []
    return [json.loads(l) for l
            in Path(path).read_text(encoding="utf-8").splitlines() if l]


def _problems(entries) -> list:
    """L'invariant du registre : UNE tentative, UN successeur.

    C'est ici que l'idempotence se tient — pas dans un garde de l'appelant.
    Deux lignes ouvrant un successeur pour la même tentative rompue
    feraient deux tentatives concurrentes sur le même run, avec deux jeux
    d'ordres vivants, et personne pour dire laquelle compte.
    """
    vus, soucis = set(), []
    for entry in entries:
        clef = (entry.get("attempt"), entry.get("status"))
        if clef in vus:
            soucis.append(f"tentative en double au registre : {clef}")
        vus.add(clef)
    successeurs = [e.get("successor") for e in entries
                   if e.get("status") == BROKEN and e.get("successor")]
    if len(successeurs) != len(set(successeurs)):
        soucis.append("deux tentatives rompues désignent le même successeur")
    return soucis


def _register(path, entry) -> None:
    append_validated(path, entry, load=_entries,
                     validate_entries=_problems, error=ExecutionRefusal)


def _successor_of(entries, attempt) -> "str | None":
    """Le successeur DÉJÀ inscrit pour cette tentative, s'il existe.

    Relu du registre, jamais tenu en mémoire : c'est ce qui rend le rejeu
    idempotent d'un processus à l'autre, et pas seulement dans le même.
    """
    for entry in entries:
        if entry.get("attempt") == attempt and entry.get("status") == BROKEN:
            return entry.get("successor")
    return None


def replay(*, directory, attempt_root, journal_path, probe_of_the_run=None,
           probes_left=0, **kw) -> dict:
    """§6.5 — ouvrir la tentative successeur, ou dire pourquoi c'est non.

    Le paramètre de la sonde s'appelle `probe` à l'appel ; il est reçu par
    `kw` parce que le module s'appelle aussi `probe`, et qu'un import
    masqué par un argument serait une panne à l'exécution.
    """
    sonde = kw.pop("probe", probe_of_the_run)
    if kw:
        raise TypeError(f"paramètres inconnus : {sorted(kw)}")
    directory, attempt_root = Path(directory), Path(attempt_root)
    refus = {"state": flat_proven.ARMED if probes_left > 0
             else flat_proven.BLOCK_TERMINAL, "directory": None,
             "attempt": None, "probe": None}

    rang = _numbered(directory.name)
    if not directory.is_dir() or rang is None:
        return {**refus, "state": recovery.NOT_RUN,
                "why": f"rien à rejouer en {directory}"}

    # (1) LE VERDICT SE RELIT DES FICHIERS, par le lecteur de C1b.
    rendu = flat_proven.verdict(directory=directory,
                                journal_path=journal_path,
                                plan=sonde.plan, probes_left=probes_left)
    if rendu["state"] != flat_proven.FLAT_PROVEN:
        return {**refus, "state": rendu["state"],
                "why": f"aucun rejeu sans position nulle prouvée : "
                       f"{rendu.get('why')}"}

    # (2) L'IDEMPOTENCE — un successeur déjà inscrit est RENDU, jamais
    # doublé. Le registre est la source, pas une variable de ce processus.
    registre = attempt_root / REGISTRY
    deja = _successor_of(_entries(registre), directory.name)
    if deja is not None:
        return _opened(attempt_root, deja, sonde, rendu)

    prefixe, numero = rang
    suivant = f"{prefixe}-{numero + 1}"
    if (attempt_root / suivant).exists():
        return {**refus, "state": recovery.NOT_RUN,
                "why": f"{suivant} existe déjà sans être inscrit au "
                       f"registre — le rejeu n'écrase pas un répertoire"}

    # (3) LE TRAÇAGE D'ABORD, l'ouverture ensuite. Un successeur ouvert
    # sans que rien ne dise de quoi il est la suite serait une tentative
    # orpheline, et le run ne se relirait plus.
    try:
        write_durably(directory / STATUS, json.dumps(
            {"status": BROKEN, "attempt": directory.name,
             "successor": suivant}, sort_keys=True, ensure_ascii=False))
        _register(registre, {"attempt": directory.name, "status": BROKEN,
                             "successor": suivant, "run": sonde.run})
        _register(registre, {"attempt": suivant, "status": "ouverte",
                             "run": sonde.run})
    except (OSError, ExecutionRefusal) as exc:
        return {**refus, "state": recovery.NOT_RUN,
                "why": f"traçage impossible, aucun successeur : {exc}"}
    return _opened(attempt_root, suivant, sonde, rendu)


def _opened(attempt_root, attempt, sonde, rendu) -> dict:
    """La tentative successeur : son répertoire, et sa sonde aux identités
    NEUVES.

    Le répertoire n'est pas créé : `Recorder` le crée en écrivant son
    genesis, et un répertoire vide créé d'avance ferait croire à une
    tentative ouverte là où rien n'a commencé.
    """
    return {"state": flat_proven.FLAT_PROVEN, "why": rendu.get("why"),
            "attempt": attempt, "directory": Path(attempt_root) / attempt,
            "probe": _fresh_identities(sonde, attempt)}


def _fresh_identities(sonde, attempt):
    """LA SONDE DU SUCCESSEUR, dont AUCUN `cloid` n'est celui de la rompue.

    `client_id` est déterministe sur (candidat, coin, frontière, intention)
    et l'étiquette de la sonde ne porte pas la tentative : rejouer le même
    plan rendrait les MÊMES identités, et L1 refuse tout renvoi d'un
    identifiant déjà connu, quelle que soit son issue. Le rejeu serait
    refusé par le noyau au premier ordre.

    La tentative est donc portée par le CANDIDAT, d'où l'étiquette dérive,
    d'où les `cloid` dérivent. La propriété que l'étiquette existe pour
    tenir — « les identités du plan sont celles que le journal écrit » —
    est conservée : le journal porte la même étiquette. Aucun `cloid` n'est
    fabriqué ici, et ni `probe.py` ni `execution.py` ne sont touchés.
    """
    return probe.Probe(candidate=f"{sonde.candidate}@{attempt}",
                       network=sonde.network, account=sonde.account)
