# MVP 1 paper — the contract

*Versioned apart from the specification (technical plan revision 2,
2026-09-22, GO Vincent). UX contract: the validated Design canvas, version
14. Specification cells touched: `docs/MACHINE-V2.md` §2quater.3, two cells
qualified "in paper" (size of the driver table; fees of the `paper` mode).*

## 1 · What it is

An hourly pilot on the VPS turns `driver-ema-v1` into BTC signals, proposes
each one in Telegram through the existing approval registries, records every
decision, simulates every signal with ONE engine from two instants, follows
the paper positions until they close, and regenerates a static dashboard
read from the Mac through an SSH tunnel on `http://localhost:8787`. No key,
no capital, no order, no pull request per signal.

The strategy is **exploratory** and claims **no edge**: its results are
recorded, never evaluated.

## 2 · Pre-registration of the driver

`docs/machine/DRIVER.json` holds the parameters, committed on `main` before
the first paper run, with `exploratory: true` and `edge_claimed: false`.

    sha256(DRIVER.json) = c2da42d46afcacfc49feb10b00d327a66a54e626979662629f349ca6bbeccd06

A test holds the file, its hash and the code constants equal. Any change is
`driver-ema-v2`: new hash, the v1 journal closed and kept.

`model_version` on every simulation = sha256 of `DRIVER.json` and of the
engine constants (`paper/model.py`, `model_version`).

## 3 · Simulation (one engine, `paper/engine.py`)

| | rule |
|---|---|
| reference entry | close of the signal candle × (1 ± 0.04 %), adverse |
| recorded entry | mid (`allMids`) read by the pilot when it consumes the confirmed decision × (1 ± 0.04 %); the read is a recorded input (value, hour, source) |
| size and risk | 1 R = 10 $; stop distance = 2 % of the fill; size = 10 $ / distance, rounded down to 0.00001 BTC; recomputed at each starting instant |
| stop | intrabar on the low (long) or high (short); exit at the level × (1 ∓ 0.10 %); never moved |
| rule exit | opposite cross at a decision `H`; exit at the open of the candle starting at `H` × (1 ∓ 0.04 %) |
| same candle | the decision candle is checked for the stop first: the stop wins |
| starting candle | evaluated in full, including the part of the hour before a confirmation (pessimistic) |
| funding | recorded hourly `fundingHistory` rates, strictly after the start and up to the exit, `side × rate × entry notional` |
| fees | `userFees.userCrossRate` of the machine account, on the entry and exit notionals (taker) |
| arithmetic | `Decimal`, quantized at every boundary; every recorded number is a string |

**Fees, exactly.** The address is the machine account of the existing
configuration — the `account` of the committed mainnet canary plan
(`data/canary/mainnet/2026-09-22/CANARY-PLAN-mn2.json`), a public address —
copied alone into the paper environment: the pilot's environment holds no key, and it refuses to start
if it sees one. Each read records address, value, hour and source. An
execution is priced by a read of the SAME UTC day (the latest at or before
it, else the first later that day). No read that day: the simulation is
**incomplete** until one exists; a read of the next day is never back-dated.
A replay re-reads the recorded values and never the network.

## 4 · Decisions and identities

- A signal is valid 60 minutes, until the next decision. Approve then
  Confirm (within 60 seconds of Approve), or Reject with an optional reason
  (`Market context`, `Risk`, `Signal quality`, `Existing exposure`,
  `Unavailable`, `Other`) that never changes the strategy or its outcome.
- Approved, Rejected, Expired and Invalidated are never merged; an opposite
  cross before a decision invalidates the pending signal (the L4 proposer
  writes `invalidée`). Invalidated signals have no outcome.
- Every decided or expired signal gets a **reference simulation** from the
  signal instant; an approved signal also gets the **recorded paper trade**
  from the consumption of its confirmation. Delay impact = recorded R minus
  reference R, when both are closed and complete.
- Telegram and the dashboard carry the same L4 `intention_id`
  (`paper-ema-<n>-<UTC minute>`) and the same short id `#<n>`.
- The first press (Approve) is kept in the approval service's memory only,
  by the L4 rule; "approved but not confirmed" is therefore not derivable and
  such a signal simply expires.
- The confirmation instant shown is the instant the pilot consumed the
  decision (the pilot runs every minute).

## 5 · Missing data and pause

No new opening; open paper positions kept and shown as **Status unknown**; on
recovery the missed candles are evaluated in chronological order, stop first
on each; no exposure and no close is invented. A loud Telegram alert at the
third consecutive decision without data, repeated every six. Registries that
cannot be read pause the system: no proposal, no simulation, positions
neither evaluated nor closed, one loud alert.

## 6 · Isolation

- The pilot never writes `decisions.jsonl`: the approval service remains its
  single writer. The pilot writes `intentions.jsonl` (propose, expire,
  consume, local issue `non_envoyée`) under the registry's exclusive lock.
- Rejection reasons are written by the approval service, the single writer
  of `motifs.jsonl`.
- No consumer able to send a real order consumes a fiche whose network is
  `paper`: `ApprovedOrderRunner.envoyer` refuses it before any effect.
- The paper package imports no order transport, no wiring and no SDK.
- Journals live outside any git tree (the registry writer refuses one).

## 7 · Hors MVP 1

Embedded TradingView widget (the link suffices), a second strategy, failure
states produced by the engine (`Partially filled` and `Stop not confirmed`
are interface fixtures only), rejection-reason analysis, any real-time,
database, index or configuration, testnet, mainnet, key, capital.
