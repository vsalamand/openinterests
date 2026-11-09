# MVP 2 contract — addendum 1: dossier forms and the scenario demonstration

*Amends `MVP2-SPECIALIST-CONTRACT.md` §1.2, §1.3, §4, §6 and §7 for **the
`range-reclaim` family only** (sections 1 to 6), and the pilot's vocabulary
of §5 for every specialist (section 7). Proposed in the design session of
2026-09-25 with the mandate `MVP2-T2-MANDATE.md` (now `docs/history/machine/`). It is ratified with the
mandate, by one explicit approval of Vincent, before the pull request that
adds them is merged. It activates no
specialist and authorises no testnet or mainnet operation. Every other
family, Value Pullback included, keeps the contract's rules unchanged,
except for the vocabulary of section 7.*

## 1 · What the activation condition accepts today

`store.activation_refusal` refuses the activation of a version unless all
of the following hold:
- its file matches its fingerprint;
- its family's code version is the one it was built on;
- its family declares fixed exits only;
- it has a **typed** dossier bound to its fingerprint: the backtest summary
  of contract §7, including the mandatory fill setting.

## 2 · The dossier becomes a form per version

A version's dossier is one of two kinds. Both are always bound to the
version's fingerprint, and each carries its label wherever it is shown:

| Kind | Content | Label |
|---|---|---|
| `typed` | the existing typed summary (contract §7) | `Declared backtest · third-party tool` |
| `replay` | a reference to a **completed replay pass** that includes this version: the family's `evaluate()` and the product's outcome engine, over the candles and funding read once for the pass, with its provenance (mandate §4) | `Historical replay · product rules · simulated fills` |

The store holds this form for every family. No special case is written for
a family name.

## 3 · The activation condition, amended

The condition "a typed dossier bound to the fingerprint" becomes **"a
dossier bound to the fingerprint, of a kind listed in the family's
`DOSSIER_KINDS`"**. The other conditions of §1 are unchanged.

- `value-pullback` declares `DOSSIER_KINDS = ("typed",)`. Its policy is
  unchanged, Pine transcription and typed summary included.
- `range-reclaim` declares `DOSSIER_KINDS = ("replay", "typed")`. The
  replay is its normal path, and **the Pine transcription is optional**.

There is no performance threshold, no minimum number of trades and no
waiting period. A completed pass with zero trades satisfies the condition;
a pass whose read failed does not exist.

## 4 · The demonstration of `range-reclaim`

Contract §1.3 and the "send demo" operation of §6 ("the latest real setup
found in the candle history") become, for this family: **the fixed named
scenario** committed with the family, **run at the agent and version the
admin chose**, within the safety boundary of the mandate's §5:
- the scenario reader exists only in the demonstration network;
- the product pilot refuses a named scenario;
- the scenario supplies the candles, the historical reference price, the
  recorded funding, and the declared fee rate of each UTC day it spans;
- the current price, today's fees and the recent funding window never
  intervene.

The rest of §8 of the contract is unchanged: separate journal, `network:
demo`, `demo-` identifiers, no product journal line.

## 5 · Label of the historical result (§4)

For `range-reclaim`, the historical result shown in the specialist's detail
carries the label of its dossier kind (§2), never on the catalogue's first
level. A replay is a simulation, never a performance, and is never
presented as executable by the user.

## 6 · Scope

Sections 1 to 5 cover the `range-reclaim` family only. A future family
declares its own `DOSSIER_KINDS` in its own mandate, by a decision of
Vincent. Nothing here extends the replay path to another family by default.

## 7 · The pilot's vocabulary (contract §5), for every specialist

| Stage | Before | Now |
|---|---|---|
| a trade followed by the test bench | `Followed since 85 655 · 14:09` | `In progress since 85 655 · 14:09` |
| its end | `Ended · target reached · +$19.40` | unchanged |
| mainnet, later | `Opened` / `Closed` | unchanged, said **only after an observed opening** |
| demonstration | `DEMO` in the header | `DEMO`, plus `Scenario in progress` / `Scenario ended · <cause>`, with the historical setup's date stated apart from the message time |

`Followed` did not read clearly in Vincent's review of 2026-09-25;
`In progress` is a provisional label. No interface text explains the
simulation.
