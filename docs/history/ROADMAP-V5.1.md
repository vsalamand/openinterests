# Machine de trading directionnel Hyperliquid · Plan d'exécution V5.1

Version 5.1, 31 août 2026. **Remplace la V5** du même jour, sur revue
destructive de Vincent (8 corrections). `docs/ROADMAP-V5.md` est conservé
non modifié comme trace d'audit — invariant 10 : une révision du protocole
crée une version, elle n'édite pas la précédente.

L'architecture générale de la V5 est conservée et n'est pas rediscutée :
abandon d'OpenInterests, Hyperliquid comme substrat de vérité, barre 4h,
multi-instrument, familles simples, kills précoces, pré-enregistrement,
résolution unique, inférence par journée, séparation recherche/exécution.

**Ce que la V5.1 corrige** — le détail est en annexe C :

1. La logique statistique était incohérente (§3, réécrit intégralement).
2. La cadence était une prémisse ; elle devient une hypothèse testée (§9).
3. S3 « funding × momentum » était une sous-stratégie de S1 ; supprimée (§5).
4. Le modèle d'entrée dépendait de bougies 1m qu'on n'a pas ; corrigé (§11).
5. L'univers point-in-time devient un artefact explicite et testable (§7.2).
6. K5 mélangeait qualité du système et allocation personnelle ; réécrit (§14).
7. Le holdout était présenté comme une preuve ; il n'en est pas une (§8.3).
8. Le portefeuille était décidé a priori ; il se découvre (§6).

**Mandat, inchangé.** Trading **directionnel** sur Hyperliquid, budget solo
limité en temps, capital et complexité. Exclus définitivement : carry
funding/basis comme stratégie, market making, arbitrage pur, yield, lending,
toute stratégie non directionnelle. Le funding entre uniquement comme
**feature directionnelle**.

---

# Partie 0 · Statut d'OpenInterests

Hypothèse abandonnée : *« le fade de liquidation intraday BTC en 5m, filtré
par une confluence à six axes, a un edge exploitable par un solo »*. Quatre
raisons, dont trois vérifiables :

1. **Non testable sur le marché tradé.** HL sert 17,4 jours de 5m (§2.1). Les
   131 sessions de preuve sont du Binance *spot*, pour un phénomène *perp*.
2. **Son test de décision ne pouvait pas tester son produit.** `flow` vaut
   toujours `None` en replay → `n_judged = 2 < MIN_JUDGEABLE = 4`
   (`detect22.py:574,607`) : aucun setup ne peut jamais être `SELECTED` en
   replay.
3. **Ratio friction/edge perdant.** 0,22R de friction à un stop de 0,6 % ;
   meilleur résultat +0,38R sur **n=7 OOS** ; résultat réaliste +0,052R.
4. **La preuve live dit l'inverse.** Produit −0,473R/trade (n=30) contre témoin
   mécanique −0,166R (n=16) ; deux axes de sélection mesurés nuisibles.

L'instrument de contrôle survit (§15). La thèse meurt.

---

# Partie 1 · Le problème économique

```
Rendement annuel ≈ N × e × r        N = trades/an · e = espérance nette (R) · r = risque/trade (% équité)
```

| Palier | Capital | Rôle |
|---|---|---|
| P0 | **10 000 $** | Calibrer l'estimateur et borner le coût d'avoir tort. Ne produit pas de revenu. |
| P1 | 25 000 $ | Première contribution réelle. |
| P2 | 50 000 $ | Le système paie son opérateur à temps partiel. |
| P3 | 100 000 $ | Objectif économique. |

**À 10 000 $, aucun système ne rembourse un jour de travail par semaine.** Le
rôle de P0 est de produire le track record qui justifie P2/P3, et de plafonner
la perte maximale à 2 500 $ (kill à −25 %). Toute décision qui optimise le
revenu à P0 contre la vitesse d'obtention de la preuve est mauvaise.

| Paramètre | Valeur | Justification |
|---|---|---|
| Risque/trade `r` | 0,5 % en validation → 1,0 % après P1 | |
| Risque brut portefeuille | ≤ 3 % de l'équité, corrélation pénalisée | `cap5` était un plafond de capacité, pas de risque |
| DD max toléré / kill | 20 % (halt + diagnostic) / **25 %** (kill) | |
| Perte journalière max | 3 % → flat + arrêt 24 h | |
| Friction modélisée | **0,067R** à 4h (vs 0,22R à 5m) | §11 |
| Coût opérationnel | ≤ 250 $/an (VPS + données publiques, zéro LLM en production) | |

**Friction, le levier gratuit** — frais HL vérifiés (taker 0,045 %, maker
0,015 %, palier de base ; funding horaire, composante d'intérêt 0,00125 %/h) :

```
friction_R = coût aller-retour (% notionnel) / distance de stop (%)
  5m, stop 0,6 % : (0,090 frais + 0,040 slippage) / 0,6            = 0,217R
  4h, stop 3,0 % : (0,090 frais + 0,020 slippage) / 3,0  = 0,037R
                 + funding 72 h × 0,00125 % = 0,090 % / 3,0 = 0,030R  → 0,067R
```

Changer de barre de temps divise la friction par plus de trois, à edge brut
égal, sans améliorer aucun signal.

| Configuration | N/an | e | R/an | @ r=0,5 % | @ r=1 % |
|---|---|---|---|---|---|
| OpenInterests, **meilleur chiffre jamais produit** | 36 | +0,38R | 13,7R | 6,8 % | 13,7 % |
| OpenInterests, cas réaliste | 36 | +0,05R | 1,8R | 0,9 % | 1,8 % |
| Cible V5.1, prudente | 200 | +0,10R | 20R | 10 % | 20 % |
| Cible V5.1, centrale | 350 | +0,12R | 42R | 21 % | 42 % |

Même en supposant vrai le meilleur chiffre d'OpenInterests, sa cadence le
plafonnait sous 14 %/an. **Le problème n'a jamais été l'espérance.**

---

# Partie 2 · Substrat de données, vérifié le 2026-08-31

Mesuré contre `api.hyperliquid.xyz`, pas lu dans une documentation. Données
brutes : `docs/v5/hl-census-2026-08-31.json`.

## 2.1 Rétention : fenêtre glissante de ~5 000 bougies, non paginable

`candleSnapshot` retourne toujours une fenêtre **finissant maintenant**. Une
fenêtre ancienne explicite renvoie **zéro ligne**.

| Intervalle | Bougies | Profondeur |
|---|---|---|
| 1m / 5m | 5 099 / 5 020 | **3,5 j / 17,4 j** |
| 15m / 1h | 5 007 / 5 002 | 52 j / **209 j** |
| 4h / 1d | 5 001 / 1 601 | **833 j (2,28 an)** / depuis 2022-04 |

- Une stratégie 5m ou 1m sur données HL natives **ne peut pas être
  recherchée**. Elle ne peut qu'être collectée en avant.
- **La fenêtre 4h recule d'un jour par jour** : ~1 060 bougies perdues
  définitivement par jour d'attente. L'archivage est l'étape A.

## 2.2 Univers sans biais du survivant, disponible gratuitement

233 perps dont **56 `isDelisted`**, et **les délistés servent toujours leur
historique complet** (vérifié 10/10 : MKR 5 663 bougies 4h, FTM 2022-12 →
2025-01).

| Population | Perps | Bougies 4h |
|---|---|---|
| Univers total (délistés inclus) | 233 | **826 871** |
| dont délistés | 56 | 165 631 |
| Vivants ≥ 1 M$/24 h | 69 | 259 228 |
| Vivants ≥ 10 M$/24 h **et** ≥ 180 j | **19** | **74 028** |

## 2.3 Backfillable ou non — la ligne qui range les hypothèses

| Donnée | Profondeur | Verdict |
|---|---|---|
| OHLCV 4h / 1d | 2,3 ans / 4 ans | **Vérité de référence** |
| Funding horaire (`fundingHistory`) | **≥ 2023-05**, paginable | **Feature validable dès maintenant** |
| OHLCV 1h | 209 j | Backfillable, court |
| OHLCV 5m / 1m | 17 j / 3,5 j | **Inutilisable en recherche** |
| Open interest, carnet L2, funding cross-venue | **instantané seulement** | Forward-only |
| Bande de trades (`recentTrades`) | **10 trades ≈ 7 s** | Inutilisable ; WS `trades` forward-only |

> **Invariant : une feature non backfillable n'entre pas dans une stratégie de
> la V1.** Elle est collectée dès J1 et devient candidate quand son propre
> historique atteint la puissance requise.

Cela range CVD, OI-delta, carnet et carte de liquidation en « collecter
maintenant, tester en 2027 ». Ce n'est pas un jugement de valeur, c'est un
calendrier de données.

## 2.4 Piste non vérifiée, hors chemin critique

L'archive S3 `hyperliquid-archive` (requester-pays) contiendrait des snapshots
L2/trades. **Non vérifiée** (pas de credentials AWS). Si elle existe et couvre
des mois, elle rouvre la recherche order-flow. Test d'une heure, à placer hors
chemin critique.

---

# Partie 3 · Ce que le substrat permet réellement de démontrer

**Correction n°1.** La V5 confondait trois seuils de nature différente et
fixait une borne d'IC95 inatteignable avec les données disponibles. Cette
partie est réécrite intégralement et **contraint tout le reste du document**.

## 3.1 L'unité d'inférence est la journée de portefeuille

Les trades se groupent par jour à travers des perps corrélés : le même jour,
dix instruments cassent ensemble. Bootstrapper des trades ou même des
« sessions-instrument » recrée ce clustering.

**Décision : toute inférence décisionnelle porte sur la série des R
journaliers du portefeuille.** L'agrégation quotidienne *est* la correction de
clustering — il n'y a plus d'effet de plan (`DEFF`) à supposer. L'espérance
par trade `e` reste publiée, mais comme **statistique descriptive**, jamais
comme métrique de décision.

Pour une série journalière de Sharpe annualisé `SR` sur `T` années :

```
t ≈ SR × √T        →        SR_min = z / √T
```

## 3.2 Ce que chaque fenêtre peut démontrer — les chiffres

| Fenêtre | Jours | T (an) | SR min pour t>1,645 | pour t>2,0 | Bonferroni 4 hyp. (z=2,24) |
|---|---|---|---|---|---|
| Research 2024-05-20 → 2025-08-31 | 468 | 1,28 | **1,45** | 1,77 | 1,98 |
| Validation 2025-09-01 → 2026-05-31 | 272 | 0,74 | **1,91** | 2,32 | 2,60 |
| Holdout 2026-06-01 → 2026-08-31 | 91 | 0,25 | **3,30** | 4,01 | 4,49 |
| Total historique disponible | 833 | 2,28 | **1,09** | 1,32 | 1,48 |

**Temps nécessaire pour atteindre la conviction (t>2,0) sur une stratégie
gelée**, en fonction du Sharpe vrai :

| SR vrai | 0,5 | 0,7 | **1,0** | 1,3 | 1,5 | 2,0 |
|---|---|---|---|---|---|---|
| Années de données gelées | 16,0 | 8,2 | **4,0** | 2,4 | 1,8 | 1,0 |

## 3.3 Les trois seuils, désormais distincts

| Niveau | Question posée | Fenêtre | Test | Ce qu'il conclut |
|---|---|---|---|---|
| **N1 · Découverte / continuation** | Peut-on **réfuter** que cette hypothèse porte un edge économiquement intéressant ? | Research (1,28 an) | Borne **haute** 90 % de `e` **< 0,05R** → réfutée. Sinon on continue. | **Ne démontre rien.** Élimine seulement. |
| **N2 · Validation** | Le résultat est-il **cohérent** hors de la fenêtre d'exploration ? | Validation + holdout + walk-forward glissant | Signe conservé, magnitude ≥ 50 % de l'in-sample, cohérent sur ≥ 2 des 3 sous-périodes semestrielles, surface de paramètres positive sur ≥ 60 % | **Non-dégradation.** Pas une preuve d'edge. |
| **N3 · Conviction statistique** | L'edge est-il établi ? | Historique **+ forward gelé cumulés** | `t > 2,0` sur la série journalière, avec correction de Bonferroni sur le nombre d'hypothèses réellement testées | **Preuve.** Arrive **après** le passage en live, pas avant. |

**Pourquoi N1 fonctionne à faible N alors que la démonstration ne fonctionne
pas.** À `N_eff = 300`, `SE ≈ 0,058R` : on ne peut pas prouver que `e > 0,03`,
mais on peut affirmer avec 90 % de confiance que `e < 0,05R` dès que
l'observation tombe sous `−0,024R`. **La réfutation est bien moins coûteuse en
échantillon que la démonstration** — c'est ce qui rend un kill au jour 4
possible et un GO au jour 4 impossible.

| N_eff | SE | Réfutée (borne haute 90 % < 0,05R) si `e` observé < |
|---|---|---|
| 150 | 0,082 | −0,055R |
| 300 | 0,058 | −0,024R |
| 600 | 0,041 | −0,002R |
| 1 000 | 0,032 | +0,009R |

## 3.4 Le fait le plus dur du document

La conviction statistique **n'est pas atteignable avant le live**. À `SR = 1,0`
il faut 4 ans de données gelées ; on en a 2,28, dont 1,28 sera déjà regardée.

> **La décision de passer en live ne peut donc pas être une décision de
> preuve. C'est une décision de pari sous perte bornée.**

Ce qui la rend rationnelle, et ces quatre conditions sont cumulatives :

- **(a)** l'hypothèse a survécu à N1 (non réfutée) et à N2 (non dégradée) ;
- **(b)** son mécanisme est documenté **hors** du crypto, donc n'a pas été
  découvert dans ces données ;
- **(c)** l'économie est viable à l'**estimation ponctuelle**, pas seulement à
  la borne haute ;
- **(d)** le coût maximal d'avoir tort est **plafonné et pré-écrit** : 25 % de
  10 000 $ = **2 500 $**.

C'est le renversement le plus important par rapport à la v4, qui cherchait une
preuve avant d'engager et n'en aurait jamais obtenu, ni en 2 jours ni en 5 ans.

**Corollaire opérationnel : le live est le principal accumulateur
d'échantillon hors échantillon.** Chaque journée live gelée ajoute une
observation à N3. C'est une raison de plus de passer en live tôt, petit, et
gelé.

## 3.5 L'espérance par trade, en descriptif

Conservée pour la lecture économique (`Rendement ≈ N × e × r`) et pour les
comparaisons entre hypothèses, jamais pour décider. À σ = 1R :

| `e` visé | N_eff requis (borne basse IC95 > 0,03R) | N brut à DEFF 2,5 |
|---|---|---|
| 0,08R | 1 082 | 2 706 |
| 0,10R | 552 | 1 381 |
| 0,12R | 334 | 835 |
| 0,15R | 188 | 470 |

La fenêtre research contient **33 927 bougies 4h réelles** (§9.1) ; selon le
temps en position et la durée moyenne, cela produit **entre ~85 et ~1 400
trades**. **Le seuil `e ≥ 0,08R` de la V5, avec sa borne basse à 0,03R,
demandait ~2 700 trades : il était hors d'atteinte et il est retiré.**

## 3.6 Tests multiples et budget de regards

Quatre hypothèses déclarées (§5) → correction de Bonferroni à z = 2,24. Tout
résultat est publié **en brut et corrigé** ; une hypothèse qui ne survit qu'en
brut est **indéterminée**, jamais **acceptée**.

**Le vrai risque de surapprentissage ici n'est pas l'ajustement de paramètres —
il n'y en a aucun (§5) — c'est le nombre de fois où le chercheur regarde.**
D'où un mécanisme que la V5 n'avait pas :

> **Budget de regards : trois lectures de la fenêtre research pour tout le
> projet.** Chaque lecture est datée, hachée et journalisée avant d'être
> effectuée. Une quatrième lecture est autorisée mais incrémente le compteur de
> tests multiples et durcit le seuil en conséquence. Le registre publie **aussi
> les hypothèses mortes**.

---

# Partie 4 · Cartographie des familles directionnelles · rappel

Notation pour un solo, 10-100 k$, sans colocation, sur données HL natives.
Inchangée depuis la V5.

| Famille | Alpha | Concur. (5=peu) | Demi-vie | Fréq. | Données | Latence | Coût exéc. | Anti-overfit | Valid. OOS | **/45** |
|---|---|---|---|---|---|---|---|---|---|---|
| **Trend / TSMOM 4h-1d** | 5 | 3 | 5 | 4 | 5 | 5 | 5 | 5 | 5 | **42** |
| **Cassure / expansion de vol.** | 4 | 3 | 4 | 4 | 5 | 5 | 5 | 4 | 5 | **39** |
| **Momentum cross-sectionnel** | 4 | 3 | 4 | 5 | 5 | 5 | 5 | 4 | 4 | **39** |
| **Mean reversion sur extrême** | 3 | 3 | 4 | 4 | 5 | 5 | 5 | 3 | 5 | **37** |
| **Funding / positionnement** | 3 | 4 | 3 | 3 | 4 | 5 | 5 | 3 | 4 | **34** |
| Régime / event | 3 | 4 | 3 | 2 | 4 | 5 | 4 | 2 | 2 | 29 |
| OI / squeeze / deleveraging | 4 | 3 | 3 | 3 | **1** | 4 | 4 | 2 | **1** | 25 |
| Cross-asset lead/lag | 2 | 1 | 1 | 4 | 3 | 1 | 3 | 2 | 3 | 20 |
| Order-flow / CVD | 3 | 1 | 2 | 4 | **1** | 1 | 2 | 2 | **1** | 17 |
| **Liquidation / sweep / reclaim 5m** | 3 | **1** | 2 | 3 | **1** | 1 | **1** | 1 | **1** | **14** |

Le fade de liquidation 5m arrive dernier par des faits : concurrence maximale
(terrain des market makers HL), 17 jours de données de recherche, latence
critique, friction ≈ edge. C'est la famille qu'OpenInterests avait choisie.

---

# Partie 5 · Les quatre hypothèses candidates

**Correction n°3.** La S3 de la V5 — `funding_pctile_30d < 10` **et**
`ret_30 > 0` — était mal spécifiée : le second terme **est** le filtre de
momentum de S1. Ses trades auraient été un sous-ensemble du régime de S1, sa
contribution marginale quasi nulle par construction, et l'ensemble aurait
mesuré « S1 conditionnée au funding », c'est-à-dire une **feature**, pas une
famille. **Elle est supprimée.**

## 5.1 Comparaison des candidates

| | **H1 · TSMOM / cassure** | **H2 · Reversal court terme** | **H3 · Momentum cross-sectionnel** | **H4 · Fade de funding extrême** |
|---|---|---|---|---|
| **Mécanisme** | Persistance des rendements sous flux de levier ; les liquidations amplifient dans le sens du mouvement | Sur-réaction et liquidation forcée : un mouvement de 3+ ATR en 24 h est majoritairement de la contrainte, pas de l'information | Rotation du capital et dispersion entre instruments ; le classement relatif porte une information que le signe absolu n'a pas | Le funding est le **prix de l'encombrement** ; un extrême marque une capitulation de positionnement, le côté encombré se fait liquider |
| **Prime documentée hors crypto** | **Forte** — momentum time-series, multi-classes, 30+ ans (Moskowitz-Ooi-Pedersen et sa littérature) | Moyenne — reversal court terme, documenté en actions et en crypto | **Forte et distincte de H1** — momentum cross-sectionnel est une prime séparée, corrélée mais non identique | **Faible en littérature**, forte en mécanisme crypto (pas d'équivalent hors dérivés perpétuels) |
| **Degrés de liberté** | 3 (D_in=55, D_out=20, ATR×2,5) | 3 (z=3, lookback=6, sortie=20) | 3 (lookback=30, quantile=20 %, rebalance=6) | 3 (pctile=95/5, fenêtre=30 j, détention=12) |
| **Corrélation attendue avec H1** | — | **négative** | **+0,5 à +0,7** | **faible à négative** |
| **Cadence attendue** | moyenne, **irrégulière** (événementielle) | élevée | **élevée et régulière** (rebalance programmé) | **faible** (les extrêmes sont rares) |
| **Backfillable** | oui | oui | oui | **oui** (`fundingHistory` ≥ 2023-05) |
| **Contribution marginale attendue** | référence | **forte** (diversification par opposition de mécanisme) | **moyenne**, mais **achète de la cadence**, ce qui est la contrainte n°1 (§9) | **inconnue** — c'est précisément l'objet du test |
| **Prior** | élevé | moyen | moyen-élevé | **explicitement bas** |

## 5.2 Les spécifications

Aucune hypothèse n'a plus de trois paramètres, **tous pris à des valeurs
standard de la littérature, aucun optimisé en V1**.

**H1 · Tendance / cassure.** Entrée : clôture 4h au-delà du plus haut (bas) des
55 bougies précédentes **et** `ret_180` de même signe. Sortie : trailing
Donchian(20) opposé, stop initial 2,5×ATR(14), expiration 60 bougies.
**Aucun target fixe** — un target tronque la queue droite qui fait vivre un
trend-follower ; c'est une correction directe de la géométrie 2:1 d'OpenInterests.

**H2 · Reversal court terme.** Entrée : `ret_6 < −3 × ATR%` (long) **et**
régime journalier haussier (`close_1d > SMA50_1d`) ; symétrique en short.
Sortie : moyenne 20 bougies, stop 2,0×ATR(14), expiration 12 bougies. C'est
l'intuition « capitulation fade » d'OpenInterests, déplacée sur la barre où
elle est mesurable et où sa friction est divisée par trois.

**H3 · Momentum cross-sectionnel, conditionné au régime — et strictement
directionnel.** Classement de l'univers par `ret_30`. Régime haussier
(BTC `close_1d > SMA50_1d`) → détenir **long** le quintile supérieur
uniquement. Régime baissier → détenir **short** le quintile inférieur
uniquement. Régime neutre → flat. Rebalance toutes les 6 bougies (1 jour).
Stop 2,5×ATR par position.

> **Le portefeuille n'est jamais dollar-neutre.** Un livre long/short équilibré
> serait non directionnel et sortirait du mandat. La conditionnalité au régime
> est ce qui garde H3 dans le mandat, et elle est non négociable.

**H4 · Fade de funding extrême, sans filtre de momentum.** Entrée :
`funding_pctile_30d > 95` (les longs paient lourdement) → **short** ;
`< 5` → **long**. Sortie : 12 bougies ou stop 2,5×ATR.

## 5.3 Pourquoi H4 est conservée malgré un prior bas

Trois raisons, et aucune n'est l'intuition :

1. **C'est la seule hypothèse dont la variable centrale est un observable de
   positionnement et non de prix.** H1, H2 et H3 sont trois lectures de la même
   série de prix ; leurs corrélations résiduelles seront non nulles quoi qu'on
   fasse. H4 est la seule qui puisse être orthogonale par nature.
2. **C'est le banc d'essai du programme de positionnement.** OI, carnet et
   order-flow sont collectés dès J1 mais non testables avant 2027 (§2.3). Si la
   seule variable de positionnement **déjà backfillable** ne porte rien, cela
   abaisse fortement le prior de tout ce programme — information de grande
   valeur pour 0 jour de travail supplémentaire, puisqu'elle utilise le même
   moteur.
3. **Son coût marginal est nul.** Même univers, même moteur, même résolution.

**Son test d'alpha marginal, pré-enregistré :** H4 n'est **acceptée** que si
elle apporte `ΔSR > 0` au portefeuille **après** H1, H2, H3, avec intervalle
publié — et non parce que son résultat isolé est positif. Si sa cadence est
inférieure à 30 trades/an sur l'univers, elle est déclarée **indéterminée**
(jamais rejetée) et **le funding est rétrogradé au rang de feature candidate**,
testée en conditionneur de H1/H2/H3 par contribution marginale.

## 5.4 Le funding comme feature candidate, en parallèle

Indépendamment de H4, `funding_pctile_30d` est testée comme **conditionneur**
de chaque hypothèse retenue : `ΔSR` du portefeuille avec et sans le filtre.
C'est le format que Vincent propose et il est correct — il sépare « le funding
porte-t-il un signal autonome » (H4) de « le funding améliore-t-il un signal de
prix » (feature), deux questions différentes que la S3 de la V5 confondait.

## 5.5 Exclusions explicites de la V1

Toute feature non backfillable (CVD, OI-delta, carnet, carte de liquidation) ;
toute barre sous 1h ; toute couche de sélection à score multi-axes ; tout LLM
dans le chemin de décision ; tout paramètre obtenu par balayage.

---

# Partie 6 · Le portefeuille se découvre, il ne se décrète pas

**Correction n°8.** La V5 posait « un portefeuille de trois » comme conclusion.
La V5.1 pose **quatre hypothèses** et fait du portefeuille un **résultat de
mesure**.

## 6.1 Le protocole, dans l'ordre

1. **Chacune seule.** Batterie complète par hypothèse : SR, `e`, médiane,
   variance, hit rate, payoff, profit factor, max DD, pire jour, pire semaine,
   plus longue série perdante, distribution complète des R, ventilation par
   régime / semestre / instrument. Plus les compteurs de cadence (§9).
2. **Addition séquentielle gloutonne**, ordonnée par SR autonome. À chaque
   ajout on publie : **ΔSR, ΔR/an, Δ max DD, Δ N effectif, Δ concentration**,
   et la corrélation de la série journalière de la candidate avec le
   portefeuille courant.
3. **Leave-one-out** sur le portefeuille complet, pour confirmer que chaque
   membre gagne sa place dans les deux sens de lecture.
4. **Même procédure pour les instruments** : addition séquentielle et
   leave-one-out, avec `ΔR` et `Δ max DD` par instrument. Un instrument qui
   n'apporte que de la corrélation sort.
5. **Trois verdicts, jamais deux** (conservé de la v4) : **acceptée**
   (`ΔSR` positif, intervalle corrigé compatible), **rejetée** (`ΔSR` négatif
   au-delà d'un seuil pré-déclaré), **indéterminée** (intervalle trop large —
   n'entre pas en production, n'est pas supprimée).

## 6.2 La clause anti-surapprentissage de sélection — obligatoire

Choisir 3 hypothèses sur 4 et 15 instruments sur 19 **est un ajustement**, avec
beaucoup de degrés de liberté cachés. Donc :

- La sélection se fait **une seule fois, sur research**, puis elle est **gelée
  et hachée** avant de toucher la validation.
- Sur validation on rapporte **systématiquement deux portefeuilles** : le
  portefeuille **a priori** (les 4 hypothèses, les 19 instruments, poids de
  risque égaux) et le portefeuille **sélectionné**.
- **L'écart entre les deux sur validation est l'estimation directe de la prime
  de sélection**, c'est-à-dire du surapprentissage de la sélection elle-même.
- **Si le portefeuille sélectionné ne bat pas le portefeuille a priori sur
  validation, c'est le portefeuille A PRIORI qui part en live.** Sans
  discussion : la sélection n'aura pas démontré sa valeur.

---

# Partie 7 · Collecte et univers point-in-time

## 7.1 Trois processus, sur le VPS, append-only, sans dépendance à GitHub Actions

1. **`archive_candles`** — quotidien 06:00 UTC. Les 233 perps (délistés
   inclus), 4h et 1d complets, 1h en complément. JSONL append-only, déduplique
   par `(coin, interval, t)`, **ne réécrit jamais une bougie existante**.
   Première tâche du projet, avant toute recherche.
2. **`archive_funding`** — quotidien. `fundingHistory` paginé sur tout
   l'univers, backfill initial complet jusqu'à 2023-05.
3. **`archive_forward`** — horaire. `metaAndAssetCtxs` (OI, funding, volume,
   mark), `predictedFundings` (funding cross-venue), et le flux WebSocket
   `trades` de l'univers restreint. **Ces données n'entrent dans aucune
   stratégie V1** ; elles existent pour que la question order-flow soit
   testable dans 6-12 mois au lieu de jamais.

## 7.2 `universe_membership` — l'artefact explicite

**Correction n°5.** L'univers est un artefact versionné, pas une fonction
implicite. Une ligne par `(semaine, coin)`, écrite par
`research/universe.py::universe_membership(t, coin)` :

```jsonc
{
  "week_start":            "2025-03-03",   // lundi UTC ; l'univers est figé pour la semaine
  "coin":                  "SOL",
  "included":              true,
  "reason":                "ok",           // ou: vol_below_floor | history_short |
                                           //     listed_after_t | delisted_before_t |
                                           //     leverage_below_floor
  "vol_med_30d_usd":       612000000,      // médiane des volumes quotidiens sur les 30 j
                                           // PRÉCÉDANT t, reconstruite depuis les bougies 4h
                                           // (somme de v*close par jour) — point-in-time
  "bars_4h_available_at_t": 3120,          // bougies CLOSES à t, jamais le total d'aujourd'hui
  "first_bar_t":           "2024-05-20",   // borné par la fenêtre de rétention pour un vivant
  "last_bar_t":            null,           // dernière bougie servie si délisté
  "delisted":              false,
  "delisted_at":           null,           // = last_bar_t, approximation assumée
  "max_leverage_at_t":     20,             // CONTAMINÉ : valeur d'aujourd'hui (§7.3)
  "px_at_t":               142.11,
  "rank_vol_at_t":         3,
  "source_asof":           "2026-08-31T06:00:00Z",
  "code_sha":              "…"             // commit qui a produit la ligne
}
```

**Règles de construction, non négociables :**

- L'appartenance à la semaine `w` n'utilise **que** des bougies closes avant
  `w`. Le volume est **reconstruit** depuis les bougies (`v × close`), jamais
  lu dans `metaAndAssetCtxs` d'aujourd'hui.
- Un instrument délisté **est dans l'univers pour toutes les semaines où il
  qualifiait**, et en sort à `delisted_at`. C'est ce qui supprime le biais du
  survivant.
- Un instrument listé après `t` en est absent, même s'il domine aujourd'hui.
- **Test bloquant `test_universe_uses_no_future_information`** : calculer
  l'appartenance à `t` sur le jeu complet doit donner **le même octet** que la
  calculer sur le jeu tronqué à `t`. C'est le test d'invariance par préfixe
  appliqué à l'univers.
- **Test bloquant `test_universe_is_stable_under_replay`** : deux
  reconstructions à des dates de wall-clock différentes doivent donner le même
  fichier pour les semaines passées.

## 7.3 Une contamination connue, déclarée plutôt que cachée

`max_leverage` **n'est pas disponible historiquement** : seule la valeur
courante est servie. Deux conséquences, écrites d'avance :

- Le champ `max_leverage_at_t` porte la valeur d'aujourd'hui et est
  **marqué contaminé** dans le schéma.
- **Le filtre de levier est désactivé pour la sélection historique**, et une
  analyse de sensibilité est publiée (résultat avec et sans le filtre). S'il
  change le verdict, le verdict est déclaré fragile.

Même traitement pour toute future variable dont le point-in-time est
indisponible : on ne la supprime pas et on ne fait pas semblant — **on la
déclare, on la neutralise, on mesure sa sensibilité**.

---

# Partie 8 · Architecture de recherche

```
RESEARCH → BACKTEST → WALK-FORWARD/OOS → PAPER → SHADOW LIVE → MICRO-LIVE → LIVE
```

## 8.1 Découpe, gelée avant le premier run, par le temps

| Ensemble | Fenêtre | T | Usage |
|---|---|---|---|
| Research | 2024-05-20 → 2025-08-31 | 1,28 an | Exploration, budget de 3 regards (§3.6) |
| Validation | 2025-09-01 → 2026-05-31 | 0,74 an | Cohérence d'une hypothèse pré-enregistrée |
| Holdout scellé | 2026-06-01 → 2026-08-31 | 0,25 an | Validité et dégradation (§8.3) |
| Délistés | intégralité | — | Présents dans les trois, correction du survivant |

Verrouillage **technique** (conservé de la v4) : trois répertoires, le chargeur
de recherche **ne peut pas** lire `holdout/` (chemin absent de sa
configuration, test qui vérifie que la lecture échoue), checksum journalisé au
gel et revérifié au pre-live gate.

## 8.2 Walk-forward glissant, en complément du découpage fixe

Puisque **aucun paramètre n'est ajusté**, une découpe train/test ne protège pas
contre l'ajustement de paramètres — elle protège contre l'itération du
chercheur. Le walk-forward apporte donc autre chose : de la **stabilité
temporelle**. Fenêtres de test glissantes de 6 mois sur les 2,28 ans, pas de
ré-estimation (il n'y a rien à ré-estimer), et on lit la **dispersion** des
résultats entre fenêtres. Une hypothèse dont le SR varie de +2,0 à −1,0 selon
la fenêtre n'est pas la même chose qu'une hypothèse stable à +0,8.

## 8.3 Le holdout · ce qu'il peut et ne peut pas conclure

**Correction n°7.** Le holdout fait 91 jours, soit 0,25 an. Il faudrait un
Sharpe vrai de **3,30** pour y atteindre `t > 1,645`.

> **Le holdout ne peut pas démontrer un edge. Il n'est pas et ne sera jamais
> présenté comme une preuve.** Le nombre de bougies (546 par instrument) ne
> change rien : c'est le nombre de **journées** qui porte l'information, et il
> y en a 91.

Ce qu'il **peut** faire, et c'est pourquoi il est conservé :

1. **Réfuter une casse grossière.** Un résultat fortement négatif sur 91 jours
   est informatif même sans significativité.
2. **Mesurer la dégradation.** Estimation ponctuelle non biaisée, comparée à
   research. Un ratio OOS/IS < 0,3 est un signal d'alarme même sans IC.
3. **Test de validité (type A).** Le pipeline produit-il les mêmes signaux sur
   des données jamais touchées ? Cela attrape la fuite et la dérive
   d'implémentation, qui sont les défauts les plus probables.

**Et surtout : le holdout se renouvelle en avant.** Toute journée postérieure à
la date de gel est de la donnée jamais regardée. **Le shadow live et le
micro-live sont donc le véritable accumulateur hors échantillon**, et le
holdout scellé de 3 mois n'est qu'un contrôle de validité avant de les lancer.

## 8.4 Ce qui est conservé de la v4, tel quel

Journal haché append-only ; pré-enregistrement (`research/prereg.py`, désormais
réellement appelé) ; **fonction de résolution unique** importée par le backtest
et par le live sans branche de mode ; bras témoins ; reproductibilité par hash
de commit + hash de politique ; invariant 10.

## 8.5 Ce qui est supprimé

Panel, comex, brief, cartes éditoriales, harvest X, confluence à six axes, veto
par famille, les 131 sessions Binance spot, `PANEL-FINDINGS.md`,
`docs/consult/`.

---

# Partie 9 · La cadence est une hypothèse testée, pas une prémisse

**Correction n°2.** La V5 supposait 300-500 trades/an. C'était une prémisse non
mesurée — exactement le défaut reproché à la v4.

## 9.1 L'ordre de grandeur réellement possible

```
N_trades ≈ bougies × temps_en_position / durée_moyenne_en_bougies
```

**Et l'univers de la fenêtre research n'est pas celui d'aujourd'hui.** Sur les
19 instruments qui qualifient au 2026-08-31, **9 n'existaient pas** pendant la
fenêtre research : seuls 10 la couvrent entièrement (BTC, ETH, SOL, XRP, SUI,
kPEPE, LINK, NEAR, TAO, ENA), et HYPE 269 j, FARTCOIN 254 j, TRUMP 225 j,
ZEC 134 j, PUMP 52 j, XMR 30 j, XPL 9 j, LIT et SKR **0 jour**.

| | Bougies 4h dans la fenêtre research |
|---|---|
| Borne haute théorique (19 × 468 j) | 53 352 |
| **Réel, univers d'aujourd'hui projeté en arrière** | **33 927** (−36 %) |

| Durée moyenne | = jours | TIM 15 % | TIM 30 % | TIM 50 % |
|---|---|---|---|---|
| 12 bougies | 2 | 424 | 848 | 1 414 |
| 30 bougies | 5 | 170 | 339 | 565 |
| 60 bougies | 10 | **85** | 170 | 283 |

L'enveloppe va de **~85 à ~1 400 trades** sur 1,28 an, **soit un facteur 17**,
et **son plancher est sous la barre économique de 170 trades/an** (§9.3).
Aucun des deux paramètres n'est connu avant l'étape C. **Toute affirmation de
cadence avant cette mesure est une supposition, et la V5 en faisait une.**

**Conséquence directe sur l'univers de recherche, et elle est structurelle :**
l'univers point-in-time de 2024-2025 contient des instruments qui sont
aujourd'hui **délistés ou devenus illiquides**, et exclut ceux listés depuis.
Construire la recherche sur les 19 noms d'aujourd'hui serait **exactement le
biais du survivant que §2.2 permet d'éviter**. `universe_membership` doit donc
être reconstruit à partir des **233 perps, délistés inclus**, et l'univers
research sera différent — probablement plus grand, certainement pas le même.
C'est aussi ce qui rend PIVOT 1 plus probable qu'il n'y paraît.

## 9.2 Bloc de mesure obligatoire à l'étape C

Publié pour **chaque hypothèse seule**, puis pour le portefeuille :

| Mesure | Détail |
|---|---|
| Trades / an | brut, et annualisé sur la fenêtre |
| Trades / instrument / an | table complète, 19 lignes |
| Trades / hypothèse / an | table complète, 4 lignes |
| **N brut** | nombre de trades |
| **N jours** | journées calendaires de la fenêtre |
| **N jours actifs** | journées avec au moins une position ouverte — c'est lui qui porte la puissance (§3.1) |
| **N effectif** | `N_jours_actifs` corrigé de l'autocorrélation de la série journalière |
| Durée moyenne et médiane des positions | en bougies et en jours |
| Temps en position (TIM) | % de bougies-instrument avec position ouverte |
| **Concentration** | trades par jour : moyenne, médiane, max, part des trades dans les 10 % de journées les plus chargées (HHI) |
| Contribution marginale par instrument | `ΔR` et `Δ max DD` en ajout séquentiel et en leave-one-out |

## 9.3 Seuils de cadence, avec échelle de pivot avant le kill

Barre économique, dérivée de §1 : à `e = 0,12R` et `r = 1 %`, il faut
**≥ 170 trades/an** pour atteindre 20 %/an. Barre statistique : il faut
**≥ 120 jours actifs/an** pour que la série journalière porte quelque chose.

| Constat à l'étape C | Décision, écrite d'avance |
|---|---|
| Portefeuille ≥ 170 trades/an **et** ≥ 120 jours actifs/an | **GO** — cadence suffisante |
| Entre 100 et 170 trades/an | **PIVOT 1** : élargir l'univers au seuil ≥ 1 M$/24 h (69 perps, 259 228 bougies 4h). Coût : 0,5 j. Re-mesurer. |
| Toujours < 170 après PIVOT 1 | **PIVOT 2** : ajouter la barre 1h pour H2 et H4 (209 j d'historique seulement — la fenêtre research y devient courte, ce qui est déclaré). Coût : 0,5 j. Re-mesurer. |
| < 100 trades/an après les deux pivots | **KILL K6** — le substrat ne produit pas la cadence qu'une économie viable exige, quelles que soient les espérances |

**Note honnête sur PIVOT 1 :** élargir à 69 perps multiplie N brut mais **pas
N effectif dans la même proportion** — les perps ajoutés sont plus corrélés
aux majors et moins liquides. Le gain réel se lit sur `N effectif` et sur la
contribution marginale par instrument, jamais sur `N brut`. Un pivot qui
n'améliore que `N brut` est un pivot refusé.

---

# Partie 10 · Les biais · le test falsifiant le moins cher d'abord

| Biais | Test falsifiant le moins cher | Coût | Étape |
|---|---|---|---|
| **Touch-fill** | **Résolu par conception** : entrées au marché à l'ouverture de la bougie suivante, aucun ordre au repos à l'entrée (§11) | 0 | Conception |
| **Adverse selection** | Corollaire. Sur les sorties, on suppose toujours le pire ordre intrabar | 0 | Conception |
| **Maker vs taker** | V1 = 100 % taker, seul cas sans biais de sélection de fill. Le maker n'est comparé qu'après le GO, **au niveau de la décision** : `E[R] = P(fill)·E[R\|fill] + P(no fill)·R_opportunité` | 1 j | Après GO |
| **Frais** | Constante vérifiée ; tout résultat publié à 1× **et 2×** friction | 0 | Toujours |
| **Slippage / impact** | Notionnel ≤ 0,3 % du volume 24 h de l'instrument ; mesuré réellement dès le shadow (mid décision vs prix de fill) | 0,5 j | Shadow |
| **Latence** | Rejouer avec un retard de 1, 5 et 15 minutes. Si l'edge survit à +15 min, la latence est un non-sujet | 0,5 j | Étape D |
| **Binance spot vs HL perp** | **Résolu par conception** : substrat HL, zéro donnée Binance en V1 | 0 | Conception |
| **Look-ahead** | **Invariance par préfixe** : sur 200 barres tirées au hasard, recalculer chaque feature sur la série tronquée à `t` et exiger l'égalité à l'octet | 0,5 j | Étape D |
| **Survivorship** | **Résolu par les données** : les 56 délistés sont inclus. Résultat publié avec et sans eux | 0,2 j | Étape C |
| **Sélection d'instruments** | `universe_membership` point-in-time (§7.2) + comparaison à l'univers figé d'aujourd'hui : l'écart mesure le biais | 0,5 j | Étape C |
| **Corrélation / clustering** | **Résolu par l'unité d'inférence** : agrégation journalière du portefeuille (§3.1) | 0 | Conception |
| **Tests multiples** | 4 hypothèses hachées d'avance, budget de 3 regards, résultats bruts **et** Bonferroni | 0 | Toujours |
| **Overfitting de paramètres** | Aucun paramètre ajusté. Surface de paramètres : si l'edge n'existe qu'au point choisi, il n'existe pas | 0,5 j | Étape E |
| **Overfitting de sélection** | **Portefeuille a priori vs sélectionné sur validation** (§6.2) — l'écart *est* l'estimation du surapprentissage | 0,2 j | Étape E |
| **Régime de marché** | Ventilation par année et par régime (BTC vs SMA200 journalière) | 0,3 j | Étape E |
| **Microstructure** | HL a changé de barème et de profondeur depuis 2024 : résultat par semestre | 0,2 j | Étape E |
| **Faible N** | Traité en amont par le design (§9) et en aval par la doctrine de décision (§3.4) | — | Partout |
| **Sélection post-hoc** | Pré-enregistrement horodaté et haché ; le registre publie **aussi les hypothèses mortes** | 0 | Toujours |
| **Fuite / lookahead protocolaire** | Permutation : mélanger les labels de rendement futur en conservant la distribution des setups, exiger la disparition de l'edge | 0,5 j | Étape D |

Quatre de ces biais — touch-fill, substrat, clustering, adverse selection — sont
**résolus à coût nul par un choix de conception** plutôt que corrigés par
instrumentation. C'est la thèse du document : la conception élimine plus de
biais que l'instrumentation n'en corrige.

---

# Partie 11 · Exécution et modèle de fill

**Correction n°4.** La V5 définissait l'entrée comme « l'ouverture de la bougie
1m suivante » alors que HL ne sert que 3,5 jours de 1m. Incohérence réelle.

## 11.1 La décision

**Option A retenue pour le backtest, option B en calibration forward.**

- **Backtest : l'entrée s'exécute à l'OUVERTURE de la bougie 4h qui suit la
  bougie de signal.** L'ouverture 4h *est* le prix à la frontière de barre,
  c'est-à-dire quelques secondes après le signal. **Aucune donnée 1m n'est
  requise, et l'hypothèse n'est pas plus optimiste** — elle est simplement
  exprimée dans la seule granularité que l'historique possède.
- Le seul écart entre ce prix et la réalité est le **slippage entre l'ouverture
  4h et le fill effectif 30-60 s plus tard**. C'est une **constante mesurée en
  avant**, pas supposée : dès le shadow, chaque décision journalise le mid, le
  carnet L2 au moment de l'ordre, et le prix de fill.
- **La collecte 1m démarre à J1** (`archive_forward`) et ne sert **à rien en
  V1**. Elle existe pour qu'en 2027 le raffinement intrabar soit testable.

**La V1 ne dépend donc d'aucune donnée historique que nous ne possédons pas.**

## 11.2 Hypothèse d'exécution, délibérément pessimiste

- Entrée : ouverture de la bougie 4h suivante × `(1 ± slippage)`.
- Prior de slippage : `max(demi-spread mesuré, 0,02 %)`. Mesuré au 2026-08-31 :
  BTC affiche 1 tick de spread sur 78 159 $, soit **0,0013 %** — sur les
  majors, le slippage est dominé par les frais, pas par le spread. Sur un perp
  à 5 M$/jour il faut compter 5 à 20 bp, et c'est **par instrument** que la
  constante doit être calibrée.
- Sortie stop/trailing : au prix du stop **+ 0,05 %** (un stop se déclenche
  dans le sens du mouvement, donc toujours défavorable).
- **Règle intrabar pessimiste** : si le stop et une sortie favorable sont tous
  deux touchés dans la même bougie 4h, **le stop l'emporte toujours**.
- Funding facturé heure par heure sur la durée réelle de détention.

## 11.3 Quatre modèles, et c'est le pessimiste qui décide

| Modèle | Description | Rôle |
|---|---|---|
| `optimistic` | fill à la clôture du signal, sans slippage | Borne haute, **jamais décisionnelle** |
| `realistic` | ouverture 4h suivante + slippage prior | Référence |
| `pessimistic` | ouverture + 0,05 %, stops + 0,10 %, frais ×2 | **Le modèle qui décide** |
| `delayed` | exécution retardée de 15 minutes | Sensibilité à la latence |

Une hypothèse positive seulement sous `realistic` est **rejetée**.

---

# Partie 12 · Le MVP · 10 jours de développement, 10 000 $

| Élément | Spécification |
|---|---|
| **Instruments** | `universe_membership` point-in-time (§7.2), figé le lundi : volume médian 30 j ≥ 10 M$, ≥ 180 j de bougies 4h closes à `t`. ~19 noms aujourd'hui ; **l'univers de la fenêtre research est différent et se reconstruit sur les 233 perps, délistés inclus** (§9.1). |
| **Barre de temps** | **Décision 4h** · filtre de régime 1d · exécution à la frontière de barre |
| **Données** | HL natif exclusivement : `candleSnapshot` 4h/1d, `fundingHistory` 1h, `l2Book` au moment de l'ordre. Zéro donnée Binance. |
| **Features** (causales, bougies closes) | `ret_6`, `ret_30`, `ret_180` · `ATR(14)` en % · Donchian 55 / 20 · `funding_pctile_30d` · régime `close_1d > SMA50_1d` · rang cross-sectionnel de `ret_30` |
| **Hypothèses** | H1 tendance/cassure · H2 reversal · H3 momentum cross-sectionnel conditionné au régime · H4 fade de funding extrême (§5) |
| **Portefeuille** | **découvert à l'étape C/E** (§6), jamais décrété. Défaut de repli : portefeuille a priori, 4 hypothèses à poids de risque égaux |
| **Exécution** | IOC taker à la frontière de bougie 4h. Stop et trailing en **ordres trigger reduce-only sur l'exchange**, jamais en mémoire du bot. Position cible + réconciliateur idempotent. `UNKNOWN` n'est jamais `FLAT` |
| **Sizing** | `taille = (r × équité) / distance_stop_%`, `r = 0,5 %` en validation |
| **Stop** | 2,5×ATR(14) (H1, H3, H4) · 2,0×ATR (H2) |
| **Take profit** | **Aucun target fixe.** H1 : trailing Donchian(20), expiration 60 bougies. H2 : moyenne 20 bougies, expiration 12. H3 : rebalance. H4 : 12 bougies |
| **Limites de risque** | ≤ 8 positions · risque brut ≤ 3 % de l'équité avec pénalité de corrélation (deux positions de même sens sur des actifs à corrélation 30 j > 0,7 comptent 1,7× au lieu de 2×) · perte journalière 3 % → flat + arrêt 24 h · DD 20 % → arrêt + diagnostic · DD 25 % → kill |
| **Kill switch** | Dead-man **côté client obligatoire** (annulation + flat si heartbeat absent > 5 min). `scheduleCancel` natif seulement en couche supplémentaire — il est soumis à un seuil de volume que 10 k$ n'atteint pas. Agent wallet dédié, tentative de retrait testée **et refusée**, clé maître absente du serveur |
| **Monitoring** | Trois écrans séparés : *(1)* est-ce que ça tourne (dernier effet observable par mécanisme, rouge > 48 h) · *(2)* est-ce que ça fait ce que je crois (dérive de réconciliation, `UNKNOWN`, friction réelle vs modélisée) · *(3)* est-ce que je gagne (equity, DD en % du seuil de kill, exposition en R) |

## 12.1 Les preuves exigées à chaque palier de capital

| Passage | Preuves, toutes obligatoires |
|---|---|
| **→ 10 k$** | N1 non réfuté · N2 non dégradé · cadence ≥ seuils §9.3 · permutation verte · invariance de préfixe verte · 14 j de shadow sans écart de signal · 7 j testnet sans intervention · pre-live gate complet (holdout intact, retrait refusé, `UNKNOWN` reconstruit, redémarrage VPS avec position ouverte) |
| **→ 25 k$** | 3 mois live · ≥ 60 trades · `R_réalisé − R_modélisé` < 0,05R · zéro incident opérationnel sur 4 semaines · DD live < 10 % |
| **→ 50 k$** | 6 mois cumulés · ≥ 150 trades · SR live ponctuel > 0,7 · friction réelle dans les 2× du modèle |
| **→ 100 k$** | 12 mois · ≥ 300 trades · deux régimes couverts · `t > 2,0` sur la série journalière **cumulée historique + live** (premier moment où N3 devient atteignable) · capacité vérifiée (notionnel ≤ 0,3 % du volume 24 h) |

---

# Partie 13 · Roadmap par information obtenue par jour

| # | Étape | Effort | Hypothèse testée | GO | KILL | PIVOT |
|---|---|---|---|---|---|---|
| **A** | Archivage HL (4h/1d/funding, 233 perps, délistés inclus) + démarrage collecte forward (OI, L2, WS trades, 1m) | **1 j** | Le substrat existe et est capturable | ≥ 800 k bougies 4h archivées, ≥ 200 instruments à ≥ 1 000 bougies | Archivage impossible | — |
| **B** | Moteur : `universe_membership`, résolution unique, 4 modèles de fill, batterie de métriques, série journalière de portefeuille | **2 j** | — (outillage) | Reproduit à l'octet un jeu doré écrit **avant** ; tests d'invariance de préfixe verts | — | — |
| **C** | **TEST TUEUR 1** — les 4 hypothèses seules sur research, paramètres hachés d'avance. **Bloc de cadence obligatoire (§9.2)**. Regard n°1 sur 3 | **1 j** | (i) une famille simple porte un edge sur HL ; (ii) la cadence est économiquement suffisante | ≥ 1 hypothèse non réfutée à N1 **et** cadence ≥ §9.3 | **K1** : les 4 réfutées à N1 · **K6** : cadence < 100/an après les 2 pivots | Cadence 100-170 → PIVOT 1 puis 2 (§9.3). Seule H2 survit → la thèse bascule vers le reversal |
| **D** | Permutation + invariance de préfixe + sensibilité à la latence (1/5/15 min) | **1 j** | Le résultat de C n'est pas une fuite | Edge disparaît sous permutation ; features invariantes ; survit à +15 min | Edge survit à la permutation → **fuite, retour à B** | — |
| **E** | **TEST TUEUR 2** — découverte du portefeuille (§6) sur research, gel, puis validation + holdout + walk-forward glissant + surface de paramètres. Regards n°2 et 3 | **1 j** | Le résultat est cohérent hors fenêtre d'exploration | N2 franchi : signe conservé, magnitude ≥ 50 % de l'IS, ≥ 2/3 des semestres, ≥ 60 % de la surface | **K2** : dégradation totale (signe inversé ou magnitude < 20 %) | Portefeuille sélectionné ≤ portefeuille a priori → **on part avec l'a priori** (§6.2) |
| **F** | Exécuteur HL : SDK, agent wallet, machine à états `TARGET→SUBMITTED→PARTIAL→FILLED→RECONCILED`, réconciliateur idempotent, kill switch, testnet | **2 j** | Le système sait exécuter sans se perdre | 7 j testnet sans intervention · coupure VPS avec position ouverte récupérée · `UNKNOWN` reconstruit | — | — |
| **G** | Shadow live 14 j : signaux et ordres théoriques journalisés en temps réel, **aucun ordre envoyé** ; comparaison signal à signal avec le backtest ; **calibration du slippage par instrument** (§11.1) | **0,5 j + 14 j** | Le bot en production produit exactement les signaux du backtest | Zéro écart de signal inexpliqué | Écarts systématiques → retour à B | — |
| **H** | Pre-live gate (liste fermée, un bloc, résultat haché) puis **micro-live 10 k$**, 90 jours | **1 j + 90 j** | Le R réel suit le R modélisé | `R_réalisé − R_modélisé` < 0,05R sur ≥ 60 trades | **K3** (dérive) ou **K4** (DD > 25 %) | Écart imputé à l'exécution → sonde maker/taker au niveau décision |

**Total : 10 jours de développement, ~5 mois calendaires jusqu'à la décision
25 k$**, dont 90 jours de micro-live incompressibles.

**Au jour 4 — fin de l'étape C — le projet sait s'il doit continuer**, sur deux
axes indépendants : l'edge (N1) et la cadence (§9.3). La v4 plaçait son premier
test économique après trois phases de refactor, sur une mesure qui ne pouvait
pas tester son produit.

---

# Partie 14 · Kills et pivots

## 14.1 Les kills

| Code | Condition | Quand |
|---|---|---|
| **K1** | Les 4 hypothèses réfutées à N1 (borne haute 90 % de `e` < 0,05R) | Étape C, jour 4 |
| **K2** | Dégradation totale à N2 : signe inversé ou magnitude < 20 % de l'in-sample sur toutes les survivantes | Étape E, jour 6 |
| **K3** | En shadow ou micro-live : `R_réalisé − R_modélisé` > 0,10R sur ≥ 60 trades, sans cause identifiée et corrigée | Étapes G/H |
| **K4** | Drawdown live > 25 % de l'équité | Live |
| **K5** | **Critère économique à l'échelle** — voir §14.2 | 12 mois après le premier ordre |
| **K6** | Cadence < 100 trades/an après PIVOT 1 et PIVOT 2 | Étape C |

## 14.2 K5, réécrit · un critère économique, pas une décision d'allocation

**Correction n°6.** La V5 disait « P1 25 k$ non atteint → kill », ce qui
mélangeait la qualité du système et la décision personnelle de Vincent
d'allouer du capital. Un système excellent pouvait y mourir d'un choix
patrimonial, et un système médiocre y survivre d'un choix inverse.

Trois nombres sont **pré-enregistrés par Vincent avant le premier backtest**
(annexe B) :

- `C_max` — le capital maximum qu'il est prêt à allouer à ce système si la
  preuve est faite ;
- `J` — les jours-opérateur par an que le système consomme en régime
  stationnaire (à mesurer, plafond déclaré) ;
- `V` — la valeur d'une journée de son temps.

**K5 se déclenche si, après 12 mois de fonctionnement live gelé, l'une des
trois conditions suivantes est vraie :**

- **(a)** le profit net réalisé sur 12 mois ne couvre pas le coût opérationnel
  (le système ne paie pas son VPS) ; **ou**
- **(b)** le Sharpe live à 12 mois, en estimation ponctuelle, est **< 0,5** ;
  **ou**
- **(c)** le rendement annuel réalisé, **extrapolé à `C_max`**, reste inférieur
  à `J × V + coût opérationnel`.

Le point (c) est le vrai critère : **le système doit payer le temps qu'il
consomme, au capital que Vincent est réellement prêt à engager.** Ordres de
grandeur :

| `C_max` | `J` × `V` + opex | Rendement net annuel minimal |
|---|---|---|
| 50 000 $ | 15 j × 400 € + 250 $ | **12,5 %/an** |
| 50 000 $ | 20 j × 500 € + 250 $ | **20,5 %/an** |
| 100 000 $ | 15 j × 400 € + 250 $ | **6,2 %/an** |
| 100 000 $ | 20 j × 500 € + 250 $ | **10,2 %/an** |
| 200 000 $ | 20 j × 500 € + 250 $ | **5,1 %/an** |

Lecture : **la barre économique dépend beaucoup plus de `C_max` que de la
qualité du système.** À 50 k$ il faut 12 à 20 %/an ; à 200 k$, 5 % suffisent.
C'est pourquoi `C_max` doit être déclaré **avant** de voir un résultat — sinon
il sera choisi après coup pour valider ce qu'on a trouvé.

## 14.3 Les pivots, décidés d'avance

| Constat | Conséquence |
|---|---|
| **OpenInterests est mauvais** | *Déjà conclu* (§0). La thèse meurt, l'instrument survit |
| **Liquidation/reclaim est mauvais** | *Déjà conclu* : non testable (17 j de 5m), pire ratio friction/edge, concurrence maximale. Réexamen **uniquement** si l'archive S3 (§2.4) fournit des mois de trades |
| **BTC seul est insuffisant** | *Déjà conclu* : multi-instrument en V1 |
| **5m est mauvais** | *Déjà conclu par les données* : 17 jours d'historique |
| **Les features flow sont mauvaises** | *Écarté de la V1 par non-backfillabilité*, pas par jugement. Collecté depuis J1 |
| **La cadence est insuffisante** | PIVOT 1 (univers ≥ 1 M$) puis PIVOT 2 (barre 1h), puis K6 (§9.3) |
| **H4 ne porte rien** | Le funding est rétrogradé au rang de **feature candidate** (§5.4), et le prior de tout le programme positionnement (OI, order-flow) baisse d'autant |
| **Alpha brut présent mais coût le détruit** | Détecté par l'écart `optimistic`/`pessimistic` à l'étape C. Réponse : maker mesuré au niveau décision, détention plus longue, stops plus larges — **jamais augmenter la fréquence** |
| **Le portefeuille sélectionné ne bat pas l'a priori** | On part avec l'**a priori** (§6.2) |
| **Une autre famille domine** | Le tableau de contribution marginale le dit. Migration après **nouvelle** pré-enregistration, jamais par reformulation d'une hypothèse morte |
| **Aucune hypothèse ne survit** | K1 ou K2 : arrêt. L'archive de données reste un actif, et « il n'y a pas d'edge directionnel simple accessible à cette échelle sur HL » **est un résultat** |
| **Le protocole doit changer** | Nouvelle version hachée, qui invalide les résultats obtenus sous l'ancienne. **Ce document n'interdit pas sa propre révision** — il exige qu'elle soit datée, hachée, et qu'elle rouvre les mesures concernées |

---

# Partie 15 · Ce qu'on garde d'OpenInterests, ce qu'on jette

**Gardé** — l'actif réel : journal haché append-only et schéma de décision ·
`research/prereg.py` · la règle de la **fonction de résolution unique**
importée par le backtest et le live sans branche de mode · `replay.py::walk`
+ `PolicyV1` (PR #387 — le moteur de résolution est bon, seules sa politique de
sortie et sa barre changent ; **PR à merger**) · les bras témoins ·
`deploy/watchdog.py`, `health_check`, smoke quotidien, contrôles d'effet,
`CI-LIMITS.md`, runner auto-hébergé · la discipline **affirmation → observable
→ preuve → horodatage** · les invariants 8, 9, 10 · le harnais de tests et la
règle « tout bug corrigé devient un test avant d'être corrigé ».

**Supprimé** — ~80 % du code métier : `detect22.py` (1 057 lignes),
`detect21.py`, `veto22.py`, `select_min_read.py`, `axis_calibration.py` · le
brief, le copywriter, les renderers, les cartes, le bot Telegram lecteur · le
panel, le comex, `PANEL-FINDINGS.md`, `docs/consult/`, les revues à quatre
voix · le harvest X · le cache Binance spot 5m et les 131 sessions ·
`PRODUIT-ROADMAP.md` (v4), `ACCORD-PRIORI-*`, `IDEA-*`, `GALAXY-*`,
`INTRADAY-*`, `ROUND-*`.

**Règle de coupe** : on ne conserve rien parce que ça existe.

---

# Annexe A · Invariants V5.1

1. Zéro LLM dans le chemin de décision ou d'exécution.
2. Une seule fonction de résolution, importée par le backtest et par le live,
   sans branche conditionnelle sur le mode.
3. Toute décision publiée est immuable et hachée.
4. **Le substrat de vérité est Hyperliquid.** Toute donnée exogène doit
   démontrer sa contribution marginale pour entrer.
5. **Une feature non backfillable n'entre pas dans une stratégie.**
6. **L'unité d'inférence décisionnelle est la journée de portefeuille.**
   L'espérance par trade est descriptive.
7. **Aucun target fixe sur une stratégie de tendance.**
8. Tout résultat est publié sous les quatre modèles de fill ; `pessimistic`
   décide.
9. Tout résultat publie **N brut · N jours · N jours actifs · N effectif**.
10. **Le protocole n'est jamais modifié pour faire passer un critère.** Une
    modification crée une version hachée et invalide les résultats antérieurs.
11. Aucune dépendance unique à GitHub Actions pour un mécanisme de surveillance.
12. **Aucune hypothèse n'a plus de trois paramètres, et aucun n'est optimisé
    en V1.**
13. Tout bug corrigé devient un test avant d'être corrigé.
14. **Le nombre d'observations est un objectif de conception**, au même titre
    que l'espérance.
15. **Le portefeuille est un résultat de mesure, pas une décision de départ.**
16. **Une contamination point-in-time connue est déclarée, neutralisée, et sa
    sensibilité publiée** — jamais cachée ni silencieusement acceptée.
17. `UNKNOWN` n'est jamais `FLAT`. La clé d'exécution n'est jamais la clé
    maître.

---

# Annexe B · Décisions à pré-enregistrer avant le premier backtest

Rien de ce qui suit ne peut être décidé après avoir vu un résultat. Chaque
ligne est datée, hachée et journalisée dans le registre de pré-enregistrement
**avant** l'étape C.

| # | Décision | Qui tranche |
|---|---|---|
| 1 | Les 4 hypothèses, avec paramètres exacts **et signe attendu** (le signe est ce qui rend le permutation test et le pré-enregistrement falsifiables) | Claude Code, validé par Vincent |
| 2 | Les seuils N1 / N2 / N3 et leurs formules (§3.3) | Claude Code |
| 3 | Les seuils de cadence et l'échelle PIVOT 1 / PIVOT 2 / K6 (§9.3) | Claude Code |
| 4 | Le budget de regards et sa règle de comptage (§3.6) | Claude Code |
| 5 | Les trois fenêtres research / validation / holdout, hachées | Claude Code |
| 6 | Le modèle de fill `pessimistic`, chiffré (§11.2) | Claude Code |
| 7 | La règle de découverte du portefeuille **et** la clause « a priori bat sélectionné » (§6.2) | Claude Code |
| 8 | Le seuil chiffré de **rejet** en contribution marginale (`ΔSR` négatif au-delà de quoi ?) — non fixé dans ce document, à écrire | Claude Code |
| 9 | **`C_max`** — capital maximum réellement allouable si la preuve est faite | **Vincent** |
| 10 | **`V`** — valeur d'une journée de son temps | **Vincent** |
| 11 | **`J`** — plafond de jours-opérateur par an acceptable en régime stationnaire | **Vincent** |
| 12 | L'arbitrage des deux incohérences internes de l'annexe D (D-1 plafond de positions, D-2 friction par trade) | **Vincent** |

Sans les lignes 9 à 11, **K5 n'est pas calculable** et le projet n'a pas de
critère d'arrêt économique. Elles sont donc bloquantes pour l'étape C.

---

# Annexe C · Ce qui change par rapport à la V5

| # | V5 | V5.1 |
|---|---|---|
| 1 | `e ≥ 0,08R` avec borne basse IC95 > 0,03R comme seuil unique | **Trois seuils distincts** (N1 réfutation / N2 cohérence / N3 conviction), unité d'inférence = journée de portefeuille, `t = SR·√T`, tables de puissance chiffrées. Le seuil V5 demandait ~2 700 trades : **retiré comme inatteignable** |
| 1b | *(absent)* | **§3.4 : la décision de passer en live est un pari sous perte bornée, pas une preuve** — et le live devient le principal accumulateur hors échantillon |
| 1c | *(absent)* | **Budget de 3 regards** sur research, la vraie protection quand aucun paramètre n'est ajusté |
| 2 | « 300-500 trades/an » posé en prémisse | **Enveloppe calculée : 130 à 2 200 trades** selon TIM et durée. Bloc de mesure obligatoire de 11 grandeurs à l'étape C, avec échelle PIVOT 1 → PIVOT 2 → **K6** |
| 3 | S3 = `funding_pctile < 10` **et** `ret_30 > 0` | **Supprimée** (contient le filtre de momentum de H1). Remplacée par **H3 momentum cross-sectionnel conditionné au régime** (directionnel, jamais dollar-neutre) et **H4 fade de funding extrême pur**, prior explicitement bas, avec son test d'alpha marginal. Le funding est **aussi** testé comme feature candidate |
| 4 | Entrée « à l'ouverture de la bougie 1m suivante » (3,5 j d'historique) | **Entrée à l'ouverture de la bougie 4h suivante** — même instant, granularité disponible. Le 1m est collecté en avant et ne sert pas en V1. Slippage **mesuré** en shadow, par instrument |
| 5 | « univers point-in-time » énoncé comme règle | **Artefact `universe_membership` spécifié**, 14 champs, volume reconstruit depuis les bougies, deux tests bloquants d'invariance, **contamination `max_leverage` déclarée et neutralisée** |
| 6 | K5 = « 25 k$ non atteint → kill » | **K5 = critère économique à l'échelle** : le système doit payer le temps qu'il consomme à `C_max`. Trois nombres pré-enregistrés par Vincent |
| 7 | Holdout présenté comme décision GO | **Le holdout ne peut pas démontrer un edge** (il faudrait SR ≥ 3,30). Il sert à réfuter une casse, mesurer la dégradation, et valider le pipeline. Le vrai OOS est le forward |
| 8 | « portefeuille de trois » posé a priori | **Le portefeuille se découvre** : 4 hypothèses, addition séquentielle + leave-one-out, trois verdicts, et la clause « si le sélectionné ne bat pas l'a priori sur validation, on part avec l'a priori » |
| 2b | « 53 352 bougies dans research » | **33 927 réelles (−36 %)** : 9 des 19 instruments d'aujourd'hui n'existaient pas dans la fenêtre research. L'univers research doit être **reconstruit sur les 233 perps délistés inclus**, faute de quoi on réintroduit le biais du survivant que §2.2 permet d'éviter |
| — | 14 invariants | **17 invariants** (ajout : unité d'inférence, portefeuille découvert, contamination déclarée) |

---

# Annexe D · Contradictions restantes, non résolues

Elles sont écrites ici plutôt que lissées. Les deux premières demandent un
arbitrage de Vincent avant l'étape B.

**D-1 · Deux plafonds de risque qui ne peuvent pas coexister.** §12 fixe
« ≤ 8 positions » **et** « risque brut ≤ 3 % » avec `r = 0,5 %`. À 0,5 % par
position, le plafond de 3 % sature à **6 positions** : le plafond de 8 n'est
jamais atteint et n'existe donc pas. Pire, la contrainte mordante refusera des
signaux et **réduira la cadence mesurée en §9** d'une façon qui dépend d'un
paramètre de risque, pas du marché. À trancher : `r = 0,375 %` (8 positions
atteignables), ou risque brut à 4 %, ou plafond de positions supprimé. **Non
tranché.**

**D-2 · La friction est écrite en constante alors qu'elle doit être par
trade.** §1 dérive 0,067R d'un stop supposé à 3 %. Mais le stop est
`2,5 × ATR(14)`, qui vaut ~2 % sur BTC calme et ~7 % sur un altcoin volatil :
la friction réelle varie de **0,03R à 0,11R** selon l'instrument et le régime.
Une constante unique sur-taxe les stops larges et sous-taxe les stops serrés —
**c'est exactement l'objection que Vincent avait faite à OpenInterests le
2026-08-09**, et la V5.1 la réintroduit par commodité. Correction requise :
`friction_R = coût_% / distance_stop_%` calculée **par trade**, la constante
n'étant qu'une ligne de lecture. **Non corrigé dans le texte ci-dessus.**

**D-3 · Le budget de regards est probablement irréaliste.** Les étapes C et E
en consomment 3 sur 3, dès le jour 6. Un bug d'outillage découvert après C —
quasi certain — obligerait à re-tourner sans budget. Règle proposée, imparfaite :
un re-run consécutif à un **test rouge daté antérieurement au re-run** ne
consomme pas de regard ; un re-run consécutif à un résultat décevant en
consomme un. La distinction repose sur la chronologie du journal, pas sur la
bonne foi. **À arbitrer.**

**D-4 · Le `t` de conviction mélange des données regardées et non regardées.**
§12.1 exige `t > 2,0` sur « historique + live cumulés ». Or research aura été
regardé jusqu'à 3 fois. Additionner les deux dans un même `t` est
statistiquement discutable. Résolution proposée : **N3 ne se calcule que sur
les données jamais utilisées pour décider** — validation + holdout + forward.
Conséquence : à SR = 1,0, la conviction arrive ~4 ans après le gel, pas 4 ans
après 2024. **Cela allonge le calendrier de N3 et n'est pas répercuté dans
§12.1.**

**D-5 · H3 peut être un doublon de H1.** La corrélation attendue est +0,5 à
+0,7 ; si elle sort à 0,85, le portefeuille perd un tiers de la diversification
qu'il suppose. Le protocole §6 le détectera, mais la planification à 4
hypothèses suppose qu'elles diversifient. **Risque assumé, pas résolu.**

**D-6 · H3 et la lettre du mandat.** Une position dans le quintile relatif
supérieur dépend en partie de la **dispersion** entre instruments, pas
seulement de la direction. La conditionnalité au régime la garde
directionnelle en exposition nette, mais la zone grise existe. **À arbitrer
par Vincent.**

**D-8 · L'univers research n'est pas connu, et la cadence plancher est sous la
barre.** §9.1 : l'univers point-in-time de 2024-2025 doit être reconstruit sur
les 233 perps et sera différent des 19 d'aujourd'hui. Tant qu'il ne l'est pas,
le chiffre de 33 927 bougies est lui-même une **borne basse projetée**, et le
plancher de l'enveloppe de cadence (~85 trades/an) est **sous** la barre
économique de 170. Le risque que l'étape C déclenche PIVOT 1 est donc élevé,
et il faut le budgéter (0,5 j) plutôt que le découvrir.

**D-7 · L'étape B à 2 jours est probablement sous-estimée.** Elle doit livrer
`universe_membership` point-in-time avec ses deux tests d'invariance, quatre
modèles de fill, la résolution intrabar pessimiste, la série journalière de
portefeuille, la batterie complète, le bootstrap, la pénalité de corrélation et
le walk-forward. Facteur d'erreur probable : **1,5 à 2×**. Le total « 10 jours »
est donc plutôt 12-14.

---

# Annexe E · Hypothèses qui restent non vérifiées

Aucune n'est bloquante pour démarrer, toutes sont à mesurer et non à supposer.

| # | Hypothèse | Statut | Où elle se vérifie |
|---|---|---|---|
| E-1 | **σ ≈ 1R par trade** | Supposé. Toute la table §3.5 en dépend | Étape C, mesuré |
| E-2 | **La littérature TSMOM transfère aux perps crypto 2024-2026** | **Le prior le plus important du document**, et il est extérieur aux données | Étapes C et E |
| E-3 | Corrélations attendues entre H1-H4 | Supposées | Étape C |
| E-4 | Temps en position et durée moyenne | Inconnus — facteur 17 sur la cadence | Étape C |
| E-5 | **`v` des bougies HL est en unités de base** (utilisé pour reconstruire le volume USD point-in-time) | **Non vérifié** — s'il est en quote ou en contrats, tout le filtre d'univers est faux | **Étape A, 10 minutes** |
| E-6 | `fundingHistory` sans trous sur toute la fenêtre | Non vérifié | Étape A |
| E-7 | Les délistés continueront de servir leur historique | Vérifié 10/10 **à un instant t**. Rien ne garantit l'absence de purge future — **l'archivage de J1 est aussi l'assurance contre ce risque** | Étape A |
| E-8 | `max_leverage` est le **seul** champ non point-in-time | Non vérifié (tick size, paliers de marge peuvent l'être aussi) | Étape B |
| E-9 | Slippage réel par instrument | Prior de `max(demi-spread, 0,02 %)` ; mesurable seulement en avant | Étape G |
| E-10 | Archive S3 `hyperliquid-archive` | Non vérifiée, pas de credentials AWS | Test d'1 h, hors chemin critique |
| E-11 | Le seuil de volume de `scheduleCancel` (dead man's switch natif) | Documenté comme existant, valeur non vérifiée. **Le dead-man côté client est obligatoire de toute façon** | Étape F |

