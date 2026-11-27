---
paths:
  - ".github/workflows/**"
  - "scripts/ci_select.py"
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
- Une PR paie les tests que son changement concerne (graphe de dépendances, plus le noyau du capital) ; un chemin que
  rien ne place paie tout. La preuve complète tourne chaque nuit sur `main` (`browser-nightly.yml`) ; une PR ne
  fusionne pas sans une preuve verte de moins de 36 heures.
- Le compteur de minutes observe et explique, il ne décide rien ; le budget GitHub alerte à 75 et 90 %, sans arrêt
  (Vincent, 2026-11-26). Changer le budget ou la facturation revient à Vincent.
- `merge_when_green.sh` reste le chemin unique de toute fusion : il refuse un brouillon, `stop`, `checkpoint`, la
  colonne de Vincent (`pr_says.py --reserved`, lu sur `origin/main`, jamais dans la copie fusionnée), une preuve de
  `main` périmée, une description sans ses points.
- La CI tourne sur doublures (`docs/CI-LIMITS.md`) : aucun testnet, aucune clé, aucun capital.
