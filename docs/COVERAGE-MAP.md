# Carte de couverture — quelles écoles de trading le système sait lire

Créée le 2026-08-11 (docs/RESEARCH-INTEGRITY.md, chantier C), après la
question de Vincent : *« le TPO est une des bases du trading. C'est
impossible que ça ne passe pas nos reviews. »* Il avait raison, et la
raison pour laquelle ça n'était pas passé est que **rien n'écrivait la
liste des écoles**. On ne peut pas remarquer l'absence d'une case dans
un tableau qui n'existe pas.

Ce document est ce tableau. Il n'est pas une feuille de route : c'est un
inventaire de ce qui est CÂBLÉ, de ce qui est MORT, et de ce qui n'a
**jamais été testé** — la troisième colonne étant la seule qui compte
pour un projet dont le problème est de ne rien trouver.

## Les cinq écoles

| École | Ce qu'elle affirme | État |
|---|---|---|
| **Auction / Market Profile (TPO)** | Le marché cherche à s'équilibrer ; les extrêmes du profil rejettent, la valeur attire | **partiellement couvert** |
| **Orderflow** | L'agressivité des preneurs de liquidité précède le prix | **le plus couvert** |
| **Positionnement** | Le positionnement extrême de la foule est un carburant contrarien | **effleuré** |
| **Temporel** | Les heures, séances et échéances structurent la volatilité | **non testé — requalifié en axe** |
| **Cross-asset** | Le crypto n'est pas seul : DXY, taux, actions, corrélations | **non testé** |

## Le détail

### Auction / Market Profile — partiellement couvert

Câblé : `t1_sweep_cvd` (balayage puis récupération, confirmé par le CVD),
`t2_absorption` (dé-vetoé, non câblé). Le vocabulaire du profil existe
dans l'état — POC, VAH, VAL, prior_profile — et sert d'axe de confluence
« structure ».

**Ce qui manquait, et pourquoi** : le profil était calculé en écrasant le
volume de chaque bougie sur un seul prix, `(h+l+c)/3`. Toute la grammaire
du Market Profile porte sur *où* le volume s'est concentré ; avec cette
entrée, la réponse était « en un point par bougie ». Construire du TPO
là-dessus aurait été une illusion conceptuelle — c'est le mot du panel,
et il était juste. Corrigé par le chantier B (`spread_profile`, calibré) ;
le domaine devient testable, et il passe **en deuxième position** dans la
rotation, juste après l'orderflow.

Jamais testé dans cette école : jours de tendance vs jours d'équilibre,
extension de range, ouverture hors-valeur (open-drive / open-rejection),
zones à volume faible comme cible, POC nu d'une séance antérieure.

### Orderflow — le plus couvert, et le plus mortifère

Câblé : `t3_capitulation` (fade de cascade), `t4_pullback` (continuation
d'impulsion). Morts : 2.1 F1 absorption, F2 cassure de VWAP, F3 cascade.

Ce domaine a produit le plus de tests et le plus de morts. C'est aussi
celui où **notre avantage de données existe déjà** : la cohorte de top
traders Hyperliquid archivée depuis le 2026-08-09. Il ouvre la rotation
pour cette raison — et parce qu'il ne dépendait pas du chantier B.

Jamais testé : déséquilibre spot vs perp soutenu (au-delà de l'axe de
confluence), reconstitution du carnet, épuisement de liquidations,
divergence entre le CVD des top traders et celui du marché.

### Positionnement — effleuré

`funding_fade` a été rétrogradé en témoin avant lancement ; V5 (extrêmes
de funding, swing) est mort hors-échantillon. Le funding, l'OI et le
ratio long/short existent comme **axes de confluence**, jamais comme
déclencheurs à part entière depuis ces deux morts.

Jamais testé : le positionnement des whales HL comme signal (l'axe est
archivé quotidiennement depuis le 2026-07-31 précisément pour ça), la
base des futures trimestriels, le skew des options.

### Temporel — non testé, zéro hypothèse placée

Aucune. Le dénominateur partagé le confirme : `analysis/denominator.py`
ne porte aucune entrée « temporal ».

Jamais testé : effet de séance (Asie / Londres / New York), la première
heure de New York, les expirations d'options, les bornes de financement à
00:00/08:00/16:00 UTC, l'effet week-end.

### Cross-asset — non testé, zéro hypothèse placée

Les corrélations NQ et DXY sont **calculées et affichées** dans le brief,
et n'ont jamais servi de déclencheur ni d'axe.

Jamais testé : rupture de corrélation comme signal, le dollar comme
filtre de régime, la rotation ETF, la prime Coinbase comme proxy de
demande US.

## Comment cette carte se lit

Deux colonnes sont piégeuses.

**« Mort » ne veut pas dire « épuisé ».** Une famille peut mourir pour
une raison d'instrument — c'est arrivé, une fois, prouvé
(docs/RESEARCH-FINDINGS.md R-01). La rotation d'un domaine commence donc
par **auditer ses morts** avant d'en proposer de nouvelles.

**« Non testé » n'est pas une promesse.** Deux domaines entiers n'ont
jamais reçu une seule hypothèse, et c'est exactement le genre de fait
qu'un projet qui « ne trouve rien » doit avoir sous les yeux. Mais le
budget de comparaisons multiples est **partagé** et son plafond dérivé
vaut 4 hypothèses simultanées : ouvrir cinq domaines d'un coup ne
produirait pas cinq découvertes, seulement du bruit illisible.

D'où la rotation — **de la CONCEPTION seulement** (Vincent, 2026-08-11 :
*« pourquoi ne pas les jouer en parallèle ? »*). Un domaine à la fois,
deux semaines, livrant soit un candidat pré-enregistré, soit un verdict
écrit « domaine épuisé », soit une demande P3. Ce qui ne tourne PAS :
la collecte. Un détecteur livré ne s'arrête plus, parce que journaliser
est gratuit et que le temps calendaire ne se compresse pas.

Ordre de conception, imposé par la dépendance :

1. **orderflow** (ouvert — ne dépendait de rien, et c'est le seul
   endroit où l'avantage de données existe)
2. **auction/TPO** (débloqué par le chantier B, livré le 2026-08-11)
3. positionnement
4. cross-asset

Le **temporel** ne figure plus dans cette file. Ce n'est probablement
pas une école de setups mais un **axe de conditionnement** : « l'open de
New York est plus volatil » n'est pas un trade, c'est un filtre sur les
autres familles. Depuis le garde-fou de mesure, découper par séance est
gratuit et automatique — il mérite d'être une colonne dans chaque
lecture, pas un créneau de conception.
