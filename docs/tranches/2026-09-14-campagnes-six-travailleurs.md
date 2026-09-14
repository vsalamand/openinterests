---
resultat_executable: Une campagne se mesure sur jusqu'à six travailleurs isolés et rend exactement les mêmes résultats normalisés qu'en séquentiel.
source_autoritative: scripts/mutate_execution.py
lignes_production_estimees: 193
branches_non_nominales: 3
budget_semantique: 4
---

# Tranche — Campagnes à six travailleurs

*Livraison **2**, depuis le `main` qui contient 1a et 1b (`0827b7a3`).
Dernière du chantier « Accélération des campagnes de mutations ». Elle
**utilise la comparaison livrée en 1b** : ses preuves d'acceptation ne
voyagent pas séparément d'elle.*

## Incertitude décisionnelle réduite

**Une campagne peut-elle coûter douze minutes au lieu de soixante-trois,
sans que le verdict change ?**

Mesuré sur cette machine : la suite portée est **purement CPU** — 11,7 s
dont 0,5 s de collecte, 910 tests, aucun test dominant. Il n'y a donc rien
à gagner sur le coût unitaire sans toucher à la suite ou au catalogue, ce
que le mandat interdit. Le seul levier est le nombre de travailleurs.

Mesuré aussi : six suites concurrentes rendent un débit de **3,66×**, pas
6× — chacune ralentit à ×1,64 sous la charge. **La cible de douze minutes
était de l'arithmétique ; la mesure la contredit.** `3807 s ÷ 3,66 ≈ 17
minutes`. Et une mutation à **161 s** — « le verrou attend son tour au lieu
de refuser » — ne se divise pas : elle fixe le plancher d'un lot.

Cette unité ne promet donc aucun chiffre. Elle promet que **le verdict ne
change pas**, et elle rapportera le temps réellement obtenu.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis : le harnais n'est pas le
produit. L'unité protège le **temps d'opérateur**, sans rien céder sur la
seule chose que la campagne fournit — un verdict qu'on peut croire.

## Chemin nominal

    python scripts/mutate_execution.py --workers 6

Six arbres de campagne, un par travailleur. Chacun tire ses mutations
d'une **file partagée** : la répartition suit la disponibilité, pas un
découpage a priori — sans quoi le lot qui hérite de la mutation à 161 s
fixerait seul la durée totale.

Les résultats sont **réordonnés au catalogue** avant d'être écrits.
L'artefact d'une campagne à six est donc **indiscernable** de celui d'une
campagne séquentielle, aux durées près — et c'est exactement ce que la
comparaison de 1b vérifie.

Le socle est vérifié **par arbre** : un arbre qui ne serait pas vert
invaliderait tout ce que son travailleur mesure.

Le suivi affiche les travailleurs actifs, dans le bloc déjà livré :

    L4  vue   [47/313 · 6 actifs · écoulé 2m07 · reste ~7m estimé]  …

## Chemin d'erreur

Trois branches, trois actions correctives distinctes :

1. **Un travailleur meurt** — expiration, arbre corrompu, levée
   inattendue → **tous s'arrêtent**, et **aucun verdict n'est rendu**. Un
   « 0 survivante » amputé des mutations d'un travailleur mort serait un
   faux verdict, et c'est la classe de défaut que ce harnais a déjà payée
   deux fois. L'opérateur relance après diagnostic.
2. **`--workers` au-delà de six** → refus, avec le plafond nommé. Six est
   le maximum arbitré ; huit est explicitement exclu.
3. **Un arbre n'est pas vert au socle** → la campagne s'arrête avant toute
   mutation, en nommant l'arbre. L'opérateur ne mesure pas sur un rouge.

## Interruption

Le nettoyage de la frontière bornée s'applique à chaque travailleur : un
`Ctrl-C` ou un `SIGTERM` arrête les six sessions et leurs descendants, les
fichiers mutés sont restaurés, et l'artefact officiel n'est pas touché —
il ne s'écrit qu'à la fin, atomiquement.

## Reprise

Aucune : une campagne ne reprend pas au milieu. Une mesure partielle
recollée à une autre ne dit pas sur quel arbre chaque moitié a tourné.

## Surfaces jumelles

**Celle qu'il ne faut pas créer** : le chemin séquentiel ne se duplique
pas. `--workers 1` emprunte **le même code** que `--workers 6` ; une
seconde implémentation « simple » divergerait, et c'est précisément la
divergence que la comparaison cherche à exclure.

**Celle que 1b a fermée** : la normalisation vit à un seul endroit, et la
comparaison l'importe.

## Doubles nécessaires

Une suite qui **déclare** son comportement par mutation — verte, rouge, ou
qui lève — pour éprouver la répartition, le réordonnancement et l'arrêt
global **sans lancer de vraie campagne**. Elle ne rend jamais un résultat
plausible pour une mesure qui n'a pas eu lieu.

Aucun double de travailleur : ce sont de vrais fils et de vrais
sous-processus, sinon la scène ne prouverait rien de la concurrence.

## Bloqueur MVP contre dette

**Bloqueur** : le réordonnancement et l'arrêt global. Sans eux, la
comparaison des vingt mutations ne peut pas rendre zéro différence.

**Dette nommée** : la **réutilisation vérifiable par empreintes** — la
troisième livraison du chantier initial — n'est pas faite. La référence des
3807 s reste une mesure historique sans provenance d'environnement.
**Checkpoint de fermeture** : le benchmark complet, qui produira une
référence séquentielle neuve avec environnement enregistré, et qui reste
soumis à autorisation.

## Tests d'effet attendus

| garantie | test qui tombe si on la retire |
|---|---|
| les résultats sont réordonnés au catalogue | `test_the_results_follow_the_catalogue_order_whatever_the_worker` |
| chaque mutation est mesurée **une fois** | `test_every_mutation_is_measured_exactly_once` |
| six travailleurs travaillent vraiment en même temps | `test_six_workers_actually_overlap` |
| la file équilibre, elle ne découpe pas a priori | `test_a_long_mutation_does_not_idle_the_other_workers` |
| un travailleur mort arrête tous les autres | `test_a_dying_worker_stops_every_other` |
| … et **aucun verdict n'est rendu** | `test_a_dying_worker_yields_no_report_at_all` |
| le socle est vérifié par arbre | `test_every_tree_is_green_before_any_mutation` |
| au-delà de six, refus nommé | `test_more_than_six_workers_is_refused` |
| le rapport dit combien de travailleurs | `test_the_report_says_how_many_workers` |
| le suivi montre les actifs | `test_the_progress_line_shows_the_active_workers` |
| **le chemin séquentiel n'est pas dupliqué** | `test_one_worker_takes_the_same_path_as_six` |

**Le contrôle** : `test_a_campaign_with_one_worker_still_publishes` — sans
lui, une répartition qui casserait **toujours** passerait les scènes
ci-dessus.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si elle exige : de dépasser six
travailleurs, de réduire la suite portée, de modifier le catalogue ou les
règles de verdict, de dupliquer le chemin séquentiel, ou d'excuser une
différence normalisée.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge |
|---|---|---|---|
| `lignes_production_estimees` | 137 | **193** | 107 sur 300 |
| `branches_non_nominales` | 3 | 3 | 5 sur 8 |
| `budget_semantique` | 4 | à relever à la clôture | 2 sur 6 |

**D'où venait 137, et d'où viennent 193.** `_mesurer()` extrait 25 ·
répartition, file et réordonnancement 35 · arrêt global 20 · `run()`
aiguillé et socle par arbre 25 · `--workers` plafonné 12 · métadonnée 5 ·
mesures 15.

L'écart de 56 lignes a deux causes, toutes deux nommables :

1. **Une correction trouvée AU CHECKPOINT, sur cette livraison même.** Le
   rapport publiait sous le nom `secondes` la **somme des durées par
   mutation**. Les deux coïncident en séquentiel, et seulement là : à six
   travailleurs, la somme vaut six fois le travail accompli pendant le même
   temps. La première campagne à six a donc annoncé **405 s pour une
   campagne qui avait duré 77 s** — le gain se lisait à l'envers.
   `secondes` garde désormais son sens d'origine, le temps écoulé, et la
   somme du travail est publiée à part sous son nom. Avec son commentaire
   et le raccord de trois scènes : ~30 lignes.

2. **`_repartir` est plus gros que 35 lignes.** La file partagée, le
   réordonnancement au catalogue, l'arrêt global qui garde la PREMIÈRE
   cause, et le garde « une mutation sans résultat et sans panne signalée
   ne se publie pas » — chacun porte son pourquoi.

Le chiffre est recalibré à 193 avant le premier push, les deux chiffres
conservés ici. Résultat exécutable inchangé, et **rien n'a été retiré pour
faire baisser le compteur**.

**L'incertitude s'est réalisée, à 41 %.** Six estimations, basses de 51 %,
11 %, 182 %, 198 %, 6 %, puis 41 %. J'avais écrit que « la concurrence
parle au système d'exploitation et nomme des cas un par un » : c'était la
bonne zone. Ce que je n'avais pas prévu, c'est qu'un défaut de MESURE
serait trouvé par le checkpoint lui-même — ce qui est, après tout, ce à
quoi sert un checkpoint.

**`budget_semantique` sera réestimé après tout round correctif**, pas
seulement ici.

## Le checkpoint, avant tout benchmark

Vingt mutations en séquentiel puis à six, **sur des entrées neuves
produites dans la même session** — aucun rapport antérieur ne sert de
référence. Empreintes des fichiers portés et de la table relevées avant et
après, publiées avec le résultat.

**Zéro différence normalisée exigée.** Les écarts historiques déjà
expliqués — la chute intermittente fermée par le montage corrigé, le socle
passé de 910 à 911 — restent **distincts** de cette comparaison : ils ne
servent ni de précédent ni d'excuse. La moindre différence est un STOP et
un diagnostic.

Le benchmark complet reste exclu tant que ce checkpoint n'a pas été rendu.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**,
après le merge.
