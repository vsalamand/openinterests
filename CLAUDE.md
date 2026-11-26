# OpenInterests — mémoire projet

**Une app pour aider les traders à suivre facilement un process de trading de
bout en bout** : découvrir dans Markets, ouvrir la page d'un asset, préparer
le trade et son risque, l'exécuter sur Hyperliquid après décision de
l'utilisateur, le suivre, le retrouver dans le Journal. L'utilisateur décide
toujours (cap : [`docs/PILOTAGE.md`](docs/PILOTAGE.md) §1). Un lecteur : Vincent.
**Répondre en français ; code, commits et docs techniques en anglais.**
Mainnet tourne sur sa machine, Testnet sur la sienne ; ce repo est tout le système.

**Pilotage — lire d'abord [`docs/PILOTAGE.md`](docs/PILOTAGE.md)** (règle
Vincent 2026-09-01) : le point unique « où/pourquoi/ensuite/qui », à
rafraîchir à chaque changement de phase, et dont le format en 5 points ouvre
chaque nouvelle conversation et chaque décision importante. Les passages
Claude ↔ ChatGPT passent par le dépôt `openinterests-reviews`, bornés à une
décision par échange.

**Le process — [`docs/LIVRAISON.md`](docs/LIVRAISON.md), une page** (remise à
plat, Vincent 2026-11-26). Ses étapes vivent dans trois skills de phase,
chargés au moment où la phase commence : **`cadrage`** (avant tout plan,
mandat, règle ou décision demandée), **`livraison`** (branche, PR, fusion,
ratification, déploiement, clôture), **`qualite`** (contrôles avant de
présenter, dont la revue marketing d'une page publique). Un hook sur chaque
message nomme la phase ; le hook de démarrage donne l'état du jour.

**Pour se situer :** [`README.md`](README.md) (ce que fait l'app, le code en
30 secondes) · état courant → [`docs/PILOTAGE.md`](docs/PILOTAGE.md), seul à
le porter · carte de `docs/`, ce qui fait foi et ce qui est histoire →
[`docs/README.md`](docs/README.md)

---

## 1. Ce qui fait foi — ne pas se tromper de source

| Chemin | Rôle | Règle |
|---|---|---|
| `docs/PILOTAGE.md` | 🟢 l'état courant et les prochaines décisions | Se réécrit, ne s'empile pas |
| le mandat que PILOTAGE désigne, sous `docs/machine/` | 🟢 le chantier en cours | Ratifié par Vincent ; ses révisions datées en tête |
| `docs/LIVRAISON.md` | 🟢 le process : risque et preuve, phases, merge, DORA | Une seule autorité ; les skills `cadrage`, `livraison`, `qualite` en sont le déroulé |
| `docs/CONTRAT-CAPITAL.md` | 🟢 contrat de capital, protégé par empreinte | Révision R7 ; toute modification = révision hashée décidée par Vincent ; son empreinte est dans `docs/LIVRAISON.md` |
| `docs/machine/MOMENTUM-TESTNET.md`, `MAINNET-READINESS-PLAN.md`, `BETA-MAINNET-MANDATE.md`, `MAINNET-GO.md` | 🟢 Testnet ; le chemin vers Mainnet ; la bêta ouverte | Mainnet : chaque installation sur un GO de Vincent nommant le commit |
| `tests/fixtures/` | 🟢 les écrans et textes validés par Vincent | Exclusions de merge de `docs/LIVRAISON.md` |
| `docs/history/` | ⚫ ce que le produit n'utilise plus : recherche d'edge, Machine (l'ancien produit), chantiers abandonnés | **Jamais une autorité pour l'app.** Contenu : `docs/README.md` §4 |

**Époques révolues.** Briefs, cartes, panel, comex, harvest X, confluence,
veto = roadmaps v1 → v4 ; la recherche d'edge est close (2026-09-24) ; le
catalogue de spécialistes est abandonné (2026-09-29). **Machine** est un
ancien produit : l'app réutilise son noyau d'exécution et sa chaîne
d'approbation, jamais ses documents comme cadrage. Un document de ces époques
n'est jamais un argument. Le gel de la recherche est levé (2026-11-09) ; seul
le contrat de capital reste protégé par empreinte.

---

## 2. Ce qui est sur `main`, et où vit l'histoire

```
✅ SUR MAIN — le produit
   src/openinterests/app/        le service web et les pages
   src/openinterests/account/    connexion, session, données personnelles, Profil et risque
   src/openinterests/market/     réseau, lectures et leur budget, bougies, faits, captures, graphique
   src/openinterests/ideas/      stratégies (strategies/), moteur, idées, détection Momentum
   src/openinterests/orders/     plan, tailles et prix, préparation, actions signées, états d'un trade (manual.py : trade manuel)
   src/openinterests/execution/  le négociant, la chaîne d'approbation (l4/), le transport — noyau hérité de Machine
   src/openinterests/simulation/ le pilote paper et ses modèles (exp1/engine.py : modèles de fill)
   src/openinterests/notify/     Telegram
   scripts/machine/, deploy/     services des machines ; Testnet : scripts/deploy_testnet.sh
   scripts/mutate_execution.py, scripts/devbox/   mutations (gates de capital), machine éphémère
   scripts/archive_hl.py, data/hl/                l'archive HL committée (cron arrêté le 2026-09-18)

🏷 TAGS — le code et les documents retirés, lisibles par `git show <tag>:<chemin>`
   code-before-cleanup-2026-11-09   moteur d'expérience, research/prereg.py, tour de contrôle (liste : docs/BRIQUES.md)
   docs-before-cleanup-2026-11-08   v1 → v4, archive/, consult/, specialists/, reviews/ (liste : docs/README.md §5)
   legacy-v4-2026-09-21             produit éditorial v4, collecteurs, surveillance v4
```

**Patrimoine technique — [`docs/BRIQUES.md`](docs/BRIQUES.md) fait foi**
(Vincent, 2026-08-31) : l'abandon d'un produit ne décide pas du sort de ses
composants, conservés par git au tag. Consulter le registre AVANT toute
reconstruction ou achat ; `tests/test_briques_registry.py` le protège. Les
connecteurs Binance/Deribit, CVD, volume profile, options et collecteurs HL
restent des capacités récupérables en une commande.

---

## 3. Environnement

| | |
|---|---|
| **Python de ce Mac** | 3.9 par défaut : la suite se lance en 3.12 par `uv` (Commandes ci-dessous). **Ne pas « corriger » pour 3.9 une syntaxe écrite pour le Python des machines** |
| **Campagnes de mutations** | Jamais sur le Mac : machine éphémère → [`docs/DEVBOX.md`](docs/DEVBOX.md), seulement quand Vincent la demande |
| **GitHub Actions** | `tests.yml` quand une PR sort du brouillon, une fois par tête (`scripts/ci_ask.sh` pour une nouvelle tête), sur les tests que le changement concerne ; `browser-nightly.yml` chaque nuit = la preuve complète d'un commit, exigée avant Mainnet ; budget en alertes seulement (30 $/mois, dès décembre) ; un job qui échoue en quelques secondes sans journal : lire l'annotation |
| **Frais HL** (2026-08-31) | taker **0,045 %** · maker **0,015 %** · funding horaire |
| **Node** | Celui de nvm, dans le PATH de tout shell par `~/.zshenv` (Codex et les serveurs MCP en dépendent) |
| **Bougies HL** | `v` = unités de base ; `v × close` n'est qu'une estimation du volume en dollars (−3,5 % à +6,7 %) |

**Commandes** (depuis la racine d'un worktree) :

```
# les tests que le changement concerne, un processus, priorité basse — la suite entière et les parcours tournent en CI
python3 scripts/local_tests.py [--journeys] [--references] [--repin]
# les tests de rendu nommés (navigateur)
PYTHONPATH=src:. nice -n 19 ~/.cache/openinterests/venv312/bin/python -m pytest <tests nommés> -m render
# la dépense GitHub Actions du mois
python3 scripts/actions_minutes.py
# nommer les mots de Vincent après sa validation (un seul commit avec le réépinglage)
python3 scripts/name_validation.py --entry <clé> --words "« ses mots »" --head <tête validée> --from "<PR, écrans>"
# la revue Codex (cadrage, code, adverse) — seule une sortie 0 compte
python3 scripts/codex_review.py {framing|code|adversarial} --cwd <worktree> …
# fusionner (jamais gh pr merge à la main)
/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh <n>
# captures → skill capture-ecrans ; Testnet → skill deployer-testnet ; DORA → skill dora
```

---

## 4. Discipline

**La chaîne de preuve — sans exception :**

```
affirmation  →  observable  →  preuve  →  horodatage
```

- **Tout bug corrigé devient un test AVANT d'être corrigé.**
- **Un mauvais résultat économique est un résultat** — jamais une raison de modifier le protocole.
- Une position par `(coin, hypothèse)`.
- **`UNKNOWN` n'est jamais `FLAT`.**
- La clé d'exécution n'est jamais la clé maître.
- **Aucun code sans son nom** dans un texte qu'un humain lit : chaque étiquette
  (« R9 », « L4a-1 ») donne son nom compréhensible à sa première occurrence.
- **Décider et avancer** (Vincent, 2026-11-23) : comparer, choisir soi-même,
  annoncer en une ligne, avancer ; Vincent sollicité seulement pour le
  périmètre, le risque, le contrat, le budget ou un geste réservé. **Un
  changement de son cadre de travail (process, outils, plugins) attend sa
  validation** (2026-11-26).
- **Avant de présenter à Vincent** : les neuf points de la liste de
  `docs/LIVRAISON.md` ; une page publiée qui demande une décision porte son
  encadré « Ce que j'ai vérifié » (le hook de publication le refuse sinon).
- **DORA est le standard permanent de performance technique** (Vincent,
  2026-09-21) : cinq lignes chaque semaine et à chaque clôture, dites à Vincent
  avec ce qu'elles changent au process (skill `dora`).

---

## 5. Livrer

```
branche → PR (résultat · risque · preuve) → CI verte → merge_when_green.sh → déploiement → produit servi relu
```

- **Sans capital** : un test qui échoue sans le changement, la CI, la PR en
  trois points. **Testnet** : plus les mutations ciblées du défaut. **Capital
  réel** : plus la revue adverse Codex et le GO de Vincent nommant le commit.
- **Un lot, une intégration** : plusieurs PR prêtes = une PR d'intégration, une CI.
- **Merge** : seul quand la CI est verte, sans `stop`, sans action externe et
  hors des exclusions de `docs/LIVRAISON.md` ; sinon livrer, donner la tête
  exacte, attendre la ratification de Vincent, **puis fusionner le jour même**.
  L'agent intègre lui-même et ne propose jamais à Vincent de merger.
- **Aucun testnet, aucune clé, aucun capital, aucune installation Mainnet sans
  un GO explicite de Vincent** — le skill `checkpoint` ne se charge jamais seul.
- **Où vit le travail** : GitHub pour tout ce qui dure, un seul clone visible
  (`~/Claude/openinterests`), worktrees cachés et retirés après merge.
