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
