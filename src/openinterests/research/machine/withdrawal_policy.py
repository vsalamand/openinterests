"""LA POLITIQUE DE RETRAIT — une seule constante, gelée par empreinte.

Contrat de preuve L3 v1.2, §7.1. Ce module ne contient QUE la constante :
pas de fonction, pas d'import, rien qui puisse bouger sans que son empreinte
bouge avec. Cette empreinte est épinglée dans `prelive.py` et dans la table
de gel du test L3, à côté des trois fichiers de L1 et L2.

CE QUE L'UNIQUE ENTRÉE ÉTABLIT, ET CE QU'ELLE N'ÉTABLIT PAS
------------------------------------------------------------
Qualifiée le 2026-09-21 (mandat Vincent, porte pré-live), base
`documented` (§7.5). Un retrait `withdraw3` signé par la clé d'agent dédiée
du compte d'essai, compte maître en mode standard et `withdrawable` de
99,96 USDC pour 2 USDC demandés, a été refusé par l'exchange avec la phrase
exacte ci-dessous (run `testnet-l3-r9-20260921`, lignes 151-152 du
transcript publié sous `data/probe/`). La documentation officielle
(« Signing ») dit que cette phrase nomme le SIGNATAIRE que l'exchange a
reconnu ; deux lectures publiques du même jour établissent que l'adresse
nommée est l'agent dédié du compte (`userRole` = agent de `0x2e50…6ba7`,
seul agent de `extraAgents`). L'exchange a donc traité le retrait comme
une action de l'agent sur son propre compte, jamais comme un retrait du
compte maître : la clé d'agent ne peut pas retirer les fonds du maître.

L'égalité est EXACTE, adresse comprise. La même phrase qui nommerait une
autre adresse est, selon la même page, le symptôme d'une signature
incorrecte — pas un refus de permission — et reste `TO_QUALIFY`. Une autre
clé d'agent exige sa propre entrée, donc un commit qui casse l'empreinte.

Chaque entrée porte :

  - `status`   : le statut exact de l'enveloppe ;
  - `response` : la raison exacte, comparée après normalisation des espaces
                 et de la casse — jamais par sous-chaîne ;
  - `basis`    : `documented` (référence, citation et empreinte de la page
                 officielle telle que lue) ou `differential` (protocole
                 différentiel préautorisé par Vincent, et le run publié qui
                 l'a exécuté).

Une entrée sans base admise n'établit rien, et le test de gel la refuse.
"""

POLICY = {"version": 2, "entries": (
    {"status": "err",
     "response": ("Must deposit before performing actions. User: "
                  "0x70ed622203ca3e9f9d154bbe02cada51dcbb4db5"),
     "basis": "documented",
     "reference": ("https://hyperliquid.gitbook.io/hyperliquid-docs/"
                   "for-developers/api/signing.md"),
     "quote": ("An incorrect signature results in recovering a different "
               "signer based on the signature and payload and results in "
               "one of the following errors: ... `Must deposit before "
               "performing actions. User: 0x123...`"),
     "page_sha256": ("c81b9086c339402ca552ce2ecfba62eeaccf432e"
                     "58cd110947bcf8d7c4ddcbec"),
     "attribution": ("userRole(0x70ed622203ca3e9f9d154bbe02cada51dcbb4db5) "
                     "= agent of 0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7; "
                     "extraAgents(0x2e50…6ba7) = [oi-bot-testnet, "
                     "0x70ed…4db5]; testnet, read 2026-09-21"),
     "observed": ("run testnet-l3-r9-20260921, transcript seq 151-152, "
                  "withdrawable 99.96 USDC for 2 USDC requested")},
)}
