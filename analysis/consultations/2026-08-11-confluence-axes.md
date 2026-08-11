# Les six critères de sélection sont-ils les bons ?

**Ta tâche : dire si ces six axes sont défendables, et proposer ceux qui
manquent.** C'est la question la plus chère du projet : cette couche
décide quels setups détectés sont retenus et lesquels sont jetés.
Réponds en FRANÇAIS, position tranchée d'abord.

---

## 1. Le contexte minimal

Système de détection de setups BTC/ETH intraday (tenue 2-8h). Détection
par CODE, jamais par LLM. Chaque setup détecté est journalisé en paire :
un bras **brut** (tout ce que le détecteur voit) et un bras
**sélectionné** (ce qui passe la couche de confluence). Zéro capital,
tout est témoin. La thèse du produit est explicite : **l'edge vit dans
la SÉLECTION, pas dans le déclencheur** — c'est-à-dire précisément dans
la couche décrite ci-dessous.

## 2. Les six axes, tels qu'ils sont codés

Un setup marque 1 point par axe favorable. Il est SÉLECTIONNÉ à partir
de **4 sur 6**. Version « fade » (mean-reversion), pour un setup de
direction `sign` (+1 long, -1 short) :

| # | Axe | Condition exacte |
|---|---|---|
| 1 | **régime** | le régime de la veille (Kaufman ER) est `ranging` |
| 2 | **structure** | l'entrée est à ≤ 0,3 % d'un niveau de la veille (haut, bas, clôture, POC, VAH, VAL) |
| 3 | **funding** | le funding est de signe OPPOSÉ au trade ET ≥ 70e percentile en valeur absolue (la foule nous paie) |
| 4 | **OI** | l'open interest BAISSE sur la dernière heure (désendettement forcé) |
| 5 | **CVD perp** | on entre CONTRE le delta taker perp de la dernière heure |
| 6 | **divergence spot/perp** | le flux spot ne confirme pas le flux perp, ou le flux spot est déjà avec le trade |

Une version miroir existe pour les setups de momentum (mêmes axes,
conditions inversées).

## 3. Les trois défauts qu'on connaît déjà

Ne perds pas de mots à les redécouvrir ; on veut ton avis sur ce qui
manque, pas sur ce qu'on sait.

- **Le seuil de 4 a été CHOISI, jamais mesuré.** Aucune comparaison 3 vs
  4 vs 5 n'a jamais été faite. Un protocole de lecture forward vient
  d'être pré-enregistré pour le mesurer.
- **« Axe non jugeable = défavorable ».** Les axes 3 à 6 dépendent de
  données de flux ; quand elles manquent, l'axe compte comme
  DÉFAVORABLE. Trois consultants sur quatre nous ont dit que c'est
  peut-être le vrai défaut : sous cette règle, la couche mesure en
  partie **la fréquence à laquelle l'infrastructure capture le flux**,
  pas la qualité du setup. Un compteur d'axes manquants vient d'être
  ajouté pour rendre ça mesurable.
- **Impossible à backtester.** La reconstruction d'états historiques ne
  porte aucun flux, donc tout setup rejoué plafonne à 2/6 et **aucun
  setup ne peut jamais être sélectionné dans un backtest.** Cette couche
  est forward-only par contrainte de données.

## 4. L'objection du lecteur, verbatim

> *« Pour moi il manque le volume et les flux spot et options. C'est
> important donc il faut trouver les bons critères. »*

Il a manifestement raison sur au moins un point : **aucun des six axes
ne regarde le VOLUME**. L'axe 6 touche au flux spot, mais seulement en
relatif contre le perp, jamais en niveau. Et **rien ne regarde les
options**, alors que les données sont là.

## 5. Les données disponibles pour construire de nouveaux axes

Tout ce qui suit est collecté et archivé quotidiennement. Ne propose pas
d'axe qui ne puisse être construit avec ça.

- **Volume** : par bougie 5m, avec **séparation taker acheteur/vendeur**,
  spot ET perp. Médiane mobile 20 jours disponible.
- **Profil de volume** : POC/VAH/VAL/HVN/LVN, en vraie distribution par
  bins de prix (corrigé aujourd'hui).
- **Flux spot** : CVD spot, premium Coinbase, flux nets des ETF spot,
  variation 7j des stablecoins (z-score).
- **Options (Deribit)** : IV front et 30j, skew 7j et 30j, **GEX à
  ±1 %**, **gamma flip**, max pain.
- **Perps** : funding + percentile 90j, OI + percentile 30j, delta OI
  24h, base des futures trimestriels.
- **Positionnement** : ratio long/short global + percentile 30j,
  divergence top-traders vs foule.
- **Liquidations OBSERVÉES on-chain** : prix de liquidation réels des
  comptes du top leaderboard Hyperliquid, agrégés en zones par notionnel.
- **Carnet** : murs de profondeur (prix, taille, persistance entre
  snapshots — un filtre anti-spoof).
- **Smart money** : positions des comptes HL les plus rentables,
  archivées toutes les 15 minutes.

Ce qu'on n'a PAS : tick/footprint, carnet complet historisé, flux
d'options par strike en temps réel, CME.

Contraintes : les axes doivent être **causaux** (calculables à l'instant
du signal, jamais avec une donnée postérieure) et **déterministes**.

## 6. Ce qu'on te demande

1. **Les six axes actuels : GARDER / MODIFIER / SUPPRIMER**, un par un,
   avec la raison. Un axe qui n'apporte rien coûte de la puissance
   statistique et doit mourir.
2. **Le volume** : quel axe exactement ? Volume relatif à sa médiane ?
   Effort-vs-résultat (volume élevé, faible progression) ? Volume au
   niveau plutôt que dans le temps (le profil) ? Donne la condition
   chiffrée.
3. **Les flux spot** : quel axe ? Le CVD spot en niveau, la divergence
   spot/perp existe déjà — que manque-t-il vraiment ?
4. **Les options** : quel axe, et est-il seulement valide en intraday ?
   Le GEX et le gamma flip décrivent un régime de volatilité (dealers
   longs gamma = mean reversion, courts gamma = tendance) — est-ce un
   axe de confluence ou un **sélecteur de FAMILLE** (quel type de setup
   jouer aujourd'hui) ? Cette distinction nous intéresse.
5. **Combien d'axes au total ?** Six est un nombre choisi. Avec un seuil
   à k/n, plus d'axes veut dire plus de degrés de liberté — donc plus de
   sur-ajustement. Quel n, et pourquoi ?
6. **Le scoring lui-même** : un compte binaire à parts égales est-il la
   bonne forme ? Faut-il des poids, des axes VETO (conditions
   éliminatoires), ou une hiérarchie (structure d'abord, flux ensuite) ?
7. **La règle « non jugeable = défavorable »** : que mettre à la place ?

Termine par une **NOTE: x/5** de la grille actuelle à six axes, et la
liste ordonnée des axes que tu retiendrais.
