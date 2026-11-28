---
name: cadrage
description: "Avant de proposer un plan, un mandat, un chantier, une règle, une architecture ou une remise à plat d'OpenInterests, ou de demander une décision à Vincent : besoin dans ses mots, existant lu, recherche sourcée, approche retenue, revue du cadrage par un relecteur à contexte neuf, une seule présentation. Déclencheurs : « cadrage », « cadrer », « plan », « propose », « que faut-il faire », « stabiliser », « mandat », « regarde ce qu'il y a à faire », « architecture », « remettre à plat »."
---

# Cadrage

Les règles : CLAUDE.md (« Décider et avancer », « Ce qui revient à Vincent ») ; la liste avant de présenter :
skill `qualite`, §7. Chaque étape finit par une ligne de trace ; une étape sautée se dit, avec sa raison.

## 1. Situer

- Lire `docs/PILOTAGE.md` (cap, position, ensuite) et le mandat qu'il nomme. Ne jamais cadrer contre une source
  d'histoire (`docs/history/`, roadmaps v1–v4, Machine).
- Le besoin **dans les mots de Vincent ou de l'utilisateur**, cité ; ce qu'on lui demanderait ; l'écart en une ligne.

## 2. Lire l'existant avant d'écrire

- Le code, les tests, `docs/BRIQUES.md` (ne rien reconstruire de ce qui existe au tag), les PR et issues ouvertes.
- Le produit servi, en lecture seule, quand le sujet est l'exploitation ou un défaut en service : journaux, unités,
  mesures (Mainnet : lecture seule seulement).
- Large (plusieurs dossiers) : un agent `Explore` ou `feature-dev:code-explorer`, dont on garde la conclusion.

## 3. Rechercher avant de proposer

Avant toute option, règle, libellé, seuil, comportement, architecture ou tenue en charge : ce que font les produits de
référence (Hyperliquid, pump.fun, Fomo, plateformes de trading à grande échelle), les sources primaires
(documentation, auteurs, praticiens), ce que l'utilisateur se demande. Liens joints ; ce qui est établi distingué de
l'inférence. Une architecture part de l'enveloppe d'usage visée (utilisateurs simultanés, gestes par minute). Si aucune
recherche n'est nécessaire, le dire en une ligne et pourquoi. Étude large : `anthropic-skills:deep-research`.

## 4. Choisir

- Comparer : résultat utile, temps jusqu'à la livraison, coût, complexité ajoutée, garanties conservées.
- Vérifier vite l'hypothèse qui invaliderait le chantier, sans en faire un chantier. Un chantier né d'une panne
  part de sa cause établie (skill `qualite`, §1, « La cause avant le correctif »), jamais d'une déduction.
- **« Approche retenue : …, parce que … »** — tranchée, pas demandée. Ne remonte à Vincent que le périmètre, le risque,
  le contrat, le budget ou un geste réservé, avec une recommandation.
- Pas de durée estimée sans mesure ; pas de chantier qui crée un régime de livraison séparé.

## 5. Écrire le cadrage

Un dossier `~/.cache/openinterests/reviews-repo/<NN>-<chantier>/` (dépôt `openinterests-reviews`, poussé sur `main`,
sans PR) avec `CADRAGE.md` : besoin, existant, sources, approche retenue, lots dans l'ordre, critères observables
(chacun une mesure ou un test), ce qui est réservé à Vincent, limites. Un mandat qui doit faire foi va ensuite dans
`docs/machine/` par une PR. Tout parcours d'écrans : maquettes avant construction, validées sur une page publiée.

## 6. Relire

- Parcours ou écrans touchés : auto-revue `revue-produit-ux` (note sur cinq pour l'utilisateur, pas pour le document).
- Page publique ou texte marketing : la revue produit et la revue marketing du skill `qualite`, §6.
- Revue du cadrage par l'agent `relecteur` (`.claude/agents/relecteur.md`, Opus, lecture seule), le cadrage et la
  question posée écrits dans un fichier ; ce qui touche la colonne de Vincent : l'agent `relecteur-adverse` (Fable).
  Codex en second avis facultatif (`python3 scripts/codex_review.py framing …`, seul le code 0 compte). Chaque constat
  reproduit, puis corrigé ou écarté avec sa raison. Deux passes au plus ; deux passes sans changement pour
  l'utilisateur : s'arrêter.

## 7. Présenter une fois

Une seule présentation : en tête, l'approche retenue et ce que Vincent doit décider (rien d'autre). Les neuf points de
la liste (skill `qualite`, §7) ; une page publiée quand il y a une décision ou des écrans (encadré `oi-checklist`). Puis avancer sur tout ce
qui ne lui est pas réservé, sans attendre.

## Trace

En fin de cadrage, une ligne par étape : `1 situer · 2 existant · 3 recherche · 4 approche · 5 dossier · 6 revue
(relecteur, tête, constats) · 7 présenté`, chacune avec son fait ou « sautée : raison ».
