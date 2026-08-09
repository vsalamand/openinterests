# À noter : les deux plans produits (swing-2.2, intraday-2.0)

Tu évalues DEUX plans produits. Pour chacun : une NOTE sur 5 (écris
exactement `NOTE: x/5` en tête de chaque section produit), puis tes
arguments et les 3 améliorations qui gagneraient le plus de points.
Barème : 5 = prêt à lancer tel quel, vrai potentiel d'edge ; 3 =
lançable avec lacunes réelles ; <3 = ne pas lancer.

## Contexte système (commun)

OpenInterests émet des "setup cards" falsifiables (trigger/entrée/
stop/target, hashées, résolues automatiquement sur les bougies
Hyperliquid, zéro capital) depuis deux briefs BTC automatisés (LLM
contraint par un état de marché déterministe). Round 1 clos : 22
fills, −0,55R/fill ; mode d'échec dominant = l'aller-retour (8 des 16
pertes passées par +0,7R avant le stop) ; les 5 cassures remplies
toutes mortes au stop plein, toutes émises en régime range. Un filtre
d'émission (pas de carte cassure en régime range ; la carte filtrée
reste journalisée dans un bras témoin) est déjà lancé. Friction
comptée : 0,10R swing, 0,20R intraday. Journal versionné : chaque
carte porte la version des règles ; règle d'arrêt −15R cumulés par
version.

---

# PLAN PRODUIT 1 — Swing ruleset 2.2 (BTC+ETH, plans conditionnels multi-jours)

Le brief (lundi/jeudi + régénération sur événement) publie deux
branches conditionnelles armées par la clôture QUOTIDIENNE ; les
cartes mesurent le plan. Règles 2.2 (arbitrées par le lecteur,
"BE seul, oui, oui") :

1. **Filtre d'émission** (déjà actif en 2.1) : pas de carte
   cassure en régime range (Kaufman-ER à l'émission) ; la carte
   filtrée vit dans le bras témoin, résolue à l'identique — la
   comparaison publié-vs-filtré se fait à N plein.
2. **Entrée** : première clôture 15m au-delà du trigger après la
   clôture quotidienne qui arme le plan (fini les fills à la mèche).
3. **Stop initial** : touch de l'invalidation (un stop qui attend une
   clôture peut laisser filer la perte — le plafond de perte prime).
4. **Break-even SEUL, sans partiel** : le stop passe à l'entrée quand
   une bougie 15m CLÔTURE à/au-delà de l'entrée +1R. Rien ne bouge
   avant, rien sur un touch. Les gagnants gardent leurs 2R pleins.
   (Le 50 % à +0,5R a été rejeté par le calcul : il plafonne les
   gagnants à 1,25R contre un risque plein de 1R et n'est rentable
   que si les allers-retours perdants dominent — la pathologie que le
   filtre attaque.)
5. **Re-trigger** : une carte sortie au BREAK-EVEN (jamais à
   l'invalidation) laisse le plan armé — une nouvelle clôture 15m
   au-delà du trigger avant l'expiration ré-entre UNE fois (carte
   liée au parent, max un re-trigger par parent).
6. **Cible** : touch (ordre limite posé). Expiration : 5 jours.
   R:R ≥ 2 net exigé, sinon branche "observation only".
7. Mesuré en continu sur chaque fill (virtuel, sans changer le
   produit) : le contrefactuel sans gestion, le coût des mèches sur
   le BE (p_dip), les variantes de partiel, un time-scratch.

# PLAN PRODUIT 2 — Intraday ruleset 2.0 (BTC seul, produit de session décorrélé)

Remplace l'intraday actuel (jugé "swing dégradé" à l'unanimité d'un
panel précédent). Niveaux de session UNIQUEMENT (value area hebdo,
AVWAP, gamma flip interdits comme triggers — un trigger intraday égal
à un trigger swing = rejet par le gate d'intégrité). Détection des
setups par le CODE (déterministe) ; le LLM n'écrit que le récit du
brief de 13h00 UTC. Nouveau check $0 à 14:30 (après l'Initial
Balance), silencieux si rien. Expiration 21h00 (clôture NY).

- **Setup A — sweep-reclaim** (retour à la valeur) : extrême évident
  de session (high/low de la veille, d'Asie 00-07 UTC, de Londres
  07-12 UTC) balayé d'au moins 0,05 %, puis clôture 5m de retour à
  l'intérieur dans les 45 minutes (sinon : cassure, pas de setup —
  cette famille ne poursuit jamais). Entrée sur la clôture de
  reclaim ; stop au-delà de l'extrême balayé +0,05 % ; cible VWAP de
  session, étendue au POC de la veille si <2R net ; divergence CVD 5m
  absente → grade plafonné C. Une carte par direction par jour.
- **Setup B — IB break-retest** (continuation) : range 13:30–14:30
  UTC cassé en clôture 5m après 14:30 ; retest à 0,1 % du bord cassé
  tenu par une clôture 15m (pas de retest avant 19h → pas de carte).
  Stop au milieu de l'IB ; cible 1× la largeur de l'IB depuis le bord
  cassé, R:R ≥ 2 net exigé ; volume de cassure < 1,5× la médiane 5m
  ou CVD non aligné → grade plafonné C. Long et short IB mutuellement
  exclusifs (premier déclenché gagne la journée).

Fills sur clôture 5m dès la naissance (jamais de touch). Pas de
gestion au lancement (alignée sur la validation swing). Données :
tout dérive des bougies 5m + volume taker déjà récupérés — zéro
vendor nouveau. Première hypothèse pré-enregistrée H-I1 : les
sweep-reclaims surperforment les IB breaks en régime range, l'inverse
en trending.

---

Rappel du format attendu : pour CHAQUE plan — `NOTE: x/5`, arguments,
3 améliorations concrètes classées par gain de points.
