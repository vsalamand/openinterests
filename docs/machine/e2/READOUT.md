# E2 — readout consolidé des trois contrôles diagnostiques

Mandat E2. Plan : [`../E2-DIAGNOSTIC-MANIFEST.md`](../E2-DIAGNOSTIC-MANIFEST.md),
scellé avant le premier run ; corrections §8 committées avant chaque re-run.

**Ce readout est une PROJECTION des rapports, jamais une seconde mesure.**
Tout chiffre ci-dessous se relit dans `STRESS-REPORT-*.json` ; un test le
vérifie. Les faits et leur interprétation sont séparés, et l'interprétation
ne conclut rien sur la qualité de la batterie.

---

## 1 · FAITS — projetés des rapports publiés

### 1.1 Verdicts bruts

| Contrôle | Fenêtre | Verdict | Kills | `measurement_sha256` |
|---|---|---|---|---|
| **H1** | Research-1 | `KILL` | K-S2a, K-S2b, K-S2e | `7403228dc05fad67…` |
| **H2** | Research-1 | `KILL` | K-S2a, K-S2b, **K-S2c**, K-S2e | `f52cc08c9c385be1…` |
| **H-R1** | Research-2 | `KILL` | K-S2a, K-S2b, K-S2e | `28fbca639ea93d85…` |

### 1.2 Détail par check

| Check | H1 | H2 | H-R1 |
|---|---|---|---|
| **K-S2a** coûts ×2 | KILL · `R_an=-61,67` | KILL · `R_an=-96,68` | KILL · `R_an=-206,97` |
| **K-S2b** exécution | KILL · T-BH `Δ=-0,313` non battu ; jumeau `+0,281` battu | KILL · T-BH `-0,530` non battu ; jumeau `+0,089` battu | KILL · T-BH `-0,047` non battu |
| **K-S2c** placebo | pas d'objection · `Δ=+0,2139` | **KILL** · `Δ=+0,0045` | pas d'objection · `Δ=+0,0567` |
| **K-S2d** concentration | pas d'objection · LINK `-39,34 → -47,82` | pas d'objection · XRP `-62,30 → -67,08` | pas d'objection · ZEC `-183,94 → -211,90` |
| **K-S2e** fragilité | KILL · `d_in, d_out, expiry, stop_mult` | KILL · `exit_len, expiry, lookback, stop_mult, z` | KILL · `sma_regime` |

### 1.3 Diagnostics non tueurs (n'entrent dans aucun verdict)

`R_an` par grille :

| | H1 | H2 | H-R1 |
|---|---|---|---|
| sous-période 1<sup>re</sup> / 2<sup>e</sup> moitié | −21,4 / −61,7 | −93,3 / −26,7 | −181,8 / −123,7 |
| top-N 15 / 25 / 40 | −26,6 / −39,3 / −98,1 | −26,8 / −62,3 / −140,5 | −117,4 / −183,9 / −303,4 |
| funding ×0,5 / ×2,0 | −34,3 / −49,3 | −63,1 / −60,8 | −177,1 / −197,5 |
| transfert inter-venue | sans objet (archive HL seule) | sans objet | sans objet |

### 1.4 Preuve d'accès — couvrant TOUS les chemins

Le bornage est **structurel** : les séries sont tronquées à `t < borne`
**avant tout traitement** — construction de spans, appartenance à
l'univers, features, résolution — et la postcondition est revérifiée après
coup. La preuve porte donc sur les **données remises à chaque
consommateur**, pas sur les seules bornes d'entrée/sortie des résolveurs.

| Contrôle | borne max | séries vérifiées | endpoint max des résolveurs | Holdout-2 non touché par ce run |
|---|---|---|---|---|
| **H1** | `1756598400` | 932 | `2025-08-30T20:00:00+00:00` | oui |
| **H2** | `1756598400` | 932 | `2025-08-30T20:00:00+00:00` | oui |
| **H-R1** | `1780272000` | 932 | `2026-05-31T20:00:00+00:00` | oui |

Les deux colonnes de droite sont **deux grandeurs distinctes** : la borne
structurelle vaut pour tous les accès ; l'endpoint n'est qu'une observation
sur les résolveurs. Les confondre sous un même nom était le défaut de la
version précédente de ce tableau.

`1780272000` est la première barre de Holdout-2 ; la troncature étant
stricte (`t <` borne), aucune barre de Holdout-2 n'existe dans les séries
utilisées.

### 1.5 Holdout-2 — arbitrage Vincent RENDU

Le contact historique avec la barre `1780272000` (7 lectures par le run E2
non borné, et par `E2-C2-readout.json` lui-même) est classé **contact
technique NON INFLUENT, sans contamination informationnelle**.
**Holdout-2 n'est PAS brûlé** et conserve toute sa valeur probante future ;
son ouverture reste unique, sur décision Vincent, pré-enregistrée avant.

**Règle de rédaction permanente** : ne plus jamais écrire « jamais lu » ou
« jamais touché » globalement à son sujet. Toute affirmation est bornée à
ce qu'elle prouve — d'où `holdout2_not_touched_by_this_run`. Détail :
manifeste §8.1 et §8.1bis, pointeur dans `DATA-EPOCHS.md`.

### 1.6 Parité avec les artefacts historiques

- **Populations exactes** : H1 621, H2 655, C0 462 entrées, identiques
  tuple pour tuple à `run._entries` ; H-R1 268 positions et T-BH 85,
  comme `E2-C2-readout.json`.
- **Métriques H-R1 non identiques au centième**, et c'est un constat :
  `E2-C2-readout.json` a été calculé sur séries **non tronquées** et lisait
  donc la première barre de Holdout-2 ; le run publié est borné, ces 7
  sorties se closent une barre plus tôt, `R_an` passe de `-176,93` à
  `-183,94`. **Le verdict historique Exp2 n'est ni touché ni rediscuté.**
- **Métriques H1/H2 non identiques à `C2-research-readout.json`**, cause
  établie : ce readout (`21af5a0`) précède `781f82b archive: funding
  backfill complete`. `funding.jsonl.gz` **n'existait pas** alors — Exp1
  C2 a été calculé avec **zéro funding**. Rejouer le chemin historique avec
  une archive de funding vide le reproduit **au centième** (`-29,24` /
  `-20,39` pour H1). Épinglé par un test.

### 1.7 Runs invalidés, tous conservés

| Artefact | Cause |
|---|---|
| `STRESS-REPORT-HR1-INVALID-1.json` | lag placebo appliqué à **toutes** les armes, candidate comprise : `Δ` s'effondrait à `0,000` et K-S2c « tuait » un artefact de code |
| `STRESS-REPORT-{H1,H2}-INVALID-1.json`, `HR1-INVALID-2.json` | preuve de fenêtre portant sur la requête et non sur les données lues (H1 sortait 9 fois après la borne, H-R1 lisait 7 fois la barre Holdout-2) ; **et** placebo non conforme au caractère **circulaire** scellé au §4 |
| `STRESS-REPORT-{H1,H2}-INVALID-2.json`, `HR1-INVALID-3.json` | affirmation `holdout2_never_touched` **non établie** : T-BH était encore construit sur les séries complètes, le bornage n'intervenant qu'au résolveur |

Chacun porte son `measurement_sha256` recalculable et l'empreinte annoncée
avant correction. Aucun n'a été écrasé : `publish()` refuse toute
différence d'octets sur un chemin publié.

---

## 2 · INTERPRÉTATION — et ses limites, qui sont sévères

### 2.1 Ce que ces runs NE disent PAS

**Ils ne valident pas la batterie.** Les trois hypothèses étaient déjà
mortes par leurs propres readouts gelés, et placebos comme témoins ont été
choisis en 2026-09 en connaissance de ces verdicts. `MACHINE-V2.md` §7.4
interdit d'en faire une cible de calibration ; aucun seuil n'a été touché.

**Ils ne réhabilitent rien.** Aucun `PASS` n'est apparu ; s'il en était
apparu un, ce n'aurait pas été un échec de la batterie — S2 est KILL-ONLY,
et sur fenêtre brûlée ne pas tuer est une absence d'objection.

### 2.2 L'observation structurelle la plus importante, et elle est gênante

**Les trois contrôles ont un `R_an` de base déjà négatif** (−39,3 ; −62,3 ;
−183,9). Dans ce régime :

- **K-S2a se déclenche trivialement** : doubler les coûts d'un perdant le
  laisse perdant — la condition `R_an ≤ 0` était vraie avant la
  perturbation.
- **K-S2e se déclenche trivialement** : tous les voisinages ±20 % sont
  « morts » parce que le candidat est négatif partout, pas parce qu'il
  serait un pic plutôt qu'un plateau. La lecture « pic vs plateau » ne
  s'applique pas ici.
- **K-S2d ne peut PAS se déclencher** : il exige un changement de signe de
  `R_an`, inatteignable quand le jackknife rend un négatif plus négatif.
  **0 déclenchement sur 3.**

**Ces runs exercent donc la plomberie de la batterie, pas son pouvoir de
discrimination.** Seuls **K-S2b** et **K-S2c** ont fait un travail
informatif, et K-S2c est le seul à avoir séparé les trois cas.

### 2.3 La place de S2 dans le pipeline

Aucun des trois n'aurait atteint S2 dans la machine réelle : **S1 exige de
battre les DEUX témoins** en `Calmar_robuste` avec marge > 0,05, et les
trois échouent contre T-BH — c'est d'ailleurs T-BH qui porte leur kill
K-S2b. S2 a été passée sur une population que S1 aurait filtrée. C'est une
propriété du jeu de contrôles disponible, pas un résultat.

### 2.4 Un fait à remonter, hors périmètre E2

`C2-research-readout.json` est un artefact committé dont les chiffres ne
sont plus reproductibles par son propre code (funding complété après lui).
**Le sens du verdict Exp1 n'est pas affecté** — H1 et H2 étaient tués, ils
le sont davantage. Décision de Vincent : republier avec une note d'époque,
ou laisser tel quel avec un pointeur. **Rien n'a été modifié dans
`docs/v5/`.**

---

## 3 · Statut

Aucune transition de registre, aucun gel, aucun candidat, aucune ligne de
pré-enregistrement, throttle §5 inchangé (4/2 dépassé), Holdout-2 non brûlé
et non ouvert, M1-C1 et ses journaux intacts. Capital engagé : 0 $.
