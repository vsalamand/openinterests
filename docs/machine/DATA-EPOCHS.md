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
| **Holdout-2** | 2026-06-01 → 2026-08-31 | 🔒 **SCELLÉE — NON BRÛLÉE ; contact technique non influent déclaré** (voir ci-dessous) | ouverture UNIQUE possible : décision Vincent + prereg AVANT ouverture. Aucun stage n'y a droit par défaut. Valeur probante intégrale |
| Zone morte M1 | fin d'exploration → T0 (2026-08-31 22:57 +02) | ⛔ AUCUN USAGE | données existantes au gel — ni E ni C (protocole M1 §2) |
| Forward M1-C1 | 2026-09-01 → 2026-09-18, **clos** | ⚫ instance close (décision Vincent 2026-09-18), jamais lue | forward incomplet depuis le 14/09 (incident matériel, registre) ; aucun regard pris, donc aucune fenêtre brûlée par un regard ; aucune reprise sur cette horloge — un réexamen est un nouveau candidat, nouveau T0 |
| Archive forward (data/hl, OI/mark minute, funding) | 2026-08-31 → 2026-09-18 12:15 UTC, **arrêtée** (décision Vincent 2026-09-18) | 🌱 VIERGE pour tout T0 futur | snapshots horaires sur le VPS seulement (absents de la copie froide) ; brûlée candidat par candidat, à mesure des regards |

**Arbitrage Vincent (2026-09, mandat E2) — Holdout-2 n'est PAS brûlé.** Un
contact technique avec sa barre d'ouverture (`1780272000`) a eu lieu : 7
lectures par le diagnostic E2 non borné, et par `docs/v5/E2-C2-readout.json`
lui-même, artefact de bord d'un backtest. Classé **non influent, sans
contamination informationnelle** : la fenêtre garde toute sa valeur
probante et son ouverture unique reste soumise à décision + prereg
préalables. **Ne plus écrire « jamais lu » / « jamais touché »** à son
sujet : borner toute affirmation à ce qu'elle prouve. Récit complet :
[`E2-DIAGNOSTIC-MANIFEST.md`](E2-DIAGNOSTIC-MANIFEST.md) §8.1 et §8.1bis.

**À l'ajout d'un candidat** : une ligne « Forward <candidat> | > T0_<candidat> ».
**À chaque regard** : la fenêtre lue passe explicitement en 🔥 pour la
confirmation, avec pointeur vers le readout.
