# Profile › Capital and risk — framing of the page and of the capital rule (draft mandate)

*Draft by Fable, 2026-10-08, from Vincent's two decisions of the same day
(§1) and the facts Opus verified on `main` 881217af and on the VPS (§2).
Framing only: no code, no pull request, nothing deployed. GO received to
frame the page; NO GO to change the orders.*

## 1. Vincent's decisions (verbatim, 2026-10-08) — the frame

(a) The HIP-3 capital rule « replace $500 by the market's available capital »
is NOT validated. The account's risk base, re-read and dated at Confirm, is
separated from the margin usable to fund the order on the DEX concerned,
according to the account mode. If that capacity is missing, the plan stays
visible with an explicit order refusal. No automatic transfer, no size raised
to reach the minimum, no change to the trader before Vincent's decision on
this distinct rule.

(b) Profile › Capital and risk holds an amount the user ALLOCATES to the bot,
never presented as the Hyperliquid balance (read automatically). Three
distinct values: 1. Allocated capital (entered; caps the risk base);
2. Hyperliquid account value (read, dated, never typed); 3. Usable margin for
this order (read on the market concerned at Confirm). Recommended future
rule: risk on the smaller of allocated capital and real account value, then a
separate check that the margin funds the order; if not, the plan stays
visible with an explicit refusal. Changing the amount moves no funds and
recomputes no open position.

## 2. Today (verified by Opus, 2026-10-08)

- `capital.json` on the VPS = `{"reference_usd": "500", "set_at":
  "2026-09-29T18:51:36Z"}`, written by `record.write_capital` /
  `read_capital` (`momentum_breakout/record.py` ~l.460) from the admin form
  `POST /momentum/capital` (`src/openinterests/specialists/momentum_admin.py` l.359). Every
  plan sizes on it (`plans.py` l.117 / l.299; `testnet.size_at` 1 % at the
  limit, capped at capital ÷ limit, `MIN_NOTIONAL_USD` = 10 → « below the
  $10 minimum »). Pages show « $500 · set <date> » (`pages.py` l.441, l.501);
  the Strategy Editor reads it (`scripts/machine/strategy_editor.py` l.98).
- No Profile page: `ui.py` `TABS` = Screener, Positions, Journal,
  Performance, Strategies. The trader reads positions, orders and
  `clearinghouseState` on the main DEX only (`machine/hl_transport.py`
  `snapshot`, l.435); HIP-3 is not wired.
- Testnet account: accountValue 90.60 USDC, withdrawable 90.60 on the main
  perp DEX; `activeAssetData` on `xyz:AMD` (HIP-3, dex « xyz ») reads
  availableToTrade 0.0 and `clearinghouseState` with `"dex":"xyz"` reads
  accountValue 0 → balances are SEPARATE per DEX on this account today.
- PR #806 (draft, `stop`, CI green, NOT merged): isolated margin per new
  position, smallest whole leverage covered by the free margin
  (`withdrawable` × 0.98), safety distance, read-back, post-fill check. Waits
  for Vincent's GO after the Testnet campaign bilan (2026-10-09 18:00 UTC).
  Its free-margin read is main-DEX only (no `dex` parameter).
- GO-pinned modules (`campaign.MODULES` = testnet, trader, campaign,
  intention, follow, record, telegram + `machine/*`) do not change before
  Vincent's decision. `record.py` is pinned: the profile store lives in a NEW
  module, not in `record.py`.

### 2.1 The account mode, as Hyperliquid documents it (checked 2026-10-08)

- Info endpoint (hyperliquid.gitbook.io, « Info endpoint »): `{"type":
  "userAbstraction", "user": …}` answers `"unifiedAccount" |
  "portfolioMargin" | "disabled" | "default" | "dexAbstraction"`;
  `{"type": "userDexAbstraction", "user": …}` answers `true | false`. The
  docs give the values, NOT their semantics.
- Perpetuals page: `clearinghouseState`, `meta`, `metaAndAssetCtxs` take an
  optional `dex` (empty string = the first perp DEX); the response carries
  `marginSummary.accountValue` and `withdrawable`. « Under unified account or
  portfolio margin, use spot balances endpoint instead for trading account
  balance across spot and perps » — the spot page confirms
  `spotClearinghouseState` is « the source of truth » in those modes.
- Exchange endpoint: `sendAsset` / `agentSendAsset` move collateral between
  perp DEXs (`sourceDex`, `destinationDex`); `usdClassTransfer` spot ↔ perp.
  The bot NEVER calls them (decision (a)). HIP-3 page: each DEX has
  « independent margining ».
- Not verifiable in the docs: whether `dexAbstraction` makes a per-DEX
  `withdrawable` read reflect the main balance. The design below holds in
  both cases because the margin check always reads the DEX of the market.

## 3. The three values — definition, source, date

| # | Name on screen | Source | Dated by | Never |
|---|---|---|---|---|
| 1 | **Allocated capital** | typed in Profile, stored in `profile.json` `{"allocated_usd", "set_at"}` | `set_at` | moves funds, resizes an open position, is shown as a balance |
| 2 | **Account value** | `clearinghouseState` (dex "") `marginSummary.accountValue`; in `unifiedAccount` / `portfolioMargin`, `spotClearinghouseState` total of the collateral token | time of the read (« read <date>, <n> min ago ») | typed, defaulted to 0 |
| 3 | **Usable margin for this order** | `clearinghouseState` with `dex` = the market's DEX, `withdrawable` × 0.98 (PR #806's reading, given the `dex`) | the Confirm instant | read on another DEX than the order's |

Beside them, read-only: **Account mode** (`userAbstraction`, with
`userDexAbstraction`), and until the switch (§6) **Reference capital in use —
$500 · set 2026-09-29** (today's `capital.json`), named so the reader sees it
is NOT the allocated capital.

**Risk base** (FUTURE rule, labelled so on the page until Vincent's decision):
`min(allocated capital, account value)`, the account value re-read and dated
at Confirm; the plan's size derives from it exactly as it derives from the
reference capital today (1 % at the limit, rounded down, capped at
base ÷ limit, $10 minimum). Then, SEPARATELY, the margin check: the order is
sent only if usable margin on the market's DEX ≥ the position's initial
margin at the chosen leverage (#806). A missing margin never changes the
size.

## 4. The page's states

- No allocated capital yet → « Allocated capital: not set » ; the risk base
  line says « waiting for an allocated capital » (never a default).
- Account unreadable (network, error, unexpected shape) → « Account value:
  unknown · last read <date> » — **never 0**, and the risk base reads
  « unknown ». `UNKNOWN` is never `FLAT`.
- Allocated > account value → stated: « Allocated capital $A exceeds the
  account value $V — the risk base is $V (future rule) ».
- Allocated ≤ account value → « Risk base $A (allocated) ».
- Mode unreadable → « Account mode: unknown »; the page still renders.
- The usable margin is shown per market ONLY where an order is prepared
  (Confirm screen and the card), never as a profile figure: it is a
  per-DEX, per-instant number.

## 5. What plans and the Telegram card say

- Today: « Risk at stop: 1 % of reference capital · 1R $5.00 » (`pages.py`
  l.828 / l.1070, `telegram.py` l.107). Unchanged by lot 1.
- After the switch: « Risk base $X = min(allocated $A, account value $V,
  read <time>) · 1R $0.01·X ». The three words « Risk base » replace
  « reference capital » everywhere at once (family, not field).
- Usable-margin refusal, at Confirm and on the card, verbatim:
  **« Not enough usable margin on <DEX> to fund this order ($M usable,
  $N needed) — the plan stays visible. »** The plan keeps its status, no
  transfer is proposed, the size is not raised to reach the $10 minimum, no
  retry timer. The refusal is noted in the journal like any other refusal.

## 6. What changes now vs what waits for a GO

**Lot 1 — now (GO (b) « frame the page »; nothing economic changes):**
1. `momentum_breakout/profile.py` (new, NOT pinned): `write_profile` /
   `read_profile`, same atomic shape as `capital.json`; positive amount,
   `set_at`; plus the account read (`account_value`, `mode`) with the
   `unknown` outcome. ≈ 60 lines + tests ≈ 60.
2. The page **Profile › Capital and risk**, reached from the **account menu**,
   never a main tab (Vincent, 2026-10-08): the network label at the top right
   of every page (« Testnet ») becomes the account button, opening a short
   menu whose entry is « Capital and risk » (`ui.py` `shell`, `pages.py`
   `page_profile`, rendered with the Screener; form handled where
   `/momentum/capital` is, `src/openinterests/specialists/momentum_admin.py`,
   not pinned): the three values of §3, the states of §4, « Reference
   capital in use » read-only. The allocated capital is stored and
   displayed, **not read by `plans.py`**, and the page says so in one line
   at its top, as long as it is true: « This amount does not act on orders
   yet: plans and orders are sized on the reference capital ($500) until the
   switch Vincent decides. » ≈ 120 lines + tests ≈ 60. One branch, one PR,
   target ≤ 300 lines, refusal at 450. The account button changes the top
   bar of every dashboard page: every pinned page's fingerprint moves,
   proposed in `CANDIDATE.json`; `VALIDATED.json` only after Vincent's
   visual validation at the checkpoint. The admin form `/momentum/capital`
   stays until the switch.
3. Deploy by `deploy/update.sh` under the autonomy rule (page only; no
   service restart needed: static render at the next scan).

**Lot 2 — waits for Vincent's GO and an explicit checkpoint, after #806 and
the bilan of 2026-10-09 (§7.2):** switch sizing from `capital.json` to the
risk base (`plans.py`, `testnet.size_at`, the editor's `capital` read, the
admin form retired); the trader's usable-margin refusal reusing #806's
`_isolate` read with the market's `dex`; the « Risk base » wording in pages
and card. **If the account value or the usable margin cannot be read, no
order leaves.** **Before sending, Confirm shows the size and the risk
recomputed** on the risk base read then, dated; the plan keeps its own
dated estimate, never rewritten. Pinned modules → a mutation pass on
the defect (testnet level), the digest re-pinned, never during an open
campaign.

**Lot 3 — separate build, after lot 2:** HIP-3 wiring (positions, orders,
fills and margin reads with `dex`; `sz_decimals` per DEX). Out of this
mandate.

**Checkpoint, single:** lot 1 on real screens — the Profile page on the VPS
reading the real Testnet account (90.60 USDC, mode as returned by
`userAbstraction`), the three states of §4 provoked (not set / set above /
set below the account value), the `unknown` state shown by a cut read.
Vincent judges the labels there; the Skill `checkpoint` is the only door to
anything beyond display.

## 7. Vincent's decisions (2026-10-08)

1. **The rule.** The future risk base is the smaller of the capital allocated
   to the bot and the account's real value, re-read and dated at Confirm. The
   usable margin on the market stays a separate funding check. If the account
   or its capacity cannot be read, no order leaves. Before sending, Confirm
   shows the recomputed size and risk; the plan keeps its dated estimate.
2. **The moment.** The sizing switch and the margin refusal come together,
   after #806 and the bilan of 2026-10-09, with Vincent's GO and an explicit
   checkpoint. No change to orders during the campaign.
3. **The place.** Profile › Capital and risk, reached from the account menu,
   not a sixth main tab. While the amount typed does not act on orders, the
   page says so plainly. The old admin form stays until the switch.

Nothing else is left open: lot 1 (the page, display only) may be built; lot
2 waits for the GO of §7.2.
