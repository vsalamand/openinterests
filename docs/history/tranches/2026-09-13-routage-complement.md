---
resultat_executable: la décision de périmètre rend `normal` pour tout diff d'additions et de modifications hors des dépendances observées, des onze chemins toujours complets et des racines de découverte
source_autoritative: docs/CI-LIMITS.md
lignes_production_estimees: 120
branches_non_nominales: 3
budget_semantique: 6
---

# Tranche — le routage par complément des dépendances observées

*Mandat Vincent 2026-09-13 (GO du mandat CI/coût, conditions finales de
Fable), livraison 1 sur 2. Aucun nouvel audit, aucun nouveau tour de
conception : ce brief cadre l'exécution.*

**Recalibrage des lignes, avant le premier push.** Estimation initiale :
**110** · mesure réelle : **116** (`scripts/ci/test_scope.sh` +72,
`scripts/ci/historical_manifest.py` +44) · valeur déclarée : **120**. Écart :
les commentaires de doctrine du décideur (garde des chemins cités, forme des
déclarations, composition des racines) étaient sous-estimés. Résultat
exécutable identique, aucun comportement ajouté au-delà de ce brief écrit
avant le code, 11 fichiers, aucune surface gelée : les six conditions du
recalibrage autonome tiennent. Aucun test ni commentaire n'a été retiré pour
faire baisser le compteur.

**Recalibrage du budget sémantique, avant le premier push (arbitrage
Vincent 2026-09-13, option a).** Estimation initiale : **5** morceaux QA ·
mesure réelle : **6** (découpage du gate sur le diff committé, modèle
doublé) · valeur déclarée : **6**, le plafond. Écart :
`tests/test_test_scope.py`, réécrit pour les scènes du complément, dépasse un
morceau à lui seul et en occupe deux. Périmètre identique ; les tests ne
sont ni réduits ni découpés pour tenir l'estimation.

## Incertitude décisionnelle réduite

*Une livraison qui ne touche pas la validation historique peut-elle cesser
de la payer sans qu'on écrive son nom d'avance ?* Aujourd'hui la seule
réponse qui économise exige que chaque chemin du diff soit dans une liste
blanche de quatre fichiers existants. Une livraison qui AJOUTE un brief sous
`docs/tranches/` — toutes les livraisons, depuis le cadrage obligatoire —
paie donc la suite complète, alors que la carte observée
(`tests/HISTORICAL-MANIFEST.json`) sait déjà ce dont la validation dépend.

La liste blanche est remplacée par son inverse : **tout ce que la carte ne
tient pas est économisable**, sauf ce qui est nommé toujours complet.

## Métrique primaire

Métrique 2 de `ROADMAP-V5.2` §1.0bis, *time-to-first-real-risk* : minutes
hébergées et délai entre une soumission et un verdict. Ce qui est protégé et
ne baisse pas : l'observation de la carte (aucune entrée retirée, aucun
événement d'audit en moins), la population des tests, le sens fail-closed
de toute ignorance.

## Chemin nominal

`scripts/ci/test_scope.sh` vérifie la carte comme avant (empreintes de
`historical`, `anchors`, `closure`, `files`, composition de `dirs`), puis lit
le diff `--no-renames` contre la base de fusion. Chaque ligne doit être une
modification (`M`) ou une addition (`A`), hors des onze chemins toujours
complets, et une addition ne doit pas changer la composition d'une racine de
découverte — son entrée directement sous la racine doit déjà exister à la
base. Alors `scope=normal`.

Les répertoires empreints restent tenus par leur empreinte de composition :
une addition dans `tests/` ou dans un paquet de la clôture périme la carte,
donc rend `full`. Un fichier observé qui bouge périme son empreinte, donc
rend `full`. Le complément ne réécrit pas ces preuves, il s'appuie dessus.

Les onze chemins toujours complets, déclarés dans le générateur et
voyageant dans le manifeste : `pyproject.toml`, `uv.lock`,
`.github/workflows/tests.yml`, `tests/conftest.py`,
`scripts/ci/historical_manifest.py`, `scripts/ci/test_scope.sh`,
`tests/HISTORICAL-MANIFEST.json`, `tests/test_test_scope.py`,
`tests/test_historical_manifest.py`,
`tests/test_historical_manifest_writes.py`, `tests/test_ci_topology.py`.

**`uv.lock` n'existe pas sur `main` (`1caee80`).** Il reste dans l'ensemble :
l'appartenance porte sur le CHEMIN, pas sur un fichier présent, et c'est son
ajout qui changerait la résolution des dépendances de la suite. Le
décideur n'exige donc pas que ces chemins existent.

## Chemin d'erreur

Trois branches, trois actions distinctes pour celui qui reçoit la décision :

1. **Carte périmée, illisible ou incomplète** → `full`, et la validation
   historique du run CI confronte la carte à une observation fraîche.
   Action : actualiser les empreintes nommées par l'écart.
2. **Diff qui sort du complément** — suppression, changement de type,
   statut inconnu, chemin toujours complet, addition dans une racine de
   découverte, chemin cité par git (guillemets : caractères que la
   comparaison ne sait pas relire) → `full`, raison sur stderr. Action :
   aucune, la livraison paie la suite complète.
3. **Ignorance git** — pas de dépôt, pas de base de fusion, diff impossible
   ou vide → `full`. Action : réparer le checkout (profondeur, référence).

Aucun interrupteur ne force `normal` ; `TEST_SCOPE_FORCE=full` reste la
seule option.

## Interruption

Le décideur n'écrit rien et ne garde aucun état : interrompu, il ne rend
pas de ligne `scope=`, et l'étape du workflow échoue sur une sortie
inattendue. Aucune suite n'est sautée par une réponse partielle.

## Reprise

Relancer le job sur le même SHA refait la même décision sur les mêmes
objets git. **Règle de relance, embarquée dans `docs/LIVRAISON.md` :** SHA
inchangé, `tests` vert, `qa / qa` échoué → `gh run rerun <run-id> --failed`,
qui ne relance que les jobs échoués et ne repaie pas la suite.

## Surfaces jumelles

- **Les onze chemins** : déclarés dans `scripts/ci/historical_manifest.py`,
  recopiés dans le manifeste par le hook, relus par le décideur. Le hook
  refuse tout manifeste dont les déclarations diffèrent du générateur ; un
  test épingle les onze chemins littéralement, pour qu'un retrait ne passe
  pas en silence.
- **Les racines de découverte** (`.` et `src`) : même trajet, même preuve.
- **La doctrine** : `docs/CI-LIMITS.md` décrivait la liste blanche ; ses
  paragraphes sont réécrits dans cette livraison, pas dans une PR
  documentaire séparée.
- **Le chemin de l'artefact de mutation** n'est pas touché ici (livraison 2).

## Doubles nécessaires

Aucun double. Les tests du décideur exécutent le vrai script dans un vrai
dépôt git temporaire construit depuis le vrai manifeste. La matrice
d'écriture du hook garde ses observateurs figés sur le manifeste committé,
comme aujourd'hui.

## Bloqueur MVP contre dette

**Bloqueur, fait maintenant.**
- Le complément, les onze chemins, les racines de découverte, le garde des
  chemins cités.
- **Vérification unique des tests d'existence sur la clôture de `1caee80`**
  (relecture ciblée, pas un analyseur, et pas présentée comme exhaustive) :
  `data/hl/funding.jsonl.gz` (`data.load_funding`), `data/hl/meta.json`
  (`run.META`, `exp2`), `docs/v5/LOOKS.jsonl` (`run`, `exp2`) sont présents
  et empreints dans `files` ; le `glob("*INVALID*.json")` et la marche
  `-INVALID-{n}` de `scripts/e2_diagnostics.py` visent `docs/machine/e2`,
  empreint dans `dirs` (la marche tourne sur `tmp_path` dans la validation).
  Aucun fichier ABSENT dont l'existence serait testée n'a été trouvé.
- **Ce que la carte ne peut pas voir, et qui est tenu autrement** : une
  ADDITION directement dans une entrée de `sys.path` de la session —
  la racine du dépôt (`python -m`) et `src` (`pythonpath`). Un
  `conftest.py`, un `pytest.ini`, un `setup.cfg`, un `sitecustomize.py` ou
  un module homonyme d'une dépendance y changerait la session sans
  qu'aucune empreinte ne bouge : la racine est du bruit par construction
  pour le hook, et `src` n'est pas énuméré après l'armement. D'où la règle
  des racines de découverte, prouvée par des scènes nommées.
- Les empreintes d'ancrage (`tests/conftest.py`,
  `scripts/ci/historical_manifest.py`) actualisées à la main ; aucune entrée
  observée retirée ; pas de `--write` sur ce Mac.

**Dette nommée.**
- *La relance `--failed` n'est pas démontrée* : aucun échec artificiel en
  production. Checkpoint : la prochaine occurrence naturelle d'un `qa / qa`
  rouge sur un `tests` vert, dont le run doit montrer `tests` non relancé.
- *Le hook ne consigne pas les ouvertures ratées d'un chemin absent* : la
  vérification ci-dessus est une relecture unique. Checkpoint : toute
  livraison qui ajoute un test d'existence à la clôture paie `full` (elle
  modifie un fichier observé) et doit refaire cette relecture.

## Tests d'effet attendus

- `docs/tranches/` ajouté, fichier non observé modifié → `normal`
  (tombe si le complément disparaît : c'est la liste blanche qui rendrait
  `full`).
- Chacun des onze chemins, modifié ou ajouté → `full` (tombe si un chemin
  quitte l'ensemble), dont `uv.lock` ajouté et `pyproject.toml` même avec
  `TEST_SCOPE_FORCE=normal`.
- Répertoire empreint enrichi, suppression, renommage, changement de type
  → `full` (scènes existantes conservées).
- `conftest.py`, `pytest.ini` ajoutés à la racine, `src/numpy.py` ajouté
  → `full` ; `src/openinterests/…` modifié hors clôture → `normal` (tombe si
  la règle des racines disparaît ou s'élargit aux modifications).
- Chemin cité par git (nom non ASCII) ajouté → `full`.
- Les chemins identifiés par la vérification d'existence sont dans la carte.
- Le hook publie un manifeste portant les déclarations courantes, et refuse
  toujours sur chemin irrésolu ou session rouge.

## Règle d'arrêt

Si la validation historique CI rend un écart d'observation autre que les
deux empreintes d'ancrage attendues, la livraison s'arrête et l'écart est
rapporté : on ne corrige pas la carte à la main pour la faire passer.
Si une scène « racine de découverte » ne peut pas être tenue sans lister des
motifs de noms, l'unité s'arrête plutôt que de devenir un analyseur.

## Clôture

*Remplie au merge. Les deux dernières lignes demandent un jugement humain :
Vincent les renseigne.*

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
minutes_hebergees:
appels_modele:
interventions_vincent: (Vincent)
blocages_injustifies: (Vincent)
