---
paths:
  - "deploy/**"
  - "docs/machine/MAINNET-GO.md"
  - "docs/machine/MAINNET-READINESS-PLAN.md"
  - "docs/machine/BETA-MAINNET-MANDATE.md"
  - "src/openinterests/orders/mainnet_go.py"
  - "scripts/full_suite_green.py"
---

# Mainnet

- Installer sur Mainnet un commit de `main` prouvé selon le risque (preuve complète verte ; ou fiche locale de
  `scripts/deliver.py` quand aucun chemin de `deploy/capital-paths.txt` n'a changé depuis le commit servi, la preuve
  complète quotidienne de la tête de `main` jouée après et la dernière version prouvée remise sur un test du produit
  rouge : circuit allégé, 2026-12-15 ; preuve quotidienne, 2026-12-17) est le
  geste de l'agent, que `deliver.py` joue sous le jugement de `scripts/mainnet_guard.py` (Vincent,
  2026-11-28 : « Avance en autonomie jusqu'à la livraison du chantier. Nous avions revu les process pour que je ne sois
  pas sollicité à chaque go ») : sa fiche déposée, puis `deploy/mainnet-swap.sh <sha>` lancé détaché sur la machine
  (skill `deployer-mainnet`). Les règles du mode automatique (`.claude/auto-mode.json`) laissent passer ses lectures et cette installation
  sans clic ; `scripts/mainnet_guard.py` ne demande le clic de Vincent que pour une action destructrice (Vincent,
  2026-11-30 : « arrete completement de me demander de valider des commandes », « je ne veux pas de garde, sauf si
  c'est une action destructrice de ») : données supprimées ou écrasées hors `/tmp`, service arrêté ou relancé hors
  bascule, écriture sous `/etc/openinterests-mainnet` autre qu'une fiche de preuve, secret lu, commit hors `main` ou
  copie de la bascule autre que celle du clone ; fermé par défaut (revue de sécurité lue le 2026-12-01, « ok » de
  Vincent) : code inline que le garde ne sait pas lire (`perl -e`, `node -e`, un Python ou un `awk` qui fait plus que
  lire et imprimer), programme inconnu qui nomme `/var/lib/openinterests-mainnet`, `/srv`, `/etc/openinterests-mainnet`
  ou le clone, `git` qui écrit hors `/tmp` par son option ; un texte qui cite ces commandes sans les exécuter (fichier,
  description de PR, message de commit) ne demande rien ; lectures, bascule, `mainnet-env.sh check|inspect|replace|prepare|landing`
  sur un commit de `main` et fusions passent sans clic.
- `deploy/mainnet-env.sh` refuse un commit sans la fiche de sa preuve (`proof_holds`) : la complète
  (`scripts/full_suite_green.py <sha> --record`), ou la locale de `scripts/deliver.py` quand tout le diff depuis la
  version servie, qui doit en descendre, ne touche aucun chemin du capital (`deploy/capital-paths.txt`), n'ajoute aucun
  fichier sous `src/` et qu'aucun retour arrière n'est marqué sur la machine depuis la dernière preuve complète ; il laisse servie la version en place quand une
  lecture échoue.
- La bascule est de l'agent, la décision de commerce de Vincent : `deploy/mainnet-swap.sh` ne part que si le GO en
  vigueur nomme la version servie et que l'interrupteur (`trading.env`) est là ; il ferme le commerce, remplace, réécrit
  le seul champ `commit` du fichier GO sur la version servie, rouvre et contrôle. Ouvrir ou fermer le commerce comme
  décision, écrire un GO, changer sa portée, sa fenêtre ou son origine : ses gestes (`docs/machine/MAINNET-GO.md`).
  Le code vérifie la version réellement installée à chaque entrée.
- Mainnet exige son consentement explicite dans le code ; la clé d'agent n'est jamais la clé maître. Retirer une de ces
  protections d'un test est un arrêt.
- Mainnet en lecture seule pour tout diagnostic ; `UNKNOWN` n'est jamais `FLAT`.
