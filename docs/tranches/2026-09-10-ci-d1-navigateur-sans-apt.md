---
resultat_executable: la préparation du navigateur des tests de rendu ne dépend plus d'aucun dépôt APT et publie le navigateur qu'elle lance
source_autoritative: docs/CI-LIMITS.md
lignes_production_estimees: 0
branches_non_nominales: 2
budget_semantique: 0
---

# Tranche — CI-D1, la préparation du navigateur sans APT

**Ce brief est écrit APRÈS l'implémentation, et il le dit.** Le lot CI-D1 a
été conçu et écrit avant que le cadrage obligatoire ne lui soit appliqué ;
prétendre l'inverse ferait de ce document une fiction, et un cadrage
rétrospectif honnête vaut mieux qu'un cadrage antidaté. Ce qui suit décrit
le travail réellement réalisé et les preuves qui existent déjà — aucune
section ne promet un travail à venir.

## Incertitude décisionnelle réduite

*La suite de tests peut-elle préparer ses 37 tests de rendu sans dépendre de
dépôts de paquets tiers ?* La préparation exécutait
`playwright install --with-deps chromium` : un `apt-get` vers des dépôts hors
de notre contrôle, première cause de panne de ce job, et un téléchargement de
~150 Mo. Une suite qui n'a besoin d'aucun paquet système tombait sur
l'indisponibilité de dépôts qui ne la concernent pas.

Ce qui est **établi** par lecture du code : `plan_chart._find_chromium`
consulte `OI_CHROMIUM`, puis `shutil.which` sur `chromium`,
`chromium-browser`, `google-chrome`, `chrome`, et **seulement ensuite**
`~/.cache/ms-playwright` — le cache de Playwright est le dernier recours.
Ce qui est **documenté** : l'image `ubuntu-24.04` installe `/usr/bin/chromium`
(`install-google-chrome.sh`, dépôt `actions/runner-images`). Ce qui reste une
**inférence non affirmée** : que le binaire téléchargé n'ait jamais servi. Le
run de cette soumission établit le chemin et les versions réellement utilisés.

## Métrique primaire

Métrique 2, *time-to-first-real-risk* : le délai entre une soumission et un
verdict utile. Ce qui est protégé et **ne bouge pas** : la population de la
suite, les 37 tests de rendu et leur exigence, le nom du check `tests`,
l'enchaînement `needs: tests` → `qa / qa`, le décideur de périmètre, la
règle de protection de branche. Population collectée mesurée : 2 647 → 2 663,
soit exactement les 16 tests ajoutés ici.

## Chemin nominal

Le job épingle son image à `ubuntu-24.04` et Playwright à la version que la
production déclare (`deploy/requirements.txt`). Deux étapes remplacent
l'installation, avant la suite et après `uv` :

1. **résolution** — `command -v` sur les quatre mêmes noms, dans le même
   ordre que `shutil.which` dans `_find_chromium` ; le chemin trouvé est
   publié dans `OI_CHROMIUM` et dans le journal, avec `--version` ;
2. **preuve** — le moteur de rendu est interrogé sur ce qu'il résout, le
   binaire est réellement lancé par Playwright, et trois faits mesurés
   atterrissent dans le journal : chemin, version du navigateur telle que
   Playwright la rapporte, version de Playwright.

Aucune commande de paquets, aucun téléchargement de navigateur, aucun cache.

## Chemin d'erreur

Deux branches non nominales, et deux seulement :

1. **aucun navigateur sur l'image** — la résolution ne trouve rien : le job
   ÉCHOUE en nommant la classe V-57. Une absence de navigateur ne doit
   jamais devenir 37 tests de rendu qui passent parce qu'ils n'ont pas
   tourné ;
2. **le chemin publié n'est pas celui que le moteur résout** — les deux
   surfaces divergent : le job ÉCHOUE avant la suite, et rien n'est lancé.

Aucun repli, aucun `|| true`, aucun téléchargement de secours : un job qui ne
peut pas nommer son navigateur ne juge rien.

## Interruption

Les deux étapes sont atomiques du point de vue du job : elles écrivent
`OI_CHROMIUM` puis rendent la main, ou elles échouent. Un job interrompu
avant la résolution n'a rien publié, et la preuve refuse un `OI_CHROMIUM`
vide — l'absence de publication est lue comme un blocage, jamais comme un
défaut acceptable. Le garde anti-V-57 en fin de suite reste en seconde ligne.

## Reprise

Relancer le job sur le même SHA refait la résolution : aucune mémoire entre
deux passages, aucun cache d'un run à l'autre — l'étape `actions/cache` sur
`~/.cache/ms-playwright` disparaît avec le téléchargement qu'elle servait.
Le coût d'une reprise est celui d'une installation de la roue Playwright
(47,7 Mo) et d'un lancement, pas celui d'un navigateur de 150 Mo.

## Surfaces jumelles

- **le chemin publié et le chemin lancé** — le même fait tenu à deux
  endroits (le journal du run, l'argument de `launch`) : un job qui publie
  un chemin et en lance un autre ferait du journal une fiction. Un test
  exécute l'étape et lit l'argument réellement reçu ;
- **la règle de résolution du job et celle du moteur** — `command -v` d'un
  côté, `shutil.which` de l'autre, sur les mêmes noms dans le même ordre.
  Un test donne à l'étape un PATH de doublure, puis interroge Python sur ce
  même PATH et exige le même verdict ;
- **la version de Playwright en CI et en production** — le test ne recopie
  pas le numéro, il le LIT dans `deploy/requirements.txt` : un pin de CI qui
  s'écarterait du VPS rougit.

## Doubles nécessaires

Le PATH est doublé par un répertoire ne contenant que les faux navigateurs
du scénario — donc identique sur un Mac et sur le runner. Playwright est
doublé par un module qui n'ouvre rien, ENREGISTRE l'exécutable qu'on lui
demande de lancer et rend une version reconnaissable, accompagné d'un
`dist-info` pour que la version du paquet soit lue comme en vrai. Aucun
navigateur n'est ouvert dans la suite ; aucun réseau n'est touché.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : la suppression d'APT et du téléchargement,
l'épinglage de l'image et de Playwright, la résolution par la même règle que
le moteur, l'échec sur absence de navigateur, l'échec sur divergence, et la
publication des trois faits.

**Dette nommée, pas résolue** : la roue Playwright est retéléchargée à chaque
run (aucun cache `uv` ne la remplace) — bien en deçà de la cible de 90 s,
mais c'est un coût réel.

**Hors périmètre, et pas une dette de cette tranche** : le découplage de
Chromium et du moteur de rendu, qui est **D2**, une livraison distincte.

## Tests d'effet attendus

Seize tests dans `tests/test_ci_topology.py`, dont six EXÉCUTENT les étapes
extraites du workflow — « le navigateur publié est le navigateur lancé » est
une propriété de comportement, qu'une lecture de sous-chaîne ne tiendrait
pas :

- `test_the_job_names_its_image_instead_of_asking_for_the_latest` ;
- `test_the_browser_preparation_never_asks_for_system_dependencies` ;
- `test_no_step_reaches_for_a_third_party_package_repository` ;
- `test_nothing_downloads_a_browser_the_renderer_would_not_launch` ;
- `test_every_playwright_the_job_installs_is_pinned_to_production` ;
- `test_no_render_test_is_deselected_or_allowed_to_be_skipped` ;
- `test_the_render_population_this_lot_must_not_move_is_still_thirty_seven` ;
- `test_the_job_publishes_the_browser_it_will_use` ;
- `test_the_browser_is_settled_and_proven_before_the_suite_that_needs_it` ;
- `test_the_step_resolves_the_browser_by_the_same_rule_as_the_renderer` ;
- `test_the_published_browser_carries_its_path_and_its_version_to_the_log` ;
- `test_an_image_without_a_browser_fails_the_job_instead_of_skipping` ;
- `test_the_proof_launches_exactly_the_browser_the_job_published` ;
- `test_the_proof_publishes_the_path_the_browser_version_and_playwright` ;
- `test_a_published_path_the_renderer_does_not_resolve_fails_the_job` ;
- `test_a_job_that_published_nothing_never_reaches_the_suite`.

**Preuve rouge, déjà faite.** Treize des seize échouent contre le workflow
d'avant le lot. Les trois autres sont des gardes prospectifs (apt,
désélection, population) : chacun a été rendu rouge par injection —
`sudo apt-get install -y libnss3` et `--ignore=tests/test_plan_chart.py` dans
des copies du workflow. Aucune campagne générale de mutations.

## Règle d'arrêt

Si supprimer APT exigeait de retirer, désélectionner ou autoriser à sauter un
seul test de rendu, la tranche s'arrête. Si le run de soumission montre que
le pilote Playwright ne peut pas lancer le navigateur de l'image, le lot est
annulé par `git revert` — pas rafistolé par un téléchargement de secours qui
ramènerait la dépendance qu'il supprime. Si le premier passage bloque, seul
le constat nommé de cette famille est corrigé ; si le second bloque, la
livraison s'arrête.

## Clôture

*Six lignes, remplies au merge. Les deux dernières demandent un jugement
humain : Vincent les renseigne.*

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
cout_anthropic:
interventions_vincent: (Vincent)
blocages_injustifies: (Vincent)
