# Open Interests experience reference

*Written 2026-12-16 by Sally (BMad UX designer) on Vincent's go (« oui ok »), from her audit of the served app and its
benchmark of the market's best screens: `openinterests-reviews/bmad/ux-audit-2026-12-16/`
(`ux-audit-openinterests-servi.md`, `benchmark.md`). Every agent that designs, mocks up or changes a screen reads it
first. [`DESIGN-SYSTEM.md`](DESIGN-SYSTEM.md) stays the authority for rules, tokens, components and states; this page
only says which screen to copy for each job and what a mock-up must pass. On any conflict, the design system wins.*

## 1. Principles

Vincent's principles, 2026-12-16, in bold; the line after each is the audit's reading of it, not his words. How a
given screen applies them is decided in that screen's own framing and mock-ups, which he validates.

- **Simple and visual.** A figure with its curve, bar or badge rather than a sentence.
- **Standard components.** Patterns the user already knows from the reference apps (section 2); no invented pattern.
- **Understood in five seconds.** What the page is for and the next click are obvious from a glance.
- **Little text.** Short labels and values; the meaning said once, not repeated row after row.
- **Never a printed-document look.** No wall of identical lists or tables.
- **Nothing hidden that the user should see.** It shows where the user already looks; the detail sits behind it.
- **Complicated options behind menus.** Rare settings sit behind a menu, not in the navigation.
- **Automatic by default.** The sensible value is already there; the user changes it only when needed.

## 2. Reference screen per job

Copy the reference's structure (blocks, order, one list at a time), never its look: tokens and components come from
the design system. Captures: `openinterests-reviews/bmad/ux-audit-2026-12-16/benchmark/`.

| Job | Reference screen | Source |
|---|---|---|
| Market list (Markets, Home) | Coinbase Advanced Markets: three figure cards, then one sorted table, filter chips, meaning in the column header. Themes (Levels, Movers, Trend, Positioning, Flows) as TradingView chips choosing one list; Home as Fomo / pump.fun: one list of five to eight rows | https://www.coinbase.com/advanced-trade/spot/BTC-USD, https://www.tradingview.com/markets/cryptocurrencies/prices-all/, https://apps.apple.com/us/app/fomo-never-miss-out/id6741115427, https://apps.apple.com/us/app/pump-fun-speculate-on-trends/id6717572591 |
| Asset page | Computer: Hyperliquid Trade (chart, book, ticket on the right, tabs below) and Hyperdash ticker (six-figure strip, cards with bar and bias badge). Phone: Robinhood / Fomo / pump.fun (price, chart, ranges, then one sticky "Trade" button opening a sheet) | https://app.hyperliquid.xyz/trade/BTC, https://hyperdash.info/ticker/BTC, https://apps.apple.com/us/app/robinhood-trading-investing/id938003185 |
| Order ticket | Simple: Robinhood web buy box (five lines, no empty one, amount is the only input) and Fomo / Nansen (amount large, 25 % · 50 % · 75 % · Max chips). Perps: Hyperliquid ticket (margin, leverage, Market/Limit, Long/Short, size with slider, TP/SL, one button) | https://robinhood.com/us/en/crypto/BTC/, https://apps.apple.com/us/app/fomo-never-miss-out/id6741115427, https://apps.apple.com/us/app/nansen-ai/id6748681486, https://app.hyperliquid.xyz/trade/BTC |
| Positions and portfolio | Hyperliquid Portfolio: visible without a wallet, figures at 0, tabs Balances, Positions, Open Orders, Trade History; Rabby Perps: one card per position | https://app.hyperliquid.xyz/portfolio, https://apps.apple.com/us/app/rabby-wallet-crypto-evm/id6474381673 |
| Journal | Fomo and Nansen profiles, Hyperliquid Portfolio: a PNL curve (7D / 30D / All) and three figures on the account page, then the trade list; not a page of its own | https://apps.apple.com/us/app/fomo-never-miss-out/id6741115427, https://apps.apple.com/us/app/nansen-ai/id6748681486, https://app.hyperliquid.xyz/portfolio |
| Alerts | Nansen Alerts feed (one line per event); created from the asset, as TradingView "Create alert" and the pump.fun "Alert" button under the chart | https://apps.apple.com/us/app/nansen-ai/id6748681486, https://apps.apple.com/us/app/tradingview-track-all-markets/id1205990992, https://apps.apple.com/us/app/pump-fun-speculate-on-trends/id6717572591 |
| Wallet connection and signing | Connect: Hyperliquid's box (already followed, design system §5), Phantom, Rabby. Before signing: Rabby / Nansen withdrawal, facts one line each (amount, fee, network), no sentence | https://app.hyperliquid.xyz/trade/BTC, https://apps.apple.com/us/app/phantom-trading-wallet/id1598432977, https://apps.apple.com/us/app/rabby-wallet-crypto-evm/id6474381673, https://apps.apple.com/us/app/nansen-ai/id6748681486 |
| Settings and risk | Hyperliquid: settings behind the gear icon of the top bar, not a navigation page | https://app.hyperliquid.xyz/trade/BTC |

## 3. Ten checks before Vincent sees a mock-up

A mock-up passes them before it is shown. They are the criteria of the mock-up loop made measurable, not a delivery
control: no test, CI job or merge guard runs them. A missed threshold is fixed, or justified in one line in the
presentation; Vincent's judgement is the last word.

| # | Check | Threshold | How it is run |
|---|---|---|---|
| 1 | Word budget, first screen (1280 × 900 px, figures excluded, navigation bar included) | Home 90 · list or screener 130 · asset page 150 · account page 100 · dialog or sheet 25 · phone (400 px) 60 | word-count script, field `fold_words` (cookie and announcement windows closed) |
| 2 | A sentence fits on one line | 0 text of five words or more on two lines; no label cut by "…" | script, field `wrapped`; cuts seen on the capture |
| 3 | No word repeated in the rows | apart from the asset name, no word more than 3 times in a list's rows | script, `freq` mode on its `measures.json` |
| 4 | Five-second test | page purpose right; next click is the dominant action; at most 2 words not understood; score 4/5 or more | a fresh agent, capture only, persona "trades a little, knows Robinhood", the five questions of `test-cinq-secondes.md` |
| 5 | Side by side with its job's reference (section 2), same width | visible blocks or lists at most the reference's + 1; each gap named and argued in one line | a board of both captures, read by the independent reviewer |
| 6 | One focal point | one element in `xl` / `xxl` size, or one chart, dominates the first screen | reviewer, on the capture |
| 7 | One visual per trend card | every card showing a change has its sparkline, bar or meaning badge | reviewer, on the capture |
| 8 | No hidden page | every navigation page shows without a wallet (empty or at 0); every page within 2 clicks of Home | reviewer: capture without a wallet, clicks counted |
| 9 | Shortest path | Home to order sent: 4 gestures at most, scrolling included, on computer and phone | reviewer: the path played on the mock-up |
| 10 | Exact figure or nothing | no "≈", "≤", "not read", "Not available", nor a lone dash in a row before input | the mock-up's visible text searched for these strings (browser find, or `document.body.innerText`), lone dashes read on the capture; not the script's `texts`, which drops any text without a letter |

Order: 1, 2 and 3 by the script and 10 by the text search (one minute together), 4 by a fresh agent, 5 to 9 by the
independent reviewer.

The word-count script lives in the reviews repository, not here:
`openinterests-reviews/bmad/ux-audit-2026-12-16/mesurer_mots.py` (`urls OUT name=<url or file://mock-up>` captures at
1280 and 400 px and writes `OUT/measures.json`; `freq OUT/measures.json` lists the most repeated words). It needs
Playwright, as in `~/.cache/openinterests/venv312`.

Where the numbers come from (first screen, 1280 px, foreign windows removed): Coinbase Advanced Markets about 83 words,
Hyperliquid Portfolio about 97, Hyperliquid Trade about 123; served on 2026-12-16, Home 129 and Markets 174, both 2/5 at
the five-second test.
