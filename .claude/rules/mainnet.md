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

- Écrire un script de `deploy/` est de l'agent ; l'exécuter sur Mainnet revient à Vincent : une installation ou un
  remplacement part sur son GO qui nomme le commit (skill `deployer-mainnet`, invoqué à la main). Toute commande SSH
  vers la machine Mainnet est une règle `ask`.
- `deploy/mainnet-env.sh` refuse un commit sans la fiche de sa preuve complète (`proof_holds`,
  `scripts/full_suite_green.py <sha> --record`) et laisse servie la version en place quand une lecture échoue.
- L'interrupteur de commerce (`trading.env`) et le fichier GO sont les gestes de Vincent (`docs/machine/MAINNET-GO.md`) :
  le code vérifie la version réellement installée et ne peut pas modifier sa propre autorisation.
  L'agent ne les écrit jamais.
- Mainnet exige son consentement explicite dans le code ; la clé d'agent n'est jamais la clé maître. Retirer une de ces
  protections d'un test est un arrêt.
- Mainnet en lecture seule pour tout diagnostic ; `UNKNOWN` n'est jamais `FLAT`.
