# E2 — manifeste d'exécution des contrôles diagnostiques S2

Mandat E2 (Vincent, via coordinateur), base `main` = `1ba9e4c`. Ce document
est **committé AVANT le premier run réel** : c'est sa seule raison d'être.

---

## 0 · Ce que ce manifeste EST, et ce qu'il n'est PAS

**C'est un plan diagnostique RÉTROSPECTIF.** Il décrit comment la batterie
S2 (mergée en E1, `docs/MACHINE-V2.md` §S2) est branchée sur le moteur exp1
réel, et sur quelles fenêtres déjà brûlées elle est passée, pour observer
**le comportement de la batterie** — pas la qualité des hypothèses.

**Ce n'est PAS un T0 de candidat.** Les placebos, les témoins et les seuils
décrits ici sont choisis **aujourd'hui, en 2026-09**, en connaissance des
verdicts historiques. Ils n'ont **jamais** été pré-enregistrés au T0 de H1,
H2 ou H-R1, et prétendre le contraire serait une antidate. Aucune ligne de
`PREREGISTRATIONS.jsonl` n'est écrite pour eux, aucune transition n'est
écrite dans `REGISTRY.jsonl`, aucun gel n'est déclaré, le throttle §5 n'est
pas touché.

**Conséquences, écrites avant de regarder :**

1. Un `KILL` sur H1, H2 ou H-R1 **ne valide pas** la batterie. Ces trois
   hypothèses sont mortes par leurs propres readouts gelés ; les tuer à
   nouveau, avec des placebos choisis après coup, ne prouve rien —
   `MACHINE-V2.md` §7.4 l'interdit explicitement comme cible de calibration.
2. Un `PASS` **n'est pas un échec** de la batterie ni une réhabilitation de
   l'hypothèse. S2 est KILL-ONLY : sur fenêtre brûlée, ne pas tuer est une
   absence d'objection, jamais une preuve (§S2.1, §6.4).
3. **Aucune prédiction n'est publiée ici** sur les kills attendus, et aucun
   seuil ne sera ajusté après lecture. Les seuils sont ceux d'E1, hashés
   ci-dessous, et le hash est vérifié par la batterie à chaque run
   (`expect_thresholds_sha`, obligatoire depuis E1).
4. Le seul critère de réussite d'E2 est : **l'adaptateur est conforme,
   fail-closed et reproductible, et les trois diagnostics sont publiés sans
   calibration.** Le nombre de contrôles tués n'en fait pas partie.

---

## 1 · Les trois contrôles et leurs fenêtres — allowlist stricte

| Contrôle | Programme | Fenêtre AUTORISÉE, et la seule | Bornes epoch |
|---|---|---|---|
| **H1** | Exp1 | Research-1 | `1716163200` → `1756598400` |
| **H2** | Exp1 | Research-1 | `1716163200` → `1756598400` |
| **H-R1** | Exp2 | Research-2 | `1756684800` → `1780272000` |

**Fail-closed, contrôlé DANS l'adaptateur** (`exp1_adapter.py`) :

- **Holdout-2** (`1780272000` → `1788220800`) est refusé pour les trois,
  par un test dédié. Il reste intégralement scellé.
- Toute fenêtre qui **déborde** de l'allowlist du contrôle, même
  partiellement, est refusée — y compris Research-2 pour H1/H2 et
  Research-1 pour H-R1 (fenêtre contaminée par l'autre expérience,
  interdiction déjà écrite dans `exp2.evaluate2`).
- Toute fenêtre **non déclarée** est refusée. La sous-période diagnostique
  ne peut être qu'un **sous-intervalle** de la fenêtre autorisée.
- Le refus est une exception, jamais un `continue` : cinq défauts d'E1 ont
  tous été des sous-comptages silencieux dans le sens permissif.

**Aucun regard n'est consommé.** L'adaptateur n'appelle **jamais**
`run.evaluate()` ni `exp2.evaluate2()`, qui écrivent dans
`docs/v5/LOOKS.jsonl`. Il réutilise les fonctions sans effet de bord :
`run._entries` (recensement sans issue) et `exp2.build_spans` (spans
signal-only). `LOOKS.jsonl` est vérifié inchangé **par octets** en test.

---

## 2 · Implémentation réutilisée — briques, pas reconstruction

Règle de conservation (`BRIQUES.md`, Vincent 2026-08-31) : consulter le
registre AVANT toute reconstruction. **Rien n'est réimplémenté.** Ancre :
tout à `1ba9e4c`, sha256 (16 premiers) des fichiers réellement importés :

| Brique réutilisée | Fichier | sha256 |
|---|---|---|
| Résolution unique, fills, ATR, Donchian | `research/exp1/engine.py` | `4f636002ca9bc28e` |
| Signaux H1 / H2 / C0, contexte 1d | `research/exp1/signals.py` | `08b86aff8b1fd26c` |
| Univers point-in-time hebdo | `research/exp1/universe.py` | `5701da4069a2963f` |
| Série journalière, bootstrap, maxDD | `research/exp1/stats.py` | `5af7c9e9e924d067` |
| Spans H-R1 / T-BH (signal-only) | `research/exp1/exp2.py` | `2b72d66e7ef4b294` |
| Recensement d'entrées H1/H2/C0 | `research/exp1/run.py` | `6ec3f684ec59836f` |
| Chargement archive (lecture seule) | `research/exp1/data.py` | `cef4e11c738ef75c` |

---

## 3 · Paramètres historiques exacts — recopiés, jamais réglés

Gelés en annexe B-1 de V5.2 (`signals.py`), invariant 12 :

- **H1** : `d_in=55`, `d_out=20`, `stop_mult=2.5`, `expiry=60`, sortie
  Donchian trailing ; entrée = cassure Donchian-55 confirmée par
  `ret_30d` de même signe.
- **H2** : `z=3.0`, `lookback=6`, `exit_len=20`, `stop_mult=2.0`,
  `expiry=12`, sortie SMA ; entrée = reversal `|ret_6| > 3×ATR14` contre
  le régime journalier.
- **H-R1** : détention continue **sans stop** (`resolve_hold`), entrée au
  premier open 4h après passage du régime 1d à UP (`close_1d > SMA50_1d`,
  bougies closes), sortie au premier open 4h après passage à DOWN, ou
  sortie d'univers, ou délisting. `SMA_REGIME=50`.
- **Univers** : top-25 par volume USD médian 30 j, profondeur 1d ≥ 180
  bougies closes. **Modèle de coûts : `pessimistic`** (fee `2×FEE_RT`,
  `stop_slip 2×`, slippage par rang doublé) — le pire décide (V5.2 §8.5).
- **Bootstrap** : `L=14.0` pour H1/H2 (correction mécanique journalisée
  dans `LOOKS.jsonl` n=2), `L=17.4` pour H-R1 (dérivé de E2-C1).
- **Modèles de stop** : `intrabar` et `close` calculés tous les deux ; le
  **pire des deux décide** (héritage V5.2), comme dans `m1run`.

---

## 4 · Témoins et placebo mécanique — DÉCLARÉS ICI, choisis aujourd'hui

Les noms d'arme sont ceux de la batterie E1 (`stress.CANDIDATE`,
`stress.TWIN`, `stress.T_BH`, `stress.PLACEBO`).

| Contrôle | `twin_price_only` | `t_bh` | Placebo mécanique |
|---|---|---|---|
| **H1** | cassure Donchian-55 **sans** la confirmation `ret_30d` (le déclencheur prix seul) | panier T-BH (long à l'entrée dans le top-25, sortie à la sortie d'univers), code `exp2.build_spans("TBH")` | contexte 1d **décalé de +180 jours**, circulaire : la forme du déclencheur est conservée, la feature de confirmation ne correspond plus au prix |
| **H2** | reversal `|ret_6| > 3×ATR` **sans** la condition de régime | idem | idem (le régime décalé) |
| **H-R1** | **sans objet, déclaré** : H-R1 n'a pas de feature non-prix à retirer — son mécanisme EST le régime dérivé du prix. Témoin unique. | panier T-BH, le témoin historique d'Exp2 | flips de régime **décalés de +180 jours**, circulaire |

**Le décalage de +180 jours est déterministe, fixé ici, et identique pour
les trois.** Il n'est ni tiré au sort ni choisi parmi plusieurs essais.
`C0` (panier régime-seul, témoin historique de H1/H2) est en outre publié
comme **arme diagnostique supplémentaire**, sans rôle de gate.

---

## 4bis · Diagnostics NON TUEURS — grilles déclarées

§S2.6 dernier point : sous-périodes, sensibilité top-N, choc de funding,
transfert inter-venue « rapportent sans tuer ». Grilles fixées ici, avant
le run, identiques pour les trois contrôles :

- **sous-périodes** : les deux moitiés calendaires de la fenêtre autorisée
  (`H1`/`H2` : Research-1 coupée en deux ; `H-R1` : Research-2 coupée en
  deux). **Puissance faible par construction**, et le rapport le dit.
- **top-N** : `15`, `25` (l'historique), `40`.
- **choc de funding** : `×0,5` et `×2,0` sur les taux réalisés.
- **transfert inter-venue** : **sans objet** — archive Hyperliquid seule ;
  `cross_venues` reste vide et l'adaptateur lève si on le demande.

Aucun de ces chiffres n'entre dans `verdict` : la batterie le calcule à
partir de `kills` seul, et un test d'E1 l'épingle.

---

## 5 · Traduction exacte de chaque champ de `Variant`

`Variant` est défini en E1 (`stress.py`). Chaque champ actif **modifie
réellement** l'exécution ; tout champ non supporté par un contrôle donné
**lève** (`AdapterRefusal`), jamais ignoré.

| Champ | Traduction dans le moteur exp1 |
|---|---|
| `cost_mult` | multiplie **au-dessus du pessimiste** : `fee_rt ×= m`, `stop_slip ×= m`, `slip ×= m`. `m=2` ⇒ `4×FEE_RT`. |
| `entry_delay_bars` | `entry_bar += n` (bougies 4h). L'entrée décalée hors série ⇒ trade abandonné, compté dans le rapport. |
| `worst_fill` | slippage forcé au **pire palier de rang** (5 bp) pour toutes les positions, quel que soit le rang réel, en plus du doublement pessimiste. Distinct de `cost_mult` : frappe le fill, pas les frais. |
| `placebo` | remplace le contexte 1d (H1/H2) ou les flips de régime (H-R1) par leur version **décalée de +180 j**, cf. §4. |
| `drop_coins` | les positions sur les coins nommés ne sont pas prises (jackknife *leave-one-out sur l'ensemble réalisé*). **L'univers n'est PAS re-classé** : retirer un coin du top-25 décalerait le rang de tous les autres, et le jackknife mesurerait alors deux choses à la fois — la concentration ET un changement d'univers. Précision apportée AVANT le premier run. |
| `param_overrides` | écrase les paramètres gelés du §3, par nom (`d_in`, `d_out`, `stop_mult`, `expiry`, `z`, `lookback`, `exit_len`, `sma_regime`). Un nom inconnu **lève**. |
| `top_n` | passé à `universe.membership_table(top_n=…)`. |
| `window` | sous-intervalle de la fenêtre autorisée ; **hors allowlist ⇒ lève**. |
| `funding_shock` | multiplie les taux de funding réalisés par le facteur. |
| `venue` | **lève systématiquement** : l'archive est Hyperliquid seule, aucun transfert inter-venue n'est possible pour ces trois contrôles. `cross_venues` reste donc vide, et le rapport dit « not applicable ». |
| `arms` | armes demandées, cf. §4 ; une arme non définie pour le contrôle **lève**. |

---

## 6 · Seuils de batterie — ceux d'E1, inchangés, hashés

```
thresholds_sha = a49130ee1688e22054ea6f50339c29fdec0b98317304964faf2e364b98ce82d3
{"cost_mult": 2.0, "entry_delay_bars": 1, "neighborhood_dead_fraction": 0.5,
 "neighborhood_points": 4, "neighborhood_rel": 0.2,
 "placebo_margin_calmar": 0.05, "witness_margin_calmar": 0.05}
```

Passé en `expect_thresholds_sha` à chaque run : la batterie refuse de
tourner si un seuil a bougé (invariant 10/19). **Aucun seuil n'est modifié
en E2**, ni avant, ni après lecture.

Voisinage K-S2e, seuils perturbés par contrôle (numériques du §3) :
H1 `{d_in, d_out, stop_mult, expiry}` · H2 `{z, lookback, exit_len,
stop_mult, expiry}` · H-R1 `{sma_regime}`.

---

## 7 · Sorties attendues et leur emplacement

Un rapport par contrôle, JSON canonique, hashé par
`stress.report_sha256` :

```
docs/machine/e2/STRESS-REPORT-H1.json
docs/machine/e2/STRESS-REPORT-H2.json
docs/machine/e2/STRESS-REPORT-HR1.json
docs/machine/e2/READOUT.md          — readout consolidé (faits | interprétation)
```

Chaque rapport porte : le verdict brut, les cinq checks avec leurs mesures,
les diagnostics non-tueurs, les seuils et leur hash, **la liste exacte des
fenêtres réellement lues** (émise par l'adaptateur, pas déclarée), et le
statut `VALID` / `INVALID` avec cause.

**Reprise après défaut d'implémentation** : un rapport remplacé n'est
jamais supprimé — il est marqué `"status": "INVALID"` avec sa cause, et le
nouveau rapport est ajouté à côté. On ne fait pas disparaître un run raté.

---

## 8 · CORRECTION 1 — écrite AVANT le re-run (revue indépendante, 3456f53)

Le texte scellé au §0-§7 **n'est pas modifié** : le réécrire après lecture
serait l'antidate que les revues traquent. Cette section s'y **ajoute**, et
elle est committée avant toute nouvelle exécution.

### 8.1 Les runs de `3456f53` sont NON CONFORMES — invalidés, conservés

Deux non-conformités, toutes deux fondées :

1. **La preuve de fenêtre prouvait la requête, pas les données lues.**
   `windows_read` enregistrait la fenêtre *demandée* ; les résolveurs
   recevaient ensuite les séries **complètes** et pouvaient indexer
   au-delà. Instrumenté et confirmé : H1 sort 9 fois après la borne
   Research-1, et **H-R1 lit 7 fois la barre `1780272000` — la première
   barre de Holdout-2**. L'affirmation `holdout2_never_read: true` était
   donc **fausse**. Il s'agit de l'artefact de bord classique d'un
   backtest, pas d'une exploration du holdout ; **la portée de ce contact
   est remontée à Vincent et n'est pas préjugée ici.**
2. **Le placebo ne mettait pas en œuvre le caractère CIRCULAIRE scellé**
   au §4 : le code appliquait un simple retard (`t − lag`,
   `eff + lag`), sans rebouclage. Le mot scellé est « circulaire ». Les
   rapports ne sont donc pas conformes au plan.

Les trois rapports sont conservés en `*-INVALID-*.json` avec leur cause.

### 8.1bis ARBITRAGE VINCENT — rendu, formel

Le contact historique avec Holdout-2 (7 lectures de la barre d'ouverture
`1780272000` par le run non borné, et par `E2-C2-readout.json` lui-même)
est classé **contact technique NON INFLUENT, sans contamination
informationnelle**.

**Holdout-2 n'est PAS brûlé.** Il conserve l'intégralité de sa valeur
probante future, et reste ouvrable une seule fois, sur décision Vincent,
avec pré-enregistrement AVANT ouverture (`MACHINE-V2.md` §1.2.3).

**Conséquence de rédaction, permanente** : Holdout-2 ne doit **plus jamais**
être décrit globalement comme « jamais lu » ou « jamais touché ». Toute
affirmation doit être **bornée à ce qu'elle prouve réellement** — par
exemple « non touché par ce run », adossée à une preuve couvrant tout le
chemin de calcul. Les champs `holdout2_never_read` puis
`holdout2_never_touched` ont été retirés pour cette raison.

### 8.2 Politique de bord — CHOISIE ICI, avant d'en voir l'effet

**Les séries sont TRONQUÉES à `t < window[1]` avant d'atteindre les
résolveurs.** Une position encore ouverte à la borne se clôt à la dernière
barre intra-fenêtre.

*Pourquoi celle-ci.* C'est une **borne structurelle** : aucun index dans
une série tronquée ne peut dépasser la fenêtre, donc la preuve ne dépend
plus d'une déclaration. Et elle **préserve la population d'entrées** (déjà
filtrée par la fenêtre), donc la batterie continue de juger le même
candidat que l'historique.

*Biais déclaré, et il est réel.* Les dernières positions sont **censurées**
: leur R est mesuré sur un horizon raccourci, ce qui comprime les issues
extrêmes dans les deux sens. L'alternative — refuser d'ouvrir ce qui ne
peut pas se clore dans la fenêtre — a été **considérée et écartée** : elle
change la population d'entrées, et la batterie jugerait alors un candidat
différent de celui de l'historique. Ce choix n'est pas rediscuté après
lecture des résultats.

*Conséquence attendue et assumée* : les métriques ne coïncideront plus au
centième avec `E2-C2-readout.json`, **parce que l'artefact historique
lui-même faisait ce contact de bord**. Le verdict historique Exp2 n'est ni
touché ni rediscuté — hors périmètre.

### 8.3 Placebo — la sémantique scellée, mise en œuvre

**Rotation CIRCULAIRE de la série journalière de 180 barres**, horodatages
conservés : la valeur utilisée à l'indice `i` est celle de l'indice
`(i − 180) mod N`. Les premières barres rebouclent depuis la fin — c'est ce
que « circulaire » veut dire, et c'est ce que le §4 avait scellé. Une seule
primitive, appliquée aux trois contrôles : H1/H2 en tirent leur contexte
1d, H-R1 ses flips de régime.

*Limite déclarée* : une rotation circulaire réintroduit de l'information
postérieure dans les premières barres du placebo. C'est inhérent au mot
scellé, et le placebo n'est **pas** un bras de promotion — il ne sert qu'à
mesurer si le candidat le domine.

### 8.4 Empreintes — sémantique explicite

- `measurement_sha256` : empreinte de la **MESURE**. Exclut
  `generated_at` et les champs d'annotation (`status`, `invalid_cause`,
  `superseded_by`). **Invariante quand un rapport est annoté INVALID** :
  la mesure est ce qu'elle a été, l'annotation est une métadonnée.
- La publication **REFUSE d'écraser** un rapport existant dont la mesure
  diffère. Une reprise passe par `invalidate()`, qui déplace l'ancien vers
  `-INVALID-<n>.json` en préservant son `measurement_sha256`.

---

*Sources : `docs/MACHINE-V2.md` §S2 et §7.4 (gelée, sha256 49e884e2…) ·
`docs/ROADMAP-V5.2.md` annexes B-1/B-9/§8.5 · `docs/EXPERIMENT-2-PROPOSAL.md` ·
`docs/v5/FREEZE.json` · `docs/v5/LOOKS.jsonl` (n=2 : L=14) ·
`docs/BRIQUES.md`.*
