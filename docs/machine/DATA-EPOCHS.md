# Data epochs — la carte brûlé / scellé / forward

*Artefact de vérité de Machine V2 (`docs/MACHINE-V2.md` §1.2, §4.2). Mise à
jour obligatoire à chaque T0 de candidat et à chaque regard. Règle machine :
une fenêtre regardée avec outcomes par quiconque est brûlée pour tout le
monde — l'historique explore et casse (S1/S2), seul le post-T0 promeut.*

| Époque | Bornes | Statut | Brûlée par |
|---|---|---|---|
| Research-1 | 2024-05-20 → 2025-08-31 | 🔥 BRÛLÉE | Exp1 (exploration + readout C2) |
| Research-2 | 2025-09-01 → 2026-05-31 | 🔥 BRÛLÉE | Exp2 (readout E2-C2) |
| Exploration M1 (Binance OI/klines + funding HL) | 2024-10-29 → 2026-05-31 | 🔥 BRÛLÉE | Exp3 étage E (3 essais tracés, `docs/v5/M1-TRIALS.jsonl`) ; **la SEULE fenêtre du crash-test S2 de M1-C1-V2** (§5bis.7) — y survivre n'est jamais un argument de promotion (§S2.1) |
| **Holdout-2** | 2026-06-01 → 2026-08-31 | 🔒 **SCELLÉE — NON BRÛLÉE ; contact technique non influent déclaré** (voir ci-dessous) | ouverture UNIQUE possible : décision Vincent + prereg AVANT ouverture. Aucun stage n'y a droit par défaut. Valeur probante intégrale |
| Zone morte M1 | fin d'exploration → T0 (2026-08-31 22:57 +02) | ⛔ AUCUN USAGE | données existantes au gel — ni E ni C (protocole M1 §2) |
| Forward M1-C1 | strictement > T0 (2026-08-31 22:57 +02) | 🟢 confirmation M1-C1 uniquement | scellé entre regards ; chaque regard publié brûle la fenêtre lue — réutilisable ensuite par les successeurs comme historique brûlé (S1/S2), jamais pour confirmer |
| **Zone interdite M1-C1-V2** | T0 legacy (2026-08-31 22:57 +02) → T0 migré (2026-09-02 06:58:47 Z) | ⛔ **INTERDITE au candidat migré** (§5bis.7) | c'est le forward SCELLÉ du legacy : y lire un outcome serait un regard volé. Structurel, pas déclaré — `m1_adapter` n'admet que la fenêtre d'exploration legacy et tronque les séries à sa borne |
| ~~Forward M1-C1-V2~~ | strictement > 2026-09-02 06:58:47 Z | ⚫ **SANS OBJET — candidat INVALIDÉ et stoppé le 2026-09-02** (crash-test tourné sur un funding absent converti en zéro). Aucune confirmation ne s'y fera | archive forward HL. Les lectures legacy et migré sont des **preuves corrélées** (§6.7), jamais deux preuves indépendantes |
| Archive forward (data/hl, OI/mark minute, funding) | croît quotidiennement | 🌱 VIERGE pour tout T0 futur | brûlée candidat par candidat, à mesure des regards |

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
