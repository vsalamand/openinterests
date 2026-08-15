# Intégrité de la recherche — finding, protocole, plan

Ouvert le 2026-08-11 après la découverte que **T1 sweep-reclaim avait
été tué par une régression d'instrument, pas par le marché** (Vincent :
*"c'est grave ce genre d'erreurs. La discovery de trade setups est au
cœur du produit agent… comment éviter ce type de failles critiques à
l'avenir ?"*). Ce document est la réponse : le diagnostic précis, les
règles permanentes qui en découlent, et le plan de chantiers. Sa
section **Statut** est tenue à jour comme celle de GALAXY-ROADMAP.

## 1. Le finding

### La preuve, en deux lignes

| | Confirmé CVD | Non confirmé |
|---|---|---|
| Gate 2.0 (docs/INTRADAY-V2-SPEC.md) | **23** setups, +0,38R | **62** setups, −0,36R |
| Re-test du 2026-08-11 | grade B, **n=23** | grade C, **n=62** |

Mêmes populations, mêmes effectifs, même détecteur. Ce qui a changé,
c'est l'**instrument de mesure** : le gate 2.0 séparait les deux groupes
et publiait les deux chiffres ; `analysis/veto22.py`, réécrit pour le
round 2.2, les a poolés en un seul (−0,166R) et n'a jamais lu le champ
`grade` qui portait pourtant la distinction, intact, dans chaque setup.

### Ce que ça dit vraiment

Le test n'était pas « cassé depuis le début ». Il a **régressé** à la
réécriture 2.2. Chaque version de l'instrument (gate 2.0 → gate 2.1 →
veto22) a été revue par rapport à ses propres objectifs, jamais par
rapport aux **capacités de la version précédente**. Deux garanties ont
disparu en silence : la scission par groupe de confirmation, et le détail
par régime en mode grille (remis le 2026-08-11).

### La faille structurelle qui l'a rendue invisible

Le projet protège lourdement contre les **faux positifs**
(protocole figé avant test, ligne de veto, n minimum, validation forward
uniquement) et **pas du tout contre les faux négatifs**. Une mort est
définitive, jamais auditée, jamais comptée comme un risque. Or le
problème actuel du produit est « on ne trouve aucun setup » — dans cet
état, **le faux négatif est l'erreur chère**, et c'est exactement celle
qu'aucun garde-fou ne surveillait.

## 2. Le protocole — v2, après le comex

Le plan v1 a été noté **2/5, 3/5, 2/5, 2/5** par quatre comex
indépendants (unanimité : ne pas lancer). Un round 2 leur a demandé
d'ÉCRIRE le plan qui vaudrait 5/5 ; ce qui suit est la synthèse de
leurs quatre propositions, avec les convergences unanimes marquées.

**Le principe directeur** (formulation de Fable, retenue) : *rendre
chaque verdict de mort aussi coûteux à prononcer qu'un verdict de vie,
et visible par le seul humain du système.* Le faux négatif coûte cher
parce qu'il est invisible — la parade n'est pas plus de recherche.

### P1 — Calibration, renforcée en « Golden Deck »

Un instrument reconstruit doit reproduire un résultat connu avant
usage. **Renforcement (ChatGPT)** : le jeu de référence n'est pas un
couple de chiffres mais un **Golden Deck** — un lot de cartes
historiques hashées avec leurs résolutions attendues, rejoué à
l'identique. 20 cartes en semaine 1, 200 ensuite. Échec = build rouge,
sans exception.

### P2 — Findings exécutables, qui FONT ÉCHOUER le build

Amendé sur un point unanime : un finding n'est plus un avertissement.
**Invariant de stratification** : tout champ que le détecteur produit
(`grade`, confirmation de flux, régime) **DOIT** apparaître dans
l'agrégat — sinon build rouge. C'est le bug sweep-reclaim transformé en
garde-fou. Contrainte de lisibilité (ChatGPT) : **30 assertions actives
maximum**, au-delà on fusionne ou on supprime — un registre illisible
est une dette, pas un actif.

### P3 — Re-mesure ≠ reparamétrage — formulation v2

La v1 (« défaut démontré ») a été jugée plaidable par trois voix sur
quatre. Version consolidée, union des trois propositions les plus
strictes :

> Une réouverture de verdict exige une **Défaillance de Mesure**
> démontrée, c'est-à-dire les trois à la fois : **(a)** la ligne de
> code, requête ou dérivation fautive **citée** ; **(b)** un
> **contre-exemple minimal reproductible** qui viole un invariant
> nommé (stratification perdue, agrégat incohérent, résolution non
> déterministe) ; **(c)** un **test end-to-end** qui échoue AVANT le
> correctif et passe APRÈS. Signature du Risk obligatoire. Chaque
> réouverture consomme **1 jeton d'un quota de 2 par trimestre, toutes
> familles confondues** ; quota épuisé = la demande attend le
> trimestre suivant, sans exception. Le doute, l'intuition et « les
> résultats ont changé » sont irrecevables par construction. Toute
> demande, acceptée ou refusée, s'inscrit au registre avec son motif.
> **Si la re-mesure corrigée reste négative, la famille est verrouillée
> définitivement** — une famille ne se rouvre pas deux fois.

Le (c) est ce qui rend la règle inattaquable : un test qui échoue avant
et passe après n'est pas une opinion.

**Le quota est FIXE et PUBLIC — pas d'arbitrage au cas par cas**
(Grok, round 3 : *« rendre le quota P3 fixe (2/trimestre) et public,
sans arbitrage Vincent »*). Un quota discrétionnaire est un quota mou :
chaque demande devient une négociation, ce qui est exactement le
« plaidable » que la v1 cherchait à fermer.

### P4 — Revue adversariale des morts, time-boxée

Gardée mais rendue exécutable (elle n'avait aucun exécutant) : chaque
verdict de mort produit une **fiche d'une page** — stratification et
dénominateur de comparaisons multiples imprimés — revue en **15
minutes hebdomadaires**. Issue : *confirmé / rouvert via P3 /
insuffisant, à compléter*.

## 3. Les chantiers — v2

**En clair** (Vincent, 2026-08-11 : *"présente le plan de façon simple à
comprendre car les noms de chantiers ne sont pas clairs. À quoi
servent-ils et en quoi le produit est meilleur après"*). Les lettres
sont des étiquettes de suivi ; ce tableau est ce qu'elles veulent dire.

| # | Nom clair | À quoi ça sert | Le produit après |
|---|---|---|---|
| A | **Le garde-fou de mesure** | Empêcher qu'un chiffre agrégé cache une sous-population qui bouge à l'inverse | Une famille ne peut plus mourir d'une erreur d'arithmétique en silence — le build casse |
| A′ | **Le seuil de sélection mesuré** | Le « 4 axes sur 6 » qui rejette les setups a été choisi, jamais mesuré | Le seuil devient une courbe mesurée ; s'il est trop strict, on récupère des setups qu'on jetait |
| B | **Le vrai profil de volume** | Le code écrase le volume d'une bougie sur un seul prix, ce qui interdit toute une école | Débloque le Market Profile / TPO — la grammaire des zones de valeur |
| C | **La rotation des écoles de trading** | On ne couvre qu'une fraction des grandes familles de setups | Chaque quinzaine une école est explorée à fond : un candidat, ou un verdict écrit de stérilité |
| D | **La puissance statistique** | Un an de BTC seul ne donne jamais assez de trades pour trancher | Le même temps produit plusieurs fois plus de preuves, sur plusieurs instruments |

Le fil : A garantit que le chiffre est honnête ; A′ arrête de jeter des
setups sur un seuil arbitraire ; B ouvre une école qu'on ne savait pas
lire ; C systématise l'exploration ; D fait arriver les réponses en
semaines plutôt qu'en mois.

**Ce qui est SUPPRIMÉ, à l'unanimité des quatre voix** : l'architecture
multi-agents LLM. *« Cinq agents-domaines sur un VPS de 961 Mo avec un
canal séquentiel à 40 s, c'est de l'organigramme, pas de
l'infrastructure. »* Remplacée par un **pipeline Python déterministe,
séquentiel, sans LLM** — 0 $ d'API, 0 Mo gaspillé, et le compte des
comparaisons multiples reste trivialement auditable.

### Chantier A — Invariant de stratification + Golden Deck *(semaine 1)*

- **Livrable** : test end-to-end flux → cartes → résolution → agrégat,
  qui **fait échouer le build** si un champ de stratification
  disparaît ou si la somme des sous-populations ≠ total. Golden Deck
  minimal (20 cartes) branché.
- **Fin** : build rouge sur une régression simulée (perte de `grade`).
- **Coût** : 1-2 j humains, 0 $ API, RAM de test seulement.
- **Échec** : gel de toute nouvelle recherche — sans cet invariant on
  fabrique des faux négatifs en continu.

### Chantier A′ — `SELECT_MIN` n'a jamais été mesuré *(après A, en parallèle de B)*

`SELECT_MIN = 4` sur six axes de confluence décide quels setups
détectés sont SÉLECTIONNÉS. **Ce 4 a été choisi, jamais dérivé** —
exactement la classe de défaut de la ligne de veto à −0,15R, qui avait
tué une famille réelle et vaut −0,875R une fois recalculée. Et il est
**inmesurable par replay** : sous R-03, quatre des six axes sont `None`
dans un état reconstruit, la règle « non jugeable = défavorable »
plafonne tout setup rejoué à 2/6, donc aucun setup ne peut jamais être
sélectionné dans un backtest. C'est le filtre le plus restrictif du
système et il est resté intact pendant que tout le reste s'assouplissait.

**Ne pas choisir un nouveau seuil — faire trancher le forward.** Chaque
détection journalise des groupes témoins parallèles ; la production reste
à 4 pendant toute la mesure ; coût nul (même détection, une étiquette
de plus par carte, zéro appel LLM, zéro capital).

Validé par le panel le 2026-08-11 — **4 voix sur 4 « OUI AVEC
AMENDEMENT »** (notes 4 / 3,8 / 3,5 / 3). Les amendements, tous
adoptés :

- **UN SEUL test pré-enregistré, pas trois comparaisons par paires**
  (unanimité). Une hypothèse de **monotonie** (« R croît-il avec le
  seuil ? », test de tendance) évaluée en **procédure hiérarchique
  fermée** (Gemini : *step-down gatekeeping* — tendance globale, puis 3,
  puis 4, puis 5 sous contrôle d'erreur familiale). C'est **ce qui
  achète le jeton unique** : sans lui, trois verdicts distincts coûtent
  trois jetons sur un budget de quatre. Le choix du seuil gagnant suit
  une règle fixée d'avance (le plus grand seuil dont la borne basse de
  l'IC de l'uplift vs `raw` est > 0), jamais un choix a posteriori.
- **Le N=40 poolé est un leurre** (Fable, la critique la plus dure) :
  les groupes emboîtés partagent l'essentiel de leurs setups et ne
  diffèrent que par la **bande frontière** — les setups à score
  exactement 3, exactement 4. Le N de la comparaison, c'est cette
  bande, plusieurs fois plus petite. La lecture porte sur les
  **cohortes frontières**, pas sur le total poolé, et le dire est
  obligatoire.
- **Lire l'uplift contre `raw`**, pas seulement l'ordre entre seuils
  (ChatGPT) : l'objet mesuré est la valeur ajoutée de la sélection.
- **Geler la règle « non jugeable = défavorable » pendant la fenêtre**,
  journaliser le **score exact 0-6** et un **compteur d'axes
  manquants**, et lire la performance conditionnée à la complétude —
  sinon on mesure la disponibilité des flux, pas la confluence.
- **Fenêtre maximale** (siège Risk de Fable) : sans timeout, le groupe
  ≥5 ne résout jamais et la question reste ouverte indéfiniment.
- Verdict sur **3 / 4 / 5** ; 2 et 6 journalisés en descriptif
  seulement (≥2 ≈ le groupe brut, ≥6 n'atteindra pas son N dans la
  fenêtre).
- Pré-écrit avant collecte (Grok) : **si aucun seuil ne domine, c'est
  la couche de sélection entière qui est en cause, pas son seuil.**

**Dissidence enregistrée** : Grok compte 3 jetons sans échappatoire et
veut deux groupes seulement (≥3 et ≥5) ; il place aussi le chantier après
B. Retenu contre lui : la procédure hiérarchique fermée est une
construction statistique standard, et les trois autres voix la jugent
suffisante pour ramener le coût à 1 jeton. Si elle n'est pas gravée
avant la collecte, sa lecture est la bonne et le chantier coûte les
trois quarts du budget du trimestre.

- **Livrable** : groupes témoins ≥3/≥4/≥5 journalisés avec le score exact
  et le compteur d'axes manquants ; le protocole de lecture (test de
  tendance, gatekeeping, règle de choix du seuil, fenêtre max) écrit
  et pré-enregistré AVANT la première carte.

**LIVRÉ le 2026-08-11**, avec un mécanisme MEILLEUR que celui que le
panel a noté, et c'est dit ici plutôt que passé sous silence. Le panel
a validé « des groupes témoins parallèles à ≥3/≥4/≥5 ». Ce qui est câblé :
le **score exact ride chaque carte du groupe brut**, et les seuils sont
donc **dérivés à la lecture** au lieu d'être dupliqués en cartes.
Même courbe, aucune multiplication de cartes, aucun changement de
dedupe, production intacte — et surtout la condition que les quatre
voix ont attachée à leur accord devient STRUCTURELLE : une population
lue une fois ne peut pas se transformer par accident en trois verdicts
par paires. Chaque carte porte aussi `sel_missing`, le nombre d'axes
**non jugeables** (par opposition à jugés défavorables) : c'est ce qui
rend le « suspect suivant » mesurable au lieu d'argumentable.

La lecture est `analysis/select_min_read.py`, écrite avant la première
carte scorée : une hypothèse unique de monotonie (Jonckheere +
permutation déterministe, graine fixe), en **gatekeeping hiérarchique
fermé** — si le test de tendance échoue, les upliftes par seuil ne sont
même pas lus ; le gagnant suit une règle fixée d'avance (le plus grand
seuil dont la borne basse d'IC dépasse zéro) ; le N qui compte est la
**bande frontière** (score exactement 3 ou 4), le N poolé étant affiché
étiqueté comme le chiffre flatteur qu'il est ; une fenêtre maximale de
120 jours force la lecture ; et le résultat nul est pré-écrit — si
aucun seuil ne domine, le finding porte sur la COUCHE de sélection, pas
sur son seuil.
- **Fin** : lecture au N frontière atteint, ou fenêtre expirée.
- **Coût** : ~1 j humain, **0 $ d'API**, stockage négligeable.
- **Échec** : si aucun seuil n'ordonne, on ne re-paramètre pas — on
  ouvre le suspect suivant, qui est déjà nommé ci-dessous.
- **Ordre** : APRÈS le chantier A. Sans l'invariant de stratification,
  une étiquette de groupe peut disparaître de l'agrégat en silence —
  c'est-à-dire exactement le bug R-01, reproduit sur la mesure censée
  le réparer. Deux voix voulaient la semaine 1 en parallèle de A ;
  l'argument de dépendance l'emporte.

### Le suspect suivant, nommé maintenant

Trois voix sur quatre disent que le vrai problème n'est peut-être pas
le seuil mais **la règle « axe non jugeable = défavorable »**, et la
formulation de Gemini est la plus tranchante : *« le système ne valide
pas un seuil de confluence mathématique : il mesure la fréquence à
laquelle l'infrastructure capture les données de flux. Si les flux
tombent lors des pics de volatilité, la sélection filtre la qualité du
réseau, pas la qualité du setup. »* C'est un chantier séparé avec son
propre jeton (Fable) — il n'est pas fondu dans A′, il est **inscrit
ici pour ne pas être redécouvert dans six semaines**. Le compteur
d'axes manquants exigé par A′ est précisément ce qui le rendra
mesurable.

### Chantier B — Le vrai profil de volume *(semaines 2-3)*

- **Livrable** : remplacer l'approximation `(H+L+C)/3` par une vraie
  distribution par **bins de prix** (POC/VAH/VAL dérivés), testée
  contre un profil de référence.
- **Fin** : le test de calibration passe, RAM < 200 Mo.
- **Coût** : 2-4 j humains, 0 $ API, ~15 Mo permanents.
- **Échec** : le chantier TPO est **annulé, pas dégradé** — on ne
  construit pas Market Profile sur une approximation.

**LIVRÉ le 2026-08-11.** `spread_profile` répartit le volume d'une
bougie sur les bins qu'elle a réellement traversés, uniformément sur
`[low, high]` — la seule répartition qui ne prétend pas connaître une
distribution intra-bougie inconnaissable sans données tick. Calibré
contre une vérité terrain construite par agrégation : une bande de
prints dont le profil vrai est calculé directement, puis repliée en
bougies 5m et 1h que les primitives doivent retrouver. Résultat sur
1h — l'intervalle du profil hebdomadaire des briefs :

| | POC | VAL | VAH | bins |
|---|---|---|---|---|
| vérité | 100000 | 100000 | 100500 | 7 |
| `(h+l+c)/3` | 100400 | 100200 | 100400 | **2** |
| `spread_profile` | 100100 | 100100 | 100500 | 7 |

L'ancienne écrase un profil de sept niveaux en deux et place le POC à
quatre bins de la vérité. La nouvelle est à un bin, et converge encore
sur des bougies plus fines (propriété testée, pas supposée).

**Le produit n'est PAS basculé dessus, et c'est délibéré.** POC, VAH et
VAL alimentent les briefs, les niveaux des plans et le `context` hashé
des cartes : les déplacer est un changement de RULESET versionné, pas
un refactor — et swing-2.2 vient de lancer sa cohorte. La bascule est
une décision de Vincent avec son bump de version ; la primitive est
prête et le chantier C l'utilise côté recherche dès maintenant.

### Chantier C — La rotation des écoles *(semaines 3+)*

**AMENDÉ le 2026-08-11, Vincent : *« pourquoi ne pas les jouer en
parallèle sur le même jeu de données / cycle ? »*** Il a raison, et la
version sérielle confondait trois choses de coûts opposés :

| | Coût réel | Donc |
|---|---|---|
| **Détecter et journaliser** | **nul** — les détecteurs tournent indépendamment sur les mêmes bougies | **parallèle** |
| **Concevoir un détecteur** | l'attention de l'agent ; cinq détecteurs à moitié pensés valent moins qu'un bien pensé | **sérielle** |
| **Revendiquer un résultat** | 1 jeton sur 4 du budget partagé | **plafonné** |

Le budget de comparaisons multiples ne mord qu'à la REVENDICATION, pas
à la collecte. Or une rotation sérielle sur cinq domaines fait démarrer
la collecte cross-asset dans **dix semaines**, et le temps calendaire
ne se compresse pas : si le cross-asset porte un edge, on l'apprendrait
dix semaines trop tard. C'est le faux négatif que tout ce document
combat, réintroduit par ce document. Même erreur de raisonnement que
*« les groupes témoins supplémentaires diluent le temps jusqu'à la
preuve »*, corrigée deux jours plus tôt.

**Donc : la CONCEPTION tourne (un domaine à la fois, deux semaines),
la COLLECTE ne tourne pas — un détecteur livré ne s'arrête plus.** Ce
qui survit de la rotation est ce qui vaut : elle force un verdict ÉCRIT
par domaine, ce qui empêche de dériver sans jamais conclure.

**Deuxième amendement, même échange** : le **temporel n'est
probablement pas une école de setups mais un axe de conditionnement.**
« L'open de New York est plus volatil » n'est pas un trade, c'est un
filtre sur les autres familles — et depuis le chantier A, découper par
séance est gratuit et automatique. Il ne mérite sans doute pas un
créneau de conception ; il mérite d'être une colonne dans chaque
lecture.

- **Un seul mandat actif, 2 semaines par domaine.** Ordre imposé par
  la dépendance : **orderflow d'abord** (ne dépend pas de B), puis
  auction/TPO une fois B livré, puis positionnement, temporel,
  cross-asset.
- **Livrable par domaine** : carte de couverture + soit 1 candidat
  pré-enregistré en groupe témoin, soit un verdict écrit « domaine
  épuisé », soit une demande P3.
- **Budget p-hacking** : **dénominateur unique partagé** entre tous
  les domaines, imprimé à chaque verdict. Cinq domaines ne font pas
  cinq budgets.
- **Coût** : ~4 h humaines par quinzaine, < 5 $/mois d'API.
- **Échec** (aucun candidat en 10 semaines) : on l'écrit noir sur
  blanc — *« les écoles classiques ne rendent rien sur cet univers »*
  — et on pivote la question de recherche au lieu de tourner en rond.

**MÉCANISME LIVRÉ le 2026-08-11** (la rotation elle-même court sur des
quinzaines ; ce qui est livré est ce sans quoi elle ne veut rien dire) :

1. **La carte de couverture** — `docs/COVERAGE-MAP.md`, réponse directe
   à *« le TPO est une des bases du trading, c'est impossible que ça ne
   passe pas nos reviews »*. Il avait raison, et la raison de la faille
   est que **rien n'écrivait la liste des écoles** : on ne remarque pas
   une case absente d'un tableau qui n'existe pas. Résultat : deux
   domaines entiers — **temporel** et **cross-asset** — n'ont jamais
   reçu une seule hypothèse. Un test vérifie que la carte et le
   dénominateur ne divergent pas.
2. **Le dénominateur partagé** — `analysis/denominator.py`. Il vivait
   dans `veto22.py` et ne comptait que l'intraday : les cinq familles
   mortes côté swing étaient gratuites, et chaque verdict intraday
   imprimait un compte plus petit que la réalité — la forme R-01
   appliquée au compteur lui-même. Le compte passe de **11 à 17**, le
   risque familial de 43 % à **58 %**.
   Une clause de pardon a été écrite puis retirée dans l'heure : une
   passe fautive a quand même consommé un regard sur la donnée, et
   « invoquer un défaut d'instrument pour récupérer du budget » est
   exactement l'incitation que P3 ferme, réapparue dans le compteur.
   Donc la mort poolée de T1 compte, ET sa ré-entrée CVD compte.

### Chantier D — La puissance statistique *(reformulé après le round 3)*

La version soumise (« 40 candidats par sprint ») a été notée **2/5**,
et la critique est arithmétiquement imparable : *« 40 candidats contre
un dénominateur partagé = tension non résolue ; le budget de
comparaisons multiples explose mécaniquement »*. Vérifié — avec le
dénominateur que ce même plan introduit, `1 − 0,95^n` vaut **87 % à
n=40** et **99 % à n=100**. Le chantier D, tel qu'écrit, **détruisait
le garde-fou que le reste du plan installe.** Contradiction interne,
attrapée par le comex, pas par moi.

Le plafond dérivé, à la manière de la ligne de veto : pour tenir un
risque familial ≤ 20 % à 5 % par test, `n ≤ log(0,80)/log(0,95)` ≈
**4 hypothèses**. Pas 40. Et à correction de Bonferroni, 40 tests
exigeraient un seuil par test de 0,00125 — inatteignable avec un IC de
±0,4R à n=20.

**Donc le levier contre le faux négatif n'est pas le DÉBIT, c'est la
PUISSANCE.** Plus d'hypothèses sans puissance ne produit pas des
découvertes, ça produit du bruit qu'on ne peut pas lire — ce qui est
une autre façon de fabriquer des faux négatifs. Ce qui augmente
réellement la puissance : **le temps** (le forward s'accumule tout
seul) et **la largeur d'instruments** (le même N s'accumule plus vite
sur BTC+ETH+SOL que sur BTC seul — les alts sont déverrouillés depuis
l'étape 2 de la feuille de route).

**Les instruments : SOL *et* HYPE** (2026-08-11, Vincent : *"pour D, à
mon avis HYPE a plus de sens que SOL"*, puis *"autant avoir les 2"*
une fois les données mesurées). Ils ne jouent pas le même rôle, et
c'est ce qui justifie les deux — sondé sur le VPS :

| | historique 1d | 5m (granularité de recherche) | rôle |
|---|---|---|---|
| SOL | ≥ 5,5 ans | Binance depuis 2020 | **profondeur de régimes**, donc vetoable par replay |
| HYPE | ~1,6 an | HL, **~2 semaines** | **avantage de données**, forward uniquement |

HYPE est listé sur Hyperliquid (232 perps) et **absent de Binance** ;
HL ne sert le 5m que sur une quinzaine de jours. Il ne peut donc pas
être backtesté — mais c'est le seul instrument où notre avantage de
données existe déjà : la cohorte de top traders qu'on archive trade sur
ce carnet. Et la collecte ne se rattrape pas, exactement comme la
cohorte témoin : chaque jour non archivé est perdu définitivement. Donc
SOL entre par le replay, HYPE entre par l'archive forward, et le fait
qu'aucun veto ne puisse jamais s'appliquer à HYPE est écrit ici plutôt
que découvert au moment de lire un résultat.

- **Livrable** : chaque candidat pré-enregistré tourne sur TOUS les
  instruments disponibles dès sa naissance, et le plafond du sprint
  est **dérivé du budget statistique**, jamais choisi.
- **Porte d'entrée** (Fable) : A vert en production 4 semaines
  consécutives + un cycle C complet. Pas avant.
- **Échec** : on revient à un candidat par sprint — mieux vaut une
  hypothèse lisible que dix illisibles.

**LA MOITIÉ IRRÉVERSIBLE LIVRÉE le 2026-08-11 ; la porte reste
fermée.** Le chantier ne peut pas être fini aujourd'hui — sa propre
porte exige quatre semaines de production, et la respecter compte plus
que de cocher une case. Mais il se décompose en deux moitiés dont une
seule peut attendre :

- **Émettre des cartes sur SOL et HYPE : PAS FAIT.** Aucune carte,
  aucun groupe, aucune place dans une lecture. C'est ce que la porte
  garde.
- **Archiver leurs bougies : FAIT, aujourd'hui.** Les venues servent
  une fenêtre bornée et ne rétro-remplissent jamais — HL ne donne le 5m
  que sur ~2 semaines. Un candidat né dans six semaines ne pourra donc
  être mesuré que sur les instruments dont la capture a commencé AVANT
  lui. C'est l'argument de la cohorte témoin (*"pourquoi ne pas
  commencer tout de suite ? — la collecte ne se rattrape pas"*),
  appliqué aux instruments au lieu des cartes.

`archive_instrument` tourne à chaque passe du scan, best-effort : SOL
via Binance, HYPE via un nouveau lecteur de bougies Hyperliquid (même
forme de ligne que Binance — deux formes pour un concept est le défaut
de doublon que ce projet paie en boucle). Un échec d'archive ne casse
jamais le labo vivant, ce qui est testé et pas seulement affirmé.

### Contrat de sortie, si la recherche reste stérile

Exigé par ChatGPT et Fable : la clause « on pivote la question » était
vague (*« pivoter vers quoi ? »*). Les options sont donc **pré-écrites
maintenant**, avant de savoir laquelle on prendra — changer d'univers
(alts, RWA), changer d'horizon (le swing plutôt que l'intraday),
changer de données (acheter un axe qu'on n'a pas), ou arrêter la
recherche de setups et exploiter ce qui existe. La décision devient
exécutive au bout de 10 semaines sans candidat, et le dashboard porte
le « prochain pari » en permanence.

## 4. La surface de lecture

Les quatre voix ont chacune inventé un nouveau fichier. **Elles ne
savent pas que la surface existe déjà** : le dashboard HTML est, par
décision du 2026-08-08, l'endroit où vit l'ÉTAT. Un bloc **« État de la
recherche »** y est ajouté plutôt qu'un quatrième artefact —
familles vivantes/mortes/en témoin avec N et R, domaine en rotation,
jetons P3 consommés/restants, santé des invariants, et — tant que A′
tourne — **le N de la bande frontière** de la courbe de seuils, jamais
le N poolé qui flatte. Règle de lisibilité (ChatGPT) : **si ça dépasse
un écran, c'est un bug produit**.

## 5. Ce que ce plan NE FAIT PAS

- Pas de multi-agents LLM. Jamais sur 961 Mo.
- Pas de couverture des cinq écoles en parallèle — une à la fois ou rien.
- Pas de backtest de la couche de sélection : impossible par données
  (R-03), et on ne prétend pas le contraire.
- Pas de publication : tout reste témoin.
- Pas de promesse d'edge — on produit un protocole et des cartes
  falsifiables, rien de plus.

## 6. Statut

- **2026-08-11 — CHANTIER A LIVRÉ.** L'invariant de stratification
  (`openinterests.research.strata`) et le Golden Deck
  (`openinterests.research.golden`, 20 cas) sont câblés, et le critère
  de fin est tenu : `test_a_pooled_aggregate_fails_the_build` fait
  échouer le build sur la régression simulée exacte — un `grade` que le
  producteur pose et que l'agrégat ne mentionne pas. L'invariant
  découvre les axes au lieu de les déclarer, parce qu'un registre
  d'axes connus aurait raté `grade` exactement comme le code l'a raté.
  **Le câblage a trouvé le bug encore vivant** : `replay22` construisait
  toujours ses lignes sans `grade`, trois jours après le diagnostic de
  R-01 — le mode grille avait reçu son filtre `--grade`, le chemin
  poolé n'a jamais porté le champ. Corrigé à la source, et le chemin du
  verdict imprime désormais chaque axe avec sa moyenne avant tout
  verdict, puis sort en code non-zéro s'il ne rend pas compte de sa
  population. Le deck a lui aussi payé : deux désaccords entre la
  dérivation à la main et le résolveur, **les deux étaient mes erreurs
  de dérivation**, aucune un bug du résolveur — un deck-instantané les
  aurait enregistrées en silence et n'aurait rien certifié. Findings
  R-06 et R-07 au registre, avec leurs tests. Effets assertés par
  `deploy/health_check.py`.
- **2026-08-11 — chantier A′ ajouté au plan, validé par le panel**
  (Vincent : *"oui si le panel ia valide ta proposition"*). Quatre voix
  sur quatre « OUI AVEC AMENDEMENT », notes **4 / 3,8 / 3,5 / 3** ;
  aucun refus. Question posée dans
  `analysis/consultations/2026-08-11-select-min.md`, réponses dans le
  log de le script de diagnostic du run 31537268794. Rien n'est encore CÂBLÉ : A′
  s'exécute après le chantier A, et son protocole de lecture doit être
  pré-enregistré avant la première carte. Les deux findings qu'il
  produira (`SELECT_MIN` choisi et non dérivé ; « non jugeable =
  défavorable » mesure la disponibilité des flux) n'entrent PAS encore
  au registre `docs/RESEARCH-FINDINGS.md` : sa règle est « pas de test,
  pas de ligne », et leurs tests naissent avec le câblage.
- **2026-08-11 — audit V1-V5 (swing) : RIEN À REPRENDRE.** Vérifié
  dans `analysis/backtest_structure.py` : cet instrument **ne porte
  aucun des trois défauts** trouvés côté intraday. (a) Il SÉPARE les
  populations et publie les deux (`trades` tradables vs
  `observations` — V1 lit -0,240R tradable ET +0,027R observation) :
  le défaut R-01 est absent. (b) Il a un vrai split IS/OOS avec UNE
  seule lecture hors-échantillon de la meilleure cellule in-sample —
  la discipline anti-mining qui a fait son travail (V2 : IS +0,183R →
  OOS -0,660R, le piège attrapé). (c) Il n'a jamais utilisé de ligne
  de veto : les familles ont été jugées contre une **barre de
  PROMOTION** (net > 0 dans les deux moitiés), ce qui est une
  construction différente et légitime.
  Aucun défaut démontré ⇒ **P3 ne s'applique pas**, aucune re-mesure
  n'est due. Les verdicts V1-V5 tiennent.
  Deux nuances gravées quand même : (1) ces familles ont été jugées
  comme **règles mécaniques autonomes**, pas comme groupes bruts
  alimentant une couche de sélection — ce que le doc lui-même
  concluait déjà (*"the edge burden is entirely on the forward
  selection layer"*), et qui rejoint exactement R-03 ; (2) la clause
  « ne pas rouvrir » repose sur un argument de **comparaisons
  multiples** (*"three protocols already ran on this data"*) — c'est
  sain, et c'est le budget du chantier suivant appliqué correctement
  côté swing avant même qu'on le formalise côté intraday. Le
  précédent est donc à suivre, pas à inventer.
- **2026-08-11** — T1 sweep-reclaim dé-veto (docs/RULESET.md) ;
  diagnostic de population automatique sur chaque passe de grille
  (PR #233) ; chantier 1 délégué ; chantiers 2 et 3 en attente de la
  passe Fable (`analysis/consultations/2026-08-11-research-architecture.md`)
  et de l'arbitrage de Vincent sur P3.
