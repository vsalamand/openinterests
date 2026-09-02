# Contamination du funding — un zéro fabriqué qui déclenchait des entrées

**2026-09-02. Bloqueur avant tout Micro-live. Mandat Vincent, même jour.**

Une donnée absente était remplacée par zéro. La branche A des règles gelées
se déclenche sur `funding ≤ 0`. **Le défaut ne dégradait pas le signal : il
en fabriquait.**

Ce document mesure la portée exacte, rend le verdict sur le Crash-test
historique, et nomme ce qui dépasse le mandat d'exécution.

---

## 1 · Les conversions d'un funding absent en zéro

| Chemin | Site | État |
|---|---|---|
| **Crash-test historique** (`S2`) | `exp1/m1data.py:89` — `sum(fh.get(b + i*3600, 0.0) …)` | **contaminé, mesuré** |
| **Validation technique** (`S3`), version ré-instanciée | `scripts/shadow_m1c1_v2.py` | **corrigé** 2026-09-02 |
| **Stratégie Positionnement historique** (`M1-C1`), shadow **en production** | `scripts/shadow_m1c1.py:82` | **contaminé, ACTIF** |
| **Exécuteur Hyperliquid** | — | **ne lit aucun funding** |
| Résolution de trade (coût de portage) | `exp1/engine.py:109,156` — `funding.get(h, 0.0)` | biais de **coût**, jamais de signal |

La distinction qui compte : `engine.py` applique le funding comme un
**coût** sur une position déjà ouverte — un coût manquant lu comme nul rend
le résultat optimiste, ce qui est un biais mesurable et borné. `m1data.py`
et les collecteurs l'appliquent comme une **feature de décision** — un
funding manquant lu comme nul **ouvre une position**. Le même `.get(…, 0.0)`
n'a pas la même gravité aux deux endroits.

---

## 2 · Ce que l'absence était, réellement

Ce ne sont **pas des trous d'archive**. `data/hl/funding.jsonl.gz` n'a
aucune discontinuité pour les coins concernés : le funding **commence à la
date de cotation du coin sur Hyperliquid**.

| Coin | Début du funding HL | Couverture sur la fenêtre du Crash-test |
|---|---|---|
| XMR | 2026-01-15 | 23,6 % |
| LIT | 2025-12-22 | 27,6 % |
| ZEC | 2025-10-02 | 41,6 % |
| PUMP | 2025-07-10 | 56,2 % |
| BTC, ETH, … | 2024-10-29 | 100 % (5 heures manquantes, incident du 2025-07-19) |

Les zéros portaient donc sur des périodes où le coin **existait sur Binance
mais pas encore sur Hyperliquid** — l'exploration lit les bougies Binance et
le funding Hyperliquid.

---

## 3 · Portée mesurée sur le Crash-test historique

Fenêtre `2024-10-29 → 2026-06-01`, univers point-in-time HL top-25,
**47 122 barres réellement évaluées** (hors univers = jamais évaluées) :

| | Barres | Part |
|---|---|---|
| Barre évaluée dont **le funding propre** est fabriqué | **64** | 0,136 % |
| Barre évaluée dont **la fenêtre de règle de 180 barres** touche du zéro fabriqué | **8 533** | **18,108 %** |

Les deux comptent, pour deux raisons différentes :

- la **branche A** teste `funding ≤ 0` sur la barre évaluée → les 64 ;
- la **branche B** compare le funding courant à un **percentile sur 180
  barres** → un seul zéro fabriqué déplace le percentile des 180 barres qui
  le suivent. C'est pourquoi BTC, dont l'archive est complète à 100 %,
  compte quand même **643 fenêtres touchées** : cinq heures manquantes en
  contaminent 643.

**18 coins sur 19 évalués sont touchés.** Seul PUMP ne l'est pas, parce que
son entrée dans l'univers HL est postérieure à sa date de cotation.

---

## 4 · PUMP — cause établie, sans « très probablement »

Le seul signal émis par la Validation technique jusqu'ici. Rejoué sur les
deux archives, barre du `2026-09-02T04:00:00Z` :

| Archive | `fund` | `signal_a` | `signal_b` | signal |
|---|---|---|---|---|
| ancienne (contaminée) | **0.0** *(fabriqué)* | **1** | 0 | **LONG** |
| nouvelle (corrigée) | **4,74333e-05** *(réel, positif)* | **0** | 0 | **aucun** |

Le funding réel est **positif**. La branche A exige `funding ≤ 0` : elle ne
devait pas se déclencher. **Le signal PUMP a été fabriqué par le zéro.**
Il reste exclu, et le compteur reste à **0 / 5**.

---

## 5 · Détection d'une réponse tronquée

L'API `fundingHistory` plafonne à **500 lignes** et rend une série tronquée
**sans erreur**. Trois gardes, désormais :

1. **pagination** — 480 heures par page, jusqu'à couvrir la fenêtre
   demandée. Vérifié : 1 080 points sur 45 jours, **zéro trou** ;
2. **aucun défaut** — une barre sans ses 4 taux horaires ne porte pas de
   champ `fund` du tout. Elle porte `fund_hours < 4` ;
3. **échec du cycle** — un coin dont la fenêtre de règle contient une seule
   barre trouée est **INDÉTERMINÉ**, donc non évalué et non exposable.

---

## 6 · L'invariant, énoncé (mandat Vincent)

> **Une donnée requise absente rend le cycle INVALIDE et interdit toute
> nouvelle exposition. Jamais de valeur par défaut, jamais zéro.**

Inscrit dans `machine/shadow.py` (`REQUIRED_DATA_INVARIANT`), appliqué par
`funding_coverage`, et testé. Il généralise R-05 — « un score absent n'est
pas un score faible » — au seul endroit où le lire de travers **invente des
trades**.

---

## 7 · Couverture du funding au cycle du 2026-09-02T09:11:34Z

| | |
|---|---|
| Barres | **4 500** (20 coins × 225) |
| À couverture complète | **4 500 — 100,00 %** |
| Points horaires de funding | **18 000**, 4 par barre, **aucun défaut** |
| Bornes | `2026-07-26T20:00:00Z` → `2026-09-02T07:00:00Z` |
| Bougies de prix | `2026-07-26T20:00:00Z` → `2026-09-02T04:00:00Z` |
| Frontière du cycle (barre en cours, **jamais évaluée**) | `2026-09-02T08:00:00Z` |

**Le départ de la Validation technique au `2026-09-02T09:11:34Z` est
confirmé** : couverture complète démontrée, commit épinglé
`98900365a5230994b9fbbd4f01089bffcaba6569`, arbre propre.

---

## 8 · Verdict

### Crash-test historique : **INVALIDE**

Des valeurs absentes ont été converties en zéro, sur 18,1 % des barres
évaluées. Le `PASS` du `2026-09-02T09:02Z`
(`M1-C1-V2-STRESS-REPORT.json`, sha256 `83ecc550…`) **ne vaut plus**.

Il ne devient pas un KILL : un crash-test invalide n'a rien tranché du
tout. Et un futur `PASS`, sur données corrigées, resterait **une absence
d'objection, jamais une confirmation** (§S2.1).

### Ce qui dépasse le mandat d'exécution — **ESCALADE**

Trois conséquences que je n'ai pas le droit de trancher seul :

1. **L'exploration historique qui a SÉLECTIONNÉ `M1-C1` a utilisé le même
   `m1data.build_coin`**, donc les mêmes zéros fabriqués. Le candidat gelé
   a été choisi sur des données contaminées.

2. **Les cibles de parité des témoins** (`Calmar_robuste` 0,831 / −0,023 /
   −0,008) viennent de ce run contaminé. Ma vérification de parité a fait
   exactement ce qu'elle promettait — reproduire fidèlement le run
   historique — mais **corriger le funding la fera échouer par
   construction**. Le driver perdrait alors la seule chose qui l'autorise à
   se servir de ces témoins, et **changer les cibles pour les faire
   correspondre à un nouveau run serait ajuster le témoin à sa réponse.**

3. **Le shadow de la Stratégie Positionnement historique tourne en ce
   moment** sur le VPS avec le défaut intact : fenêtre de 32 jours contre
   un plafond de 500 lignes = **11,2 jours de funding remplacés par zéro**,
   et la branche A se déclenche sur `funding ≤ 0`. Ses signaux depuis le
   2026-09-01 sont suspects. Le mandat m'interdit de modifier la Stratégie
   Positionnement ; je le signale sans y toucher.

La question de gouvernance, à trancher par Vincent : corriger la donnée
est-il un **erratum mécanique** (précédent : l'erratum `M1-TRIALS`, « aucun
re-run »), ou une correction qui **change la sémantique du signal** et
impose donc un nouveau candidat avec un nouveau T0 (§1.2.4) ? Les signaux
produits changent — PUMP le prouve — alors que la règle, elle, ne bouge pas
d'une ligne.

---

*Mesures reproductibles : `data/hl/funding.jsonl.gz` (committé),
`m1data.build_coin`, `machine/m1_adapter._ranks`. Aucune performance ni
aucun outcome scellé n'a été lu pour établir ce rapport — seules des
présences et absences de données.*
