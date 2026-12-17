# Carte de `docs/`

Ce que fait l'app : [`../README.md`](../README.md). Cette page dit où se trouve
chaque document et lequel fait foi. **Seule la première section décrit le
produit actuel** ; tout le reste est référence, preuve ou histoire, jamais une
instruction en cours.

## 1 · Le produit actuel — ce qui fait foi

| Document | Rôle |
|---|---|
| [`PILOTAGE.md`](PILOTAGE.md) | **Le seul document de l'état courant** : en service, phase, prochaines décisions, qui agit |
| [`../CLAUDE.md`](../CLAUDE.md), [`../.claude/rules/`](../.claude/rules/), [`../.claude/skills/`](../.claude/skills/) | **Le process** : ce qui revient à Vincent et ce que l'agent fait seul, appliqué par `.claude/settings.json` et le script de fusion ; les règles d'un domaine ; les procédures de cadrage, livraison et qualité, DORA. L'ancienne page de livraison, retirée le 2026-11-27 : `git show 2efad1c5:docs/LIVRAISON.md` |
| [`CONTRAT-CAPITAL.md`](CONTRAT-CAPITAL.md) 🔒 | **Le contrat de capital** : révision R5 : clé d'agent jamais maîtresse, consentement Mainnet explicite, chaque entrée confirmée par Vincent ; paramètres économiques au Profil, aucun montant. Protégé par empreinte (`../CLAUDE.md`) ; toute révision est décidée par Vincent |
| [`machine/MANUAL-TRADE-PROCESS-MANDATE.md`](machine/MANUAL-TRADE-PROCESS-MANDATE.md) | **Le chantier en cours** : le trade manuel, de Markets à la position (révisions datées en tête) |
| [`machine/STRATEGIES-IDEAS-MANDATE.md`](machine/STRATEGIES-IDEAS-MANDATE.md) | Le chantier Strategies : Ideas en deux colonnes Long et Short, Library à la place du Playbook, la liste d'idées sur l'actif, la colonne Trade Ideas retirée de Markets (ratifié le 2026-11-14) |
| [`machine/IDEAS-MANDATE.md`](machine/IDEAS-MANDATE.md) | Le chantier Trade Ideas : stratégies simples actives, idées dans Markets et sur la page de l'actif, « Use this plan », lectures de Data, notification (ratifié le 2026-11-12) |
| [`machine/BETA-MAINNET-MANDATE.md`](machine/BETA-MAINNET-MANDATE.md) | Le projet de mandat de la bêta Mainnet, révision 3 du 2026-11-16 : application partagée où le compte est une donnée, signature dans le navigateur de l'utilisateur, ordres et protections tenus par Hyperliquid, gestion manuelle conservée, deux chantiers, organisation cible du code, critères de construction et portes (**ratifiée** par Vincent le 2026-11-16) ; complément 3.1 — parité fonctionnelle, stratégies personnelles publiables (**ratifié** le 2026-11-16) |
| [`machine/METRICS-MANDATE.md`](machine/METRICS-MANDATE.md) | Le chantier des métriques : familles, Volume ×, vues de Markets, Data sur une période, fiches (ratifié le 2026-11-11) |
| [`machine/MOMENTUM-TESTNET.md`](machine/MOMENTUM-TESTNET.md) | Le contrat d'exécution sur Testnet, dont l'autorisation permanente (§6) |
| [`machine/MAINNET-READINESS-PLAN.md`](machine/MAINNET-READINESS-PLAN.md) | Le plan borné vers Mainnet, gardé derrière son propre GO |
| [`machine/STRATEGY-EXECUTION-MANDATE.md`](machine/STRATEGY-EXECUTION-MANDATE.md) | Le circuit d'ordre commun, que le trade manuel emprunte |
| [`machine/CAPITAL-PROFILE-MANDATE.md`](machine/CAPITAL-PROFILE-MANDATE.md) | Le cadrage de Profil › Capital and risk et de la règle de taille |
| [`machine/MOMENTUM-WEB-DECIDE.md`](machine/MOMENTUM-WEB-DECIDE.md), [`machine/MOMENTUM-TELEGRAM-UX.md`](machine/MOMENTUM-TELEGRAM-UX.md) | Décider sur le web ; le contrat des textes Telegram |
| [`machine/SPOT-STORE.md`](machine/SPOT-STORE.md), [`machine/VPS-UPGRADE-2026-11.md`](machine/VPS-UPGRADE-2026-11.md) | Exploitation : le magasin spot et sa sauvegarde ; le changement de VPS préparé, reporté |
| [`DESIGN-SYSTEM.md`](DESIGN-SYSTEM.md) | **Le design system** : règles d'interface de Vincent, jetons, composants et états ; toute maquette et tout écran s'y vérifient. `tests/test_design_system.py` le protège |
| [`EXPERIENCE.md`](EXPERIENCE.md) | **La référence d'expérience** : les principes, l'écran de référence de chaque tâche et les neuf contrôles mesurables qu'une maquette passe avant que Vincent la voie (audit UX du 2026-12-16) ; le design system reste l'autorité des jetons et composants |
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

## 3 · Machine : ce que l'app en réutilise

**Machine** (« Machine V2 », 2026-09-01 → 2026-09-24) est l'ancien produit de
l'époque de la recherche d'edge : une usine à candidats, une sonde, un canary
et une approbation par Telegram. **Ce n'est ni un cadrage produit actif ni une
autorité pour l'app actuelle** ; son histoire est dans [`history/`](history/)
(§4). Le nom du dossier `docs/machine/` est
hérité : il range les mandats actuels des §1 et §2.

**Ce que l'app réutilise aujourd'hui** (imports vérifiés depuis les services
du VPS) : le noyau d'exécution `execution/execution.py`, `wiring.py`,
`hl_transport.py`, `prelive.py`, la chaîne d'intention et d'approbation
`execution/l4/` (intention, cycle de vie, ordre approuvé, consommation,
expiration, proposition, émission, transport Telegram, registre) et
l'empreinte des modules de `l4/canary_plan.py`, qui vérifie le code en
service. Leur usage est réglé par le §1 ; ces documents les **expliquent** :

| Document | Ce que c'est |
|---|---|
| `machine/EXECUTION-PROPRIETES.md` | Les propriétés, scénarios et tests du noyau d'exécution réutilisé |
| `machine/MUTATION-EXECUTION.json` | La frontière de la campagne de mutations que l'outillage actuel relit (`analysis/qa.py`, `scripts/mutate_execution.py`) |

**Encore lus par du code en service**, hors du parcours présenté : le pilote
paper (`machine/MVP1-PAPER-CONTRACT.md`, `machine/DRIVER*.json`, que lit son
service) et le contrat des spécialistes (`machine/MVP2-SPECIALIST-CONTRACT*.md`,
service d'administration). Ces deux services sont l'ancien produit des
spécialistes ; leur arrêt est une décision distincte, et leurs documents
suivront leur code. Range Reclaim, l'une de leurs familles, n'est **pas une
stratégie en attente** et aucune reprise n'est prévue ; son code reste
seulement tant que ces services tournent, parce que leurs journaux peuvent la
nommer et la relisent à chaque passage.

## 4 · L'histoire — [`history/`](history/)

Tout ce que le produit actuel n'utilise plus, rangé hors de la racine
(décision Vincent, 2026-11-09) : **plus rien n'y est gelé ni exclu du merge**,
Git garde chaque version, et rien n'y fonde une décision. Le code qui les
lisait a quitté `main` le 2026-11-09 (tag `code-before-cleanup-2026-11-09`) ;
seuls le canary et l'outillage de mutations relisent encore le protocole du
canary Testnet.

| Chemin | Contenu |
|---|---|
| `history/ROADMAP-V5.2.md`, `ROADMAP-V5.md`, `ROADMAP-V5.1.md`, `GUIDE.md` | La spécification de la recherche d'edge, ses deux premiers jets, son guide de lecture |
| `history/EXPERIMENT-2-PROPOSAL.md`, `EXPERIMENT-3-M1-PROTOCOL.md`, `EXPERIMENT-3-CANDIDATE.md`, `PREREGISTRATIONS.jsonl` | Les protocoles d'expérience, le candidat M1-C1, le registre des pré-enregistrements |
| `history/v5/` | Verdicts, budget de regards, recensements, revues adverses, `FREEZE.json` (les empreintes telles qu'elles étaient) |
| `history/MACHINE-V2.md` | La conception de Machine, journal des révisions en tête |
| `history/machine/` | Machine : la chaîne de preuve du canary Testnet puis Mainnet et de la gate de capital (citée par le plan Mainnet), le premier contact Testnet (L3, sonde, exécution externe citée par `CONTRAT-CAPITAL.md`), la tour de contrôle et ses registres, les diagnostics E2 ; la création conversationnelle abandonnée (`MVP2-T3-*`, `t3/`) et le mandat
Range Reclaim (`MVP2-T2-MANDATE.md`) ; les préparations des campagnes Testnet abandonnées |
| `history/tranches/` | Les briefs de livraison de Machine, du 2026-09-08 au 2026-09-21, cités par les docstrings du code réutilisé |
| `history/reviews/` | Le bilan de la campagne Testnet du 2026-10-18 |

Un document cité ailleurs sous son ancien chemin (`docs/MACHINE-V2.md`,
`docs/machine/GATE-CAPITAL-…`, `docs/tranches/…`) est le même fichier, sous
`history/`. Les modules dont le négociant vérifie l'empreinte (`l4/`, le noyau
d'exécution) gardent leurs anciens renvois : les modifier, même en
commentaire, changerait cette empreinte.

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
