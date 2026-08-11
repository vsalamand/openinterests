# Intraday 2.2 — the selection-first forward lab

**Status: ADOPTED — Vincent, 2026-08-09: "Ok go sur la proposition
v2.2" (the three decisions below granted with the go). The lab is
built: `intraday/detect22.py` + `scripts/intraday_scan.py`, ruleset
stamp `intraday-2.2` (RULESET.md entry of the same date); the T1/T3
veto replay is `analysis/veto22.py`.**
Replaces the 2.1 candidate approach under the day's two doctrine
changes (Vincent): *backtests are a VETO, never a proof* — validation
is forward; and *the edge lives in trigger/selection* — regime,
market structure, spot/perps/options positioning, spot/perp CVD.

## The empirical priors (on-chain, not opinions)

The HL top-trader study (150 leaderboard accounts, fills reconstructed
into 1250 round-trips; probe jobs 31325473364 / 31325703732):

| | PROFITABLE intraday cohort (7 traders, PF 1.90) | losing cohort (7, PF 0.17) |
|---|---|---|
| win rate | **31%** — payoff asymmetry, not precision | 43% — small wins, huge losses |
| median hold | **2h36** (p75 ~8h) — HOURS, not minutes | 4h34 |
| vs 5m taker delta | **60% AGAINST** (+$180k against vs +$31k with) | 61% with |
| vs 1h momentum | **53% AGAINST** (+$174k vs +$37k) | 68% against but PF 0.17 (they fade AND average down) |
| scale-ins | 2.4 fills/trip | **7.5** (averaging down — the killer) |
| maker entries | 51% | 70% (passive bags) |
| entry hours | 12–16 UTC cluster + 02 UTC | diffuse |

Read with the required caveats — survivorship in cohort selection,
~2000-fill windows, n=53 joined BTC entries — these are PRIORS to
test forward, never proof. **Update 2026-08-11** (Vincent: "possible
d'étudier sur une période bcp plus longue, un cycle entier ?"): a
full 4-year cycle is not reachable on Hyperliquid — mainnet is ~2.5
years old (mid-2023), so no HL data covers the 2022 bear. Probe (VPS,
job 31488630800) found `userFillsByTime` serves fills ASCENDING from
`startTime`, page-capped at 2000 — not "most recent N" — so forward
pagination reconstructs an account's ENTIRE ~2.5y HL lifetime for
free; `analysis/hl_traders.py --full-history` does this (was single-
shot ~2000 fills before). No need for HL's paid Requester-Pays S3
archive for per-account fills. Still open: point-in-time cohort
definition (today's leaderboard is a present-day snapshot; a
survivorship-free read needs cohorts selected AT each past date from
our own reconstructed realized-PnL series, not the leaderboard's
current ROI) — a methodology call, not yet made. A true bear-cycle
robustness check needs a venue that predates HL (GMX on-chain since
2021, dYdX) — different population, so it tests whether the
fade/hold-hours/capped-adds *behavior* generalizes across a real
bear, not a continuation of the same traders; not started.

**First full-history read (2026-08-11, VPS, 145s, `--full-history`)**:
today's TOP_N=150 leaderboard, full lifetime per account (a first
attempt found ZERO — 429-throttled accounts silently dropped by a bare
except; fixed with retry+backoff and always-on inter-account pacing,
PR #224). 6 qualifying intraday scalpers survived the whole window (4
profitable / 2 losing) — a tighter cohort than the original snapshot's
7/7, as expected: full-history is more selective than a recent-only
window. The pattern REPLICATES over the longer horizon: profitable
cohort PF 2.45 (n=1238 trips), 31% win rate, entry-hour cluster
12-16 UTC + 02 UTC (same as the original snapshot); losing cohort PF
0.38, 61% win rate but 18.4 entry-fills/trip average (vs 5.5 for
winners — averaging down, more extreme than the original 7.5-vs-2.4).
The join still shows fading short-term flow (1h momentum, 5m taker
delta) outperforms going with it for the profitable cohort, while
respecting the larger location (above session VWAP wins more) — the
fade-at-structure thesis, now confirmed on ~2.5 years instead of a
snapshot. Still a prior, still survivorship-affected (today's
leaderboard), not proof.

**Point-in-time read (2026-08-11, same session, `label_trailing_pnl`,
PR #226)**: 3428/3433 scalper trips labeled by their account's own
trailing-30d realized PnL at the moment each trip opened — no
lookahead, no whole-account survivorship. Trailing-winner trips
(n=1636): win rate 45%, PF 1.65. Trailing-loser trips (n=1792): win
rate 41%, PF 0.78. Two things worth naming: (1) the fade-at-structure
edge survives this recut too — fading 1h momentum/5m taker delta still
outperforms going with it in BOTH point-in-time cohorts; (2) the
scale-in story REVERSES vs the account-level split — account-level
losers scale in more (11.5 vs winners' 19.8 entry-fills/trip), but
point-in-time trailing-losers scale in LESS (9.8 vs trailing-winners'
25.4). Read literally: accounts add MORE aggressively while on a hot
trailing streak, not while it's going badly — the opposite of the
"losers average down" account-level story. Not yet reconciled — could
be a real behavioral difference (confidence-driven pyramiding on a
streak vs caution after losses) or a high-volume account (n=1058
trips, one address) dominating the pooled point-in-time numbers.
Flagged, not resolved.

**Operational note**: this read only ran on the intended code after a
sync gap was found and fixed — the probe channel does not sync the
VPS's working tree (see the dated CLAUDE.md entry), so a first attempt
silently ran on pre-PR-#226 code and produced no point-in-time section
at all. What they sketch is coherent and matches
our own only-robust replay finding (CVD confirmation separating
+0.38R from −0.36R): **the harvestable intraday style is fading
short-term flow at meaningful structure, held for hours, with
asymmetric targets and strictly capped adds.** The trend-chasing
family died in replay; the pros do not chase either.

## The product hypothesis

**Fade-at-structure, hold-hours.** Deterministic TRIGGERS (reversal
events at session/day structure) publish only when a SELECTION layer
(Vincent's axes) agrees — and the selection layer is itself measured:
every trigger journals in PAIRS (raw arm vs selected arm), so the
selection lift is read directly, forward, per axis.

**Triggers (reversal events, all replayable, hold target 2-8h):**
- T1 sweep-reclaim of a session/day extreme (2.0's confirmed arm —
  our best replay survivor at +0.38R, now with hours-holds);
- T2 absorption at a day-range edge (unmanaged, floor-stopped);
- T3 capitulation fade (cascade redesigned: reversal within 30-60min
  of an extreme-delta run, not the next candle).

**Selection axes (the confluence score, all causal at signal time):**
- regime: prior-day router label + rolling 5m ER (causal from 00:00);
- structure: distance to prior-day VA/POC, day extremes (the trigger
  must sit AT structure, not in a void);
- positioning: funding/OI/L-S percentiles (daily snapshot) + 5m OI
  delta (fapi openInterestHist, replayable 30d);
- flow: 5m taker delta perp AND spot (Binance spot klines carry taker
  volume too — spot/perp CVD divergence is a NEW, fully replayable
  axis this system has never used);
- smart money (NEW archived axis, see below).

**Exits**: asymmetric by design — stop beyond the swept extreme
(≥0.40% floor), target 2.5-3R toward the opposite structure, expiry
8h, NO adds beyond one scale-in (the losing cohort's 7.5 adds/trip is
the anti-pattern), unmanaged (BE/scratch as virtual arms).

## The forward lab (how this runs — the method IS the product)

1. **All arms witness from birth** (~10 pairs: 3 triggers × BTC/ETH ×
   {raw, selected} + variants). Nothing publishes. $0, no reader, no
   capital. The scan journals them exactly as it does today.
2. **Backtest = veto only**: each arm gets one replay pass; heavy
   losers and leaks die pre-journal; nobody needs to PASS anything.
3. **Pre-registered forward reads**: at pooled N≥40 fills — selection
   lift (paired diff selected-vs-raw, per axis), per-trigger sign +
   CI; a CANDIDATE promotion (publication with the EXPLORATORY flag)
   requires positive selected-arm sign AND positive selection lift
   AND Vincent's explicit go. −8R per arm auto-stops it.
4. **Smart-money feed — archive starts NOW** (capture-or-lose, same
   clause as market_history): the scan polls the profitable cohort's
   addresses (clearinghouseState, refreshed weekly from the
   leaderboard by intraday PnL) every 15 minutes and archives
   position changes to `data/hl_smart.jsonl`. After ~4 weeks it
   becomes a testable selection axis ("are the proven accounts
   positioned with this fade?") — an informational edge no indicator
   pattern can arbitrage away.
5. **The 10x path**: the selection layer is LEARNED, not hand-tuned —
   as forward fills accumulate across arms with ~30 context axes per
   card, the round-boundary analysis fits selection-v2 on OUR
   distributions (the-agent-is-the-learner doctrine, finally fed).

## Cost & cadence

Detection and journaling ride the existing $0 scan cron (5m OI + spot
klines add two cheap fetches; smart-money polls ~10 requests/15min —
all public, no keys). Expected flow: 15-25 witness fills/week pooled —
N≥40 in ~2-3 weeks, the first selection-lift read within a month.

## Comex scoring round 1 — ADOPTED amendments (2026-08-09, 4/4/3;
## Gemini 503 transient, recorded; "le meilleur plan de la série sur
## la méthode" — the retained point everywhere: per-arm statistical
## power and the still-virtual reader product)

1. **Six arms max at launch** (Fable): T1 sweep-reclaim + T3
   capitulation fade × BTC/ETH × raw/selected. **T2 absorption is
   FROZEN** (least-defined trigger; its replay was negative anyway) —
   fills concentrate to ~10/arm at the first checkpoint instead of ~4.
2. **Read hierarchy with multiplicity control, pre-registered before
   the first fill** (Fable + ChatGPT): PRIMARY read = pooled
   selected-vs-raw lift (one hypothesis); per-axis and per-trigger
   reads are SECONDARY/exploratory; promotion needs a per-arm N floor
   (≥15), mean R > 0 AND lift > 0 with a sign-consistent CI, and every
   promotion/kill decision journaled; thresholds frozen for a quarter.
3. **Null arm** (Grok): a random-entry arm (same hours distribution,
   same exit geometry) journals alongside the pairs — the zero line
   that quantifies TRUE lift and kills dead axes fast.
4. **The published card is specified NOW** (all voices): template =
   trigger-id + timestamp, the structure level touched, the confluence
   score decomposed one line per axis (with values/percentiles),
   stop/target/expiry (2-8h), raw/selected tag, an explicit "ce qui
   invalide" line, and the EXPLORATORY flag rules (visible, no
   cherry-picked performance) — so promotion is a flag flip, never a
   last-minute product build.
5. **Smart-money axis enters by ablation only** (ChatGPT): variable =
   Δnet position of the tracked cohort over the 60min before the
   trigger (direction + intensity); it may join the confluence only
   after a selected-with vs selected-without ablation on forward
   fills. Until then it archives, nothing more.
6. **Axis list capped at 6 and frozen 90 days** (Grok) — the exact
   implemented list (`detect22.confluence`, selected at score ≥ 4/6):
   (1) regime — yesterday's router label ranging; (2) structure — the
   entry within 0.3% of a prior-day level or the swept reference;
   (3) funding — sign against the trade AND |rate| ≥ 70th pctile
   (the crowd pays us); (4) OI — falling over the last hour
   (deleveraging); (5) perp CVD — entry AGAINST the 1h perp taker
   delta (the profitable cohort's signature); (6) spot/perp
   divergence — spot flow not confirming perp, or already with the
   trade. An unjudgeable axis counts UNFAVORABLE (bias toward the raw
   arm). Smart-money is the 7th, pending its ablation — it replaces
   the weakest axis, never extends the list.

## Veto pass result (2026-08-09, pre-first-journal — §2 executed)

`analysis/veto22.py` on the 200d BTC 5m cache (131 weekday sessions,
unmanaged, per-trade friction), veto line pre-registered in the script
before the run (mean net < −0.15R at n ≥ 20 → frozen out):

- **T1 sweep-reclaim (hold-hours): VETOED** — −0.166R net, n=85,
  median −1.254R, and WORSE than the null arm (−0.081R). The 8h
  re-frame is not the trade the 2.0 gate measured at +0.38R on its
  short horizon; that form would need its own pre-registration.
  Recorded observation (not a rule change): its split was trending
  +0.23R / ranging −0.43R — opposite to the frozen regime axis's
  mean-reversion prior. The axis list stays frozen; the forward
  readout will speak.
- **T3 capitulation fade: not vetoed** — +0.052R net, n=17 (win 52%,
  gross +0.226R). A non-veto proves nothing; the lab measures forward.
- **Null arm** — −0.081R net over 131 entries: the zero line the
  selection lift is judged against.

The lab therefore launches **T3 × BTC/ETH × raw/selected + null**
(search-ledger death #7 for T1 hold-hours; T2 stays frozen).

## Decisions needed from Vincent

1. Go on the forward lab as specified (all-witness, nothing published
   until the pre-registered promotion read + your go)?
2. Go on the smart-money archiver starting immediately (instrumentation
   -only, read-only, ~10 public requests per 15 min)?
3. The hold-hours reframe (2-8h) sits between the 13:00 brief's 12h
   product and the old 5m scalp framing — confirm this is the intraday
   identity you want the galaxy to pursue.
