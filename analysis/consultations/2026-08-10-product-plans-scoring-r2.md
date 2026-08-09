# À noter, TOUR 2 : les deux plans produits amendés

Tour 2 d'une boucle d'itération : les plans ci-dessous INTÈGRENT les
constats convergents du tour 1 (vos huit revues). Re-note chaque plan :
`NOTE: x/5` en tête de chaque section produit, arguments, puis les 3
améliorations restantes les plus payantes. Barème : 5 = prêt à lancer
tel quel avec un vrai potentiel d'edge ; 3 = lançable avec lacunes ;
<3 = ne pas lancer. Ne redemande pas ce qui est déjà intégré.

## Contexte système (rappel court)

Cartes falsifiables (trigger/entrée/stop/target, hashées, résolues sur
bougies, zéro capital), briefs LLM contraints par un état déterministe.
Round 1 : 22 fills, −0,55R/fill, pathologie = aller-retour (8/16
pertes passées par +0,7R) et cassures en range (5/5 au stop plein).
Journal versionné par ruleset, arrêt automatique −15R par version,
chaque règle porte son contre-exemple interne (bras témoin, politiques
virtuelles).

---

# PLAN 1 — Swing ruleset 2.2 (BTC+ETH, plans conditionnels multi-jours)

1. **Filtre d'émission** (actif) : pas de carte cassure en régime
   range ; carte filtrée au bras témoin, résolue à l'identique.
   **Critère de revue pré-enregistré** : à N=30 cartes témoin, la
   comparaison publié-vs-filtré décide garder/tuer le filtre.
2. **Entrée** : première clôture 15m au-delà du trigger après la
   clôture quotidienne qui arme le plan.
3. **Stop initial** : touch de l'invalidation (niveau structurel — le
   plafond de perte prime ; une variante ATR vit dans le set virtuel).
4. **Break-even SEUL** : stop déplacé à **entrée +0,1R** (BE net de la
   friction 0,10R, jamais 0,00R net) quand une bougie 15m CLÔTURE
   à/au-delà de l'entrée +1R. Rien avant, rien sur un touch. Les
   gagnants gardent 2R pleins. **Critère de mort pré-enregistré** : à
   N=30 fills, si le R que la règle a COÛTÉ (sorties BE dont le
   contrefactuel sans gestion touchait la cible) dépasse le R qu'elle
   a SAUVÉ (contrefactuel au stop), BE-only meurt et le partiel à +1R
   est le repli pré-nommé.
5. **Time-scratch ACTIF** : une carte remplie sans aucune clôture 15m
   ≥ +0,5R après **72h** sort au marché — la règle anti-aller-retour
   que le BE seul ne couvre pas.
6. **Re-trigger** : une sortie au BE (jamais à l'invalidation)
   ré-arme le plan pour UNE ré-entrée sur nouvelle clôture 15m au-delà
   du trigger — INTERDITE si le régime est passé en range depuis
   l'émission du parent. Parent et re-trigger partagent un id de PLAN :
   le journal publie le R par plan (jusqu'à 2R de risque) à côté du R
   par carte ; la règle d'arrêt −15R compte en plans.
7. **Garde ETH** : une carte ETH de même direction qu'une carte BTC
   OUVERTE va au bras témoin (corrélation ~0,9 = même trade, pas une
   diversification) ; les résultats ETH sont non-décisionnels jusqu'à
   20 fills BTC ; l'arrêt −15R se lit par actif.
8. Cible : touch. Expiration 5 jours. R:R ≥ 2 net exigé. Mesuré en
   virtuel sur chaque fill : contrefactuel sans gestion, p_dip du BE,
   variantes de partiel, stop ATR, time-scratch à d'autres seuils.

# PLAN 2 — Intraday ruleset 2.0 (BTC seul, produit de session décorrélé)

Niveaux de session uniquement (VA hebdo/AVWAP/gamma flip interdits
comme triggers — rejet par le gate d'intégrité). Détection par le
code ; le LLM n'écrit que le récit de 13h00. Check $0 à 14:30.
Expiration 21:00 UTC.

**GATE DE LANCEMENT** : replay déterministe des deux détecteurs sur
l'historique 5m Binance (plusieurs mois) AVANT toute carte live —
acceptation : ≥3 setups/semaine ET stabilité sur une grille de
sensibilité des seuils (sweep 0,03–0,08 %, fenêtre 30–60 min, retest
0,05–0,15 %, volume 1,2–2,0×). Instable → la famille ne lance pas
(A peut lancer seul si seul B échoue).

- **Setup A — sweep-reclaim** : extrême de session (veille, Asie,
  Londres) balayé de **max(0,05 %, 0,3×ATR 5m)**, clôture 5m de
  retour à l'intérieur dans les 45 min (sinon rien — ne poursuit
  jamais). Entrée = clôture de reclaim ; stop au-delà de l'extrême
  balayé ; cible VWAP de session puis POC de la veille ;
  **R:R brut ≥ 2,5 exigé** (absorbe la friction 0,20R avec marge).
  Confirmation CVD 5m absente → **bras témoin, non publié** (H-I2
  pré-enregistrée sur les deux bras). Une carte par direction/jour.
- **Setup B — IB break-retest** : range 13:30–14:30 cassé en clôture
  5m ; retest à 0,1 % du bord tenu en clôture 15m **avant 17:00 UTC**
  (le tape 17–21h ne paie pas 2R) ; stop au milieu de l'IB ; cible 1×
  la largeur de l'IB, R:R brut ≥ 2,5. **Interdit en régime range
  intraday** (routeur de régime déterministe 5m : IB vs médiane 20j,
  pente du VWAP — le miroir session du filtre swing). Volume < 1,5×
  médiane ou CVD non aligné → bras témoin.
- **Gestion dès la naissance, héritée du swing validé** : BE seul à
  entrée +0,1R sur clôture 5m ≥ +1R ; time-scratch si aucune clôture
  5m ≥ +0,5R dans les 3h suivant le fill.
- **Blackout news US** : aucune émission 12:30–15:00 UTC les jours
  CPI/NFP/FOMC (calendrier déjà dans l'état).
- **Arrêts** : −8R cumulés par famille tue la famille ; −15R par
  version tue la version.

Fills sur clôture 5m dès la naissance. Zéro vendor nouveau (bougies
5m + volume taker Binance déjà récupérés). Dès J+30 : taux de setups
par session et win-rate par régime publiés sur le dashboard.

---

Format attendu : pour CHAQUE plan — `NOTE: x/5`, arguments, les 3
améliorations restantes classées par gain de points.
