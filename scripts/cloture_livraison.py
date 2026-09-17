#!/usr/bin/env python3
"""LE BLOC DE CLÔTURE D'UNE LIVRAISON — lu sur GitHub, jamais dans la prose.

Deux usages, un seul programme, et il n'écrit rien :

    python3 scripts/cloture_livraison.py <pr> --sha <tête jugée>
        AVANT le merge : le bloc, et le droit au merge autonome.
        Sortie 0 = permis · 1 = refusé (motifs nommés) · 2 = ignorance
        (GitHub indisponible ou illisible) · 3 = erreur du programme.
    python3 scripts/cloture_livraison.py <pr>
        APRÈS le merge : le bloc à déposer dans le commentaire de clôture,
        avec le jugement REJOUÉ sur ce qui reste observable — n'importe qui
        peut vérifier après coup que le merge était permis.

POURQUOI UN PROGRAMME ET PAS UN TABLEAU ÉCRIT À LA MAIN
--------------------------------------------------------
Un chiffre recopié dans une clôture vaut ce que vaut la mémoire de celui
qui l'écrit. Ici chaque valeur autoritative vient d'une réponse de l'API
GitHub ou d'une empreinte calculée sur le contenu servi par GitHub au SHA
jugé. La prose du commentaire reste libre, et n'alimente aucun état.

`UNKNOWN` N'EST JAMAIS `FLAT`
-----------------------------
Une grandeur que GitHub ne sert pas vaut `null`, jamais zéro : un journal
de gate sans ligne `QA:` n'a pas « coûté zéro appel », il n'a rien dit.

La règle que ce programme applique est écrite dans `docs/LIVRAISON.md`,
« Merger seul ». Les exclusions ci-dessous en sont la seule copie
exécutable ; un test compare les deux.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import traceback

DEPOT = "vsalamand/openinterests"

#: LE SEUL FICHIER DE `deploy/` QU'UNE LIVRAISON AUTONOME PEUT TOUCHER : un
#: horodatage inerte qui déclenche la suite, rien de plus.
MARQUEUR = "deploy/.qa"

#: CE QU'UN MERGE AUTONOME NE TOUCHE JAMAIS, par préfixe. Les contrôles qui
#: jugent une PR tournent depuis la branche de cette PR : les laisser
#: modifier sans arbitrage, c'est laisser le candidat réécrire son juge.
PREFIXES_EXCLUS = (
    ".github/",          # les workflows
    "deploy/",           # l'opérationnel du VPS, sauf le marqueur
    "scripts/ci/",       # les contrôles que les workflows lancent
    "analysis/qa.py",    # le gate lui-même
    ".claude/",          # les Skills, dont la porte vers l'action externe
)

#: CE QU'UN MERGE AUTONOME NE TOUCHE JAMAIS, par chemin exact : le registre
#: append-only, le gel, et la règle de merge elle-même — un builder ne
#: s'accorde pas une autorité supérieure en la réécrivant.
CHEMINS_EXCLUS = (
    "docs/PREREGISTRATIONS.jsonl",
    "docs/v5/FREEZE.json",
    "docs/LIVRAISON.md",
    "CLAUDE.md",
    "scripts/cloture_livraison.py",
    "tests/test_cloture_livraison.py",
    "tests/test_livraison_autorite.py",
)

#: UN SECRET SE RECONNAÎT À SON NOM, faute de mieux : le contenu n'est
#: jamais lu ici, pour ne jamais l'imprimer.
SECRET = re.compile(r"(^|/)\.env($|\.)|secret|credential|\.pem$|\.key$",
                    re.IGNORECASE)

#: UN STOP OU UN CHECKPOINT HUMAIN OUVERT SE POSE PAR UNE ÉTIQUETTE.
ETIQUETTES_BLOQUANTES = ("stop", "checkpoint")

#: LA DEMANDE DE CHECKPOINT : une issue portant cette étiquette et le SHA
#: du merge qui la rend possible. La soumettre n'autorise rien.
ETIQUETTE_DEMANDE = "demande-checkpoint"

#: LES ARTEFACTS DONT L'EMPREINTE EST TOUJOURS RELEVÉE, au SHA jugé.
ARTEFACTS = ("docs/machine/MUTATION-EXECUTION.json",
             "tests/HISTORICAL-MANIFEST.json")

#: UN MARQUEUR NE SE LIT QU'EN TÊTE DU MESSAGE UTILE, après le seul préfixe
#: structurel d'une ligne de journal GitHub, son horodatage. Cité dans une
#: phrase du relecteur, il n'en est pas un (clôture de #507).
PREFIXE = r"^(?:\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z )?"
LIGNE_QA = re.compile(PREFIXE + r"QA: (.*)$", re.MULTILINE)
MORCEAUX = re.compile(r"\((\d+)/(\d+) morceaux PASS")
#: LES APPELS RÉELS AU MODÈLE, redemandes comprises, écrits par le gate qui
#: sait les compter. Un gate qui ne l'écrit pas est un ancien gate.
APPELS = re.compile(PREFIXE + r"QA-APPELS:(.*)$", re.MULTILINE)


class Ignorance(Exception):
    """GitHub n'a pas répondu, ou pas lisiblement : aucun bloc."""


#: LE DÉLAI D'UN APPEL À GITHUB, en secondes. Un appel paginé ou le
#: journal d'un gate tient largement dedans ; au-delà, GitHub ne répond
#: pas, et un programme qui pend ressemble à un programme qui travaille.
DELAI_GH = 120


def gh(*argv: str) -> bytes:
    """Un appel `gh`, en octets. Remplacé par une doublure stricte en test.

    Expiré, le processus est tué par `subprocess.run` avant de rendre la
    main, et l'appel devient une IGNORANCE — jamais un refus ni un vert.
    """
    try:
        r = subprocess.run(["gh", *argv], capture_output=True,
                           timeout=DELAI_GH)
    except subprocess.TimeoutExpired:
        raise Ignorance(f"gh {' '.join(argv)} : aucune réponse en "
                        f"{DELAI_GH} s") from None
    if r.returncode != 0:
        raise Ignorance(f"gh {' '.join(argv)} : "
                        f"{r.stderr.decode(errors='replace').strip()}")
    return r.stdout


def _json(*argv: str):
    try:
        return json.loads(gh(*argv) or b"null")
    except ValueError as e:
        raise Ignorance(f"réponse illisible de gh {' '.join(argv)} : {e}")


def _lignes_json(*argv: str) -> list:
    """Une réponse paginée rendue par `--jq '.[]'` : un objet par ligne."""
    try:
        return [json.loads(l) for l in gh(*argv).splitlines() if l.strip()]
    except ValueError as e:
        raise Ignorance(f"réponse illisible de gh {' '.join(argv)} : {e}")


def _instant(texte):
    if not texte:
        return None
    return datetime.datetime.fromisoformat(texte.replace("Z", "+00:00"))


def _secondes(debut, fin):
    a, b = _instant(debut), _instant(fin)
    return None if a is None or b is None else int((b - a).total_seconds())


def exclusions(chemins: list, geles: list) -> list:
    """Les chemins touchés qu'un merge autonome n'a pas le droit de porter."""
    touches = []
    for c in chemins:
        if c == MARQUEUR:
            continue
        if (c.startswith(PREFIXES_EXCLUS) or c in CHEMINS_EXCLUS
                or c in geles or SECRET.search(c)):
            touches.append(c)
    return sorted(set(touches))


def geles(base: str) -> list:
    """Les spécifications gelées, lues dans `FREEZE.json` à la base."""
    brut = gh("api", f"repos/{DEPOT}/contents/docs/v5/FREEZE.json?ref={base}",
              "-H", "Accept: application/vnd.github.raw")
    try:
        gel = json.loads(brut)
    except ValueError as e:
        raise Ignorance(f"FREEZE.json illisible : {e}")
    chemins = set(gel.get("sha256") or {})
    chemins |= set((gel.get("machine_v2") or {}).get("sha256") or {})
    return sorted(chemins)


def empreinte(chemin: str, sha: str):
    """sha256 du contenu servi par GitHub au SHA ; `None` s'il n'existe pas."""
    try:
        brut = gh("api", f"repos/{DEPOT}/contents/{chemin}?ref={sha}",
                  "-H", "Accept: application/vnd.github.raw")
    except Ignorance as e:
        if "404" in str(e) or "Not Found" in str(e):
            return None
        raise
    return hashlib.sha256(brut).hexdigest()


def appels_du_gate(job_id: int, sha: str):
    """Les morceaux réellement soumis au modèle, lus dans le journal.

    `None` quand le journal ne porte aucune ligne `QA:` : le gate n'a rien
    dit, ce n'est pas zéro. Un refus avant le modèle en porte une, sans
    décompte de morceaux : là, c'est bien zéro.
    """
    journal = gh("api", f"repos/{DEPOT}/actions/jobs/{job_id}/logs"
                 ).decode(errors="replace")
    lignes = LIGNE_QA.findall(journal)
    if not lignes:
        return None
    morceaux = [int(m.group(2)) for m in map(MORCEAUX.search, lignes)
                if m and "défaut du découpeur" not in m.string]
    valeurs = [v.strip() for v in APPELS.findall(journal)]
    source = gh("api", f"repos/{DEPOT}/contents/analysis/qa.py?ref={sha}",
                "-H", "Accept: application/vnd.github.raw")
    if b"QA-APPELS:" not in source:
        if valeurs:
            raise Ignorance(f"job {job_id} : QA-APPELS écrit par un gate "
                            "qui ne l'écrit pas — journal contradictoire")
        return sum(morceaux)
    # LE GATE DE CE SHA ÉCRIT LE COMPTEUR, AVANT SA SEULE LIGNE `QA:` : il
    # fait foi, et un doute n'est jamais zéro. Au plus une redemande par
    # morceau ; sans morceau, le nombre écrit.
    borne = (morceaux[0], 2 * morceaux[0]) if morceaux else (0, float("inf"))
    if (len(valeurs) != 1 or len(lignes) != 1 or len(morceaux) > 1
            or not valeurs[0].isdigit()
            or APPELS.search(journal).start() > LIGNE_QA.search(journal).start()
            or not borne[0] <= int(valeurs[0]) <= borne[1]):
        raise Ignorance(f"job {job_id} : QA-APPELS {valeurs} pour les "
                        f"lignes QA {lignes} — absent, multiple, invalide, "
                        "mal placé ou contradictoire")
    return int(valeurs[0])


def cout(commits: list) -> dict:
    """Les jobs de tous les runs de tous les SHA de la PR, relances comprises.

    UNE EXÉCUTION SE COMPTE UNE FOIS. Après `gh run rerun --failed`, GitHub
    liste de nouveau, dans la nouvelle tentative, le job réussi qu'il n'a
    PAS relancé : autre identifiant, même exécution — même runner, même
    début, même fin. Il est gardé dans la liste, marqué `reutilise`, et
    n'entre dans aucune somme. Un job réellement réexécuté a un autre début :
    chacune de ses exécutions compte.
    """
    jobs, vues = [], set()
    for sha in commits:
        for run in _lignes_json(
                "api", f"repos/{DEPOT}/actions/runs?head_sha={sha}",
                "--paginate", "--jq", ".workflow_runs[] | {id, name}"):
            for j in _lignes_json(
                    "api", f"repos/{DEPOT}/actions/runs/{run['id']}"
                    "/jobs?filter=all", "--paginate", "--jq", ".jobs[]"):
                heberge = "self-hosted" not in (j.get("labels") or [])
                execution = (run["id"], j["name"], j.get("runner_id"),
                             j.get("started_at"), j.get("completed_at"))
                reutilise = (None not in execution[3:]
                             and execution in vues)
                vues.add(execution)
                jobs.append({
                    "run": run["id"], "tentative": j.get("run_attempt"),
                    "sha": sha, "nom": j["name"],
                    "conclusion": j.get("conclusion"),
                    "duree_s": _secondes(j.get("started_at"),
                                         j.get("completed_at")),
                    "heberge": heberge,
                    "reutilise": reutilise,
                    "appels_modele": (
                        appels_du_gate(j["id"], sha)
                        if j["name"] == "qa / qa" and not reutilise
                        else None),
                })
    comptes = [j for j in jobs if not j["reutilise"]]
    durees = [j["duree_s"] for j in comptes if j["heberge"]]
    appels = [j["appels_modele"] for j in comptes if j["nom"] == "qa / qa"]
    #: UNE LISTE VIDE N'EST PAS UN ZÉRO : aucun job hébergé, aucun gate
    #: lu, c'est « GitHub n'a rien montré », pas « rien n'a coûté ».
    return {
        "jobs": jobs,
        "minutes_hebergees": (None if not durees or None in durees
                              else round(sum(durees) / 60, 2)),
        "appels_modele": (None if not appels or None in appels
                          else sum(appels)),
    }


def controles(sha: str, requis: list) -> dict:
    """Le dernier résultat de chaque contrôle requis, sur ce SHA exact."""
    derniers = {}
    for c in _lignes_json("api", f"repos/{DEPOT}/commits/{sha}/check-runs",
                          "--paginate", "--jq", ".check_runs[]"):
        if c.get("head_sha") != sha:
            continue
        vu = derniers.get(c["name"])
        if vu is None or (c.get("started_at") or "") > (vu["debut"] or ""):
            derniers[c["name"]] = {
                "conclusion": c.get("conclusion"), "statut": c.get("status"),
                "debut": c.get("started_at"), "fin": c.get("completed_at")}
    return {nom: derniers.get(nom) for nom in requis}


def demande_checkpoint(merge_sha):
    """La première issue de demande qui cite ce merge, ou `None`."""
    if not merge_sha:
        return None
    issues = _lignes_json(
        "api", f"repos/{DEPOT}/issues?labels={ETIQUETTE_DEMANDE}&state=all",
        "--paginate", "--jq", ".[] | {number, created_at, body}")
    citees = [i for i in issues if merge_sha in (i.get("body") or "")]
    if not citees:
        return None
    premiere = min(citees, key=lambda i: i["created_at"])
    return {"issue": premiere["number"], "soumise_a": premiere["created_at"]}


def bloc(pr: int, sha_juge) -> dict:
    """Après le merge, la tête jugée par défaut est la tête mergée."""
    vue = _json("pr", "view", str(pr), "-R", DEPOT, "--json",
                "state,isDraft,headRefOid,baseRefName,mergeable,"
                "mergeStateStatus,reviewDecision,labels,mergedAt,"
                "mergeCommit,commits")
    tete = vue["headRefOid"]
    juge = sha_juge or tete
    requis = [c for r in _json("api", f"repos/{DEPOT}/rules/branches/"
                                      f"{vue['baseRefName']}")
              if r.get("type") == "required_status_checks"
              for c in [x["context"] for x in
                        r["parameters"]["required_status_checks"]]]
    # UN RENOMMAGE TOUCHE SES DEUX CHEMINS : sortir un fichier de
    # `deploy/` modifie `deploy/`.
    chemins = sorted({c for f in _lignes_json(
        "api", f"repos/{DEPOT}/pulls/{pr}/files", "--paginate",
        "--jq", ".[] | {filename, previous_filename}")
        for c in (f.get("filename"), f.get("previous_filename")) if c})
    scelle = _json("api", f"repos/{DEPOT}/commits/{juge}"
                   )["commit"]["committer"]["date"]
    merge_sha = (vue.get("mergeCommit") or {}).get("oid")
    demande = demande_checkpoint(merge_sha)
    etat = controles(juge, requis)
    exclus = exclusions(chemins, geles(vue["baseRefName"]))
    empreintes = {c: empreinte(c, juge) for c in sorted(
        set(ARTEFACTS) | {c for c in chemins
                          if c.startswith("docs/tranches/")})}
    commits = [c["oid"] for c in vue["commits"]]
    motifs = []
    ouverte = vue["state"] == "OPEN"
    if vue["state"] not in ("OPEN", "MERGED"):
        #: FERMÉE SANS MERGE : rien de livré, rien de permis ni de clôturé.
        motifs.append(f"PR non mergée et non ouverte : {vue['state']}")
    else:
        if ouverte and not sha_juge:
            motifs.append("tête jugée non fournie (--sha)")
        elif sha_juge and sha_juge != tete:
            motifs.append(f"la tête a changé : jugée {sha_juge}, "
                          f"actuelle {tete}")
        if not requis:
            motifs.append("aucun contrôle requis lu sur la branche de base")
        for nom, c in etat.items():
            if not c or c["conclusion"] != "success":
                motifs.append(f"contrôle requis non vert : {nom} "
                              f"({c and c['conclusion']})")
        if vue["isDraft"]:
            motifs.append("PR en brouillon")
        #: APRÈS LE MERGE, GitHub ne sert plus l'intégrabilité : le
        #: `--match-head-commit` et les contrôles requis l'ont tenue.
        if ouverte and (vue["mergeable"] != "MERGEABLE"
                        or vue["mergeStateStatus"] != "CLEAN"):
            motifs.append(f"PR non proprement intégrable : "
                          f"{vue['mergeable']}/{vue['mergeStateStatus']}")
        if vue["reviewDecision"] == "CHANGES_REQUESTED":
            motifs.append("une revue demande des changements")
        for e in vue["labels"]:
            if e["name"].lower() in ETIQUETTES_BLOQUANTES:
                motifs.append(f"étiquette ouverte : {e['name']}")
        for c in exclus:
            motifs.append(f"exclusion touchée : {c}")
    return {
        "schema": "cloture/1",
        "pr": pr,
        "sha_juge": juge,
        "tete_actuelle": tete,
        "etat_pr": vue["state"],
        "controles_requis": etat,
        "merge": {"commit": merge_sha, "a": vue.get("mergedAt"),
                  "integrable": vue["mergeable"],
                  "etat_integration": vue["mergeStateStatus"]},
        "scelle_a": scelle,
        "delais_s": {
            "scellement_vers_merge": _secondes(scelle, vue.get("mergedAt")),
            "merge_vers_demande_checkpoint": _secondes(
                vue.get("mergedAt"), demande and demande["soumise_a"]),
        },
        "demande_checkpoint": demande,
        "exclusions_touchees": exclus,
        "empreintes": empreintes,
        "cout": cout(commits),
        "merge_autonome": {"permis": not motifs, "motifs": motifs,
                           "rejoue_apres_merge": vue["state"] == "MERGED"},
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("pr", type=int)
    p.add_argument("--sha", help="la tête exacte jugée, 40 caractères")
    a = p.parse_args(argv)
    try:
        b = bloc(a.pr, a.sha)
    except Ignorance as e:
        print(f"CLÔTURE : IGNORANCE — {e}", file=sys.stderr)
        return 2
    except Exception:                          # noqa: BLE001
        #: UNE ERREUR DU PROGRAMME — ou une réponse de forme inattendue —
        #: N'EST PAS UN GITHUB MUET : elle se nomme et garde sa trace.
        traceback.print_exc()
        print("CLÔTURE : ERREUR DU PROGRAMME — aucun bloc, aucun merge",
              file=sys.stderr)
        return 3
    print("<!-- cloture/1 -->\n```json")
    print(json.dumps(b, ensure_ascii=False, indent=1, sort_keys=True))
    print("```")
    autonome = b["merge_autonome"]
    if not autonome["permis"]:
        #: APRÈS COUP AUSSI : un merge qui n'était pas permis se voit.
        for m in autonome["motifs"]:
            print(f"MERGE AUTONOME REFUSÉ : {m}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
