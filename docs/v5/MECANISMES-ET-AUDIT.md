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
- **Observables minimaux** : OI, funding, mark−index, prix — **tous dans un
  seul flux** (ticker ~1 s vérifié sur échantillon ; nos snapshots forward
  horaires les portent déjà, cadence à densifier si M1 retenu — coût ~nul).
- **Compat exécution HL** : totale (même venue, taker, tailles P0 triviales).
- **Motifs d'échec principaux** : l'OI agrégé n'observe NI le sens des
  positions NI les dealers ; signal régime-dépendant ; crowdé ; et l'
  historique HL disponible chevauche nos fenêtres brûlées → exploration
  seulement, confirmation forward.
- **Coût données** : S3 `asset_ctxs` (AWS requester-pays, transfert
  vraisemblablement faible — à chiffrer) et/ou Tardis (devis). Exploration
  gratuite partielle : 19 « 1ers du mois ».

### M2 · Conditionnement de régime par options Deribit — **REPLI**

- **Pression** : le positionnement optionnel module la convexité du marché
  (hypothèse empirique, jamais mécanique acquise — réserve V5 §7b
  maintenue) ; usage en CONDITIONNEUR de M1, pas en détecteur.
- **Horizon** : jours → semaines ⇒ latence minutes/heures.
- **Observables** : chaîne (OI par strike, IV, skew) — `options_chain`
  Tardis depuis 2019 ; champs exacts à auditer sur l'échantillon gratuit
  (sonde en cours, voir §2).
- **Compat HL** : indirecte (signal BTC/ETH → ordres HL) ; transferabilité
  aux alts faible ; **les expositions dealers ne sont pas observées** —
  toute mesure « GEX » est une estimation sous hypothèse.
- **Échec** : proxy grossier, événements concentrés (expiries), BTC/ETH
  seulement. **Avantage propre : 2019→2024-05 n'a jamais été touché par ce
  projet ni son legacy** (le legacy n'a jamais eu d'historique d'options —
  vérifié : R-09/gamma utilisait un snapshot live, pas d'archive) — une
  vraie fenêtre d'évaluation externe réservée est CONSTRUCTIBLE ici, chose
  impossible pour M1.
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
| Couverture PAR INSTRUMENT dans le temps ? (M1 : un signal de positionnement multi-coins a besoin des alts) | 19 « 1ers du mois » × 6 coins, ranged GET | **EN COURS — anomalie déclarée** : la 1re passe (190 HEAD parallèles) a déclenché un rate-limit du provider ; sonde relancée POLIMENT (séquentielle, 8 s d'écart, backoff), détachée. La matrice s'insérera ici |
| Champs réels d'`options_chain` ? (M2) | Échantillon gratuit 2020-03-01 | **EN COURS** (même sonde détachée) |
| Les buckets S3 HL existent-ils ? (M1, voie d'acquisition) | 403 vs contrôle 404 | **FAIT** (corroboration forte ; preuve définitive = HeadBucket authentifié) |
| Profondeur/coût réels S3 `asset_ctxs` | `aws s3 ls --request-payer` | **BLOQUÉ** : credentials AWS (arbitrage budget) |

Bornes respectées : aucune sonde ≥ 2026-06 (Holdout-2), aucun achat, aucun
téléchargement payant.

## 3. Recommandation du builder

**M1 prioritaire, M2 en repli-conditionneur, M3 différé.** M1 domine sur
quatre des cinq critères (pression documentée native au venue, latence
modérée, observables déjà partiellement collectés par nous, coût
d'acquisition le plus bas) ; sa faiblesse — pas de fenêtre de confirmation
historique — est PARTAGÉE par tout mécanisme HL et traitée par la doctrine
forward. M2 garde l'avantage unique d'une fenêtre externe réservée
constructible (options 2019-2024, jamais touchées par ce projet), ce qui en
fait le meilleur second.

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
