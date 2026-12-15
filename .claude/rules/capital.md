---
paths:
  - "src/openinterests/orders/**"
  - "src/openinterests/execution/**"
  - "src/openinterests/account/**"
  - "docs/CONTRAT-CAPITAL.md"
---

# Capital

- Le contrat de capital (`docs/CONTRAT-CAPITAL.md`, révision R8) : pour chaque utilisateur, la clé d'agent née et
  gardée dans son navigateur, le consentement Mainnet, chaque ordre décidé, confirmé et signé par lui, aucun
  automatisme ; le dépôt et le retrait ses gestes ; les paramètres économiques à son Profil, sans aucun montant. Il est
  protégé par son empreinte (CLAUDE.md) et par une règle deny : toute modification est une révision hashée que Vincent
  décide.
- Une protection de clé, de capital, de Mainnet ou de position ne se relâche jamais pour gagner du temps.
- Le code ici fusionne sur sa preuve : un test qui échoue sans le changement, les mutations ciblées du défaut tuées
  pour ce que Testnet exécute, la revue adverse (agent `relecteur-adverse`) pour les ordres, la signature, les clés et l'isolation des
  comptes (skill `qualite`, §3). L'usage en capital réel attend la preuve du commit sur `main` selon le risque : la
  preuve complète verte avant l'installation dès qu'un chemin du capital a changé depuis le commit servi
  (`deploy/capital-paths.txt`, tout le code ici compris), la fiche locale sinon ; puis son installation par l'agent
  sous le GO de Vincent en vigueur (`.claude/rules/mainnet.md`).
- `src/openinterests/execution/withdrawal_policy.py` est épinglé octet pour octet (`tests/test_probe.py`).
- Une position par `(coin, hypothèse)` ; `UNKNOWN` n'est jamais `FLAT` ; un état inconnu ne se déduit jamais d'un
  échec de lecture.
