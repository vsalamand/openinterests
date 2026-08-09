# À noter, TOUR 3 (final) : les deux plans produits re-amendés

Tour 3 d'une boucle d'itération. Les plans intègrent maintenant DEUX
tours de vos constats. Re-note : `NOTE: x/5` par plan, arguments
courts, et UNIQUEMENT les améliorations restantes qui changeraient ta
note (si ta note est ≥4 et qu'il ne reste que du polish, dis-le).
Barème : 5 = prêt à lancer tel quel, vrai potentiel d'edge ; 3 =
lançable avec lacunes ; <3 = ne pas lancer.

## Contexte (rappel minimal)

Cartes falsifiables résolues sur bougies, zéro capital. Round 1 : 22
fills, −0,55R/fill, pathologie aller-retour + cassures en range.
Journal versionné, arrêts automatiques par version, contre-exemples
internes systématiques (bras témoin, politiques virtuelles).

---

# PLAN 1 — Swing 2.2 (BTC+ETH, conditionnel multi-jours)

1. **Filtre d'émission** : pas de cassure en range (Kaufman-ER) ;
   carte filtrée au bras témoin ; revue pré-enregistrée à N=30 témoin
   (garder/tuer).
2. **Entrée** : première clôture 15m au-delà du trigger après la
   clôture quotidienne (00:00 UTC Binance spot) qui arme le plan.
3. **Garde ATR à l'émission** : stop à plus de 1,5×ATR(14) → pas de
   carte (niveau structurel intradable en pratique).
4. **Stop initial** : touch de l'invalidation.
5. **BE seul** : stop à entrée +0,1R (BE net de friction) sur clôture
   15m ≥ entrée +1R. Critère de mort pré-enregistré à N=30 fills
   (R coûté par le BE vs R sauvé, via le contrefactuel journalisé) ;
   repli pré-nommé = partiel à +1R. Signe + IC descriptif, taille
   d'effet détectable affichée — pas de langage de verdict sous N=30.
6. **Time-scratch ACTIF à 48h** : aucune clôture 15m ≥ +0,5R depuis le
   fill → sortie au marché. Grille 48/72/96h et seuils +0,4R/+0,5R
   mesurés en virtuel.
7. **Re-trigger : bras témoin d'abord** — ses 20 premiers
   déclenchements sont virtuels ; il n'entre au produit que s'il est
   EV-positif, avec son critère de mort propre (R par plan < R par
   carte seule → mort). Interdit si le régime est passé en range
   depuis le parent. Id de plan partagé, R par plan journalisé.
8. **Caps d'exposition corrélée** : max UN plan actif par direction
   par actif ; ETH au bras témoin SYSTÉMATIQUEMENT tant que la
   corrélation BTC/ETH 20 périodes dépasse 0,85 ; résultats ETH
   non-décisionnels avant 20 fills BTC ; arrêt −15R lu par actif.
9. Cible : touch. Expiration 5 jours. R:R ≥ 2 net. Set virtuel complet
   sur chaque fill (contrefactuel, p_dip, partiels, stop ATR,
   variantes de scratch).

# PLAN 2 — Intraday 2.0 (BTC seul, session, décorrélé)

Niveaux de session uniquement (VA hebdo/AVWAP/gamma interdits comme
triggers, rejet par gate d'intégrité). Détection par le code ; LLM =
récit du brief 13h00 ; check $0 à 14:30.

**GATE DE LANCEMENT (durci)** : replay déterministe des détecteurs
sur l'historique 5m Binance avec split in-sample/out-of-sample ;
acceptation = ≥3 setups/semaine, signe d'expectancy stable et
cohérent sur la grille de sensibilité (sweep 0,03–0,08 %, fenêtre
30–60 min, retest 0,05–0,15 %, volume 1,2–2,0×), en OOS ; le CVD a
une définition exacte (source, fenêtre, normalisation) et passe une
ablation avec/sans avant de conditionner quoi que ce soit ; le
routeur de régime est backtesté dans le même gate ; **l'expiration
(19:30 vs 21:00) est un OUTPUT du gate** (distribution des heures de
sortie). Une famille instable ne lance pas (A peut lancer seul).

- **Setup A — sweep-reclaim** : extrême de session (veille/Asie/
  Londres) balayé de max(0,05 %, 0,3×ATR 5m), clôture 5m de retour à
  l'intérieur sous 45 min. Entrée = clôture de reclaim ; stop au-delà
  de l'extrême ; cible VWAP puis POC veille ; **R:R brut ≥ 2,5** ;
  résolution : touch 5m, cible la plus proche d'abord si deux dans la
  même bougie. CVD non conforme → bras témoin (H-I2). Une carte par
  direction/jour.
- **Setup B — IB break-retest** : IB 13:30–14:30 cassé en clôture
  5m ; retest 0,1 % tenu en clôture 15m avant 17:00 UTC ; stop
  mi-IB ; cible 1× largeur IB ; R:R brut ≥ 2,5 ; **interdit en régime
  range intraday** (routeur 5m backtesté ; les cartes B-en-range vont
  au bras témoin). B ne lance QUE s'il passe le gate en OOS.
- **Gestion EXPÉRIMENTALE intraday** (rien d'"hérité" à travers la
  frontière de friction) : BE +0,1R sur clôture 5m ≥ +1R, scratch 3h
  sans clôture 5m ≥ +0,5R — chacun avec son critère de mort propre à
  N=30 fills intraday ; BE-only et partiel+1R en bras virtuels
  parallèles dès la naissance.
- **Blackout news** : [heure de publication −30 min, +60 min] les
  jours CPI/NFP/FOMC (calendrier dans l'état).
- **Arrêts** : −12R par famille ; −15R par version au-dessus.
- Dès J+30 sur le dashboard : taux de setups/session, win-rate par
  régime, drawdown par famille, taux de rejets du gate d'intégrité.

---

Format : `NOTE: x/5` par plan ; si ≥4, dis si le reste est du polish.
