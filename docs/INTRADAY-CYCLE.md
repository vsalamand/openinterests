# Le cycle intraday — sept étapes, une journée, une métrique

Plan **v2**, 2026-08-12. Définition produit de Vincent, adoptée telle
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
| 7. Optimisation | `analysis/optimise.py`, le dimanche | **câblée** — lit les 7 étapes, propose au plus 1 bump/semaine |

Deux étapes plaquées or, deux étapes vides, et aucune boucle. C'est la
forme du problème.

## 2. L'INSTRUMENT CENTRAL : la décomposition du R par étape

C'est la pièce qui manque et qui change tout le reste.

Aujourd'hui, quand une card perd 1R, **personne ne sait quelle étape a
perdu**. Le setup n'avait aucun edge ? On a sélectionné les mauvais ?
La cible était hors d'atteinte ? Le stop trop serré ? Sans réponse,
l'optimisation de l'étape 7 est du bricolage au jugé — et c'est
exactement pourquoi elle n'a jamais rebouclé.

### Une CHAÎNE, pas quatre effets indépendants (correction du round 1)

La v1 décomposait le R en quatre effets — edge brut, sélection,
géométrie, exécution — mesurés chacun « toutes choses égales par
ailleurs ». Gemini a eu raison de refuser : des effets mesurés
indépendamment **ne somment pas** au total, parce que sélection et
géométrie ne sont pas orthogonales, et le résidu se déverse en silence
sur le terme d'edge brut.

Le remède n'est pas un terme de covariance. C'est de changer la forme
de la décomposition : une **chaîne** de populations emboîtées, où
chaque terme est la différence entre deux étages consécutifs.

```
R(null) → R(détecté) → R(sélectionné) → R(pris) → R(rempli) → R(géré)
```

La somme des étapes **télescope** vers le R réalisé, exactement, sans
qu'aucune indépendance ne soit supposée. Ce qu'on abandonne à la place :
l'indépendance à l'ORDRE — une étape vaut ce qu'elle vaut *sachant les
étapes précédentes*. C'est un vrai coût, il est déclaré, et l'ordre
retenu est le seul qui se défende : celui du pipeline lui-même. C'est
aussi celui qui répond à la question opérationnelle — *« qu'est-ce que
cette étape ajoute par-dessus ce qui la précède »* — qui est la
question dont on a besoin pour décider où dépenser l'effort.

### Ce qui est RÉALISÉ, et ce qui ne l'est pas

Le plus important, et je l'avais raté dans la v1 : **la géométrie n'est
pas un terme attribuable aujourd'hui**. `intraday_scan.py` journalise le
groupe SELECTED comme une copie du setup — les deux groupes **partagent la
même géométrie**. Rien de réalisé ne les sépare sur cet axe, donc un
terme « géométrie » calculé depuis le journal mesurerait zéro en se
faisant passer pour une mesure.

| Étape | Différence | Statut |
|---|---|---|
| référence | R du groupe null (une entrée déterministe par actif et par jour) | **réalisé** |
| détection | R(détecté) − R(null) | **réalisé** |
| sélection | R(sélectionné) − R(détecté) | **réalisé** |
| géométrie | R(autre géométrie) − R(géométrie du détecteur) | **virtuel** — recalculable sur MFE/MAE, jamais réalisé |
| portefeuille | R(pris) − R(sélectionné) — le coût des trades REFUSÉS par les règles (Grok, round 1) | **réalisé, en parallèle** — le livre chiffre les 5 politiques ; aucune n'est vive |
| exécution | R(rempli) − R(pris au prix théorique) | **virtuel** — recensement du remplissage, recalculé sur les bougies |
| gestion | R(géré) − R(plan tenu) (Fable, round 1) | **virtuel** — l'intraday tourne UNMANAGED par doctrine |

Les deux termes que le panel voulait ajouter — coût de non-exécution
(Grok) et coût de gestion (Fable) — sont adoptés **comme étapes de la
chaîne**, ce qui règle au passage le recouvrement que Fable signalait
entre gestion et géométrie : dans une chaîne, deux étapes ne peuvent
pas se recouvrir, ils se succèdent.

**Et ce tableau dit quelque chose que ni le plan ni le panel n'avaient
formulé** : trois étapes seulement sont réalisées aujourd'hui, et deux
des trois sont exactement la **détection** et la **sélection** — les
étapes 1 et 4. L'instrument confirme l'inversion de priorité au lieu de
se contenter de l'affirmer.

> **`analysis/r_attribution.py`** : calcule les étapes réalisées sur la
> période, avec `assert somme(étapes) == R réalisé` comme test — non
> pas parce qu'on l'espère, mais parce que la construction le garantit
> et qu'un test le protège d'une régression future (ChatGPT).
> Chaque ligne est estampillée `(ruleset, model_id, timeframe, asset)` —
> la clé de cohorte qui existe déjà — parce que l'étape de détection
> n'est comparable dans le temps que si la version du détecteur et de la
> donnée sont identifiées (ChatGPT, siège Risk).

Il tourne sur les données déjà accumulées : il produit un résultat **le
jour où il est écrit**, pas dans douze semaines.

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
groupes virtuels — le même trade compté avec et sans la règle.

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
> son groupe contrefactuel virtuel. Un changement qu'aucun terme ne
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

1. **`analysis/r_attribution.py`** — la chaîne, sur les données déjà
   journalisées. Produit un résultat immédiat et dit où le R se perd.
   Sans lui, tout le reste est aveugle.
2. **`analysis/select_min_read`, exécuté** — la sélection existe et n'a
   jamais été mesurée. Le read est pré-enregistré et n'attend que
   d'être lancé sur le N accumulé. C'est l'étape « sélection »
   regardé de près.
3. **Puis 1 ou 5, selon une MESURE, pas selon un goût.** Gemini et
   ChatGPT font la même objection : construire un moteur de
   portefeuille sur un entonnoir quasi vide est de la sur-ingénierie —
   *« un gestionnaire de risque complexe appliqué à un goulot de
   candidates produit de la sur-ingénierie sur un échantillon
   insuffisant »*. Ils ont probablement raison : le scan tourne une
   fois par jour, sur deux actifs, et le groupe null est calibré à UNE
   entrée par actif et par jour. Des règles qui gouvernent l'exposition
   simultanée n'ont alors presque rien à gouverner.

   Mais « probablement » n'est pas une mesure, et le compteur est
   gratuit :

   > **La porte** : `r_attribution.py` sort aussi le **débit de
   > l'entonnoir** — setups détectés et sélectionnés par jour, sur la
   > période. Si le débit sélectionné est **< 2 par jour**, l'étape 5
   > ne gouverne rien : on construit l'étape 1 d'abord. Au-dessus,
   > l'étape 5 passe devant, parce que son levier est indépendant de
   > l'edge et donc plus court.

   Le seuil est écrit avant de regarder le chiffre.

Les points 1 et 2 tournent sur des données **déjà là**. Le premier
livrable n'est pas dans douze semaines, et c'est lui qui ordonne la
suite.

## 6bis. La décomposition du R VA AU LECTEUR

Grief unanime du round 1, aux quatre voix et sur trois sièges
(CPO/CDO/CRO) : douze semaines sans valeur lecteur. Et les quatre
proposent le même remède, qui est le levier le mieux noté du round —
*« la décomposition du R serait un contenu lecteur exceptionnel et
personne ne le voit »* (Fable), *« un P&L explain public : où le R se
gagne et se perd »* (ChatGPT), *« transforme un outil de diagnostic
interne en argument de rétention »* (Gemini).

Ils ont raison, et le blocage que j'avais en tête n'existe pas : la
décomposition **ne publie aucune prédiction**. Elle raconte du passé
mesuré. Rien dans la doctrine n'interdit de publier un résultat ; ce
qui est interdit est de publier une idée non mesurée.

> **Chaque vendredi, quatre lignes dans le brief existant** : le R
> cumulé de la semaine, et les étapes réalisées — référence, détection,
> sélection. Rendu depuis la sortie de `r_attribution.py`, jamais
> saisi. Aucun setup, aucun niveau, aucune direction.

C'est le seul endroit de ce projet où l'honnêteté est un argument
produit : publier où l'on perd du R, chaque semaine, y compris quand
c'est mauvais. Et ça donne au siège CRO ce qu'il réclame depuis quatre
rounds sans qu'un prix soit inventé.

## 6ter. Le contrefactuel virtuel est le vecteur de sur-ajustement

Objection la plus lourde du round, aux quatre voix, et la mieux
formulée par Fable : les politiques virtuelles recalculées sur MFE/MAE
**sur tous les trades passés** sont exactement le vecteur d'overfitting
que la doctrine interdit — *« sans correction de multiplicité ni split
temporel, le critère 8 semaines sera atteint par hasard »*.

C'est juste, et c'est d'autant plus sérieux que le contrefactuel
virtuel est ce qui rend l'itération non-destructive : je m'appuyais
dessus sans le protéger. Trois verrous, tous réutilisant des
mécanismes qui existent déjà :

1. **Split temporel obligatoire.** Une politique se calibre sur le
   passé et se valide sur les trades **postérieurs au bump** qui
   l'adopte. Un chiffre calculé sur la fenêtre qui l'a inspirée n'est
   jamais une preuve — c'est le verrou temporel de `IDEA-ENGINE.md`,
   appliqué aux politiques au lieu des idées.
2. **Catalogue fermé, pré-enregistré** (ChatGPT). Les politiques
   testables sont listées d'avance — fills, règles de portefeuille,
   stops et cibles dérivables de MFE/MAE. Une politique hors catalogue
   consomme un ticket, comme une variable hors liste blanche.
3. **La multiplicité est facturée au dénominateur PARTAGÉ.** Chaque
   politique comparée est une ligne dans `analysis/denominator.py`, au
   même titre qu'une famille de setups. Le plafond dérivé de quatre
   hypothèses simultanées ne connaît pas la différence entre « tester
   un détecteur » et « tester une politique de gestion » — et c'est
   précisément le point, sinon les politiques deviennent le canal par
   lequel on teste gratuitement.

## 7. Comment on saura que ça marche

La north star est le **R cumulé**, tous groupes confondus, lu chaque
semaine.

**LES CRITÈRES SONT ÉVÉNEMENTIELS, PLUS CALENDAIRES** (2026-08-16,
Vincent : *« 4 semaines c'est trop. Notre asset le plus précieux est le
temps. Il faut qu'on soit plus agile. À la semaine »* ; design validé
par le comex 4 voix sur 4, verrous compris —
`consult/2026-08-16-weekly-cadence-phase3-answers.md`). Ce qui rend une
lecture possible est le N, pas la date : un calendrier force soit
l'attente d'un terme déjà lisible, soit un « verdict » sous le plancher
qui est une pièce de monnaie déguisée. La version calendaire d'origine
(4/8/12 semaines) reste au changelog de ce round pour mémoire.

- **Premier terme dominant** : à la première lecture dominicale où un
  terme de la décomposition est **lisible** (8 résolutions par côté,
  le plancher de la chaîne) **et dominant**. Si tous les termes restent
  du bruit alors que le N monte, l'instrument est insuffisant et c'est
  lui qu'on corrige, pas les détecteurs.
- **Levier jugé** : un levier actionné est jugé à la **première lecture
  lisible suivante** de son groupe contrefactuel — plus une échéance
  fixe.
- **Produit vs flux nu** : critère inchangé — le R cumulé du produit
  doit battre le même flux sans sélection ni règles de portefeuille à
  **N poolé ≥ 40** (le plancher pré-enregistré de
  `select_min_read.py`) — sans date.

**Les verrous qui rendent la cadence hebdomadaire honnête** (comex
2026-08-16, tous exécutables) :

1. **La barre de persistance — option B, arbitrée par Vincent** («
   Ok go avec B ») : un terme ne motive un bump de la règle VIVE que si
   son signe a tenu **3 lectures dominicales lisibles consécutives OU**
   si ses deux côtés portent **N ≥ 16** (`optimise.PERSIST_READS`,
   `optimise.PERSIST_N`). La forme « OU » s'adapte au débit au lieu de
   parier dessus. Les câblages de groupes témoins restent libres.
2. **Le journal immuable des lectures** (`data/stage7_reads.jsonl`) :
   une ligne par lecture dominicale — terme, signe, cohorte (version de
   ruleset), N par côté, hash du journal de cartes — écrite même quand
   rien n'est lisible. Le compteur de persistance se DÉRIVE de ces
   lignes, jamais d'un état en mémoire ; chaque regard est comptable.
   **La série exige la MÊME cohorte, pas seulement le même terme et le
   même signe** (Risk, comex 2026-08-16, 4/4 : « stratifier par version
   de ruleset est obligatoire, le tampon [changelog] ne suffit pas — la
   persistance 3-dimanches comparerait deux populations si un bump
   démarre entre-temps ») : `optimise.persistence_streak` casse la
   série dès que la cohorte change, au lieu de continuer sur une
   population différente.
3. **L'invariant P3** : un bump de la règle de sélection vive exige une
   règle candidate pré-inscrite au registre
   (`docs/PREREGISTRATIONS.jsonl`) — axes utilisés, signe attendu par
   axe, forme du seuil, date de coupure — jugée sur cartes postérieures
   uniquement, **un seul candidat actif à la fois**. Tout ce qui n'est
   pas inscrit est un instrument de lecture sans droit d'action.
   L'enforcement automatique à l'inscription arrive avec le premier
   candidat ; le construire avant serait de la machinerie spéculative.
4. **L'alerte de stagnation** : quand rien n'est lisible et que le N
   n'a pas progressé sur deux lectures, l'étape 7 le dit en clair — le
   silence n'est pas une absence de problème, la contrainte est en
   amont.
5. **La calibration par axe** (`analysis/axis_calibration.py`,
   dimanche) : exploratoire, contrôles de signe uniquement — jamais de
   poids ajustés sous N < 40 par axe — moyennes nettes de friction, set
   scellé par hash, les six regards facturés au dénominateur partagé.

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

## 9. Le round 1, et ce qu'il a changé

Round 1 : **3/5, 4/5, 3/5, 3/5** — moyenne 3,25. Adopté en v2 :

| Objection | Voix | Réponse en v2 |
|---|---|---|
| Les quatre termes supposent à tort l'indépendance sélection/géométrie ; le résidu biaise l'edge brut | Gemini | §2, **chaîne séquentielle** — somme exacte sans hypothèse d'indépendance ; le coût déclaré est l'ordre |
| Il manque le coût de non-exécution (trades refusés par le portefeuille) | Grok | §2, étape `portefeuille` |
| Il manque le coût de gestion, qui recouvre la géométrie | Fable | §2, étape `gestion` — dans une chaîne, deux étapes se succèdent au lieu de se recouvrir |
| La somme des termes doit être ASSERTÉE, pas supposée ; l'edge brut est confondu par la version du détecteur | ChatGPT | §2, test d'invariant + estampille de cohorte sur chaque ligne |
| Zéro valeur lecteur en 12 semaines | **4/4** | §6bis, la décomposition part au lecteur chaque vendredi |
| Les contrefactuels virtuels sur tout le passé = overfitting ; le critère 8 semaines sera atteint par hasard | **4/4** | §6ter, split temporel + catalogue fermé + multiplicité facturée au dénominateur partagé |
| Construire l'étape 5 sur un entonnoir vide est de la sur-ingénierie | Gemini, ChatGPT | §6, l'ordre est décidé par un **débit mesuré**, seuil écrit d'avance |

Et une correction que le panel n'a pas trouvée, plus lourde que celles
qu'il a trouvées : **la géométrie n'était pas calculable**. Les groupes
RAW et SELECTED partagent le même setup, donc le terme « géométrie » de
la v1 aurait mesuré zéro en se présentant comme une mesure. Il est
reclassé en virtuel.

## 9bis. LA PREMIÈRE EXÉCUTION — et les deux défauts qu'elle a trouvés

`r_attribution.py` a tourné sur les vrais journaux le jour où il a été
écrit, ce qui était l'argument du §6. Il a produit un résultat **et
deux findings sur lui-même**, ce qu'aucun round de panel n'aurait donné.

**Finding 1 — la porte tranchait sur une population non estampillée.**
Sur `data/cards.jsonl` : 29 résolutions, dix jours, et tous les groupes à
zéro — non pas parce que rien n'a été sélectionné, mais parce que rien
ne porte d'estampille de groupe. La porte a quand même imprimé son
verdict, calculé sur ce zéro. Un verdict tiré d'une métadonnée absente
est indiscernable d'un verdict tiré d'une mesure, et c'est la classe de
défaut que tout ce projet paie en boucle. La porte refuse désormais de
trancher sans estampille, et le dit.

**Finding 2 — la chaîne poolait deux produits.** Sur
`data/filtered_cards.jsonl` : `intraday-2.2`, `intraday-2.4` **et
`swing-2.1`** moyennés dans les mêmes étapes. C'est R-01 un cran plus
haut, et l'invariant de stratification ne l'a pas vu parce qu'il vérifie
qu'un agrégat RAPPORTE ses axes, pas que l'arithmétique les RESPECTE —
le bloc « Populations » affichait fidèlement les trois rulesets, sous
une chaîne qui les avait déjà mélangés. La séparation se fait maintenant
**avant** le calcul, et il n'existe plus de chaîne poolée : une moyenne
de deux produits n'est pas une mesure plus faible, c'est une autre
quantité, sans signification.

Deux ajouts venus du même passage : chaque étape porte son `n` et
refuse de s'appeler une lecture sous `LINK_MIN_N`, parce que le premier
étape de sélection valait −0,604R **sur un seul trade** ; et les
NIVEAUX par groupe sont publiés à côté des étapes, ce qui rend toute
autre chaîne recalculable par le lecteur — la réponse continue et
gratuite à la dépendance à l'ordre, là où Gemini demandait un audit de
permutation trimestriel.

**Ce que la mesure dit, et ce qu'elle ne dit pas.** Le débit sélectionné
est de **0,33 setup/jour** contre un seuil minimum pré-enregistré de 2,0 : la
porte tranche pour **l'étape 1 avant l'étape 5**, et c'est le seul
chiffre du lot qui soit solide, parce que l'écart ne dépend pas du N.
Tout le reste — les étapes — repose sur n=1 à n=5 et n'est pas une
lecture. Le panel est arrivé à la même conclusion par un autre chemin
(trois voix sur quatre en font leur amélioration n°1), ce qui est le
seul endroit où son avis ajoute de la confiance plutôt que du bruit.

## 9ter. L'ÉTAPE 5 EST CÂBLÉE — et ce que la deuxième exécution a mesuré

Le livre (`src/openinterests/intraday/book.py`) tourne dans la chaîne :
cinq politiques de portefeuille rejouées **en parallèle** sur le même
flux, `unlimited` en groupe de référence obligatoire. Sans ce groupe, « ce
que le plafond a coûté » serait un contrefactuel invérifiable ; avec
lui, le coût de chaque restriction est une soustraction.

**Le livre ne choisit aucun seuil.** Les cinq jeux de règles sont un
éventail, pas une recommandation, et le niveau auquel une règle mord se
tranche par Vincent (CLAUDE.md, 2026-08-12). L'agent chiffre.

Trois défauts trouvés en le construisant, tous par un test :

1. **Le premier `replay` ignorait le TEMPS** — il fermait une carte à
   l'instant où il l'offrait dès lors qu'elle avait fini par se
   résoudre. Rien ne bloquait rien, et **tous les plafonds se mesuraient
   comme gratuits**. Une place est désormais tenue de l'émission à la
   résolution : la capacité est une propriété de RECOUVREMENT.
2. **Le livre lisait `terminal_arm`**, qui vaut `None` dès que la chaîne
   ne télescope pas. Une cohorte dont le groupe null est vide mais dont le
   groupe sélectionné a résolu affichait « rien à rejouer » en portant des
   trades. Quel groupe la chaîne peut DÉCOMPOSER et quel groupe le livre
   peut REJOUER sont deux questions distinctes.
3. **`card_id` et les deux instants devenaient des axes de population**
   — un identifiant n'est pas une strate et un instant est continu.
   Laissés là, ils se lisaient comme des axes tant que le journal tenait
   sous `MAX_AXIS_CARDINALITY`, puis s'arrêtaient en silence.

**Ce que la deuxième exécution mesure (2026-08-13, 12 résolutions sur 3
jours, 5 cohortes).** Le débit sélectionné est de **0,50 setup/jour**
sur `intraday-2.2` et de **0,00** sur `2.4` et `2.5`. La lecture
pré-enregistrée de l'étape 4 (`select_min_read`) sort à **N=1** contre
un n minimum de 40, et sa frontière à N=1 contre 25 : pas de test de
tendance possible, faute de deux niveaux de score. La moisson du
journal ne remonte **aucune anomalie**, non parce que le journal est
sain mais parce qu'il est trop petit.

Conséquence directe pour le livre : **aucune politique ne refuse quoi
que ce soit**. À ce débit le livre n'est jamais plein, et un zéro dans
la colonne « R refusé » ne dit rien sur les plafonds — il dit que la
contrainte est en amont. Le readout l'écrit explicitement plutôt que
d'afficher un zéro qui se lit « le plafond est gratuit ».

**Le trou d'instrumentation, diagnostiqué.** Les 3 résolutions sur 12
qui sortaient en `arm: unknown` sont exactement les cohortes `swing-2.1`
et `swing-2.2`. Ce n'était pas un oubli d'estampille : le produit swing
émet **UNE carte sur UN chemin**, donc son groupe filtré ne contient que
des REFUS. L'intraday, lui, émet un **doublon RAW** de chaque setup — son
groupe `raw` est la population complète des détections et `selected` en est
un SOUS-ENSEMBLE, ce qui fait de l'étape un contraste emboîté.

Estampiller les cartes swing `raw`/`selected` aurait donc donné un
contraste DISJOINT portant le nom d'un contraste emboîté : R-01, un cran
plus haut. Les cartes swing portent maintenant leurs propres noms —
`product` et `filtered`, avec `arm_reason` sur les refus — aucun étape
n'est calculé à partir d'elles, et le readout écrit pourquoi plutôt que
d'afficher « aucune estampille », qui était faux.

**Ce que ça laisse ouvert (décision Vincent).** Pour que le swing ait
une chaîne décomposable comme l'intraday, il faudrait lui faire émettre
un doublon RAW de chaque carte — coût : un doublement du volume du
journal témoin, zéro capital, aucune publication. C'est une décision de
produit, pas une correction, donc elle attend son arbitrage.

## 9quater. LE DIAGNOSTIC QUE J'AI EU FAUX — et ce que le recensement dit

**Ce que j'ai affirmé.** Que l'étape 4 était bloquée par des axes **non
jugeables à l'instant du signal**, et que le chantier n°1 était de
capter funding/OI/CVD à la seconde du signal (~1 à 2 jours). Je l'ai
donné comme recommandation prioritaire.

**Sur quoi elle reposait : UN setup.** `select_min_read` disait « axes
non jugeables : moyenne 1,00/4 · pleinement jugés sur 0/1 ». Bâtir un
chantier de données sur une lecture à n=1 est exactement l'erreur que ce
projet paie en boucle, et je l'ai commise dans une recommandation.

**Ce que le recensement mesure** (2026-08-13, tous les groupes raw du
journal, `sel_axes` étant journalisé sur chaque carte) :

| axe | non jugeable | vu |
|---|---|---|
| volume | 2 | 5 (40 %) |
| funding, oi, perp_cvd, regime, spot_perp_div, spot_premium, structure, spot_confirm | **0** | 2 à 5 (**0 %**) |

Distribution des scores de sélection : **{4: 1, 5: 2, 6: 2}** — les cinq
cartes notées franchissent `SELECT_MIN = 4`. **L'étape 4 sélectionne
normalement.** Le flux est calculé causalement par bougie depuis le
départ (`_flow_fn`), et il fonctionne.

**Et le débit sélectionné est monté** : `intraday-2.6` sort à **1,00
setup/jour** contre 0,00 pour 2.4 et 2.5 et 0,50 pour 2.2. L'ouverture
et les instruments ont produit exactement ce qu'ils devaient produire ;
il n'y avait pas de blocage en aval à débloquer.

**Un « trou » supplémentaire que j'avais annoncé n'existait pas non
plus** : mon script de diagnostic imprimait « funding ABSENT » sur les huit instruments
parce qu'elle cherchait `scan_funding_{asset}.jsonl` — le cache
s'appelle `binance_funding_{asset}.jsonl`. Le recensement confirme
l'axe funding à 0 % non jugeable.

**La leçon, au-delà de ce cas.** Une lecture à n=1 ne devient pas plus
solide parce qu'elle sert à décider vite. Le recensement qui l'a
réfutée était **gratuit et disponible depuis le début** — `sel_axes` est
journalisé sur chaque carte raw. La règle à tenir : avant de
recommander un chantier justifié par une mesure, vérifier que la mesure
tient sur la population, pas sur un exemplaire.

## 10. Questions au round 2

1. La **chaîne séquentielle** est-elle la bonne forme — la somme exacte
   contre la dépendance à l'ordre est-elle le bon arbitrage, ou faut-il
   payer le coût de valeurs de Shapley pour des étapes indépendants
   de l'ordre ?
2. Le tableau **réalisé / virtuel / inexistant** est-il honnête, ou
   reste-t-il une étape qui se prétend mesuré sans l'être ?
3. Les critères à 4 / 8 / 12 semaines survivent-ils aux verrous du
   §6ter, ou le split temporel les rend-il inatteignables au N dont on
   dispose ?
4. Le seuil de débit (2 setups sélectionnés par jour) qui décide de
   l'ordre étape 1 / étape 5 est-il le bon critère, et le bon niveau ?
5. Reste-t-il quelque chose entre ce plan et 5/5 ? Nomme-le
   précisément, et dis ce qu'il vaut en points.

Termine par une **NOTE: x/5** et les trois améliorations qui gagnent le
plus de points.
