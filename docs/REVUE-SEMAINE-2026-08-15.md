# Revue de la semaine — dossier de travail

**Pour qui** : une session Fable, le soir du 2026-08-15.
**Période couverte** : du **10 août** (bascule des modèles vers Sonnet)
au 15 août au soir. Six jours, ~90 pull requests mergées,
112 commits substantiels relus un par un.
**Pourquoi ce document** : que la session démarre sur des faits au lieu
de reconstruire le contexte depuis l'historique git.

**Ce qu'il ne faut PAS refaire** : une revue de code. La revue QA a lu
chaque diff depuis le 13 août, bloqué une trentaine de fois, et tous ses
findings sont fermés. C'est la vérification la moins chère et elle est
déjà achetée.

---

## 1. Les décisions produit, dans l'ordre

**10 août — bascule des modèles.** La génération du brief passe sur
Sonnet 5 (un cinquième du coût). Les panels quotidiens passent
Sonnet-first. Fable reste pour le jugement de frontière. Directive
permanente : optimiser le choix de modèle partout, y compris dans les
sessions de build.

**10 août — brief compressé, format X livré.** Suppression de la
répétition ×4 relevée par Grok. Chaque branche du plan tient en une
ligne déterministe. Un doublon X du Decision Box est persisté, jamais
publié.

**11 août — une mort est révisable si l'instrument est démontré
défectueux** (protocole P3). Distinction : *reparamétrer* jusqu'au vert
reste interdit ; *re-mesurer* avec un instrument corrigé devient
obligatoire. Garde-fou : il faut un défaut **démontré**, une ligne de
code citée, jamais un doute invoqué.

**11 août — deux morts de familles annulées** (T1 sweep-reclaim, T2
absorption) après correction de l'instrument. La famille T1 était morte
d'une erreur d'agrégation, pas du marché.

**12 août — le produit est un cycle quotidien de sept étapes, north
star = R cumulé.** Découverte → catégorisation → plans → sélection →
exécution simulée → analyse → optimisation. Diagnostic assumé : trois
jours étaient partis dans les étapes 6 et 7, qui ne produisent aucun R.

**12 août — trois règles restrictives supprimées** (barre à deux
comptes, quota hebdomadaire, seuil minimum de 2 setups/jour). Toutes venaient
de suggestions de panel adoptées parce qu'elles *ressemblaient* à de la
rigueur. Clause permanente : toute règle qui refuse quelque chose est
l'arbitrage de Vincent.

**13 août — rien ne merge sans la revue QA.** Créée après sept défauts
trouvés en production le même jour. Six questions dérivées des incidents
réels, pas d'une checklist qualité. Elle échoue fermé.

**13 août — toute décision d'architecture passe par le siège CTO.**
Ajouté après qu'un comité sans ingénieur ait arbitré une décision
d'ingénierie ; le siège a trouvé deux morts silencieuses le jour même
(OOM sur une machine de 961 Mo, disque rempli par un WAL non borné).

**13 août — le périmètre des instruments est l'arbitrage de Vincent.**
Il a rejeté la liste choisie par l'agent (pas d'AVAX, HYPE à la place,
ajout de ZEC). Erreur assumée : l'agent avait habillé un choix de goût
en règle objective.

**15 août — produit lecteur en shadow.** Il tourne, il ne publie plus.
Sur recommandation unanime des quatre voix du comex, qui ont noté l'état
du produit 2/5 · 2/5 · 2/5.

**15 août — plafond de portefeuille `cap5`** : au plus cinq positions
simultanées, une position fermée rend sa place.

**15 août — compte en paper trading à 1 % du courant** : 10 000 $ fictifs, 1R =
1 % du capital courant.

**15 août — protocole figé avant test** : la date d'inscription d'une
hypothèse est la coupure train/test, appliquée dans la fonction qui
évalue.

**15 août — le siège comex est consulté AVANT une proposition**, pas
après. Et les verdicts sont persistés : deux rounds CTO avaient échoué
sans que personne le remarque.

**15 août — vocabulaire standard** dans tous les échanges.

**13 août — pas de plafond quotidien d'émission.** Refusé après
arbitrage : un plafond aurait bridé l'étape qui produit le R.

**13 août — les conseils de coût de Grok, triés** : un levier retenu,
trois refus. Les trois refusés réduisaient la dépense en **voyant
moins** — la régularité déjà notée le 12 août.

**13 août — le prompt réécrit par Grok est adopté**, et ce qu'il ajoute
est capturé plutôt que supposé.

**15 août — la revue QA ne bascule plus de modèle.** Elle passait le
tuple partagé dont Fable est le second, et basculait dessus à chaque
réponse vide : une dizaine de fois dans la journée, à 3-5× le prix.

## 2. Les cinq chantiers de la semaine

Relecture des 112 commits substantiels. Le travail se répartit en cinq
chantiers parallèles, pas en une ligne de progression.

### A. Intégrité de la recherche (11 → 12 août)

Déclenché par une découverte : la famille T1 sweep-reclaim était morte
d'un défaut d'agrégation, pas du marché. Le veto poolait une population
que le détecteur séparait.

- **Deux morts annulées** (T1, T2) sur l'instrument corrigé.
- **Protocole P3** : re-mesurer est obligatoire quand un défaut est
  *démontré* ; reparamétrer jusqu'au vert reste interdit.
- **La ligne de veto est dérivée, plus choisie** ; les cellules trop
  fines cessent de compter comme des pertes.
- **R-03 enregistré** : le veto ne mesure que le groupe test et ne peut
  pas faire autrement.
- **Dénominateur des comparaisons multiples** ajouté, puis audit de V1
  à V5 : rien à rouvrir.
- **Plan d'intégrité écrit par quatre IA**, synthétisé, noté 2/5 à
  l'unanimité, révisé — dont une contradiction interne trouvée après
  coup (le chantier D détruisait son propre garde-fou).
- **Chantiers A, A′, B, C, D** : invariant de stratification + Golden
  Deck ; le seuil de sélection devient une courbe mesurée ; une vraie
  primitive de profil de volume, calibrée ; registre partagé, carte de
  couverture, archive.
- **Re-mesure P3 de V1 à V5** : la correction rend V1 *pire*, aucune
  famille ne revient. Résultat négatif, publié tel quel.

### B. Le moteur d'idées (12 août)

Cinq versions en une journée, chacune re-notée par le comex.

- v2 : ferme la fuite de chemins bifurquants trouvée par le panel.
- v3 : la barre à 12 semaines devient une formule, plus une phrase.
- v4 : deux barres, parce qu'il y a deux décisions.
- v5 : un seuil minimum sur les deux barres, et un chiffre pour arbitrer le
  désaccord de goût.
- **La barre d'accord passe de la capture à la promotion.**
- **Trois règles restrictives supprimées** : barre à deux comptes,
  quota hebdomadaire, seuil minimum de 2 setups/jour.

### C. La source X (12 août)

- **Elle n'était jamais branchée sur X.** Le code appelait un endpoint
  qui ne cherchait rien.
- Cinq rounds de script de diagnostic pour établir la forme réelle de l'API
  (`x_search` sur l'API Responses ; `sources` est un frère de `type`,
  pas une clé imbriquée).
- **« Une source cassée n'est pas une journée calme »** : le système
  rendait le même silence dans les deux cas.
- Première production : quatre mécanismes.
- **« Le modèle rapporte, notre code juge »** et **« une attribution
  que le modèle ne peut pas falsifier »** — le modèle ne s'auto-évalue
  plus.
- **« Cesser de régler une source variable sur des appels uniques »**.

### D. L'étude des top-traders Hyperliquid (11 août)

- Pagination sur l'historique complet, reprise sur erreur 429, rythme
  imposé entre comptes.
- **Étiquetage de cohorte à la date** — sinon l'étude regarde les
  gagnants d'aujourd'hui dans le passé.
- Deux lectures enregistrées.
- **Le canal de script de diagnostic ne synchronise pas l'arbre** : découvert ici,
  l'étude tournait sur du code d'il y a plusieurs heures.

### E. Le cycle quotidien et la collecte (12 → 15 août)

- **Le produit est défini comme un cycle de sept étapes**, north star =
  R cumulé.
- **Étape 1 en production** : moisson des anomalies du journal, puis la
  source X. Effet asserté sur l'artefact, pas sur l'invocation.
- **Étape 5 câblée** : cinq politiques de portefeuille en parallèle.
- **Étape 6** : décomposition du R en chaîne qui télescope. *« Faire
  tourner l'instrument a trouvé deux défauts dans l'instrument. »*
- **Détecteurs 2.3 → 2.8** : couche de sélection reconstruite sur le
  verdict du panel ; volume et spot-dans-le-niveau ; ouverture de
  l'ouverture et sept instruments ; actifs du monde réel avec la classe
  d'instrument comme découpage ; trois familles issues de l'étape 1.
- **swing-2.3** : le profil de volume du brief devient une vraie
  distribution.
- **Collecte du flux taker Hyperliquid**, gatée sur la couverture
  mesurée, puis le contrat de durabilité et le backfill de 273 buckets.
- **Chaque appel est chiffré**, et ceux qu'on ne sait pas chiffrer sont
  nommés.
- **Smoke quotidien étendu au laboratoire**, plus seulement au brief.

## 3. Les chiffres à réconcilier entre eux

Le défaut le plus cher de la semaine a été trouvé parce que deux comptes
voisins ne collaient pas — après avoir survécu à 1 390 tests verts.

| grandeur | valeur | source |
|---|---|---|
| R cumulé, produit lecteur | **−14,18R** sur 30 résolutions | `cards.jsonl` |
| R par trade, produit | −0,473R | idem |
| R par trade, contrôle mécanique 2R | −0,166R (n=16) | `shadow_cards.jsonl` |
| sur BTC seul | produit −0,516 · contrôle −0,123 | idem |
| groupe test (raw), labo | +8,30R sur 17 | `filtered_cards.jsonl` |
| groupe contrôle (null), labo | −9,26R sur 27 | idem |
| setup cards notées | 14 | idem |
| taux de passage du score | **79 %** (11 sur 14) | idem |
| débit | 4,67 résolutions/jour sur 3 jours | idem |
| doublons `selected` émis | **2** | idem |
| couverture médiane des buckets de flux | 0,601 avant backfill | `hlflow_5m_*` |

**Anomalie déjà résolue** : 11 setups passent le score, 2 doublons
existent. Cause : la règle de production a trois conditions et le calcul
n'en appliquait qu'une.

**Erreur déjà reconnue** : un taux de passage de 4 % annoncé à Vincent
et aux quatre sièges du comex, qui ont raisonné dessus. Le vrai chiffre
est 79 %. Le 4 % mélangeait le groupe contrôle dans le dénominateur.

**Question** : parmi ces chiffres, deux autres ne se réconcilient-ils
pas ?

## 4. Ce qui a été construit et par qui c'est lu

| construit | lu par |
|---|---|
| R cumulé poolé | dashboard + rapport hebdo |
| courbe du compte paper trading | dashboard |
| journal des setups rejetés | `health_check` |
| registre des hypothèses | `run-daily`, quotidien |
| verdicts des sièges | fichier à côté de la question |
| KPI qualité de la revue | rapport hebdo |
| carte de couverture | — |
| registre des findings de recherche | — |
| **décomposition du R par étape** | l'étape 7, le dimanche |
| rapport de l'étape 7 | `briefs/{date}-stage7.md`, relu par `health_check` |

**Question** : combien de ces instruments déclenchent réellement une
action ?

## 5. Les incidents de production

- **Deux jours de produit mort** (12→14 août) : la porte de provenance
  rejetait une date parce qu'elle n'était pas un nombre. Aucune alarme.
- **Le sélecteur gamma a livré mort trois jours ouvrés sur cinq** sans
  que rien ne le signale.
- **Le collecteur tournait et perdait tout** — WAL jamais vidé.
- **Le daemon de flux** : OOM sur une machine de 961 Mo, disque rempli
  par un WAL non borné, redémarrages silencieux.
- **Cinq instruments RWA sur six non archivés** : le dex préfixait déjà
  ses noms et on préfixait par-dessus.
- **La source X n'était jamais branchée sur X.**
- **Un plafond de 15 minutes amputait les runs complets du pipeline.**
- **La revue QA a trouvé trois défauts dans sa propre livraison** :
  elle posait les fichiers de la branche sur l'arbre de production.
- **La revue QA avait une porte dérobée** : un message de commit
  pouvait simuler un diff vide et obtenir un feu vert sans qu'aucun
  modèle n'ait lu une ligne.
- **La revue jugeait la tête de branche, pas le commit soumis.**
- **Le canal de script de diagnostic ne synchronise pas l'arbre** : un script de diagnostic pouvait
  juger du code vieux de plusieurs heures en rendant un résultat
  d'apparence normale.
- **Deux runners portaient encore le bug que le troisième venait de
  corriger.**

## 6. Les erreurs de l'agent, classées

**Inattention** : `[fresh]` dans un message de commit déclenchant une
génération payante ; un chemin relatif cassant 15 tests ; un test
dépendant du jour de la semaine ; un script d'édition en échec poussé
quand même ; une page contredisant la règle de vocabulaire du même
commit.

**Affirmation avant vérification** : trois faits annoncés à Vincent et
faux, vérifiables en une commande. Plus le taux de passage à 4 %.

**Défauts trouvés par la revue, pas par l'agent** : deux
implémentations du même calcul dans un diff dont les commentaires
dénoncent ce défaut ; un test tautologique ; un test utilisant des
doublures en prétendant l'inverse ; un `return 2` arrêtant tout le
pipeline en contredisant son propre message de commit ; **deux fois**
une assertion sur du texte source au lieu d'un effet.

**Questions** : ces classes ont-elles une cause commune plus profonde
que « lots trop gros » et « affirmer avant vérifier » ? Quel garde-fou,
qui tourne **sans l'agent**, les attraperait ?

## 7. L'étape 7, construite le 15 août au soir

La dernière pièce du cycle. La décomposition du R tournait chaque matin
et **rien ne la consommait** : le système mesurait sans apprendre.

`analysis/optimise.py`, lancé le dimanche :

1. **Lit les sept étapes du cycle** et rend, pour chacune, une mesure et
   un axe d'amélioration. Une étape sans métrique est nommée comme
   telle — inventer un chiffre pour remplir la ligne serait le défaut
   que ce projet paie en boucle.
2. **Propose au plus UN changement par semaine**, motivé par un terme
   lisible de la décomposition, ou aucun.

**Sa première exécution rend deux faits que personne n'avait mesurés :**

- **Six étapes sur sept n'ont aucune métrique.** Découverte,
  catégorisation, plans de trades, sélection, exécution, analyse. Seule
  l'étape 7 se mesure elle-même.
- **Quatorze bumps de ruleset en sept jours.** Deux changements la même
  semaine rendent déjà l'attribution impossible ; quatorze rendent le
  compteur de R vide de sens.

**Question pour la session** : la première conclusion (« six étapes sur
sept ne se mesurent pas ») est-elle exacte, ou l'instrument regarde-t-il
au mauvais endroit — comme il l'a déjà fait aujourd'hui avec la règle de
sélection ?

## 8. Le vocabulaire — une erreur d'agent, et un finding qui survit

Vincent, le 15 août au matin : *« Tu utilises beaucoup de termes que je
ne connais pas. »* Le soir, après que j'aie réutilisé `sonde` quinze
fois dans la journée qui avait vu la règle s'écrire : *« Pourquoi tu
n'utilises pas les termes standards comme on a convenu ? C'est fatiguant
de lire du charabia. »*

**Ce que j'ai fait de travers.** J'ai transformé une remarque sur ma
façon d'écrire en une feature : un module portant la liste des mots
bannis et un test qui faisait échouer le build. Vincent a corrigé
immédiatement — *« Il ne faut absolument pas qu'un mot banni casse un
build. Nous n'avons pas du tout validé cette feature. Je parlais de tes
explications dans nos conversations. »* Les deux fichiers ont été
supprimés le soir même.

La classe d'erreur : une règle de style transformée en produit, livrée
sans l'arbitrage que toute forme nouvelle exige — la clause écrite le
matin même. Le projet avait déjà tranché dans le même sens le 10 août,
sur la whitelist du lexique : *« au pire on le flag mais pas une
erreur »*. **Un mot ne casse pas un build.**

**Ce qui a été gardé** : les ~150 remplacements dans neuf documents.
Rien ne les impose.

**Le finding, qui survit à la feature qui l'a trouvé.** En remplaçant
les mots un par un, `plancher` s'est révélé recouvrir **trois notions
différentes** :

| ce que disait `plancher` | le terme standard |
|---|---|
| le R de référence du groupe null, base de la décomposition | **référence** |
| la taille d'échantillon minimum (`LINK_MIN_N`) | **n minimum** |
| la barre de 0R sur l'espérance, côté survie | **seuil minimum** |

Un mot maison avait fusionné trois choses qu'un lecteur doit distinguer,
dans les documents qui portent le protocole. Le dialecte ne coûtait pas
seulement une traduction : **il détruisait une distinction, en
silence.**

**Question pour la session** : y a-t-il d'autres endroits où un mot
maison cache une distinction que personne ne voit plus ? Et, sur la
méthode : qu'est-ce qui, dans ma façon de travailler, transforme une
remarque conversationnelle en code livré ?

## 9. Ce qui reste ouvert

- L'étape 7 tourne le dimanche depuis le 15 août et écrit son rapport, mais
  aucune de ses propositions n'a encore été suivie d'un bump : la boucle est
  câblée, elle n'a pas encore fermé un tour complet.
- Le lot du 15 août est mergé en partie : l'étape 7 et les deux
  garde-fous sont en production ; le nettoyage de vocabulaire ne
  l'est pas encore.
- Le premier verdict sur la sélection est à ~5 jours au débit mesuré.
- La cause de la perte de couverture des buckets n'est pas entièrement
  épinglée (le contrat de durabilité en explique une partie).
- Sept décisions produit prises le 15 août, chacune séparément : aucune
  vérification qu'elles sont mutuellement compatibles.

## 10. Ce que ce document ne contient pas

Le code, les diffs, les logs de la revue. Ils sont dans le dépôt et dans
les journaux GitHub. Les redonner ici ferait relire à Fable ce que la
revue QA a déjà lu.
