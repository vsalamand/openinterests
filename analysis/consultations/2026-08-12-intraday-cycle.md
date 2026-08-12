# Le cycle intraday — sept étapes, une journée, une métrique

Plan v1, 2026-08-12. Définition produit de Vincent, adoptée telle
quelle :

> discovery d'idées de trades → catégorisation des idées → définition de
> plans de trades → sélection des trades → **exécution des trades** →
> analyse et apprentissage → optimisation des plans, de la sélection et
> des setups. Cela fonctionne sous forme de cycle journalier pour
> l'intraday. **La north star metric c'est de maximiser le R.**

Ce document est le plan de référence du produit. `IDEA-ENGINE.md`
redevient ce qu'il aurait dû rester : la spécification de l'étape 1.

## 0. Ce que ce plan corrige

Le système actuel n'est pas un agent de trading, c'est un **appareil de
mesure**. Sa sortie est un verdict fiable — « cette famille paie / ne
paie pas » — et il est excellent à ça. Il ne produit aucun R, et il n'a
jamais eu le R comme objectif : la métrique qui le pilotait réellement
était « atteindre N=40 et rendre un verdict ».

Le diagnostic, assumé : trois jours de travail sont allés durcir les
étapes 6 et 7, qui ne produisent pas un R, elles le mesurent
proprement — pendant que les étapes 1 et 5 restaient vides.

**Deux conséquences structurelles de la north star.**

1. **Le R est mesurable à capital zéro.** Une card est une unité de
   risque définie par son stop, et chaque résolution est journalisée en
   R. « Maximiser le R » est donc exécutable aujourd'hui, et n'est pas
   bloqué par l'absence d'argent.
2. **L'ordre des priorités s'inverse.** Le R ne peut venir que des
   étapes 1 et 4 — trouver des candidats, et bien choisir parmi eux.
   Ce sont les deux moins construites. Un système optimisé contre le
   faux positif produit des morts de familles, pas du R.

## 1. L'inventaire honnête, étape par étape

| Étape | Ce qui existe | État |
|---|---|---|
| 1. Discovery | T1–T5, tous nés de consultations ponctuelles. Aucune récupération continue. | **quasi vide** |
| 2. Catégorisation | `COVERAGE-MAP.md`, `setup_type`, 8 axes de confluence, familles gamma | correct |
| 3. Plans de trades | entrée/cible/stop/R:R nets de friction, cards immuables hachées, `RULESET.md` versionné | **solide** |
| 4. Sélection | `select_verdict`, SELECT_MIN, veto structure, `family_allowed` | existe, **jamais mesurée** |
| 5. Exécution | rien. `paper_executor.py` est un comparateur de politiques, pas un exécuteur | **absent** |
| 6. Analyse | resolver, MFE/MAE, post-mortems, rapport de cohorte | **le plus outillé** |
| 7. Optimisation | `management_replay`, `select_min_read`, versioned iteration | en pièces, **ne reboucle pas** |

Deux étapes plaquées or, deux étapes vides, et aucune boucle. C'est la
forme du problème.

## 2. L'INSTRUMENT CENTRAL : la décomposition du R par étape

C'est la pièce qui manque et qui change tout le reste.

Aujourd'hui, quand une card perd 1R, **personne ne sait quelle étape a
perdu**. Le setup n'avait aucun edge ? On a sélectionné les mauvais ?
La cible était hors d'atteinte ? Le stop trop serré ? Sans réponse,
l'optimisation de l'étape 7 est du bricolage au jugé — et c'est
exactement pourquoi elle n'a jamais rebouclé.

Or **les ingrédients existent déjà** et personne ne les a assemblés :

| Question | Ce qui y répond | Déjà journalisé ? |
|---|---|---|
| La famille a-t-elle un edge du tout ? | R moyen de tous les setups détectés, sélectionnés ou non | **oui** — paires RAW+SELECTED |
| La sélection ajoute-t-elle du R ? | R des SELECTED − R des RAW rejetés | **oui**, jamais lu |
| La cible était-elle atteignable ? | MFE : le prix a-t-il touché la cible avant le stop ? | **oui** |
| Le stop était-il trop serré ? | MAE : de combien a-t-il manqué de survivre ? | **oui** |
| L'exécution coûte-t-elle du R ? | fill réel − fill théorique | **non** — c'est l'étape 5 |

> **`analysis/r_attribution.py`** : pour une période, décompose le R
> réalisé en **edge brut / apport de sélection / géométrie du plan /
> coût d'exécution**. Chaque terme est une soustraction entre deux
> populations déjà journalisées, pas un modèle. Somme des termes = R
> réalisé, par construction — ce qui rend la décomposition vérifiable
> plutôt que plausible.

C'est ce que ce plan livre en premier, avant tout nouveau détecteur :
sans lui, on ne saura pas où le R se perd, et toute optimisation sera
une opinion. Il tourne sur les données déjà accumulées — il produit un
résultat **le jour où il est écrit**, pas dans douze semaines.

## 3. Étape 5 — l'exécution simulée

Arbitrage de Vincent : exécution **simulée**, câblée dans le cycle,
zéro capital. C'est précisément ce que `CAPITAL-RULES.md` exigeait déjà
(paper-live avant le moindre euro) ; la clause « l'exécution sera une
app séparée » continue de gouverner le capital RÉEL.

Ce que l'étape fait, et qui n'existe nulle part aujourd'hui :

- **prend** les cards que l'étape 4 a sélectionnées, et seulement
  celles-là ;
- tient un **livre de positions** : ouvertes, en attente, exposition
  courante en R ;
- applique des **règles de portefeuille** — exposition maximale
  simultanée, refus d'un trade corrélé à une position déjà ouverte,
  refus au-delà du budget de risque du jour ;
- mesure le **coût d'exécution** : écart entre le fill théorique de la
  card et le fill simulé sous une politique déclarée (touch, retest,
  ouverture de la bougie suivante — les politiques que
  `paper_executor.py` sait déjà comparer) ;
- journalise dans `data/executions.jsonl`, distinct du journal de
  cards : **une card est une prédiction, une exécution est un acte**.
  Les confondre est ce qui rend le R actuel inattribuable.

Ce que l'étape 5 apporte au R, concrètement : les règles de
portefeuille sont un levier de R **indépendant de l'edge**. Refuser le
troisième trade corrélé de la journée change le R cumulé sans
qu'aucun détecteur ne change. C'est mesurable dès le premier jour, par
bras virtuels — le même trade compté avec et sans la règle.

## 4. Étape 7 — optimiser sans data-mining

La tension est réelle : un cycle **quotidien** qui optimise, contre une
doctrine qui dit que l'apprentissage n'atterrit qu'aux frontières de
round. Elle est déjà tranchée, et pas par ce document — par la décision
« VERSIONED ITERATION replaces frozen rounds » (2026-08-09) : les
règles peuvent changer chaque semaine par **bump de version + changelog
daté**, les preuves s'accumulent à travers les versions, et le seul
péché est la **dérive silencieuse**.

Ce plan s'y range sans la rouvrir, avec une seule règle propre :

> **Le cycle est quotidien, l'optimisation est hebdomadaire.** Le jour
> produit des observations ; la semaine produit au plus **un** bump de
> version, motivé par un terme identifié de la décomposition du R, avec
> son bras contrefactuel virtuel. Un changement qu'aucun terme ne
> motive n'est pas une optimisation, c'est un réglage.

Le contrefactuel virtuel est ce qui rend l'itération non-destructive :
toute politique calculable a posteriori sur MFE/MAE (gestion, stop,
cible, règles de portefeuille) est évaluée sur **tous** les trades
passés, pas seulement les futurs. Changer une politique ne coûte donc
pas la remise à zéro d'un compteur.

## 5. La journée

| Heure UTC | Étape | Coût |
|---|---|---|
| en continu | 1 — moisson d'idées (anomalies du journal, X, événements exogènes) | ~0 |
| 13:00 | 3-4 — scan, détection, sélection (`intraday_scan.py`, existant) | 0 |
| 13:00 | **5 — exécution simulée sur les cards sélectionnées** | 0 |
| 14:30 | 5 — mise à jour du livre après l'Initial Balance | 0 |
| en continu | 6 — résolution, MFE/MAE, post-mortems (existant) | 0 |
| quotidien | 6 — **décomposition du R de la veille**, une ligne | 0 |
| hebdomadaire | 2 + 7 — catégorisation des idées captées, au plus un bump de version | attention |

Le cycle est **$0 en API** sauf la moisson X. Ce qu'il coûte est de
l'attention, et c'est le seul budget qui compte.

## 6. Ce qui se construit, dans l'ordre — et pourquoi cet ordre

L'ordre suit la north star : ce qui produit ou révèle du R d'abord.

1. **`analysis/r_attribution.py`** — la décomposition, sur les données
   déjà journalisées. Produit un résultat immédiat et dit où le R se
   perd. Sans lui, tout le reste est aveugle.
2. **Étape 5, l'exécution simulée** — le livre, les règles de
   portefeuille, `data/executions.jsonl`, les bras virtuels avec et
   sans chaque règle. C'est le levier de R indépendant de l'edge.
3. **`analysis/select_min_read`, exécuté** — la sélection existe et n'a
   jamais été mesurée. Le read est pré-enregistré et n'attend que
   d'être lancé sur le N accumulé.
4. **Étape 1, la moisson** — `IDEA-ENGINE.md`, ramené à sa fonction et
   allégé de la gouvernance qui l'a fait gonfler. Il alimente le
   dénominateur en candidats, ce qui n'a d'intérêt qu'une fois qu'on
   sait choisir (3) et exécuter (2).

Les points 1 à 3 tournent sur des données **déjà là**. Le premier
livrable n'est pas dans douze semaines.

## 7. Comment on saura que ça marche

La north star est le **R cumulé**, tous bras confondus, lu chaque
semaine. Les critères, pré-écrits :

- **4 semaines** : la décomposition du R doit **identifier un terme
  dominant**. Si les quatre termes sont du bruit, l'instrument est
  insuffisant et c'est lui qu'on corrige, pas les détecteurs.
- **8 semaines** : au moins un levier actionné doit avoir amélioré le R
  cumulé **de son bras contrefactuel** — un levier, pas l'edge : une
  règle de portefeuille, une politique de fill, un seuil de sélection.
  C'est atteignable sans aucun edge nouveau, et c'est le test que la
  boucle reboucle.
- **12 semaines** : le R cumulé du produit doit être supérieur à celui
  du même flux de setups sans sélection ni règles de portefeuille.
  Sinon, les étapes 4, 5 et 7 ne servent à rien et il faut le dire.

Aucun de ces critères ne demande un edge nouveau. C'est délibéré : on
teste d'abord que **la machine transforme un flux donné en plus de R**,
avant de lui demander de trouver de meilleurs flux.

## 8. Ce que ce plan NE fait PAS

- Il n'engage **aucun capital**, et ne change pas `CAPITAL-RULES.md`.
- Il ne publie rien de nouveau vers le lecteur. Le brief existant vit
  sa vie ; si l'attention entre en conflit, **c'est le cycle qui cède**.
- Il ne promet pas d'edge. Il promet de savoir **où le R se perd**, ce
  qui est aujourd'hui inconnu.
- Il ne rouvre pas la doctrine anti-data-mining : il s'inscrit dans la
  versioned iteration déjà décidée.

## 9. Questions au panel

1. La **décomposition du R en quatre termes** (edge brut / apport de
   sélection / géométrie du plan / coût d'exécution) est-elle la bonne
   première pièce, et la décomposition est-elle correcte — un terme
   manque-t-il, deux se recouvrent-ils ?
2. Les critères de succès à 4 / 8 / 12 semaines testent-ils bien que
   **la machine produit du R**, et non qu'elle tourne ? Sont-ils
   falsifiables tels qu'écrits ?
3. L'exécution simulée est-elle un vrai levier de R indépendant de
   l'edge, ou une couche d'instrumentation de plus déguisée en étape
   produit ?
4. L'ordre de construction (attribution → exécution → mesure de la
   sélection → moisson) est-il le chemin le plus court vers du R, ou
   en existe-t-il un plus court ?
5. Reste-t-il quelque chose entre ce plan et 5/5 ? Nomme-le
   précisément, et dis ce qu'il vaut en points.

Termine par une **NOTE: x/5** et les trois améliorations qui gagnent le
plus de points.
