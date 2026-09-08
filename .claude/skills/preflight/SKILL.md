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

Un commit, un push. Le marqueur voyage avec le code, jamais seul ; un
push sans marqueur n'est pas testé du tout. Toute réécriture d'histoire
(`--amend`, force-push, `checkout -B`) **saute le gate en silence** : un
run `skipped` ressemble à un run terminé. Relire la conclusion, et pour
rejuger, pousser un commit porteur — jamais un commit vide.

Attendre avec `bash scripts/ci/await_run.sh --sha <sha40>` — **jamais une
boucle écrite à la main** : six versions manuscrites ont tourné une heure
chacune sans rien dire. Ne jamais conclure d'un guetteur muet.

Le verdict se lit dans le job **`qa / qa` du run `tests.yml`** :

    gh run view <run-id-de-tests> --log | grep "^QA:"

Aucun auto-merge. Livrer, rapporter, attendre l'arbitrage.

## Ce que le gate tient APRÈS le push, et pas avant

Depuis la réforme du 2026-09-08, ces propriétés sont vérifiées, mais par
le gate QA une fois la suite passée :

- **artefacts générés** — jamais relus par un modèle, vérifiés
  mécaniquement (empreintes, gardes nommés, **zéro survivante**) ;
- **morceaux de revue ≤ 6** — au-delà, refus sur la forme, aucun appel ;
- **sévérité** — seul un BLOCKER rend le check rouge ; un `[BLOCKER]` suivi
  d'un `PASS` est lu comme un blocage ;
- **coût** — l'usage Anthropic du passage est publié avec le verdict.

**Dette déclarée, à fermer avant le premier checkpoint externe** : porter
ces contrôles AVANT le push (correspondance chemin → test d'effet, doubles
stricts, tests non vacuaires, scan de secrets, morceaux réels ≤
`budget_semantique`, compteur des trois échecs). Ils demandent plus de 300
lignes de production, donc une tranche à eux : le plafond du cadrage
l'exige, et le contourner ici contredirait la règle que ce Skill fait
appliquer.
