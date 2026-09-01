# Control Tower — Machine V2

*Vue régénérée depuis `REGISTRY.jsonl` (la vérité est le JSONL, jamais cette
page). Spec : `docs/MACHINE-V2.md` §4. État au 2026-09-01.*

## KPI de finalité (§1.0) — la première ligne qu'on lit

| time-to-micro-live | capital risqué / verdict | time-to-scale | R net réel | vitesse d'amélioration |
|---|---|---|---|---|
| — | — | — | — | — |

*Aucun candidat n'a encore traversé le pipeline V2 ; M1-C1 (grandfathered)
alimentera ces colonnes à partir de son GO micro-live éventuel.*

## Candidats

| Programme | Candidat | Stage | Hash | Capital (perte max) | Outcomes | Prochain gate (au plus tôt) | Statut | Action owner |
|---|---|---|---|---|---|---|---|---|
| M1 | M1-C1 | S-SHADOW *(protocole propre, grandfathered)* | `3d029f3e` | 0 $ (0 $) | scellés | regard 1 : N≥40 & T≥8 sem (2026-10-26) | SHADOW | — |

## Compteurs machine

- **Candidats gelés depuis l'origine : 4** — H1, H2 (Exp1, tués), H-R1
  (Exp2, tuée), M1-C1 (shadow). Dénominateur de sélection, cité dans tout
  dossier de scale.
- **M (candidats entrés en S4, input du gate S4.10) : 0.**
- **Capital engagé : 0 $ · perte max agrégée : 0 $** / enveloppe 500 $ (§5).
- **Taux de kill par stage (V2)** : aucun passage encore — S1 pré-V2 pour
  mémoire : Exp1/Exp2 tués en écran, M1 sorti de E en 3 essais/20.
- **Fenêtres brûlées** → [`DATA-EPOCHS.md`](DATA-EPOCHS.md).
- **Throttle gels** : 0/2 sur le mois glissant.

## Programmes

| Programme | Statut | Budget S1 consommé | Notes |
|---|---|---|---|
| M1 (pression de positionnement) | candidat en shadow | 3 essais / 20 · 1,8 j / 2 | protocole propre gelé, hors state machine V2 |
