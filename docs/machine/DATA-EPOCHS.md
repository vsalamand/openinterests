# Data epochs — la carte brûlé / scellé / forward

*Artefact de vérité de Machine V2 (`docs/MACHINE-V2.md` §1.2, §4.2). Mise à
jour obligatoire à chaque T0 de candidat et à chaque regard. Règle machine :
une fenêtre regardée avec outcomes par quiconque est brûlée pour tout le
monde — l'historique explore et casse (S1/S2), seul le post-T0 promeut.*

| Époque | Bornes | Statut | Brûlée par |
|---|---|---|---|
| Research-1 | 2024-05-20 → 2025-08-31 | 🔥 BRÛLÉE | Exp1 (exploration + readout C2) |
| Research-2 | 2025-09-01 → 2026-05-31 | 🔥 BRÛLÉE | Exp2 (readout E2-C2) |
| Exploration M1 (Binance OI/klines + funding HL) | 2024-10-29 → 2026-05-31 | 🔥 BRÛLÉE | Exp3 étage E (3 essais tracés, `docs/v5/M1-TRIALS.jsonl`) |
| **Holdout-2** | 2026-06-01 → 2026-08-31 | 🔒 **SCELLÉE — jamais lue** | ouverture UNIQUE possible : décision Vincent + prereg AVANT ouverture. Aucun stage n'y a droit par défaut |
| Zone morte M1 | fin d'exploration → T0 (2026-08-31 22:57 +02) | ⛔ AUCUN USAGE | données existantes au gel — ni E ni C (protocole M1 §2) |
| Forward M1-C1 | strictement > T0 | 🟢 confirmation M1-C1 uniquement | scellé entre regards ; chaque regard publié brûle la fenêtre lue — réutilisable ensuite par les successeurs comme historique brûlé (S1/S2), jamais pour confirmer |
| Archive forward (data/hl, OI/mark minute, funding) | croît quotidiennement | 🌱 VIERGE pour tout T0 futur | brûlée candidat par candidat, à mesure des regards |

**À l'ajout d'un candidat** : une ligne « Forward <candidat> | > T0_<candidat> ».
**À chaque regard** : la fenêtre lue passe explicitement en 🔥 pour la
confirmation, avec pointeur vers le readout.
