---
resultat_executable: Le contrat de livraison dit, en un seul endroit, où vit le travail — GitHub pour tout ce qui dure, un seul clone visible sur le Mac, des worktrees cachés et temporaires retirés après merge — et CLAUDE.md et le Skill de préflight y renvoient sans recopier la règle.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 2
---

# Tranche — Où vit le travail : GitHub, un seul clone, des worktrees temporaires

*Mandat Vincent 2026-09-15 : « GitHub devient la source durable de vérité
pour les branches, commits et livraisons. Le Mac conserve un seul clone
visible. » Livraison documentaire, après « Juger un appui Telegram selon les
six conditions, sans rien écrire ». Aucune suppression dans cette livraison :
l'audit et le retrait des anciens worktrees la suivent.*

## Incertitude décisionnelle réduite

**Où une session doit-elle créer, garder et retirer une copie de travail ?**
Aucune règle versionnée ne le dit : `docs/LIVRAISON.md`, `CLAUDE.md` et les
Skills ne mentionnent ni worktree ni clone. Résultat mesuré dans `~/Claude` :
une dizaine de dossiers voisins du même dépôt, dont certains portaient des
branches seulement locales, et une livraison produit dont le seul exemplaire
était sur le disque.

## Métrique primaire

Aucune métrique de stratégie : la durabilité du travail livré — aucun commit
de livraison ne dépend d'un seul disque.

## Chemin nominal

1. Une section « Où vit le travail » dans `docs/LIVRAISON.md`, qui porte la
   règle et ses sept points.
2. `CLAUDE.md` §5 : une ligne qui renvoie à cette section.
3. Skill `preflight` : une ligne qui renvoie à cette section (pousser pour
   sécuriser, retirer après merge), sans recopier la règle.

## Chemin d'erreur

Aucune branche mécanique : une livraison documentaire.

## Interruption

Un commit documentaire non poussé reste sur le disque : il se pousse avec la
livraison, conformément à la règle qu'il écrit.

## Reprise

Relire la section ; aucune donnée.

## Surfaces jumelles

- **Fermée** : la règle vit une fois, dans `docs/LIVRAISON.md` ; `CLAUDE.md`
  et `preflight` y renvoient.
- **Nommée** : la mémoire de session tenait cette consigne ; elle ne vaut pas
  règle et renvoie désormais au contrat.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : la règle versionnée avant l'audit et le retrait des anciens
worktrees.

**Dette nommée** : l'audit, le retrait des worktrees propres et le traitement
de `openinterests-ci` et du `.claude/settings.json` local — opérations locales
qui suivent cette livraison, rapportées à Vincent.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| une seule autorité | les renvois de `CLAUDE.md` et `preflight` pointent la section, sans règle recopiée |

## Règle d'arrêt

L'unité s'abandonne si elle exige de modifier un plafond, un gate, la CI, ou
de supprimer quoi que ce soit.
