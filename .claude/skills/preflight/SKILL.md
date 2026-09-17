---
name: preflight
description: Vérifie une livraison OpenInterests AVANT de préparer un push. Use when a change in this repo is about to be committed, pushed, or submitted with the deploy/.qa marker - refuses a submission that has not earned the costly CI.
---

# Préflight

Empêcher un push coûteux qui n'a pas mérité la CI. **La garantie n'est
pas cette invocation** : le contrôle de cadrage tourne dans la CI, avant
toute installation, que ce Skill ait été chargé ou non — un Skill oublié
est rattrapé, pas excusé.

Contrat complet : [`docs/LIVRAISON.md`](../../../docs/LIVRAISON.md).
Où créer la copie de travail, quand pousser pour sécuriser et quoi retirer
après merge : `docs/LIVRAISON.md`, « Où vit le travail ».

## Ce qui est établi aujourd'hui

    git fetch origin main && git merge origin/main   # AVANT de sceller
    # base_integree: $(git rev-parse origin/main), dans le brief
    git add <tout ce qui part, deploy/.qa compris>
    python3 scripts/ci/tranche_brief.py
    uv run --with pytest --with playwright==1.62.0 --with pyyaml \
        python -m pytest tests -q -rs -m "not historical and not sdk_contract"

La suite n'est définie qu'à un endroit exécutable : l'étape « Run the
suite » de `.github/workflows/tests.yml`. Cette commande en reprend la
sélection et la version de Playwright, et un test de cohérence les tient
égales. Les tests lourds et les campagnes tournent sur la machine de
développement éphémère (`docs/DEVBOX.md`), pas sur le Mac.

1. **Le contenu est scellé, puis cadré** — `0` cadré, `1` refus (brief,
   lignes, fichiers ou morceaux, nommés), `2` ignorance, dont une
   livraison non scellée. Ordre et règle : `docs/LIVRAISON.md`, « Sceller,
   contrôler, puis seulement payer ». Ce même contrôle bloque le job CI et
   précède le modèle du gate.
2. **La suite locale scopée est verte.** Playwright est exigé :
   sans lui les tests de rendu sautent, et un correctif dont le seul
   garde est un test de rendu partirait non vérifié. **Un skip
   « no headless chromium » est un échec, pas un vert.**

Aucun test n'est retiré, sauté ni affaibli pour tenir un objectif de
durée. La population de tests ne diminue jamais.

## Trois échecs, et on retourne au cadrage

**Trois échecs locaux du préflight sur la même tranche = retour à
`tranche`, jamais une quatrième correction.** Un cadrage qui produit trois
refus n'a pas un défaut de code : il a un défaut de périmètre.

## Puis, et seulement puis

    git commit && git push

Le contenu est déjà indexé et contrôlé : un fichier ajouté ou modifié
après le contrôle se rescelle et se recontrôle avant le commit. Après le commit, et avant le push :

    python3 scripts/ci/tranche_brief.py   # tête committée : marqueur compris
    bash scripts/ci/qa_marker.sh          # doit rendre qa_requested=true

Une intégration de `main` se fait AVANT le commit de soumission, jamais
après : une fusion en tête masque le marqueur.

**Un commit, un push** — pourquoi le marqueur ne voyage jamais seul, et
pourquoi toute réécriture d'histoire coûte un gate : `docs/LIVRAISON.md`.

Attendre le run, par son identifiant, sans boucle écrite à la main :

    gh run watch <run-id-de-tests> --exit-status

`scripts/ci/await_run.sh` n'est plus la procédure : il a rendu un échec sur
un run encore actif.

Lire le verdict — dans le job `qa / qa` du run `tests.yml`, jamais dans un
run `qa` séparé :

    gh run view <run-id-de-tests> --log | grep "^QA:"

Relire l'état RÉEL avant de rapporter quoi que ce soit :

    gh run view <run-id-de-tests> --json headSha,status,conclusion
    gh pr view <n> --json mergeable,mergeStateStatus,statusCheckRollup

Un SHA différent de celui attendu est un refus, pas un vert.

## Un outil disponible, et aucune étape de plus

`/code-review` lit le code ; le gate demande si la preuve est réelle.
Ce sont deux questions différentes — mais **le seul passage obligatoire
avant merge reste le gate**. Aucune revue systématique ne s'ajoute ici :
invoquer `/code-review` se décide au cas par cas.

Merger ou s'arrêter : conditions et commande dans `docs/LIVRAISON.md`,
« Merger seul » ; le commentaire de clôture porte le bloc rendu par
`scripts/cloture_livraison.py`.

## Ce que le préflight ne regarde pas

Il vérifie deux choses : le cadrage du contenu scellé — brief, lignes,
fichiers, morceaux — et la suite locale.

Ne sont tenus par AUCUN contrôle automatique à cette étape : qu'un chemin
de production ait bien un test d'effet en face ; qu'un double soit strict ;
qu'un test ne soit pas vacuaire ; qu'aucun secret ne traîne ; qu'un
artefact généré soit à jour. Ils relèvent de celui qui écrit, et le gate
QA en juge une partie APRÈS le push — sur la preuve, pas sur une liste.

Le nombre de morceaux QA, lui, est désormais mesuré avant le push, par le
découpeur du gate sur le diff exact : `budget_semantique` n'est plus une
estimation qu'on relit seulement à la clôture.
