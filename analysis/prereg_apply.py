#!/usr/bin/env python3
"""Inscrit au registre les règles candidates DÉCLARÉES DANS LE DÉPÔT.

POURQUOI DÉCLARATIF, ET PAS UN APPEL À LA MAIN
----------------------------------------------
`research/prereg.py` existe depuis le 2026-08-15 et n'a **jamais été
appelé une seule fois en production** — vérifié le 2026-08-23 : aucun
site d'appel à `register()` hors tests. Un mécanisme construit puis
jamais branché est exactement la classe de défaut que ce projet paie en
boucle (l'instrument faux depuis sa naissance, vu par personne). Le
brancher demande de répondre à une question que l'appel à la main
esquive : **qui garantit la date ?**

Le module le dit lui-même : *« une date qu'on s'attribue soi-même ne
vaut rien ; une date ancrée dans l'historique git se contrôle en une
commande. »* D'où cette forme : la candidate est DÉCLARÉE ici, dans un
fichier suivi par git, et `fixed_by` est rempli par le sha du commit qui
a modifié ce fichier pour la dernière fois. La coupure train/test n'est
plus déclarative, elle est auditable — `git log` la rend.

L'application est IDEMPOTENTE par construction : `register` refuse un
nom déjà inscrit. Ce script peut donc tourner à chaque passe du runner
sans jamais dupliquer ni écraser quoi que ce soit.

CE QUE CE SCRIPT NE FAIT PAS
----------------------------
Il ne change **aucune règle vive**. Une candidate est une prédiction
falsifiable jugée sur cartes futures ; faire bouger la règle de
sélection est l'arbitrage de Vincent (clause du 2026-08-12 : tout seuil
qui refuse quelque chose est son appel), et l'invariant P3 exige de
toute façon qu'une candidate ait tenu avant.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.research import prereg  # noqa: E402

#: Le registre vit dans data/ : non suivi par git, donc il SURVIT aux
#: hard-reset que les runners font à chaque passe.
REGISTRY = REPO / "data" / "prereg.jsonl"

#: LES RÈGLES CANDIDATES DÉCLARÉES. Une seule peut être ouverte à la
#: fois — le verrou vit dans `prereg.register`, pas dans la discipline
#: de qui édite ce fichier.
CANDIDATES = (
    dict(
        name="sel-axes-inverted-v1",
        kind=prereg.CANDIDATE,
        # LE SIGNE ATTENDU PAR AXE, FIGÉ AVANT DE REGARDER. C'est la
        # moitié de l'invariant P3 qui empêche de raconter après coup :
        # sans lui, « la règle a marché » se lit dans le sens qui
        # arrange.
        axes={"spot_premium": "-", "funding": "-"},
        hypothesis=(
            "Sur les cartes ÉMISES APRÈS cette inscription, l'uplift net "
            "de friction des axes `spot_premium` et `funding` reste "
            "NÉGATIF : les traiter comme favorables retire du R au lieu "
            "d'en ajouter. Forme : contrôle de signe par axe, aucun poids "
            "ajusté, aucune règle vive modifiée. Origine : la calibration "
            "scellée du 2026-08-23 (briefs/2026-08-23-calibration.md) "
            "mesure spot_premium à -0.706 [IC95 -1.17, -0.28] et funding "
            "à -0.485 [IC95 -0.91, -0.03] — deux intervalles qui excluent "
            "zéro, sur 131 cartes du groupe test. Cette mesure est EN "
            "ÉCHANTILLON et ne peut donc rien confirmer : elle a brûlé "
            "ces cartes, d'où cette inscription qui rejuge la même "
            "affirmation hors échantillon."
        ),
        threshold="uplift < 0 sur les DEUX axes, n >= 8 par côté et par axe",
        population=(
            "cartes de la cohorte intraday-2.8 (et ses strates) portant "
            "leurs axes journalisés, bras `raw`+`selected`"
        ),
        exclusions=(
            "cartes sans axes journalisés (règle non rejouable — jamais "
            "devinée) ; bras `null` ; cartes créées avant l'inscription"
        ),
        metric=(
            "R par trade net de friction (FRICTION_R importée, jamais "
            "recopiée) ; uplift = moyenne(axe vrai) - moyenne(axe faux)"
        ),
        ts="2026-08-23T20:00:00Z",
    ),
)


def _fixed_by() -> "str | None":
    """Le sha du commit qui a figé ces déclarations — la date rendue
    VÉRIFIABLE plutôt que déclarée. None hors d'un dépôt git (les tests),
    ce qui n'empêche pas l'inscription : `fixed_by` est facultatif."""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%H", "--", str(Path(__file__).name)],
            cwd=str(REPO / "analysis"), capture_output=True, text=True,
            timeout=10)
        return (out.stdout or "").strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def apply(registry=None, candidates=None, *, fixed_by=None) -> dict:
    """Inscrit ce qui ne l'est pas encore. Rend un compte-rendu.

    Idempotent : `register` refuse un nom déjà présent, donc une
    deuxième passe ne fait rien et le dit. Le verrou « un seul candidat
    actif » peut légitimement refuser une inscription — ce n'est PAS une
    erreur du script, c'est le verrou qui fait son travail, et il est
    rendu comme tel plutôt qu'avalé.
    """
    path = Path(registry or REGISTRY)
    decls = CANDIDATES if candidates is None else candidates
    sha = fixed_by if fixed_by is not None else _fixed_by()
    done, skipped = [], []
    known = {e.get("name") for e in prereg.load(path)}
    for d in decls:
        if d["name"] in known:
            skipped.append((d["name"], "déjà inscrite"))
            continue
        try:
            prereg.register(path, fixed_by=sha, **d)
            done.append(d["name"])
        except ValueError as e:
            skipped.append((d["name"], str(e)))
    return {"registered": done, "skipped": skipped, "registry": str(path)}


def main(argv=None) -> int:
    report = apply()
    for name in report["registered"]:
        print(f"prereg: « {name} » INSCRITE — coupure train/test posée")
    for name, why in report["skipped"]:
        print(f"prereg: « {name} » non inscrite — {why}")
    if not report["registered"] and not report["skipped"]:
        print("prereg: aucune candidate déclarée")
    open_c = prereg.active_candidate(prereg.load(Path(report["registry"])))
    print(f"prereg: candidate active = "
          f"{open_c.get('name') if open_c else 'aucune'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
