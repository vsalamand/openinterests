#!/usr/bin/env python3
"""COMPARER DEUX CAMPAGNES — sur ce qui décide, et rien d'autre.

    python scripts/compare_campagnes.py <référence.json> <candidat.json>

Sortie : `0` identiques · `1` différences, toutes NOMMÉES · `2` on n'a pas
pu lire, donc on ne conclut pas.

POURQUOI LA NORMALISATION EST OBLIGATOIRE
------------------------------------------
Mesuré le 2026-09-14 : trois suites rigoureusement identiques rendent
`…in 16.84s`, `…in 16.84s`, `…in 16.78s`. Le champ `result` porte une
durée, `secondes` en est une, `generated` est un horodatage. Comparer les
rapports bruts ferait diverger deux campagnes qui ont mesuré la même
chose, sur un artefact de mesure et non de comportement.

La normalisation vit dans `mutate_execution.normaliser` et elle est
IMPORTÉE ici. L'écrire une seconde fois prouverait la normalisation de ce
script, pas celle du harnais qui produit les rapports.

CE QUE CE SCRIPT NE FAIT PAS
-----------------------------
Il ne qualifie pas la PROVENANCE d'un rapport. Deux campagnes peuvent
rendre les mêmes comptes depuis des environnements différents ; il dit
donc ce que les environnements enregistrés ont de différent, et laisse la
conclusion à qui lit. Un rapport sans environnement enregistré est signalé
comme tel — pas complété.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mutate_execution import normaliser                      # noqa: E402

#: Ce qui identifie une mutation dans le catalogue. L'ORDRE compte : deux
#: campagnes qui mesurent les mêmes mutations dans un ordre différent ne
#: produisent pas le même artefact, et le diff le montrerait ligne à ligne.
CLE = ("property", "file", "mutation")


def _lire(chemin: Path) -> dict:
    """Le rapport, ou un refus de conclure.

    « Je n'ai pas pu lire » n'est PAS « il n'y a pas de différence ». Un
    fichier absent, un JSON invalide ou un rapport sans `results` sortent
    en 2, jamais en 0.
    """
    try:
        brut = chemin.read_text(encoding="utf-8")
    except OSError as exc:
        raise SystemExit(f"ILLISIBLE : {chemin} — {exc}")
    try:
        rapport = json.loads(brut)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"ILLISIBLE : {chemin} n'est pas du JSON — {exc}")
    try:
        return normaliser(rapport)
    except ValueError as exc:
        raise SystemExit(f"ILLISIBLE : {chemin} — {exc}")


def _cle(resultat: dict) -> tuple:
    return tuple(resultat.get(c) for c in CLE)


def differences(reference: dict, candidat: dict) -> list:
    """TOUTES les différences, nommées une par une.

    Pas la première : celui qui corrige une différence ne doit pas relancer
    pour découvrir la suivante. C'est la même règle que `manquants()` sur
    les champs d'une décision.
    """
    trouvees = []

    # 1 · L'ORDRE DU CATALOGUE, avant tout le reste. Deux campagnes qui ne
    #     mesurent pas les mêmes mutations dans le même ordre ne sont pas
    #     comparables ligne à ligne, et tout ce qui suivrait serait du
    #     bruit produit par le décalage.
    ordre_ref = [_cle(r) for r in reference["results"]]
    ordre_can = [_cle(r) for r in candidat["results"]]
    if ordre_ref != ordre_can:
        manquantes = [c for c in ordre_ref if c not in set(ordre_can)]
        surnumeraires = [c for c in ordre_can if c not in set(ordre_ref)]
        if manquantes:
            trouvees.append(
                f"ordre/contenu : {len(manquantes)} mutation(s) de la "
                f"référence absentes du candidat, la première est "
                f"{manquantes[0]}")
        if surnumeraires:
            trouvees.append(
                f"ordre/contenu : {len(surnumeraires)} mutation(s) du "
                f"candidat absentes de la référence, la première est "
                f"{surnumeraires[0]}")
        if not manquantes and not surnumeraires:
            for rang, (a, b) in enumerate(zip(ordre_ref, ordre_can)):
                if a != b:
                    trouvees.append(
                        f"ordre du catalogue : au rang {rang}, la référence "
                        f"porte {a} et le candidat {b}")
                    break

    # 2 · LES COMPTES.
    for champ in ("mutations", "survivors"):
        if reference.get(champ) != candidat.get(champ):
            trouvees.append(f"compte `{champ}` : référence "
                            f"{reference.get(champ)}, candidat "
                            f"{candidat.get(champ)}")

    # 3 · CHAQUE MUTATION : détection, puis tests tombés.
    par_cle = {_cle(r): r for r in candidat["results"]}
    for attendu in reference["results"]:
        obtenu = par_cle.get(_cle(attendu))
        if obtenu is None:
            continue                      # déjà nommé par le bloc 1
        if attendu.get("detected") != obtenu.get("detected"):
            trouvees.append(
                f"détection : {_cle(attendu)} — référence "
                f"{attendu.get('detected')}, candidat "
                f"{obtenu.get('detected')}")
        tombes_ref = tuple(attendu.get("tests_that_fell") or ())
        tombes_can = tuple(obtenu.get("tests_that_fell") or ())
        if tombes_ref != tombes_can:
            perdus = [t for t in tombes_ref if t not in set(tombes_can)]
            gagnes = [t for t in tombes_can if t not in set(tombes_ref)]
            trouvees.append(
                f"tests tombés : {_cle(attendu)} — "
                f"{len(perdus)} en moins, {len(gagnes)} en plus"
                + (f" · en moins : {perdus[:3]}" if perdus else "")
                + (f" · en plus : {gagnes[:3]}" if gagnes else ""))

    # 4 · LE SOCLE. Une campagne mesurée sur un socle différent ne mesure
    #     pas la même chose, même si toutes ses lignes coïncident.
    if reference.get("clean_run") != candidat.get("clean_run"):
        trouvees.append(f"socle : référence {reference.get('clean_run')!r}, "
                        f"candidat {candidat.get('clean_run')!r}")
    return trouvees


def ecarts_d_environnement(reference: dict, candidat: dict) -> list:
    """Ce que les environnements ENREGISTRÉS ont de différent.

    Signalé, jamais conclu : des comptes identiques peuvent venir
    d'environnements différents, et l'inverse est vrai aussi. Un rapport
    sans environnement est dit sans environnement — on ne lui en invente
    pas un.
    """
    a, b = reference.get("environnement"), candidat.get("environnement")
    if a is None or b is None:
        lesquels = [nom for nom, e in (("référence", a), ("candidat", b))
                    if e is None]
        return [f"environnement NON ENREGISTRÉ dans : {', '.join(lesquels)} "
                f"— la continuité ne peut pas être établie sur cet axe"]
    return [f"environnement · {clef} : référence {a.get(clef)!r}, "
            f"candidat {b.get(clef)!r}"
            for clef in sorted(set(a) | set(b)) if a.get(clef) != b.get(clef)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidat", type=Path)
    args = parser.parse_args()

    reference, candidat = _lire(args.reference), _lire(args.candidat)
    ecarts = differences(reference, candidat)
    env = ecarts_d_environnement(reference, candidat)

    for ligne in env:
        print(f"  ~ {ligne}")
    if not ecarts:
        print(f"IDENTIQUES sur {len(reference['results'])} résultat(s) "
              f"normalisé(s) — détections, tests tombés, comptes, ordre")
        return 0
    print(f"DIFFÉRENTES — {len(ecarts)} écart(s) :")
    for ligne in ecarts:
        print(f"  · {ligne}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
