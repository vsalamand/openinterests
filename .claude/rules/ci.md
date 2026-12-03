---
paths:
  - ".github/workflows/**"
  - "scripts/ci_select.py"
  - "scripts/ci_delivery_lane.py"
  - "scripts/ci_ask.sh"
  - "scripts/merge_when_green.sh"
  - "scripts/full_suite_green.py"
  - "scripts/actions_minutes.py"
---

# CI et fusion

- Un workflow ou `ci_select.py` se changent sans ratification : un retour arrière les défait. Leur test d'abord
  (`tests/test_ci_budget.py`, `tests/test_ci_triggers.py`). Le script de fusion, `pr_says.py`, `.claude/settings.json`
  et ses hooks sont les garde-fous : une PR qui les touche revient à Vincent (`tests/test_merge_when_green.py`).
- `tests.yml` ne se déclenche qu'au passage d'une PR à « prête » ; une poussée ne lance rien ; `scripts/ci_ask.sh <n>`
  demande une tête. Aucun autre événement ne lance ni ne saute un job : un check « skipped » serait pris pour vert.
- CI et garde classent le diff Git entre les SHA de base et de tête avec `scripts/ci_delivery_lane.py` de la base
  `main`. Le pilote couvre un seul changement à la fois parmi l'image de partage publique, l'habillage de la
  description du panneau d'actif et le libellé du lien public vers `#how`. Il exige l'inventaire, les tests ciblés
  et le SDK. Le circuit complet garde le graphe, le noyau du capital et les tests lourds concernés.
  Un chemin que le sélecteur ne place pas paie tout. Une seconde tentative de `tests.yml` échoue avant l'installation.
- La preuve complète de `main` tourne le lundi à 02 h 40 UTC. Le garde exige un dernier verdict vert depuis
  au plus 180 heures pour le circuit complet. Pour le pilote, elle sert à la surveillance.
- Le compteur de minutes observe et explique, il ne décide rien ; le budget GitHub alerte à 75 et 90 %, sans arrêt
  (Vincent, 2026-11-26). Changer le budget ou la facturation revient à Vincent.
- `merge_when_green.sh` reste le chemin unique de toute fusion : il refuse un brouillon, `stop`, `checkpoint`, la
  colonne de Vincent (`pr_says.py --reserved`, lu sur `origin/main`), une preuve de `main` périmée en circuit complet
  et une description sans ses points. Le [brief du pilote](../../docs/ci-pilote.md) décrit les traces par SHA.
- La CI tourne sur doublures (`docs/CI-LIMITS.md`) : aucun testnet, aucune clé, aucun capital.
