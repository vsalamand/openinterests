# Consultation — les produits swing et intraday sont-ils trop similaires ?

Tu es consulté comme expert du trading par l'équipe d'OpenInterests.
Contexte complet ci-dessous, puis les questions. Réponds en français.

## Le système en deux phrases

OpenInterests produit deux briefs de marché BTC automatisés pour un
swing trader unique, et transforme chaque plan conditionnel en "setup
card" immuable et hashée (trigger/entrée/stop/target), remplie au touch
et résolue automatiquement sur les bougies Hyperliquid — zéro capital
engagé : c'est la couche de falsification qui mesure si la lecture a un
edge avant toute exécution. Le générateur est un LLM contraint par un
état de marché déterministe (structure, flux, options, positionnement) ;
tout ce qui est calculable est calculé, jamais généré.

## Les deux produits aujourd'hui

| | Swing (BTC+ETH) | Intraday (BTC) |
|---|---|---|
| Cadence | briefs lundi/jeudi + régén. sur événement | brief 13h00 UTC, jours ouvrés (pré-New York) |
| Horizon | plusieurs jours | ~12h (expiration) |
| Déclencheurs du plan | clôture QUOTIDIENNE au-delà d'un niveau | clôture 4h au-delà d'un niveau |
| Niveaux utilisés | value area hebdo/30j, AVWAP, gamma flip, murs | les MÊMES + structure de session |
| Résolution des cartes | bougies 1h | bougies 5m |
| Friction comptée | 0,10R | 0,20R |

Les deux produits partagent : la même source d'état, le même
générateur, les mêmes classes de setup (reclaim / breakout /
structurel vs la value area), le même R:R minimum de 2, les mêmes
grades A/B/C.

## Résultats du round 1 (22 fills, clos par décision produit)

- Global : −0,55R/fill brut. Swing BTC : 13 fills mais 11 dans UN SEUL
  cluster temporel (≈3 épisodes indépendants). Intraday : 13 émises,
  **62 % de no_fill**, 5 fills, 1W-4L.
- Mode d'échec dominant : l'aller-retour — 8 des 16 pertes étaient
  passées par +0,7R avant de mourir au stop (MFE méd. +0,70R, MAE méd.
  −1,00R).
- Les 5 breakouts remplis (tous produits) sont TOUS morts au stop
  plein, tous émis en régime ranging, 4/5 sous gamma dealers positif.
- Un replay déterministe des politiques de gestion sur ces 22 fills :
  "50 % pris à +0,5R puis stop au break-even" aurait rendu +0,45R/fill
  de mieux ; aucune politique ne rend le système positif à elle seule.

## Le design du round 2 (cadre acté, détails ouverts)

Itération versionnée : plus de fenêtres de test figées — chaque carte
est estampillée de la version des règles qui l'a produite, le journal
ne redémarre jamais, les verdicts viennent du N cumulé. Entrent au
produit en v2.0 : un filtre d'émission sur les breakouts (bloqués en
ranging), et la gestion 50 % + break-even. Mesurés en parallèle sur
chaque fill : toute la famille de gestion, et le fill confirmé par
clôture 15m/5m au lieu du touch. Les règles sont exprimées en R donc
partagées entre les deux produits ; seuls les paramètres en unités de
temps diffèrent (expiration, time-stop).

## LA QUESTION (du lecteur-trader, Vincent)

**"Je pense que swing et intraday sont trop similaires."** Les deux
produits sont aujourd'hui la même stratégie à deux vitesses : mêmes
niveaux, mêmes setups, même grammaire — seuls changent l'horizon, la
bougie de confirmation et l'expiration.

Réponds en trader, pas en data scientist :

1. **Es-tu d'accord ?** Un "intraday" qui trade les niveaux du swing
   avec une expiration 12h est-il une stratégie distincte, ou juste le
   swing en accéléré (avec plus de friction et plus de bruit) ?
2. **Qu'est-ce qui rendrait l'intraday RÉELLEMENT distinct ?** Où vit
   l'edge intraday pour toi : structure de session (open NY, value area
   de la veille, IB), orderflow (CVD, absorption, sweeps de liquidité),
   événements macro intra-journée, funding/gamma intra-jour ? Quels
   setups intraday ont une vraie espérance que le swing ne capte pas ?
3. **Ressources limitées** (un builder, ~50 $/mois de budget, phase de
   construction) : garder les deux produits, les fusionner en un seul,
   ou geler l'intraday jusqu'à ce que le swing prouve quelque chose —
   ou l'inverse, prioriser l'intraday parce qu'il accumule des données
   indépendantes plus vite ?
4. **Le partage des règles en R** (même filtre, même gestion sur les
   deux produits) est-il sain, ou masque-t-il des différences réelles ?
   Le 62 % de no_fill intraday dit-il que les zones d'entrée du swing
   sont simplement trop loin pour un horizon de 12h ?

Format : position tranchée d'abord, arguments de trader ensuite, une
recommandation actionnable par question. 400 mots max. Pas de langue de
bois : si un des deux produits doit mourir ou changer de nature, dis-le.
