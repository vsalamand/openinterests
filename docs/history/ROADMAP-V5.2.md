# Machine de trading directionnel Hyperliquid · V5.2 · spécification finale

Version 5.2 amendée et gelée, 31 août 2026. **Remplace V5 et V5.1**
(conservées non modifiées comme trace d'audit — invariant 10). Intègre la revue
adversariale finale : 3 blockers corrigés, 2 corrections proposées rejetées
après vérification (annexe F), 6 degrés de liberté résiduels fermés.

**Statut : ce document est l'EXPERIMENT #1 (bootstrap)** de l'objectif
supérieur — construire à terme la meilleure machine directionnelle
raisonnablement construisible sur Hyperliquid, maximisant la vitesse
d'amélioration du R réel sans que le research contamine le capital en
production (architecture champion/challenger, à concevoir APRÈS le verdict de
cet experiment, jamais avant). La mission d'Experiment #1 est bornée :
déterminer aussi vite et proprement que possible si H1/H2 produisent un
premier portefeuille directionnel crédible et économiquement viable méritant
un petit capital réel. Critère d'exécution : **time-to-information minimal
sans dégrader l'intégrité expérimentale.**

**Les quatre arbitrages de l'annexe C sont RENDUS (Vincent, 2026-08-31)** :
`C_max = 100 000 $` · `J = 15 j/an` · `V = 400 $/j` · tolérance de drawdown
**20 %** · H3 reste en T2, non activée tant que T1 n'a pas de survivant ·
doctrine du pari borné **acceptée**. K5(c) exige donc **≥ 6,2 %/an net à
l'échelle `C_max`** (15×400+250 / 100 000). Enregistrés en annexe G.

---

# Partie 0 · L'invariant directeur

> **Construire une machine de trading directionnel sur Hyperliquid qui maximise
> la probabilité raisonnable de générer du R réel et durable, sous contrainte de
> temps, de capital, de complexité opérationnelle et de risque
> d'overfitting.**

**Règle de gouvernance.** Toute décision de roadmap — un instrument, une
feature, une famille, une analyse, un test, un jour de travail — est arbitrée
par une seule question :

> **« Est-ce que cette décision augmente matériellement la probabilité que la
> machine génère du R réel et durable, compte tenu de son coût et du risque
> d'overfitting ? »**

**Si la réponse est non, incertaine, ou non démontrable : on ne le fait pas.**

Corollaires, opposables à toute proposition future, y compris les miennes :

1. La sophistication, le nombre de features, de familles, d'instruments, de
   données et d'analyses **ne sont jamais des objectifs**. Ce sont des coûts.
2. **Une analyse de plus, c'est un faux positif de plus.** Ajouter une
   hypothèse dégrade le seuil de toutes les autres.
3. Un test dont on connaît déjà le résultat ne se fait pas.
4. Une donnée qu'on ne pourra pas exploiter avant 12 mois n'est collectée que
   si sa collecte est **irréversible et quasi gratuite**.
5. **Le défaut est de ne pas faire.** La charge de la preuve pèse sur l'ajout.

Ce document a été audité contre son propre invariant. Ce qui n'y survivait pas
a été retiré, y compris des éléments que j'avais écrits en V5.1 et dans le
premier jet de la V5.2 (annexe E).

---

# Partie 1 · Les trois tiers

C'est la structure opérationnelle du projet. **Rien ne franchit un tier sans
que le précédent ait produit un survivant.**

| Tier | Définition | Contenu | Règle |
|---|---|---|---|
| **T1 · Nécessaire à un verdict crédible** | Sans cet élément, aucun résultat n'est interprétable | Archivage 4h/1d/funding · univers point-in-time relatif · moteur de résolution unique · fill et stop pessimistes · série journalière + bootstrap · **H1, H2 et le témoin C0** · permutation + invariance de préfixe · parité shadow/backtest · exécuteur + kill switch | **Obligatoire.** Un échec bloque |
| **T2 · Peut améliorer le système** | Peut augmenter le R réel, mais n'est pas nécessaire au verdict | H3 (+ son témoin) · H4 · surface de paramètres · maker au niveau décision · (post-GO : le funding comme feature) | **Ne démarre que si T1 a produit un survivant.** Chaque élément consomme un slot de multiplicité et doit le justifier |
| **T3 · Diagnostique seulement** | Informe, ne décide pas | Contributions par instrument · concentration · corrélations · ventilations par régime et semestre · collecte forward (OI, mark, funding cross-venue) | **Ne bloque jamais, ne fonde jamais une acceptation.** Peut soutenir un rejet ou signaler un défaut |

**Ce que ce découpage retire par rapport au premier jet de la V5.2 :** deux
hypothèses primaires sur quatre passent en T2, un témoin sur deux devient
conditionnel, le modèle de fill `delayed` disparaît, la collecte du flux
WebSocket et des bougies 1m disparaît, les ventilations par régime tombent en
T3. **Le chemin critique perd ~2 jours et la famille confirmatoire passe de 5
tests à 3** (z de 2,33 à 2,13).

---

# Partie 2 · Pourquoi cette chose plutôt qu'une autre

Un bloc = une incertitude réduite. Si un bloc ne réduit aucune incertitude qui
change une décision, il ne se fait pas.

| Bloc | Incertitude réduite | Décision permise | Impact sur le R réel | Coût | Risque d'overfit | **Si on ne le fait pas** | Tier |
|---|---|---|---|---|---|---|---|
| **Archivage 4h/1d/funding** | Aucune — c'est une condition d'existence | Toutes | Indirect mais total | 1 j | Nul | **Rien n'est possible**, et on perd ~1 060 bougies 4h par jour d'attente, définitivement | T1 |
| **Univers point-in-time relatif** | Le résultat est-il un artefact de survivance et de croissance de la plateforme ? | Rend tout résultat interprétable | Élevé — c'est le biais qui a tué le projet précédent | 1 j | Le réduit fortement | Résultat non interprétable, faux positif quasi garanti (le volume HL a été ×13 puis ÷2) | T1 |
| **Moteur : résolution unique, fill et stop pessimistes** | L'edge survit-il à une exécution réaliste ? | GO/NO-GO économique | **Décisif** — c'est là que meurent la plupart des edges papier | 3 j | Le réduit | On mesure un edge papier, exactement l'erreur d'OpenInterests | T1 |
| **Série journalière + bootstrap stationnaire** | Quelle est l'incertitude réelle du résultat ? | Tous les verdicts | Aucun direct ; conditionne tout | inclus | Le réduit | On confond un résultat et du bruit corrélé | T1 |
| **H1 tendance** | Une famille au prior le plus fort porte-t-elle du R sur HL ? | Continuer ou arrêter | **Le plus élevé du document** | inclus | Faible (3 paramètres standards, prime documentée hors crypto) | Le projet n'a pas d'hypothèse principale | T1 |
| **H2 reversal** | Existe-t-il un mécanisme **opposé** qui diversifie ? | Portefeuille à 2 jambes | Élevé — la diversification par mécanisme opposé est le seul gain de Sharpe gratuit | inclus | Faible | Une seule jambe, drawdowns plus profonds, verdict plus fragile | T1 |
| **Témoin C0 (régime seul, panier équipondéré)** | L'alpha vient-il de la sélection ou du simple fait d'être long crypto en tendance ? | Rend tout `Δ` interprétable | **Décisif** — sans lui on peut « réussir » en achetant du bêta | 0,2 j | Le réduit fortement | Toute contribution marginale est illisible ; on peut conclure à un edge qui est un bêta | T1 |
| **Permutation + invariance de préfixe** | Y a-t-il une fuite ? | Valider ou invalider C2 | Élevé — une fuite produit un edge parfait et faux | 1 j | Le réduit | On passe en live sur une fuite. Le mode d'échec le plus coûteux | T1 |
| **Validation + sous-périodes** | Le résultat tient-il hors de la fenêtre regardée ? | Passage en live | Élevé | 1 j | Le réduit | On engage du capital sur un résultat in-sample. *(Le walk-forward glissant est SUPPRIMÉ : à paramètres fixes il est redondant avec la robustesse par sous-périodes — coût sans décision nouvelle)* | T1 |
| **Parité shadow / backtest (14 j)** | Le bot produit-il les signaux du backtest ? | Autoriser le premier ordre | Élevé — c'est le risque d'implémentation n°1 | 0,5 j | Nul | On trade un système différent de celui qu'on a validé | T1 |
| **Exécuteur, réconciliateur, kill switch** | Le système sait-il exécuter sans se perdre ? | Live | Protège le capital | 2 j | Nul | `UNKNOWN` traité comme `FLAT` : le bug le plus cher du trading automatisé | T1 |
| **H3 momentum cross-sectionnel** | Le classement relatif ajoute-t-il au signe absolu ? | Ajout au portefeuille | Moyen ; achète surtout de la cadence | 0,5 j | **Moyen** — corrélation attendue 0,5-0,7 avec H1, et son rendement est dominé par le bêta | On a deux jambes au lieu de trois. Perte modeste | **T2** |
| **H4 fade de funding** | Une variable de **positionnement** porte-t-elle du signal ? | Ajout ; et fixe le prior du programme OI/order-flow | Faible en direct, élevé en information | 0,3 j | Moyen — prior bas | On ignore si le programme positionnement vaut quelque chose. Information perdue, pour un coût quasi nul | **T2** |
| **Surface de paramètres** | L'edge existe-t-il seulement au point choisi ? | Confirme ou infirme la robustesse | Élevé si l'edge est fragile | 0,5 j | **Le réduit** | On ne distingue pas un edge d'un point chanceux | **T2** |
| **Élargissement d'univers** | Y a-t-il assez d'observations pour trancher ? | Évaluabilité | Moyen | 0,5 j | **L'augmente** (instruments plus corrélés, moins liquides, slippage non testable) | Certaines hypothèses restent non évaluables | **T2** |
| **Maker au niveau décision** | Peut-on récupérer 0,03R de friction ? | Amélioration post-GO | Moyen | 1 j | Moyen (biais de sélection de fill) | On reste en taker, ce qui est le cas sans biais | **T2** |
| **Collecte forward (OI, `markPx`, funding cross-venue)** | Prépare 2027 | Aucune aujourd'hui | Nul en V1 | 0,3 j, irréversible | Nul | En 2027, la question order-flow reste non testable. **Retenu parce qu'irréversible et quasi gratuit** (corollaire 4) | **T3** |
| **~~Flux WS `trades` + bougies 1m~~** | Idem | Aucune | Nul en V1 | **Processus permanent, fragile** | Nul | **RETIRÉ** : coût opérationnel réel dans un projet dont le risque principal est opérationnel, pour un bénéfice conditionnel à un projet qui peut ne pas exister | — |
| **~~Modèle de fill `delayed`~~** | Sensibilité à la latence | Aucune | Nul | 0,2 j | Nul | **RETIRÉ** : à 4h le résultat est connu d'avance (corollaire 3). Remplacé par une vérification unique en shadow | — |
| **~~Ventilations par régime et semestre comme critère~~** | — | — | — | 0,3 j | **L'augmente** (fabrique des récits) | **DÉCLASSÉ EN T3** : conservé comme lecture, retiré des critères de décision, sauf une seule robustesse (positif sur ≥ 2 des 3 sous-périodes de 4 mois) | T3 |

---

# Partie 3 · L'économie · l'alpha est en R, l'allocation est séparée

## 3.1 La séparation

> **La recherche ne connaît pas le risque par trade `r`.** Elle produit le R
> annualisé, le drawdown en R, la distribution complète. `r` est **dérivé**
> ensuite d'une tolérance de drawdown que seul Vincent fixe.

```
maxDD_robuste  =  max( quantile 95 % bootstrap du maxDD sur research,
                       maxDD observé sur validation )          ← en R, trajectoires de 365 j
r              =  tolérance_DD_%  /  maxDD_robuste
Rendement_%    =  R_an × r
N_max positions =  3 %  /  r                      ← dérivé, jamais choisi
```

**Le facteur de sécurité de 1,75 du premier jet est supprimé** : c'était une
constante affirmée. Le quantile bootstrap le remplace — il est **mesuré**, et il
porte l'incertitude au lieu de la masquer.

**Pourquoi le `max` avec la validation, et pourquoi ce n'est pas un estimateur
de complaisance.** Le quantile research souffre de deux biais **dans le même
sens** : le portefeuille a été sélectionné sur research (son drawdown y est
mécaniquement flatteur), et le bootstrap par blocs détruit la dépendance de
long terme (il sous-estime les drawdowns de régime). La validation n'a servi
qu'à confirmer, jamais à composer : son maxDD observé est hors sélection. Le
`max` des deux est une règle de **dimensionnement conservatrice** — elle ne peut
qu'abaisser `r`, jamais le gonfler — figée avant toute observation ; sa
direction est verrouillée et elle n'est pas un paramètre d'inférence.

La tolérance de drawdown est donc le **seul** paramètre de risque à fixer ;
taille de position, plafond de positions et seuil de kill en découlent.

## 3.2 Ce que cela implique, sous hypothèse déclarée

Le rendement est gouverné par `R_an / maxDD_robuste`. Les systèmes de tendance
systématiques réalisent empiriquement un ratio de **0,4 à 0,8** — **c'est une
fourchette externe, non mesurée ici, et la mesure de l'étape E la remplace.**

| `R_an / maxDD_robuste` | Rendement à tolérance 20 % | Sur 10 000 $ |
|---|---|---|
| 0,4 | 8,0 % | 800 $ |
| 0,8 | 16,0 % | 1 600 $ |
| 1,2 | 24,0 % | 2 400 $ |

Sous cette hypothèse, et rapproché de K5 (partie 11), **le projet ne franchit
son propre critère d'arrêt économique qu'à partir de `C_max` de l'ordre de
50 000 à 100 000 $**. Ce n'est pas une conséquence de la qualité du système :
c'est de l'arithmétique de risque, et elle fait de `C_max` la décision la plus
déterminante du projet.

## 3.3 La friction, par trade

```
friction_R = coût_aller-retour_% / distance_de_stop_%     ← PAR TRADE, jamais en constante
```

Frais HL vérifiés : taker **0,045 %**, maker 0,015 % (palier de base) ; funding
horaire, composante d'intérêt 0,00125 %/h. Ordres de grandeur, appariés à leur
modèle de fill :

| | 5m, stop 0,6 % | 4h, stop 3,0 % |
|---|---|---|
| `realistic` | 0,217R | **0,067R** |
| `pessimistic` | 0,55R | **0,14R** |

Le changement de barre de temps divise la friction par plus de trois sans
améliorer aucun signal. C'est le seul levier gratuit du projet.

---

# Partie 4 · Le substrat, vérifié le 2026-08-31

Mesuré contre `api.hyperliquid.xyz`. Recensement :
`docs/v5/hl-census-2026-08-31.json`.

**Rétention `candleSnapshot`** — fenêtre glissante de ~5 000 bougies finissant
maintenant ; une fenêtre ancienne explicite renvoie **zéro ligne**, la
pagination arrière ne fonctionne pas.

| 1m | 5m | 15m | 1h | 4h | 1d |
|---|---|---|---|---|---|
| 3,5 j | **17,4 j** | 52 j | 209 j | **833 j** | depuis le listing |

- Une stratégie 5m ou 1m **ne peut pas être recherchée** sur HL.
- La fenêtre 4h recule d'un jour par jour : **~1 060 bougies perdues
  définitivement par jour d'attente**.
- **Les bougies 1d remontent au listing.** Date de listing, profondeur
  d'historique et features à horizon long en viennent — jamais des 4h, dont le
  début est un artefact de rétention.

**Univers sans biais du survivant** — 233 perps dont **56 délistés**, et les
délistés **servent toujours leur historique complet** (vérifié 10/10 : MKR
5 663 bougies 4h, FTM 2022-12 → 2025-01). Total **826 871 bougies 4h**, dont
165 631 de délistés.

**Le volume n'est pas stationnaire** — médiane quotidienne BTC : 249 M$
(2024-06) → 3 306 M$ (2025-08) → 1 727 M$ (2026-08). **Un seuil absolu en
dollars sélectionnerait la croissance de la plateforme.**

**Backfillable ou non**

| Donnée | Verdict |
|---|---|
| OHLCV 1d, OHLCV 4h, funding horaire (≥ 2023-05) | **Vérité de référence** |
| OHLCV 5m / 1m | Inutilisable en recherche |
| OI, carnet L2, **mark price**, funding cross-venue | Instantané seulement — forward-only |
| Bande de trades (`recentTrades` : 10 trades ≈ 7 s) | Inutilisable |

> **Invariant : une feature non backfillable n'entre pas dans une stratégie.**

**Vérifié :** `v` est en unités de base — `v × close` reproduit `dayNtlVlm` à
**1,00** sur BTC/ETH/SOL/kPEPE. Aucun trou de bougie 4h (0 sur 541 × 4 perps).
Alignement 00/04/08/12/16/20 UTC.

---

# Partie 5 · Le protocole statistique

## 5.1 Une grandeur, un instrument

> **Grandeur primaire : le R annualisé du portefeuille** (`R_an`), sur la série
> des R journaliers. L'agrégation quotidienne **est** la correction du
> clustering : dix perps qui cassent le même jour font une observation.
>
> **Instrument unique : bootstrap stationnaire (Politis-Romano)** sur cette
> série. Longueur de bloc espérée `L = 2 × durée moyenne de détention en
> jours`, **mesurée à l'étape C1, donc dérivée et non choisie**. 10 000
> réplications, intervalles percentile. Même instrument aux trois niveaux.
> Pour la distribution du **maxDD**, les trajectoires rééchantillonnées ont une
> longueur fixe de **365 jours** — l'horizon auquel K4 compare le live — sans
> quoi le quantile dépendrait de la longueur de la fenêtre, un degré de liberté
> caché.

L'espérance par trade, le nombre de trades, la durée de détention et la
concentration sont **descriptifs** : décomposition de `R_an`, jamais critère.

## 5.2 Ce que le substrat permet · sans supposer aucun sigma

L'erreur type du Sharpe annualisé vaut `≈ 1/√T` — **aucune hypothèse sur la
volatilité n'est nécessaire** (le premier jet de la V5.2 supposait `σ = 20R`,
ce qui rendait le calcul circulaire).

| Fenêtre | T | SE(SR) | Un `SR = 1,0` mesuré donne un IC90 de |
|---|---|---|---|
| Research | 1,28 | 0,88 | **[−0,45 ; +2,45]** |
| Validation | 0,74 | 1,16 | [−0,91 ; +2,91] |
| Holdout | 0,25 | 2,00 | [−2,29 ; +4,29] |
| Total | 2,28 | 0,66 | [−0,09 ; +2,09] |

Années de données **gelées** pour `t > 2,0` : SR vrai 0,7 → 8,2 ans ·
**1,0 → 4,0 ans** · 1,3 → 2,4 · 1,5 → 1,8.

> **Conséquence, à énoncer plutôt qu'à contourner : sur la fenêtre research on
> ne peut éliminer qu'une hypothèse dont l'estimation ponctuelle est
> négative.** L'étape C2 est un **écran d'élimination**, pas un test tueur, et
> le résultat attendu est que 1 ou 2 hypothèses sur 2 survivent.

**Caractéristiques opératoires de C2, pré-enregistrées** (SE(SR) = 0,88 sur
research) — pour que ses verdicts soient lus à leur juste valeur :

| SR vrai | P(passe C2) | P(réfutée) |
|---|---|---|
| 0,0 (nulle) | 37 % | 17 % |
| 0,5 | 59 % | 7 % |
| 0,8 (bon système) | **71 %** | 3 % |
| 1,5 | 91 % | 0 % |

Deux lectures. *(i)* **C2 tue un bon système ~25-30 % du temps** — prix
irréductible de 1,28 an de données, qu'aucun seuil n'annule ; le portefeuille de
deux hypothèses ramène le risque projet à ~8 %. Un K1 se lit donc « pile ou
face défavorable n'est pas exclu », jamais « il est prouvé qu'il n'y a pas
d'edge ». *(ii)* **C2 laisse passer une nulle 37 % du temps** : C2 est un test
d'existence économique imparfait, et **le vrai filtre est la chaîne N2** (une
nulle qui a passé C2 survit à N2 dans ~13 % des cas). Ce seuil n'est PAS à
optimiser : le modifier pour « améliorer la puissance » serait transformer un
écran en objectif.

## 5.3 Les trois niveaux

| Niveau | Fenêtre | Règle | Conclut |
|---|---|---|---|
| **N1 · Écran** | Research | **Continuer** si `R_an > 0` en ponctuel **et** `SR > 0,3` en ponctuel. **Réfuter** si la borne haute 90 % bootstrap de `SR` est **< 0,3** | Élimine. **Ne démontre rien** |
| **N2 · Cohérence** | Validation + holdout | Signe conservé · magnitude ≥ 50 % de l'in-sample · positif sur **≥ 2 des 3 sous-périodes de 4 mois** (2025-09→2025-12, 2026-01→2026-04, 2026-05→2026-08 ; « semestres » était arithmétiquement faux : validation + holdout font 12 mois, pas 18) · **`R_an / maxDD_robuste` ≥ 0,4** · **le portefeuille bat C0 en ponctuel** | Non-dégradation **et** viabilité économique. Pas une preuve d'edge |
| **N3 · Conviction** | **Holdout + forward uniquement** | Borne basse 95 % bootstrap de `R_an` > 0, Bonferroni sur le registre confirmatoire | **Preuve.** Après le live |

**Pourquoi chaque gate utilise sa métrique — et pourquoi il n'y a pas de
substitution possible.** C2 → **SR** : à ce stade la seule question est
l'*existence* d'un signal au-dessus du bruit, et le SR est la statistique
d'existence sans unité de capital. N2 → **Calmar (`R_an/maxDD_robuste`)** : la
question devient la *viabilité* — un rendement par unité de douleur, la seule
forme sous laquelle une tolérance de drawdown se traduit en rendement. N3 →
**`R_an`** : la question finale est la *preuve économique* nette de friction,
dans l'unité du mandat. Chaque métrique est verrouillée à son étage par le
pré-enregistrement : lire un gate dans la métrique d'un autre étage est une
violation du protocole, pas une variante.

**Pourquoi le gate économique est en N2 et pas en N1.** Le premier jet plaçait
`Calmar_R ≥ 0,8` à l'étape C2. Le maxDD sur 1,28 an est observé **une seule
fois** : son écart type relatif est de 30 à 50 %. Un système dont le ratio vrai
est 1,2 affiche entre 0,72 et 1,68 selon la fenêtre — **un gate à 0,8 le tue une
fois sur deux, et il mesure la fenêtre, pas le système.** Le gate économique
descend donc en N2, sur un échantillon plus large et sur le **quantile bootstrap
du maxDD**, pas sur son observation unique.

**N3 exclut research et validation** : l'une a été regardée, l'autre sert à
trancher entre deux portefeuilles. La conviction se compte à partir du gel.

## 5.4 Une contrainte de queue, parce que « durable » n'est pas « Sharpe »

Le Sharpe est une variable intermédiaire, et il **préfère structurellement les
stratégies à queue gauche épaisse** — donc H2 sur H1, c'est-à-dire la famille la
plus susceptible de casser. Correctif minimal, sans nouvelle machinerie :

> Toute hypothèse publie sa **pire journée** et sa **pire perte sur 5 jours en
> R**. Une hypothèse dont la pire perte sur 5 jours dépasse son `R_an` est
> déclarée **fragile** : elle peut entrer au portefeuille, jamais en jambe
> unique, et son poids de risque est plafonné à la moitié.

## 5.5 La doctrine de décision, et sa clôture

À `SR = 1,0` la conviction demande 4 ans de données gelées ; on en a 2,28, dont
1,28 sera regardée.

> **L'engagement de capital ne peut pas être une décision de preuve. C'est un
> pari sous perte bornée.**

Conditions cumulatives : **(a)** N1 et N2 franchis · **(b)** mécanisme documenté
**hors** du crypto, donc non découvert dans ces données · **(c)** économie
viable à l'**estimation ponctuelle** · **(d)** perte maximale plafonnée et
pré-écrite.

**Le prix chiffré de la doctrine, calculé et assumé.** La probabilité qu'un
**bruit pur** (deux hypothèses sans aucun edge) franchisse toute la chaîne
jusqu'au micro-live est d'environ **10 %** : P(passe C2) = 37 % par hypothèse,
× P(validation ≥ 50 % de l'IS) ≈ 35 %, × P(≥ 2/3 sous-périodes positives)
≈ 0,6, × P(Calmar ≥ 0,4) ≈ 0,6 → ~4,6 % par hypothèse, ~9 % pour au moins une
des deux. Ce n'est pas un défaut de rigueur : c'est la conséquence assumée du
pari sous perte bornée — le scénario coûte au plus la tolérance de drawdown sur
10 000 $, et le live gelé est précisément ce qui le démasque (K3, K5).
*(Le chiffre de ~20-25 % avancé dans la revue précédente était faux : il
ignorait les conditions de sous-périodes et de Calmar.)*

**Clôture obligatoire — le cas le plus probable.** Le résultat modal du
protocole est « indéterminé ». Il faut donc dire d'avance ce qu'on en fait :

- **Au moins une hypothèse indéterminée dont l'estimation ponctuelle franchit
  la barre économique** → la doctrine s'applique, on passe en micro-live gelé.
- **Aucune** → arrêt. « Il n'y a pas d'edge directionnel simple accessible à
  cette échelle sur HL » **est un résultat**, et l'archive reste un actif.

Sans cette clause, le protocole peut tourner indéfiniment en « pas encore
concluant » — c'est la façon la plus courante dont un projet de ce type meurt
sans jamais se déclarer mort.

## 5.6 Le registre · confirmatoire, descriptif, validité

| Classe | Contenu | Effet |
|---|---|---|
| **Confirmatoire** | `R_an` de H1 et H2 sur validation · la comparaison a priori vs sélectionné. **3 tests → z = 2,13** | Consomme la multiplicité. **Seule classe pouvant fonder une ACCEPTATION** |
| **Descriptif** | Contributions par instrument · ventilations · surface de paramètres · corrélations · sensibilités · cadence | Ne consomme rien. **Ne peut jamais fonder une acceptation.** Peut soutenir un rejet |
| **Validité (type A)** | Permutation · invariance de préfixe · parité shadow/backtest · jeux dorés | Hors multiplicité d'edge. Un échec bloque ; une réussite ne prouve aucun edge |

Toute hypothèse T2 activée **s'ajoute au registre confirmatoire et durcit z pour
toutes les autres** — c'est le prix explicite du corollaire 2.

## 5.7 Le budget de regards, et ce qui est gratuit

Aucun paramètre n'étant ajusté, le risque ne vient pas de l'ajustement mais du
**nombre de fois où l'on regarde l'issue**.

> **Un calcul qui ne touche pas `R` ne consomme pas de regard.** Le recensement
> des signaux — entrées par instrument, par hypothèse, par an, temps en position
> sous horizon forcé — est **gratuit**. D'où la scission **C1 (recensement, sans
> `R`) / C2 (évaluation d'issue)**, et les pivots se décident en C1, **avant**
> d'avoir vu le moindre `R`.

> **Budget : trois évaluations d'issue sur research pour tout le projet.**
> C2 en consomme une, l'étape E une seconde ; il en reste une.

**Aucune exemption.** Toute exécution de l'évaluation d'issue est comptée,
quelle qu'en soit la cause, son déclencheur est journalisé, et **le seuil
d'acceptation est corrigé par `α / (k_confirmatoires × m_exécutions)`** —
formule fixée ici, non négociable après coup. Un bug reste corrigeable ; il
n'est pas gratuit.

---

# Partie 6 · Les hypothèses

Deux hypothèses primaires et un témoin en T1. Deux hypothèses conditionnelles
en T2. Trois paramètres chacune, **valeurs standard de la littérature, aucun
optimisé**. Les features à horizon ≥ 5 jours se calculent sur les bougies **1d**
(sans quoi le début de la fenêtre research n'a pas de warm-up) ; les 4h portent
les horizons courts et l'exécution.

### T1 — le noyau

**H1 · Tendance / cassure.** Entrée : clôture 4h au-delà du plus haut (bas) des
55 bougies précédentes **et** rendement 30 j (1d) de même signe. Sortie :
trailing Donchian(20) opposé, stop initial 2,5×ATR(14), expiration 60 bougies.
**Aucun target fixe** — un target tronque la queue droite qui fait vivre un
trend-follower, et c'est la correction directe de la géométrie 2:1
d'OpenInterests. *Prior le plus fort du document : prime documentée sur
plusieurs classes d'actifs et plusieurs décennies, hors crypto.*

**H2 · Reversal court terme.** Entrée : `ret_6 < −3 × ATR%` (long) **et** régime
journalier haussier ; symétrique en short. Sortie : moyenne 20 bougies, stop
2,0×ATR(14), expiration 12 bougies. *Retenue pour son mécanisme **opposé** à H1
— la diversification par opposition est le seul gain de Sharpe gratuit
disponible.*

**C0 · Le témoin.** Chaque instrument de l'univers est détenu long, à risque
égal, quand **son propre** `close_1d > SMA50_1d`, flat sinon — le régime est
**par instrument**, ici comme dans H2 et H3 (une définition « marché » aurait
été un second choix possible, donc un degré de liberté : il est fermé ici).
Même sizing, même friction, même moteur de résolution. **Limite déclarée : C0
est long-only — il ne témoigne pas du côté short** de H1/H2 ; les contributions
short se lisent contre zéro, et c'est dit plutôt que masqué.
*Sans lui, on peut « réussir » en achetant du bêta crypto en tendance et
l'appeler un edge. **Toute contribution marginale se lit contre C0, jamais
contre zéro.*** Le filtre de régime figure aussi dans H2 : C0 dit s'il porte
l'alpha à lui seul.

### T2 — conditionnel à un survivant en T1

**H3 · Momentum cross-sectionnel conditionné au régime.** Classement de
l'univers par rendement 30 j. Régime haussier → **long** le quintile supérieur
seulement ; baissier → **short** le quintile inférieur seulement ; neutre →
flat. Rebalance quotidienne, stop 2,5×ATR. **Jamais dollar-neutre.**
*Exige son propre témoin — panier équipondéré sous le même régime — parce que
`r_H3 = rendement du marché + (quintile − marché)` : sans lui, si H3 fonctionne,
on ne peut pas dire si c'est le classement ou le bêta.* Corrélation attendue
avec H1 : 0,5-0,7. **C'est pourquoi elle est en T2 et non en T1.**

**H4 · Fade de funding extrême, sans filtre de momentum.**
`funding_pctile_30d > 95` → short ; `< 5` → long. Sortie : 12 bougies ou stop
2,5×ATR. *Prior explicitement bas. Retenue en T2 pour une raison
d'information : c'est la seule variable de **positionnement** déjà
backfillable — si elle ne porte rien, le prior de tout le programme
OI/order-flow baisse, pour un coût de 0,3 jour.*

**Le funding comme feature** — `funding_pctile_30d` en conditionneur de H1/H2 :
**reporté post-GO.** Une feature ne peut pas entrer en production en V1 sans
nouveau pré-enregistrement, donc ce test ne peut changer aucune décision de
capital aujourd'hui — c'est le cas d'école de l'analyse intéressante à ne pas
faire (invariant directeur). Il reste la question qu'il posera après le GO :
séparer « le funding porte-t-il un signal autonome » (H4) de « améliore-t-il un
signal de prix » (feature).

**L'univers ne gate que les ENTRÉES.** Les features se calculent sur tout
l'historique de bougies de l'instrument, membre ou non ; l'appartenance décide
seulement si une **nouvelle** position peut s'ouvrir. Une position ouverte sur
un instrument qui sort de l'univers est gérée jusqu'à sa sortie naturelle ; un
**délisting** force la clôture à la dernière bougie servie, au modèle de fill
pessimiste. Sans cette règle, la sortie d'univers serait un signal de sortie
déguisé — un degré de liberté de plus.

### Exclusions

Toute feature non backfillable (CVD, OI-delta, carnet, mark price, carte de
liquidation) · toute barre sous 1h · toute couche de sélection à score
multi-axes · tout LLM dans le chemin de décision · tout paramètre par balayage.

---

# Partie 7 · L'univers point-in-time

> **Les `N = 25` premiers perps par volume médian 30 jours à la date `t`**, parmi
> ceux ayant **≥ 180 jours de bougies 1d closes à `t`**. `N` est fixé d'avance et
> ne se règle jamais.

Critère **relatif**, parce que le volume HL a été ×13 puis ÷2 en deux ans. Le
volume est **reconstruit** depuis les bougies (`v × close`, vérifié exact),
jamais lu dans l'état d'aujourd'hui. Profondeur et listing viennent des bougies
**1d** : le début de la série 4h est un artefact de rétention, et l'utiliser
exclurait les instruments les plus établis au début de la fenêtre research — un
biais invisible, venant du passé manquant et non du futur.

**`universe_membership(t, coin)`**, une ligne par (semaine, coin) :
`week_start · coin · included · reason` (`ok | vol_rank_below_N |
history_short | listed_after_t | delisted_before_t`) · `vol_med_30d_usd` ·
`vol_rank_at_t` · `bars_1d_available_at_t` · `first_bar_1d` · `delisted_at` ·
`px_at_t` · `code_sha`.

**Règles.** L'appartenance à la semaine `w` n'utilise que des bougies closes
avant `w`. Un délisté **est dans l'univers pour toutes les semaines où il
qualifiait** — c'est ce qui supprime le biais du survivant. Un instrument listé
après `t` en est absent, même s'il domine aujourd'hui.

**Trois tests bloquants.** `test_universe_uses_no_future_information`
(appartenance à `t` calculée sur le jeu complet = même octet que sur le jeu
tronqué à `t`) · `test_universe_uses_no_missing_past` (la profondeur vient des
bougies 1d ; une source 4h échoue) · `test_universe_is_stable_under_replay`.

**Contaminations connues, déclarées et neutralisées.** `max_leverage`,
`szDecimals`, tick size, paliers de marge : valeurs courantes seulement → **non
utilisés dans la sélection**, sensibilité publiée. `isDelisted` est un état
courant : un halt temporaire ou un relisting est invisible, `delisted_at` est
une approximation assumée. Mark price : aucun historique (partie 8).

---

# Partie 8 · Exécution et modèle de fill

**L'entrée s'exécute à l'ouverture de la bougie 4h suivant la bougie de
signal.** L'ouverture 4h *est* le prix à la frontière de barre, soit quelques
secondes après le signal : même instant physique, granularité disponible,
hypothèse pas plus optimiste. **Aucune bougie 1m n'est requise.** Le seul écart
avec la réalité est le slippage entre l'ouverture 4h et le fill 30-60 s plus
tard : constante **mesurée en avant, par instrument**, dès le shadow.

**La limite irréductible.** Les ordres trigger HL se déclenchent sur le **mark
price** (vérifié dans la documentation) ; les bougies sont des bougies de
**transactions**, et le mark est lissé contre les mèches. Le backtest prend donc
**plus de stops que la réalité**, et aucun historique de mark n'existe. Deux
modèles de stop tournent donc systématiquement — **intrabar** (le `low`/`high`
touche) et **clôture** (proxy lissé) — et **c'est le plus défavorable des deux
qui décide**, règle fixée ici pour qu'elle ne se choisisse pas après coup.
`markPx` est archivé dès J1 pour mesurer l'écart en avant.

**Hypothèse d'exécution, délibérément pessimiste.** Entrée à l'ouverture
suivante × `(1 ± slippage)`, avec un **barème déterministe par rang de
liquidité** — aucun choix manuel, jamais :

| Rang de volume à `t` (point-in-time) | Slippage d'entrée `realistic` | sous `pessimistic` (×2) |
|---|---|---|
| 1-5 | **2 bp** | 4 bp |
| 6-15 | **3 bp** | 6 bp |
| 16-25 (et 26-40 après pivot) | **5 bp** | 10 bp |

*Ancrage dans les données, pas dans un exemple :* demi-spreads mesurés au
2026-08-31 sur 13 perps répartis sur les rangs 1-35 : **0,06 à 1,5 bp** (BTC
0,06, SOL 0,49, TAO 1,53, ADA 1,02). Le barème vaut donc **3 à 30× le
demi-spread courant**, marge qui couvre les carnets plus minces de 2024 et
l'impact — et il est déclaré **contaminé** (microstructure d'aujourd'hui,
invariant 16). Le shadow mesure ensuite l'écart réel par instrument ; cette
mesure gouverne le live et la sonde maker, **et ne corrige jamais le backtest
rétroactivement** — un backtest recalibré après coup redevient un objet
ajustable. Sortie stop au prix du stop **+ 0,05 %** (`pessimistic` : + 0,10 %),
frais ×2 sous `pessimistic`. **Si stop et sortie favorable sont touchés dans la
même bougie, le stop l'emporte.** Funding facturé heure par heure aux taux
réalisés de `fundingHistory`.

**Arrondi de taille.** `szDecimals` vaut 0 sur certains perps. L'arrondi est
modélisé, et **tout signal dont l'arrondi déplace le risque de plus de 10 % est
rejeté** — dans le backtest comme en live, par la même fonction. **Contrôle de
faisabilité obligatoire à l'étape C1 : à 10 000 $, quelle fraction des signaux
de l'univers survit à cette règle, en fonction du capital (courbe 2 k$ → 10 k$,
pas de 500 $) ?** `C_min` en est lu mécaniquement (annexe G.2). Un système
intradable à petit capital n'est pas un système.

**Trois modèles de fill, et c'est le pessimiste qui décide.**

| Modèle | Description | Rôle |
|---|---|---|
| `optimistic` | clôture du signal, sans slippage | Borne haute, **jamais décisionnelle** |
| `realistic` | ouverture 4h suivante + slippage prior | Référence |
| **`pessimistic`** | ouverture + 0,05 %, stops + 0,10 %, frais ×2 | **Décide**, croisé avec le pire des deux modèles de stop |

Une hypothèse positive seulement sous `realistic` est **rejetée**. Le modèle
`delayed` du premier jet est retiré : à 4h son résultat est connu d'avance, et
une vérification unique en shadow suffit.

---

# Partie 9 · La découverte du portefeuille

**Les poids sont fixés une fois pour toutes, avant toute observation : chaque
hypothèse membre porte le même risque par trade `r`** (les « fragiles » au sens
de §5.4 à `r/2`). **La sélection décide l'appartenance, jamais les poids.** Pas
de pondération par volatilité, pas d'optimisation de poids, pas de rééquilibrage
entre jambes — une pondération est un espace continu de degrés de liberté, le
plus grand qu'un protocole puisse ouvrir, et une pondération « par la vol »
importerait en plus une fenêtre d'estimation à choisir. Tout ajustement de poids
post-sélection est une violation du protocole, pas une variante.

1. **Chaque hypothèse seule, et le témoin C0.** `R_an`, `maxDD` (point et
   quantile 95 % bootstrap), pire jour, **pire 5 jours**, hit rate, payoff,
   distribution complète, plus le bloc de cadence.
2. **Addition séquentielle** ordonnée par `R_an` autonome — l'ajout ne règle
   qu'une chose : le membre entre ou n'entre pas. À chaque ajout : `ΔR_an`,
   `ΔmaxDD_robuste`, `Δ pire 5 jours`, corrélation journalière avec le
   portefeuille courant. **Tous les `Δ` se lisent contre C0.**
3. **Trois verdicts.** *Acceptée* : `ΔR_an` positif et intervalle corrigé
   compatible. *Rejetée* : `ΔR_an` négatif **et** borne haute 90 % de `ΔSR`
   sous +0,10 — **seuil fixé ici, le premier jet le laissait en blanc**.
   *Indéterminée* : intervalle trop large ; n'entre pas en production, n'est pas
   supprimée.
4. **Re-test d'une indéterminée : au plus DEUX re-tests par hypothèse, chacun
   sur une tranche NOUVELLE de 6 mois de forward gelé, chacun incrémentant la
   multiplicité. Après le second : clôture définitive de l'hypothèse**, quel que
   soit son intervalle. Jamais de re-test sur research ni validation. Aucun
   chemin n'existe donc pour accumuler des données jusqu'à obtenir un verdict
   favorable : deux tirages, puis la porte se ferme.
5. Le leave-one-out (hypothèses et instruments) est **T3, diagnostique** : il ne
   fonde aucun verdict.

**Stress de capacité à `C_max` — obligatoire, ici même.** Tout le backtest
tourne à l'échelle 10 k$ ; or la partie 12 montre que le projet ne se justifie
qu'à `C_max` de l'ordre de 50-100 k$. Sans ce test, tous les gates peuvent être
verts pour une machine qui ne porte pas l'échelle qui la rend utile. Règle :
recalculer la trajectoire du portefeuille retenu avec chaque position plafonnée
à **0,3 % du volume quotidien médian 30 j point-in-time** de son instrument **au
capital `C_max`**, le risque non logé restant inemployé (le réallouer serait une
nouvelle sélection). Publier **`R_an(10k)` et `R_an(C_max)`** côte à côte.
**C'est une sensibilité déterministe du même portefeuille — mêmes trades, même
composition — elle ne consomme aucune multiplicité.** K5(c) utilise
`R_an(C_max)`, jamais une extrapolation linéaire depuis 10 k$.

**Clause anti-surapprentissage de sélection.** La sélection se fait une seule
fois sur research, puis elle est **gelée et hachée**. Sur validation on rapporte
**deux portefeuilles** : l'**a priori** (les survivants de N1, poids de risque
égaux) et le **sélectionné**. **Si le sélectionné ne bat pas l'a priori, c'est
l'a priori qui part en live.** Cette comparaison est **confirmatoire** : trancher
entre deux candidats sur la validation en fait un ensemble de sélection, et
l'estimation du retenu est le maximum de deux estimations corrélées, donc
biaisée à la hausse. **L'estimation publiée est la plus basse des deux**, et la
validation n'alimente pas N3.

---

# Partie 10 · La cadence · mesurée, jamais tueuse

**Enveloppe.** `N_trades ≈ bougies × temps_en_position / durée_moyenne`.
Fenêtre research : **33 927 bougies 4h réelles** (borne haute théorique
53 352 — sur les 19 perps qui qualifiaient au 2026-08-31, **9 n'existaient pas**
pendant la fenêtre ; le critère relatif changera cet univers).

| Durée moyenne | TIM 15 % | TIM 30 % | TIM 50 % |
|---|---|---|---|
| 12 bougies (2 j) | 424 | 848 | 1 414 |
| 30 bougies (5 j) | 170 | 339 | 565 |
| 60 bougies (10 j) | **85** | 170 | 283 |

Facteur 17. Aucun des deux paramètres n'est connu avant C1.

**Bloc C1, sans toucher `R` :** trades/an · par instrument · par hypothèse ·
N brut · N jours · durée moyenne et médiane · temps en position · concentration
· **longueur de bloc `L` du bootstrap** · **taux de survie à la règle d'arrondi
à 10 k$**. `N jours actifs` est publié comme **efficience du capital**, pas comme
puissance : le t-statistique est invariant au remplissage par des journées
nulles.

**La cadence n'est pas un seuil.** Le K6 de la V5.1 (« < 100 trades/an → kill »)
supposait l'espérance qu'il prétendait mesurer et aurait tué une hypothèse à
60 trades/an × 0,40R. **Supprimé.** La cadence entre dans `R_an` et nulle part
ailleurs ; il lui reste l'efficience du capital et la largeur de l'intervalle —
**une cadence faible produit « indéterminé », jamais un rejet.**

**Un seul pivot, déclenché en C1 sur un critère d'évaluabilité pur, jamais
économique** (le critère économique exige `R`, qui n'existe pas encore) :

> Si une hypothèse produit **moins de 50 entrées** sur la fenêtre research, elle
> n'est pas évaluable. **PIVOT unique : `N = 40` au lieu de 25.** Coût 0,5 j.
> Si elle reste sous 50, elle est **indéterminée** et n'entre pas en production.

L'élargissement à 60+ du premier jet est retiré : les noms ajoutés sont plus
corrélés, moins liquides, et leur slippage n'est pas testable — **il augmente le
risque de faux positif plus qu'il n'augmente l'information** (corollaire 2).
**Un pivot décidé après C2 compte comme une hypothèse supplémentaire.**

---

# Partie 11 · Roadmap d'exécution

| # | Étape | Tier | Effort | Incertitude réduite | GO | KILL / PIVOT |
|---|---|---|---|---|---|---|
| **A** | Archivage 4h/1d/funding, 233 perps délistés inclus + collecte forward (OI, `markPx`, funding cross-venue) | T1 | **1 j** | Le substrat existe-t-il et est-il capturable ? | ≥ 800 k bougies 4h, ≥ 200 instruments à ≥ 1 000 bougies | Archivage impossible → arrêt |
| **B** | Moteur : `universe_membership` + 3 tests bloquants · résolution unique · 3 modèles de fill × 2 modèles de stop · arrondi de taille · série journalière · bootstrap stationnaire · batterie | T1 | **3-4 j** | — (outillage) | Reproduit à l'octet un jeu doré écrit **avant** ; tests d'invariance verts | — |
| **C1** | **Recensement des signaux, sans toucher `R`** · courbe de tradabilité par capital → **`C_min`** (annexe G.2) · dérivation de `L` | T1 | **0,5 j** | La cadence permet-elle un verdict ? Quel est le capital d'entrée minimal viable ? | ≥ 50 entrées par hypothèse | **PIVOT unique** ici (`N=40`). Sous 50 après pivot → indéterminée |
| **C2** | **Écran d'élimination** — H1, H2, C0 sur research. **Regard 1/3** | T1 | **1 j** | Une famille au prior fort porte-t-elle du R sur HL, net de friction ? | ≥ 1 hypothèse à `R_an > 0` et `SR > 0,3` en ponctuel | **K1** : aucune, ou borne haute 90 % de `SR` < 0,3 pour toutes |
| **D** | Validité : permutation, invariance de préfixe. **Hors budget de regards.** *(Portées distinctes et complémentaires : la permutation attrape les fuites de pipeline/résolution — un edge qui survit au mélange des rendements futurs lit le futur ; l'invariance de préfixe attrape les fuites de FEATURES — normalisations globales, fenêtres qui débordent. Aucun des deux ne remplace l'autre)* | T1 | **1 j** | Le résultat de C2 est-il une fuite ? | Edge disparaît sous permutation ; features invariantes par préfixe | Edge survit à la permutation → **fuite, retour à B** |
| **E** | Découverte du portefeuille sur research (**regard 2/3**), gel, puis validation + holdout. **Gate économique N2 + stress de capacité à `C_max`.** Dérivation de `r` | T1 | **1 j** | Le résultat tient-il hors fenêtre, est-il économiquement viable, et porte-t-il l'échelle cible ? | N2 franchi | **K2** : dégradation totale, ou `R_an/maxDD_robuste` < 0,4, ou le portefeuille ne bat pas C0 |
| **E′** | **T2, seulement si E a un survivant** : H3 + son témoin, H4, surface de paramètres. **Consomme le regard 3/3** | T2 | **1,2 j** | Peut-on améliorer le portefeuille ? | `ΔR_an` positif contre C0, intervalle corrigé compatible | Chaque ajout **durcit z pour tous**. *(Le funding en feature est REPORTÉ post-GO : il ne peut changer aucune décision de capital en V1)* |
| **F** | Exécuteur HL : SDK, agent wallet, machine à états `TARGET→SUBMITTED→PARTIAL→FILLED→RECONCILED`, réconciliateur idempotent, kill switch | T1 | **2 j** | Le système sait-il exécuter sans se perdre ? | 7 j testnet sans intervention · coupure VPS avec position ouverte récupérée · `UNKNOWN` reconstruit | — |
| **G** | Shadow live 14 j : signaux journalisés, **aucun ordre** ; parité signal à signal ; calibration du slippage par instrument | T1 | **0,5 j + 14 j** | Le bot produit-il les signaux du backtest ? | Zéro écart de signal inexpliqué | Écarts systématiques → retour à B |
| **H** | Pre-live gate haché, puis **micro-live à `C_min`** (annexe G.2), 90 j | T1 | **1 j + 90 j** | Le R réel suit-il le R modélisé ? | `R_modélisé − R_réalisé` < 0,05R sur ≥ 60 trades *(signe corrigé par amendement 2026-08-31 : la sous-performance est l'écart surveillé)* | **K3** ou **K4** |

**Total T1 : 11,5 jours de développement**, ~5 mois calendaires jusqu'à la
décision 25 k$ dont 90 jours incompressibles. T2 ajoute 1,5 jour, **et seulement
si T1 a produit un survivant**.

**Ce que C établit et ce qu'elle n'établit pas.** C1 donne la cadence, la
la courbe de tradabilité (→ `C_min`) et déclenche le pivot, **sans rien coûter**. C2 élimine les
estimations ponctuelles négatives. **Ni l'une ni l'autre ne démontre un edge** —
la puissance n'existe pas sur 1,28 an. Le point de décision réel est l'étape E ;
la preuve n'arrive qu'après le live.

---

# Partie 12 · Kills, portes de capital, clôture

| Code | Condition | Quand |
|---|---|---|
| **K1** | Aucune hypothèse à `R_an > 0` et `SR > 0,3` en ponctuel ; ou borne haute 90 % de `SR` < 0,3 pour toutes. *(La comparaison à C0 n'est PAS un gate par hypothèse : une jambe diversifiante peut légitimement rendre moins que le bêta témoin. C'est le PORTEFEUILLE qui doit battre C0, en N2 — sinon K2)* | C2 |
| **K2** | Dégradation totale à N2, ou `R_an / maxDD_robuste` < 0,4 | E |
| **K3** | `R_modélisé − R_réalisé` > 0,10R sur ≥ 60 trades, sans cause identifiée et corrigée *(signe corrigé par amendement 2026-08-31 — tel qu'écrit à l'origine, K3 se déclenchait sur une SURperformance)* | G / H |
| **K4** | Drawdown live > 1,25 × la tolérance déclarée | Live |
| **K5** | **Critère économique à l'échelle** (ci-dessous) | 12 mois de live gelé |
| ~~K6~~ | **Supprimé** — la cadence n'est plus un seuil | — |

**K5.** Trois nombres pré-enregistrés par Vincent : `C_max`, `J`
(jours-opérateur par an en régime stationnaire), `V` (valeur d'une journée). K5
se déclenche si, après 12 mois de live gelé, **l'une** est vraie :
**(a)** le profit net 12 mois ne couvre pas le coût opérationnel ; **(b)** le
`R_an / maxDD_robuste` live est < 0,3 ; **(c)** le rendement à l'échelle cible —
**`R_an(C_max)` du stress de capacité (partie 9), mis à jour du live** — reste
inférieur à `J × V + coût opérationnel`. Jamais d'extrapolation linéaire depuis
10 k$ : la friction et la capacité ne sont pas linéaires en taille.

| `C_max` | `J × V` + opex | Rendement net annuel minimal |
|---|---|---|
| 50 000 $ | 15 j × 400 $ + 250 $ | **12,5 %** |
| 100 000 $ | 15 j × 400 $ + 250 $ | **6,2 %** |
| 100 000 $ | 20 j × 500 $ + 250 $ | **10,2 %** |
| 200 000 $ | 20 j × 500 $ + 250 $ | **5,1 %** |

**Portes de capital** (échelle amendée annexe G.2 : `C_min` → 10 k$ → 25 k$ →
50 k$ → 100 k$). → **`C_min` (micro-live)** : N1 et N2 franchis · validité verte · verdict
tenant sous le pire des deux modèles de stop · 14 j de shadow sans écart · 7 j
testnet · pre-live gate complet (holdout intact, retrait refusé, `UNKNOWN`
reconstruit, redémarrage VPS avec position ouverte). → **25 k$** : 3 mois live,
≥ 60 trades, **écart moyen `R_modélisé − R_réalisé` < 0,05R en estimation
ponctuelle** (SE attendu ≈ 0,026R à 60 trades : un système bien calibré échoue
par bruit dans ~3-10 % des cas, et c'est accepté — **un échec de cette porte
n'est PAS un kill : c'est une retenue au palier courant, ré-évaluée sur l'échantillon
cumulé 30 trades plus tard**, K3 restant le seuil de kill à 0,10R), zéro
incident sur 4 semaines, DD < 50 % de la tolérance. → **50 k$** : 6 mois, ≥ 150 trades, `R_an/maxDD_robuste` live ≥ 0,4,
friction réelle dans les 2× du modèle. → **100 k$** : 12 mois, ≥ 300 trades, deux
régimes, **N3 franchi sur holdout + forward**, capacité vérifiée (notionnel
≤ 0,3 % du volume 24 h).

**Pivots décidés d'avance.** Liquidation 5m → *déjà abandonné* (17 j de données,
friction ≈ edge, concurrence maximale) ; réexamen uniquement si l'archive S3
fournit des mois de trades. Features flow → *écartées par
non-backfillabilité*, non par jugement. Alpha présent mais coût le détruit →
maker au niveau décision, détention plus longue, stops plus larges, **jamais
plus de fréquence**. Sélectionné ≤ a priori → a priori. H4 sans alpha → le
prior du programme positionnement baisse. **Tout indéterminé** → clause de
clôture §5.5. **Le protocole doit changer** → nouvelle version hachée qui
invalide les résultats antérieurs ; ce document n'interdit pas sa propre
révision.

---

# Partie 13 · Ce qu'on garde, ce qu'on jette

**Gardé** — journal haché append-only et schéma de décision · `research/prereg.py`
· la **fonction de résolution unique** importée par le backtest et le live sans
branche de mode · `replay.py::walk` + `PolicyV1` (PR #387, **à merger** : le
moteur est bon, seules sa politique de sortie et sa barre changent) · les bras
témoins · `deploy/watchdog.py`, `health_check`, smoke quotidien, contrôles
d'effet, `CI-LIMITS.md`, runner auto-hébergé · **affirmation → observable →
preuve → horodatage** · « tout bug corrigé devient un test avant d'être corrigé ».

**Supprimé** — `detect22.py` (1 057 lignes), `detect21.py`, `veto22.py`,
`select_min_read.py`, `axis_calibration.py` · brief, copywriter, renderers,
cartes, bot Telegram lecteur · panel, comex, `PANEL-FINDINGS.md`,
`docs/consult/`, revues à quatre voix · harvest X · cache Binance spot 5m et les
131 sessions · `PRODUIT-ROADMAP.md` (v4) et les documents d'époque.

---

# Annexe A · Invariants

0. **L'invariant directeur et sa règle de gouvernance** (partie 0) priment sur
   tous les suivants. Le défaut est de ne pas faire.
1. Zéro LLM dans le chemin de décision ou d'exécution.
2. Une seule fonction de résolution, importée par le backtest et le live, sans
   branche conditionnelle sur le mode.
3. Toute décision publiée est immuable et hachée.
4. **Le substrat de vérité est Hyperliquid.**
5. **Une feature non backfillable n'entre pas dans une stratégie.**
6. **Grandeur primaire unique : `R_an` sur la série journalière de
   portefeuille.** L'espérance par trade est descriptive.
7. **Instrument d'inférence unique : bootstrap stationnaire**, longueur de bloc
   dérivée de la durée de détention mesurée.
8. **La recherche ne connaît pas `r`.** `r` dérive d'une tolérance de drawdown
   et du quantile 95 % bootstrap du maxDD ; le plafond de positions en découle.
9. **La cadence n'est jamais un seuil de kill.**
10. **Toute contribution marginale se lit contre un témoin**, jamais contre zéro.
11. **Aucun target fixe** sur une stratégie de tendance.
12. Tout résultat est publié sous les trois modèles de fill et les deux modèles
    de stop ; **`pessimistic` croisé au pire modèle de stop décide**.
13. **Trois classes d'analyse** — confirmatoire, descriptive, validité. Seule la
    confirmatoire fonde une acceptation et consomme la multiplicité.
14. **Toute évaluation d'issue sur research est comptée, sans exemption** ; le
    seuil est corrigé par `α / (k × m)`.
15. **L'appartenance à l'univers est relative**, et historique et listing
    viennent des bougies 1d.
16. **Une contamination point-in-time connue est déclarée, neutralisée, et sa
    sensibilité publiée.**
17. **Le portefeuille est un résultat de mesure**, pas une décision de départ —
    et **ses poids ne sont jamais un paramètre** : risque par trade égal,
    fragiles à moitié, la sélection ne décide que l'appartenance.
18. **Une hypothèse « fragile » au sens de la queue** (pire 5 jours > `R_an`) ne
    peut jamais être jambe unique et voit son poids plafonné à la moitié.
19. **Le protocole n'est jamais modifié pour faire passer un critère.**
20. `UNKNOWN` n'est jamais `FLAT`. La clé d'exécution n'est jamais la clé maître.
21. Aucune dépendance unique à GitHub Actions pour un mécanisme de surveillance.

---

# Annexe B · Le pré-enregistrement · liste fermée

Tout ce qui suit est haché et daté **avant la première évaluation d'issue**.
Aucun blanc : le premier jet en laissait deux, ils sont remplis.

1. H1, H2 et C0 — paramètres exacts **et signe attendu**. Régime **par
   instrument** (`close_1d > SMA50_1d` de l'instrument). H3, H4 déclarées T2.
2. N1 : continuer si `R_an > 0` et `SR > 0,3` ponctuels ; réfuter si borne
   haute 90 % de `SR` < 0,3. **Les caractéristiques opératoires de §5.2 font
   partie du pré-enregistrement.**
3. N2 : signe conservé, magnitude ≥ 50 % de l'IS, positif sur ≥ 2 des 3
   sous-périodes de 4 mois (définies §5.3), `R_an / maxDD_robuste` ≥ 0,4,
   **et le portefeuille bat C0 en ponctuel**.
4. N3 : borne basse 95 % de `R_an` > 0 sur **holdout + forward uniquement**.
5. Bootstrap stationnaire, `L = 2 ×` durée moyenne mesurée en C1, 10 000
   réplications, intervalles percentile ; **maxDD sur trajectoires de 365 j** ;
   `maxDD_robuste = max(Q95 research, maxDD observé validation)`.
6. Registre confirmatoire (3 tests, z = 2,13) / descriptif / validité.
7. Budget de 3 évaluations d'issue, **sans exemption**, correction
   `α / (k × m)`. **E′ consomme le regard 3/3.**
8. Fenêtres : research 2024-05-20 → 2025-08-31, validation → 2026-05-31,
   holdout → 2026-08-31.
9. Univers : `N = 25`, ≥ 180 j de bougies 1d, pivot unique à `N = 40` déclenché
   en C1 sous 50 entrées. **L'univers ne gate que les entrées** (partie 6).
10. Trois modèles de fill (barème de slippage par rang, §8), deux modèles de
    stop ; **le pire décide**.
11. Règle d'arrondi : rejet si l'arrondi déplace le risque de plus de 10 %.
12. **Seuil de rejet en contribution marginale : `ΔR_an` négatif ET borne haute
    90 % de `ΔSR` sous +0,10.**
13. Contrainte de queue : pire 5 jours > `R_an` → « fragile », poids `r/2`.
14. **Poids : risque par trade égal pour tout membre, fragiles à `r/2`. La
    sélection décide l'appartenance, jamais les poids.**
15. Clause a priori / sélectionné, clause de clôture §5.5, **règle de re-test :
    2 maximum par hypothèse, tranches de 6 mois de forward gelé, puis clôture
    définitive**.
16. **Stress de capacité : `R_an(C_max)` publié à l'étape E, plafond 0,3 % du
    volume médian 30 j point-in-time, risque non logé inemployé.**
17. **Les quatre arbitrages de l'annexe C.**

Sans les arbitrages, K5 n'est pas calculable et `r` n'est pas dérivable : **ils
bloquent l'étape C2.**

---

# Annexe C · Les quatre décisions qui vous reviennent

Tout le reste est technique et tranché dans ce document.

1. **`C_max`, `J`, `V`** — patrimonial. Sans eux, pas de critère d'arrêt
   économique. La partie 12 montre que le projet ne se justifie qu'à partir de
   `C_max` de l'ordre de 50-100 k$ : **c'est la décision la plus déterminante.**
2. **La tolérance de drawdown, en % du capital** — patrimonial. Seul paramètre
   de risque à fixer ; `r`, le plafond de positions et K4 en dérivent.
3. **H3 et la lettre du mandat** — une position dans le quintile relatif dépend
   en partie de la dispersion. Son témoin la rend interprétable ; il ne dit pas
   si elle vous convient. (Sans réponse, H3 reste en T2 et n'est jamais activée.)
4. **La doctrine §5.5** — engager du capital comme un pari sous perte bornée, et
   non comme une preuve. Un refus n'est pas illégitime : il signifie que le
   projet s'arrête à l'étape E, puisque la conviction demande 4 ans à `SR = 1,0`.

---

# Annexe D · Limites irréductibles et hypothèses non vérifiées

**Irréductibles, déclarées :** aucun historique de mark price, donc le modèle de
stop ne sera jamais exact · aucun historique d'OI, de carnet ni de bande de
trades · `max_leverage` et `szDecimals` non point-in-time · un halt temporaire
ou un relisting est invisible · le slippage historique par instrument n'existe
pas.

| # | Hypothèse | Statut | Vérifiée en |
|---|---|---|---|
| E-1 | **La littérature TSMOM transfère aux perps crypto 2024-2026** | **Le prior le plus lourd du document, et il est extérieur aux données** | C2, E |
| E-2 | Ratio `R_an/maxDD` de 0,4-0,8 pour ce type de système | **Fourchette externe non mesurée ici** ; gouverne toute la partie 3.2 et la conclusion sur `C_max`. La mesure de l'étape E la remplace | E |
| E-3 | Temps en position et durée moyenne | Inconnus — facteur 17 sur la cadence | **C1** |
| E-4 | Corrélations attendues entre H1, H2 et C0 | Supposées | C2 |
| E-5 | Autocorrélation du P&L journalier ≈ 0,05-0,10 | Supposée ; fixe la longueur de bloc | C1/C2 |
| E-6 | ~~`v` en unités de base~~ | **VÉRIFIÉ** — `v × close` = `dayNtlVlm` à 1,00 | — |
| E-7 | `fundingHistory` sans trous sur la fenêtre | Non vérifié | A |
| E-8 | Les délistés continueront de servir leur historique | Vérifié 10/10 à un instant `t`. **L'archivage de J1 est l'assurance contre une purge** | A |
| E-9 | Le système est tradable à petit capital après arrondi de taille | Non vérifié — la courbe de tradabilité C1 le mesure et `C_min` en est lu | **C1** |
| E-10 | Archive S3 `hyperliquid-archive` | Non vérifiée (pas de credentials AWS). Test d'1 h, hors chemin critique | — |
| E-11 | Seuil de volume de `scheduleCancel` | Non vérifié. **Le dead-man côté client est obligatoire de toute façon** | F |

---

# Annexe E · Ce que la revue destructive a retiré de mon propre premier jet

| Retiré / corrigé | Motif |
|---|---|
| Gate `Calmar_R ≥ 0,8` en C2 | Le maxDD est observé **une fois** sur 1,28 an (σ relatif 30-50 %) : un système au ratio vrai de 1,2 affiche 0,72 à 1,68. **Le gate tuait un bon système une fois sur deux.** Descendu en N2, sur quantile bootstrap |
| Facteur de sécurité 1,75 | Constante affirmée. Remplacée par le **quantile 95 % bootstrap du maxDD**, mesuré |
| `σ_ann ≈ 20R` pour calculer `SE(R_an)` | **Circulaire** (supposait `SR = 1`). Remplacé par `SE(SR) ≈ 1/√T`, sans hypothèse |
| H3 et H4 comme hypothèses primaires | 4 hypothèses = 5 tests confirmatoires (z = 2,33). **Descendues en T2** : 3 tests, z = 2,13, et H3 est corrélée 0,5-0,7 à H1 |
| Second témoin en T1 | Conditionnel à H3, donc T2 |
| Modèle de fill `delayed` | Résultat connu d'avance à 4h (corollaire 3) |
| Flux WS `trades` + bougies 1m en collecte | **Processus permanent et fragile** pour un bénéfice conditionnel à un projet qui peut ne pas exister (corollaire 4) |
| PIVOT vers 60+ instruments | Augmente le faux positif plus que l'information. **Un seul pivot, vers 40** |
| Ventilations régime/semestre comme critère | Fabriquent des récits. Déclassées en T3, sauf une robustesse (≥ 2 des 3 sous-périodes) |
| Seuil de rejet en contribution marginale « à écrire » | **Blanc dans un pré-enregistrement = gaming.** Rempli : `ΔR_an` < 0 et borne haute 90 % de `ΔSR` < +0,10 |
| Durcissement du seuil « du nombre d'exécutions » | Vague. Formule fixée : `α / (k × m)` |
| Choix entre les deux modèles de stop non spécifié | **Le pire des deux décide**, fixé d'avance |
| Absence de contrainte de queue | Le Sharpe **préfère les stratégies à queue gauche épaisse**, donc les plus cassables. Ajout : pire 5 jours, et statut « fragile » |
| Absence de clause de clôture | Le résultat modal est « indéterminé » ; sans clause, le projet tourne sans jamais se déclarer mort. §5.5 la fixe |
| Absence de contrôle de tradabilité à 10 k$ | Un edge réel mais intradable à 10 k$ n'est pas un système. Contrôle ajouté en C1 |

---

# Annexe F · Revue adversariale finale · appliqué, rejeté, résiduel

## F.1 Corrections de la revue REJETÉES après vérification

**Porte 25 k$ sur borne de confiance — rejetée, remplacée.** La correction
proposée (« passer si `écart moyen − 1,64 SE < 0,05R` ») inverse le rapport
coûts/erreurs : elle laisserait passer un système dont le vrai écart est 0,10R
dans ~39 % des cas — un faux passage engage 25 k$ sur une fuite d'exécution.
Le test ponctuel, lui, ne retient à tort un système bien calibré que dans
3-10 % des cas (SE ≈ 0,026R à 60 trades), et **le coût d'une fausse retenue
n'est qu'un délai** : rester à 10 k$ et ré-évaluer sur l'échantillon cumulé 30
trades plus tard. Décision : test ponctuel conservé, échec requalifié en
retenue (jamais un kill), taux d'erreur déclarés.

**« Au-delà de C0 » comme gate par hypothèse en C2 — rejeté, déplacé.** Une
jambe diversifiante (H2 contre H1) peut légitimement rendre moins que le bêta
témoin et pourtant améliorer le portefeuille. Exiger que chaque hypothèse batte
C0 aurait tué la diversification à la porte. La comparaison à C0 devient une
condition de **portefeuille**, en N2 : si le portefeuille ne bat pas le témoin,
la machine n'ajoute rien au bêta et K2 s'applique.

**Le chiffre « ~20-25 % de micro-live sur bruit » — rejeté, recalculé.** Il
ignorait les conditions de sous-périodes et de Calmar. La chaîne complète donne
**~10 %** (dérivation en §5.5), inscrit avec sa définition exacte : probabilité
qu'au moins une de deux hypothèses **sans aucun edge** franchisse C2 puis N2.

**Le barème de slippage « 5-20 bp » proposé en exemple — non repris tel quel.**
Mesure faite (13 perps, rangs 1-35) : demi-spreads de 0,06 à 1,5 bp. Barème
retenu : 2/3/5 bp par tranche de rang, soit 3-30× le demi-spread courant,
déclaré contaminé et remplacé par la mesure shadow en avant, jamais
rétroactivement.

## F.2 Ce que cette dernière passe a trouvé au-delà de la revue

- **« ≥ 2 des 3 semestres » était arithmétiquement faux** : validation +
  holdout font 12 mois, pas 18. Corrigé en trois sous-périodes de 4 mois,
  datées.
- **L'horizon du maxDD bootstrap n'était pas déclaré** — le quantile dépend de
  la longueur des trajectoires. Fixé : 365 jours, l'horizon de K4.
- **Le régime (`SMA50`) ne disait pas s'il était par instrument ou marché.**
  Fixé : par instrument, partout.
- **C0 est long-only et ne témoigne pas du côté short** — limite déclarée
  plutôt que masquée.
- **La sortie d'univers d'un instrument aurait été un signal de sortie
  déguisé.** Fixé : l'univers ne gate que les entrées ; une position ouverte va
  à sa sortie naturelle ; un délisting force la clôture à la dernière bougie.
- **E′ consommait ou non le troisième regard — non dit.** Fixé : il le
  consomme.
- **Permutation et préfixe ont des portées différentes** (pipeline vs
  features) ; une ligne le dit pour qu'aucun des deux ne soit « économisé ».

## F.3 Degrés de liberté résiduels, tous déclarés

1. **Les constantes du barème de slippage** (2/3/5 bp) et le facteur 2 de `L` :
   des conventions — mais figées avant toute observation, non ajustables, et la
   première est bornée par une mesure (3-30× le demi-spread).
2. **Le troisième regard, s'il n'est pas utilisé par E′**, reste un tirage
   disponible ; son usage exigera un motif journalisé avant exécution.
3. **La fourchette externe Calmar 0,4-0,8** (E-2) reste une hypothèse non
   mesurée jusqu'à l'étape E — elle gouverne la conclusion sur `C_max`.
4. **Les probabilités conditionnelles ~0,6 de la chaîne §5.5** sont des
   approximations d'ordre de grandeur, pas des bornes exactes.

## F.4 Risques méthodologiques restants, irréductibles et assumés

- Stops déclenchés sur un mark price sans historique : « le pire des deux
  modèles décide » borne le biais, ne l'élimine pas.
- 1,28 an de research : C2 tue un bon système ~25-30 % du temps, et ~10 % de
  bruit pur peut atteindre le micro-live — les deux sont le prix, chiffré, du
  pari sous perte bornée.
- Le slippage historique par instrument n'existe pas ; le barème est une
  convention conservatrice contaminée par la microstructure d'aujourd'hui.
- La décroissance de l'edge TSMOM n'est pas testable en backtest ; seul le
  forward gelé la mesure.

---

# Annexe G · Arbitrages rendus et amendement de capital initial (2026-08-31)

## G.1 Les quatre arbitrages (Vincent, 2026-08-31, verbatim opérationnel)

| Paramètre | Valeur |
|---|---|
| `C_max` (taille cible économique/capacité) | **100 000 $** |
| `J` (jours-opérateur/an, régime stationnaire) | **15** |
| `V` (valeur d'une journée) | **400 $** |
| Tolérance de drawdown | **20 %** (K4 kill à 25 %) |
| H3 | **T2, non activée** tant que T1 n'a pas produit un survivant |
| Doctrine du pari borné | **Acceptée** : capital réel petit dès les conditions pré-enregistrées franchies, sans attendre la preuve complète |

Conséquences mécaniques : barre K5(c) = **6,2 %/an net à `C_max`** ·
`r = 20 % / maxDD_robuste` · `N_max = 3 % / r` · rendement attendu sous
l'hypothèse E-2 (ratio 0,4-0,8) : 8-16 %/an — **la barre K5 est sous le bas de
la fourchette attendue : l'économie du projet est cohérente d'avance.**

## G.2 Amendement de capital initial · `C_min` remplace le 10 k$ forfaitaire

**Principe (Vincent) : `C_max` est une cible de capacité, pas le capital
d'entrée. Le premier probe live achète l'information au coût de capital risqué
minimal.** Le palier d'entrée n'est plus 10 000 $ par défaut : c'est
**`C_min`, déterminé à l'étape C1** — donc sans toucher `R`, ce qui rend
l'amendement **libre de contamination** : `C_min` dérive du recensement de
signaux et de la mécanique de sizing, jamais des résultats.

**Règle de calcul, figée avant que C1 ne tourne** (constantes nouvelles,
déclarées ici même — c'est le seul degré de liberté ajouté par cet amendement
et il est fermé avant observation) :

> `C_min` = le plus petit capital, arrondi aux **500 $ supérieurs**, tel que :
> *(a)* **≥ 90 %** des signaux du recensement C1 survivent à la règle d'arrondi
> de taille (le pas `szDecimals` déplace le risque de moins de 10 %) ;
> *(b)* chaque position respecte le **notionnel minimal d'ordre de 10 $** de
> Hyperliquid (à re-vérifier en étape F sur testnet) ;
> *(c)* `N_max` positions simultanées sont finançables sous le budget de
> risque brut de 3 %.

**Échelle de capital amendée** :
`C_min` → 10 000 $ → 25 000 $ → 50 000 $ → 100 000 $ (= `C_max`).
La porte `C_min` → 10 k$ porte les preuves de l'ancienne porte 25 k$
(3 mois live, ≥ 60 trades, écart de suivi < 0,05R ponctuel — échec = retenue,
jamais kill —, zéro incident sur 4 semaines, DD < 50 % de la tolérance).
Les portes suivantes gardent leurs preuves inchangées. Les kills K3/K4/K5
s'appliquent en % et en R : ils sont invariants au capital.

Le contrôle de tradabilité C1 publie la **courbe de survie des signaux en
fonction du capital** (2 k$ → 10 k$ par pas de 500 $), dont `C_min` est lu
mécaniquement. Aucun autre critère de survie d'hypothèse ne change.
