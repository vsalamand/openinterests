# Recherche intraday BTC — familles de setups qui MARCHENT net de coûts

Consultation de recherche (lens `research`). Vincent : *"Je ne peux pas
croire qu'on ne soit pas capable de créer un agent de trading qui
fonctionne sur de l'intraday. Peut-être qu'il faut trouver de
l'inspiration ailleurs."* Vous êtes cette inspiration ailleurs.

## Contexte — ce qu'on sait déjà (ne le récitez pas, dépassez-le)

Système : cartes de trade falsifiables (déclencheur/stop/cible chiffrés,
hashées à l'émission, résolues sur bougies, zéro capital pendant la
calibration), détection par CODE (jamais le LLM), replay déterministe
sur l'historique 5m Binance (fetch + gate opérationnels : une thèse se
teste en une après-midi, 0$).

Ce qui vient d'échouer à notre gate de lancement (131 sessions
semaine, OOS 40 %, friction plate 0,20R) :

- **Sweep-reclaim** (balayage d'un extrême de session — veille/Asie/
  Londres — puis clôture 5m de retour à l'intérieur ; cible VWAP/POC ;
  R:R brut ≥ 2,5 ; confirmation CVD) : **+0,38R net/fill OOS, 9/9
  cellules de sensibilité positives… mais 0,7 setup/semaine** — mort de
  DÉBIT (critère N≥20 OOS), pas d'expectancy.
- **IB break-retest** (cassure du range 13:30-14:30 UTC retestée) :
  2 setups en 131 sessions — la structure ne complète presque jamais.
- **La découverte la plus forte** : la confirmation par CVD (delta
  taker 5m) sépare +0,38R/fill (confirmé) de **−0,36R/fill (non
  confirmé, n=62)**. Le flux au niveau porte le signal ; le niveau seul
  ne paye pas.
- Historique : toutes les familles mécaniques SWING (prix V1-V4, flux
  V5) ont échoué OOS net de coûts sur le daily. L'intraday 5m est un
  terrain moins arbitré par nous mais plus mangé par la friction.

Données disponibles (replayables) : bougies 5m Binance avec volume
taker (delta/CVD), profils de volume, VWAPs de session, ATR ; archivé
quotidiennement depuis des semaines et non replayable en profondeur :
zones de liquidation baleines Hyperliquid (on-chain), funding/OI/L-S
percentiles, murs de carnet, calendrier macro (CPI/NFP/FOMC), IV
options. Pas de tick data, pas de footprint.

Friction, le débat en cours : le modèle actuel est PLAT à 0,20R/trade.
Réalité Binance perp : taker ~0,05 %/côté, maker ~0,02 %/côté,
slippage BTC ~0,01-0,02 % aller-retour pour petite taille. En R, la
friction dépend du STOP : coût AR 0,12 % ÷ stop 0,3 % = 0,40R ;
÷ 0,5 % = 0,24R ; ÷ 0,8 % = 0,15R ; ÷ 1,2 % = 0,10R. Le flat 0,20R
SOUS-estime les stops serrés et SURestime les stops larges. Le modèle
par trade (coût%÷stop%) est candidat pour la v2.1.

Principe produit NOUVEAU (Vincent, 2026-08-09) : le produit intraday
doit porter PLUSIEURS familles de setups — une seule limite
mécaniquement les opportunités — avec une couverture par RÉGIME
(tendance / range / jours d'événement).

## Questions

1. **Les familles qui marchent vraiment.** D'après les praticiens
   sérieux que tu connais (cite-les : comptes X/Twitter, chaînes
   YouTube, prop firms, papers), quelles familles de setups intraday
   BTC/crypto ont un edge net de coûts documenté ou crédible ?
   Donne 3 à 5 familles PRÉCISES au format falsifiable : déclencheur
   chiffré, stop, cible, débit attendu (setups/semaine), régime cible,
   données requises. Le débit compte : il nous faut ≥ 3-5 trades/
   semaine au TOTAL du portefeuille.
2. **Le flux comme signal primaire.** Notre CVD sépare +0,38R de
   −0,36R en confirmation. Quelles familles construites SUR le flux
   (delta 5m, absorption, cascades de liquidations, funding extrême
   intrasession) recommandes-tu, exploitables sur bougies 5m + volume
   taker (pas de tick) ?
3. **Les stratégies temporelles.** Entrées/sorties à heure fixe (open
   fade, close fade, drift overnight, mouvements aux timestamps de
   funding 00/08/16 UTC) : qu'est-ce qui est documenté sur BTC ?
   Crédible net de coûts ou artefact de backtest ?
4. **Le bon modèle de friction.** Flat 0,20R vs coût%÷stop% par trade :
   que font les praticiens intraday crypto ? Quelle hypothèse
   maker/taker et de slippage est honnête pour BTC en 2026 ? Un stop
   sous quel seuil (%) rend un setup infinançable ?
5. **Le portefeuille par régime.** Combien de familles, lesquelles par
   régime (tendance/range/événement), pour le débit cible sans diluer
   la qualité ? Et faut-il élargir la fenêtre 13:00-21:00 UTC (open
   Asie, open Londres) ?
6. **Le survendu à éviter.** Qu'est-ce qui est populaire et
   infalsifiable ou sans edge net (ICT/SMC sans stats, patterns
   subjectifs) ? Nomme le bullshit pour qu'on ne perde pas un gate
   dessus.

## Angle spécifique par voix

- **Grok** : le crypto-Twitter sérieux — traders orderflow, quants
  crypto, prop traders qui PUBLIENT des stats (pas les influenceurs).
  Qui suit-on, qu'ont-ils montré de falsifiable sur l'intraday BTC ?
- **Gemini** : YouTube — les contenus avec backtests vérifiables
  (chaînes quant, futures prop, vidéos de stratégies testées type
  "open fade / close fade" avec stats annuelles). Qu'enseignent les
  meilleurs, et lesquels sont des vendeurs de rêve ?
