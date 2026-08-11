# Architecture de la recherche de setups — brief autonome

**Document autoportant.** Tu n'as pas accès au dépôt : tout ce qui est
nécessaire pour répondre est ci-dessous. Utilisable tel quel comme
contexte de `consult.py` ou téléchargé et donné à un modèle en session.

**Ton rôle** : expert trading + architecte de systèmes de recherche
quantitative. On vient de découvrir qu'un setup classique avait été tué
par un bug de mesure, et on soupçonne que le problème n'est pas le bug
mais l'architecture qui l'a rendu invisible. On veut une position
tranchée, pas un tour d'horizon. Si une conclusion dérange (le plan est
mauvais, l'approche entière est à jeter), écris-la.

---

## 1. Le système, en une page

**Produit** : deux surfaces sur BTC/ETH, un seul lecteur (Vincent,
trader swing).

- Un **brief de marché** généré quotidiennement. L'état de marché est
  assemblé de façon 100 % déterministe (prix, funding, open interest,
  IV, profils de volume, murs de carnet, zones de liquidation
  on-chain) ; un LLM en tire une lecture structurée ; un lint vérifie
  que **chaque nombre du texte existe dans l'état** ; le rendu (plan,
  ratios, niveaux) est du CODE, jamais généré. Deux horizons : swing
  (lundi/jeudi) et intraday (13:00 UTC, jours ouvrés).
- Un **agent de trading**, événementiel : il parle quand une carte se
  résout ou entre en conflit avec une position portée.

**La couche de mesure — les Setup Cards.** Chaque brief publié émet des
cartes de prédiction immuables et hashées : déclencheur, invalidation,
cible, tout chiffré à l'émission, jamais extrait après coup. Elles se
résolvent automatiquement contre les bougies. Le résultat s'exprime en
**R** (multiple du risque : stop = −1R). **Aucun capital n'est engagé**
pendant la phase de calibration — c'est une machine à falsifier, pas
encore une machine à trader.

**La boucle de recherche** : idée (source indifférente) → détecteur
déterministe codé → **veto backtest** → **bras témoin forward** →
promotion. Chaque étape est détaillée plus bas.

**Doctrine en vigueur** (décidée le 2026-08-09) : *le backtest est un
VETO, jamais une preuve*. Raison : à n=20 hors-échantillon, l'intervalle
de confiance sur l'espérance est d'environ **±0,4R** — un replay peut
tuer un gros perdant ou révéler une fuite de look-ahead, il ne peut
certifier aucun edge fin. **Ce qui valide, c'est le forward** : des bras
témoins qui journalisent en continu, à coût nul, sur des cartes qu'on ne
peut pas retoucher.

**Registre des recherches** : chaque famille testée qui échoue est
comptée. Principe assumé : 1 à 5 % des hypothèses survivent chez les
meilleurs chercheurs — un registre qui ne compte que les survivants ment
sur ses chances.

**Données rejouables** : bougies 5 min Binance avec volume taker
(delta/CVD), profils de volume, VWAP de session, ATR, percentiles de
funding / OI / long-short, zones de liquidation baleines Hyperliquid
archivées quotidiennement, calendrier macro, IV options. **Pas de tick
data, pas de vrai footprint.**

**Contraintes matérielles réelles** : budget ~50 $/mois tout compris ;
un VPS de 961 Mo qui est le SEUL endroit où le pipeline tourne (le
conteneur de dev et les runners CI sont géo-bloqués par les API de
marché) ; le canal d'exécution vers ce VPS traite **une commande à la
fois, ~40 s l'aller-retour**.

---

## 2. Ce qui vient de se passer

Une famille de setups — **sweep-reclaim** (le prix balaie un extrême de
session, échoue, et re-clôture à l'intérieur : un des patterns les plus
classiques du trading) — était enregistrée **morte** au registre, à
−0,166R net sur n=85.

Ce verdict était faux.

Le détecteur calcule sa propre **confirmation de flux (CVD)** et
étiquette chaque setup `grade: B` (confirmé) ou `C` (non confirmé). Un
ancien instrument de mesure séparait les deux populations. Le nouveau,
réécrit pour le round en cours, les a **poolées en un seul chiffre** et
n'a jamais lu le champ `grade` — qui était pourtant présent, intact,
dans chaque setup.

| | Confirmé (B) | Non confirmé (C) |
|---|---|---|
| Ancien instrument (gate 2.0) | **23** setups, **+0,38R** net/fill | **62** setups, **−0,36R** |
| Re-test du 2026-08-11 | grade B, **n=23** → 7/9 cellules de grille OK | grade C, **n=62** → 0/9 |

**Mêmes effectifs, même détecteur, même fenêtre.** Seul l'instrument a
changé. Le sweep-reclaim confirmé est vivant et positif ; le non
confirmé est mort sans appel ; le pool des deux donnait un verdict de
mort sur l'ensemble.

Deux aggravations à noter :

1. Le fait « la confirmation CVD est le résultat le plus fort produit
   par ce gate » était **écrit noir sur blanc dans la documentation
   depuis le 2026-08-09**. Il n'a empêché ni la première passe fautive,
   ni une seconde passe (une re-vérification en grille menée le même
   jour que la découverte) qui a elle aussi poolé.
2. La suite de tests était **entièrement verte** pendant tout ce temps.
   Rien ne testait la mesure elle-même.

### Le diagnostic structurel

Le projet protège lourdement contre les **faux positifs** :
pré-enregistrement des hypothèses, lignes de veto, planchers de N,
validation forward uniquement, comptage des morts. Il ne protège **pas
du tout** contre les **faux négatifs** : une mort est définitive, jamais
auditée, jamais comptée comme un risque.

Or le problème actuel du produit est *« on ne trouve aucun setup »*.
Dans cet état, **le faux négatif est l'erreur chère** — et c'est
exactement celle qu'aucun mécanisme ne surveillait.

### Second angle mort, découvert le même jour

Le cadre **Market Profile / TPO** n'existe nulle part dans le code :
aucune classification de type de journée, aucun single print, aucune
notion de temps passé au prix. Le « profil de volume » utilisé assigne
tout le volume d'une bougie à son seul prix typique (h+l+c)/3, sans
distribution sur la range — une approximation grossière d'un proxy. Une
seule mécanique adjacente (cassure-retest de l'Initial Balance) a été
testée, morte de débit (2 setups en 131 sessions).

Le même jour, quatre voix IA ont été consultées sur des idées de setups.
**Aucune n'a proposé de TPO** — parce que rien dans le cadrage ne
demandait de couvrir une taxonomie. La recherche est pilotée par *« ce
qui est facile à calculer avec nos données »* et pas par une carte des
approches. **Un angle mort y est structurellement invisible.**

### Troisième découverte, même famille (trouvée en cherchant si le bug avait frappé ailleurs)

Le veto **mesure le bras BRUT et ne peut structurellement pas faire
autrement**. La couche de sélection (six axes : régime, structure,
funding, OI, CVD perp, divergence spot/perp) lit un dictionnaire de
flux *live* ; le constructeur d'états du replay ne dérive que des
bougies. Le flux vaut donc toujours `None` en replay, et la règle
« injugeable = défavorable » plafonne chaque setup rejoué à 2/6 contre
un seuil de sélection à 4 : **aucun setup ne peut jamais être
"sélectionné" dans un backtest.**

Conséquence directe : **un veto tue un DÉCLENCHEUR, jamais la thèse de
sélection d'une famille.** Or la thèse de tout le round en cours est
précisément *« l'edge vit dans la sélection, pas dans le
déclencheur »*. La famille absorption a été gelée sur 0/9 cellules du
bras brut, son jumeau sélectionné n'ayant jamais été mesurable. Même
classe de faux négatif que le bug de pooling, un cran plus profond :
une limitation que personne n'avait énoncée.

Les empreintes de flux archivées quotidiennement existent mais
démarrent fin juillet 2026 — très loin des 132 sessions de la fenêtre
de replay. **La couche de sélection n'est pas backtestable ; elle est
forward-only par contrainte de données.**

---

## 3. État du registre des recherches

- **Mortes** : structure de prix seule (4 protocoles, grille de 12
  configurations, ~−0,2R) ; funding extrême (meilleure cellule
  in-sample +0,067R → out-of-sample −0,293R) ; 2 familles au gate 2.0 ;
  4 familles au round 2.1 dont **2 fuites de look-ahead brûlées** ;
  absorption à structure (0/9 cellules même après re-test en grille).
- **Vivantes en bras témoin** : capitulation fade, impulse-pullback —
  le pari mesuré est le *lift de la couche de sélection*, pas le
  déclencheur brut.
- **Ressuscitée** : sweep-reclaim restreint aux détections confirmées
  CVD (pas encore recâblé en émission).

---

## 4. Le plan soumis à ta critique

### Quatre règles permanentes

- **P1 — Calibration.** Un instrument de mesure reconstruit doit
  **reproduire un résultat connu de la version précédente** avant
  d'être utilisé. Valeurs de référence gravées en dur, **strictes sur
  les effectifs de population, tolérantes sur les moyennes** — parce
  que la signature exacte du bug est un effectif qui change en silence
  pendant que la moyenne reste plausible. *(Livré.)*
- **P2 — Constats exécutables.** Tout fait empirique devant survivre
  aux réécritures devient une ligne de registre **nommant le test qui
  le maintient honoré**. La prose ne s'exécute pas. *(Livré.)*
- **P3 — Re-mesure ≠ reparamétrage.** Reparamétrer jusqu'à obtenir du
  vert reste interdit (c'est la définition du data mining) ; refaire
  une mesure produite par un instrument défectueux devient
  obligatoire. *(Non tranché — voir question 2.)*
- **P4 — Revue adversariale des verdicts de mort**, pas seulement des
  plans produit.

### Trois chantiers

1. **Mécanismes P1 + P2** — *livré* : registre de constats + mode
   `--calibrate` qui sort en erreur si un effectif de population dérive.
2. **Carte de couverture + une famille TPO spécifiée** — cartographier
   les grandes écoles d'approches avec leur état testé / non testé,
   puis spécifier le TPO pour de vrai au format falsifiable.
3. **Un agent par APPROCHE** (et non par setup). Raison : *un agent par
   setup ne peut défendre que ce qui existe déjà, là où un agent par
   approche porte un mandat de COUVERTURE et doit donc trouver ce qui
   manque* — l'angle mort TPO vient précisément de ce que personne ne
   possédait ce domaine.
   - Domaines proposés : auction/market profile, orderflow/delta,
     positionnement/dérivés, temporel/calendaire, cross-asset/relatif.
   - Mandat en trois parts : **couvrir** sa carte, **auditer** les
     morts de son domaine contre l'instrument corrigé, **proposer** des
     candidats falsifiables avec un budget de recherche déclaré.
   - Règle absolue : **aucun agent n'a le droit de déclarer un edge** —
     seul le forward le peut. Son livrable est un test corrigé ou un
     candidat pré-enregistré, jamais un setup promu.
   - Deux risques identifiés, avec les parades envisagées : (a)
     frontières floues entre domaines — le danger n'est pas le doublon
     de travail mais **la même hypothèse testée deux fois sous deux
     noms**, gonflant le compte des comparaisons multiples de façon
     invisible → dédupliquer au registre partagé, jamais chez l'agent ;
     (b) biais de survie du domaine — un agent chargé d'une école n'a
     aucun chemin naturel vers « mon école est stérile » → faire de
     « domaine épuisé » un verdict de première classe, sans pénalité.

---

## 5. Questions

1. **Le diagnostic d'asymétrie est-il juste ?** Faux positifs
   sur-protégés, faux négatifs pas du tout. Si oui : quel garde-fou
   contre les faux négatifs manque encore dans P1-P4 ? Si non : où
   est-ce que le raisonnement dérape ?

2. **La parade de P3 tient-elle ?** La règle est adoptée ; ce qui reste
   à valider est son garde-fou : « défaut DÉMONTRÉ (ligne de code citée
   ou dérivation écrite), jamais un doute invoqué, charge de la preuve
   sur qui veut rouvrir ». Est-ce assez serré pour ne pas devenir
   l'excuse universelle qui rouvre la porte au data mining ? Quelle
   faille vois-tu, et quelle formulation la fermerait ?

3. **L'agent par approche.** Le mandat en trois parts suffit-il à
   éviter le p-hacking ? Les deux parades (déduplication au registre,
   « domaine épuisé » comme verdict de première classe) tiennent-elles ?
   Et **comment déclarer et compter le budget de recherche de N agents
   en parallèle** pour que les comparaisons multiples restent honnêtes ?

4. **Couverture.** Au-delà du TPO, quelles grandes familles d'approches
   ce projet est-il structurellement aveugle à, **compte tenu des
   données listées en §1** (pas de tick, pas de footprint) ? Sois
   concret : nomme les écoles, pas des catégories vagues.

5. **Quoi d'autre régresse en silence ?** La classe de bug est
   « réécriture qui perd une garantie sans que personne le remarque ».
   Où ailleurs dans ce pipeline (émission de cartes, résolveur, couche
   de sélection, agrégation de cohorte) cette classe peut-elle frapper
   sans être vue — et quel test la rendrait visible ?

6. **Échelle honnête.** ~50 $/mois, un VPS de 961 Mo, un canal
   d'exécution à ~40 s l'aller-retour, une seule commande à la fois.
   Combien d'agents de recherche en parallèle est-ce que ça supporte
   *réellement*, et qu'est-ce qu'il faut construire d'abord pour que ce
   soit vrai plutôt qu'affiché ?

7. **Note /5 du plan** (P1-P4 + les trois chantiers), sévère — une note
   gonflée coûte de l'argent réel — avec les **trois améliorations qui
   gagneraient le plus de points**.
