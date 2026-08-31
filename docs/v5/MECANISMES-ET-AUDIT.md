# Mécanismes × audit · mémo v3 · DRAFT — 1 tour de revue max, puis décision

2026-08-31. Le livrable couplé demandé par la revue v2 : présélection de
mécanismes économiques ET audit minimal des sources qui les discriminent,
aboutissant à UNE recommandation priorisée + un repli. Pas un protocole.
**Garde anti-boucle-méta : ce mémo subit au plus UN tour de revue, puis la
décision revient à Vincent** — critère de passage au protocole : mécanisme
économique + faisabilité nette de coûts.

## 0. La contrainte de confirmation, posée d'abord (objection 2, VALID, vérifiée)

**Vérifié dans le repo** : le projet legacy a exploité des fenêtres Binance
anciennes (`analysis/backtest_structure.py --fetch --years 3`, lignée V1→V5
— des runs 2026 remontent à ~2023). Donc :

| Niveau | Ce que c'est | Fenêtres |
|---|---|---|
| **Exploration** (tracée, registre des essais) | développer des candidats, comprendre des mécanismes ; ne confirme jamais | historique Tardis/S3/Binance, fenêtres brûlées incluses |
| **Évaluation externe RÉSERVÉE** | fenêtre externe affectée AVANT toute lecture, propreté établie sur l'historique COMPLET du projet (legacy inclus) — et même alors : ne démontre ni transférabilité ni coûts HL | à établir cas par cas, jamais par la seule date |
| **Évaluation HL** | la seule qui compte pour le GO | **forward gelé** (+ Holdout-2, scellé, un seul tir) |

Conséquence structurante : **pour tout mécanisme HL, la confirmation est le
forward.** L'historique achète du développement de candidats, pas des GO.

## 1. La shortlist de mécanismes (3, documentés)

### M1 · Pression de positionnement perps (OI × funding × prix) — **RECOMMANDÉ**

- **Pression économique** : le levier encombré se dénoue de force ; l'OI qui
  gonfle contre le prix + funding extrême = carburant de squeeze/purge. Le
  mécanisme est documenté (le funding est le prix de l'encombrement — déjà
  l'ossature de H4/V5.2) et natif au produit perp.
- **Horizon exploitable estimé** : heures → jours ⇒ **latence de production
  requise : minutes, pas millisecondes** ; recherche possible en barres
  1-15 min reconstruites.
- **Observables minimaux** : OI, funding, mark−index, prix — présents dans
  un seul flux **sur l'échantillon vérifié (BTC, un jour)** ; couverture
  par instrument et continuité : en cours d'audit. Nos snapshots forward
  horaires portent déjà ces champs ; densification à la minute = coût
  d'implémentation faible, charge et fiabilité à mesurer, pas « nulles ».
- **Compat exécution HL** : même venue, taker, tailles P0 petites — la
  faisabilité NETTE de coûts reste à établir au protocole.
- **Motifs d'échec principaux** : l'OI agrégé n'observe NI le sens des
  positions NI les dealers ; signal régime-dépendant ; crowdé ; et l'
  historique HL disponible chevauche nos fenêtres brûlées → exploration
  seulement, confirmation forward.
- **Coût données** : S3 `asset_ctxs` (AWS requester-pays, transfert
  vraisemblablement faible — à chiffrer) et/ou Tardis (devis). Exploration
  gratuite partielle : 19 « 1ers du mois ».

### M2 · Options Deribit — **SECOND PROGRAMME (deux rôles distincts)**

- **Pression** : le positionnement optionnel module la convexité du marché
  (hypothèse empirique, jamais mécanique acquise — réserve V5 §7b
  maintenue). **Deux rôles logiquement distincts** (la revue a raison : un
  conditionneur de M1 ne remplace pas M1) : *(i)* complément-conditionneur
  si M1 vit ; *(ii)* si M1 meurt, M2-autonome = signal directionnel de
  régime dérivé de la chaîne (IV/skew) — une hypothèse plus faible et
  différente, qui aurait son propre protocole.
- **Horizon** : jours → semaines ⇒ latence minutes/heures.
- **Observables** : chaîne (OI par strike, IV, skew) — `options_chain`
  Tardis depuis 2019 ; champs exacts à auditer sur l'échantillon gratuit
  (sonde en cours, voir §2).
- **Compat HL** : indirecte (signal BTC/ETH → ordres HL) ; transferabilité
  aux alts faible ; **les expositions dealers ne sont pas observées** —
  toute mesure « GEX » est une estimation sous hypothèse.
- **Échec** : proxy grossier, événements concentrés (expiries), BTC/ETH
  seulement.
- **Avantage propre, borné après revue** : une fenêtre d'évaluation externe
  réservée est peut-être constructible sur **2019 → ~2023-05 au plus** (le
  legacy a évalué des issues BTC jusqu'à ~2023 via `--years 3` ; les
  résultats de marché de 2023-2024 sont donc connus du projet, et une
  colonne options nouvelle ne les réinitialise pas). La propreté exacte de
  la borne se ferait par **audit de l'historique legacy AVANT affectation,
  affectation avant toute lecture** — c'est une possibilité à établir, pas
  un acquis.
- **Coût** : échantillons gratuits, puis devis.

### M3 · Microstructure L2 (asymétrie de profondeur/flux) — **DIFFÉRÉ**

- Pression réelle (pression d'exécution visible au carnet), mais : horizon
  minutes ⇒ latence de production événementielle (WS) ; volumes de données
  et coût de traitement les plus lourds ; **concurrence maximale** (le
  terrain des MM — la leçon de la cartographie V5, note 14/45, tient) ;
  coût Tardis le plus élevé. À réexaminer seulement si M1/M2 échouent pour
  des raisons que la microstructure résoudrait.

## 1-bis. Fondements économiques des trois mécanismes (complément demandé par Vincent, 2026-08-31)

Synthèse des fondements DÉJÀ disponibles — littérature externe et faits
propres du projet — sans nouvel audit. Trois statuts, jamais mélangés :
**[DOC]** connaissance documentée (littérature académique/praticienne robuste,
répliquée) · **[HYP]** hypothèse plausible (mécanisme cohérent, preuve
partielle ou transposée) · **[INC]** inconnue. Les performances de traders et
les arguments commerciaux de plateformes ne sont comptés nulle part.

### M1 · Pression de positionnement (OI × funding × prix)

- **Origine du rendement attendu — qui paie ?** Le perp a une clientèle à
  levier contraint. Quand le levier s'encombre d'un côté (OI qui gonfle +
  funding unilatéral), le débouclage forcé (liquidations, appels de marge)
  produit un flux d'ordres **insensible au prix**. Se placer face à ce flux
  capture un transfert du trader contraint vers le porteur de risque
  directionnel — un transfert mécanique identifiable, pas un artefact
  statistique. **[DOC]** pour l'existence du canal : microstructure des
  perpétuels documentée depuis 2016 (le funding EST le prix de
  l'encombrement) ; cascades de liquidation documentées par la littérature
  académique et les analyses institutionnelles (épisodes 2020-2021 étudiés :
  purge d'OI et déplacement de prix concomitants) ; effet carry/funding sur
  les rendements crypto documenté par plusieurs études (funding élevé →
  rendements perp subséquents négatifs).
- **Preuves externes** : [DOC] classe carry-crypto et cascades ci-dessus.
  [HYP] la magnitude et la persistance POST-2022 (marché plus
  institutionnalisé), et la transposition à Hyperliquid spécifiquement.
- **Faits propres du projet (des faits de substrat, pas des validations)** :
  Exp1/Exp2 ont montré que les signaux prix seuls n'ont rien porté sur ce
  substrat même à friction nulle — cohérent avec « l'information résiduelle
  vit dans le positionnement », mais c'est une inférence [HYP], pas une
  preuve de M1.
- **Limites connues** : [DOC] l'OI agrégé n'observe ni le sens des positions
  ni les acteurs ; [DOC] signal épisodique et régime-dépendant ; [HYP] décrue
  par encombrement (le funding est l'observable le plus regardé du crypto) ;
  [INC] le slippage réalisé pendant les épisodes mêmes que le mécanisme
  cible ; [INC] couverture/continuité des données HL (matrice en cours).
- **Accessibilité** : horizon heures-jours ⇒ latence minutes — **le
  transfert documenté se produit à un horizon que nos moyens capturent**.
  Observables bon marché, même venue.

### M2 · Options Deribit (conditionneur ; autonome en second rôle)

- **Origine** : deux canaux. *(i)* Information : la chaîne (IV, skew, OI par
  strike) agrège une demande informée/de couverture — **[DOC] en actions**
  (le skew implicite prédit les rendements — littérature établie, p.ex.
  An-Ang-Bali-Cakici) ; **[HYP] en crypto** (littérature mince, Deribit
  concentre le flux BTC/ETH). *(ii)* Mécanique : les flux de couverture des
  dealers modulent la convexité — [DOC] en indices actions (études de
  gamma-imbalance), **[HYP] en crypto** où la part des dealers est plus
  faible (réserve V5.2 §7b, maintenue).
- **Limites connues** : [DOC] l'exposition dealers n'est PAS observable —
  toute mesure « GEX » est une estimation sous hypothèses ; [DOC] effets
  concentrés aux expiries ; [DOC] BTC/ETH seulement → transfert aux alts
  faible ; [INC] pouvoir prédictif crypto net de coûts.
- **Accessibilité** : données 2019+ existantes, effort modéré — mais le
  livrable naturel est un CONDITIONNEUR (dépendance actée au DOSSIER-002) ;
  la forme autonome est l'hypothèse la plus faible des trois.

### M3 · Microstructure L2

- **Origine** : le déséquilibre de flux d'ordres prédit les rendements à
  court horizon — **le fait de microstructure le mieux documenté qui existe**
  [DOC] (classe Cont-Kukanov-Stoikov et sa descendance, répliqué sur de
  nombreux marchés). Qui paie : le trader pressé, capturé par celui qui est
  DANS la file au bon moment.
- **La limite qui décide** : [DOC] l'horizon de prédictibilité est
  secondes-minutes ; la capture est une compétition de latence/priorité de
  file contre les market makers. **Edge documenté ≠ edge accessible** : pour
  un opérateur solo REST/VPS, le coût (données tick les plus lourdes, infra
  événementielle, traitement) et la concurrence sont maximaux. [INC] ce
  qu'il en resterait à un horizon dégradé accessible.

### Ce que ce complément change à la décision

Classement par **preuve externe documentée** : M3 > M1 > M2. Classement par
**accessibilité à nos moyens** : M1 > M2 > M3. Le croisement donne la vraie
raison de la priorité, plus propre que le « 4/5 critères » initial :

> **M1 est le seul mécanisme où un transfert de richesse documenté se
> produit à un horizon que nos moyens peuvent capturer.** M3 a la meilleure
> preuve mais à un horizon qui nous est inaccessible ; M2 a la preuve crypto
> la plus mince des trois — son rang de second programme tient à la
> disponibilité de ses données et à sa fenêtre réservée potentielle, pas à
> son dossier de preuves.

Effet net : la priorité M1 sort **renforcée** (et mieux fondée) ; le statut
de M2 est **affaibli à la marge** (sa justification propre, exigée pour
toute bascule, devra surmonter la minceur de sa littérature crypto) ; le
report de M3 est confirmé pour cause d'accessibilité, PAS de preuve — note
pour l'avenir, sans activation : si la machine industrialise un jour la
latence, M3 porte la meilleure base documentée.

## 2. L'audit minimal, ciblé sur ce qui discrimine

| Question discriminante | Sonde | Statut |
|---|---|---|
| Le flux OI/funding/mark existe-t-il, à quelle cadence, avec quels champs ? (M1) | Échantillon réel BTC 2025-03-01 | **FAIT — vérifié** (~1,1 s, 11 champs, double timestamp) |
| Couverture PAR INSTRUMENT dans le temps ? (M1 : un signal de positionnement multi-coins a besoin des alts) | « 1ers du mois » × 6 coins, ranged GET | **BLOQUÉE — rate-limit persistant** (>25 min après la passe parallèle fautive ; abandon poli exécuté, un unique retry très espacé programmé à +3 h). **Voie de contournement : l'inventaire S3 `asset_ctxs`** (chiffré, sous le plafond de 100 $ à autoriser) répond MIEUX à la même question — source officielle du venue. La condition de viabilité M1 n°1 reste donc décidable |
| Champs réels d'`options_chain` ? (M2) | Échantillon gratuit 2020-03-01 | **EN COURS** (même sonde détachée) |
| Les buckets S3 HL existent-ils ? (M1, voie d'acquisition) | 403 vs contrôle 404 | **CORROBORÉ** — pas « fait » : preuve définitive = HeadBucket authentifié, bloquée par credentials |
| Profondeur/coût réels S3 `asset_ctxs` | `aws s3 ls --request-payer` | **BLOQUÉ** : credentials AWS (arbitrage budget) |

Bornes respectées : aucune sonde ≥ 2026-06 (Holdout-2), aucun achat, aucun
téléchargement payant.

## 3. Recommandation du builder

**M1 prioritaire, M2 second programme, M3 différé** — un jugement de
builder fondé sur les priors et les vérifications PARTIELLES décrites, pas
une dominance mesurée (la revue a raison : la matrice de couverture est en
cours, les coûts S3/Tardis non chiffrés). **Les conditions de DÉCISION, complétées après revue stratégique
(2026-08-31, objection VALID : les conditions initiales étaient
données-centrées) — toutes dites d'avance :**

*Conditions de viabilité de M1 (cumulatives — l'échec d'une seule
renverse) :*
1. **Couverture** : la matrice doit couvrir le périmètre M1 réel —
   ≥ 15 instruments de l'univers avec OI/funding continus sur la période
   d'exploration (un signal de positionnement multi-coins a besoin des
   alts, pas seulement de BTC/ETH).
2. **Compatibilité horizon/fraîcheur/exécution** : la fraîcheur de flux
   atteignable en production (collecte minute visée) doit couvrir la
   demi-vie estimée du signal (heures-jours) avec une marge ≥ 10×, et
   l'exécution taker HL doit rester compatible avec cet horizon — sinon le
   mécanisme est inaccessible à nos moyens, quelle que soit la couverture.
3. **Coûts récurrents et effort** : coût de données récurrent ≤ le budget
   opérationnel V5.2 (~250 $/an) hors acquisition initiale plafonnée, et
   **borne d'effort d'intégration : ≤ 3 jours de travail** jusqu'au premier
   dataset exploitable en exploration. Dépassement = condition de
   renversement, pas motif de rallonge silencieuse.

*Règles de bascule (asymétriques, exigées par la revue) :*
- **Une difficulté M1 ne justifie JAMAIS automatiquement M2** : toute
  bascule exige la justification PROPRE de M2 (audit legacy de la fenêtre
  ≤ 2023-05 concluant, champs options_chain vérifiés, et les trois mêmes
  conditions de viabilité appliquées à M2).
- **M3 ne s'active jamais par défaut** — ni par échec des autres : il
  faudrait une raison positive que la microstructure résout, plus une
  révision explicite de son verdict de cartographie (14/45).
- Aucune condition remplie nulle part → la clause de clôture V5.2 §5.5
  revient, établie.

**Conséquences si M1 est retenu** (à chiffrer avant tout engagement) :
1. Acquisition : demande AWS S3 `asset_ctxs` (plafond de dépense à
   autoriser — vraisemblablement < 100 $ de transfert, à confirmer par un
   `ls` chiffré avant tout `cp`) ; devis Tardis en parallèle (sans achat).
2. Collecte forward : densifier le snapshot OI/mark de horaire → minute
   (coût ~nul, API publique) — la fraîcheur requise par un horizon
   heures-jours, établie AVANT tout protocole.
3. Puis : protocole M1 (exploration tracée sur historique, confirmation
   forward, témoins, budget de regards) — APRÈS votre GO de direction.

## 4. Ce que ce mémo ne fait pas

Pas de protocole, pas d'évaluation de performance, pas de lecture d'issue
nulle part, pas d'achat. Exp1/Exp2 closes ; Holdout-2 scellé.
