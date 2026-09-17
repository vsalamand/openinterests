# État du projet — 2026-08-31

> **Photographie historique du 31 août 2026, non tenue à jour** (décision
> Vincent 2026-09-17). L'état courant du projet n'est porté que par
> [`PILOTAGE.md`](PILOTAGE.md). Le contenu ci-dessous est conservé tel quel.

*Dernière mise à jour : après le readout E2-C2 (commit `0088374`).*

Une page, datée. Répond à quatre questions : **où en est-on**, **qu'est-ce qui
tourne**, **qu'est-ce qui attend une décision**, **quelle est la dette**.

> Ce document est une photo. Il se périme. La source décisionnelle reste
> `ROADMAP-V5.2.md` + `PREREGISTRATIONS.jsonl`.

---

## En une ligne

**Experiment #1 et #2 sont morts (K1, puis E2-K1 le même jour) : les deux
écrans d'élimination ont réfuté leur hypothèse sur données propres. La clause
de clôture §5.5 n'a PAS été activée — une direction #3 a été ouverte
(M1, pression de positionnement), faisabilité PASS à coût d'acquisition nul,
protocole gelé et pré-enregistré, étage E ouvert. Capital engagé : 0 $.**

---

## La frise

```mermaid
flowchart LR
    V52["<b>V5.2 gelée</b><br/>2026-08-31<br/>+ 4 arbitrages rendus"] --> E1

    subgraph E1["Experiment #1"]
        direction LR
        E1A["A/B<br/>archive + moteur"] --> E1C1["C1<br/>recensement"] --> E1C2["C2<br/>regard 1"] --> E1K["❌ <b>KILL K1</b>"]
    end

    E1 --> E2

    subgraph E2["Experiment #2 — clos"]
        direction LR
        E20["✅ E2-0<br/>outillage"] --> E2C1["✅ E2-C1<br/>recensement"] --> E2C2["✅ E2-C2<br/>regard 1/2"] --> E2K["❌ <b>E2-K1</b><br/>H-R1 réfutée"]
    end

    E2 --> LIVE["D / E / F / G / H<br/><i>ne tournent pas.</i><br/>Elles valident un écran positif"]
    E2 --> E3["<b>Experiment #3 · M1</b><br/>pression de positionnement<br/>faisabilité PASS · 0 $<br/>protocole GELÉ · étage E ouvert"]

    style V52 fill:#1e3a5f,stroke:#3b82f6,color:#dbeafe
    style E1K fill:#7f1d1d,stroke:#dc2626,color:#fee2e2
    style E2K fill:#7f1d1d,stroke:#dc2626,color:#fee2e2
    style LIVE fill:#374151,stroke:#6b7280,color:#e5e7eb
    style E3 fill:#1e3a5f,stroke:#3b82f6,color:#dbeafe
```

---

## Experiment #1 — clos, KILL K1

Verdict complet : [`v5/EXPERIMENT-1-VERDICT.md`](v5/EXPERIMENT-1-VERDICT.md)

| | modèle qui décide | statut |
|---|---|---|
| **H1 tendance** | `R_an` **−29,2** · SR −0,34 · hi90 +0,59 | Éliminée (non réfutée) |
| **H2 reversal** | `R_an` **−63,8** · SR −1,26 · hi90 **−0,19 < +0,3** | **Réfutée** |
| **C0 témoin** (bêta de régime) | `R_an` **+100,2** · SR **+1,13** | — (témoin) |

**Ce que ça a acheté, pour 4 346 $ de rien du tout :**

1. **Ce n'est pas la friction.** H1 perd aussi sous le modèle *optimiste* (zéro slippage) — aucun raffinement d'exécution ne l'aurait sauvée.
2. **H2 est réfutée au sens fort**, sous les deux modèles de stop.
3. **Le témoin bête a écrasé les deux hypothèses.** Toute la valeur de 2024-2025 était le bêta de régime — exactement ce que C0 existait pour révéler. Sans lui, un H1 « positif » aurait été du bêta déguisé, et on l'aurait appelé un edge.

**À ne pas surinterpréter :** un K1 ne prouve pas l'absence d'edge — une bonne
hypothèse échoue C2 ~25-30 % du temps. Mais ici les estimations ponctuelles
sont négatives sous **les trois** modèles de fill : ce n'est pas un problème de
puissance.

**Anomalie déclarée :** 4 regards journalisés pour un budget de 3. Sans
conséquence (la correction `α/(k×m)` ne borne que les *acceptations*, il n'y en
a aucune), mais la leçon d'outillage est corrigée dans E2-0.

---

## Experiment #2 — clos, E2-K1

Protocole : [`EXPERIMENT-2-PROPOSAL.md`](EXPERIMENT-2-PROPOSAL.md) 🔒 · gelé au commit `8b8cffa` ·
lecture : [`v5/E2-C2-readout.json`](v5/E2-C2-readout.json) · verdict au commit `0088374`

**La question posée :** le filtre de régime C0, discipliné (`H-R1`), bat-il **en
Calmar** le simple buy-and-hold du même panier (`T-BH`), net de friction et de
funding complet ?

**La réponse : l'écran d'élimination E2-C2 échoue. `H-R1` est réfutée** —
fenêtre Research-2 (2025-09 → 2026-05, 0,74 an, données propres), modèle
`pessimistic` qui décide :

| | `R_an` | SR | borne haute 90 % du SR | statut N1 |
|---|---|---|---|---|
| **H-R1** (le filtre) | **−176,9** | −1,29 | **−0,30 < +0,3** | **RÉFUTÉE** |
| **T-BH** (le témoin) | **−407,7** | −1,37 | −0,25 | — (témoin) |

L'écran exigeait `R_an > 0` **et** `SR > 0,3`. Les deux bras sont largement
négatifs, sous **les trois** modèles de fill (`optimistic` : −160,7 / −403,8).
Ce n'est pas un problème de friction, et ce n'est pas un problème de puissance :
la réfutation est au sens fort.

> **Conséquence pré-écrite, sans rattrapage ni variante :** `E2-K1` → **STOP**.
> E2-D et E2-E ne tournent pas — elles servent à valider un écran positif.
> Le regard 2/2 n'est pas consommé.

**Ce qu'il faut quand même lire dans ces chiffres, sans en faire un edge.**
Le filtre a fait *exactement* ce qu'un filtre de tendance est documenté pour
faire — il a réduit la douleur d'un facteur ~2,5 et la perte par position d'un
facteur ~7 :

| | H-R1 | T-BH |
|---|---|---|
| maxDD (quantile 95 %, 365 j) | 403,0 | 1 013,0 |
| R moyen par position | −0,50 | −3,60 |
| Pire journée | −42,9 | −121,6 |
| Positions | 268 | 85 |

**Mais réduire une perte n'est pas produire un rendement**, et l'écran porte sur
l'existence propre de `H-R1`, pas sur sa supériorité relative. Le protocole
avait annoncé la fenêtre comme « plutôt défavorable à un long-only, donc un test
*dur*, pas complaisant » — elle l'a été. La lecture honnête est : **sur les
données propres disponibles, le panier lui-même perdait, et un filtre ne crée
pas de rendement là où le sous-jacent n'en a pas.**

**Anomalie à ne pas oublier :** le protocole imposait un **STOP après la lecture
de E2-C2 pour un checkpoint de revue adversariale externe** (`FREEZE.json`).
Ce point d'arrêt est atteint.

---

## Ce qui tourne

| Quoi | Où | État |
|---|---|---|
| Archive Hyperliquid (`archive_hl.py`) | **cron VPS** `10 6 * * *` + snapshot horaire | ✅ **déployé et vérifié** le 2026-09-01 |
| Collecteurs HL (`hlflow_ws`, `hlpos_cron`) | cron VPS `*/5` + `hlflow.service` | ✅ actifs — fichiers écrits à 3 min du contrôle |
| Shadow Experiment #3 (`shadow_m1c1.py`) | cron VPS, 6×/jour | ✅ actif |
| Pipeline v4 (briefs, cartes, panel) | crons VPS | 🔴 **encore actif** — mais le périmètre réel est **3 crons sur 9**, pas tout le VPS ([`VPS-INVENTAIRE.md`](VPS-INVENTAIRE.md)) |
| Surveillance (`watchdog`, `health_check`, smoke) | VPS | ✅ actif, explicitement **gardé** par V5.2 |
| GitHub Actions | — | ⛔ quota épuisé depuis le 25/08, retour attendu **2026-09-01**. Schedules legacy retirés le 31/08 ; workflows encore déclenchables à la main |

---

## Ce qui attend une décision de Vincent

| # | Décision | Pourquoi ça bloque |
|---|---|---|
| **1** | **Décommissionnement des crons VPS legacy** | Le VPS exécute encore le pipeline v4 en shadow, tous les jours, pour un produit mort. Tant que ces crons tournent, ni le code ni les docs legacy ne peuvent être supprimés (`git reset --hard origin/main` à chaque run). **Bloqué sur un inventaire : le repo ne déclare qu'un cron (`run-daily.sh`, 06:33 UTC) alors que 6 autres runners existent.** **Inventaire FAIT le 2026-09-01** ([`VPS-INVENTAIRE.md`](VPS-INVENTAIRE.md)) : 9 crons, dont seulement 3 relèvent du produit v4. **L'inventaire est un constat, pas un plan d'arrêt** : le classement d'un cron en « à décommissionner » passe par le registre des briques |
| **2** | **Sort du *produit* legacy — pas de ses briques** | `src/` (hors `research/exp1/`), `analysis/`, une partie de `deploy/`. Suit la décision 1. **Périmètre restreint depuis `daa5f58`** : la décision porte sur le produit éditorial décommissionné, jamais sur les briques du registre — connecteurs Binance/Deribit, CVD, volume profile, métriques options, assemblage, et surtout les collecteurs `deploy/hlflow_*` (**collecte irremplaçable, arrêt = escalade Vincent**) et `deploy/hlpos_cron.py` |
| **3** | **Le checkpoint de revue adversariale sur E2-C2** | Imposé par `FREEZE.json` : STOP après la lecture de E2-C2. Le point d'arrêt est atteint, la revue n'est pas faite |
| **4** | ~~Formaliser le verdict d'Experiment #2~~ **FAIT** (`fa997b8`) | [`v5/EXPERIMENT-2-VERDICT.md`](v5/EXPERIMENT-2-VERDICT.md) — validé par la revue adversariale (checkpoint E2-C2 : VALID), chaîne d'audit freeze `5208079` / readout `0088374` distinguée, **Holdout-2 scellé et jamais lu** (fenêtre propre préservée pour toute expérience future) |
| **5** | ~~Geler et pré-enregistrer le protocole M1~~ **FAIT** (`4c69157`, gel `3f2b510`) | [`EXPERIMENT-3-M1-PROTOCOL.md`](EXPERIMENT-3-M1-PROTOCOL.md) est gelé, hashé dans `v5/FREEZE.json` et pré-enregistré. **L'étage E (exploration tracée) peut commencer.** Architecture en deux étages — exploration sur fenêtres brûlées, puis confirmation gelée en forward uniquement : la leçon des deux kills |
| **6** | *(refermée)* La clause de clôture §5.5 | Deux kills la mettaient sur la table. Elle n'a pas été activée : la faisabilité M1 est passée (4 seuils tenus, **0 $ d'acquisition**, ~0,5 j d'effort) et une direction #3 est ouverte sur GO conditionnel. À rouvrir si M1 échoue à son tour |

---

## La dette technique, par gravité

✅ **Résolu — vérifié le 2026-09-01** : la dette 🔴 « cron d'archivage non déployé » **était fausse**. L'inventaire du VPS montre `archive_hl.py candles`/`funding` à `10 6 * * *` et `snapshot` à `15 * * * *`. Aucune bougie ne meurt. Voir [`VPS-INVENTAIRE.md`](VPS-INVENTAIRE.md).

✅ **Résolu le 2026-08-31** — le funding était incomplet (208 coins sur 233), ce
qui bloquait `E2-0(c)`. Backfill terminé et committé (`781f82b`) : **233/233
coins, 4,56 M de lignes horaires**. E2-C2 a tourné sur funding complet.

| Gravité | Dette | Conséquence si on ne fait rien |
|---|---|---|
| 🟡 **Coût** | Crons v4 en shadow sur le VPS | Dépense quotidienne, surface d'incident, et blocage de tout nettoyage |
| ⚪ **Confort** | Python 3.9 sur ce Mac → 95 échecs legacy pré-existants | Bruit dans la suite de tests. **Ne pas « corriger » ici** : la suite est écrite pour le Python du VPS. Les tests exp1 passent en 3.9 |

---

## Les invariants qu'on ne négocie pas

- Le protocole gelé **ne se modifie jamais pour faire passer un critère**. Toute révision est une nouvelle version hashée qui **invalide les résultats antérieurs**.
- **L'abandon d'un produit ou d'une stratégie ne rend jamais ses composants supprimables.** `REGLE-CONSERVATION-BRIQUES` — [`BRIQUES.md`](BRIQUES.md) fait foi, `tests/test_briques_registry.py` la fait respecter. Inactif ≠ supprimable.
- Un mauvais résultat économique **est un résultat**.
- `UNKNOWN` n'est jamais `FLAT`.
- La clé d'exécution n'est jamais la clé maître.
- Zéro LLM dans le chemin de décision ou d'exécution.
