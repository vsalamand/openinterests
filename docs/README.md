# Carte de `docs/`

Ce que fait l'app : [`../README.md`](../README.md). Cette page dit où se trouve
chaque document et lequel fait foi. **Seule la première section décrit le
produit actuel** ; tout le reste est référence, preuve ou histoire, jamais une
instruction en cours.

## 1 · Le produit actuel — ce qui fait foi

| Document | Rôle |
|---|---|
| [`PILOTAGE.md`](PILOTAGE.md) | **Le seul document de l'état courant** : en service, phase, prochaines décisions, qui agit |
| [`LIVRAISON.md`](LIVRAISON.md) | **Le contrat de livraison** : niveaux de risque et leur preuve, chemin ordinaire, règles de merge, ce qui reste gelé, DORA |
| [`CONTRAT-CAPITAL.md`](CONTRAT-CAPITAL.md) 🔒 | **Le contrat de capital** : clé d'agent jamais maîtresse, consentement Mainnet explicite, `B_acc ≤ 50 $`. Gelé par empreinte ; toute révision est décidée par Vincent |
| [`machine/MANUAL-TRADE-PROCESS-MANDATE.md`](machine/MANUAL-TRADE-PROCESS-MANDATE.md) | **Le chantier en cours** : le trade manuel, de Markets à la position (révisions datées en tête) |
| [`machine/MOMENTUM-TESTNET.md`](machine/MOMENTUM-TESTNET.md) | Le contrat d'exécution sur Testnet, dont l'autorisation permanente (§6) |
| [`machine/MAINNET-READINESS-PLAN.md`](machine/MAINNET-READINESS-PLAN.md) | Le plan borné vers Mainnet, gardé derrière son propre GO |
| [`machine/STRATEGY-EXECUTION-MANDATE.md`](machine/STRATEGY-EXECUTION-MANDATE.md) | Le circuit d'ordre commun, que le trade manuel emprunte |
| [`machine/CAPITAL-PROFILE-MANDATE.md`](machine/CAPITAL-PROFILE-MANDATE.md) | Le cadrage de Profil › Capital and risk et de la règle de taille |
| [`machine/MOMENTUM-WEB-DECIDE.md`](machine/MOMENTUM-WEB-DECIDE.md), [`machine/MOMENTUM-TELEGRAM-UX.md`](machine/MOMENTUM-TELEGRAM-UX.md) | Décider sur le web ; le contrat des textes Telegram |
| [`machine/SPOT-STORE.md`](machine/SPOT-STORE.md), [`machine/VPS-UPGRADE-2026-11.md`](machine/VPS-UPGRADE-2026-11.md) | Exploitation : le magasin spot et sa sauvegarde ; le changement de VPS préparé, reporté |
| [`BRIQUES.md`](BRIQUES.md) | **Le registre du patrimoine technique** : à lire avant toute reconstruction, tout achat, toute suppression. `tests/test_briques_registry.py` le protège |
| [`DEVBOX.md`](DEVBOX.md), [`CI-LIMITS.md`](CI-LIMITS.md) | Outils : la machine de développement éphémère des campagnes de mutations ; ce que la CI ne prouve jamais |

Les écrans et textes validés par Vincent ne sont pas ici : ils sont les
références de `tests/fixtures/`. Les cadrages, maquettes et revues vivent dans
le dépôt séparé `vsalamand/openinterests-reviews`, cités par leur dossier
(par exemple `openinterests-reviews/48-modify-order`).

## 2 · Les stratégies — en pause, gardées pour leur reprise

Les stratégies ne sont plus présentées à l'utilisateur (Vincent, 2026-11-03),
mais leur code tourne et leur compatibilité future est voulue. Leurs mandats
restent la référence de ce code :

- le Builder et l'éditeur : `machine/STRATEGY-EDITOR-MANDATE.md`,
  `STRATEGY-BUILDER-V2-MANDATE.md`, `-V3-`, `-USABILITY-`,
  `STRATEGY-ACTIVATION-MANDATE.md`, `TIMEFRAME-CONFIGURATION-ENTRY-MANDATE.md` ;
- le produit swing : `machine/SWING-PRODUCT-MANDATE.md`,
  `SWING-MANDATE-CONCLUSION.md`, `SWING-TRADER-EXPERIENCE-MANDATE.md`, et
  [`strategies/`](strategies/) (six fiches candidates, leurs configurations
  lues par les tests) ;
- Momentum Breakout Swing, la première stratégie :
  `machine/MOMENTUM-BREAKOUT-SWING-MANDATE.md` et ses cadrages
  `MOMENTUM-*-FRAMING.md`, `MOMENTUM-RULES-V3-DRAFT.md`.

## 3 · Machine : l'ancien produit, et ce que l'app en réutilise

**Machine** (« Machine V2 », 2026-09-01 → 2026-09-24) est l'ancien produit de
l'époque de la recherche d'edge : une usine à candidats, une sonde, un canary
et une approbation par Telegram. **Ce n'est ni un cadrage produit actif ni une
autorité pour l'app actuelle.** Une empreinte dans `v5/FREEZE.json` protège un
document contre la modification ; elle ne le rend pas décisionnel. Le nom du
dossier `docs/machine/` et du package `research/machine/` est hérité : il
range aussi les mandats actuels des §1 et §2.

**Ce que l'app réutilise aujourd'hui** (imports vérifiés le 2026-11-08 depuis
`momentum_breakout/`, `paper/`, `recommendations_telegram.py` et les services
du négociant et des notifications) : le noyau d'exécution
`research/machine/execution.py`, `wiring.py`, `hl_transport.py`, une constante
de `prelive.py`, la chaîne d'intention et d'approbation `research/machine/l4/`
(intention, cycle de vie, ordre approuvé, consommation, expiration,
proposition, émission, transport Telegram, registre) et l'empreinte des
modules de `l4/canary_plan.py`, qui vérifie le code en service. La sonde, le
canary et la tour de contrôle ne servent qu'aux scripts de Machine. L'usage
actuel de ces composants est réglé par le §1 — contrat de capital, contrat
d'exécution Testnet, circuit d'ordre commun, livraison. Ces documents les
**expliquent** ; ils ne les gouvernent pas :

| Document | Ce que c'est |
|---|---|
| `machine/EXECUTION-PROPRIETES.md` | Les propriétés, scénarios et tests du noyau d'exécution réutilisé |
| [`tranches/`](tranches/) | Les briefs du 2026-09-08 au 2026-09-21, cités par les docstrings de `l4/` |
| `machine/MUTATION-EXECUTION.json` | La frontière de la campagne de mutations que l'outillage actuel relit (`analysis/qa.py`, `scripts/mutate_execution.py`) |

**L'histoire de Machine** — conservée pour la traçabilité, jamais un argument :

| Document | Ce que c'est |
|---|---|
| [`MACHINE-V2.md`](MACHINE-V2.md) 🔒 | La conception de Machine, journal des révisions en tête. Son empreinte reste épinglée dans `v5/FREEZE.json` : protégé comme tout fichier épinglé (exclusion de merge de `LIVRAISON.md`) tant que la contradiction avec sa mention « document vivant » n'est pas clarifiée (Vincent, 2026-11-08) |
| `machine/GATE-CAPITAL-2026-09-22.md`, `PORTE-PRE-LIVE.md`, `CANARY-TESTNET-2026-09-21.md`, `CANARY-MAINNET-2026-09-22.md`, `machine/canary/`, `CANARY-TESTNET-PROTOCOLE.md` | La chaîne de preuve du premier aller-retour réel (canary Testnet puis Mainnet) et de la gate de capital, citée par le plan Mainnet |
| `machine/L3-PLAN.md`, `L3-PILOT-CONTRACT.md` (+ addendum), `PROBE-AUTHORIZATION.md`, `PLAN-EXECUTION-EXTERNE.md`, `CLOTURE-EXECUTEUR-2026-09-02.md` | Le premier contact Testnet : plan, contrat du pilote de sonde, autorisation de campagne, exécution externe (citée par `CONTRAT-CAPITAL.md`), clôture de l'exécuteur rejeté |
| `machine/CONTROL-TOWER.md`, `REGISTRY.jsonl`, `MACHINE-FACTS.jsonl`, `DATA-EPOCHS.md`, `E2-DIAGNOSTIC-MANIFEST.md`, `machine/e2/` | La tour de contrôle des candidats de recherche et ses registres, figés au 2026-09-18, lus par le code de la tour |
| `machine/MVP1-PAPER-CONTRACT.md`, `machine/DRIVER*.json` | Le pilote paper, banc d'essai de Machine (son service tourne encore) |

Ils restent en place : le code les cite par leur chemin, les uns citent les
autres, et la gate de capital s'appuie sur leur chaîne.

**Autres époques, gardées pour le code qui les cite** : `machine/MVP2-*` et
`machine/t3/` (spécialistes et création conversationnelle, abandonnés) ;
`machine/CHECKPOINT-TESTNET-*.md` et `reviews/CAMPAIGN-2026-10-18.md` (campagnes
de qualification Testnet, abandonnées le 2026-11-02 au profit de
l'environnement permanent).

## 4 · Le registre de recherche — immobile

La recherche d'edge est close (expériences 1 à 3 tuées ; Vincent,
2026-09-24). Son registre reste à ces chemins parce que
[`v5/FREEZE.json`](v5/FREEZE.json) épingle leurs empreintes sha256 et que le
code de recherche et la validation historique de la CI les lisent. **Rien ici
ne se modifie, rien ne fonde une décision produit.**

| Chemin | Contenu |
|---|---|
| `ROADMAP-V5.2.md` 🔒, `ROADMAP-V5.md` 🔒, `ROADMAP-V5.1.md` 🔒, [`GUIDE.md`](GUIDE.md) | La spécification de recherche V5.2, ses deux premiers jets, son guide de lecture |
| `EXPERIMENT-2-PROPOSAL.md` 🔒, `EXPERIMENT-3-M1-PROTOCOL.md` 🔒, `EXPERIMENT-3-CANDIDATE.md` | Les protocoles d'expérience et le candidat M1-C1 (empreinte dans `FREEZE.json`) |
| `PREREGISTRATIONS.jsonl` | Le registre append-only des pré-enregistrements et des révisions gelées |
| [`v5/`](v5/) | Verdicts, budget de regards, recensements, dossiers de revue adverse, `FREEZE.json` |

## 5 · Ce qui a été retiré de `main`, et comment le relire

Le 2026-11-08, les documents d'époques révolues qu'aucun code, test, script
ni configuration ne lit ont quitté `main` (129 fichiers) :

- le produit éditorial et sa recherche v1 → v4 : `RULESET`, `PANEL-FINDINGS`,
  `LEXICON`, `voice-rubric`, `GALAXY-ROADMAP`, `IDEA-ENGINE`, `IDEA-POOL`, les
  six `INTRADAY-*`, `PRODUIT-ROADMAP`, `RESEARCH-FINDINGS`,
  `RESEARCH-INTEGRITY`, `COVERAGE-MAP`, `SURFACES`, `SHADOW-CARDS`,
  `SWING-V2-RULES-REVIEW`, `ROUND-1-HYPOTHESES`, `CAPITAL-RULES`, `BACKLOG`,
  `PLAN-FINIR`, `WEEKLY-REVIEW`, et les dossiers `archive/` et `consult/` ;
- des états périmés : la photographie du 2026-08-31 (`ETAT`), l'inventaire
  VPS du 2026-09-01 (`VPS-INVENTAIRE`), l'ancien état pour ChatGPT
  (`CHATGPT-HANDOFF`) ;
- l'époque des spécialistes : `specialists/` (value pullback v1) et
  `reviews/artifacts/`, copies d'artefacts remplacées par le dépôt
  `openinterests-reviews`.

Ils restent intacts au tag **`docs-before-cleanup-2026-11-08`** :

```
git show docs-before-cleanup-2026-11-08:docs/RULESET.md        # un fichier
git ls-tree -r --name-only docs-before-cleanup-2026-11-08 docs/ # la liste
```

Un chemin `docs/…` cité quelque part mais absent de `main` se relit à ce tag.
Le produit éditorial v4 et son code vivent au tag `legacy-v4-2026-09-21`.
