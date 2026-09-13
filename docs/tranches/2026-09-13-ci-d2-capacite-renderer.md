---
resultat_executable: une livraison moteur reconnue ne prépare ni ne lance aucun navigateur et désélectionne les tests de rendu, tandis que toute autre livraison les exécute tous contre un navigateur réellement lancé
source_autoritative: docs/CI-LIMITS.md
lignes_production_estimees: 130
branches_non_nominales: 7
budget_semantique: 6
---

*Recalibrage avant le premier push, périmètre inchangé. Morceaux QA :
estimés **4**, mesurés **6** par `split_diff` du gate sur le diff indexé
(85 480 caractères) — le test de clôture et les scènes git réelles pèsent
36 500 caractères, et le changement de décorateur ramène le contexte de
37 tests de rendu. Lignes de production : estimées **130**, mesurées **92**
(`scripts/ci/render_scope.sh`). Aucun test retiré pour tenir un chiffre.*

# Tranche — CI-D2, le navigateur conditionné à la capacité de rendu

Conception reprise telle que revue le 2026-09-09 (GO WITH CONDITIONS) :
décision de capacité par un script fail-closed, marqueur `render`,
désélection sur le seul chemin moteur, garde anti-skip élargi, test de
clôture, **un seul job `tests`**, aucun fichier de carte. Mandat : GO
Vincent du 2026-09-13.

## Incertitude décisionnelle réduite

*Une livraison du moteur Hyperliquid peut-elle être jugée sans dépendre du
navigateur de l'image, sans qu'aucune livraison du rendu ne perde un seul
test de rendu ?* Aujourd'hui chaque livraison résout, lance et exige
Chromium, même quand elle ne touche que le moteur : la disparition ou la
casse du navigateur de l'image bloquerait le chemin critique du premier
fill pour une capacité qu'il n'utilise pas. Objectif : isolation et
fiabilité, **aucun gain de minutes promis**.

## Métrique primaire

Métrique 2, *time-to-first-real-risk* : une panne du navigateur de l'image
ne peut plus bloquer une livraison moteur. Ce qui est protégé et **ne bouge
pas** : le routage historique `normal`/`full` et ses garanties (décideur,
manifeste et invocation historique intouchés), le check `tests`,
l'enchaînement `tests` → `qa / qa` sur le même SHA, le contrat de forme du
SDK, et l'exigence entière des tests de rendu dès que le rendu est requis.

## Les quatre points fixés avant le code

**1. Dépendances du renderer, et chemins moteur reconnus.** Clôture
observée sur la base `7dab7bb`, tests de rendu exécutés contre un vrai
navigateur local : 12 modules de production (`openinterests/__init__`,
`read`, `pointer_index`, `cards/{__init__,emit,journal,ruleset,schema}`,
`renderers/{__init__,audit,long_form,plan_chart}`), `tests/__init__.py`,
`tests/conftest.py`, et trois fichiers lus (`exemplars/…read.json`,
`tests/fixtures/…state.json`, le JS vendu sous `renderers/vendor/`). La
clôture statique d'imports (imports imbriqués compris) donne exactement les
mêmes modules. Dépendances partagées pertinentes : `pyproject.toml`,
`uv.lock`, `deploy/requirements.txt` (pin Playwright), le workflow, le
script de décision lui-même.

Est reconnu **moteur** — et c'est la SEULE réponse qui économise — un diff
dont chaque chemin, ajouté ou modifié, est :

- `src/openinterests/research/…` ;
- `docs/…` ;
- exactement `deploy/.qa`, `scripts/mutate_execution.py` ou
  `tests/HISTORICAL-MANIFEST.json` ;
- un module `tests/<nom>.py` de premier niveau, hors `conftest.py` et
  `__init__.py`, dont le contenu ne cite ni `renderers`, ni `playwright`,
  ni `chromium`.

Aucun de ces chemins n'est dans la clôture observée. Tout le reste —
renderer, `cards/`, `read.py`, sous-répertoires de `tests/`, `exemplars/`,
dépendances partagées, chemin inconnu — donne `render=required`. Rejeu du
script sur les douze dernières livraisons mergées, chacune contre sa base
réelle : les huit livraisons moteur (#452 à #457, #460, #461) rendent
`not_required` ; les quatre qui touchaient le workflow (#458, #459), le
gate (#463) ou le routage historique (#462) rendent `required`.

**2. La décision de capacité.** `scripts/ci/render_scope.sh` rend
exactement `render=required` ou `render=not_required`. L'étape qui
l'appelle vient juste après le cadrage, **avant `setup-python`, `uv` et
toute préparation du navigateur** ; elle valide la sortie comme le fait
l'étape de périmètre, puis la publie dans `GITHUB_ENV`. Même base que le
périmètre : la branche entière contre `origin/main`. `RENDER_FORCE=required`
ne peut demander QUE plus ; rien ne force `not_required`. Les deux
décisions sont indépendantes : `scope` décide de la validation historique,
`render` du navigateur et des tests de rendu.

**3. La population, collectée et non recopiée.** Collecte sur la base,
sans Playwright installé : 3 168 tests ; 70 `historical`, 14
`sdk_contract`, 3 084 dans la suite normale ; **37** portent le skip
« no headless chromium », tous dans `tests/test_plan_chart.py`. Ces 37
reçoivent le marqueur `render` par UN décorateur qui porte à la fois le
marqueur et le skip, de sorte que les deux ne peuvent pas diverger. Chemin
requis : sélection inchangée, `not historical and not sdk_contract`.
Chemin moteur : `… and not render`, soit les 3 084 moins les tests de
rendu. Un test recompte à chaque run, par collecte, et exige l'égalité
exacte des deux partitions avec la référence — le chiffre 37 n'y figure pas.

**4. Les chemins.** Voir les quatre sections suivantes.

## Chemin nominal

*Moteur reconnu* : l'étape de résolution et l'étape de preuve du navigateur
publient « rendu non requis » et rendent la main sans rien chercher ni
lancer ; la suite normale tourne **sans `--with playwright`**, avec
`and not render` ; les tests de rendu apparaissent comme *désélectionnés*,
jamais comme *sautés*. *Rendu requis* : comportement D1 intégral —
résolution, lancement réel prouvé, trois versions publiées, suite avec
Playwright, les tests de rendu exécutés.

## Chemin d'erreur

Sept branches non nominales, chacune avec son action :

1. **impact inconnu ou illisible** (pas de git, pas de base, diff vide ou
   impossible, chemin cité, suppression, renommage, changement de type) →
   `render=required` ; rien à corriger, le rendu est payé ;
2. **sortie de décision inattendue** → job rouge avant toute installation ;
   corriger le script ;
3. **rendu requis, aucun navigateur sur l'image** → rouge, classe V-57 ;
   relève de l'image ;
4. **rendu requis, navigateur publié non lancé ou divergent** → rouge
   (preuve D1) ;
5. **un test de rendu sauté** — skip chromium ou playwright sur tout chemin,
   tout skip dans `tests/test_plan_chart.py` quand le rendu est requis →
   rouge ;
6. **chemin moteur, un test non marqué réclame le navigateur** → erreur
   d'import ou skip playwright, donc rouge ; marquer le test `render` ;
7. **dérive des surfaces** — marqueur ≠ skip, partition ≠ référence, chemin
   moteur entré dans la clôture, import dynamique dans la clôture → test
   rouge dans la suite normale, sur les deux chemins.

## Interruption

La décision est pure : elle lit git et écrit une ligne, rien d'autre. Un
job interrompu avant sa publication n'a pas de `render` dans son
environnement, et **toute valeur absente ou autre que `not_required` vaut
requis** dans les étapes navigateur et suite.

## Reprise

Relancer le job sur le même SHA refait la décision sur les mêmes objets
git : même réponse, aucune mémoire entre deux passages.

## Surfaces jumelles

- **le marqueur et le skip** : un seul décorateur les porte, et le test de
  population exige l'égalité des deux ensembles collectés dans tout l'arbre ;
- **la sélection du workflow et la population testée** : le test n'écrit
  pas l'expression `-m`, il exécute l'étape de suite avec une doublure de
  `uv` et lit l'argument réellement passé ;
- **la liste moteur du script et la clôture du renderer** : le test ne
  recopie pas la liste, il fait juger au vrai script chaque fichier de la
  clôture, un par un, et exige `required`.

## Doubles nécessaires

Doublures strictes : `uv` enregistre ses arguments ; le PATH ne contient
que les navigateurs du scénario ; un bloqueur d'import fait **échouer**
`import playwright` pendant la collecte de population ; dépôts git réels
créés dans `tmp_path` pour la décision. Aucun navigateur ouvert, aucun
réseau.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : le script de décision, les deux étapes navigateur
conditionnées, la sélection conditionnée, le garde anti-skip élargi, le
marqueur, les tests d'effet et la documentation de `docs/CI-LIMITS.md`.

**Dette nommée** : l'invocation historique garde byte pour byte son
environnement, roue Playwright comprise (jamais un navigateur) — la
toucher changerait l'environnement d'une validation observée. À rouvrir
seulement avec le routage historique, pas ici. Les lectures de fichiers de
données des tests de rendu sont observées localement pour cette livraison ;
en CI, seule la clôture d'imports est recontrôlée.

**Hors périmètre** : manifeste et `deploy/.qa`, qui relèvent de l'étape
d'intégration. Aucun fichier n'est ajouté sous un répertoire empreint : le
manifeste reste valide.

## Tests d'effet attendus

- décision : un diff moteur calqué sur une livraison réelle → `not_required` ;
  renderer, `read.py`, fixture, `pyproject.toml`, `deploy/requirements.txt`,
  workflow, script lui-même, chemin inconnu, test citant `playwright`,
  suppression, chemin cité, diff vide, absence de base, `RENDER_FORCE` →
  `required` ; un commit renderer plus ancien sur la branche → `required` ;
  un module de test long qui cite le navigateur → `required` (défaut
  SIGPIPE sous `pipefail`, trouvé par le test de clôture, épinglé avant
  correction) ;
- chaque fichier de la clôture, modifié seul → `required` (tombe si un
  préfixe moteur s'élargit sur le renderer) ;
- étapes navigateur avec `render=not_required` et un navigateur sur le
  PATH : aucun lancement, aucune publication, `uv` jamais appelé ; sans
  `render` : comportement D1, et l'absence de navigateur reste rouge ;
- étape de suite : `not_required` → pas de Playwright et `and not render` ;
  requis ou absent → Playwright et sélection historique inchangée ;
- population : collecte sans Playwright, zéro erreur, marqueur = skip,
  partitions exactes ;
- garde : un skip playwright et un skip de `test_plan_chart.py` en rendu
  requis rougissent ; un échec citant son décorateur reste muet.

Preuve rouge : chaque test neuf est vu rouge contre le workflow d'avant, ou
par injection s'il est prospectif.

## Règle d'arrêt

Si isoler le moteur exigeait de toucher le routage historique, le
manifeste, le code du renderer ou le nom d'un check requis, la tranche
s'arrête et remonte l'arbitrage. Si la population collectée sur le chemin
requis différait d'un seul test de la référence, on ne livre pas. Trois
échecs locaux du préflight → retour au cadrage.
