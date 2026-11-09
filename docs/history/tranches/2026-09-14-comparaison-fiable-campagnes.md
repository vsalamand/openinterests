---
resultat_executable: Deux campagnes se comparent sur leurs résultats normalisés, chaque différence est nommée, et un rapport illisible refuse de conclure.
source_autoritative: scripts/mutate_execution.py
lignes_production_estimees: 229
branches_non_nominales: 3
budget_semantique: 4
---

# Tranche — Comparaison fiable des campagnes

*Livraison **1b**, depuis le `main` qui contient 1a (`a9a4157f`). La
livraison **2**, « Campagnes à six travailleurs », vient après et
**utilise la comparaison livrée ici** : ses preuves d'acceptation ne
voyagent pas séparément d'elle.*

## Incertitude décisionnelle réduite

**Deux campagnes ont-elles mesuré la même chose ?**

Comparer les rapports bruts ne répond pas : mesuré le 2026-09-14, trois
suites rigoureusement identiques rendent `…in 16.84s`, `…in 16.84s`,
`…in 16.78s`. Le champ `result` porte une durée, `secondes` en est une,
`generated` est un horodatage. **Deux campagnes qui ont mesuré la même
chose divergeraient**, sur un artefact de mesure et non de comportement.

Cette unité ferme la question par une **normalisation** — qui vit dans le
harnais et qu'on importe — et un **rapport exhaustif** qui nomme chaque
différence au lieu de la compter.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis. L'unité **rend possible**
l'acceptation de la livraison 2 : sans elle, « vingt mutations comparées en
séquentiel et à six » n'est pas exécutable.

## Chemin nominal

    python scripts/compare_campagnes.py <référence.json> <candidat.json>

`0` identiques · `1` différences, toutes nommées · `2` on n'a pas pu lire,
donc on ne conclut pas.

Les environnements enregistrés sont **signalés à part**, jamais fondus dans
le verdict : des comptes identiques peuvent venir d'environnements
différents, et l'inverse est vrai aussi.

## Chemin d'erreur

1. **Rapport illisible** — absent, JSON invalide, sans `results` → sortie
   `2`. L'opérateur régénère le rapport en cause. « Je n'ai pas pu lire »
   n'est PAS « il n'y a pas de différence » : c'est la même règle que le
   verdict illisible du harnais, qui refuse de conclure au lieu de
   déclarer « survécue ».
2. **Rapports différents** → sortie `1`, et CHAQUE différence est nommée
   avec sa clé : détections, tests tombés, comptes, ordre du catalogue.
   L'opérateur diagnostique ; il ne relance pas en espérant.
3. **Environnement absent d'un rapport** → dit comme tel, jamais complété.
   La référence historique des 3807 s est dans ce cas, et elle y reste.

## Interruption

Sans effet : la comparaison ne modifie rien, n'écrit rien et ne porte aucun
état. Un `Ctrl-C` la laisse sans trace.

## Reprise

Elle se relance telle quelle, sur les mêmes fichiers. Rien à reconstruire.

## Surfaces jumelles

**Celle que cette tranche ferme par construction** : la normalisation vit à
UN seul endroit — `mutate_execution.normaliser` — et la comparaison
l'importe. `test_the_normalisation_is_the_one_the_harness_uses` compare les
OBJETS. L'écrire aussi dans le test prouverait la normalisation du test,
pas celle du harnais qui produit les rapports.

## Doubles nécessaires

Aucun double de suite : les scènes se jouent sur des **rapports écrits à la
main**. C'est plus strict qu'une campagne — on y pose exactement la
différence qu'on veut voir nommée, et rien d'autre ne peut la produire.

## Bloqueur MVP contre dette

**Bloqueur** : la comparaison, et la correction du montage de
`test_probe_pilot.py` — sans elle, toute comparaison de la livraison 2
porterait un bruit de quelques pour cent qui n'aurait rien à voir avec les
travailleurs.

**Dette nommée** : la référence des 3807 s reste une **mesure historique**,
sans provenance d'environnement. **Checkpoint de fermeture** : le benchmark
complet, qui produira une référence séquentielle neuve.

## LE FICHIER RACCORDÉ — `tests/test_probe_pilot.py`

Déclaré ici, sans micro-PR distincte, sur mandat Vincent du 2026-09-14.

**Le défaut, diagnostiqué avant d'être corrigé.** L'échec exact a été
reproduit et conservé — 3 fois sur 96, puis capturé avec ses variables
locales au tour 56 sur 200 :

    reel = {'verdict': 'NOT_RUN',
            'why': 'le désarmement du journal nomme une autre campagne —
                    une autorisation ne se recycle pas'}

**La cause** : `probe.py:287` — `self.run = run or f"{network}-{int(now())}"`.
Le test appelait `_campagne()` deux fois sans passer de sonde ; chaque appel
fabriquait donc son identité **à partir de l'horloge**. Le test dure
~0,15 s : quand les deux appels tombent de part et d'autre d'une frontière
de seconde, les identités diffèrent et le produit refuse.

**Les quatre hypothèses, tranchées** :

| | |
|---|---|
| produit | **correct** — il a mordu, exactement comme spécifié |
| harnais | **innocent**, mesuré : `execution.py` identique à l'octet, mutation appliquée à l'identique, interprétation inchangée |
| environnement | non en cause : l'horloge est impliquée, mais ce n'est ni une version ni une variable héritée |
| **test** | **le défaut est ici** : il représentait deux campagnes là où il en voulait une |

**La correction** : l'identité est partagée explicitement — la seconde
campagne reçoit la sonde de la première. Aucun changement du produit,
aucune exclusion, aucune exception de comparaison.

**Le franchissement de seconde est IMPOSÉ, pas attendu.**
`test_the_dry_run_and_the_real_one_are_one_campaign_across_a_second`
fournit l'horloge et la fait sauter d'une seconde entre deux sondes ; elle
vérifie d'abord que le franchissement a bien eu lieu — sans quoi la scène
serait vide — puis que l'identité partagée le tient.

**La preuve que le test mord encore.** Une mutation neuve — « l'essai à
blanc ne rend plus la main avant la campagne » — fait consommer le
désarmement, et elle est tuée **par `test_the_dry_run_does_not_consume_the_
disarm` lui-même**. La correction a supprimé une course contre l'horloge,
pas ce que le test garde.

**Et la garantie voisine n'est pas affaiblie** : « un désarmement d'une
autre campagne n'est pas recyclé » reste tenue, entièrement, par
`test_an_unblock_naming_another_campaign_is_not_recycled`, qui lui est
dédié — vérifié dans l'artefact officiel.

**Mesuré** : 0 échec sur 200 exécutions, contre ~3 sur 100 avant.

## Tests d'effet attendus

| garantie | test qui tombe si on la retire |
|---|---|
| la normalisation est celle du harnais | `test_the_normalisation_is_the_one_the_harness_uses` |
| elle retire tout ce qui varie | `test_normalising_removes_every_varying_field` |
| … et rien de plus | `test_normalising_keeps_every_deciding_field` |
| deux campagnes identiques sont égales | `test_two_identical_campaigns_compare_equal` |
| les durées seules ne comptent pas | `test_only_the_durations_differ_and_they_are_ignored` |
| chaque classe de différence est NOMMÉE | `test_every_class_of_difference_is_named` (5 cas) |
| toutes, pas la première | `test_all_the_differences_are_reported_not_just_the_first` |
| l'ordre du catalogue est comparé d'abord | `test_the_catalogue_order_is_compared_before_anything_else` |
| un rapport illisible refuse de conclure | `test_an_unreadable_report_refuses_to_conclude` (4 cas) |
| un rapport sans environnement est dit, pas complété | `test_a_report_without_environment_is_said_not_completed` |
| l'environnement n'est pas une différence de campagne | `test_an_environment_difference_is_not_a_campaign_difference` |
| l'essai à blanc ne consomme pas le désarmement | `test_the_dry_run_does_not_consume_the_disarm` |
| … et cela tient à travers une seconde | `test_the_dry_run_and_the_real_one_are_one_campaign_across_a_second` |

**Le contrôle** : `test_two_identical_campaigns_compare_equal` — sans lui,
un comparateur qui trouverait TOUJOURS une différence passerait toutes les
autres scènes.

## Règle d'arrêt

L'unité s'abandonne si elle exige : de modifier le produit, d'exclure un
test de la comparaison, d'ajouter une exception au verdict, ou de
requalifier la référence historique.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge |
|---|---|---|---|
| `lignes_production_estimees` | 217 | **229** | 71 sur 300 |
| `branches_non_nominales` | 3 | 3 | 5 sur 8 |
| `budget_semantique` | 4 | à relever à la clôture | 2 sur 6 |

**L'écart de 12 lignes** est la mutation neuve « l'essai à blanc ne rend
plus la main avant la campagne » et son commentaire — une preuve ajoutée
après l'estimation, pas du périmètre.

**Cinq fichiers**, dont deux comptés : `scripts/compare_campagnes.py` (185)
et `scripts/mutate_execution.py` (44). Non comptés :
`tests/test_comparaison_campagnes.py` (217),
`tests/test_probe_pilot.py` (+48 −1) et ce brief.

**`budget_semantique` sera réestimé après tout round correctif**, pas
seulement ici : c'est la règle tirée de #471, où 2 déclarés sont devenus 7
parce que trois objections avaient ajouté 99 lignes après le cadrage.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**,
après le merge. Pas ici : un brief modifié compte comme un brief de la
livraison en cours, et la suivante serait refusée.
