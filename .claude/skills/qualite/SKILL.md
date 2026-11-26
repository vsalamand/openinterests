---
name: qualite
description: "Phase qualité d'OpenInterests — à charger pendant la construction et AVANT de présenter une livraison, des écrans, une page publique ou un texte marketing, ou de dire qu'un travail est fini. Déclencheurs : « revue », « review », « vérifie », « écrans », « maquettes », « page publique », « présentation », « landing », « marketing », « c'est prêt ? », « sécurité », « ordres », « capital ». Choisit les contrôles que le changement appelle : tests, revue Codex, revue adverse, sécurité, écrans, revue produit et marketing."
---

# Qualité

Autorité : `docs/LIVRAISON.md` (« Ce que vaut une preuve », « La chaîne de qualité »). Ce skill choisit les contrôles
selon ce que le changement touche ; chacun laisse une ligne de trace. Un contrôle requis et non fait se dit : la
livraison ne se présente pas comme terminée.

## 1. Toujours

- Un test qui échoue sans le changement et passe avec lui ; le contre-cas exact ; le résultat relu, jamais l'appel.
- Un défaut corrigé devient un test de sa famille (chiffres divergents entre surfaces, navigation qui saute, lien sans
  destination, aperçu inutilisable), pas de son seul cas ; la règle violée est nommée.
- `python3 scripts/local_tests.py` sur les tests concernés ; jamais la suite entière ici.

## 2. Du code (`src/`, `scripts/`)

**Revue Codex obtenue** sur la tête livrée :
`python3 scripts/codex_review.py code --cwd <worktree> --base origin/main --out <dossier>/codex-code-<tête>.md`.
Seul le code 0 compte ; sinon un agent à contexte neuf, nommé comme tel, et l'échec de Codex dit. Chaque constat
reproduit avant d'être corrigé ou écarté avec sa raison.

## 3. Ordres, capital, signature, autorisations, isolation des comptes

- **Revue adverse** ciblée sur les garanties annoncées :
  `python3 scripts/codex_review.py adversarial --cwd <worktree> --base origin/main --focus "<garanties>" --framing <dossier>/CADRAGE.md --out <dossier>/codex-adversarial-<tête>.md`.
  Deux ou trois passes au plus ; à la troisième, ou quand un constat revient au même endroit, retour au cadrage avant
  toute correction.
- Skill `verification-contradictoire` avant de présenter.
- Mutations ciblées du défaut tuées : `scripts/mutate_execution.py --check` vérifie seulement que leurs ancres existent ;
  ce sont les verdicts d'une exécution (chaque mutation « tuée » dans son rapport) qui l'attestent. La campagne complète
  seulement sur demande de Vincent, sur la machine éphémère (`docs/DEVBOX.md`), jamais sur le Mac.

## 4. Sécurité (sessions, clés, permissions, données personnelles)

Une revue explicite : skill `security-review`, ou la revue adverse Codex ciblée. Les alertes automatiques du plugin
`security-guidance` ne la remplacent pas.

## 5. Ce qu'un utilisateur voit ou fait

- Avant toute modification d'écran, même petite : la passe courte `revue-produit-ux` §0 bis (besoin, ce que l'écran
  demande).
- Les parcours suivis dans un vrai navigateur, à 400 et 1 280 px, menus ouverts ; un même objet cohérent entre les
  pages ; les états utiles (vide, chargement, refus, sans configuration) ; l'esthétique jugée contre Hyperliquid ou
  pump.fun. Captures : skill `capture-ecrans`.
- Avant toute question de validation : `python3 scripts/local_tests.py --references`, toutes les pages qui diffèrent
  dans une seule demande, sur une page publiée (jamais un dossier GitHub), copiée dans `openinterests-reviews`.
- Une seule revue indépendante consolidée (`revue-produit-ux` §8 ou Codex) ; défauts ordinaires corrigés sans
  redemander.

## 6. Une page publique ou un texte marketing

Ratifié par Vincent le 2026-11-25 (#1531) : la présentation (`web/landing/`), ses sous-pages, son image de partage,
ses métadonnées, tout texte marketing. Avant sa validation :
1. l'auto-revue `revue-produit-ux` ;
2. **deux agents à contexte neuf, lancés ensemble** : un product designer (parcours du visiteur, 400 et 1 280 px,
   fidélité aux capacités de l'app) et un marketeur de la conversion (d'abord 5 à 8 pages de référence avec liens,
   puis accroche, sous-titre, boutons, métadonnées, image de partage, avec des remplacements exacts) ; chacun note sur 5 ;
3. reproduire, corriger, faire relire ce qui a changé ; ici la meilleure note est l'objectif, arrêt quand aucun constat
   matériel ne reste ouvert ;
4. présenter les notes avant et après et le sort des constats ; la PR porte **Marketing review.**

## 7. Après un déploiement

Le produit servi est le résultat validé : SHA servi, parcours concernés relus en lecture seule (skill `livraison`, §6).

## Trace

Dans `REVIEW.md` du dossier et dans la PR, une ligne par contrôle : outil réellement utilisé, tête, issue (obtenue ou
échouée, et pourquoi), sort des constats.
