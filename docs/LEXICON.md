# EDGE BRIEF LEXICON v0.6
Changelog vs v0.5:
- PIVOT (product decision, 2026-07-28): the brief now ends on an explicit CONDITIONAL trade plan. NEW section 8bis (trade-plan vocabulary): "target / objective", "stop / invalidation", "bullish trigger / bearish trigger", "trap", "time decay". Every price must exist in state.json (provenance rules unchanged); every branch is "if [trigger] then [levels]" — conditional plans allowed, unconditional forecasts still banned.
- Section 3: "magnet" note updated — "target" is now allowed for state-backed levels (see 8bis).
- Section 1: NEW term "regime: trending / ranging / mean-reverting" (core) — the story's structure block names the regime explicitly (reader request, 2026-07-23).
Changelog vs v0.4:
- Section 2: NEW term "funding divergence (CeFi vs DeFi)" (core) — descriptive cross-venue funding read (Binance vs Hyperliquid).
- Section 2: NEW term "aggregate / cross-venue open interest" (core) — total BTC OI across both venues.
- Section 2: NEW term "Hyperliquid" (amt) — the on-chain (DeFi) perp venue, named like Binance/Coinbase.
- Section 2: NEW term "CeFi / DeFi" (bridge) — centralized vs on-chain venue descriptors.
Changelog vs v0.3:
- NEW register: bridge (ICT entry points with mandatory mechanical translation)
- Section 1bis added (ICT bridge vocabulary, 5 terms, max 2 per brief)
- Section 9: OUT OF SCOPE reduced to intentionality-narrative terms only
- Section 10: CT corpus list integrated from Grok curation + Vincent additions, with verification status. PENDING entries must be click-verified by Vincent before the generator's corpus tooling uses them.
Governance: this file evolves by reviewed diff only. Full rewrites by any LLM are rejected on principle.

Registry: core = default vocabulary · amt = allowed in explicit auction framing · bridge = ICT entry point, mandatory mechanical translation at first use, max 2 bridge terms per brief · flag = use with care / define once · BAN = never use
Rule: the generator may ONLY use terms in this file. A concept without an entry = flag for human review, never improvise.

## 0. Abbreviation rule
Full term at first occurrence per brief, abbreviation afterwards: value-area high (VAH), open interest (OI), dealer gamma exposure (GEX), cumulative volume delta (CVD), point of control (POC).

## 1. Auction / Structure (AMT)
| Term | Usage | Register |
|---|---|---|
| regime: trending / ranging / mean-reverting | name it explicitly, evidence adjacent: "the regime is ranging — three 4h candle closes stacked at value" | core |
| value area (VA), VAH, VAL | "price poked over the weekly VAH" | core |
| point of control (POC) | "balancing on the weekly POC" | core |
| naked POC (nPOC) | untested prior POC: "naked POC left behind at 62,672" | core |
| balance / balanced / balancing | "market returned to balance" | core |
| rotation / rotating | "rotated back into value" | core |
| acceptance / rejection | "accepted above value", "rejected at the VAH" | core |
| auction | "the auction moved higher", "one-timeframing" | core |
| initiative / responsive | strict Dalton framing only: "responsive sellers at the VAH" | amt |
| pressure / aggression | default for who is pushing: "sell pressure building" | core |
| imbalance | orderflow/profile sense only: "imbalanced auction", "delta imbalance" | core |
| poor high / poor low | unfinished auction extremes | core |
| single prints | rapid movement zones in profile | amt |
| PDH/PDL, PWH/PWL, PMH/PML | prev day/week/month high-low | core |
| range / shelf | "the only shelf below is 63,200" | core |
| support / resistance | classic levels, always allowed | core |
| chop / churn | directionless action: "churning inside the range" | core |
| sweep / liquidity run | describe mechanics only, never as forecast | flag |

## 1bis. ICT bridge vocabulary (educate SMC readers toward mechanics)
Rule: mandatory mechanical translation in the same or next sentence at first use. Max 2 bridge terms per brief. Purpose: entry point for SMC readers, not the product's language.
| Term | Usage (with translation) | Register |
|---|---|---|
| fair value gap (FVG) | "filled the FVG (a low-volume gap left by a fast move)" | bridge |
| liquidity / resting liquidity / equal highs-lows | "equal lows = resting stops clustered below" | bridge |
| break of structure (BOS) | "BOS: price broke the prior swing low" | bridge |
| displacement | "displacement: an initiative drive on strong delta" | bridge |
| bull/bear trap | "a trap: breakout above value that failed" | bridge |

## 2. Perps / Flow / Orderflow
| Term | Usage | Register |
|---|---|---|
| open interest (OI) | "OI down 3% in 24h: positions closing" | core |
| funding / funding pressure | "longs paying up", "funding rich/elevated" | core |
| basis (annualized) | "carry", "basis at 3.5% annualized" | core |
| taker buy/sell | always with reading: "0.92: more market sells than buys" | core |
| CVD | "spot CVD negative all week" | core |
| delta / positive-negative delta | "negative delta on the retest" | core |
| delta divergence | "price higher on negative delta: divergence" | core |
| orderflow / footprint | "footprint shows absorption at the lows" | core |
| longs / shorts | "this week's longs" | core |
| stops / stop cluster | "stops loaded below 63,700" | core |
| forced selling / unwind / deleveraging | "deleveraging, not capitulation" | core |
| liquidation / liq cluster | with tag when modeled: "estimate" | core |
| squeeze | only when fuel is demonstrated in data | flag |
| crowding / crowded | "no crowding to punish" | core |
| hitting the bid / lifting the offer | aggressive flow direction | core |
| bid wall / ask wall / offer | "the 64,000 bid wall thinned out" | core |
| absorbed / absorption | "the wall was absorbed" | core |
| displayed liquidity | with caveat: "can vanish" | core |
| resting vs aggressive liquidity | "resting bids vs aggressive sellers" | core |
| stop hunt | predictive/narrative connotation | BAN |
| whales | anecdotal framing | BAN |
| funding divergence (CeFi vs DeFi) | "Binance funding richer than Hyperliquid: leverage on the centralized venue" | core |
| aggregate / cross-venue open interest | "OI 139k BTC across Binance and Hyperliquid" | core |
| Hyperliquid | the on-chain (DeFi) perp venue, named like Binance/Coinbase | amt |
| CeFi / DeFi | centralized vs on-chain venue descriptors | bridge |

## 3. Options
| Term | Usage | Register |
|---|---|---|
| max pain | define once per brief; "magnet" allowed after definition | core |
| magnet | "the magnet sits below spot" ("target" allowed for state-backed levels, see 8bis) | core |
| gamma / long gamma / short gamma | "dealers are long gamma, dampening moves" | core |
| gamma flip | "below 61,400 dealer hedging pushes with the move" | core |
| GEX | define once: "dealer gamma exposure" | core |
| expiry / settlement | "into tomorrow's settlement" | core |
| strike | core EN vocabulary | core |
| call wall / put wall | heavy OI strikes | core |
| skew (25d) | "puts bid" / "calls bid" as reading | core |
| IV / implied move / straddle breakeven | "the straddle prices a ±2% move" | core |
| pin / pinned | "price pinned into expiry" | core |
| event is priced | front IV above 30d before a known event | core |

## 4. Spot / Flows
| Term | Usage | Register |
|---|---|---|
| spot bid / spot offer | "no spot bid behind the move" | core |
| Coinbase premium / US discount | "US discount persists" | core |
| ETF flows | confirmed prints only; intraday = "unconfirmed, not scored" | core |
| stablecoin supply | "dry powder shrinking" acceptable | flag |
| absorption vs demand | "US flow absorbs, it doesn't lead" | core |

## 5. Macro / Events
| Term | Usage | Register |
|---|---|---|
| print | "the retail sales print"; define once per brief | core |
| catalyst | "the next scheduled catalyst" | core |
| consensus / prior | "+0.2% expected, after +0.9%" | core |
| decorrelated / correlation regime | "BTC trades decorrelated from NQ" | core |
| risk-on / risk-off | generic macro framing | flag |

## 6. Verbs and constructions (voice)
Active verbs: rejected, rotated, absorbed, thinned, faded, reclaimed, defended, swept, unwound, bled (funding), leaned, pressed, held, failed, tested, balanced.
Constructions: "sellers hold the edge", "buyers in control", "no bid behind it", "tested, not broken", "lean on levels, not walls", "cushion to the stops down to 0.6%".

## 7. Tone & Style: full-sentence examples
ACCEPTED:
- "Yesterday's auction rejected above value: price poked over the weekly VAH at 65,400, found no spot bid, and rotated back to the POC."
- "Sellers hold the edge on leverage: taker 0.92, OI down 3%, funding rich. Longs are paying to hold."
- "Below 63,700 the stops of this week's 27.5k BTC in longs come into play: forced selling into the 63,200 VAL, then the 63,000 magnet."
REFUSED (with reason):
- "I'm leaning short into this balance." (first-person bias = trade rec)
- "High probability liquidity run below." (prediction)
- "Target: 66,200-66,500." (levels absent from state.json)
- "Funding in the 83rd percentile." (percentile in body)
- "A stop hunt is coming." (banned term + prediction)

## 8. Bias language (descriptive, never prescriptive)
The brief may state where the market leans, as an observed condition with explicit invalidation. Pattern: [who holds the edge] + [on what evidence] + [until what level changes it].
ACCEPTED: "Sellers hold the edge below 65,450: rich funding, negative spot CVD, taker sell dominance."
ACCEPTED: "Leaning short as a market state: the burden of proof is on buyers above 65,450."
BAN: first person ("I lean short"), imperatives ("favor shorts"), forecasts ("should break down"), any target absent from state.json.

## 8bis. Trade plan (conditional, state-backed)
The brief ends on an explicit conditional plan. This is allowed BECAUSE it is conditional: every branch reads "if [trigger] then [next levels]", never a naked forecast. Every price must exist in state.json (provenance rules apply unchanged).
| Term | Usage | Register |
|---|---|---|
| target / objective | a state-backed level in play if the trigger fires: "first target the 66,250 short cluster" | core |
| stop / invalidation (of the plan) | where the branch is wrong: "invalidation: a 4h candle close back inside value" | core |
| bullish trigger / bearish trigger | the if-clause: "bullish trigger: a 4h candle close above 66,500 with net spot buying of at least 1,000 BTC" | core |
| trap | the crowded wrong-way setup, stated from data: "the trap is fading every push toward 66,000 while dealers stay long gamma" | core |
| time decay (of the bias) | the read expires at a known catalyst: "this read expires after the FOMC decision" | core |

## 9. Global bans
- BAN: percentile, decile, quartile (anywhere in body; audit table only)
- BAN: "stop hunt", "whales", "moon", "rekt", "send it", "rip", "dump" (influencer register)
- BAN: any price target not present in state.json
- BAN: predictive phrasing: "will break", "going to", "should", "probably", "high probability", "expect a sweep"
- BAN: em dash in FR outputs; sparing use in EN
- BAN: invented metaphors as recurring anchors. New anchor words must pre-exist in this lexicon.
- OUT OF SCOPE (editorial, intentionality narratives): inducement, mitigation, order blocks, CHOCH, liquidity void.

## 10. Reference corpus
### Non-X core (vocabulary + style baseline)
Deribit Insights · Kaiko Research · Glassnode Week On-Chain · Amberdata Derivatives.

### v0.5 cross-venue citations (§11: 2+ occurrences per concept)
Funding divergence (CeFi vs DeFi):
- NeuralArb — "When Hyperliquid's perp trades rich to Binance's (positive funding on HL, lower on Binance), you can short HL / long Binance and collect the spread every funding window — with no directional exposure." (https://www.neuralarb.com/2026/04/24/hyperliquid-vs-cexs-perp-arbitrage-after-fees-funding-slippage/)
- Coin Metrics, "State of the Network" — "Hyperliquid-BTC perpetual funding rate is 1.95x more volatile than the Binance-BTC perpetual and 3.32x more volatile than the Deribit-BTC perpetual" (https://coinmetrics.substack.com/p/state-of-the-network-issue-368)
Aggregate / cross-venue open interest:
- CoinGlass (API docs) — "This endpoint provides aggregated open interest data across exchanges in OHLC (open, high, low, close) candlestick format." (https://docs.coinglass.com/reference/oi-ohlc-aggregated-history)
- Amberdata — "Tracking real-time OI changes across multiple venues—Bybit, Deribit, OKEx, Lyra, Thylex, etc.—helps you confirm whether the surge is exchange-specific or market-wide." (https://blog.amberdata.io/using-open-interest-to-gauge-participation-and-price-potential)

### CT accounts (from Grok curation + Vincent). Status: VERIFIED = click-checked by Vincent · PENDING = to verify before corpus tooling uses it.
| Handle | Framework | Corpus | Style model | Status |
|---|---|---|---|---|
| @GreeksLive | Options/GEX (Deribit ecosystem) | yes | yes | VERIFIED (web, 2026-07-16) |
| @derivativemonky | Options analytics (platform: derivativesmonkey.com) | yes | likely yes | PARTIAL (platform verified; click profile) |
| @KillaXBT | Perps/liquidations | yes (vocabulary) | NO (predictive register) | VERIFIED (web, 2026-07-16) |
| @The_JDK99 | Profile/AMT + orderflow | yes | to assess | PENDING (click the 3 post links first) |
| @quantlibrary | Orderflow/CVD | yes | to assess | PENDING |
| @Stoiiic | Profile/AMT (Vincent's own reading) | yes | to assess | PENDING |
| @Timpar8 | Orderflow/CVD | yes | to assess | PENDING |
| @kingfisher_btc | Liquidations/GEX | yes | to assess (platform accounts can drift sensational) | PENDING |
| @skewChart | Perps/derivatives | yes | to assess | PENDING |
| @IT_Tech_PL | Flows/positioning (CryptoQuant) | yes | to assess | PENDING |
| @ArdiNSC | Structure + positioning | yes | to assess | PENDING |
| [Vincent's daily reads: add 2-3 handles] | | | | TO ADD |

Corpus rule: entry kept only with 2+ independent corpus occurrences per lexicon term; log citations. Style-model subset = descriptive register only (no first-person bias, no predictions).

## 11. Validation pipeline (Claude Code)
1. Corpus above; Vincent resolves PENDING statuses by click-through.
2. Rule: lexicon entry kept only with 2+ independent corpus occurrences; log the citations.
3. Additions: any concept the generator needs but the lexicon lacks = PR with corpus evidence, human approval.
4. Changes to this file: reviewed diff only. LLM-proposed full rewrites are rejected on principle.
5. Lint at generation: every body sentence tokenized and checked; out-of-lexicon domain term = block + flag. Bridge term without translation = block.
6. Version bump on every change; brief footer references lexicon version.
