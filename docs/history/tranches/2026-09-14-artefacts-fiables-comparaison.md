---
resultat_executable: Un essai mesure un échantillon sans jamais publier l'artefact officiel, qui ne peut pas non plus être laissé tronqué.
source_autoritative: scripts/mutate_execution.py
lignes_production_estimees: 168
branches_non_nominales: 4
budget_semantique: 4
---

# Tranche — Artefacts fiables : publication atomique et essais

*Livraison **1a** de la coupe arbitrée le 2026-09-14 — recoupée en cours
d'écriture, voir « La coupe » plus bas. La livraison **1b**, « Comparaison des
campagnes », vient ensuite ; la livraison **2**, « Campagnes à six
travailleurs », après elle, et **utilise la comparaison de 1b** : ses preuves
d'acceptation ne voyagent pas séparément d'elle.*

## Incertitude décisionnelle réduite

**Comment savoir que deux campagnes ont mesuré la même chose ?**

On ne sait pas le faire aujourd'hui. Trois obstacles, tous constatés :

1. **La publication n'est pas atomique.** `ARTEFACT.write_text(...)` écrit en
   place : une coupure en cours d'écriture laisse l'artefact officiel
   TRONQUÉ, et un JSON tronqué se lit comme « campagne illisible » alors que
   la mesure, elle, avait abouti. On perdrait une preuve qui existait.

2. **Toute campagne écrit l'officiel.** Il n'y a aucun moyen d'en lancer une
   pour comparer sans remplacer la seule mesure complète qu'on possède.

3. **Les résultats bruts diffèrent toujours.** Mesuré : trois suites
   identiques rendent `…in 16.84s`, `…in 16.84s`, `…in 16.78s`. Le champ
   `result` porte une durée, et `secondes` en est une. Comparer sans
   normaliser ferait diverger deux campagnes rigoureusement identiques.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis : le harnais n'est pas le produit.
L'unité **protège** la seule chose que la campagne fournit — un verdict
qu'on peut croire — et rend possible l'acceptation de la livraison suivante.

## Chemin nominal

    python scripts/mutate_execution.py --sample 20 --out /tmp/seq.json
    python scripts/compare_campagnes.py /tmp/seq.json docs/machine/MUTATION-EXECUTION.json

La première commande mesure les vingt premières mutations du catalogue, dans
l'ordre, et écrit **hors de l'artefact officiel**. La seconde rend un rapport
exhaustif des différences sur les résultats **normalisés**.

Une campagne complète sans `--sample` ni `--out` publie l'officiel, **par
écriture atomique** : fichier temporaire, `fsync`, `os.replace`. Un lecteur
voit l'ancien fichier entier ou le nouveau entier, jamais un morceau.

Le suivi s'affiche sur la ligne de chaque mutation, sans nouvelle interface :

    L4  vue   [47/313 · écoulé 9m12 · reste ~52m estimé]  une panne d'écriture…

**Observé et estimé sont séparés par les mots, pas par une convention à
retenir** : `47/313` et « écoulé » sont mesurés ; « reste ~… estimé » porte
son tilde et son mot. Sous cinq mutations terminées, l'affichage est
`reste ?` — une estimation tirée de deux mesures n'en est pas une.

**L'estimation suit le DÉBIT GLOBAL observé**, pas la durée typique d'une
mutation (précision Vincent, 2026-09-14) : la médiane décrit le coût typique,
mais les mutations longues font partie du coût total — une campagne porte
une mutation à 161 s pour une médiane à 11,5 s. Le débit se mesure sur ce
qui est réellement terminé, donc il absorbe les longues sans les décrire.

## Chemin d'erreur

Quatre branches, quatre actions correctives distinctes :

1. **Échantillon ou sortie non officielle demandés** → l'artefact officiel
   est **refusé en écriture**, et le refus le dit. L'opérateur relit son
   essai dans le fichier qu'il a nommé.
2. **L'écriture atomique échoue** → l'ancien artefact est intact, le
   temporaire est retiré, et rien n'est publié. L'opérateur relance.
3. **Un rapport est illisible** — clé absente, JSON invalide → la
   comparaison REFUSE de conclure au lieu de traiter l'absence comme une
   égalité. L'opérateur régénère le rapport en cause.
4. **Les rapports diffèrent** → le rapport nomme CHAQUE différence :
   détections, tests tombés, comptes, ordre du catalogue. L'opérateur
   diagnostique ; il ne relance pas en espérant.

## Interruption

Sans effet sur l'artefact officiel : il ne s'écrit qu'à la toute fin, et
atomiquement. Un temporaire orphelin peut rester dans le répertoire de
destination ; il est nommé pour être reconnaissable et ne porte jamais le
nom de l'artefact.

## Reprise

Aucune : une campagne ne reprend pas au milieu. Une comparaison se relance
sans état.

## Surfaces jumelles

**Celle qu'il ne faut pas créer** : la normalisation vit à UN seul endroit,
dans le harnais, et la comparaison l'importe. L'écrire aussi dans le test
prouverait la normalisation du test, pas celle du harnais — or c'est une
normalisation TESTÉE qui est demandée.

**Celle que cette tranche ferme à moitié** : l'environnement effectif n'était
nulle part. Il entre dans l'artefact, en **liste blanche fermée**. La
référence historique, elle, ne l'a pas — et elle ne l'aura pas.

## Doubles nécessaires

Aucun double de suite : la comparaison se prouve sur des **rapports écrits à
la main**, ce qui est plus strict qu'une campagne — on y pose exactement la
différence qu'on veut voir nommée. L'écriture atomique se prouve sur une
écriture qui LÈVE au milieu, déclarée, jamais une réussite muette.

## Bloqueur MVP contre dette

**Bloqueur** : les trois obstacles ci-dessus. Sans eux, les vingt mutations
comparées de la livraison 2 ne sont pas exécutables — il n'y a ni essai sans
publication, ni normalisation, ni rapport de différences.

**Dette nommée** : la référence des 3807 s reste une **mesure historique**,
sans provenance d'environnement. Elle n'est pas requalifiée et ne sert pas de
référence au benchmark. **Checkpoint de fermeture** : le benchmark complet,
qui produira une référence séquentielle NEUVE avec environnement enregistré.

## Tests d'effet attendus

| garantie | test qui tombe si on la retire |
|---|---|
| la publication est un **remplacement**, pas une écriture en place | `test_publishing_replaces_the_file_it_does_not_write_into_it` |
| une écriture interrompue laisse l'ancien artefact **entier**, et rien ne traîne | `test_a_write_that_fails_midway_leaves_the_former_artefact_whole` |
| un échantillon ne publie jamais l'officiel | `test_a_sample_refuses_to_write_the_official_artefact` |
| une sortie nommée laisse l'officiel intact | `test_a_named_output_leaves_the_official_artefact_untouched` |
| l'échantillon garde l'ordre du catalogue | `test_a_sample_keeps_the_catalogue_order` |
| un échantillon **dit** qu'il en est un | `test_a_sample_says_it_is_a_sample` |
| l'environnement enregistré est une liste fermée | `test_the_recorded_environment_is_a_closed_whitelist` |
| aucune valeur de variable pouvant porter un chemin | `test_path_bearing_variables_record_presence_only` |
| ce qui a déjà faussé une campagne est enregistré | `test_the_environment_records_what_changes_a_measure` |
| l'estimation suit le **débit observé** | `test_the_estimate_follows_observed_throughput` |
| sous cinq mesures, aucune estimation | `test_no_estimate_is_shown_before_five_measures` |

**Le contrôle** : `test_a_full_campaign_still_publishes_the_official_artefact`
— sans lui, un refus d'écrire posé trop large passerait toutes les scènes
ci-dessus.

**Une scène a été trouvée VACUAIRE et remplacée.** La première version de
« la publication ne s'écrit pas en place » espionnait `os.open` sur le chemin
officiel — or `Path.write_text` passe par le `open` intégré, pas par
`os.open`. Elle aurait laissé passer exactement ce qu'elle interdisait,
vérifié en le faisant. Elle compare maintenant l'**inode** : un remplacement
en crée un neuf, une écriture en place garde le sien. Rien ne contourne cela.

## La coupe, faite en cours d'écriture

Le paquet mesurait **387 lignes** pour un plafond de 300. La condition de
recalibrage — « total mesuré ≤ 300 » — échoue, donc le chiffre ne se remonte
pas : la tranche se découpe.

Elle se coupe là où le brief nommait déjà deux garanties autonomes :

- **1a, ici** — *un essai ne publie jamais l'officiel, et l'officiel ne peut
  pas être laissé tronqué*. **168 lignes**, ses onze scènes, son contrôle.
- **1b, ensuite** — *deux campagnes se comparent sur ce qui décide*. La
  normalisation et `scripts/compare_campagnes.py`, avec
  `tests/test_comparaison_campagnes.py` — écrits et verts (23 scènes), mis de
  côté sans être amputés.

**Chaque morceau garde sa garantie ET ses preuves.** Rien n'a été retiré pour
tenir un chiffre : le code de 1b existe, il attend sa tranche.

**Pourquoi l'estimation a manqué de 198 %.** J'ai estimé le nombre de
*concepts*, pas les lignes que ce dépôt exige : ici chaque garde porte son
« pourquoi » en commentaire, et c'est ce qui rend le code relisable. Le
comparateur estimé à 30 lignes en fait **185** — nommer chaque classe de
différence avec sa clé, en refusant de conclure sur l'illisible, ne tient pas
en trente lignes. C'est ma quatrième estimation basse (51 %, 11 %, 182 %,
198 %) et la cause est la même à chaque fois.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si elle exige : d'enregistrer une
variable hors de la liste blanche, de requalifier la référence historique, de
toucher à la suite portée, au catalogue ou aux règles de verdict, ou
d'anticiper le moindre travailleur.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge |
|---|---|---|---|
| `lignes_production_estimees` | 130 | à confirmer sur le diff final | 170 sur 300 |
| `branches_non_nominales` | 4 | 4 | 4 sur 8 |
| `budget_semantique` | 4 | à relever à la clôture | 2 sur 6 |

**D'où vient 130.** Publication atomique 20 · échantillonnage 12 · sorties non
officielles 18 · métadonnées et environnement 20 · normalisation 15 ·
comparaison exhaustive 30 · suivi 15.

**Cinq fichiers** : `scripts/mutate_execution.py` et
`scripts/compare_campagnes.py` (comptés) ·
`tests/test_mutation_frontier.py`, `tests/test_comparaison_campagnes.py` et
ce brief (non comptés, ~200 lignes de tests).

**L'incertitude, et la leçon appliquée.** Mes quatre dernières estimations de
lignes sont sorties basses de 51 %, 11 %, 182 % et 0 %. Le facteur de 182 %
portait sur une frontière qui parle au système d'exploitation ; ici,
`os.replace` et `fsync` en sont, et c'est la zone à risque.

**Et `budget_semantique` se réestime APRÈS tout round correctif**, pas
seulement ici. C'est exactement ce que je n'ai pas fait sur la livraison
précédente : 2 déclarés, **7 consommés**, parce que trois objections avaient
ajouté 99 lignes et 7 scènes après le cadrage.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**,
après le merge. Pas ici : un brief modifié compte comme un brief de la
livraison en cours, et la suivante serait refusée.
