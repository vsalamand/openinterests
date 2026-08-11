# Idea pool — round-2 trade setup discovery

Vincent, 2026-08-11: *"ce dont on a besoin c'est de tester des idées de
trades et des setups pour apprendre ce qui marche le mieux. On s'en
fout d'où vient l'idée, on veut juste trouver celles qui performent
avec les données qu'on produit sur des live cards."* Source-agnostic by
design — every idea here is a HYPOTHESIS to spec into a deterministic
detector and measure forward (cards, resolver, R), never a fact to
trust or publish. This doc tracks what's been proposed, by whom, and
its status — a queue, not a register (no REGISTRE ingestion; ideas
aren't defects).

**Process**: `analysis/consult.py --lens research` against a dated
context doc in `analysis/consultations/` (search ledger + falsifiable-
format requirement + a self-scoring question folded into the same
run). Multi-vendor by construction — convergence across independent
voices on the same underlying idea is itself a (soft) quality signal.
Next step for anything promoted out of this doc: comex scoring (like
T2/T4), then a grid-veto backtest pass (analysis/veto22.py --grid) if
a mechanical version applies, then wiring as a witness arm — the SAME
governance every existing family went through. Nothing here launches
by being on this list.

## Round 1 — 2026-08-11 (4 voices: Fable, ChatGPT, Gemini, Grok)

Context: `analysis/consultations/2026-08-11-idea-pool.md`. Full
verbatim answers: VPS job log only (consult.py's own doctrine — a
consultation is an input, never an artefact of record); this doc keeps
the synthesis.

### Convergent ideas (proposed independently by >=2 voices — the strongest signal in this batch)

1. **OI decoupled from price (purge-without-capitulation / buildup-then-flush).**
   Fable's "OI-purge sans capitulation prix" (OI −8%/4h while price
   stays in ±1.5 ATR → drift with the weekly VWAP side), Gemini's
   "Post-Liquidation Vacuum Drift" (OI −2.5%/15m + taker volume
   exhaustion → fade the cascade direction back to session VWAP), and
   ChatGPT's F4 "OI buildup→flush" (OI +3%/6h in a tight range +
   crowded funding → short the eventual break) all pivot on the SAME
   underlying data axis — OI dynamics decoupled from price action —
   just at different phases (purge vs buildup). This is the most
   data-native idea in the pool: it uses `oi_d24h_pct`/OI history we
   already archive and nobody else's study surfaced it as a trigger
   axis before. **Priority: spec first.**
2. **Spot/Perp divergence fade.** ChatGPT's F3 and Gemini's Family B
   independently propose the same mechanism: perp taker delta
   stretched vs spot not confirming (a proxy basis dislocation) → fade
   back to session VWAP. **Blocking question before spec: do we have a
   genuinely distinct spot price/volume series from the perp feed
   `detect22.py` already consumes, or would this just be measuring
   noise on one flow twice?** ChatGPT flagged this explicitly:
   "si vous ne l'avez pas, ne testez pas." Resolve via a probe before
   writing a detector.
3. **T1 revival via selection, not reparametrization.** Fable, ChatGPT
   (axis 3-4) and Gemini converged closely: filter T1's witness cards
   by funding-extreme (>85th pctile against the sweep) + OI rising
   during the sweep wick (trapped positioning) + the 12-16 UTC / 02 UTC
   window, and measure the LIFT on the already-journaling raw cards —
   a forward/selection question, not a new backtest. Cheapest item in
   this pool: no new detector, just a selection-axis addition to
   confluence-style scoring, measured on cards T1's witness arm would
   need to resume journaling (currently frozen — see RULESET.md).

### Standalone ideas worth a look

4. **US ETF Fix Drift (19:30-21:00 UTC), Gemini only.** Spot-flow
   thesis (US ETF rebalancing pressure, not perp-driven) — genuinely
   distinct from anything in the search ledger. Needs a spot CVD in the
   19:30-20:15 window + OI flat/falling as the filter (same spot-feed
   question as idea 2).
5. **Session/calendar variants, mostly Grok** (VWAP reclaim at a fixed
   hour, Monday gap fill, Asia-London overlap breakout, funding-
   timestamp fade at 16 UTC). Lower priority: less cross-voice
   corroboration, and Grok's OWN Q3 answer says funding-timestamp
   effects are dead except a thin +0.18R at 16 UTC — in tension with
   proposing a funding-timestamp family in Q1. Flagging the
   self-contradiction rather than resolving it.
6. **VWAP-band fade in compressed regime vs compression→expansion
   breakout** (Fable's A and ChatGPT's F2) — same data (ATR regime
   ratio) but OPPOSITE trade direction (mean-reversion within
   compression vs breakout after it). Worth noting as a fork; ChatGPT's
   own caveat on F2 — "sans condition de régime vol discriminante vous
   retombez dans V1-V4 (mort)" — is the exact failure mode to guard
   against for whichever direction gets specified.

### What all 4 voices agreed is dead weight

Discretionary/infalsifiable retail concepts named across every voice:
ICT/SMC without numeric orderflow thresholds, Elliott/Wyckoff/Gann
narrative counting, proprietary paid indicators with no published OOS
stats, retail liquidation heatmaps (spoofable, not real limit orders),
classic chart patterns (head-and-shoulders, flags — not codable
without discretionary line-drawing). None of these are candidates,
ever, for this pool.

### Self-scored table (voices' own /5, soundness · testability · novelty)

| Idea | Voice(s) | Sound. | Test. | Novelty | Stated failure mode |
|---|---|---|---|---|---|
| OI purge/buildup | Fable/Gemini/ChatGPT | 4 | 4.5-5 | 4-5 | thin debit (N<20/wk) or execution slippage |
| Spot/Perp divergence | ChatGPT/Gemini | 4-5 | 2.5-4 | 5 | unfalsifiable without a distinct spot series |
| T1 selection revival | Fable/ChatGPT/Gemini | — | — | — | dead if no cell lifts −0.166R toward positive |
| US ETF Fix Drift | Gemini | 4.5 | 5 | 4.5 | macro-regime sensitive, no weekend debit |
| Session/calendar (Grok) | Grok | 3-4 | 5 | 2-5 | thin edge, contradicts Grok's own Q3 |

## Status

Nothing implemented yet. Recommended order pending Vincent's go:
idea 3 (T1 selection revival — cheapest, reuses T1's existing
detector) → idea 1 (OI decoupling — new detector, comex score first)
→ resolve the spot-feed question before touching ideas 2/4.
