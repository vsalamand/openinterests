# E2 — readout consolidé des trois contrôles diagnostiques

Mandat E2. Plan : [`../E2-DIAGNOSTIC-MANIFEST.md`](../E2-DIAGNOSTIC-MANIFEST.md),
committé avant le premier run, **amendé §8 avant les re-runs** (politique de
bord et sémantique du placebo, choisies avant d'en voir l'effet). Base
`main` = `1ba9e4c`.

**Les faits observés et leur interprétation sont séparés, et l'interprétation
ne conclut rien sur la qualité de la batterie.**

> **Ces chiffres sont ceux des runs 2 (H1, H2) et 3 (H-R1).** Les runs
> antérieurs sont conservés en `*-INVALID-*.json` avec leur cause (§1.6) :
> ils lisaient des barres hors fenêtre et appliquaient un placebo non
> conforme au manifeste. **Ne pas citer les anciens chiffres.**

---

## 1 · FAITS — ce que les runs ont produit

### 1.1 Verdicts bruts

| Contrôle | Fenêtre lue | Verdict | Kills déclenchés | `measurement_sha256` |
|---|---|---|---|---|
| **H1** | Research-1 | `KILL` | K-S2a, K-S2b, K-S2e | `534cc911a4107fde…` |
| **H2** | Research-1 | `KILL` | K-S2a, K-S2b, **K-S2c**, K-S2e | `775f9ba814daa8db…` |
| **H-R1** | Research-2 | `KILL` | K-S2a, K-S2b, K-S2e | `0b5879889741d7b3…` |

`measurement_sha256` couvre la **mesure** : il exclut l'horloge et les champs
d'annotation, donc annoter un rapport INVALID ne le change pas (manifeste
§8.4). Vérifié sur les sept artefacts.

### 1.2 Détail par check

| Check | H1 | H2 | H-R1 |
|---|---|---|---|
| **K-S2a** friction (coûts ×2) | KILL · `R_an=-61,67` | KILL · `R_an=-96,68` | KILL · `R_an=-206,97` |
| **K-S2b** exécution | KILL · T-BH non battu (`Δ=-0,313`) ; jumeau battu (`+0,281`) | KILL · T-BH non battu (`-0,530`) ; jumeau battu (`+0,089`) | KILL · T-BH non battu (`-0,047`) |
| **K-S2c** placebo circulaire | **pas d'objection** · `Δ=+0,214` | KILL · `Δ=+0,005` (< marge 0,05) | **pas d'objection** · `Δ=+0,057` |
| **K-S2d** concentration | **pas d'objection** · LINK : `-39,34 → -47,82` | **pas d'objection** · XRP : `-62,30 → -67,08` | **pas d'objection** · ZEC : `-183,94 → -211,90` |
| **K-S2e** fragilité | KILL · 4 params fragiles (`d_in`, `d_out`, `expiry`, `stop_mult`) | KILL · 5 params (`exit_len`, `expiry`, `lookback`, `stop_mult`, `z`) | KILL · `sma_regime` 4/4 mort |

### 1.3 Diagnostics non tueurs (n'entrent dans aucun verdict)

`R_an` par grille :

| | H1 | H2 | H-R1 |
|---|---|---|---|
| baseline | −39,34 | −62,30 | −183,94 |
| sous-période 1<sup>re</sup> moitié | −21,41 | −93,25 | −181,77 |
| sous-période 2<sup>e</sup> moitié | −61,74 | −26,68 | −123,73 |
| top-N 15 / 25 / 40 | −26,63 / −39,34 / −98,10 | −26,80 / −62,30 / −140,54 | −117,40 / −183,94 / −303,43 |
| funding ×0,5 / ×2,0 | −34,34 / −49,33 | −63,07 / −60,75 | −177,15 / −197,52 |
| transfert inter-venue | sans objet, déclaré au gel | sans objet | sans objet |

Les découpages de sous-période ont une **puissance faible par
construction** et ne prouvent rien dans un sens ni dans l'autre.

### 1.4 Fenêtres réellement lues — accès mesurés, pas fenêtres demandées

C'est le point que la revue E2 a corrigé : `windows_read` prouvait la
**requête**, pas la donnée consultée. Les résolveurs recevaient les séries
complètes. Désormais **les séries sont tronquées à `t < window[1]` avant
d'atteindre les résolveurs** (manifeste §8.2) — borne structurelle — et
chaque rapport publie le min et le max des timestamps **effectivement
atteints** :

| Contrôle | Allowlist | Accès réel min → max | Dans Holdout-2 |
|---|---|---|---|
| **H1** | Research-1 | `1716177600` → **2025-08-30 20:00** | 0 |
| **H2** | Research-1 | `1716177600` → **2025-08-27 20:00** | 0 |
| **H-R1** | Research-2 | `1756684800` → **2026-05-31 20:00** | 0 |

`access_within_allowed_window: true` et `holdout2_never_touched: true` sont
maintenant **dérivés des accès**, plus de la déclaration qu'ils prétendaient
prouver.

### 1.5 Incident Holdout-2 — contact réel, non-influence établie

**Les runs 1 ont touché Holdout-2.** Mesure : 7 sorties H-R1 résolues sur la
barre `1780272000` — le premier instant de Holdout-2 — et 9 sorties H1
au-delà de la borne de Research-1. `holdout2_never_read: true` était donc
**faux**.

**Preuve de non-influence** (protocole demandé par Vincent, exécutée sur une
copie isolée au commit `3456f53`) : 113 572 barres de Holdout-2 (4h **et**
1d) remplacées par des valeurs aberrantes — ×1000, signe inversé, ×0,001.
Le `measurement_sha256` du rapport H-R1 reste **identique dans les trois
cas**. Un **témoin positif** valide la méthode : les mêmes barres mutées
*à l'intérieur* de Research-2 changent bien l'empreinte.

**Mécanisme exact.** `resolve_hold` lit `exit_px = cs[exit_bar]["o"]`, donc
la barre **est** lue ; mais ce prix n'affecte que la marque du **jour de
sortie**, et `stats.daily_series` agrège sous `start <= day < end`. Le jour
de sortie (2026-06-01) **est** la borne `end` : la marque est écartée avant
tout calcul. Aucune grandeur issue de cette barre n'atteint un `Arm`.

**Aucune valeur brute exposée** : balayage des 333 champs distincts des sept
artefacts — uniquement des agrégats (`r_an`, `calmar_robuste`, deltas,
`per_coin_r_an`). Aucune donnée par trade, aucun OHLC. `1780272000`
n'apparaît que comme borne de fenêtre.

**Statut : NON-INFLUENT. Le sort du sceau est un arbitrage de Vincent et
n'est PAS préjugé ici** ; `DATA-EPOCHS.md` n'a pas été modifié.

### 1.6 Runs invalidés, tous conservés

| Artefact | Cause |
|---|---|
| `STRESS-REPORT-HR1-INVALID-1.json` | lag placebo appliqué à **toutes** les armes : candidate et placebo identiques (`Δ=+0,000`), K-S2c tuait un artefact de code |
| `STRESS-REPORT-H1-INVALID-1.json` · `H2-INVALID-1` · `HR1-INVALID-2` | accès hors fenêtre (§1.5) **et** placebo non circulaire, non conforme au manifeste §4 |

Chacun garde son `measurement_sha256` d'origine : annoter n'est pas
re-mesurer. La publication **refuse d'écraser** un rapport dont la mesure
diffère ; une reprise passe par `invalidate()`, qui ne réutilise jamais un
indice occupé.

### 1.7 Ce que les corrections ont changé aux chiffres

- **Placebo circulaire** (au lieu d'un lag simple) : sur H-R1 `Δ` passe de
  `+0,082` à `+0,057` — toujours au-dessus de la marge, K-S2c ne se
  déclenche pas. Sur **H2**, `Δ = +0,005` fait **basculer K-S2c en KILL**.
- **Troncature de bord** : `R_an` de base H-R1 passe de `−176,93` à
  `−183,94`, H1 de `−39,23` à `−39,34`. La parité au centième avec
  `E2-C2-readout.json` est donc **perdue par construction** — l'artefact
  historique faisait lui-même le contact de bord que la correction
  interdit. **Le verdict historique Exp2 n'est ni touché ni rediscuté.**

### 1.8 Parité avec les artefacts historiques

- **H1 / H2 : populations exactes** (621 et 655 entrées, C0 462),
  identiques tuple pour tuple à `run._entries`.
- **H1 / H2 : métriques non identiques** à `C2-research-readout.json`, cause
  établie : ce readout (commit `21af5a0`, 31/08 12:56) est **antérieur** à
  `781f82b archive: funding backfill complete` (31/08 16:09). Exp1 C2 a été
  calculé avec **zéro funding**. Rejouer le chemin historique avec une
  archive de funding vide reproduit le readout **au centième** ; avec
  l'archive d'aujourd'hui le même code donne d'autres chiffres.
  L'adaptateur est en parité exacte avec le **code** ; c'est le **substrat**
  qui a bougé. **Fait remonté à Vincent, hors périmètre E2.**

---

## 2 · INTERPRÉTATION — et ses limites, qui sont sévères

### 2.1 Ce que ces trois runs NE disent PAS

**Ils ne valident pas la batterie.** Les trois hypothèses étaient déjà
mortes par leurs propres readouts gelés, et les placebos comme les témoins
ont été choisis en 2026-09 en connaissance de ces verdicts. Trois morts
qui remeurent ne prouvent rien — `MACHINE-V2.md` §7.4 interdit
explicitement d'en faire une cible de calibration, et aucun seuil n'a été
touché.

**Ils ne réhabilitent rien non plus.** Aucun `PASS` n'est apparu ; s'il en
était apparu un, il n'aurait pas été un échec de la batterie : S2 est
KILL-ONLY, et sur fenêtre brûlée ne pas tuer est une absence d'objection.

### 2.2 L'observation structurelle la plus importante, et elle est gênante

**Les trois contrôles ont un `R_an` de base déjà négatif** (−39,34 ;
−62,30 ; −183,94). Dans ce régime :

- **K-S2a est trivialement déclenché** : doubler les coûts d'un candidat
  déjà perdant le laisse perdant. La condition `R_an ≤ 0` était déjà vraie
  avant la perturbation.
- **K-S2e est trivialement déclenché** : tous les voisinages ±20 % sont
  « morts » (4/4 partout) parce que le candidat est négatif partout, pas
  parce qu'il serait un pic plutôt qu'un plateau. La lecture « pic vs
  plateau » ne s'applique pas ici.
- **K-S2d ne peut PAS se déclencher** : il exige un *changement de signe*
  de `R_an` en retirant le meilleur coin. Partant d'un `R_an` négatif que
  le jackknife rend plus négatif, aucun changement de signe n'est
  atteignable. Il n'a rien mesuré sur aucun des trois — 0 déclenchement
  sur 3.

**Conséquence honnête : ces trois runs exercent la plomberie de la
batterie, pas son pouvoir de discrimination.** Deux des cinq kills se
déclenchent pour une raison qui n'a rien à voir avec ce qu'ils sont censés
détecter, et un troisième est structurellement inerte. Seuls **K-S2b** et
**K-S2c** ont fait un travail informatif ici, et K-S2c a distingué les
trois cas (objection sur H2 seulement).

### 2.3 Une remarque sur la place de S2 dans le pipeline

Aucun des trois contrôles n'aurait atteint S2 dans la machine réelle :
**S1 exige de battre les DEUX témoins** en `Calmar_robuste` avec marge
> 0,05, et les trois échouent contre T-BH (c'est d'ailleurs T-BH qui porte
le kill K-S2b dans les trois cas). S2 a donc été passée sur une population
que S1 aurait filtrée en amont. Cela ne dit rien de plus sur la batterie —
c'est une propriété du jeu de contrôles disponible, pas un résultat.

### 2.4 Un fait à remonter, hors périmètre E2

`C2-research-readout.json` est un artefact committé dont les chiffres ne
sont plus reproductibles par son propre code, parce que l'archive de
funding a été complétée après lui. **Le sens du verdict Exp1 n'est pas
affecté** — H1 et H2 étaient tués, ils le sont davantage avec le funding.
Mais l'écart mérite une décision de Vincent : republier le readout avec une
note d'époque, ou le laisser tel quel avec un pointeur. **Rien n'a été
modifié dans `docs/v5/` sous ce mandat.**

---

## 3 · Statut

Aucune transition de registre, aucun gel, aucun candidat, aucune ligne de
pré-enregistrement, throttle §5 inchangé (toujours 4/2 dépassé), Holdout-2
scellé, M1-C1 et ses journaux intacts. Capital engagé : 0 $.
