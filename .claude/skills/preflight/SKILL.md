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

## Lancer

    git add -A                      # le contrôle juge l'INDEX
    python3 scripts/ci/tranche_brief.py
    uv run --with pytest --with playwright --with pyyaml \
        python -m pytest tests -q -rs -m "not historical"

`0` = la livraison peut être soumise · `1` = refus, la raison nommée sur
stderr · `2` = ignorance. **Le même script tourne dans la CI**, au début de
`tests.yml`, avant toute installation : ce Skill accélère, il ne garantit
pas — un oubli est rattrapé, pas excusé.

## Ce qu'il refuse, avant qu'une minute soit dépensée

1. **brief absent ou invalide** — onze sections non vides, trois plafonds,
   un seul brief AJOUTÉ (un brief modifié est une correction ou une
   clôture remplie, jamais un second résultat) ;
2. **lignes de production réelles > déclarées** — la déclaration est
   confrontée à ce que git montre ;
3. **test d'effet nommé mais absent** — fichier ET fonction. Un brief qui
   promet un test absent promet du vide ;
4. **forme de secret dans le diff** — clé privée, `sk-ant-…`, affectation
   d'un `token`/`secret`/`password`. Le scan se tait sur les empreintes
   sha256, dont ce dépôt est plein : un garde qu'on débranche ne garde
   rien ;
5. **morceaux de revue réels > `budget_semantique`** — comptés **par le
   découpeur du gate lui-même**, jamais par un second qui divergerait ;
6. **suite locale scopée rouge**. `--with playwright` est exigé : sans
   lui les tests de rendu sautent, et un skip « no headless chromium »
   est un échec, pas un vert.

## Ce qu'il ne fait PAS, et c'est délibéré

Aucun analyseur ne prouve ici que toutes les doublures sont **strictes**
ni qu'aucun test n'est **vacuaire**. Ces propriétés sont **déclarées**
dans le brief, **démontrées** par leurs tests, et **examinées** par les
six questions du gate. Les automatiser recréerait la sur-ingénierie que
ce chantier supprime.

Le contrôle établit que les tests **existent** ; que pytest les **collecte**
est établi par le job `tests`, sur le même SHA. Le prouver ici exigerait
pytest avant toute installation — payer l'installation pour décider s'il
faut la payer.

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

La correspondance chemin → test d'effet, le scan de secrets et le
comptage réel des morceaux, eux, sont passés AVANT le push : ils sont dans
la liste ci-dessus.

**Dette qui reste** : le compteur des trois échecs n'est pas mécanisé — la
règle est tenue par celui qui la lit, et la mécaniser demanderait un état
local que rien d'autre ne justifie.
