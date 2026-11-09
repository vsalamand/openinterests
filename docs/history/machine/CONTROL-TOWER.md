# Control Tower — Machine V2

*Vue régénérée depuis `REGISTRY.jsonl` et `MACHINE-FACTS.jsonl` (la vérité
est dans les JSONL, jamais cette page). Spec : `docs/history/MACHINE-V2.md`
§4. État au 2026-09-18.*

## KPI de finalité (§1.0) — la première ligne qu'on lit

| time-to-micro-live | capital risqué / verdict | time-to-scale | R net réel | vitesse d'amélioration |
|---|---|---|---|---|
| — | — | — | — | — |

*Aucun candidat n'a encore traversé le pipeline V2 ; M1-C1 (grandfathered)
alimentera ces colonnes à partir de son GO micro-live éventuel.*

## Candidats

| Programme | Candidat | Stage | Hash | Capital (perte max) | Outcomes | Prochain gate (au plus tôt) | Statut | Action owner |
|---|---|---|---|---|---|---|---|---|
| M1 | M1-C1 | S-SHADOW *(protocole propre, grandfathered)* | `3d029f3e` | 0 $ (0 $) | scellés | aucun — instance close comme voie de promotion (decision Vincent 2026-09-18) ; aucun regard ne sera pris sur ce forward | SHADOW | vincent: arret decide le 2026-09-18 — tout reexamen = nouveau candidat, nouveau T0 |

## Compteurs machine

- **Candidats gelés depuis l'origine : 4** — H1 (Exp1, tué), H2 (Exp1, tué),
  H-R1 (Exp2, tuée), M1-C1 (M1, shadow). Dénominateur de sélection, cité
  dans tout dossier de scale.
- **M (candidats entrés en S4, input du gate S4.10) : 0.**
- **Capital engagé : 0 $ · perte max agrégée : 0 $** / enveloppe 500 $ (§5).
- **Taux de kill par stage (V2)** : aucun candidat V2 n'a encore traversé de
  stage — S1 pré-V2 pour mémoire : Exp1/Exp2 tués en écran, M1 sorti de E en
  3 essais/20.
- **Fenêtres brûlées** → [`DATA-EPOCHS.md`](DATA-EPOCHS.md).
- **⚠ Throttle gels : 4/2 — PLAFOND §5 DÉPASSÉ** sur les 30 derniers jours
  glissants (H1, H2, H-R1, M1-C1). Le frein anti-multiple-testing est
  franchi : aucun nouveau gel ne peut être justifié sans arbitrage Vincent.
  Arbitrage Vincent du 2026-09-01, formel : l'interpretation du throttle §5
  est RETROSPECTIVE et machine-wide — H1, H2, H-R1 et M1-C1 comptent ;
  l'option prospective post-V2 a 0/2 est ecartee. Interdit un nouveau gel
  jusqu'a la sortie effective de la fenetre ; ne bloque ni l'adaptateur E2
  ni le shadow M1-C1.

## Programmes

| Programme | Statut | Budget S1 consommé | Notes |
|---|---|---|---|
| M1 (pression de positionnement) | candidat en shadow | 3 essais / 20 · 1,8 j / 2 | protocole propre gelé, hors state machine V2 |
