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
| 5 | **Capital maximal perdable par verdict** | `0 $ (M1-C1-V2)` | REGISTRY.jsonl — paliers S4/S5 déclarés au registre jusqu'à la date du verdict |

*Les cinq metriques sont celles de MACHINE-V2 R3 §1.0bis, mesurees sur les
sources append-only, jamais declarees. Elles restent UNKNOWN, jamais 0.
AUCUN candidat V2 vivant : M1-C1-V2 est invalide et stoppe ; M1-C1 est
grandfathered, hors chemin critique V2, et son collecteur shadow est en
QUARANTAINE (meme defaut de funding). Prochaine decision Vincent : arreter
le programme Positionnement, ou autoriser un nouveau candidat correctement
pre-enregistre.*

## Candidats

| Programme | Candidat | Stage | Hash | Capital (perte max) | Outcomes | Prochain gate (au plus tôt) | Statut | Action owner |
|---|---|---|---|---|---|---|---|---|
| M1 | M1-C1 | S-SHADOW *(protocole propre, grandfathered)* | `3d029f3e` | 0 $ (0 $) | scellés | regard 1 (protocole propre, grandfathered): N>=40 ET T>=8 sem depuis T0 — refutation hi90(SR)<0 ; GO micro-live SR>=0.5 ET lb90>-0.5 ET temoins battus (SR, marge 0.10) ET validite/parite vertes (2026-10-26) | SHADOW | — |
| M1 | M1-C1-V2 | S-KILLED | `88868595` | 0 $ (0 $) | visibles | aucun — candidat STOPPE, non eligible au micro-live (2026-09-02) | KILLED | vincent: arreter le programme Positionnement, ou autoriser un nouveau candidat pre-enregistre |

## Compteurs machine

- **Candidats gelés depuis l'origine : 5** — H1 (Exp1, tué), H2 (Exp1, tué),
  H-R1 (Exp2, tuée), M1-C1 (M1, shadow), M1-C1-V2 (M1, killed). Dénominateur
  de sélection, cité dans tout dossier de scale.
- **M (candidats entrés en S4, input du gate S4.10) : 0.**
- **Capital engagé : 0 $ · perte max agrégée : 0 $** / enveloppe 500 $ (§5).
- **Taux de kill par stage (V2)** : S-FROZEN 0/1 · S-STRESSED 1/1
  (tués/entrés) — ATTENTION A LA LECTURE : le 1/1 en S-STRESSED n'est PAS un
  verdict de la batterie. M1-C1-V2 a ete INVALIDE (crash-test tourne sur un
  funding absent converti en zero, 18,1 % des barres evaluees) ; la batterie
  n'a rien tranche. Un taux de kill sert a dire si un stage tue trop ou pas
  assez — une invalidation n'y repond pas, et la compter comme un kill
  ferait croire que le stage a juge. S1 pre-V2 pour memoire : Exp1/Exp2 tues
  en ecran, M1 sorti de E en 3 essais/20.
- **Fenêtres brûlées** → [`DATA-EPOCHS.md`](DATA-EPOCHS.md).
- **⚠ Throttle gels : 4/2 — PLAFOND §5 DÉPASSÉ** sur les 30 derniers jours
  glissants (H1, H2, H-R1, M1-C1). Le frein anti-multiple-testing est
  franchi : aucun nouveau gel ne peut être justifié sans arbitrage Vincent.
  Arbitrage Vincent du 2026-09-01 14:07, formel : l'interpretation du
  throttle §5 est RETROSPECTIVE et machine-wide — H1, H2, H-R1 et M1-C1
  comptent ; l'option prospective post-V2 a 0/2 est ecartee. SUCCEDE (meme
  jour, 20:37) : MACHINE-V2 R3 §5bis corrige la CLASSIFICATION — une
  re-instanciation legacy conforme n'est pas un nouveau gel et ne consomme
  pas le quota ; l'interdit porte sur toute NOUVELLE hypothese, qui reste
  bloquee jusqu'a la sortie effective de la fenetre. Ne bloque ni
  l'adaptateur E2, ni le shadow M1-C1, ni la migration M1-C1-V2.
- **Hors throttle — ré-instanciations legacy §5bis : 1** (M1-C1-V2). Une
  règle déjà gelée, ré-instanciée à l'identique, n'ajoute aucune hypothèse :
  elle ne consomme pas le quota mensuel, et compte partout ailleurs
  (dénominateur de sélection, M, budget S1 du programme).

## Programmes

| Programme | Statut | Budget S1 consommé | Notes |
|---|---|---|---|
| M1 (pression de positionnement) | candidat en shadow | 3 essais / 20 · 1,8 j / 2 | protocole propre gele (M1-C1, grandfathered) + re-instanciation §5bis M1-C1-V2 sous V2 ; 2e et DERNIER gel du budget S1 (§S2.10 : un KILL au crash-test tue le PROGRAMME) ; S1 consomme par reference, jamais rejoue |
