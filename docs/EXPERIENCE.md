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

## 3. Nine checks before Vincent sees a mock-up

A mock-up passes them before it is shown, after section 4 (Vincent's recurring feedback), read first. They are the
criteria of the mock-up loop made measurable, not a delivery control: no test, CI job or merge guard runs them. A
missed threshold is fixed, or justified in one line in the presentation; Vincent's judgement is the last word.

| # | Check | Threshold | How it is run |
|---|---|---|---|
| 1 | Word budget, first screen (1280 × 900 px, figures excluded, navigation bar included) | Home 90 · list or screener 130 · asset page 150 · account page 100 · dialog or sheet 25 · phone (400 px) 60 | word-count script, field `fold_words` (cookie and announcement windows closed) |
| 2 | A sentence fits on one line | 0 text of five words or more on two lines; no label cut by "…" | script, field `wrapped`; cuts seen on the capture |
| 3 | No word repeated in the rows | apart from the asset name, no word more than 3 times in a list's rows | script, `freq` mode on its `measures.json` |
| 4 | Side by side with its job's reference (section 2), same width | visible blocks or lists at most the reference's + 1; each gap named and argued in one line | a board of both captures, read by the independent reviewer |
| 5 | One focal point | one element in `xl` / `xxl` size, or one chart, dominates the first screen | reviewer, on the capture |
| 6 | One visual per trend card | every card showing a change has its sparkline, bar or meaning badge | reviewer, on the capture |
| 7 | No hidden page | every navigation page shows without a wallet (empty or at 0); every page within 2 clicks of Home | reviewer: capture without a wallet, clicks counted |
| 8 | Shortest path | Home to order sent: 4 gestures at most, scrolling included, on computer and phone | reviewer: the path played on the mock-up |
| 9 | Exact figure or nothing | no "≈", "≤", "not read", "Not available", nor a lone dash in a row before input | the mock-up's visible text searched for these strings (browser find, or `document.body.innerText`), lone dashes read on the capture; not the script's `texts`, which drops any text without a letter |

Order: 1, 2 and 3 by the script and 9 by the text search (one minute together), 4 to 8 by the independent reviewer.
The five-second test at 4/5, check 4 until 2026-12-17, left for section 4 row 1: one control in, one out (Vincent,
2026-12-17: « Livre de bout en bout sans me demander. Je ne valide que les maquettes, et seulement quand les testeurs
et le critique de design sont tous à 5/5. »). Lost with it: its beginner reader (the testers are traders) and its
five-second limit.

The word-count script lives in the reviews repository, not here:
`openinterests-reviews/bmad/ux-audit-2026-12-16/mesurer_mots.py` (`urls OUT name=<url or file://mock-up>` captures at
1280 and 400 px and writes `OUT/measures.json`; `freq OUT/measures.json` lists the most repeated words). It needs
Playwright, as in `~/.cache/openinterests/venv312`.

Where the numbers come from (first screen, 1280 px, foreign windows removed): Coinbase Advanced Markets about 83 words,
Hyperliquid Portfolio about 97, Hyperliquid Trade about 123; served on 2026-12-16, Home 129 and Markets 174, both 2/5 at
the five-second test.

## 4. Vincent's recurring feedback

Vincent, 2026-12-17: « à chaque fois, c'est les mêmes retours que je fais. Je suis obligé de le répéter. Est-ce que tu
peux t'améliorer ou apprendre de ça et changer les règles pour que ce soit automatique », then « est-ce que les trader
persona ont fait des reviews pour noter 5 sur 5 ? Ça doit être automatique, ça aussi ».

Every agent that designs, mocks up or reviews a screen reads this list before the first mock-up, and the mock-ups pass
it before he sees them. Rows marked **hook** are refused by the publication hook (`scripts/presentation_check.py`) on
a page asking him to validate screens, each finding named with its file and line; the others are judged by the design
critic and the testers, side by side with the reference captures.

| # | Check | His words, date | Run by |
|---|---|---|---|
| 1 | Two trader personas and a fresh design critic give 5/5 before he sees anything, measured on the blocking points the three share (a wish of one reader goes to the product manager); the page's box carries `data-check="testeurs"` with each name and its score, and « blocages communs aux trois : aucun » when one is below 5 | « il faut itérer jusqu'à avoir 5 sur 5 » (2026-12-16); « Ça doit être automatique, ça aussi » (2026-12-17); « oui j'accepte » to the shared blocking points (2026-12-17) | **hook** |
| 2 | Each visible label and behaviour checked against two reference apps, linked in the « preuves » line | « J'ai déjà mis dans les règles de vérifier les standards […] j'ai l'impression que tu le fais jamais » (2026-12-17) | **hook** (two links); critic (the labels, « won » among them, 2026-12-17) |
| 3 | No « · » used as a separator between values or labels | his remark on the pre-order review mock-ups (2026-12-17) | **hook** |
| 4 | No em dash anywhere | « le tiret cadratin (—) c'est ça qui doit dégager de partout et ne jamais apparaitre » (2026-12-01) | **hook** |
| 5 | No emoji in a page; only where he kept them (a Telegram message, the spotting Home's event), marked `data-emoji-kept` | « non pas les emojis c'est nul dans l'UI » (2026-12-16) | **hook** |
| 6 | No line saying nothing changed (« Ticket unchanged ») | his remark on the pre-order review mock-ups (2026-12-17) | **hook** (« unchanged ») |
| 7 | Copied from real captures of the reference apps (density, type, colour), not an invented layout | « ça fait très LLM. Est-ce que t'as regardé un peu les standards, les autres apps » (2026-12-17) | critic |
| 8 | No grey secondary text: only what reads in white stays | « virer tout ce qui est écrit en gris […] garder que ce qui est écrit en blanc » (2026-12-17) | critic |
| 9 | Little information: a fact shown only when it changes the decision | « ça fait quand même très beaucoup d'infos » (2026-12-17); « Pas trop de texte, trop complexe, pas d'effet PDF » (2026-12-16) | critic, section 3 checks 1 to 3 |
| 10 | Each market fact says its consequence for the order (against the direction, target hard to reach, invalidation badly placed), never a raw figure alone | « un truc que t'as mal vu qui joue contre le sens du trade […] ta target, elle va être difficile à prendre » (2026-12-17) | testers |
| 11 | No explanatory sentence in the interface; a risk note goes behind an ⓘ | « je ne veux jamais de petites phrases comme ça. C'est vraiment universel » (2026-11-30) | critic |
| 12 | Exact figure or nothing: no « ≈ », « ≤ » | « faut arrêter les « inférieurs ou égaux » ou « à peu près égaux » » (2026-11-30) | section 3 check 9 |
| 13 | Calm colours, colour only where it carries a decision | « éviter d'avoir un sapin de Noël avec toutes les couleurs du monde » (2026-12-14) | critic |
| 14 | Nothing he should see on a hidden page | « c'est une page cachée dans laquelle je n'irai jamais » (2026-12-16) | section 3 check 7 |
| 15 | Copywriting at its simplest: a label is the thing itself, no word its place already says (« December », not « Closed in December »; « 1–3 days », not « Held 1–3 days ») | « December plutôt que closed in December. Supprime le held. […] Il faut faire tjs au plus simple. A noter dans le copywriting » (2026-12-18) | critic |

A new remark he repeats joins this table with his words and date, and, when a tool can read it, the hook.
