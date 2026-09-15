---
resultat_executable: Une livraison qui ajoute un module .py sous tests/ ou dans un paquet de la clôture historique rend scope=normal, et tout le reste de la règle de périmètre du 2026-09-13 est inchangé.
source_autoritative: docs/CI-LIMITS.md
lignes_production_estimees: 60
branches_non_nominales: 3
budget_semantique: 3
---

# Tranche — Séparer les énumérations mécaniques de la composition comparée

*Unité U1 du plan « Réduire le cycle complet de livraison » (plan final après
revue de Vincent, 2026-09-15). Arbitrage A accordé par Vincent le 2026-09-15 :
l'observation est conservée, cinq entrées sortent de la comparaison.*

## Incertitude décisionnelle réduite

**Une livraison qui ajoute seulement un module de test doit-elle payer la
validation historique ?** Aujourd'hui oui : 16 des 21 derniers runs ont payé
`scope=full`, et sur 14 raisons lues, **10** sont « le manifeste historique
est toujours complet » — toutes des livraisons qui ajoutaient un test. Le
manifeste bouge parce que la **composition** du répertoire `tests` est
empreinte : ajouter un fichier change son empreinte.

Mesuré sous Python 3.12 pendant la collecte de la session historique : les
cinq répertoires `tests`, `src/openinterests`, `src/openinterests/research`,
`…/exp1` et `…/machine` ne sont listés que par **deux appelants** — le
chargeur d'import (`importlib._bootstrap_external`) et la collecte pytest
(`_pytest.pathlib`). `docs/machine/e2`, lui, est parcouru par le `glob` du
test, dont le résultat est le sujet de l'assertion. Un `.py` ajouté dans les
cinq n'est chargé par la session que si un module de la clôture l'importe par
son nom — donc en changeant, donc en rendant `full` — et aucun des 13 modules
de la clôture ne contient `importlib`, `__import__` ni `pkgutil`.

## Métrique primaire

Métrique 2 de `ROADMAP-V5.2` §1.0bis, *time-to-first-real-risk*. **Avant
(U0, mesuré le 2026-09-15 sur `main` `56b9120`)** : job `tests` d'une livraison
qui ajoute un test = `full`, 1 247 s de suite (normale 315 s + historique
932 s), 1 425 s de run ; `normal` = 338,6 s de suite, 518 s de run. Suite
locale : 250,6 s (3 485 passed ; 37 tests de rendu sautés faute de Chromium
sur ce Mac). Campagne : 360 mutations, 1 379,8 s. **Cible** : `scope=normal`
sur toute livraison qui n'ajoute qu'un test ou un module. Protégés :
population de tests, verdict historique, sens fail-closed du routage.

## Chemin nominal

1. **Le hook d'audit** (`tests/conftest.py`) observe toujours les trois
   événements. Pour `os.listdir` et `os.scandir`, il lit le nom du module
   **appelant** ; l'import (`importlib._bootstrap_external`,
   `_frozen_importlib_external`) et la collecte (`_pytest`, `_pytest.*`)
   rangent le répertoire à part.
2. **La carte** gagne `mechanical_dirs` : ces répertoires, **nommés, sans
   empreinte de composition**. `dirs` ne garde que ce qu'un autre appelant
   énumère — `docs/machine/e2`. Un répertoire énuméré par les deux reste dans
   `dirs`.
3. **Le décideur** (`scripts/ci/test_scope.sh`) : une addition qui change la
   composition d'un répertoire de `mechanical_dirs` n'est économisable que si
   l'entrée neuve est le fichier lui-même, un module `.py` qui n'est pas
   `conftest.py` — jamais un sous-répertoire neuf.
4. Ajouter `tests/test_neuf.py` ne change plus le manifeste ; le diff ne
   touche aucun chemin toujours complet ; `scope=normal`.

## Chemin d'erreur

Trois branches, trois actions distinctes :

1. **Addition refusée par le décideur** — `pytest.ini`, `tox.ini`,
   `setup.cfg`, tout non-`.py`, tout `conftest.py` ou tout sous-répertoire
   neuf dans un répertoire énuméré mécaniquement → `scope=full`, la raison nomme le chemin : aucune action,
   la suite complète est payée.
2. **Section `mechanical_dirs` absente ou mal formée** → « manifeste
   illisible ou périmé », `full` : régénérer la carte par la procédure
   manuelle.
3. **La session historique observe une autre liste que celle stockée** →
   la session refuse et NOMME les répertoires ajoutés ou retirés : patcher
   les seules entrées nommées (round correctif unique).

## Interruption

Le hook n'écrit rien avant la fin d'une session verte. Une session
interrompue ne publie aucune carte et ne touche pas la précédente.

## Reprise

Relancer la session historique rejoue l'observation entière ; la carte
stockée est comparée à nouveau. Aucune reprise d'état.

## Surfaces jumelles

- La **liste des appelants mécaniques** vit une fois, dans `tests/conftest.py`
  (`IMPORT_MECANIQUE`, `appelant_mecanique`).
- La **liste des répertoires** voyage dans le manifeste : le hook l'écrit, le
  décideur la relit — la même, comme `dir_noise`.
- **Nommée, non fermée** : la règle « le fichier lui-même, `.py`, pas
  `conftest.py` » est écrite
  dans le décideur et redite en prose dans `docs/CI-LIMITS.md` ; les scènes
  du décideur tiennent le comportement.

## Doubles nécessaires

Aucun double de la session : les scènes du décideur tournent sur le vrai
script dans de vrais dépôts construits depuis le vrai manifeste. Les scènes
d'attribution rejouent le vrai `_watch` depuis une trame dont le nom de
module est imposé — un appelant non déclaré reste comparé, jamais économisé.

## Bloqueur MVP contre dette

**Bloqueur** : l'attribution, la section, le garde du décideur, la carte
régénérée par la seule procédure autorisée, et la preuve dans le run CI de
cette unité, qui paie `full` : sa session historique confronte la carte
patchée à l'observation fraîche.

**Régénération** : repartir de `git show origin/main:tests/HISTORICAL-MANIFEST.json`,
recalculer par `sha256` les deux ancres modifiées (`tests/conftest.py`,
`scripts/ci/historical_manifest.py`), passer `version` à 4, déplacer les cinq
entrées de `dirs` vers `mechanical_dirs`, vérifier que `files`, `closure`,
`historical`, `always_full`, `discovery_roots` et `dir_noise` sont
identiques à `main`. **Jamais `--write` sur ce Mac, jamais le VPS.**

**Dette nommée** : dans les répertoires mécaniques, un paquet neuf qui
masquerait un module est refusé par le garde du sous-répertoire neuf ; un
module homonyme d'une DÉPENDANCE reste tenu par les racines de découverte
(`.`, `src`), pas par cette unité.
Checkpoint : relevé des cinq livraisons naturelles suivant la fusion.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| (a) ajout `tests/test_neuf.py` → `normal` | `test_adding_a_test_module_runs_the_normal_suite` |
| (b) ajout d'un `.py` dans `research/machine` → `normal` | `test_adding_a_module_to_a_closure_package_runs_the_normal_suite` |
| (c) ajout `tests/pytest.ini` → `full` | scène `ajout-pytest-ini-dans-tests` |
| (d) ajout `tests/x/conftest.py` → `full` | scène `ajout-conftest-sous-tests` |
| `conftest.py` posé dans un paquet de la clôture → `full` | scène `ajout-conftest-dans-un-paquet-de-la-cloture` |
| **un sous-répertoire neuf → `full`**, même pour un `.py` | scènes `ajout-module-dans-un-sous-repertoire-neuf-de-tests` et `paquet-neuf-masquant-un-module-de-la-cloture` |
| un paquet masque bien un module du même nom | `test_a_package_directory_really_shadows_a_module_of_the_same_name` |
| le vrai hook, armé, attribue les vraies énumérations | `test_the_real_hook_attributes_real_enumerations_in_a_fresh_interpreter` |
| non-`.py` dans un paquet de la clôture → `full` | scène `ajout-non-py-dans-un-paquet-de-la-cloture` |
| (e) ajout dans `docs/machine/e2` → `full` | scène `ajout-dans-docs-machine-e2`, inchangée |
| (f) ajout à la racine ou sous `src/` → `full` | scènes des racines de découverte, inchangées |
| l'import et la collecte sont nommés, pas empreints | `test_an_import_or_collection_enumeration_is_named_not_compared` |
| tout autre appelant reste comparé | `test_any_other_enumeration_stays_compared_by_composition` |
| un répertoire énuméré par les deux reste comparé | `test_a_directory_enumerated_by_both_stays_compared` |
| la clôture n'importe rien dynamiquement | `test_the_closure_imports_nothing_dynamically` |
| une liste mécanique divergente bloque et se nomme | `test_matrix_check_with_a_changed_mechanical_list_blocks_and_names_it` |

Sans le garde du décideur, (c) et (d) rendraient `normal` : les scènes
jumelles empêchent qu'un décideur qui ne lit plus rien passe pour la preuve
de (a) et (b).

## Round correctif — constat du gate QA (run `34972571666`)

Le job `tests` du premier push est vert en suite complète : la session
historique du runner (70 passed, 939 s) a confronté la carte patchée à
l'observation fraîche **sans écart**. Le gate a rendu BLOCK sur un
constat fondé : le garde lisait le nom du **fichier final** au lieu de
l'entrée qui change la composition. Or le chargeur préfère un paquet à un
module du même nom : `exp1/data/__init__.py` aurait masqué `exp1/data.py`
de la clôture, et le décideur aurait rendu `normal`. Corrigé : l'entrée
neuve doit être le fichier lui-même ; tout sous-répertoire neuf paie
`full`. Le masquage est mesuré par un test. Le constat non bloquant du
morceau 2 est fermé dans la même boucle : l'attribution est prouvée par le
vrai hook armé dans un interpréteur neuf. **Nommé, non fermé** : l'absence
d'import dynamique dans la clôture reste épinglée par lecture du source,
pas par exécution.

## Règle d'arrêt

L'unité s'abandonne si : la procédure manuelle de régénération ne suffit pas
(escalade de ce seul point) ; la session historique du run CI publie un
second écart après le round correctif ; ou si elle exige de réduire la
population de tests, de toucher `CARRIED` ou le catalogue de mutations.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 60 | 240 sur 300 | ~35 : garde du décideur, validation de section, générateur (`conftest.py` est sous `tests/`, hors production) |
| `branches_non_nominales` | 3 | 5 sur 8 | — |
| `budget_semantique` | 3 | 3 sur 6 | ~30 000 caractères estimés ; mesurés par le contrôle de cadrage sur le contenu scellé |
| fichiers | 10 | 2 sur 12 | brief, marqueur, `conftest.py`, générateur, décideur, manifeste, trois fichiers de tests, `CI-LIMITS.md` |

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
