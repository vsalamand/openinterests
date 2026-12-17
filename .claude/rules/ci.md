---
paths:
  - ".github/workflows/**"
  - "scripts/ci_select.py"
  - "scripts/merge_when_green.sh"
  - "scripts/merge_guard.py"
  - "scripts/full_suite_green.py"
  - "scripts/actions_minutes.py"
---

# Validation et fusion

- Une PR ordinaire joue localement les tests concernés avec
  `python3 scripts/local_tests.py --base <sha-base>`. Le cas qui a motivé le changement, les contrôles de capital
  ou les parcours concernés se nomment dans la preuve et se jouent si le périmètre le demande. Une revue
  indépendante approuve cette tête et cette base. La PR porte les traces, et Chief remet les deux reçus au garde.
- `scripts/merge_when_green.sh <n> --proof <fichier>` lance le garde de `main`. Il vérifie la politique GitHub,
  les SHA, le brouillon, `stop`, `checkpoint`, la colonne de Vincent, la description et les PR qui touchent les mêmes
  fichiers. Un changement de tête ou de base impose une nouvelle preuve locale et une nouvelle revue.
- Le ruleset réserve les fusions par PR à l’App dédiée. Chief détient son jeton sur une seule machine et utilise
  le garde sous verrou commun. Le [mode opératoire](../../docs/ci-pilote.md) décrit les preuves et la bascule.
- La preuve complète (`browser-nightly.yml`) ne part que par `scripts/deliver.py`, avant l'installation quand le diff
  depuis le commit servi change un chemin du capital (`deploy/capital-paths.txt`), et chaque jour à 03:00 UTC sur la
  tête de `main`, la preuve de toutes les livraisons rapides servies depuis la dernière prouvée ; jamais à la main (`scripts/proof_dispatch_guard.py`). Le compteur observe
  les minutes Actions. Le budget est de 3 000 minutes facturées par mois (`AGENTS.md`) :
  `python3 scripts/actions_minutes.py budget` avant tout dispatch.
