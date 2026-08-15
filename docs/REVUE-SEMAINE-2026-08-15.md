# Revue de la semaine — dossier de travail

**Pour qui** : une session Fable, le soir du 2026-08-15.
**Période couverte** : du **10 août** (bascule des modèles vers Sonnet)
au 15 août au soir. Six jours, ~90 pull requests mergées.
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
ligne déterministe. Un jumeau X du Decision Box est persisté, jamais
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
comptes, quota hebdomadaire, plancher de 2 setups/jour). Toutes venaient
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

**15 août — capital fictif à 1 % du courant** : 10 000 $ fictifs, 1R =
1 % du capital courant.

**15 août — protocole figé avant test** : la date d'inscription d'une
hypothèse est la coupure train/test, appliquée dans la fonction qui
évalue.

**15 août — le siège comex est consulté AVANT une proposition**, pas
après. Et les verdicts sont persistés : deux rounds CTO avaient échoué
sans que personne le remarque.

**15 août — vocabulaire standard** dans tous les échanges.

**15 août — la revue QA ne bascule plus de modèle.** Elle passait le
tuple partagé dont Fable est le second, et basculait dessus à chaque
réponse vide : une dizaine de fois dans la journée, à 3-5× le prix.

## 2. Ce qui a été construit

**Étapes du cycle.** Étape 1 (découverte) mise en production : moisson
quotidienne des anomalies du journal + source X. Étape 5 (exécution
simulée) câblée : cinq politiques de portefeuille rejouées en parallèle
sur le même flux. Étape 6 : décomposition du R en chaîne qui télescope.
**Étape 7 : toujours pas rebouclée.**

**Détecteurs.** Versions 2.3 à 2.8 en cinq jours — sélecteur gamma,
volume et spot-dans-le-niveau, actifs du monde réel (or, argent, brent,
SP500), trois nouvelles familles issues de l'étape 1.

**Collecte.** Daemon de flux taker Hyperliquid, archive du positioning,
contrat de durabilité sur les buckets, backfill de 273 buckets.

**Intégrité de la recherche.** Registre des findings, invariant de
stratification, Golden Deck de calibration, dénominateur des
comparaisons multiples, carte de couverture.

**Instruments de mesure.** R cumulé poolé, courbe de capital fictif,
journal des setups rejetés faute de donnée, registre des hypothèses,
KPI qualité de la revue.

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
| courbe de capital fictif | dashboard |
| journal des setups rejetés | `health_check` |
| registre des hypothèses | `run-daily`, quotidien |
| verdicts des sièges | fichier à côté de la question |
| KPI qualité de la revue | rapport hebdo |
| carte de couverture | — |
| registre des findings de recherche | — |
| **décomposition du R par étape** | `cron.log`, **et rien ne la consomme** |

**Question** : combien de ces instruments déclenchent réellement une
action ?

## 5. Les incidents de la semaine

- **Deux jours de produit mort** (12→14 août) : la porte de provenance
  rejetait une date parce qu'elle n'était pas un nombre. Aucune alarme.
- **Le collecteur tournait et perdait tout** — WAL non vidé.
- **Le daemon de flux** : OOM, disque plein, redémarrages silencieux.
- **Cinq instruments RWA sur six non archivés** : le dex préfixait déjà
  ses noms et on préfixait par-dessus.
- **La revue QA a trouvé un défaut dans sa propre livraison** : elle
  posait les fichiers de la branche sur l'arbre de production.
- **Le canal de sonde ne synchronise pas l'arbre** : une sonde pouvait
  juger du code vieux de plusieurs heures en rendant un résultat
  d'apparence normale.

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

## 7. Ce qui reste ouvert

- L'étape 7 ne reboucle pas.
- Le lot du 15 août n'est pas mergé.
- Le premier verdict sur la sélection est à ~5 jours au débit mesuré.
- La cause de la perte de couverture des buckets n'est pas entièrement
  épinglée (le contrat de durabilité en explique une partie).
- Sept décisions produit prises le 15 août, chacune séparément : aucune
  vérification qu'elles sont mutuellement compatibles.

## 8. Ce que ce document ne contient pas

Le code, les diffs, les logs de la revue. Ils sont dans le dépôt et dans
les journaux GitHub. Les redonner ici ferait relire à Fable ce que la
revue QA a déjà lu.
