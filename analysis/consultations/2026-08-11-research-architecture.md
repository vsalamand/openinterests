# Architecture de la recherche de setups — après une mort par bug de mesure

Consultation à passer dès le retour des crédits Fable (`--lens comex`
pour la notation, `--lens expert` pour l'avis trading). Contexte
complet dans `README.md` (produit + boucle de recherche) et
`docs/RESEARCH-INTEGRITY.md` (le plan soumis ici). Ne récite pas le
contexte : on veut une position tranchée sur les questions.

## Ce qui vient de se passer

Le produit central est un agent qui découvre et mesure des setups de
trading BTC/ETH. Une famille — **sweep-reclaim**, un des patterns les
plus classiques du trading — était enregistrée morte (mort n°7 du
registre des recherches) à −0,166R net sur n=85.

Ce verdict était faux. Le détecteur calcule sa propre confirmation de
flux (CVD) et étiquette chaque setup `grade: B` (confirmé) ou `C` (non
confirmé). L'ancien instrument de mesure (gate 2.0) séparait les deux :

| | Confirmé | Non confirmé |
|---|---|---|
| Gate 2.0 | **23** setups, +0,38R | **62** setups, −0,36R |
| Re-test 2026-08-11 | grade B, **n=23** → 7/9 cellules de grille OK | grade C, **n=62** → 0/9 |

Mêmes effectifs, même détecteur, même fenêtre. L'instrument réécrit
pour le round 2.2 (`analysis/veto22.py`) a **poolé les deux
populations** en un seul chiffre et n'a jamais lu le champ `grade`.
Une famille réelle a été tuée par une régression d'instrument.

**La faille structurelle** : le projet protège lourdement contre les
faux positifs (pré-enregistrement, ligne de veto, planchers de N,
validation forward uniquement) et **pas du tout contre les faux
négatifs**. Une mort est définitive, jamais auditée, jamais comptée
comme un risque. Alors que le problème actuel est « on ne trouve aucun
setup » — dans cet état, le faux négatif est l'erreur chère.

**Second angle mort, découvert le même jour** : le cadre Market
Profile / TPO n'existe nulle part dans le code (aucune classification
de type de journée, aucun single print, aucune notion de temps passé
au prix ; le « profil de volume » qu'on a assigne tout le volume d'une
bougie à son seul prix typique). Une seule mécanique adjacente (IB
break-retest) a été testée, morte de débit. Quatre voix IA consultées
le même jour sur des idées de setups n'en ont proposé aucune — parce
que rien dans le cadrage ne demandait de couvrir une taxonomie.

## État du registre des recherches

- **Mortes** : V1-V4 (structure prix seule), V5 (funding extrême), 2.0
  (2 familles), 2.1 (4 familles, 2 fuites de look-ahead brûlées), T2
  absorption (0/9 cellules même après re-test en grille).
- **Vivantes en bras témoin** : T3 capitulation fade, T4
  impulse-pullback (le pari mesuré est le lift de la sélection, pas le
  déclencheur brut).
- **Ressuscitée** : T1 sweep-reclaim, restreinte aux détections
  confirmées CVD — pas encore recâblée en émission.
- Doctrine en vigueur : *le backtest est un VETO, jamais une preuve*
  (à n=20 OOS l'IC est ±0,4R) ; la validation est FORWARD, sur cartes
  falsifiables hashées à l'émission, zéro capital pendant la
  calibration.

## Le plan soumis (détail dans docs/RESEARCH-INTEGRITY.md)

- **P1 Calibration** : un instrument reconstruit doit reproduire un
  résultat connu avant d'être utilisé (valeurs de référence en dur,
  strictes sur les effectifs, tolérantes sur les moyennes).
- **P2 Constats exécutables** : tout fait empirique qui doit survivre
  aux réécritures devient une ligne de registre **nommant le test qui
  le maintient honoré**. La prose ne s'exécute pas — « la confirmation
  CVD est le fait le plus fort de ce gate » était écrit depuis le
  2026-08-09 et n'a rien empêché.
- **P3 Re-mesure ≠ reparamétrage** : reparamétrer jusqu'au vert reste
  interdit ; refaire une mesure produite par un instrument défectueux
  devient obligatoire.
- **P4** : revue adversariale des verdicts de mort, pas seulement des
  plans produit.
- **Chantier 2** : carte de couverture des approches + une famille TPO
  spécifiée pour de vrai.
- **Chantier 3** : un agent par **APPROCHE** (auction/market profile,
  orderflow, positionnement/dérivés, temporel, cross-asset) — et non
  par setup, parce qu'un agent par setup ne peut défendre que ce qui
  existe déjà, là où un agent par approche a un mandat de COUVERTURE
  et doit donc trouver ce qui manque (l'angle mort TPO vient
  précisément de ce que personne ne possédait ce domaine). Mandat en
  trois parts : couvrir sa carte, auditer les morts de son domaine
  contre l'instrument corrigé, proposer des candidats falsifiables
  avec un budget de recherche déclaré. Aucun agent n'a le droit de
  déclarer un edge — seul le forward le peut.

## Questions

1. **Le diagnostic d'asymétrie est-il juste ?** Faux positifs
   sur-protégés, faux négatifs pas du tout. Si oui : quel garde-fou
   contre les faux négatifs manque encore dans P1-P4 ? Si non : où
   est-ce que je me trompe ?
2. **P3 tient-il ?** La distinction re-mesure / reparamétrage est-elle
   assez nette pour ne pas devenir la porte d'entrée d'un
   reparamétrage déguisé (« l'instrument était mauvais » comme excuse
   universelle) ? Quelle formulation la rend inattaquable ?
3. **L'agent par approche** : le mandat en trois parts (couvrir /
   auditer / proposer, sans droit de déclarer un edge) suffit-il à
   éviter le p-hacking, ou y a-t-il une faille structurelle ? Deux
   risques identifiés — (a) les frontières entre domaines sont floues
   (« absorption au bord d'une aire de valeur » est orderflow ou
   auction ? T2 était les deux), et le vrai danger n'est pas le
   doublon de travail mais **la même hypothèse testée deux fois sous
   deux noms**, gonflant le compte des comparaisons multiples de façon
   invisible ; (b) un agent chargé d'une école n'a aucun chemin
   naturel vers « mon domaine est stérile ». Mes parades : dédupliquer
   au registre partagé et non chez l'agent, et faire de « domaine
   épuisé » un verdict de première classe sans pénalité. Suffisant ?
   Et comment déclarer/compter le budget de recherche de N agents en
   parallèle pour que les comparaisons multiples restent honnêtes ?
4. **Couverture** : au-delà du TPO, quelles grandes familles
   d'approches ce projet est-il structurellement aveugle à — étant
   donné ses données (bougies 5m + volume taker, profils de volume,
   VWAP de session, ATR, funding/OI/L-S percentiles, zones de
   liquidation baleines HL archivées, calendrier macro, IV ; pas de
   tick, pas de footprint) ?
5. **Quoi d'autre régresse en silence ?** La classe de bug est
   « réécriture qui perd une garantie sans que personne le remarque ».
   Où ailleurs dans ce pipeline (émission de cartes, résolveur,
   sélection, agrégation de cohorte) cette classe peut-elle frapper
   sans être vue ?
6. **Échelle honnête** : ~50 $/mois de budget, un VPS de 961 Mo, un
   canal d'exécution à ~40 s l'aller-retour. Combien d'agents de
   recherche en parallèle est-ce que ça supporte réellement, et qu'est
   -ce qu'il faut construire d'abord pour que ce soit vrai ?
7. **Note /5 du plan** (P1-P4 + les 3 chantiers), avec les 3
   améliorations qui gagneraient le plus de points.
