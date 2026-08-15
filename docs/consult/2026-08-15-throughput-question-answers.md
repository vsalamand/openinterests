# Réponses — 2026-08-15-throughput-question.md

Lentille : Comex multi-IA, 4 voix sur 4. Trace reprise du log de sonde
(le VPS ne peut pas pousser). Notes : claude 2/5, gemini 2/5, grok 2/5,
chatgpt sans note chiffrée.

## claude [claude-fable-5] — NOTE: 2/5

> Ne pas lancer. Le produit lecteur perd −0,473 R/trade et un contrôle
> mécanique 2R le bat. Mais le diagnostic est enfin correct : le problème
> n'est pas le débit, c'est (a) une attribution lue sur le mauvais bras
> et (b) une perte silencieuse non journalisée.

**CEO** — Le recadrage §2 est le bon travail ; risque de dérive :
reconstruire les règles de sélection (Q8) avant d'avoir réparé la lecture
qui les mesurerait. Séquence : mesurer d'abord, régler ensuite.

**CPO** — Q7 : non, la sélection labo n'est pas la priorité lecteur. Le
lecteur reçoit des briefs perdants aujourd'hui ; geler ou passer le
produit en shadow jusqu'à ce que le maillon sélection soit mesuré
proprement est la seule position défendable.

**Risk** — Q5/6 : dériver le maillon à la lecture sur la population `raw`
est une **lecture descriptive légitime** (le score était pré-porté). Ce
qui est interdit : **choisir** un nouveau seuil sur ces mêmes 17 cartes.
La sonde grille effectivement l'échantillon — tout seuil candidat issu
d'elle doit être pré-enregistré et jugé uniquement sur cartes **futures**,
hors échantillon.

**CTO** — Q1 : le §2 tient si l'émission `raw` est inconditionnelle
post-détection ; à vérifier par assertion détection==émission. Q2 : ne
créez PAS de cartes fantômes à axes `None` (contamination des
dénominateurs) ; forme correcte = ligne de comptage horodatée avec la
raison. Q3 : `selected` devient mort pour l'attribution mais garde une
valeur d'archive d'émission (fills, dédoublonnage) — cessez de le lire,
ne le supprimez pas encore. Q4 : à 10×, cassent en silence : le résolveur
(chevauchement de fills entre cartes corrélées), les quotas API, et
`LINK_MIN_N` qui devient trivialement satisfait par des cartes non
indépendantes.

**CRO** — Rien à vendre : « notre contrôle bête nous bat » tue tout
pitch. Le bras `raw` à +0,488 R/trade (n=17) est la seule graine
d'histoire — n trop faible pour la raconter.

**CDO** — Le lecteur voit un produit à −14,18R ; l'honnêteté du dashboard
(afficher le contrôle) est un atout de confiance, pas une faiblesse.

**CFO** — La sonde et la journalisation axis_gate tiennent dans 50$/mois ;
10× de cartes exige un chiffrage résolveur/API avant décision.

**Trois améliorations qui gagnent le plus :**
1. Corriger `r_attribution` : dériver le maillon sélection de la
   population `raw` (n=17) via `sel_score`, reléguer `selected` à archive.
2. Journaliser `axis_gate` en lignes de comptage horodatées avec raison.
3. Pré-enregistrer : tout seuil candidat issu de la sonde n'est validé
   que sur cartes futures ; d'ici là, produit lecteur en shadow.

## chatgpt

**CEO** — « Garder toutes les cartes » ne change presque rien sur
`SELECT_MIN` (vous gardiez déjà toutes les `raw` détectées). Ça change
tout sur la **gouvernance** : le vrai sujet est la **traçabilité
end-to-end** (détection → gating → scoring → lecture), pas le débit.

**CTO** — 1) Le §2 tient **si** « setup détecté » == « setup qui passe
axis_gate ». `SELECT_MIN` ne perd rien **dans son univers**, mais
l'univers est déjà filtré par `axis_gate`. 2) Journaliser a du sens :
sinon on perd la capacité de distinguer « pas d'alpha » de « pas de
données ». Type **séparé** `dropped_axis_gate` avec `missing_axes`,
`reason`, timestamp, et **exclusion explicite** des métriques R ; une
simple ligne de comptage est trop pauvre (pas d'audit, pas de corrélation
par symbole/régime). 3) Si `selected` n'ajoute que le seuil appliqué,
c'est un duplicata mort ; s'il encode du dédoublonnage ou de
l'anti-chevauchement, déplacer ces règles en champs sur `raw`. 4) ×10
casse en silence : IO/stockage, latence de résolution, quotas API,
collisions de résolveur, contamination par backfill asymétrique.

**Risk** — 5) Dériver à la lecture est légitime **si** le seuil testé est
**pré-enregistré**, ou en analyse descriptive clairement étiquetée
exploratoire, sans décision. Reparamétrage interdit = choisir le seuil
**après** avoir vu les R par seuil puis le présenter comme test.
Distinction formelle : horodatage + registry immuable. 6) Regarder la
distribution ne grille pas ; regarder **la performance par seuil** grille
la prétention confirmatoire sur ces données.

**CPO** — 7) Oui : la priorité n°1 est que le lecteur perd contre un
contrôle mécanique. 8) Reconstruire la sélection sur : (i) définition du
setup candidat incluant `axis_gate`, (ii) calibration du score sur un set
gelé, (iii) séparation train/test temporelle, (iv) métrique orientée
lecteur (R/trade net de frictions).

**Ce que vous n'avez pas vu** — Le vrai bug n'est pas le seuil : c'est
une **rupture de chaîne causale** entre « candidat » et « mesuré », via
`axis_gate` non journalisé + lecture du mauvais bras. Vous avez un
problème de **définition de population** avant tout problème d'alpha.

## gemini — NOTE: 2/5

**CEO** : on optimise la télémétrie du laboratoire alors que le produit
lecteur perd −14,18R : la priorité stratégique est inversée. **CPO** :
aucune valeur ajoutée pour l'utilisateur final. **Risk** : la sonde du §3
frôle le p-hacking. **CTO** : `axis_gate` doit être journalisé en
métrique d'infrastructure, pas en cartes fantômes qui contamineraient le
résolveur. **CRO** : invendable à −0,473 R/trade. **CDO** : découper
limpidement flux live et historique d'expérimentation. **CFO** : coût
infra nul, mais bande passante dev consommée sur un artefact de données.

**Améliorations** : 1. verrouiller le protocole anti-lookahead avant
d'exécuter la sonde ; 2. télémétrie hors-flux pour `axis_gate` ; 3.
pivot prioritaire sur la baseline du produit — mettre le produit lecteur
sous cloche ou le réaligner sur le contrôle mécanique.

## grok — NOTE: 2/5

**CEO** : « garder tout » sans plan d'exploitation crée une dérive de
périmètre. **CPO** : conserver des cartes non mesurées ne crée aucune
valeur tant que la sélection n'est pas réévaluée. **Risk** : dériver le
seuil après coup viole la clause du 2026-08-11 ; la sonde est déjà un
reparamétrage. **CTO** : `axis_gate` tue sans trace — population fantôme
et dette silencieuse. **CRO/CDO/CFO** : invendable ; deux bras jumeaux au
lieu d'un score dérivé ; le coût explose si n passe à 10×.

**Améliorations** : 1. journaliser `axis_gate` avant tout autre
changement ; 2. figer le protocole de mesure avant de lire les scores ;
3. suspendre la sélection tant que le R cumulé lecteur n'est pas positif
sur 100 trades minimum.

---

4/4 voix ont répondu.
