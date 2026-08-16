# Question au comex — cadence hebdomadaire du verdict et calibration de la sélection (phase 3)

**Statut** : question posée le 2026-08-16, verdicts à persister dans
`docs/consult/2026-08-16-weekly-cadence-phase3-answers.md`.
**Sièges principalement sollicités** : Risk (intégrité de la mesure,
arrêt optionnel, dérive adaptative), CTO (ce qui casse en silence dans
la machinerie hebdomadaire). Les autres sièges lisent avec leur mandat.
**Ce qui est DÉJÀ arbitré par Vincent, et n'est pas la question** :
*« 4 semaines c'est trop. Notre asset le plus précieux est le temps.
Il faut qu'on soit plus agile. À la semaine »*, puis *« ok avec ta
proposition de calibrer maintenant et recalibrer chaque semaine.
L'approche itérative en cycle court est la bonne approche de manière
générale au stade du projet »*. La direction est décidée ; la question
est le DESIGN qui la rend honnête.

## Les faits, mesurés

1. **L'état du laboratoire** : ~44 résolutions (17 groupe test, 27
   groupe contrôle sur la première fenêtre de 3 jours), ~14 cartes
   notées, 13 instruments depuis intraday-2.6/2.7. Le débit croît avec
   l'ouverture des instruments.
2. **Les seuils pré-enregistrés existants** : un maillon de la chaîne
   du R est une lecture à partir de **8 résolutions par côté**
   (`LINK_MIN_N`, analysis/r_attribution.py) ; le verdict du seuil de
   sélection exige **25 setups frontier** et **40 poolés**
   (`select_min_read.py`, protocole figé avant collecte).
3. **Les critères calendaires actuels** (INTRADAY-CYCLE.md §7,
   pré-écrits) : 4 semaines → un terme dominant identifié ; 8 semaines
   → un levier actionné a amélioré le R de son groupe contrefactuel ;
   12 semaines → le produit bat le même flux sans sélection ni
   portefeuille.
4. **Les verrous déjà adoptés au round 1 du cycle** (§6ter, objection
   4/4) : split temporel, catalogue fermé de politiques, multiplicité
   facturée au dénominateur partagé (`analysis/denominator.py`).
5. **La règle de sélection actuelle a été choisie, jamais mesurée** :
   6 axes, part de 4/6 sur les axes jugés, veto de structure, plancher
   d'axes évaluables. Sur la première fenêtre : 79 % des cartes notées
   passaient le score seul, ~14 % la règle complète.
6. **L'étape 7 tourne le dimanche** (analysis/optimise.py) : au plus UN
   bump de version par semaine, motivé par un terme lisible de la
   décomposition. Le journal ne redémarre jamais ; chaque carte porte
   sa version de ruleset (itération versionnée, 2026-08-09).
7. **P3 en vigueur** : reparamétrer jusqu'au vert est interdit ;
   re-mesurer sur défaut démontré est obligatoire.

## Le design proposé (à valider, pas à re-décider)

### A. Le compteur de verdict passe du calendrier au N

- **Lecture chaque dimanche** sur le journal cumulé (l'étape 7
  existante). Un terme de la chaîne devient **actionnable la semaine où
  il croise son n minimum** (8 par côté) — que ce soit au jour 6 ou au
  jour 23. Le calendrier 4/8/12 semaines est remplacé par des critères
  événementiels :
  - premier terme dominant : à la première lecture où un terme est
    lisible ET dominant ;
  - levier jugé : à la première lecture lisible SUIVANTE de son groupe
    contrefactuel (plus « +4 semaines ») ;
  - produit vs flux nu : inchangé sur le critère (N poolé ≥ 40), sans
    date.
- **Règle de persistance contre l'arrêt optionnel** : un bump de la
  règle VIVE exige que le signe du terme qui le motive tienne **deux
  lectures dominicales lisibles consécutives**. Les câblages de groupes
  témoins restent libres (zéro capital ; un faux positif y coûte une
  semaine de build, pas d'argent — et l'erreur chère du projet est le
  faux négatif, doctrine du 2026-08-11).
- Chaque lecture dominicale est **comptée au dénominateur partagé**
  (§6ter) — les regards multiples se paient, ils ne se cachent pas.

### B. Phase 3 — calibration exploratoire immédiate, recalibrée chaque semaine

- **Maintenant** : sur le set cumulé (coupure datée), mesurer AXE PAR
  AXE ce qui ordonne les résultats en R/trade net — pas le score
  agrégé. Statut : EXPLORATOIRE, étiqueté comme tel, aucune décision
  n'en sort directement.
- **Chaque dimanche** : recalibration sur le set cumulé étendu. La
  courbe axe-par-axe est un instrument qui se lit, pas une règle qui
  s'applique.
- **À la promotion seulement** : la règle candidate qui sort de la
  calibration est inscrite au registre (`PREREGISTRATIONS.jsonl`, la
  date d'inscription est la coupure train/test) et ne se juge que sur
  les cartes futures. Le NIVEAU de tout seuil qui refuse (SELECT_MIN
  candidat, nombre de lectures de persistance) est l'arbitrage de
  Vincent au moment où il existe.

## Les questions aux sièges

1. **Risk — l'arrêt optionnel** : la règle « deux lectures lisibles
   consécutives » suffit-elle à contrôler les regards hebdomadaires sur
   des données qui s'accumulent, ou faut-il davantage (fonction de
   dépense d'alpha, bornes séquentielles, autre) ? Et où passe la
   ligne entre « recalibrer chaque semaine » (autorisé, exploratoire)
   et « reparamétrer jusqu'au vert » (interdit, P3) — quel invariant
   VÉRIFIABLE sépare les deux ?
2. **Risk — la calibration sur n mince** : ~15 cartes notées pour 6
   axes. Quelle méthode est défendable à ce N (contrôles de signe par
   axe ? uplift par axe avec IC ? jamais de poids ajustés ?), et
   comment la multiplicité 6-axes se facture-t-elle au dénominateur ?
3. **CTO — ce qui casse en silence** : dans la machinerie hebdomadaire
   (recalibration + persistance + N-gate), quels sont les modes de
   défaillance muets — une calibration qui lit le côté test sans le
   dire, un compteur de persistance que personne ne journalise, un
   plancher qui ne se déclenche jamais et que rien ne signale ?
4. **Tous les sièges — ce qu'on n'a pas vu** : le format de cette
   question vous invite explicitement à répondre à côté si le problème
   racine est ailleurs.

## Le coût des deux côtés (brief permanent du CPO)

Attendre 4 semaines coûte : 4 semaines de shadow sans mesure de
sélection propre, l'attention de Vincent, et un laboratoire qui tourne
sans apprendre. Lire chaque semaine coûte : un risque de faux positif
contrôlable (persistance + N-gate + dénominateur), à capital zéro. Une
recommandation d'attendre doit chiffrer ce que l'attente coûte, pas
seulement ce qu'elle protège.

## Verdicts

Rendus le 2026-08-16T07:47Z (probe run 31934765080, 4/4 voix) — détail
et synthèse : `2026-08-16-weekly-cadence-phase3-answers.md`.

- [x] Claude — 3/5 ; lançable après l'invariant P3 vérifiable ; trois
      assertions automatiques dans l'étape 7.
- [x] Grok — 2/5 ; journal immuable des lectures, seuil chiffré sous
      lequel la calibration ne propose rien, planchers visibles.
- [x] Gemini — 3/5 ; persistance 3 lectures OU N≥16, étanchéité
      train/test scellée par hash.
- [x] ChatGPT — 4/5 ; invariant P3 formel, un candidat actif à la
      fois, artefact hebdo traçant N/signe/persistance/décision.
