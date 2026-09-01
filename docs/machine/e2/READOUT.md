# E2 — readout consolidé des trois contrôles diagnostiques

Mandat E2. Plan : [`../E2-DIAGNOSTIC-MANIFEST.md`](../E2-DIAGNOSTIC-MANIFEST.md),
committé avant le premier run. Base `main` = `1ba9e4c`.

**Les faits observés et leur interprétation sont séparés, et l'interprétation
ne conclut rien sur la qualité de la batterie.**

---

## 1 · FAITS — ce que les runs ont produit

### 1.1 Verdicts bruts

| Contrôle | Fenêtre lue | Verdict | Kills déclenchés | `report_sha256` |
|---|---|---|---|---|
| **H1** | Research-1 | `KILL` | K-S2a, K-S2b, K-S2e | `50ede67c26d683e0…` |
| **H2** | Research-1 | `KILL` | K-S2a, K-S2b, **K-S2c**, K-S2e | `6197aa0e87a04127…` |
| **H-R1** | Research-2 | `KILL` | K-S2a, K-S2b, K-S2e | `e223b74eaadf8e2a…` |

### 1.2 Détail par check

| Check | H1 | H2 | H-R1 |
|---|---|---|---|
| **K-S2a** friction (coûts ×2) | KILL · `R_an=-61,46` | KILL · `R_an=-96,68` | KILL · `R_an=-199,47` |
| **K-S2b** exécution | KILL · T-BH non battu (`Δ=-0,317`) ; jumeau battu (`+0,281`) | KILL · T-BH non battu (`-0,536`) ; jumeau battu (`+0,089`) | KILL · T-BH non battu (`-0,042`) |
| **K-S2c** placebo | **pas d'objection** · `Δ=+0,197` | KILL · `Δ=-0,025` | **pas d'objection** · `Δ=+0,082` |
| **K-S2d** concentration | **pas d'objection** · LINK : `-39,23 → -47,72` | **pas d'objection** · XRP : `-62,30 → -67,08` | **pas d'objection** · ZEC : `-176,93 → -207,27` |
| **K-S2e** fragilité | KILL · 4 params fragiles, voisinages 4/4 morts | KILL · 5 params fragiles | KILL · `sma_regime` 4/4 mort |

### 1.3 Diagnostics non tueurs (n'entrent dans aucun verdict)

`R_an` par grille :

| | H1 | H2 | H-R1 |
|---|---|---|---|
| sous-période 1<sup>re</sup> moitié | −21,2 | −92,7 | −179,1 |
| sous-période 2<sup>e</sup> moitié | −61,5 | −26,7 | −109,8 |
| top-N 15 / 25 / 40 | −26,6 / −39,2 / −97,9 | −26,8 / −62,3 / −140,4 | −112,3 / −176,9 / −295,3 |
| funding ×0,5 / ×2,0 | −34,2 / −49,2 | −63,1 / −60,8 | −170,1 / −190,5 |
| transfert inter-venue | sans objet (archive HL seule) | sans objet | sans objet |

### 1.4 Fenêtres réellement lues — preuve, pas déclaration

Émises par l'adaptateur (`windows_read`), pas recopiées du manifeste :

- **H1, H2** : `[1716163200, 1756598400]` (Research-1) + ses deux moitiés
  `[1716163200, 1736380800]` et `[1736380800, 1756598400]`.
- **H-R1** : `[1756684800, 1780272000]` (Research-2) + ses deux moitiés.
- **`holdout2_never_read: true`** dans les trois rapports. Aucune fenêtre
  lue ne touche `[1780272000, 1788220800]`, et chaque fenêtre lue est un
  sous-intervalle de l'allowlist du contrôle — vérifié par test.

### 1.5 Parité avec les artefacts historiques

- **H-R1 / T-BH : parité EXACTE** avec `E2-C2-readout.json` (pessimiste) —
  `R_an = -176,93` sur 268 positions, T-BH `-407,70` sur 85.
- **H1 / H2 : populations exactes** (621 et 655 entrées, et C0 462),
  identiques tuple pour tuple à `run._entries`.
- **H1 / H2 : métriques NON identiques** à `C2-research-readout.json`, et
  la cause est établie : ce readout (commit `21af5a0`) est **antérieur** à
  `781f82b archive: funding backfill complete`. À cette date
  `data/hl/funding.jsonl.gz` **n'existait pas** — Exp1 C2 a été calculé
  avec **zéro funding**. Rejouer le chemin historique avec une archive de
  funding vide reproduit le readout **au centième** (`-29,24` / `-20,39`
  pour H1) ; avec l'archive complète d'aujourd'hui le même code donne
  `-39,23` / `-32,08`. L'adaptateur est en parité exacte avec le **code**
  historique ; ce qui a bougé est le **substrat**.

### 1.6 Un run invalidé, conservé

`STRESS-REPORT-HR1-INVALID-1.json` — premier run H-R1, marqué `INVALID`
avec sa cause : la branche H-R1 de l'adaptateur appliquait le lag placebo à
**toutes** les armes, candidate comprise ; les deux arrivaient identiques
(`Δ=+0,000`) et K-S2c « tuait » un artefact de code. Corrigé, test de
non-régression sur les trois contrôles, run refait. Après correction,
K-S2c ne se déclenche plus sur H-R1 (`Δ=+0,082`) : **le défaut changeait
le résultat**.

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

**Les trois contrôles ont un `R_an` de base déjà négatif** (−39,2 ; −62,3 ;
−176,9). Dans ce régime :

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
