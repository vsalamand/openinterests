# La carte des écoles de trading est-elle la bonne ?

**Ta tâche : casser une taxonomie, pas la valider poliment.** On vient
d'écrire l'inventaire des écoles de trading que notre système sait ou ne
sait pas lire. Le lecteur — un swing trader qui construit ce système —
est dubitatif, et il nomme deux absences précises. Réponds en FRANÇAIS,
position tranchée d'abord.

---

## 1. Le contexte minimal

Système de détection de setups BTC/ETH, intraday (tenue 2-8h) et swing
(2-7 jours). Détection par CODE, jamais par LLM. Cartes de prédiction
hashées à l'émission, résolues automatiquement sur bougies, résultat en
**R**. **Zéro capital** : tous les bras sont témoins, rien n'est publié.
Doctrine : le backtest est un VETO, jamais une preuve ; la validation est
forward.

Problème réel du projet : **il ne trouve aucun setup rentable**. Dans cet
état, le faux négatif (rater une famille qui marche) est l'erreur chère,
pas le faux positif.

Contrainte dure sur laquelle tout se joue : le **budget de comparaisons
multiples est partagé** entre tous les domaines. Plafond dérivé pour un
risque familial de 20 % à 5 % par test : `n ≤ log(0,80)/log(0,95)` ≈
**4 hypothèses simultanées**. 17 hypothèses ont déjà été placées sur
cette tape (58 % de chance qu'au moins une soit du bruit).

## 2. La taxonomie qu'on a écrite

| École | Ce qu'elle affirme | État chez nous |
|---|---|---|
| **Auction / Market Profile (TPO)** | Le marché cherche l'équilibre ; les extrêmes du profil rejettent, la valeur attire | partiellement couvert |
| **Orderflow** | L'agressivité des preneurs de liquidité précède le prix | le plus couvert |
| **Positionnement** | Un positionnement extrême de la foule est un carburant contrarien | effleuré |
| **Temporel** | Séances, expirations, bornes de funding structurent la volatilité | jamais testé |
| **Cross-asset** | DXY, taux, actions, corrélations | jamais testé |

## 3. Les objections du lecteur, verbatim

> *« Je suis dubitatif. Surtout les 2 dernières. Suis aussi étonné de ne
> pas voir ICT par exemple, ou tout ce qui touche aux options
> (onchain). »*

Trois objections distinctes, et il faut répondre aux trois séparément :

1. **Temporel et cross-asset ne méritent peut-être pas le rang
   d'« école ».** Notre propre amendement récent va dans ce sens pour le
   temporel : « l'open de New York est plus volatil » n'est pas un trade,
   c'est un FILTRE sur d'autres setups — donc un axe de conditionnement,
   pas une école. Est-ce le bon raisonnement ? Et s'applique-t-il aussi
   au cross-asset ?
2. **ICT / Smart Money Concepts est absent.** C'est probablement le
   vocabulaire le plus répandu chez les traders crypto de détail
   aujourd'hui (order blocks, fair value gaps, liquidity sweeps, market
   structure shift, killzones). Question franche : est-ce une ÉCOLE à
   part entière, un ré-emballage de concepts d'auction et de liquidité
   déjà couverts ailleurs, ou du folklore sans edge mesurable ? On veut
   une réponse argumentée, pas diplomatique — mais attention au biais
   inverse : le mépris pour ICT est aussi une position de tribu.
3. **Les options et l'on-chain sont absents de la carte.** On a
   pourtant les données (voir §4). Le positionnement des dealers
   (gamma, flip, max pain), le skew, la structure d'échéances : est-ce
   une école, ou une sous-partie du « positionnement » ? Et l'on-chain
   (flux d'exchanges, stablecoins, positions on-chain observables) — le
   même statut ?

## 4. Les données qu'on a DÉJÀ, quotidiennement

Ceci n'est pas une liste de souhaits : tout ce qui suit est collecté et
archivé. Réponds en fonction de ce qu'on peut réellement construire.

- **Prix/volume** : bougies 5m/1h/4h/1d/1w/1M spot et perp (Binance),
  avec la **séparation taker acheteur/vendeur** par bougie.
- **Profil de volume** : POC/VAH/VAL/HVN/LVN, désormais avec une vraie
  distribution par bins de prix (corrigé aujourd'hui — l'ancienne
  version écrasait tout le volume d'une bougie sur un seul prix).
- **Perps** : funding + son percentile 90j, open interest + percentile
  30j, delta d'OI 24h, delta taker 4h.
- **Positionnement** : ratio long/short global + percentile 30j,
  divergence top-traders vs foule, base des futures trimestriels.
- **Options (Deribit)** : IV front et 30j, **skew 7j et 30j**, **GEX à
  ±1 %**, **gamma flip**, max pain.
- **Liquidations** : zones modélisées, et surtout les **zones de
  liquidation OBSERVÉES on-chain** des comptes du top leaderboard
  Hyperliquid (positions et prix de liquidation servis par le moteur).
- **On-chain / flux** : premium Coinbase, flux nets des ETF spot,
  variation 7j des stablecoins (z-score), CVD spot 24h.
- **Carnet d'ordres** : murs de profondeur (prix, taille, persistance
  entre snapshots).
- **Smart money** : positions des comptes HL les plus rentables,
  archivées toutes les 15 minutes depuis le 2026-08-09.

Ce qu'on N'A PAS : données tick/footprint réelles, carnet complet
historisé, flux d'options en temps réel par strike, données CME.

## 5. Ce qu'on te demande

1. **La taxonomie est-elle la bonne ?** Donne LA liste que tu retiens —
   ajoute, fusionne, supprime. Justifie chaque suppression.
2. **Réponds aux trois objections** du §3 séparément, sans en esquiver
   une.
3. **Classe les écoles par edge attendu** sur BTC/ETH, horizon 2-8h et
   2-7 jours, **compte tenu des données du §4** — une école qu'on ne
   peut pas instrumenter avec ce qu'on a vaut zéro ici, même si elle est
   excellente ailleurs.
4. **Le meilleur setup non testé** : si tu ne devais nous faire tester
   qu'UNE famille précise avec ces données, laquelle, et quelle serait
   sa règle de déclenchement exacte (conditions d'entrée, invalidation,
   cible) ? Sois assez précis pour qu'on puisse l'écrire en code.
5. **Ce qui est du folklore** : nomme explicitement ce qui, dans les
   écoles ci-dessus, ne survit pas à un test honnête, pour qu'on arrête
   d'y consacrer du budget.

Termine par une **NOTE: x/5** de notre taxonomie telle qu'écrite.
