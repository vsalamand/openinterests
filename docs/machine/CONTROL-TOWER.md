# Control Tower — Machine V2

*Vue régénérée depuis `REGISTRY.jsonl`, `MACHINE-FACTS.jsonl` et
`PREREGISTRATIONS.jsonl` (la vérité est dans les JSONL, jamais cette page).
Spec : `docs/MACHINE-V2.md` §4. État au 2026-09-02.*

## Métriques primaires (§1.0bis) — la première ligne qu'on lit

| # | Métrique | Valeur | Source · pourquoi |
|---|---|---|---|
| 1 | **R net réel du portefeuille** | `UNKNOWN` | journal de fills réels S4/S5 — n'existe pas encore ; se construit avec le premier S4 (§7.7) |
| 2 | **Time-to-first-real-risk** | `UNKNOWN` | prereg → journal de fills — n'existe pas encore ; se construit avec le premier S4 (§7.7). L'entrée en S4 au registre n'arrêterait pas cette horloge : c'est le fill qui compte |
| 3 | **Time-to-economic-verdict** | `UNKNOWN` | prereg → REGISTRY.jsonl — aucune ligne `program_open` au registre de pré-enregistrement — aucun programme V2 n'a démarré d'horloge |
| 4 | **R improvement velocity** | `UNKNOWN` | readouts machine (journal de fills) — n'existe pas encore ; se construit avec le premier S4 (§7.7) |
| 5 | **Capital maximal perdable par verdict** | `UNKNOWN` | REGISTRY.jsonl — aucun verdict rendu — la métrique se lit PAR VERDICT, et 0 se lirait comme des verdicts déjà rendus à coût nul |

*Les cinq metriques sont celles de MACHINE-V2 R3 §1.0bis, mesurees sur les
sources append-only, jamais declarees. Aucun candidat n'a traverse le
pipeline V2 : elles restent UNKNOWN, jamais 0. M1-C1 est grandfathered et
HORS chemin critique V2 (§1.0bis) — le chemin critique est le premier
candidat V2 jusqu'a son premier fill reel (metrique 2).*

## Candidats

| Programme | Candidat | Stage | Hash | Capital (perte max) | Outcomes | Prochain gate (au plus tôt) | Statut | Action owner |
|---|---|---|---|---|---|---|---|---|
| M1 | M1-C1 | S-SHADOW *(protocole propre, grandfathered)* | `3d029f3e` | 0 $ (0 $) | scellés | regard 1 (protocole propre, grandfathered): N>=40 ET T>=8 sem depuis T0 — refutation hi90(SR)<0 ; GO micro-live SR>=0.5 ET lb90>-0.5 ET temoins battus (SR, marge 0.10) ET validite/parite vertes (2026-10-26) | SHADOW | — |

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
