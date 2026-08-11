# Intégrité de la recherche — constat, protocole, plan

Ouvert le 2026-08-11 après la découverte que **T1 sweep-reclaim avait
été tué par une régression d'instrument, pas par le marché** (Vincent :
*"c'est grave ce genre d'erreurs. La discovery de trade setups est au
cœur du produit agent… comment éviter ce type de failles critiques à
l'avenir ?"*). Ce document est la réponse : le diagnostic précis, les
règles permanentes qui en découlent, et le plan de chantiers. Sa
section **Statut** est tenue à jour comme celle de GALAXY-ROADMAP.

## 1. Le constat

### La preuve, en deux lignes

| | Confirmé CVD | Non confirmé |
|---|---|---|
| Gate 2.0 (docs/INTRADAY-V2-SPEC.md) | **23** setups, +0,38R | **62** setups, −0,36R |
| Re-test du 2026-08-11 | grade B, **n=23** | grade C, **n=62** |

Mêmes populations, mêmes effectifs, même détecteur. Ce qui a changé,
c'est l'**instrument de mesure** : le gate 2.0 séparait les deux bras
et publiait les deux chiffres ; `analysis/veto22.py`, réécrit pour le
round 2.2, les a poolés en un seul (−0,166R) et n'a jamais lu le champ
`grade` qui portait pourtant la distinction, intact, dans chaque setup.

### Ce que ça dit vraiment

Le test n'était pas « cassé depuis le début ». Il a **régressé** à la
réécriture 2.2. Chaque version de l'instrument (gate 2.0 → gate 2.1 →
veto22) a été revue par rapport à ses propres objectifs, jamais par
rapport aux **capacités de la version précédente**. Deux garanties ont
disparu en silence : la scission par bras de confirmation, et le détail
par régime en mode grille (remis le 2026-08-11).

### La faille structurelle qui l'a rendue invisible

Le projet protège lourdement contre les **faux positifs**
(pré-enregistrement, ligne de veto, planchers de N, validation forward
uniquement) et **pas du tout contre les faux négatifs**. Une mort est
définitive, jamais auditée, jamais comptée comme un risque. Or le
problème actuel du produit est « on ne trouve aucun setup » — dans cet
état, **le faux négatif est l'erreur chère**, et c'est exactement celle
qu'aucun garde-fou ne surveillait.

## 2. Le protocole (règles permanentes)

### P1 — Calibration obligatoire d'un instrument reconstruit

Un instrument de mesure réécrit ne peut être utilisé qu'après avoir
**reproduit un résultat connu de la version précédente**. Les valeurs
de référence sont enregistrées en dur (`CALIBRATION` dans veto22.py) et
vérifiables en une commande. Strict sur les effectifs de population,
tolérant sur les moyennes — parce que la signature exacte du bug de
pooling est un effectif qui change en silence.

Le projet applique déjà ce principe ailleurs : une modification de
renderer ne passe pas sans assertion de rendu, les données live sont
gardées par le smoke test quotidien. La couche recherche ne l'avait
jamais eu.

### P2 — Tout constat empirique devient un test, jamais de la prose

Un fait mesuré qui doit survivre aux réécritures futures est enregistré
dans `docs/RESEARCH-FINDINGS.md` avec **le test qui le maintient
honoré**. La prose dans un doc ne s'exécute pas : « la confirmation CVD
est le fait le plus fort produit par ce gate » était écrit noir sur
blanc depuis le 2026-08-09 et n'a empêché aucune des deux passes
fautives.

Même mécanique que `docs/PANEL-FINDINGS.md`, qui fonctionne déjà pour
la couche produit et n'avait jamais été transposée à la recherche.

### P3 — Une mort se révise si l'instrument qui l'a produite est fautif

Distinction à tenir strictement, parce qu'elle sépare une discipline
saine d'un p-hacking :

- **Reparamétrage** — même instrument, nouveaux paramètres, jusqu'à
  obtenir du vert : **interdit**, c'est la définition du data mining.
- **Re-mesure** — l'instrument était défectueux, on refait la mesure
  avec l'instrument corrigé : **obligatoire**, ce n'est pas une
  seconde chance offerte au setup, c'est l'annulation d'une mesure
  invalide.

La règle actuelle « une grille, un verdict, pas de reparamétrage »
reste, mais elle **présuppose que l'instrument est correct**. Sans P3,
tout bug de mesure devient une condamnation définitive — ce qui vient
d'arriver. *(Amendement à une règle existante : demande l'arbitrage
explicite de Vincent avant d'être considéré comme acquis.)*

### P4 — Revue adversariale des verdicts de mort

Le comex multi-IA revoit les plans produit ; il n'a jamais revu un
**verdict**. Une mort de famille passe désormais par une question
adversariale : *quelle scission de population ou de régime manque avant
de faire confiance à ce chiffre ?* Filet de sécurité, pas mécanisme
principal — P1 et P2 sont ce qui a des dents.

## 3. Le plan

### Chantier 1 — Les mécanismes d'intégrité *(en cours, délégué Sonnet)*

Le registre `RESEARCH-FINDINGS.md` (P2) et le mode `--calibrate` de
veto22 (P1), avec leurs tests. Petit, exécutable, empêche la récidive
de la classe exacte de bug. **Modèle : Sonnet** — spécification close,
travail mécanique.

### Chantier 2 — Carte de couverture + une famille TPO spécifiée

L'angle mort TPO n'est pas un oubli isolé, c'est le symptôme d'une
recherche pilotée par *« qu'est-ce qui est facile à calculer avec nos
données »* plutôt que par une taxonomie des approches de trading. Sans
carte de couverture, un angle mort est structurellement invisible.

Vérifié dans le code le 2026-08-11 : on calcule un profil de **volume**
(`vprofile`, `volume_profile`) — et grossier, tout le volume d'une
bougie est assigné au seul prix typique (h+l+c)/3, sans distribution
sur la range. La dimension **temps** du TPO (combien de périodes ont
traité à chaque prix) est totalement absente, ainsi que day type,
single prints, poor high/low, excess. Ce qui a été testé du cadre, ce
n'est qu'une mécanique adjacente (IB break-retest), morte de débit.

Livrables : une carte de couverture des grandes familles d'approches
(auction/market profile, orderflow, positionnement/dérivés,
statistique/temporel, cross-asset, microstructure) avec l'état testé /
non testé de chacune ; puis **une famille TPO spécifiée pour de vrai**,
au format falsifiable, passée au comex puis au veto. **Modèle : Fable**
(conception) puis Sonnet (implémentation).

### Chantier 3 — Agent par setup, en défenseur adversarial

L'idée de Vincent, avec le mandat inversé : l'objectif n'est **pas**
« optimise jusqu'à trouver du vert » (qui produit mécaniquement un faux
positif sur un historique fini), c'est **« rends la mort de ce setup
honnête »**. Son livrable est un *test corrigé*, jamais un setup
promu ; il n'a pas le droit de déclarer un edge — seul le forward le
peut. Première mission : auditer les 8 morts enregistrées avec
l'instrument corrigé.

Deux contraintes à trancher avant de construire :

- **Goulot d'exécution** : les agents ici n'atteignent pas les API de
  marché (géo-bloqué) ; tout passe par le canal sonde, une commande à
  la fois, ~40 s l'aller-retour. Une galaxie orchestrée depuis le
  conteneur de dev serait étranglée. La version autonome demande un
  **runner d'agents sur le VPS** — vrai chantier, pas un réglage.
- **Comparaisons multiples** : N agents cherchant en parallèle
  *multiplient* le risque de faux positif, sauf si le budget de
  recherche de chacun est déclaré et si leurs trouvailles alimentent le
  forward, jamais le verdict.

**Modèle : Fable** pour l'architecture (décision de protocole), Sonnet
pour la construction ensuite.

## 4. Statut

- **2026-08-11** — T1 sweep-reclaim dé-veto (docs/RULESET.md) ;
  diagnostic de population automatique sur chaque passe de grille
  (PR #233) ; chantier 1 délégué ; chantiers 2 et 3 en attente de la
  passe Fable (`analysis/consultations/2026-08-11-research-architecture.md`)
  et de l'arbitrage de Vincent sur P3.
