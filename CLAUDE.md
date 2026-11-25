# OpenInterests — mémoire projet

**Une app pour aider les traders à suivre facilement un process de trading de
bout en bout** : découvrir dans Markets, ouvrir la page d'un asset, préparer
le trade et son risque, l'exécuter sur Hyperliquid après décision de
l'utilisateur, le suivre, le retrouver dans le Journal. L'utilisateur décide
toujours (cap : [`docs/PILOTAGE.md`](docs/PILOTAGE.md) §1). Un lecteur : Vincent.
**Répondre en français ; code, commits et docs techniques en anglais.**
Le VPS UE exécute la production ; ce repo est tout le système.

**Pilotage — lire d'abord [`docs/PILOTAGE.md`](docs/PILOTAGE.md)** (règle
Vincent 2026-09-01) : le point unique « où/pourquoi/ensuite/qui », à
rafraîchir à chaque changement de phase, et dont le format en 5 points ouvre
chaque nouvelle conversation et chaque décision importante. Vincent ne
transporte plus le contexte : les passages Claude ↔ ChatGPT passent par les
artefacts et la boucle de revue, bornés à une décision par échange.

**Pour se situer :** [`README.md`](README.md) (ce que fait l'app, le code en
30 secondes) · état courant → [`docs/PILOTAGE.md`](docs/PILOTAGE.md), seul à
le porter · carte de `docs/`, ce qui fait foi et ce qui est histoire →
[`docs/README.md`](docs/README.md)

---

## 1. Ce qui fait foi — ne pas se tromper de source

| Chemin | Rôle | Règle |
|---|---|---|
| `docs/PILOTAGE.md` | 🟢 l'état courant et les prochaines décisions | Se réécrit, ne s'empile pas |
| le mandat que PILOTAGE désigne, sous `docs/machine/` | 🟢 le chantier en cours — PILOTAGE seul le nomme | Ratifié par Vincent ; ses révisions sont datées en tête |
| `docs/LIVRAISON.md` | 🟢 livraison, preuve, merge | Une seule autorité (§6) |
| `docs/CONTRAT-CAPITAL.md` | 🟢 contrat de capital, protégé par empreinte | Révision R6 : clé d'agent jamais maîtresse, consentement Mainnet explicite, chaque entrée confirmée par Vincent ; paramètres économiques au Profil, aucun montant. Toute modification = révision hashée décidée par Vincent ; son empreinte est dans `docs/LIVRAISON.md` |
| `docs/machine/MOMENTUM-TESTNET.md`, `MAINNET-READINESS-PLAN.md` | 🟢 l'exécution sur Testnet ; le chemin vers Mainnet | Mainnet est une décision distincte, avec son propre GO |
| `tests/fixtures/` | 🟢 les écrans et textes validés par Vincent | Exclusions de merge de `docs/LIVRAISON.md` |
| `docs/history/` | ⚫ tout ce que le produit n'utilise plus : la recherche d'edge, Machine (l'ancien produit), les chantiers abandonnés | **Jamais une autorité pour l'app.** Plus rien n'y est gelé ni exclu du merge (décision Vincent 2026-11-09). Contenu : `docs/README.md` §4 ; ce que l'app réutilise de Machine : §3 |

**Époques révolues.** Tout document parlant de briefs, cartes, panel, comex,
harvest X, confluence, veto = roadmaps v1 → v4 ; la machine de recherche
d'edge est close (2026-09-24) ; le catalogue de spécialistes et la création
conversationnelle sont abandonnés (2026-09-29). **Machine** (« Machine V2 »),
l'exécuteur de la recherche d'edge, est un ancien produit : l'app réutilise
son noyau d'exécution et sa chaîne d'approbation, jamais ses documents comme
cadrage. Un document de ces époques n'est jamais un argument. Les
stratégies sont en pause dans le parcours présenté (2026-11-03) ; leur code
et leurs contrats sont conservés pour leur reprise.

**Le gel de la recherche est levé** (décision Vincent 2026-11-09).
L'invariant 10/19 — un protocole gelé ne se modifie jamais pour faire passer
un critère — protégeait des résultats d'expérience ; aucune expérience n'est
ouverte. `FREEZE.json` et le registre sont de l'histoire sous
`docs/history/`, que Git garde version par version. Seul le contrat de
capital reste protégé par empreinte.

---

## 2. Ce qui est sur `main`, et où vit l'histoire

```
✅ SUR MAIN — le produit
   src/openinterests/app/        le service web et les pages
   src/openinterests/account/    connexion, session, données personnelles, Profil et risque
   src/openinterests/market/     réseau, lectures et leur budget, bougies, faits, captures, graphique
   src/openinterests/ideas/      stratégies (strategies/, en pause), moteur, idées, détection Momentum
   src/openinterests/orders/     plan, tailles et prix, préparation, actions signées, états d'un trade ;
                                 orders/manual.py : le trade manuel, sans stratégie
   src/openinterests/execution/  le négociant, la chaîne d'approbation (l4/), le transport, noyau d'exécution
                                 hérité de Machine ; sonde et canary encore là (empreinte du négociant, mutations)
   src/openinterests/simulation/ le pilote paper et ses modèles
   src/openinterests/notify/     Telegram
   scripts/machine/, deploy/                      services du VPS ; le déploiement Testnet : scripts/deploy_testnet.sh (§4)
   analysis/qa.py, deploy/run-qa.sh               contrôle qualité par modèle, à la demande
   scripts/mutate_execution.py, scripts/devbox/   campagne de mutations (gates de capital), machine éphémère

✅ SUR MAIN — ce qui reste de la recherche d'edge (§3)
   simulation/exp1/engine.py (ses modèles de fill, importés par le pilote paper), scripts/archive_hl.py, data/hl/
   docs/history/   roadmaps V5, protocoles, registre, verdicts, FREEZE.json, MACHINE-V2.md

🏷 AU TAG code-before-cleanup-2026-11-09 — le code retiré de main le 2026-11-09
   le moteur d'expérience hors engine.py, research/prereg.py, la tour de contrôle et la
   batterie de stress de Machine, l'ancienne détection Momentum ; liste dans
   docs/BRIQUES.md, lisible par `git show code-before-cleanup-2026-11-09:<chemin>`.

🏷 AU TAG docs-before-cleanup-2026-11-08 — les documents retirés de docs/ le 2026-11-08
   v1 → v4, archive/, consult/, ETAT, specialists/, reviews/artifacts/ ; liste dans
   docs/README.md §5, lisibles par `git show docs-before-cleanup-2026-11-08:docs/<chemin>`.

🏷 AU TAG legacy-v4-2026-09-21 — le produit éditorial v4 et ses collecteurs
   cards, intraday, renderers, data/adapters, analysis/*, runners et crons VPS,
   surveillance v4 (watchdog, health_check, smoke), leurs tests et workflows.
   Retirés de main et de la CI le 2026-09-21 (décision Vincent) ; lisibles par
   `git show legacy-v4-2026-09-21:<chemin>`, restaurables par `git checkout`.
```

L'organisation cible du mandat bêta (§10.3) est en place depuis l'étape 5
(`docs/machine/ORG-STEP-5.md`) : `research/` et `momentum_breakout/` n'existent
plus ; les noms vivants sur le serveur (unités, dossiers de données, variables)
restent ceux d'avant.

**Patrimoine technique — [`docs/BRIQUES.md`](docs/BRIQUES.md) fait foi**
(règle de conservation, Vincent 2026-08-31) : l'abandon d'un produit ou d'une
stratégie ne décide pas du sort de ses composants — ils sont conservés par
git, au tag, pas par leur présence sur `main`. Consulter le registre AVANT
toute reconstruction ou achat ; protection effective par
`tests/test_briques_registry.py` (un chemin enregistré doit être sur `main`
ou servi au tag). Les connecteurs Binance/Deribit, CVD, volume profile,
métriques options, assemblage et collecteurs HL restent des CAPACITÉS du
projet, récupérables en une commande.

---

## 3. Ce qui reste de la recherche d'edge

Rien ici ne fonde une décision produit.

| Composant | Ce qu'il fait | Ce qu'il faut savoir |
|---|---|---|
| `src/…/simulation/exp1/engine.py` | Les modèles de fill et de glissement | Le pilote paper en importe `MODELS` et `slip_for_rank`. Ses fonctions de résolution (`resolve_trade`, `resolve_hold`) n'ont plus d'appelant ; le reste du moteur d'expérience est au tag `code-before-cleanup-2026-11-09` |
| `scripts/archive_hl.py` | L'archive | Append-only gz des fenêtres glissantes HL. 4h ≈ 5 000 bougies = 833 j · 5m = 17 j · funding backfillé depuis 2023-05. Cron arrêté le 2026-09-18 (décision Vincent) : ~1 060 bougies 4h quittent chaque jour la fenêtre de HL sans être archivées |
| `data/hl/` | L'archive elle-même | **Committée** : c'est l'assurance contre une purge amont, et le périmètre des spécialistes la lit encore. Les délistés servent encore leur historique (vérifié 10/10) |
| `tests/test_exp1_golden.py` | Le jeu doré | Écrit **avant** le moteur, dérivé à la main. Un désaccord résolu : la MAIN avait tort (mécanisme R-07) |

---

## 4. Environnement

| | |
|---|---|
| **Python de ce Mac** | 3.9 par défaut : la suite se lance en 3.12 par `uv` (Commandes ci-dessous), jamais avec le Python système. **Ne pas « corriger » pour 3.9 une syntaxe écrite pour le Python du VPS** |
| **Campagnes de mutations** | Jamais sur le Mac : machine de développement éphémère → [`docs/DEVBOX.md`](docs/DEVBOX.md). Lancées aux gates de capital seulement ; la suite rapide, elle, tourne partout |
| **GitHub Actions** | `tests.yml` se déclenche sur la PR : voie documentaire (aucun test) ou voie rapide (job `tests`) avec les parcours navigateur (job `journeys`) ; `browser-nightly.yml` joue chaque nuit sur `main` tous les tests navigateur et tous les tests lourds (`heavy`, hors des PR qui ne touchent pas leur périmètre), sans juger de PR — détail : `docs/LIVRAISON.md`, « Le chemin ordinaire » ; un job qui échoue en quelques secondes sans étape ni journal : lire l'annotation du job (plafond de dépense), pas le diff |
| **Frais HL** (vérifiés 2026-08-31) | taker **0,045 %** · maker **0,015 %** · funding horaire |
| **Node** | Celui de nvm, mis dans le PATH de tout shell par `~/.zshenv` : Codex et les serveurs MCP des plugins en dépendent |
| **Bougies HL** | `v` = unités de base ; `v × close` n'est qu'une estimation du volume en dollars (écart mesuré −3,5 % à +6,7 % sur un jour, 2026-09-29) : bornes exactes par bougies intrajournalières → mandat Momentum Breakout Swing §3bis |

**Commandes** (depuis la racine d'un worktree) :

```
# les tests que le changement concerne, un processus, priorité basse (Vincent, 2026-11-21) : la suite entière et tous
# les parcours tournent en CI, jamais sur ce Mac ni sur le VPS — le hook Bash refuse une suite entière ou `-n`
python3 scripts/local_tests.py [--journeys]
# les tests de rendu nommés (navigateur)
PYTHONPATH=src:. nice -n 19 ~/.cache/openinterests/venv312/bin/python -m pytest <tests nommés> -m render
# la dépense GitHub Actions du mois (dite aussi au démarrage de chaque session et à chaque merge)
python3 scripts/actions_minutes.py
# après la validation de Vincent, en un seul commit et un seul push (docs/LIVRAISON.md) : réépingler, nommer ses mots
python3 scripts/local_tests.py --repin
python3 scripts/name_validation.py --entry <clé> --words "« ses mots »" --head <tête validée> --from "<PR, écrans>"
# captures reproductibles et preuve « aucun changement visible » → skill capture-ecrans
~/.cache/openinterests/venv312/bin/python scripts/capture_screens.py {live|refs|diff} …
# déployer un commit de main sur Testnet (autorisation permanente) → skill deployer-testnet
OI_VPS=<user@host> scripts/deploy_testnet.sh <sha>
# les cinq lignes DORA de la semaine → skill dora
python3 scripts/dora_week.py --until <AAAA-MM-JJ>
```

---

## 5. Discipline

**La chaîne de preuve — sans exception :**

```
affirmation  →  observable  →  preuve  →  horodatage
```

- **Tout bug corrigé devient un test AVANT d'être corrigé.**
- **Un mauvais résultat économique est un résultat** — jamais une raison de modifier le protocole.
- Une position par `(coin, hypothèse)`.
- **`UNKNOWN` n'est jamais `FLAT`.**
- La clé d'exécution n'est jamais la clé maître.
- **Aucun code sans son nom** dans un texte qu'un humain lit : chaque
  étiquette (« R9 », « L4a-1 », une lettre inventée en séance) donne le nom
  compréhensible de ce qu'elle désigne à sa première occurrence.
- **Écrans** : toute livraison de maquettes ou d'écrans réels destinés à
  validation porte sa revue de product designer, nommée auto-revue quand on
  les a construits (décision Vincent 2026-10-17) — règle dans
  [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Revue de product designer ».
  Les contrôles de parcours y sont systématiques, sans qu'il les demande
  (décision Vincent 2026-11-13) : parcours suivis dans le navigateur,
  cohérence d'un même objet entre les pages, rendu final menus ouverts,
  états utiles, une revue indépendante consolidée, la vérification après
  déploiement — « Les contrôles de parcours, systématiques ».
- **Page publique** (décision Vincent 2026-11-25 : « je ne veux pas qu'on perde cela ») : la présentation
  (`web/landing/`) et tout texte marketing passent, avant validation, une revue produit/UX et une revue marketing
  indépendantes, notées sur 5 et itérées vers la meilleure note — [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Une page
  publique : revue produit et revue marketing » ; `pr-says` exige **Marketing review.**
- **La chaîne de qualité** (décision Vincent 2026-11-13) : chaque étape,
  ses contrôles et leur déclenchement réel — cadrage, frontend,
  interactions, revue du code, sécurité, après déploiement, DORA — dans
  [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « La chaîne de qualité ».
  Codex tient la revue indépendante prévue, lancé par Claude :
  `scripts/codex_review.py` (les commandes du plugin sont réservées à
  l'humain) ; seule une sortie obtenue compte comme revue. Chaque session
  commence par `scripts/session_rules.py` (hook de démarrage) : un worktree
  aux instructions plus anciennes que `main` est dit périmé.
- **Décider et avancer** (décision Vincent 2026-11-23 : « une recommandation assumée et un résultat livré, pas une
  succession de choix à faire à ta place ») : comparer, choisir soi-même, annoncer en une ligne, avancer ; Vincent
  sollicité seulement pour le périmètre, le risque, le contrat, le budget ou un geste réservé — texte dans
  [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Décider et avancer », injecté par le hook de démarrage.
- **Avant de présenter à Vincent** (décision Vincent 2026-11-15 : « que cette règle soit complètement intégrée et
  durable ») : une liste de neuf points — besoin, sources, recommandation, écrans, servi, preuves, revue, mots,
  limites — dans [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Avant de présenter à Vincent — la liste ». Le hook de
  démarrage en injecte le texte, après chaque résumé aussi ; le hook de publication refuse une page qui demande une
  décision sans son encadré « Ce que j'ai vérifié ». La liste vaut aussi pour une décision demandée dans le chat, une
  PR ou un dossier de revue ; seul son contrôle automatique se limite aux pages publiées.
- **Où vit le travail** : GitHub pour tout ce qui dure, un seul clone visible
  (`~/Claude/openinterests`), worktrees cachés et retirés après merge —
  règle dans [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Où vit le travail ».
- **DORA est le standard permanent de performance technique** (décision
  Vincent 2026-09-21) : Change Lead Time (KPI principal), Deployment
  Frequency, Change Fail Rate, Failed Deployment Recovery Time, Deployment
  Rework Rate — définitions, cibles et sources dans
  [`docs/LIVRAISON.md`](docs/LIVRAISON.md), « DORA ». Aucun chantier ne
  crée de régime de livraison séparé sans décision explicite de Vincent.

---

## 6. Livrer — l'autorité

> **[`docs/LIVRAISON.md`](docs/LIVRAISON.md) est la source autoritative du
> système de livraison** (réforme du modèle opérationnel, décision Vincent
> 2026-09-21) : trois niveaux de risque et leur preuve, le chemin ordinaire,
> ce qui reste protégé, les règles de merge, le standard DORA. **Une seule
> autorité, pas deux.**

**Le principe** : la preuve est proportionnée au risque économique. Une
protection coûte moins que le sinistre qu'elle évite. La certification
exhaustive (campagne complète de mutations, revue indépendante) se place aux
**gates de capital**, jamais à chaque PR. Aucun mécanisme n'est conservé
parce qu'il existe déjà, et aucun nouveau gate, registre, manifeste ou
processus ne s'ajoute.

```
branche → commits → PR (résultat · risque · preuve) → CI verte (< 5 min visées) → merge
```

- **Sans capital** : les tests qui tombent sans le changement, la voie CI
  qui s'applique, une description de PR en trois points. Ni brief, ni
  marqueur, ni clôture mécanique, ni artefact de mutations frais.
- **Testnet** : idem, plus les mutations ciblées du défaut tuées et le SHA
  exact poussé. Aucune campagne exhaustive, aucune revue indépendante ;
  le GO de Vincent et le Skill `checkpoint` restent la seule porte.
- **Capital réel** : une campagne complète de mutations sur le SHA
  candidat, la revue indépendante, le GO explicite de Vincent.

**Merge** : une PR se merge seule quand sa CI est verte, qu'aucune
étiquette `stop` n'est posée, que son merge n'exécute aucune action externe
et qu'elle ne touche aucune exclusion de `docs/LIVRAISON.md`, « Merger » ;
sinon, livrer, rapporter la tête exacte, attendre la ratification unique de
Vincent, puis merger mécaniquement. Pendant la convergence vers Mainnet, les PR intermédiaires du chemin
des ordres sont déléguées sous conditions (`docs/LIVRAISON.md`, « Merger », décision Vincent 2026-11-22). **L'agent intègre lui-même jusqu'au
résultat livré** et ne propose jamais à Vincent de merger : règle dans
[`docs/LIVRAISON.md`](docs/LIVRAISON.md), « Merger ». **Aucun testnet, aucune clé, aucun
capital sans un GO explicite de Vincent** — le Skill `checkpoint` est le
seul Skill de livraison, et il ne se charge jamais seul.
