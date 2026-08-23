# RULESET — the versioned rules of record

Created 2026-08-09 (versioned iteration replaces frozen rounds —
CLAUDE.md decision of the same day). **Every card is stamped with the
ruleset version that produced it** (`card.ruleset`, hashed). Rules may
change any week; a change REQUIRES a version bump here with a dated
line. The one remaining sin is silent drift: a rule change without a
bump. Constants live in `src/openinterests/cards/ruleset.py`; the tests
in `tests/test_ruleset_v2.py` are this file's guards.

## Reading rules (fixed, all versions)

- **Forward-only**: a version's numbers start at its own first card.
  Retroactive replays over older cards are legitimate analysis but are
  always labeled COUNTERFACTUAL — never mixed into a version's record.
  (Risk seat condition, comex 2026-08-09.)
- **Backtests are a VETO, never a proof** (Vincent, 2026-08-09, after
  the 2.1 research loop): a replay can kill a family (heavy loss,
  leak, arithmetic) but cannot certify a thin edge (±0.4R CI at n=20
  OOS). No launch is justified by a passing gate alone; validation is
  FORWARD — witness arms at scale, pre-registered reads.
- **Verdicts come from cumulative N**; weekly looks steer. A slice
  under SLICE_MIN (8) per side is a hint, labeled as such.
- **Stop rule**: a version whose pooled product cards reach **−15R
  cumulative** stops itself — roll back or version forward, no
  discussion needed. VICTORY-CONDITIONS stands above everything here.
- The cohort key (lexicon, model, timeframe, asset) is unchanged; the
  ruleset version is a slicing axis inside it.

## swing — active version: **swing-2.3**

Base spec = swing-2.2 below, unchanged; the 2.3 delta (the volume
profile becomes a real distribution) is its dated changelog entry.

### swing-2.2 (2026-08-09; arbitrated "BE seul, oui, oui" + scored
### validation loop closed at 4.1/5; launches Monday 2026-08-11)

The validated spec is docs/SWING-V2-RULES-REVIEW.md (§§2-4 + the three
rounds of scoring amendments §§6-8); this section is the operative
pre-registration. All of it is code: constants in
`cards/ruleset.py` (`MANAGEMENT["swing-2.2"]`), fill/exit semantics in
`resolver._walk22`, emission guards in `emit.emit_cards`, witness
routing in `daily_brief`.

**Emission (per card, in order; every non-product routing journals to
the filtered arm with its `arm_reason` on the emit event, resolved
identically, never published):**

1. **ETH witness guard**: ETH swing cards route to the witness arm
   while the 20-period BTC/ETH daily-return correlation exceeds 0.85
   (day-keyed join of the two states' 4h-aggregated daily closes; an
   UNAVAILABLE correlation — no same-day BTC state, under 15 paired
   returns — is witness-side by pre-registration, never a silent
   pass). ETH results are non-decisional until BTC swing-2.2 has 20
   fills; the −15R stop reads per asset.
2. **Regime filter** (unchanged from 2.0/2.1): no breakout card in
   ranging regime.
3. **ATR guard**: stop distance > 1.5 × ATR(14, daily — aggregated
   from the state's 4h series, ≥15 complete days) → witness arm
   (structurally correct but untradeable). ATR unavailable → the guard
   cannot fire (a data gap never silently kills the product); the ATR
   used is stamped in `context.atr14_usd` for audit.
4. **Correlated-exposure cap**: max ONE active (open or filled) plan
   per direction per asset in the product arm; the second routes to
   the witness arm (`second active plan in direction`). Identical
   plans still dedupe first (same-day regen rule, unchanged).

**Fill & exit semantics (resolver, 15m HL candles; same-candle
priority stop > BE > scratch > target):**

1. **Entry**: the FIRST 15m candle CLOSING at/beyond the trigger fills
   the card AT that close (the daily candle close still ARMS the plan
   — the brief's rule is untouched). R is denominated on the ACTUAL
   entry close, not the trigger.
2. **Entry drift cap**: the arming close must sit within
   0.25 × ATR(14) of the trigger (absolute `drift_cap_px` frozen into
   the hashed management at emission) AND short of the target; beyond
   either, the card dies unfilled (`no_fill` + `drift_cap_exceeded`) —
   chasing a runaway close is a different, unpriced trade. No ATR at
   emission → no cap stamped (documented degradation).
3. **Stop**: touch of the invalidation (a stop waiting for a close can
   blow far past; the loss cap outranks wick immunity).
4. **BE move (BE-only, no partial — Vincent's arbitration)**: at the
   CLOSE of the first 15m candle closing at/beyond entry +1R, the stop
   moves to entry +0.1R (break-even NET of the 0.10R friction). The
   moving candle's own dip is not an exit (the stop did not yet exist
   mid-candle — mirror of the fill-candle rule). Once moved: touch of
   entry +0.1R exits (`be_exit`); BE beats target in the same candle.
5. **Time-scratch**: no 15m close ≥ entry +0.5R within 48h of the fill
   → exit at that candle's close (status `scratched`). A close
   printing ≥ +0.5R exactly at the deadline counts as printed (both
   live at the candle close); a close printed AFTER the deadline
   (candle-data gap spanning it) cannot retroactively satisfy "within
   48h" — the owed scratch fires at the first post-gap candle. The BE
   move implies the scratch can never fire after it.
6. **Target**: touch (a resting limit fills on the touch). Expiry 5
   days, unchanged.

**Re-trigger — WITNESS-FIRST (§3 demoted by §7):** a product card
stopped at BREAK-EVEN (never at the invalidation) arms ONE virtual
re-entry: same levels, parent's expiry, journaled in the witness arm
with `retrigger_of` + `plan_id` (the readout reports R per PLAN
alongside R per card). Forbidden when the regime has flipped to
ranging (fresh HL 4h fetch; unknown regime → allowed, witness-arm
anyway). Its first 20 triggers stay virtual; product entry only on an
EV-positive review at that N, with its own kill criterion (R per plan
< R per lone card → dead). A re-trigger's remaining horizon may sit
under the schema's 2-day floor — journaled via the raw-emit path,
never published. Latency note: the re-entry card is born at the run
that PROCESSES the BE exit, so a 15m close printing between the exit
and that run is missed — witness-arm cost, accepted.

**Pre-registered review points (no verdict language below them):**

- **BE kill criterion at N=30 fills**: R the BE rule COST (BE exits
  whose `r_unmanaged` counterfactual reached the target) vs R it SAVED
  (BE exits whose counterfactual hit the stop); cost > saved → BE-only
  dies, the +1R partial is the pre-named fallback.
- **Filter review at N=30 witness cards**: published-vs-filtered
  decides keep/kill for the emission filter.
- **Grid selection pre-committed**: the scratch/BE grids (48/72/96h,
  +0.4/+0.5R, BE +1R/+1.5R) are DESCRIPTIVE; the live threshold
  changes only when a virtual arm beats the live arm by ≥ 0.1R/fill at
  N ≥ 30 with a sign-consistent CI.
- **Second checkpoint at N=60** (N=30 only detects a large effect).
- **Frozen friction**: the 0.10R swing constant applies to ALL virtual
  arms and counterfactuals — a gross-vs-net mismatch between arms is a
  fabricated edge.
- Invalidation touch-vs-close runs as a named virtual arm from day
  one; pyramid stays virtual (v2.3 candidate at best).

Known measurement notes: `mfe_r`/`mae_r` stay RAW unmanaged
excursions; the fill candle contributes nothing (entry at its close);
a re-trigger card reuses its parent's emission-time context snapshot
(its market has moved — the readout knows via `created_at`).

## swing — superseded: swing-2.1 (never emitted a card)

### swing-2.1 (2026-08-09; superseded by 2.2 the same day, before its
### Monday launch)

Vincent, reviewing swing-2.0 before its first card: *"Gestion : la
règle n'est pas bonne. 50% à 0.5R n'est pas efficace… je ne vois pas
la règle [du break-even]."* The MANAGEMENT half of swing-2.0 was
**suspended pre-launch** — no card ever carried it, so no cohort was
touched. swing-2.1 = the emission filter alone; fills v1 semantics
(touch, hold to target-or-stop). The management redesign went through
the scored validation loop the same day and shipped as swing-2.2
BEFORE 2.1's first scheduled card: 2.1 never emitted either.

## swing — superseded: swing-2.0 (never emitted a card)

### swing-2.0 (2026-08-09; first scheduled brief Monday 2026-08-11)

Vincent's arbitration 2026-08-09 ("Ok go" + "2, 3 et 4. Ok pour ta
reco"). Changes vs swing-1.x (hold-to-target-or-stop, no filter):

1. **Emission filter**: a breakout-class card (setup_type `breakout`)
   in `ranging` regime (Kaufman-ER at emission) is NOT published — the
   branch renders "observation only: filtered by rule (breakout in
   ranging regime)" and the card is journaled in the **filtered arm**
   (`data/filtered_cards.jsonl`), resolved identically, never in
   product stats. Published-vs-filtered is the filter's comparison at
   full N. Basis: 5/5 round-1 breakout fills died at the full stop,
   all emitted in ranging.
2. **Trade management**: filled cards take **50% off at +0.5R** and
   move the stop to **break-even** (`card.management`, hashed; the
   resolver applies it). Threshold +0.5R chosen over the replay's best
   +0.7R because 0.7R IS the round-1 MFE median (in-sample); 0.5R is
   the practitioner mark. Resolution semantics (candle-granularity,
   conservative, mirrors SPEC §5.6):
   - the partial fires on the first post-fill candle whose favorable
     extreme reaches entry + 0.5R (never the fill candle: its
     favorable side may pre-date the fill). One exception: when the
     TARGET resolves on a candle, the partial banks in passing —
     partial_px lies on the path to the target — and only then; a
     target closer than +0.5R never banks a partial (no fill at a
     price never traded);
   - the stop moves to BE at the partial candle's CLOSE — that
     candle's own retreat to entry is not an exit (the stop did not
     yet exist mid-candle);
   - afterwards BE beats target in the same candle (unfavorable
     ordering assumed); the original stop is subsumed by BE;
   - realized R = 0.25R banked + 0.5 × remainder R; `mfe_r`/`mae_r`
     stay the RAW unmanaged excursions (the virtual policies feed on
     them); the resolution event carries `managed`, `partial_ts`, and
     `r_unmanaged` (the internal counterfactual) when the unmanaged
     walk resolves in the same candle window, else `unmanaged_open`.
3. **Virtual policy set** (computed at readout from journalled MFE/MAE
   and, where needed, the candle archive — no runtime): unmanaged
   baseline; BE@+1R no partial; 50%@+0.5R; 50%@+0.7R; 50%@+1R;
   33%@+1R; time-scratch (exit if MFE < 0.3R after 2 days swing /
   12h intraday); ATR-chandelier trail (falsification arm). Fill
   variants (15m/5m close confirm) are measured on the same touches;
   5m granularity ages out of the candle API in ~17 days, so those
   readouts run at least fortnightly.

Not changed by swing-2.0: shadow control rules (SHADOW-CARDS.md —
unmanaged by design, its count continues), dedupe, expiry, R:R
minimum, grades, friction constants.

## intraday — forward lab: **intraday-2.8** (all-witness)

Base spec = intraday-2.2 below, unchanged; the 2.3→2.8 deltas
(selection layer rebuild, missing axes, SOL, aperture + seven
instruments, real-world assets, stage-1 families) are dated changelog
entries. The stamp lives in `cards/ruleset.py:LAB_RULESET` — one module
owns every live version, so this header and the code cannot drift
silently again (they did: this header said 2.2 while the scan stamped
2.8, found 2026-08-15).

### intraday-2.2 (2026-08-09; Vincent's "Ok go sur la proposition
### v2.2" — comex-scored 4/4/3, amendments folded)

docs/INTRADAY-2.2-SELECTION.md is the pre-registration of record.
Replaces the 2.1 experiment BEFORE its first card (the scan cron never
ran under 2.1 — no cohort touched) under the day's two doctrine calls:
backtests are a veto, the edge lives in trigger/selection. Detection in
`intraday/detect22.py`; runner `scripts/intraday_scan.py` (same $0
5-minute cron, ruleset stamp `intraday-2.2`).

- **All-witness from birth**: NOTHING publishes. Every card journals to
  the filtered arm (`data/filtered_cards.jsonl`) with its `arm_reason`;
  promotion to publication = the pre-registered read (below) + Vincent's
  explicit go, and the published-card template is already specified in
  the pre-registration (a flag flip, never a last-minute build).
- **Triggers (hold-hours geometry — 8h expiry, stop floors
  0.40%/0.60%, no adds)**: T3 capitulation fade (extreme-delta run
  ≥1.2% in 3 candles beyond the 99th delta percentile, first flow-flip
  close within 60min, target 50% retrace, an unpayable flip spends the
  episode) and, since 2026-08-10, **T4 impulse-pullback continuation**
  (docs/INTRADAY-2.2-T2-T4.md, two comex rounds — T4 4/4/2 — then the
  veto pass: NOT vetoed at −0.082R net n=97, trending slice +0.049R;
  vol-normalized impulse ≥ max(0.8%, move6_p90), passive 38–62%
  retrace, extreme-break resumption, measured-move target). T4's
  selected twin scores against `confluence_momentum` — the exact
  MIRROR of the frozen fade axes (trending prior, un-crowded funding,
  OI rising, entry WITH perp CVD, spot confirming), same SELECT_MIN,
  same 90-day freeze; two selection layers, each measured against its
  own raw arm. **T2 absorption-at-structure was VETOED at its replay
  pass** (2026-08-10, probe 31378021135: −0.213R net n=24, negative
  gross — the range family's second death, ledger #8).
  **T1 sweep-reclaim was VETOED at its replay pass**
  (2026-08-09, `analysis/veto22.py`, probe 31330970737): the
  hold-hours re-frame lands at −0.166R net over n=85 (131 sessions) —
  below the pre-registered −0.15R line and under the null arm's
  −0.081R. The 2.0 short-horizon form (+0.38R at its own gate) is a
  different trade and needs its own pre-registration to ever enter.
  Recorded observation, not a rule: T1's split was trending +0.23R /
  ranging −0.43R — the opposite of the frozen regime axis's
  mean-reversion prior; the axis stays frozen, the readout will speak.
- **Paired arms**: every trigger journals RAW; a SELECTED twin journals
  only at confluence ≥ 4 of the six frozen axes (regime_prior ranging;
  entry ≤0.3% from a prior-day level; funding sign-against AND ≥p70;
  1h OI falling; entry against the 1h perp taker delta; spot/perp
  divergence). Unjudgeable = unfavorable. Axis list frozen 90 days.
  A deterministic hash-seeded NULL arm (one pseudo-random entry per
  asset per day, median geometry) is the zero line.
- **Smart-money archiver** (instrumentation-only): the scan polls the
  profitable HL cohort's addresses (`data/hl_watchlist.json`, refreshed
  by `analysis/hl_traders.py`) every 15 minutes into
  `data/hl_smart.jsonl` (heartbeat + position rows). It may join the
  confluence ONLY by the pre-registered ablation — until then it
  archives, nothing more.
- **Pre-registered reads**: PRIMARY = pooled selected-vs-raw lift at
  N≥40 fills (one hypothesis); per-axis/per-trigger reads SECONDARY.
  Promotion needs per-arm N≥15, mean R > 0 AND lift > 0 with a
  sign-consistent CI, journaled decisions, thresholds frozen a quarter.
  −8R per arm auto-stops it. Search ledger continues: 2.0 (2 families
  dead at gate) + 2.1 (4 families, 2 leaks burned, framework audit,
  candidate demoted pre-launch) is the denominator.

## intraday — superseded: intraday-2.1 (never journaled a card)

### intraday-2.1 (2026-08-09; superseded by 2.2 the same day)

docs/INTRADAY-2.1-LAUNCH.md is the pre-registration of record; this is
the operative summary. A FORWARD EXPERIMENT, not a product claim: cards
ride the agent bot with an unmissable EXPLORATORY flag, never the brief.

- **Candidate**: funding_fade@95 — |funding| beyond its 90-day 95th
  percentile at a 00/08/16 UTC settlement, fade the crowded side on the
  first 5m close with the fade inside ±30min, stop 0.70%, target 1.8R,
  horizon 4h. BTC + ETH (ETH non-decisional until BTC has 20 fills).
  UNMANAGED (the assumption audit removed the BE/scratch overlay;
  both run as virtual arms at readout). Fill = the signal close
  (`management {"entry": "at_signal"}`); resolution on Binance 5m — the
  venue the gate replayed — via the SAME `intraday.replay.walk`.
- **Witness arms**: absorption-unmanaged (range), vwap-causal (trend),
  funding@92, and any candidate signal that missed the 90s staleness
  SLA (the miss is measured, not discarded).
- **Runner**: `scripts/intraday_scan.py`, VPS cron every 5 minutes
  (self-installed by run-daily.sh), window 07:00-21:00 UTC weekdays +
  the 00:00 funding window; $0, no LLM; one card per family per
  direction per day, across both arms.
- **Pre-registered reads**: kill at N=30 fills (sign + descriptive CI,
  no verdict language); freeze if below +0.10R/fill at N=40; −8R family
  stop; live-friction validation after 15 fills (measured slippage vs
  the 0.115% RT model, >30% divergence = freeze + restatement);
  grid-promotion door CLOSED for the first 60 cards (any promotion
  needs Vincent's explicit go). Search ledger: 2.0 (2 families dead at
  gate) + 2.1 iterations 1-4 (4 families, 1 leak burned, 1 framework
  audit) — the denominator of every claim this experiment ever makes.

## intraday — active version (brief product): **intraday-1.0**

The launch ruleset (touch fill, 12h expiry, no filter, no management),
kept while the decorrelated session product is built
(docs/INTRADAY-V2-PLAN.md). The current 13:00 brief keeps running and
journaling under this version until the new product replaces it —
its interim cards belong to no decision count (round-1 closure note).

## Changelog

- 2026-08-23 — **x-setups-1.0 : le flux quotidien des setups X entre en
  bras témoin** (Vincent : *« Les traders sur X publient tous les jours
  des setups. Un setup publié un jour est périmé le lendemain. […] Le
  but de tout ça est surtout de découvrir des setups qui marchent et
  des traders qui performent »* ; round comex daily-x-setups-v1, 4/4,
  verdicts dans docs/consult/2026-08-23-daily-x-setups-answers.md).
  Deux tirs par jour — 06:33 (7 j/7, run-daily) et 13:00 (jours de
  semaine, run-intraday), champ `fenetre_capture` — extraient les
  setups CONCRETS publiés sur X (instrument, sens, entrée,
  invalidation, cible, auteur+URL, type de setup). Chaque setup
  qualifié devient une carte témoin `x-setups-1.0` : entrée TOUCH,
  résolue sur les bougies Binance 5m locales du scan (le pipeline
  l'exclut symétriquement), expiration = horizon déclaré sinon fin de
  journée UTC, plafond 24 h, clôture au dernier prix à l'expiration.
  JAMAIS publiée, JAMAIS poolée — l'objet mesuré est l'ALPHA DE X (le
  R par auteur et par type de setup), pas notre lecture ; `source:
  llm-extracted` en toutes lettres, la clause « never LLM-extracted »
  du produit reste vraie. Gardes anti-hallucination déterministes
  avant journalisation, chaque rejet compté : URL obligatoire,
  instrument résolvable, cohérence du plan, niveau ≤ 5 % du spot
  (majors) / 10 % (alts) — chiffre délégué par Vincent (*« prends le
  chiffre qui a le plus de sens »*) —, niveau pas déjà touché.
  Dissentiment Grok (2/5) enregistré au doc de réponses. Coût
  ~3-4 $/mois. Firewall métrique : aucune décision produit ne
  s'optimise sur ce bras sans pré-enregistrement.

- 2026-08-23 — **intraday-2.8-weekend : la strate d'observation
  week-end** (Vincent : *« Je ne veux plus de solution qui nécessite
  d'attendre. Il faut être en mode startup »* ; round comex
  weekend-intraday-v1, 4/4 voix, verdicts persistés dans
  docs/consult/2026-08-23-weekend-intraday-answers.md). Le garde
  jour-de-semaine sort de l'horloge du scan (`in_window`) : mêmes
  fenêtres horaires, 7 jours sur 7. Le week-end, SEULES les trois
  familles de flux détectent — T6 (delta contre OI en baisse), T7
  (funding au percentile, payé 7j/7), T8 (compression entre clusters
  de liquidation observés) ; les cinq familles de session (T1-T5)
  restent fermées le week-end, leurs références (Asia/London/IB)
  n'existant pas. BRAS BRUT UNIQUEMENT — pas de jumeau « selected » :
  la confluence a été calibrée sur la population de semaine et son
  gamma vient du brief de 06:30, inexistant le week-end. Chaque carte
  week-end (bras null compris) porte le ruleset `intraday-2.8-weekend`
  (`cards.ruleset.weekend_stamp`) : la séparation semaine/week-end est
  mécanique — tous les lecteurs cohortent par ruleset — jamais
  disciplinaire. Contexte : `weekend` (bool) et `hour_bucket` (0-23
  UTC) sur toutes les cartes du scan. AUCUN seuil ne change ; aucune
  carte week-end n'entre dans un dénominateur de semaine ; le cohort
  de semaine `intraday-2.8` continue sans redémarrage.

- 2026-08-12 — **T5 long-gamma liquidity sweep CÂBLÉ en groupe témoin**,
  et **les données du jour remplacent le dernier brief** (Vincent :
  *« une fonctionnalité doit utiliser les données les plus récentes.
  Pas le brief le plus récent. »*).

  **T5** est le seul setup que **trois voix sur quatre** ont proposé
  indépendamment le 2026-08-11, sans voir les réponses des autres : un
  fade sur une zone de liquidation **observée** sur Hyperliquid, en
  régime long-gamma, cible le POC de la veille. Deux choses le
  distinguent d'une idée de plus. Sa référence n'est pas un niveau que
  n'importe qui peut tracer — c'est l'endroit où de gros comptes se font
  réellement liquider, servi par le moteur de la venue elle-même ; deux
  voix ont appelé ça notre seul avantage informationnel réel. Et le
  liquidity sweep est le seul concept ICT dont les quatre voix
  reconnaissent un mécanisme causal plutôt qu'un vocabulaire : les stops
  existent, et on les voit.

  La condition long-gamma n'est PAS un axe : le sélecteur de famille
  l'impose en amont, parce que le gamma décide de quel TYPE de journée
  il s'agit, pas de la qualité d'un setup. Géométrie identique à T2
  (pénétration, reclaim, stop au-delà de l'extrême, cible POC avec la
  borne de valeur opposée en repli) — **seule la référence change**,
  et c'est exactement ce qui en fait un test de la référence.
  `min_rr` reste à **1,2**, la barre de ses sœurs et non le 2,5 qu'une
  voix suggérait : une famille dont la barre diffère ne peut pas être
  comparée aux autres, et une barre plus haute choisie aujourd'hui
  serait une constante choisie de plus.

  **Les données du jour** : le régime gamma et le premium Coinbase sont
  désormais **récupérés en direct** (Deribit, Coinbase), avec cache
  d'une heure et l'état du brief seulement en **repli étiqueté**. Les
  deux versions précédentes lisaient un état mis en cache — au mieux
  vieux de quelques heures, au pire de trois jours — pour une
  fonctionnalité dont le travail est de décrire le régime des dealers
  AUJOURD'HUI. Chaque carte porte `gamma_source` et `gamma_age_days` :
  un consommateur incapable de distinguer une lecture live d'une
  lecture de trois jours est le défaut que ce projet paie en boucle.

- 2026-08-12 — **T2 absorption est CÂBLÉE**, sans changer un seuil.

  Elle était codée et dé-vetoée depuis le 2026-08-09, et elle est restée
  sur l'étagère pour une seule raison : le quota d'environ un câblage
  par quinzaine — que Vincent a supprimé le même jour (*« pour du paper
  trade quel intérêt ? »*). La règle retenait un détecteur prêt hors
  d'un entonnoir affamé ; c'est le coût d'un plafond qui protégeait une
  ressource qui n'était pas rare.

  C'est aussi la famille que la PREMIÈRE moisson X de Vincent a fait
  remonter — *« absorption of aggressive selling while price holds tends
  to precede a squeeze »*, @Fin_CryptoAce. Le mécanisme est le même :
  un delta taker extrême qui pousse dans un niveau, et un prix qui
  refuse de suivre. La source a donc désigné une famille que nous avions
  déjà construite et laissée dormir, ce qui est une information sur la
  source autant que sur la famille.

  Aucun paramètre de T2 n'est touché : ce sont les constantes que le
  veto a validées le 2026-08-09, câblées telles quelles. Groupe témoin,
  comme toutes les 2.2.

- 2026-08-13 — **intraday-2.8 : trois familles venues de l'étape 1**
  (Vincent : *« Ok go pour les 3 nouvelles familles »*). **C'est la
  première fois qu'un mécanisme atteint un détecteur PAR LA DÉCOUVERTE**
  et non par une consultation de panel : les trois sortent de
  `data/idea_pool.jsonl`, captés sur X par `harvest_x.py` le 2026-08-13
  auprès de comptes nommés. Le cycle se referme pour la première fois.

  | famille | mécanisme | source |
  |---|---|---|
  | **T6 `t6_cvd_oi`** | le CVD monte pendant que l'OI baisse → le mouvement est du RACHAT, pas du positionnement neuf, donc sans suite. **Fade.** | @doctororderflow |
  | **T7 `t7_crowded`** | funding élevé + OI qui monte plus vite que le prix → côté surpeuplé, vulnérable au squeeze. **Fade le côté que le funding paie.** | @freebirds0, @nadcrt |
  | **T8 `t8_liq_compression`** | prix coincé entre deux clusters de liquidation opposés + OI élevé → cascade non graduelle dès qu'un côté part. **Expansion**, le miroir de T5 sur la même référence. | @szarketh, @ssang105 |

  **Elles lisent le POSITIONNEMENT, ce qu'aucun détecteur ne faisait.**
  T1–T5 lisent les bougies et la structure ; l'OI et le funding vivaient
  uniquement dans la couche de SÉLECTION. `state` porte désormais
  `oi_series` et `funding_series`, et chaque lecture est **causale par
  construction** : `_series_at` ne prend que les lignes horodatées au
  plus tard à la clôture de la bougie. Un seul helper, parce qu'une
  causalité répétée trois fois est une causalité cassée une fois — c'est
  exactement le lookahead du routeur qui avait fabriqué un +0,50R en 2.1.

  **Conséquence, écrite plutôt que découverte plus tard : ces trois
  familles NE PEUVENT PAS être vetoées par replay.** Le replay
  construit ses états à partir des bougies seules, donc sans OI ni
  funding. C'est le finding R-03 une famille plus loin. Elles partent
  **forward-only, en groupe témoin** — zéro capital, rien de publié — et
  cette pré-inscription le dit au lieu de laisser croire qu'un veto a eu
  lieu.

  **Deux fenêtres opératoires DÉRIVÉES, écrites parce qu'une famille qui
  ne tire jamais ressemble à une famille cassée.** La distance minimum de stop
  (`min_stop_pct = 0,60 %`, géométrie, gelée) domine dès que la
  géométrie est petite :
  - **T6** vise le milieu de sa fenêtre, donc il lui faut une demi-plage
    ≥ `min_rr × min_stop_pct` = **0,72 %** (fenêtre de 12 bougies
    couvrant plus de ~1,44 %) ;
  - **T8** vise une largeur de bande au-delà de l'arête, donc bande ≥
    `min_rr × min_stop_pct + break_min_pct` = **0,95 %**, plafonnée à
    1,20 % — soit une **bande de bandes très étroite [0,95 % ; 1,20 %]**,
    élargie à [0,935 % ; 1,56 %] par l'ouverture. **Attendez-vous à peu
    de setups T8**, et lisez un T8 silencieux comme de l'arithmétique.

  Ma première dérivation de T8 oubliait la distance de cassure : l'entrée
  est AU-DELÀ de l'arête, donc elle mange la récompense et grossit le
  risque en même temps. Corrigée à 0,95 %, et gardée par un test.

  **Le dénominateur partagé passe de 18 à 21 hypothèses** — risque
  familial 66 %. Ce n'est pas une porte, c'est le prix réel : plus on
  cherche, moins un résultat positif isolé vaut.

- 2026-08-13 — **intraday-2.7 : les actifs du monde réel** (Vincent,
  après mesure : *« Ajoute le silver et le nasdaq aussi. Assure-toi que
  nous pourrons distinguer le type d'instruments dans l'analyse et le
  tracking : crypto, stocks, commodities… »*). Cinq instruments HIP-3
  rejoignent le labo : `xyz:SP500`, `xyz:XYZ100` (le nasdaq, sous le nom
  maison de TradeXYZ), `xyz:GOLD`, `xyz:SILVER`, `xyz:BRENTOIL`. Treize
  instruments au total.

  **La mesure qui a décidé.** Les RWA d'Hyperliquid vivent dans les
  marchés HIP-3 déployés par des builders, que `metaAndAssetCtxs` ne
  renvoie pas — ma première script de diagnostic a donc mesuré le mauvais carnet et
  conclu à 0,5 %. Sur le bon : **4,43 Md$ d'OI chez TradeXYZ seul**
  contre 7,31 Md$ sur le carnet natif, soit **~38 % de l'OI total** de
  la vénue. `xyz:SP500` (532 M$) porte **plus d'open interest que SOL**
  (384 M$) ; `xyz:GOLD` (366 M$) autant ; `xyz:BRENTOIL` (198 M$) autant
  que ZEC.

  **Les deux objections que j'avais soulevées sont mortes sur les
  données, pas sur un argument.** Je pensais qu'une action tokenisée
  poserait (i) un problème de session — notre code lit « la veille »
  comme un jour UTC, et un jour UTC contenant une halte de 17 h n'est
  pas une session — et (ii) un problème de gap d'ouverture, qui
  **surestimerait le R dans le sens flatteur**. Mesuré : les cinq
  marchés servent **2017 bougies sur une semaine de 2016, zéro trou**.
  Ils cotent 24/7 en continu. Pas de halte, donc pas de discontinuité ;
  pas d'ouverture, donc pas de gap d'ouverture. Les objections étaient
  justes pour un marché qui ferme ; ceux-là ne ferment pas.

  **L'argument que je n'avais pas vu.** Quatre alts crypto de plus, ce
  sont quatre instruments CORRÉLÉS — un seul pari porté quatre fois,
  précisément ce que le livre de l'étape 5 existe pour chiffrer. L'or,
  le pétrole et le S&P sont décorrélés du BTC : à nombre de setups égal
  ils montent le **N effectif**, pas seulement le N nominal.

  **La classe d'instrument, DÉCLARÉE et jamais déduite du nom**
  (`instruments.py`). Ce fichier existe à cause d'un échec précis du
  même après-midi : un script de diagnostic classait les RWA en cherchant des
  sous-chaînes de noms et rendait FARTCOIN (attrapé par « COIN »), PENGU
  et MOODENG (« NG »), HMSTR (« MSTR »). `MSTR` est une action, `HMSTR`
  un memecoin hamster, et aucune règle sur des chaînes ne les sépare.
  Chaque instrument est donc listé à la main avec sa classe, et un
  instrument ajouté à `ASSETS` sans classe **fait échouer un test**.

  **Une classe est une TRANCHE, jamais une cohorte.** `asset_class` ride
  le contexte de chaque carte, donc `strata.categorical_axes` la
  découvre et tous les readouts la rapportent sans que personne ait à y
  penser. Mais la chaîne du R continue de cohorter sur le **ruleset
  seul** : cohorter par classe diviserait le N par le nombre de classes,
  exactement la contrainte que ce chantier existe pour desserrer.
  **Poolé pour accumuler, tranché pour comprendre.** La règle
  anti-cherry-picking en sort renforcée : une famille qui paie sur les
  commodities et nulle part ailleurs est une tranche d'une lecture
  poolée, jamais une promotion en soi.

  **Ce qui reste vrai et limitant** : Hyperliquid ne sert **aucun split
  taker** sur aucun de ses carnets, donc les familles de flux ne tournent
  pas sur ces cinq-là (seule la géométrie de prix) ; et ~2 semaines
  d'historique 5m interdisent tout veto par replay.

- 2026-08-13 — **intraday-2.6 : l'ouverture** (Vincent : *« Ok pour les
  3 choses »*, adoptant les trois recommandations unanimes du panel).
  Deux changements bougent ensemble, et la version enregistre les deux.

  **(1) Les détecteurs regardent plus large.** Une seule constante,
  `aperture.WIDEN = 0.30`, relâche les seuils de SIGNAL — les
  percentiles de delta/flux/cascade, les mouvements minimaux, les
  fenêtres de reclaim. Les contraintes de GÉOMÉTRIE sont gelées et
  listées explicitement (`min_rr`, minimum et plafond de stop, buffer,
  bande de retracement) : les relâcher ne trouve pas plus de setups, ça
  en émet de PIRES, à R:R plus faible sur des stops plus larges — ça
  achèterait du débit en abaissant la qualité de ce que la métrique R
  compte. L'ouverture s'ouvre sur la découverte, jamais sur l'économie.

  **Rien n'est perdu** : chaque carte porte `strict`, vrai quand le
  setup se déclenchait AUSSI aux paramètres d'avant. La population
  stricte est donc dérivée à la LECTURE au lieu d'être dupliquée en
  cartes — même mécanique que `sel_score` pour SELECT_MIN, et pour la
  même raison. « 30 % était-il le bon montant » devient une lecture
  au lieu d'un argument. Le 0,30 vient du panel et n'a aucune preuve
  derrière lui : c'est précisément pourquoi la courbe de réponse existe.

  Propriété garantie par un test sur les fixtures des détecteurs
  eux-mêmes : **élargir ne peut qu'ajouter des setups, jamais en
  retirer**. Sans elle le groupe strict ne serait pas un SOUS-ENSEMBLE et
  la courbe comparerait deux populations différentes.

  **(2) Huit instruments au lieu de trois, et la liste est celle de
  Vincent.** BTC, ETH, SOL + XRP, DOGE, BNB, **HYPE, ZEC**.

  La première liste de l'agent (XRP/DOGE/BNB/AVAX) était présentée
  comme *« choisie par une règle, pas au goût : les perpétuels les plus
  liquides cotés sur les deux vénues »*. Vincent l'a rejetée — pas
  d'AVAX, HYPE à la place, plus ZEC — et il a raison deux fois. Sur le
  fond, et sur la méthode : **la règle avait été inventée par l'agent
  pour justifier une liste choisie par l'agent**, ce qui fait passer un
  jugement pour un critère vérifiable. Une règle de sélection à l'air
  objectif inventée en même temps que la sélection qu'elle justifie est
  de la décoration, et c'est pire qu'un choix assumé parce que ça
  décourage la contestation.

  Ce dont la garantie anti-cherry-picking a besoin n'est pas une règle
  de liquidité mais que la liste soit **FIXE ET DÉCLARÉE AVANT** que les
  cartes se résolvent — vrai de n'importe quelle liste, celle-ci
  comprise. Toute famille se lit POOLÉE sur les instruments : huit
  regards sur une hypothèse, c'est huit tests.

  **HYPE porte deux conséquences, écrites ici plutôt que découvertes
  plus tard.** (i) Il est absent de Binance : Hyperliquid sert ses
  bougies (~2 semaines de profondeur en 5m), donc **HYPE ne pourra
  jamais être vetoé par replay**. C'était la raison de sa mise en
  archive seule, et l'instruction de Vincent lève cette porte.
  (ii) HL ne sert **aucun split taker**, et `detect22` lit le volume
  acheteur en `float(c.get("tb") or 0)` — une bougie HYPE calculerait
  donc delta = −volume et l'instrument serait en capitulation fabriquée
  permanente. Pas un signal faible : un signal FAUX. Les familles de
  flux ne tournent donc pas sur HYPE ; T5 si, dont la référence est le
  moteur de liquidation de HL lui-même, sans aucun delta — et c'est le
  seul endroit où ce projet détient un vrai avantage de données.

  **(3) Le shadow des rejets** — la troisième demande — était déjà en
  place et c'est dit ici plutôt que réinventé : les setups refusés par
  la sélection sont journalisés en `raw` avec leur `sel_score`, ceux
  bloqués par le sélecteur gamma en `raw` avec `gamma_blocked`. Le seul
  trou restant était la couche DÉTECTEUR — un setup qui ne se déclenche
  pas ne laisse aucune trace — et c'est exactement ce que (1) ferme :
  les quasi-manqués existent maintenant comme cartes, marquées
  `strict: false`.

  **Ce que ça ne fait pas.** Ça monte le N, pas l'edge. À espérance
  négative, plus de trades c'est plus de R négatif. Ce que ça achète,
  c'est de SAVOIR en semaines au lieu de mois — un préalable au R, pas
  un substitut.

- 2026-08-12 — **intraday-2.5 : SOL entre dans le scan** (Vincent :
  *« Oui tu peux ouvrir »*), ce qui lève la porte du chantier D pour cet
  instrument. Aucun seuil, aucun axe, aucune géométrie ne change : la
  grille de 2.4 est intacte et seule la liste des instruments bouge.

  **Le motif est une mesure, pas un appétit.** `r_attribution.py` a placé
  l'entonnoir sélectionné à 0,5 setup/jour — soit ~4 mois avant le N que
  la moindre lecture demande — et `harvest.py`, la source construite pour
  diagnostiquer exactement ça, s'est révélée CIRCULAIRE : elle exige 5
  observations par anomalie dans un journal qui en compte 10. Ajouter un
  instrument est le seul levier qui augmente le N sans toucher un seul
  seuil, et toucher un seuil pour élargir l'entonnoir est la définition
  du data mining.

  **Ce que ça ne fait pas** : ça augmente le N, pas l'edge. À espérance
  négative, plus de trades est plus de R négatif. Ce que ça achète est de
  SAVOIR — en semaines plutôt qu'en mois — si une famille paie ; savoir
  est un préalable au R, pas un substitut.

  **Règle anti-cherry-picking, pré-enregistrée AVANT la première carte
  SOL** : toute famille se lit POOLÉE entre instruments. Une lecture par
  instrument qui promeut « la famille marche sur SOL » est interdite —
  avec trois instruments, trois regards sur une hypothèse font trois
  tests, et le dénominateur partagé ne peut pas voir la différence à
  moins qu'on refuse de les prendre.

  Dégradation vérifiée : Deribit ne sert pas d'options SOL, donc le
  régime gamma reste `None` et le sélecteur reste permissif — une donnée
  absente ne doit jamais se faire passer pour une lecture de marché.
  Coinbase et Hyperliquid servent SOL.

- 2026-08-11 — **intraday-2.4 : les deux axes manquants entrent dans le
  score** (Vincent : *"ajoute les axes / garde l'OI"*). La grille passe
  de six à huit.

  **7. VOLUME — effort contre résultat.** Le défaut n°1 par verdict
  unanime du panel : rien ne regardait le volume. Pour un FADE la forme
  favorable est l'**absorption** (gros volume qui ne fait pas bouger le
  prix) ; pour la CONTINUATION c'est l'**expansion**, le miroir. Exprimé
  en percentiles des distributions glissantes 14 jours plutôt qu'en
  « 1,5× à 2,5× la médiane » que chaque voix avait choisi — même
  affirmation, sans dépendre de l'échelle, donc valable BTC et ETH.

  **8. SPOT EN NIVEAU — premium Coinbase.** L'axe 6 ne lisait le spot
  que RELATIVEMENT au perp ; rien ne lisait la conviction spot
  elle-même. Le premium est le candidat du panel (3 voix sur 4). Lu
  dans l'état du brief de 06:30, comme le gamma : c'est une valeur
  quotidienne, donc il conditionne la JOURNÉE plus que la bougie, et il
  est causal pour tout signal de la fenêtre 07:00-21:00. **SIGNE
  UNIQUEMENT** : une bande morte serait une constante choisie, et ce
  projet a payé deux fois pour des constantes choisies (−0,15R et
  SELECT_MIN=4). La magnitude est journalisée dans `probe_axes`, donc la
  bande morte sera MESURÉE plus tard au lieu d'être supposée maintenant.

  **L'axe OI est GARDÉ tel quel** (arbitrage de Vincent). Le panel s'y
  divisait en quatre verdicts, dont deux de signes opposés sur la même
  donnée — une voix voulant l'inverser (hausse d'OI = retardataires
  piégés), une autre le garder avec un seuil d'amplitude. Ça ne se
  tranche pas au vote : `oi_delta_1h_pct` reste journalisé en brut et la
  tape décidera.

  **La BARRE reste la même part.** `SELECT_SHARE = 4/6`, donc 6 sur 8
  axes jugés désormais. Le 6 du dénominateur est HISTORIQUE, pas le
  nombre d'axes courant : tenir la PART pendant que la grille grandit
  fait de « 4 sur 6 » et « 6 sur 8 » la même exigence, et laisse le
  seuil comme unique question ouverte que le chantier A′ mesure.

  **La bande frontière n'est plus une paire de scores.** Sous le
  dénominateur tri-état, deux setups avec des nombres d'axes jugeables
  différents affrontent des barres différentes — « score de 3 ou 4 » a
  cessé de vouloir dire quoi que ce soit. Chaque carte est estampillée
  `sel_frontier` contre SA propre barre à l'émission.

  **Un compteur a été supprimé.** `missing_axes(flow)` déduisait le
  nombre d'axes non jugeables depuis le dict de flux. Les deux comptes
  concordaient jusqu'à ce que la grille grandisse : l'axe volume a
  besoin des bougies, pas du flux, donc la déduction sous-comptait d'un
  dès l'arrivée de 2.4. Remplacé par `unjudgeable(detail)`, qui lit le
  detail produit par le scoreur — une seule source de vérité. Attrapé
  par le test qui assertait justement que les deux concordaient.

  **Pourquoi tout maintenant plutôt qu'en deux fois** : chaque version
  de grille sépare les données (l'invariant refuse de pooler). La
  collecte n'avait pas encore commencé — 2.3 a été mergé hors fenêtre de
  scan — donc le coût de séparation est nul aujourd'hui et ne le sera
  plus demain.

- 2026-08-11 — **intraday-2.3 : la couche de sélection est refondue**
  (panel 4 voix, note 2,6/5 sur la grille précédente ; Vincent : *"ok je
  valide go"*). Trois changements, chacun avec sa convergence.

  **1. Le GEX devient un SÉLECTEUR DE FAMILLE, pas un point de score**
  (unanimité 4/4). *« Le GEX ne bouge pas en 5 minutes… n'en fais pas un
  point de score, c'est un filtre amont. »* Dealers longs gamma → seules
  les familles de FADE sont offertes (t1_sweep_cvd, t2_absorption,
  t3_capitulation) ; courts gamma → seule la continuation (t4_pullback).
  Le régime est lu dans l'état du brief du jour (assemblé à 06:30, donc
  strictement passé pour tout signal de la fenêtre 07:00-21:00 : causal
  par construction) et non par un appel Deribit toutes les 5 minutes.
  **Une famille bloquée journalise quand même son groupe BRUT** — sans ce
  contrefactuel, le sélecteur serait infalsifiable.

  **2. La structure devient un VETO** (3 voix sur 4). *« La localisation
  n'est pas négociable en intraday. »* Un setup qui n'est pas À un
  niveau n'est pas un setup plus faible, c'est autre chose. Sous
  l'ancien comptage il pouvait être sélectionné sur quatre axes de flux
  en étant nulle part.

  **3. « Non jugeable = défavorable » est mort** (4/4 pour le tuer, 3/4
  sur ce remplacement). Les axes deviennent **tri-état** : vrai / faux /
  **None**. Un axe non jugeable **sort du dénominateur** au lieu de
  compter contre le setup — l'ancienne règle faisait mesurer à la couche
  *« la fréquence à laquelle l'infrastructure capture le flux »* plutôt
  que la qualité du setup. Avec un **minimum de 4 axes lisibles**,
  parce que la barre proportionnelle ouvre une faille que l'ancienne
  règle n'avait pas : 2 favorables sur 2 jugés font 100 % et ne veulent
  rien dire.

  **La BARRE reste à 4/6.** Le dénominateur bouge, le seuil non : le
  seuil est la question que le chantier A′ mesure en forward, et déplacer
  les deux d'un coup ne laisserait ni l'un ni l'autre lisible.

  **Conséquence de mesure, garantie par construction** : un score 2.2 et
  un score 2.3 ne sont pas la même mesure. Les lignes de
  `analysis/select_min_read.py` portent désormais le `ruleset`, donc
  l'invariant de stratification REFUSE de les pooler — R-01 fermé par le
  code plutôt que par la mémoire de quelqu'un.

  Ce que ce changement lève : le gel de 90 jours des axes (décision comex
  du 2026-08-09), levé par Vincent sur la base du panel. Ce qu'il ne
  touche pas : les déclencheurs, la géométrie des cartes, le tout-témoin.

- 2026-08-11 — **swing-2.3: the volume profile becomes a real
  distribution.** NO trade rule changes; `MANAGEMENT["swing-2.3"]` is
  2.2's dict by reference, not a copy. What changes is an INPUT, and a
  card's geometry can move without a rule moving — which is exactly
  what a version stamp is for.
  **The defect** (Vincent, arbitrating: *"si les briefs utilisent une
  donnée fausse ça ne vaut pas le coup d'attendre"*): `vprofile` booked
  a candle's entire volume at `(h+l+c)/3`. A bin is ~0.16% of price and
  an hourly range spans five to ten of them, so an hour of trade was
  recorded at one level. POC, VAH, VAL, HVN and LVN all inherited it —
  and the brief's value edges, its no-trade zone and the hashed card
  context are built from those.
  **Measured** against a synthetic tape whose true profile is known
  (`tests/test_volume_profile.py`), on the 1h candles the weekly
  profile reads:

  | | POC error | value-area error | bins (truth 7) |
  |---|---|---|---|
  | `(h+l+c)/3` | 4 bins | 3 bins | 2 |
  | `spread_profile` | 3 bins | **1 bin** | **7** |

  The honest reading: the VALUE AREA improves threefold and the profile
  recovers its true shape; the POC barely moves. When a candle
  traverses its whole range, where inside it price paused is
  information OHLC does not carry, and uniform spreading does not
  pretend otherwise — on 5m candles, where the node survives
  aggregation, both primitives find it. The switch is justified by the
  value area, not by the POC.
  **Also fixed, and it was a latent trap**: `vprofile` broke POC ties by
  dict insertion order. Spread over a range, ties are ordinary — a flat
  stretch of tape puts equal volume in adjacent bins by construction —
  so a level the brief states and a card hashes would have depended on
  iteration order. Ties now resolve to the tied run's midpoint.
  **What the bump caught**: two guards keyed on `== "swing-2.2"` by
  identity — the launch clock and the emission guards (ATR stop cap,
  one active plan per direction). Both would have gone silently dark on
  a bump that touches no trade rule. They read version SETS now.
  `vprofile` survives unchanged for `analysis/backtest_structure.py`,
  whose recorded V1-V5 verdicts must keep reproducing off the primitive
  that produced them.

- 2026-08-11 — **t1_sweep_cvd WIRED as a witness arm — its own
  pre-registration**, which is what the doctrine required of any
  re-entry after a veto. Not a re-argument of death #7: that death was
  overturned as a MEASUREMENT fault under P3's demonstrated-defect rule
  (the `grade` pooling, R-01), and the family re-enters on the
  population the evidence actually supports.
  **Scope**: `detect_t1_sweep` filtered to `grade == "B"` (CVD-
  confirmed) only, under a DELIBERATELY different family name from the
  pooled record — the journal's cohort key includes the family, so
  sharing the name is precisely what would let the confirmed population
  blend into the record of the population that was killed. Grade C is
  NOT wired (0/9 readable cells, -0.19R to -0.31R everywhere).
  **Arms**: raw + selected (six-axis `confluence` — the FADE layer: a
  failed sweep reclaiming is mean reversion, not momentum) × BTC/ETH,
  all witness, hold-hours geometry unchanged (8h expiry, no adds).
  **Replay evidence, and its ceiling**: 7/7 readable grid cells clear,
  every one net positive (+0.109R to +0.289R, 132 sessions, unmanaged).
  Per standing doctrine this is a NON-VETO, not proof — and per R-03 it
  measures the RAW arm only; the selection thesis is forward-only.
  **Pre-registered read**: pooled selected-vs-raw lift at N>=40 fills,
  per-arm N>=15, promotion needs mean R > 0 AND lift > 0 AND Vincent's
  go. **Kill**: -8R per arm auto-stops, as every other 2.2 arm.
  **T2 absorption stays UNWIRED** despite being un-vetoed the same day
  (6/6 readable cells): no longer being killable is not the same as
  being worth an arm, and it has no pre-registration of its own.
- 2026-08-11 — **THE VETO LINE WAS NEVER DERIVABLE; T1 AND T2 BOTH
  RETURN.** Vincent, on refusing to amend a pre-registered constant we
  knew to be wrong: *"ne rien changer à cause d'une règle alors qu'on
  sait qu'il faut changer c'est stupide."* Two defects fixed in the
  same class as R-01's pooling bug — both making a KILL more likely on
  missing or uninformative evidence:
  (1) **the -0.15R line** was ~6x stricter than anything derivable.
  With `mean_raw = f*mean_sel + (1-f)*mean_rejected` and losses bounded
  by the stop, a positive selected subset is arithmetically impossible
  only at or below `(1-f)*WORST_NET_R` = **-0.875R** at an assumed 30%
  retention (R-04). A raw mean near -0.2R constrains nothing about a
  subset — T1 is the empirical disproof.
  (2) **thin cells were scored as failures** rather than left out of
  the denominator (R-05).
  Re-run on the corrected instrument (probe, 132 sessions, 200d BTC 5m):
  **T1 sweep-reclaim 9/9 readable cells clear -> ALIVE**; **T1
  CVD-confirmed only 7/7 clear, every readable cell POSITIVE (+0.109R
  to +0.289R) -> ALIVE**; **T2 absorption 6/6 readable clear -> ALIVE**
  (3 cells n=19/15/10 excluded as unreadable). Ledger deaths #7 and #8
  are **overturned** — they were the only two expectancy-kills ever
  made at that line; the earlier deaths were debit or leak kills, which
  remain valid. V1-V5 (swing, a different instrument) merit the same
  review and have not had it.
  **What ALIVE now means, and does not.** The line is deliberately
  permissive, so ALIVE means only *"a replay cannot kill this"* — it is
  much weaker evidence than the old verdict implied, and most cells
  above are still NEGATIVE. The one genuinely encouraging population in
  this pass is T1's CVD-confirmed subset. Nothing here promotes
  anything: promotion stays forward-only, and severity moves to that
  bar (where the cost actually is) rather than to a gate where it only
  destroyed information.
  **Consequence to arbitrate**: with expectancy-kills now rare, the
  binding constraint stops being money and becomes ARM CAPACITY — every
  extra witness arm dilutes the rate at which any single arm reaches its
  N floor. The lab needs a PRIORITY QUEUE (ranked, top-K live, rest
  queued as "not yet measured") rather than an alive/dead flag.
- 2026-08-11 — **T1 sweep-reclaim UN-VETOED: death #7 was a testing
  bug, not a market verdict.** Vincent pushed back hard on the T1 kill
  (*"c'est la base en trading… il y a quelque chose que l'on fait
  mal"*), which led straight to the bug: `detect_sweep_reclaim`
  computes its own CVD confirmation and tags every setup `"grade": B`
  (confirmed) / `"C"` (unconfirmed) — 2.0's exact product/witness
  split (+0.38R vs −0.36R at its own gate, docs/INTRADAY-V2-SPEC.md).
  `detect_t1_sweep`'s `{**s, ..., "arm": "raw", ...}` overwrites `arm`
  but leaves `grade` intact — and EVERY 2.2 pass (the original
  single-shot death #7, and this same day's first grid re-test) pooled
  both populations into one number without ever reading it. Split by
  grade (analysis/veto22.py `--grade`, probe on the VPS, 200d BTC 5m):
  **grade B alone: 7/9 grid cells cleared (78% >= 70%) — ALIVE**, most
  cells net POSITIVE (+0.109R to +0.380R, several at n>=20-23,
  unmanaged 8h hold, friction-adjusted). **Grade C alone: 0/9 cells
  cleared (0%) — unambiguously dead** (−0.19R to −0.31R everywhere).
  T1 sweep-reclaim rejoins the lab RESTRICTED to CVD-confirmed
  detections only (grade B) — `detect_t1_sweep` needs to emit/route
  only the confirmed population before this can journal live; not yet
  wired. The search ledger's death #7 stands as a record of the
  MISTAKE (a real family killed by a pooling bug), not of the setup.
- 2026-08-11 — **T2 grid-veto re-test: stays VETOED, no pooling bug
  found.** Same 3x3-grid re-test as T1 (Vincent, challenging the
  single-shot kills: *"peut-être qu'on ne l'a pas assez optimisé"*):
  T2 absorption 3/9 cells cleared (33% < 70%) — same verdict as the
  single-shot pass, and T2's detector carries no analogous
  confirmation split to check. Frozen out for good — no further
  reparametering. docs/IDEA-POOL.md records the same-day multi-AI
  consult's selection-axis proposal to revive T1 further via filtering
  (funding-extreme + OI-rising + session window on the witness cards,
  on TOP of the CVD-confirmation fix above) — a forward question, not
  a backtest one.
- 2026-08-10 — **T4 impulse-pullback joins the 2.2 lab; T2
  absorption-at-structure vetoed** (Vincent: *"je veux au moins 1
  setup par régime… go pour concevoir les 2 familles"*; two scored
  comex rounds — T2 3/3/2→3/3/3, T4 3/2/2→4/4/2, amendments folded
  incl. the momentum axis mirror for T4's twin — then one veto pass
  each at frozen params, probe 31378021135): T2 dies at −0.213R net
  n=24 (ledger death #8, the range family's second); T4 wires at
  −0.082R net n=97 with a +0.049R trending slice — raw ≈ null, the
  paired momentum-selection lift is the pre-registered question. Lab
  arms: T3 + T4 × BTC/ETH × raw/selected + null; additive, no
  existing rule changed (ruleset stamp stays intraday-2.2; the
  detection set is versioned by this changelog).
- 2026-08-09 — **T1 sweep-reclaim vetoed at the doctrine's replay
  pass, pre-first-journal** (veto22 on 200d BTC 5m: −0.166R net n=85 <
  −0.15R pre-registered line, worse than the null arm; T3 not vetoed
  at +0.052R net n=17 — a non-veto proves nothing). The lab launches
  T3 + null + selected twins only; the search ledger counts T1
  hold-hours as death #7.
- 2026-08-09 — **intraday-2.2 forward lab replaces the 2.1 experiment
  pre-first-card** (Vincent: *"Ok go sur la proposition v2.2"* after
  the funding-reliability challenge, the HL top-trader on-chain study,
  and the comex scoring round 4/4/3): selection-first, all-witness.
  T1 sweep-reclaim + T3 capitulation fade × BTC/ETH × raw/selected
  (six frozen confluence axes, SELECT_MIN 4, unjudgeable=unfavorable)
  + a hash-seeded null arm; hold-hours geometry (8h expiry, no adds);
  smart-money archiver starts (capture-or-lose). Nothing publishes
  until the pre-registered promotion read + Vincent's go. The 2.1
  candidate (funding_fade@95) is retired un-run: Vincent — funding is
  the least reliable indicator; its scan cron never fired, no cohort
  touched.
- 2026-08-09 — **intraday-2.1 forward experiment launched** (Vincent's
  go after the 3-iteration research loop + comex round + framework
  audit): candidate funding_fade@95 BTC+ETH, unmanaged, POST-settlement
  entries only, at-signal fills, Binance-5m resolution via the shared
  walk; witness arms absorption/vwap-causal/funding@92/stale-SLA; $0
  scan cron every 5 minutes. Exploratory-flagged, agent-bot only;
  intraday-1.0 continues unchanged. Launch-quote numbers (iteration 5,
  causally clean): **+0.073R/fill OOS n=20, 8/9 grid** — the second
  leak hunt (pre-settlement rate) cut the earlier +0.23 by two thirds;
  the freeze clause (+0.10R@N=40) now sits deliberately ABOVE the
  replayed expectation: the live experiment must beat its own replay
  to survive.
- 2026-08-09 — **intraday-2.0 gate FAILED — never launched**: both
  setup families failed the pre-registered launch gate on the
  corrected instrument (A on OOS flow — n=7 < 20 — despite +0.38R
  net/fill and 9/9 grid consistency; B on everything). Per the
  pre-registration, dead as parameterized, no re-parametering.
  intraday-1.0 continues unchanged; a successor needs a NEW
  pre-registration (INTRADAY-V2-SPEC "GATE VERDICT").
- 2026-08-09 — **swing-2.2**: the validated redesign ships (arbitrated
  BE-only; scored loop 3.6 → 3.9 → 4.1/5). 15m-close entries with a
  0.25×ATR drift cap; BE-only at +1R on a 15m close (stop to entry
  +0.1R); 48h time-scratch (`scratched` status); ATR emission guard;
  ETH correlation witness; one-plan-per-direction cap; re-trigger
  witness arm with plan-id accounting; kill criteria pre-registered at
  N=30/N=60. First card cohort starts at the Monday 2026-08-11 run.
  swing-2.1 superseded before its first card (never emitted).
- 2026-08-09 — **swing-2.1**: management suspended pre-launch (reader
  review: the 50%@+0.5R rule is a salvage patch, not a trading rule —
  the math is in SWING-V2-RULES-REVIEW.md); filter unchanged; Monday
  launches filter-only. swing-2.0 never emitted a card.
- 2026-08-09 — file created; swing-2.0 registered (filter + management
  + virtual set); intraday-1.0 named as the standing launch ruleset.
