# Machine de trading directionnel Hyperliquid · Plan d'exécution V5

Version 5, 31 août 2026. **Remplace intégralement le roadmap v4 et tous les
documents produits antérieurs.** Écrite après une revue destructive de v4 et
une vérification empirique du substrat de données Hyperliquid effectuée le
2026-08-31 (résultats en partie 2, données brutes dans
`docs/v5/hl-census-2026-08-31.json`).

Deux lecteurs : Vincent, et l'instance Claude Code qui exécute.

**Mandat, strictement borné.** Construire une machine de trading
**directionnel** sur Hyperliquid qui maximise la probabilité raisonnable de
générer du R réel et durable, sous budget limité en temps, capital et
complexité opérationnelle. Hors mandat, définitivement : carry funding/basis
comme stratégie principale, market making, arbitrage pur, yield, lending,
toute stratégie non directionnelle. Le funding et le positionnement entrent
ici **uniquement comme features directionnelles**, jamais comme source de
revenu.

---

# Partie 0 · Statut d'OpenInterests

OpenInterests était une **hypothèse de recherche : « le fade de liquidation
intraday sur BTC en 5m, filtré par une couche de sélection à six axes, a un
edge exploitable par un opérateur solo »**.

Cette hypothèse est **abandonnée**, pour quatre raisons dont trois sont des
faits vérifiables et non des opinions.

1. **Elle n'est pas testable sur le marché qu'elle prétend trader.**
   Hyperliquid sert **17,4 jours** de bougies 5m, non paginables (partie 2).
   Un système 5m sur HL ne peut pas être backtesté. Les 131 sessions de
   preuve existantes sont du Binance **spot**, pour une stratégie de cascade
   de liquidation qui est un phénomène **perp**.
2. **Son test de décision ne peut pas tester son produit.** `flow` vaut
   toujours `None` en replay, donc 4 des 6 axes de confluence sont
   injugeables, donc `n_judged = 2 < MIN_JUDGEABLE = 4`
   (`detect22.py:574,607`) : **aucun setup ne peut jamais être SELECTED dans
   un replay**. Le GO/NO-GO de la phase 3 v4 aurait comparé le détecteur brut
   au témoin, jamais la thèse du produit.
3. **Le ratio friction/edge est structurellement perdant.** À un stop médian
   implicite de 0,6 %, l'aller-retour taker coûte 0,15R avant slippage, et la
   friction totale retenue est 0,20R. Le meilleur résultat mesuré du projet
   (+0,38R) tient sur **n=7 hors échantillon** ; le résultat réaliste (T3,
   +0,052R, n=17) vaut le quart de sa propre friction.
4. **La preuve live disponible dit l'inverse de la thèse.** Produit lecteur
   −14,18R sur 30 résolutions (−0,473R/trade) contre témoin mécanique 2R
   −0,166R (n=16). Le témoin bête bat le produit d'un facteur quatre, et deux
   des six axes de sélection sont mesurés activement nuisibles
   (`spot_premium` −0,706 [−1,17 ; −0,28], `funding` −0,485 [−0,91 ; −0,03]).

**Ce qui n'est pas abandonné** : le dispositif de contrôle. Le journal haché
append-only, le pré-enregistrement, la fonction de résolution unique, les bras
témoins, le monitoring VPS, la discipline de preuve. C'est du travail de
qualité institutionnelle et il est réutilisé tel quel (partie 13). Ce qui
disparaît, c'est la stratégie et le produit éditorial autour.

Ordre de grandeur de la coupe : **~80 % du code métier supprimé, ~20 %
conservé** — l'instrument survit, la thèse meurt.

---

# Partie 1 · Le problème économique, chiffré

Aucune ligne de code avant d'avoir écrit ce que le système doit rapporter. v4
exigeait un « seuil économique minimal » et ne l'a jamais calculé. Voici le
calcul.

## 1.1 Le modèle

```
Rendement annuel ≈ N × e × r          (avant composition)
   N = nombre de trades par an
   e = espérance NETTE par trade, en R
   r = risque par trade, en % de l'équité   (1R = r × capital)
```

Toute la conception se joue sur ce produit de trois termes. v4 optimisait `e`
sur un `N` de 36 trades/an. C'est l'erreur d'allocation d'origine : **`N` est
le terme sur lequel un opérateur solo a le plus de levier, et c'est le seul
qui achète aussi de la puissance statistique.**

## 1.2 Capital et paliers

| Palier | Capital | Rôle |
|---|---|---|
| P0 | **10 000 $** | Valider les tuyaux et calibrer l'estimateur. Ne produit pas de revenu significatif — et c'est assumé. |
| P1 | 25 000 $ | Première contribution réelle. |
| P2 | 50 000 $ | Le système paie son opérateur à temps partiel. |
| P3 | 100 000 $ | Objectif économique du projet. |

**Vérité à poser d'emblée : à 10 000 $, aucun système de trading ne rembourse
une journée de travail qualifié par semaine.** À 30 %/an, 10 k$ rapportent
3 000 $/an contre ~52 jours de travail. Le rôle de P0 n'est donc pas le
revenu : c'est de **produire le track record vérifié qui justifie P2/P3**.
Toute décision de conception qui optimise le revenu à P0 au détriment de la
vitesse d'obtention de la preuve est une mauvaise décision.

## 1.3 Les cibles

| Grandeur | Valeur retenue | Justification |
|---|---|---|
| Risque par trade `r` | **0,5 %** en validation, **1,0 %** après P1 | Rule 2 de CAPITAL-RULES, conservée. |
| Risque brut portefeuille | **≤ 3 %** de l'équité, corrélation pénalisée | `cap5` de v4 était un plafond de *capacité*, pas de *risque* — corrigé ici. |
| Drawdown max toléré | **20 %** de l'équité (halt + diagnostic écrit) | À 1 % de risque et ~45R/an, un DD de 15-20R est le régime normal d'un système de tendance. |
| Kill drawdown | **25 %** | Arrêt définitif de la version, pas une renégociation. |
| Perte journalière max | **3 %** → flat + arrêt 24 h | |
| Cadence minimale | **≥ 250 trades/an** en live, **≥ 1 000 trades** en échantillon de recherche | Ci-dessous. |
| Espérance nette minimale `e` | **≥ 0,08R**, borne basse d'IC95 **> 0,03R**, mesurée **à 2× la friction modélisée** | Ci-dessous. |
| Friction max acceptée | **0,10R** tout compris (frais + slippage + funding) | Ci-dessous. |
| Coût opérationnel | **≤ 250 $/an** (VPS + données publiques, zéro LLM en production) | |

## 1.4 Pourquoi ces seuils · les calculs

**Cadence minimale — l'argument statistique.** Avec `sigma` par trade ≈ 1,0R
(typique d'un système à stop fixe et sortie trailing), détecter `e = 0,10R`
contre zéro à 95 % / puissance 80 % demande

```
n ≈ 2 × (1,96 + 0,84)² × sigma² / e²  ≈  2 × 7,85 × 1,0 / 0,01  ≈  1 570 trades
```

corrigé du clustering (trades corrélés simultanés sur des perps corrélés,
N_effectif ≈ N_brut / 3) : **~1 500 à 4 700 trades bruts.** À 36 trades/an,
c'est 40 ans. À 300 trades/an, c'est 5 à 15 ans **en forward** — donc la
puissance ne peut venir que du **backtest multi-instrument**, ce qui impose la
question du substrat (partie 2) avant toute autre.

**Friction max — l'argument mécanique.** Frais HL vérifiés le 2026-08-31
(doc officielle) : taker **0,045 %**, maker **0,015 %** au palier de base ;
remise de parrainage sur les 25 premiers M$ ; remise de staking 5 à 40 %.
Funding payé **toutes les heures**, composante d'intérêt 0,00125 %/h.

```
friction_R  ≈  (coût aller-retour en % du notionnel) / (distance de stop en %)

Intraday 5m, stop 0,6 %  : (0,09 % frais + ~0,04 % slippage) / 0,6 %  = 0,22R
Swing 4h,   stop 3,0 %   : (0,09 % frais + ~0,02 % slippage) / 3,0 %  = 0,037R
   + funding sur 3 jours : 72 h × 0,00125 % = 0,09 % / 3,0 %          = 0,030R
   TOTAL                                                              ≈ 0,067R
```

**Le changement de barre de temps divise la friction par trois à quatre, à
edge brut égal.** C'est le levier économique le plus fort disponible, il est
gratuit, et il est indépendant de toute qualité de signal. Aucune amélioration
de sélection ne vaut ce facteur.

**Espérance minimale.** À friction 0,07R, un edge brut de 0,15R nette 0,08R.
Le seuil `e ≥ 0,08R` est donc la traduction de « le signal doit valoir environ
deux fois sa friction ». La clause **« mesurée à 2× la friction modélisée »**
est le garde-fou contre l'erreur v4 : un résultat qui meurt quand on double la
friction n'est pas un edge, c'est une erreur de modèle de coût.

## 1.5 Le tableau de rendement, et le verdict d'entrée

| Configuration | N/an | e | R/an | Rendement @ r=0,5 % | @ r=1 % |
|---|---|---|---|---|---|
| **OpenInterests, meilleur cas mesuré** | 36 | +0,38R | 13,7R | 6,8 % | 13,7 % |
| **OpenInterests, cas réaliste** (T3) | 36 | +0,05R | 1,8R | 0,9 % | 1,8 % |
| Cible V5, prudente | 300 | +0,08R | 24R | 12 % | 24 % |
| Cible V5, centrale | 400 | +0,12R | 48R | 24 % | 48 % |
| Cible V5, favorable | 500 | +0,15R | 75R | 37 % | 75 % |

Lecture : **même en supposant vrai le meilleur chiffre jamais produit par
OpenInterests, sa cadence le plafonne sous 14 %/an.** Il n'existait aucun
chemin d'une famille unique à 0,7 setup/semaine vers une économie viable. Le
problème n'a jamais été l'espérance ; il a toujours été `N`.

## 1.6 Seuil d'intérêt économique et conditions de kill définitif

**Le système devient économiquement intéressant** quand, simultanément :
rendement net ≥ 15 %/an sur capital déployé, DD max ≤ 20 %, ≥ 250 trades/an,
aucune intervention manuelle quotidienne, et coût opérationnel ≤ 5 % du brut
attendu. À 30 %/an, la barre est atteinte dès 13 k$ de capital ; en dessous de
15 %/an, le système ne vaut pas son VPS.

**Kill définitif du projet** — chacune de ces conditions suffit :

- **K1.** Après l'étape C (partie 11), **aucune** des trois stratégies
  candidates n'atteint `e_net ≥ 0,05R` à 2× friction sur ≥ 300 trades
  in-sample. *(Le projet meurt en 4 jours de travail, pas en 12 mois.)*
- **K2.** Après walk-forward OOS 12 mois, aucune stratégie n'a une borne basse
  d'IC95 > 0,03R.
- **K3.** En shadow ou micro-live, le R réalisé s'écarte du R modélisé de plus
  de 0,10R pendant ≥ 60 trades sans cause identifiée et corrigée.
- **K4.** Drawdown live > 25 % de l'équité.
- **K5.** 12 mois après le premier ordre live, le palier P1 (25 k$) n'est pas
  atteint faute de preuve.

---

# Partie 2 · Le substrat de données, vérifié le 2026-08-31

Tout ce qui suit a été **mesuré contre `api.hyperliquid.xyz`**, pas lu dans une
documentation. Ce sont les faits qui décident de l'architecture.

## 2.1 Rétention des bougies : une fenêtre glissante de ~5 000 bougies, non paginable

`candleSnapshot` retourne toujours une fenêtre **finissant maintenant**,
plafonnée à ~5 000 bougies. Demander une fenêtre ancienne explicite renvoie
**zéro ligne**. La pagination arrière ne fonctionne pas.

| Intervalle | Bougies servies | Profondeur réelle |
|---|---|---|
| 1m | 5 099 | **3,5 jours** |
| 5m | 5 020 | **17,4 jours** |
| 15m | 5 007 | **52 jours** |
| 1h | 5 002 | **209 jours** (6,9 mois) |
| 4h | 5 001 | **833 jours** (2,28 ans) |
| 1d | 1 601 | **depuis 2022-04-14** (limite = date de listing) |

**Conséquences, non négociables :**

- **Une stratégie 5m ou 1m sur données HL natives ne peut pas être
  recherchée.** Elle ne peut qu'être collectée en avant. C'est la
  disqualification du programme v4, indépendamment de toute question d'edge.
- **La barre de temps la plus courte réellement recherchable est 1h ;
  la plus confortable est 4h.**
- **La fenêtre 4h recule d'un jour par jour.** Chaque jour d'attente coûte
  définitivement ~1 060 bougies 4h sur l'univers (177 perps vivants). **La
  première action du projet est l'archivage, avant toute recherche.**

## 2.2 L'univers, et l'absence de biais du survivant

233 perps, dont **56 marqués `isDelisted`** dans `meta` — et **les délistés
servent toujours leur historique complet** (vérifié 10/10 : MKR 5 663 bougies
4h, FTM 4 590 de 2022-12 à 2025-01, MATIC 3 895…). Un univers **sans biais du
survivant est donc constructible aujourd'hui**, ce qui est rare et gratuit.

| Population | Perps | Bougies 4h |
|---|---|---|
| Univers total (délistés inclus) | 233 | **826 871** |
| dont délistés | 56 | 165 631 |
| Vivants ≥ 1 M$/24 h | 69 | 259 228 |
| Vivants ≥ 5 M$/24 h | 31 | 114 793 |
| Vivants ≥ 20 M$/24 h | 16 | 56 780 |
| **Univers candidat** (≥ 10 M$/24 h **et** ≥ 180 j de 4h) | **19** | **74 028** |

Univers candidat au 2026-08-31 : BTC, ETH, SOL, XRP, HYPE, ZEC, PUMP, XMR,
LIT, TRUMP, ENA, kPEPE, NEAR, TAO, LINK, SUI, SKR, XPL, FARTCOIN.

**À comparer avec OpenInterests : 131 sessions, un instrument, 85 setups sur la
famille jugée, n=7 hors échantillon.** L'écart d'observations disponibles est
de trois ordres de grandeur. C'est le fait le plus important de ce document.

## 2.3 Ce qui est backfillable et ce qui ne l'est pas

| Donnée | Endpoint | Profondeur | Verdict |
|---|---|---|---|
| OHLCV 4h / 1d | `candleSnapshot` | 2,3 ans / 4 ans | **Backfillable — vérité de référence** |
| OHLCV 1h | `candleSnapshot` | 209 j | Backfillable, court |
| OHLCV 5m / 1m | `candleSnapshot` | 17 j / 3,5 j | **Inutilisable en recherche.** Exécution seulement |
| Funding horaire | `fundingHistory` | **≥ 2023-05**, 500 lignes/appel, paginable | **Backfillable — feature directionnelle validable dès maintenant** |
| Funding cross-venue (Bin/Bybit/HL) | `predictedFundings` | **instantané seulement** | Forward-only |
| Open interest | `metaAndAssetCtxs` | **instantané seulement** | **Forward-only — aucune feature OI n'est validable avant ~6 mois de collecte** |
| Carnet L2 (20 niveaux/côté) | `l2Book` | **instantané seulement** | Forward-only |
| Bande de trades / CVD | `recentTrades` | **10 trades ≈ 7 secondes** | Inutilisable. Le flux WS `trades` sert la bande complète, **forward-only** |
| Liquidations | — | pas d'endpoint dédié | Dérivable des trades WS, forward-only |

**La règle d'architecture qui en découle, et elle est absolue :**

> **Une feature qui n'est pas backfillable ne peut pas entrer dans une
> stratégie de la V1.** Elle est collectée à partir de J1 et devient
> candidate quand son historique propre atteint la puissance requise.

Cela range définitivement CVD, order-flow, OI-delta et carte de liquidation
— tout ce sur quoi OpenInterests avait bâti sa couche de sélection — dans la
catégorie **« collecter maintenant, tester en 2027 »**. Ce n'est pas un
jugement sur leur valeur : c'est une contrainte de calendrier de données.

## 2.4 Les données externes

Binance/Coinbase n'entrent **que** comme features exogènes explicitement
testées pour leur contribution marginale, jamais comme substrat de vérité. La
règle v4 « le signal doit être construit sur le marché où l'événement
s'exécute » est conservée et **appliquée dès la V1**, au lieu d'être repoussée
en phase 5.

## 2.5 Piste à vérifier, non bloquante

Hyperliquid publierait des archives L2/trades sur S3 (`hyperliquid-archive`,
requester-pays). **Non vérifié ici** — pas de credentials AWS dans cette
session. Si l'archive existe et couvre plusieurs mois de trades, elle
rouvrirait la recherche order-flow avec des années d'avance. C'est un test
d'une heure, à placer en étape optionnelle, jamais sur le chemin critique.

---

# Partie 3 · Cartographie des familles directionnelles

Notation 1 (mauvais) à 5 (excellent), du point de vue d'un **opérateur solo,
10-100 k$, sans colocation, sur données HL natives**.

| Famille | Alpha plausible | Concurrence (5 = peu) | Demi-vie | Fréquence | Données dispo | Latence req. (5 = tolérante) | Coût exéc. (5 = faible) | Anti-overfit | Validable OOS | **Total /45** |
|---|---|---|---|---|---|---|---|---|---|---|
| **Trend / momentum time-series 4h-1d** | 5 | 3 | 5 | 4 | **5** | 5 | **5** | 5 | **5** | **42** |
| **Breakout / expansion de volatilité 4h** | 4 | 3 | 4 | 4 | **5** | 5 | 5 | 4 | 5 | **39** |
| **Momentum cross-sectionnel (rang d'univers)** | 4 | 3 | 4 | 5 | **5** | 5 | 5 | 4 | 4 | **39** |
| **Mean reversion sur extrême multi-jours 4h** | 3 | 3 | 4 | 4 | **5** | 5 | 5 | 3 | 5 | **37** |
| **Funding / positionnement comme feature directionnelle** | 3 | 4 | 3 | 4 | **4** | 5 | 5 | 3 | 4 | **35** |
| Régime / event (macro, expirations, listings) | 3 | 4 | 3 | 2 | 4 | 5 | 4 | 2 | 2 | 29 |
| Structure de marché multi-timeframe | 3 | 3 | 3 | 3 | 4 | 4 | 4 | 2 | 3 | 29 |
| Signaux spécifiques perps HL (HIP-3, HYPE) | 3 | **5** | 2 | 2 | 2 | 4 | 3 | 2 | 2 | 25 |
| OI / squeeze / deleveraging | 4 | 3 | 3 | 3 | **1** | 4 | 4 | 2 | **1** | 25 |
| Cross-asset lead/lag | 2 | 1 | 1 | 4 | 3 | 1 | 3 | 2 | 3 | 20 |
| **Liquidation / sweep / reclaim 5m** | 3 | **1** | 2 | 3 | **1** | 1 | **1** | 1 | **1** | **14** |
| Order-flow / CVD | 3 | 1 | 2 | 4 | **1** | 1 | 2 | 2 | **1** | 17 |

## 3.1 Commentaire sur les quatre verdicts qui comptent

**Trend/momentum time-series (42/45) — le gagnant, et pas de justesse.** C'est
le seul edge directionnel documenté, répliqué et survivant hors échantillon
sur des décennies et sur toutes les classes d'actifs (Moskowitz-Ooi-Pedersen
et sa littérature ; répliqué en crypto). Sa persistance ne repose pas sur une
inefficience à arbitrer mais sur des flux structurels (adoption de levier,
gestion du risque des participants, asymétrie de liquidation) — c'est
pourquoi sa demi-vie se compte en années, pas en mois. Il tolère la latence,
il ne demande aucune donnée que HL ne sert pas, sa friction relative est de
0,03-0,07R, et **il est le seul candidat pour lequel un échantillon de
plusieurs milliers de trades existe aujourd'hui.**

**Liquidation/sweep/reclaim 5m (14/45) — dernier, et par des faits, pas par
préférence.** Concurrence maximale (c'est exactement le terrain des market
makers HL, qui voient le carnet complet en microsecondes), données de
recherche inexistantes (17 jours), latence critique, friction 0,22R contre un
edge brut espéré du même ordre, N minuscule, nombre de paramètres élevé. Un
opérateur solo en polling REST depuis un VPS européen n'a aucun avantage
identifiable sur ce terrain. **C'est la famille qu'OpenInterests avait
choisie.**

**Order-flow / CVD (17/45)** — plausible, mais zéro historique. Verdict :
collecter, ne pas parier.

**OI / squeeze (25/45)** — l'alpha est plausible (c'est même le mécanisme le
plus crédible du crypto), mais l'OI n'est pas backfillable : note « données »
à 1. Verdict identique : **collecter à partir de J1, tester quand
l'historique existe.** Ne jamais confondre « mécanisme crédible » et
« hypothèse testable aujourd'hui ».

---

# Partie 4 · La stratégie retenue · un portefeuille de trois

Trois stratégies **simples, indépendantes par construction, chacune
pré-enregistrée avec sa direction et son mécanisme avant le premier backtest.**
Aucune n'a plus de trois paramètres. Toutes tournent sur le même univers, la
même barre de temps, le même moteur d'exécution — la diversification vient du
**mécanisme**, pas de la complexité.

Pourquoi trois plutôt qu'une : la contribution marginale de chacune est
mesurable séparément (donc une mauvaise meurt sans emporter les autres), leurs
corrélations sont faibles par construction (tendance et retour à la moyenne
sont opposés par nature), et trois familles sur 19 instruments donnent la
cadence que la partie 1 exige. Le portefeuille est le **moyen d'atteindre N**,
pas une élégance.

### S1 · Tendance / cassure — la locomotive

- **Mécanisme.** Persistance des rendements sous flux de levier ; les
  liquidations amplifient les mouvements dans leur direction, pas contre.
- **Entrée.** Clôture 4h au-delà du plus haut (bas) des `D=55` bougies 4h
  précédentes, **et** rendement 180 bougies de même signe.
- **Sortie.** Trailing Donchian opposé sur `D_out=20`, stop initial
  `2,5 × ATR(14)`, expiration 60 bougies (10 jours).
- **Pas de target fixe.** C'est une correction directe d'OpenInterests, dont
  la géométrie imposait un R:R minimum de 2:1 : **un target fixe tronque
  exactement la queue droite qui fait vivre un système de tendance.** L'espérance
  d'un trend-follower vient de 5 % des trades ; les plafonner est fatal.
- **Attendu.** Hit rate 32-40 %, payoff 2,5-3,5:1, `e` brut 0,10-0,25R.

### S2 · Retour à la moyenne après extrême — le diversificateur

- **Mécanisme.** Sur-réaction et cascade forcée : un mouvement de 3+ ATR en
  6 bougies 4h est majoritairement de la liquidation, pas de l'information.
  C'est l'intuition « capitulation fade » d'OpenInterests, **déplacée sur la
  barre de temps où elle est mesurable et où sa friction est dix fois plus
  faible.**
- **Entrée.** `ret_6 < −3 × ATR%` (long) **et** régime journalier haussier
  (`close_1d > SMA50_1d`) ; symétrique en short.
- **Sortie.** Retour à la moyenne 20 bougies, ou stop `2,0 × ATR(14)`, ou
  expiration 12 bougies (2 jours).
- **Rôle.** Corrélation attendue négative avec S1. Cadence plus élevée, `e`
  plus faible.

### S3 · Positionnement funding — la conditionnelle crypto

- **Mécanisme.** Le funding est le prix payé par le côté encombré. Un funding
  extrême contre la tendance signale une capitulation de positionnement.
- **Entrée.** `funding_pctile_30d < 10` (les shorts paient) **et**
  `ret_30 > 0` → long ; symétrique.
- **Sortie.** Identique à S1.
- **Statut particulier.** S3 est la seule stratégie dont la feature centrale
  est HL-native ET backfillable (partie 2.3). Elle est donc le **banc d'essai
  du programme funding/positionnement** que le reste du projet devra
  développer quand OI et order-flow auront un historique.

### Ce qui est explicitement exclu de la V1

Toute feature non backfillable (CVD, OI-delta, carnet, carte de liquidation),
toute barre de temps sous 1h, toute couche de sélection à score multi-axes,
tout LLM dans le chemin de décision, tout paramètre optimisé par balayage.

---

# Partie 5 · Architecture de collecte

Trois processus, tous sur le VPS, tous append-only, tous indépendants de
GitHub Actions (invariant conservé de v4).

1. **`archive_candles`** — quotidien, 06:00 UTC. Pour les 233 perps (délistés
   inclus) : 4h et 1d complets, 1h en complément. Écrit en JSONL append-only,
   déduplique par `(coin, interval, t)`, **ne réécrit jamais une bougie
   existante**. C'est la première tâche du projet et elle démarre avant toute
   recherche.
2. **`archive_funding`** — quotidien. `fundingHistory` paginé pour tout
   l'univers, backfill initial complet jusqu'à 2023-05.
3. **`archive_forward`** — horaire, et c'est un **investissement pour 2027** :
   `metaAndAssetCtxs` (OI, funding, volume, mark) et `predictedFundings`
   (funding cross-venue) ; plus, en continu, le flux WebSocket `trades` de
   l'univers restreint, qui est la seule source de bande complète. Ces données
   n'entrent dans aucune stratégie V1 ; elles existent pour que la question
   order-flow soit testable dans six à douze mois au lieu de jamais.

**Qualité temporelle.** Toute bougie est indexée par son temps d'ouverture ;
une feature à la bougie `t` ne peut lire que des bougies **closes** à `t`.
Cette règle est vérifiée par un test de préfixe (partie 7, biais look-ahead)
et non par relecture de code.

---

# Partie 6 · Architecture de recherche

Six étages, une seule direction, aucune remontée possible.

```
RESEARCH  →  BACKTEST  →  WALK-FORWARD/OOS  →  PAPER  →  SHADOW LIVE  →  MICRO-LIVE  →  LIVE
 (libre)     (in-sample)   (hors échantillon)  (papier)  (ordres nuls)   (10 k$)      (25 k$+)
```

**Découpe temporelle, gelée avant le premier run**, et **par le temps, pas au
hasard** (une découpe aléatoire sur des séries corrélées fuit) :

| Ensemble | Fenêtre | Usage |
|---|---|---|
| Research | 2024-05-20 → 2025-08-31 | Exploration libre |
| Validation | 2025-09-01 → 2026-05-31 | Confirmation d'une hypothèse pré-enregistrée |
| **Holdout verrouillé** | 2026-06-01 → 2026-08-31 | Ouvert **une seule fois**, décision GO live |
| Délistés | intégralité | Correction du biais du survivant, tous ensembles |

**Verrouillage technique**, repris de v4 et conservé sans changement : trois
répertoires, le chargeur de recherche **ne peut pas** lire `holdout/` (chemin
absent de sa configuration, test qui vérifie que la lecture échoue), checksum
du holdout journalisé au gel et revérifié au pre-live gate.

**Unité d'inférence : le JOUR, pas le trade et pas la session-instrument.**
Correction de v4, qui bootstrappait par session sur un instrument unique. Ici
les trades se groupent **par jour à travers les instruments corrélés** : le
2026-03-11, dix perps cassent ensemble. Le bootstrap tire donc des **journées
entières de l'univers**, toutes positions conservées ensemble. Tout résultat
publie **N brut · N jours · N effectif**.

**Ce qui est conservé de v4, tel quel** : journal haché append-only,
pré-enregistrement (`research/prereg.py`, désormais réellement appelé),
fonction de résolution unique importée par le backtest et par le live sans
branche de mode, bras témoins, reproductibilité par hash de commit + hash de
politique, invariant 10 (le protocole ne se modifie jamais pour faire passer
un critère).

**Ce qui est supprimé** : le panel, le comex, le brief, les cartes éditoriales,
le harvest X, la couche de confluence à six axes, le veto par famille, les
131 sessions Binance spot, `PANEL-FINDINGS.md`, `docs/consult/`.

---

# Partie 7 · Les biais · le test falsifiant le moins cher d'abord

Pour chaque biais : le test qui le tue, son coût, et **quand** il tourne. La
règle est que le test le moins cher tourne le premier, avant toute
construction.

| Biais | Test falsifiant le moins cher | Coût | Étape |
|---|---|---|---|
| **Touch-fill** | **Résolu par conception** : entrées au marché à l'ouverture de la bougie suivante, aucun ordre au repos à l'entrée. Le biais disparaît au lieu d'être modélisé. | 0 | Conception |
| **Adverse selection** | Corollaire du précédent. Sur les sorties (stop/trailing), on suppose toujours le pire ordre intrabar. | 0 | Conception |
| **Maker vs taker** | V1 = 100 % taker, seul cas sans biais de sélection de fill. Le maker n'est comparé qu'en phase de sonde, **au niveau de la décision** (une opportunité non remplie reste une observation du bras maker). | 1 j | Après GO |
| **Frais** | Constante vérifiée (0,045 %/0,030 % selon palier) ; tout résultat publié à 1× et **2×** friction. | 0 | Toujours |
| **Slippage / impact** | Notionnel max par ordre ≤ 0,3 % du volume 24h de l'instrument ; mesuré réellement dès le shadow (mid au moment de la décision vs prix de fill). | 0,5 j | Shadow |
| **Latence** | Signal sur clôture 4h, exécution tolérante à ±60 s. Test : rejouer avec un retard d'exécution de 1, 5 et 15 minutes — si l'edge y survit, la latence est un non-sujet. | 0,5 j | Étape C |
| **Binance spot vs HL perp** | **Résolu par conception** : le substrat de vérité est HL. Aucune donnée Binance dans la V1. | 0 | Conception |
| **Look-ahead** | **Test d'invariance par préfixe** : pour un échantillon de 200 barres tirées au hasard, recalculer chaque feature sur la série tronquée à `t` et exiger l'égalité à l'octet avec la valeur calculée sur la série complète. Attrape ATR glissants, normalisations globales, labels lissés. | 0,5 j | Étape D |
| **Survivorship** | **Résolu par les données** : les 56 délistés servent leur historique et sont inclus. Test : le résultat est rapporté avec et sans eux ; un écart important est un signal, pas un détail. | 0,2 j | Étape C |
| **Sélection d'instruments** | Univers **reconstitué point-in-time** : le rang de volume à la date `t`, jamais le rang d'aujourd'hui. Test : comparer l'univers point-in-time à l'univers figé d'aujourd'hui — l'écart mesure le biais. | 0,5 j | Étape C |
| **Corrélation entre trades / clustering** | Bootstrap par **journée d'univers**, N effectif publié systématiquement. | inclus | Étape B |
| **Multiple testing** | **Trois stratégies, trois paramétrages, déclarés et hachés avant le premier run.** Aucun balayage. Toute lecture supplémentaire est comptée dans un registre de tests et corrige le seuil. | 0 | Étape C |
| **Overfitting** | Paramètres pris à des valeurs **standard de la littérature** (Donchian 55/20, ATR 14) et jamais optimisés en V1. Test : surface de paramètres — si l'edge n'existe qu'au point choisi, il n'existe pas. | 0,5 j | Étape E |
| **Régime de marché** | Résultat ventilé par année et par régime (BTC au-dessus/en dessous de sa SMA200 journalière). Un edge qui n'existe que dans un régime est déclaré conditionnel, pas général. | 0,3 j | Étape E |
| **Changement de microstructure** | HL a changé de barème de frais et de profondeur depuis 2024 : rapporter le résultat par semestre. | 0,2 j | Étape E |
| **Faible N** | Traité en amont par le design multi-instrument (partie 8). Aucun verdict sur moins de 300 trades. | — | Partout |
| **Sélection post-hoc** | Pré-enregistrement horodaté et haché avant le run ; le registre publie **aussi les hypothèses mortes**. | 0 | Toujours |
| **Permutation / fuite** | Mélanger les labels de rendement futur en conservant la distribution des setups, rejouer, exiger la disparition de l'edge. | 0,5 j | Étape D |

Deux de ces biais — touch-fill et substrat Binance — **coûtaient à
OpenInterests des mois de travail et sont ici résolus à coût nul par un choix
de conception.** C'est la démonstration de la thèse du document : la
conception élimine plus de biais que l'instrumentation n'en corrige.

---

# Partie 8 · La cadence est une variable de design

| Levier | OpenInterests | V5 |
|---|---|---|
| Instruments | 1 (BTC) | 19 (univers point-in-time, ≥ 10 M$/24h) |
| Familles | 1 exploitable | 3 |
| Barre de temps | 5m | 4h |
| Signaux de recherche disponibles | ~131 sessions | **74 028 bougies** dans l’univers candidat, **826 871** dans l’univers total |
| Trades/an attendus | 36 (OOS mesuré) | **300-500** |

**Sans gonfler N artificiellement.** Trois garde-fous, obligatoires dans tout
résultat :

1. **N effectif publié à côté de N brut.** Dix perps qui cassent le même jour
   sont ~1,5 observation, pas 10.
2. **Contribution marginale par instrument.** Chaque instrument doit justifier
   sa place : ajouté un par un, on mesure le ΔR du portefeuille. Un instrument
   qui n'ajoute que de la corrélation sort.
3. **Matrice de corrélation des trois stratégies**, recalculée par régime. Si
   deux stratégies dépassent 0,7 de corrélation de leurs séries de R
   journalier, elles comptent comme une seule pour le budget de risque.

---

# Partie 9 · Le modèle de fill fait partie de la stratégie

**Le fill n'est pas une correction comptable. C'est un choix de conception qui
décide quels biais existent.**

**Hypothèse d'exécution de la V1, et elle est délibérément pessimiste :**

- Entrée : ordre **IOC taker** au marché, exécuté à **l'ouverture de la bougie
  1m suivant la clôture 4h**, plus un slippage de `max(1 tick, 0,02 %)`.
- Sortie stop/trailing : au prix du stop, **plus** un slippage de 0,05 %
  (un stop se déclenche dans le sens du mouvement, donc toujours défavorable).
- **Règle intrabar pessimiste** : si stop et sortie favorable sont tous deux
  touchés dans la même bougie 4h, **le stop l'emporte toujours**.
- Funding facturé heure par heure sur la durée réelle de détention.

**Quatre modèles comparés systématiquement pour chaque résultat** — un
résultat n'est valide que s'il survit aux quatre :

| Modèle | Description | Rôle |
|---|---|---|
| `optimistic` | fill à la clôture du signal, sans slippage | Borne haute, **jamais décisionnelle** |
| `realistic` | ouverture bougie suivante + 0,02 % | Modèle de référence |
| `pessimistic` | ouverture + 0,05 %, stops + 0,10 %, frais ×2 | **Le modèle qui décide** |
| `delayed` | exécution retardée de 15 min | Test de sensibilité à la latence |

**Critère de validation** : l'espérance sous `pessimistic` doit rester
≥ 0,05R avec une borne basse d'IC95 > 0. Une stratégie qui n'est positive que
sous `realistic` est rejetée.

Le maker n'entre qu'après le GO, et selon la formulation obligatoire héritée
de v4, qui reste juste :
`E[R] = P(fill) × E[R | fill] + P(no fill) × R_opportunité`, comparé **au
niveau de la décision**.

---

# Partie 10 · Le MVP · 10 jours de développement, 10 000 $

Spécification complète, exécutable telle quelle.

| Élément | Spécification |
|---|---|
| **Instruments** | Univers **point-in-time**, reconstitué chaque lundi : perps HL dont le volume médian 30 j ≥ 10 M$, avec ≥ 180 jours de bougies 4h et `maxLeverage ≥ 5`. ~19 noms aujourd'hui. Les délistés restent dans l'historique de recherche. |
| **Barre de temps** | **Décision 4h** · filtre de régime 1d · exécution 1m |
| **Données** | HL natif exclusivement : `candleSnapshot` 4h/1d, `fundingHistory` 1h, `l2Book` au moment de l'ordre (mesure du spread réel). Zéro donnée Binance. |
| **Features** (toutes causales, bougies closes uniquement) | `ret_6`, `ret_30`, `ret_180` (log) · `ATR(14)` en % · Donchian haut/bas 55 et 20 · `funding_pctile_30d` · régime `close_1d > SMA50_1d` |
| **Stratégies** | S1 tendance/cassure · S2 retour à la moyenne sur extrême · S3 positionnement funding (partie 4) |
| **Exécution** | IOC taker dans les 60 s de la clôture 4h. Stop et trailing en **ordres trigger reduce-only sur l'exchange**, jamais en mémoire du bot. Position cible + réconciliateur idempotent ; `UNKNOWN` n'est jamais `FLAT`. |
| **Sizing** | `taille = (r × équité) / distance_stop_%`, avec `r = 0,5 %` en validation. |
| **Stop** | `2,5 × ATR(14, 4h)` (S1, S3) · `2,0 × ATR` (S2) |
| **Take profit** | **Aucun target fixe.** S1/S3 : trailing Donchian(20) opposé, expiration 60 bougies. S2 : retour à la moyenne 20 bougies, expiration 12 bougies. |
| **Limites de risque** | ≤ 8 positions · risque brut ≤ 3 % de l'équité avec pénalité de corrélation (deux positions de même sens sur des actifs à corrélation 30 j > 0,7 comptent 1,7× au lieu de 2×) · perte journalière 3 % → flat + arrêt 24 h · DD 20 % → arrêt + diagnostic écrit · DD 25 % → kill |
| **Kill switch** | Dead-man côté client obligatoire (annulation + flat si absence de heartbeat > 5 min) ; `scheduleCancel` natif HL en couche supplémentaire seulement, car soumis à un seuil de volume que 10 k$ n'atteint pas. Agent wallet dédié, tentative de retrait testée et refusée, clé maître absente du serveur. |
| **Monitoring** | Trois écrans séparés, hérités de v4 partie 7 : *(1)* est-ce que ça tourne (dernier effet observable par mécanisme, rouge > 48 h) · *(2)* est-ce que ça fait ce que je crois (dérive de réconciliation, états `UNKNOWN`, friction réelle vs modélisée) · *(3)* est-ce que je gagne (equity, DD en % du seuil de kill, exposition en R). Alertes à trois niveaux. |
| **Validation** | Pré-enregistrée avant le premier run. Walk-forward, bootstrap par journée d'univers, quatre modèles de fill, seuil `e_pessimistic ≥ 0,05R` et IC95 basse > 0. |

## Les preuves exigées avant chaque palier de capital

| Passage | Preuves requises, toutes obligatoires |
|---|---|
| **→ 10 k$ (micro-live)** | Walk-forward OOS 12 mois positif sous `pessimistic` · permutation test vert · audit point-in-time vert · 14 jours de shadow live sans écart de signal entre le bot et le backtest · 7 jours testnet sans intervention · pre-live gate complet (holdout intact, retrait refusé, `UNKNOWN` reconstruit, redémarrage VPS avec position ouverte) |
| **→ 25 k$** | 3 mois live · ≥ 60 trades · `R_réalisé − R_modélisé` < 0,05R · zéro incident opérationnel sur les 4 dernières semaines · DD live < 10 % |
| **→ 50 k$** | 6 mois cumulés · ≥ 150 trades · borne basse IC95 de `e` live > 0 · Sharpe live > 0,7 · friction réelle mesurée dans les 2× du modèle |
| **→ 100 k$** | 12 mois · ≥ 300 trades · deux régimes de marché distincts couverts · `e` live dans les 0,05R de `e` OOS · capacité vérifiée (notionnel ≤ 0,3 % du volume 24 h par instrument) |

---

# Partie 11 · Roadmap par information obtenue par jour

Priorité absolue aux expériences capables de tuer vite. **Les deux tests les
plus meurtriers coûtent 4 jours au total et arrivent en premier.**

| # | Étape | Effort | Hypothèse testée | Seuil GO | Seuil KILL | Seuil PIVOT |
|---|---|---|---|---|---|---|
| **A** | Archivage de l'univers HL (4h/1d/funding, 233 perps, délistés inclus) + démarrage de la collecte forward (OI, WS trades) | **1 j** | Le substrat existe et est capturable | ≥ 800 k bougies 4h archivées, ≥ 200 instruments à ≥ 1 000 bougies (208 aujourd’hui, délistés inclus) | Impossible d'archiver | — |
| **B** | Moteur de backtest : résolution unique, 4 modèles de fill, métriques + bootstrap par journée d'univers, univers point-in-time | **2 j** | — (outillage) | Reproduit à l'octet un jeu doré écrit **avant** | — | — |
| **C** | **TEST TUEUR 1** — les 3 stratégies, paramètres standards figés et hachés d'avance, sur Research (2024-05 → 2025-08) | **1 j** | Au moins une famille directionnelle simple a un edge brut sur HL | ≥ 1 stratégie à `e_pessimistic ≥ 0,05R` sur ≥ 300 trades | **Aucune** stratégie ne passe → **K1, arrêt du projet** | 1 seule passe → portefeuille réduit ; seul S2 passe → la thèse bascule vers le retour à la moyenne |
| **D** | Permutation test + audit point-in-time par invariance de préfixe + test de latence (retards 1/5/15 min) | **1 j** | Le résultat de C n'est pas une fuite | Edge disparaît sous permutation ; features invariantes par préfixe ; survit à +15 min | Edge survit à la permutation → **fuite, retour à B** | — |
| **E** | **TEST TUEUR 2** — Walk-forward OOS sur Validation (2025-09 → 2026-05) + surface de paramètres + ventilation par régime et par semestre | **1 j** | L'edge survit hors échantillon et n'est pas un point singulier | IC95 basse > 0,03R sous `pessimistic`, edge présent sur ≥ 60 % de la surface de paramètres | IC95 basse ≤ 0 sur les trois → **K2** | Edge conditionnel à un régime → stratégie conditionnelle déclarée, pas générale |
| **F** | Exécuteur HL : SDK officiel, agent wallet, machine à états `TARGET→SUBMITTED→PARTIAL→FILLED→RECONCILED`, réconciliateur idempotent, kill switch, testnet | **2 j** | Le système sait exécuter sans se perdre | 7 j testnet sans intervention, coupure VPS avec position ouverte récupérée, `UNKNOWN` reconstruit | — | — |
| **G** | Shadow live 14 jours : signaux et ordres théoriques journalisés en temps réel, **aucun ordre envoyé** ; comparaison signal-à-signal avec le backtest | **0,5 j + 14 j calendaires** | Le bot en production produit exactement les signaux du backtest | Zéro écart de signal inexpliqué | Écarts systématiques → retour à B | — |
| **H** | Pre-live gate (liste fermée, un bloc, résultat haché) puis **micro-live 10 k$** | **1 j + 90 j** | Le R réel suit le R modélisé | `R_réalisé − R_modélisé` < 0,05R sur ≥ 60 trades | K3 ou K4 | Écart imputé à l'exécution → sonde maker/taker au niveau décision |
| **I** | Ouverture du **holdout**, une seule fois, décision de montée à 25 k$ | 0,5 j | — | Voir partie 10 | — | — |

**Total : 10 jours de développement, ~5 mois calendaires jusqu'à la décision
25 k$**, dont 90 jours de micro-live incompressibles. À comparer aux ~80 jours
pleins et ~12 mois de la v4, pour une preuve moins concluante.

**Le point le plus important de ce tableau : à la fin de l'étape C — jour 4 —
le projet sait s'il doit continuer.** v4 plaçait son premier test économique à
la phase 3, après trois phases de refactor, sur une mesure qui ne pouvait pas
tester son produit.

---

# Partie 12 · Conditions de pivot, explicites

Chaque conclusion possible a sa conséquence écrite d'avance, pour qu'aucune ne
se négocie sous pression.

| Constat | Conséquence, décidée d'avance |
|---|---|
| **OpenInterests est mauvais** | *Déjà conclu* (partie 0). Abandon de la thèse, conservation de l'instrument. |
| **Liquidation/reclaim est mauvais** | *Déjà conclu* : non testable sur HL (17 j de 5m), pire ratio friction/edge, concurrence maximale. La famille sort du plan. Réexamen possible **uniquement** si l'archive S3 (partie 2.5) fournit des mois de trades historiques. |
| **BTC seul est insuffisant** | *Déjà conclu* : le multi-instrument est dans la V1, pas en phase 6. |
| **5m est mauvais** | *Déjà conclu par les données* : 17 jours d'historique. La V1 est en 4h. |
| **Les features flow sont mauvaises** | *Déjà écarté de la V1 par non-backfillabilité*, pas par jugement. Collecté depuis J1, testable quand l'historique atteindra 6-12 mois. |
| **L'alpha brut existe mais le coût le détruit** | Détecté par l'écart entre `optimistic` et `pessimistic` à l'étape C. Réponse : passer l'entrée en maker mesuré au niveau décision, allonger la détention, élargir les stops — jamais augmenter la fréquence. |
| **Une autre famille directionnelle domine** | Le tableau de contribution marginale (partie 8) le dit instrument par instrument et stratégie par stratégie. Migration autorisée **après** une nouvelle pré-enregistration, jamais par reformulation d'une hypothèse morte. |
| **Aucune famille ne survit à l'étape C ou E** | **K1 ou K2 : arrêt du projet.** Le capital n'est pas engagé, l'archive de données reste un actif, et la conclusion « il n'y a pas d'edge directionnel simple accessible à cette échelle sur HL » est un résultat, pas un échec. |
| **Le protocole lui-même semble devoir changer** | Nouvelle version hachée du document, qui **invalide les résultats obtenus sous l'ancienne** (invariant 10). Mais contrairement à v4, **ce document n'interdit pas sa propre révision** : il exige seulement qu'elle soit datée, hachée et qu'elle rouvre les mesures concernées. |

---

# Partie 13 · Ce qu'on garde d'OpenInterests, ce qu'on jette

**Gardé et réutilisé tel quel** — l'actif réel du projet :

- Le journal haché append-only et le schéma Pydantic de décision.
- `research/prereg.py` — le pré-enregistrement, désormais réellement appelé.
- La règle de la **fonction de résolution unique** importée par le backtest et
  par le live, sans branche de mode (invariant 2).
- `intraday/replay.py::walk` + `PolicyV1` (PR #387) : **le moteur de résolution
  est bon**. Il change de politique de sortie (trailing au lieu de target fixe)
  et de barre de temps, pas de structure. La PR #387 est donc à merger.
- Les bras témoins (contrôle mécanique, bras nul) et la discipline de mesure
  contre témoin.
- `deploy/watchdog.py`, `health_check`, le smoke quotidien, les contrôles
  d'effet, `docs/CI-LIMITS.md`, le runner auto-hébergé.
- La discipline **affirmation → observable → preuve → horodatage** et
  l'invariant 10.
- Les invariants 8 (clé d'exécution ≠ clé maître) et 9 (`UNKNOWN` n'est jamais
  `FLAT`).
- Le harnais de tests et la règle « tout bug corrigé devient un test avant
  d'être corrigé ».

**Supprimé** — ~80 % du code métier :

- `detect22.py` (1 057 lignes, 8 familles, confluence 6 axes), `detect21.py`,
  `veto22.py`, `select_min_read.py`, `axis_calibration.py`.
- Le brief, le copywriter, les renderers, les cartes éditoriales,
  `SPEC-setup-card-v1.md`, le bot Telegram lecteur.
- Le panel, le comex, `PANEL-FINDINGS.md` (204 Ko), `docs/consult/` (256 Ko),
  les revues hebdomadaires à quatre voix.
- Le harvest X et toute la chaîne LLM d'alimentation.
- Le cache Binance spot 5m et les 131 sessions qui en dérivent.
- `docs/PRODUIT-ROADMAP.md` (v4), `ACCORD-PRIORI-*`, `IDEA-*`, `GALAXY-*`,
  `INTRADAY-*`, `ROUND-*`.

**Règle de coupe** : on ne conserve rien parce que ça existe. On conserve ce
qui sert **la probabilité d'arriver vite à un système directionnel rentable**.

---

# Annexe · Invariants V5

1. Zéro LLM dans le chemin de décision ou d'exécution.
2. Une seule fonction de résolution, importée par le backtest et par le live,
   sans branche conditionnelle sur le mode.
3. Toute décision publiée est immuable et hachée.
4. **Le substrat de vérité est Hyperliquid.** Toute donnée exogène doit
   démontrer sa contribution marginale pour entrer.
5. **Une feature non backfillable n'entre pas dans une stratégie.** Elle est
   collectée et attend son historique.
6. **Aucun target fixe sur une stratégie de tendance.**
7. Tout résultat est publié sous les quatre modèles de fill, et c'est
   `pessimistic` qui décide.
8. Tout résultat publie **N brut · N jours · N effectif**, et bootstrappe par
   journée d'univers.
9. `UNKNOWN` n'est jamais `FLAT`. La clé d'exécution n'est jamais la clé maître.
10. **Le protocole expérimental n'est jamais modifié pour faire passer un
    critère d'acceptation.** Une modification crée une version hachée et
    invalide les résultats antérieurs.
11. Aucune dépendance unique à GitHub Actions pour un mécanisme de
    surveillance.
12. **Aucune stratégie n'a plus de trois paramètres, et aucun n'est optimisé
    en V1.**
13. Tout bug corrigé devient un test avant d'être corrigé.
14. **Le nombre d'observations est un objectif de conception, au même titre
    que l'espérance.**
