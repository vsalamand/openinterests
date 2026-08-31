# Experiment #3 · CANDIDAT M1-C1 « les deux branches de la contrainte » · GELÉ à T0 · amendé C-A1 (documentaire, pré-outcome)

Sorti de l'étage E le 2026-08-31 : 3 essais sur 20, ~1,8 j sur 2, registre
complet dans `docs/v5/M1-TRIALS.jsonl`. **T0 = horodatage du commit de gel.**
Confirmation strictement > T0 (zone morte avant, Holdout-2 scellé).

## Règles exactes (transcription verbatim de l'implémentation évaluée)

Univers : top-25 point-in-time (V5.2 §7) ∩ les 20 symboles Binance déclarés.
Barre de décision : 4h (bougies Binance 1h agrégées en exploration ; parité à
vérifier en shadow sur le flux live). **Une position par coin**, la branche A
évaluée avant la B. Entrée à l'ouverture 4h suivante, taker. Détention fixe
**18 bougies 4h (3 jours)**, aucun stop (resolve_hold), sortie taker.
Sizing 1R = 2,5×ATR(14) au signal (dénominateur seulement).

**Branche A — achat d'épuisement (long)** : sur les 42 dernières bougies 4h,
`OI_now / max(OI) − 1 ≤ −10 %` ET `close / max(high) − 1 ≤ −10 %` ET
`funding_4h ≤ 0` → LONG.

**Branche B — fade d'encombrement (short)** : sur les 180 dernières bougies,
`OI_now ≥ 99,9 % du max(OI)` ET `funding_4h > max(90e pctile trailing 180
bougies, 0)` ET `close / min(low, 42 bougies) − 1 ≥ +10 %` → SHORT.

Features : OI Binance (5 min → dernière valeur du bucket 4h), funding HL
horaire (sommé par 4h), prix/volume Binance. En live : OI via
`fapi openInterestHist` (temps réel, fenêtre 30 j), funding HL API.

## Ce que l'exploration a montré (fenêtre 2024-10-29 → 2026-05-31, pessimiste)

| | R_an | SR | Calmar_robuste | n | r/trade |
|---|---|---|---|---|---|
| **M1-C1 (T03)** | **+20,0** | 0,74 | **0,831** | 394 | +0,081 |
| Jumeau prix-seul | −3,6 | −0,04 | −0,023 | 2 078 | −0,003 |
| T-BH | −2,3 | −0,01 | −0,008 | 791 | −0,005 |
| Jambe A seule (T01) | +14,0 | 0,56 | 0,621 | 320 | +0,069 |
| Jambe B seule (T02) | +5,8 | 0,45 | 0,280 | 83 | +0,112 |

Gate de sortie E (gelé) : battre les DEUX témoins en Calmar_robuste avec
marge > 0,05 → **PASS** (Δ = 0,854 et 0,839). **Le signal vit entièrement
dans le positionnement** : le jumeau prix-seul, avec 5× plus de trades, ne
fait rien.

## Caveats déclarés au gel — pas après

1. **Sous-période 3 (2025-11 → 2026-05) : R_an −1,4, SR −0,05** (vs +27,5 et
   +37,2 avant). Le régime récent est plat pour ce candidat. C'est
   précisément ce que les regards forward jugeront — aucune retouche
   autorisée.
2. Exploration évaluée sous `pessimistic` uniquement (barre la plus dure) ;
   la parité et le slippage réels se mesurent en shadow.
3. Ces chiffres sont de l'EXPLORATION sur fenêtres brûlées : ils ne
   confirment rien (statut gelé du protocole).
4. 3 essais consommés — la pénalité de sélection est minime mais réelle,
   et publiée (registre complet).

## Ce qui attend le candidat (gelé, amendement A1)

Shadow VPS → regards obligatoires à `N ≥ 40k & T ≥ 8k semaines` (4 max,
terminal 52 sem). Réfutation : hi90(SR) < 0. GO micro-live (pari borné
~250 $ de perte max à `C_min`) : SR ≥ 0,5 ET LB90 > −0,5 ET les deux témoins
forward battus (SR, marge 0,10) ET validité verte.


## Amendement C-A1 (2026-08-31, documentaire, pré-outcome — checkpoint adversarial)

1. **Erratum de registre (objection 1, VALID)** : la ligne T03 de M1-TRIALS
   disait « une position par (coin,branche) » ; le code évalué était **une
   position par coin** (m1run.py:110), ce que ce document décrivait déjà.
   Preuves : 0 signal A∧B au même bar (exclusion mutuelle par le funding) ;
   29 chevauchements temporels supprimés (5 B-pendant-A, 24 A-pendant-B) —
   les deux livres diffèrent, celui évalué ET gelé est 1/coin. Erratum
   append-only au registre ; aucun re-run.
2. **Règles du gap T0 → activation shadow (objection 2, VALID), figées avant
   tout regard** : *(a)* la période T0 → activation VÉRIFIÉE du shadow
   (horodatage journalisé de son premier cycle complet) est du **forward non
   évaluable** — aucun signal ni trade de cette période n'est reconstruit ou
   backfillé, jamais ; *(b)* la série évaluée commence à `T_shadow` ;
   *(c)* **`T` des déclencheurs de regards (8k semaines) et l'horizon
   terminal (52 sem) se comptent en calendaire depuis T0** — un retard de
   déploiement CONSOMME la fenêtre du candidat, il ne l'étend pas
   (non-gamable) ; *(d)* `N` = trades enregistrés par le shadow uniquement.
3. **Conformité des sources (point 3, CONFORME)** : l'OI live est la même
   série Binance (`sum_open_interest`) via `fapi openInterestHist` (autre
   chemin d'accès, même grandeur) — aucune substitution Binance→HL n'est
   apparue au gel ; le funding est HL aux deux étages ; HL reste le lieu
   d'exécution et de mesure des outcomes. **Ajout au checklist shadow** : la
   parité archive↔API de l'OI est mesurée sur jours de recouvrement avant le
   premier regard (contrôle de données, hors outcome).
