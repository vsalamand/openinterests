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

## Ce qui est établi aujourd'hui

    python3 scripts/ci/tranche_brief.py
    uv run --with pytest --with playwright --with pyyaml \
        python -m pytest tests -q -rs -m "not historical"

1. **Le brief `tranche` est présent et valide** — `0` cadré, `1` refus
   (borne ou section nommée), `2` ignorance. Ce même contrôle bloque le
   job CI.
2. **La suite locale scopée est verte.** `--with playwright` est exigé :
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

    git add <code> deploy/.qa && git commit && git push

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

Aucun auto-merge. Livrer, rapporter, attendre l'arbitrage.

## Ce que le préflight ne regarde pas

Il vérifie deux choses : le brief est cadré, et la suite locale est verte.
**Rien d'autre n'est contrôlé avant le push.**

Ne sont tenus par AUCUN contrôle automatique à cette étape : qu'un chemin
de production ait bien un test d'effet en face ; qu'un double soit strict ;
qu'un test ne soit pas vacuaire ; qu'aucun secret ne traîne ; qu'un
artefact généré soit à jour. Ils relèvent de celui qui écrit, et le gate
QA en juge une partie APRÈS le push — sur la preuve, pas sur une liste.

Le nombre réel de morceaux QA ne se vérifie pas non plus ici : **c'est le
gate qui le produit**, en découpant le diff. `budget_semantique` est donc
une estimation qu'on relit à la clôture, jamais un contrôle préalable.

Aucune réforme n'est promise pour fermer cet écart : le savoir est ce qui
évite de lire un préflight vert comme une garantie qu'il ne donne pas.
