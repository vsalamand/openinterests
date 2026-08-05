# OpenInterests — Product Requirements Document (PRD)

> **STATUS: FOUNDING DOCUMENT — SUPERSEDED (2026-08-05, Vincent's call).**
> This v0.3 (2026-07-16) is the archive of what the project set out to be;
> it is deliberately NOT kept in sync. The living record is:
> **CLAUDE.md** (every product decision, dated, with Vincent's arbitrage) +
> **docs/VALIDATION-intraday.md / ROUND-1-HYPOTHESES.md / SHADOW-CARDS.md**
> (pre-registered measurement protocols) + **docs/WEEKLY-REVIEW.md**.
> Where this document and those disagree, those win. Major divergences
> since v0.3: the 1–5 read rating (§6) is retired (judge + multi-AI panel +
> setup cards replaced it); the X/thread output path never shipped; the
> product is TWO dated briefs (Swing Mon/Thu + Day Trade weekdays 13:00
> UTC), BTC+ETH, on Telegram only; the falsifiability layer (hashed setup
> cards, shadow control cohort, pre-registered rounds) and the
> agent-is-the-learner model post-date this document entirely.
> **PRD v1 rewrite is scheduled at the round-1 verdict boundary**, when the
> spec-first cycle resumes (selection-policy v2, executor app).

> A configurable market-read engine. It researches market data, hands it to a
> "trader copywriter" that writes a market read, and delivers that read in whatever
> format the moment calls for — a post, a thread, an email, a script — with a hard rule
> that **every number in the read is backed by a piece of data the tool actually pulled**,
> and **no personal bias or prediction** creeps in. Nothing about the asset, the analytical
> angle, or the output format is hardcoded; all three are settings you choose per run.

## Document Information

**Author:** Vincent
**Date:** 2026-07-16
**Status:** Draft v0.3 — personal tool, validate-by-use — all open questions resolved

### Change Log

| Version | Date       | Author  | Change Description                                                                 |
|---------|------------|---------|-----------------------------------------------------------------------------------|
| 0.1     | 2026-07-16 | Vincent | Initial draft                                                                     |
| 0.2     | 2026-07-16 | Vincent | Review comments: quality-first metrics; user-not-writer persona; no personal brand; cadence as a variable; "external reads are biased/scattered" pain; visuals feature |
| 0.3     | 2026-07-16 | Vincent | Defined the read rating (Worth-reading / Trust / Held-up → ratings.jsonl); resolved the X path (draft thread, in-tool approval, no auto-post) and asset-seam (BTC-only, documented interface); all open questions closed |

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Target Users & Personas](#3-target-users--personas)
4. [Strategic Context](#4-strategic-context)
5. [Solution Overview](#5-solution-overview)
6. [Success Metrics](#6-success-metrics)
7. [User Stories & Requirements](#7-user-stories--requirements)
8. [Out of Scope](#8-out-of-scope)
9. [Dependencies & Risks](#9-dependencies--risks)
10. [Open Questions](#10-open-questions)
11. [PRD Self-Assessment](#prd-self-assessment)

---

## Key Terms (used throughout this document)

So this PRD reads on its own, here is the vocabulary it relies on:

- **Market read (or "read"):** A short piece of writing that explains what a market is
  doing right now and who currently holds the advantage — the story of the session —
  written so a trader can absorb it in under a minute. It is descriptive, not advice, and
  carries no personal opinion.
- **Trader copywriter:** The part of the tool that turns raw market data into that read.
  It is an AI writing step working from a fixed vocabulary and strict rules. **Vincent does
  not write the read — the tool does; Vincent uses and reviews it.**
- **Facts file:** A single structured data file (JSON) produced each run that holds every
  metric, level, and derived number the read is allowed to use. The read is a *view* over
  this file. **Rule: if a number is not in the facts file, it may not appear in the read.**
- **Blocking check (the "lint"):** An automated review that runs before anything is
  released and **refuses to release** a read that breaks a rule — for example, a number
  with no matching entry in the facts file, undefined jargon, a missing time reference, or
  language that predicts or editorializes. It blocks; it does not merely warn.
- **Lens:** The analytical angle the read is written through. This project's first lens is
  **auction market theory** — reading price as an ongoing auction where a market is either
  accepting or rejecting value at given price areas. The read's narrative backbone comes
  from the chosen lens.
- **Controlled vocabulary:** A fixed, versioned list of approved domain terms and their
  meanings. Words outside the list are flagged for human review rather than improvised, so
  the writing stays consistent and precise over time.
- **Renderer:** A component that takes one read and produces one output format (an X post,
  an email, etc.). Different renderers, same read.
- **Cadence:** *When* a read is produced — a configurable variable. The default is a daily
  brief before the Asia session; it can also run per trading session, or as a weekly
  planning brief.

---

## 1. Executive Summary

We're building **OpenInterests**, a configurable market-read engine, for **Vincent, a
trader whose core need is a fast, reliable, disciplined read of the market for his own
decisions — and who may also distribute that read to an audience, but never under his own
name or as a personal trading-content brand**, to solve the problem that **reading the
market correctly and with discipline is hard: the data and tools needed are scattered
across many separate sources, and the obvious fallback — reading other people's analysis —
fails too, because online market commentary is scattered, inconsistently formatted, hard
to access, and shot through with personal bias. And even once a trustworthy read exists,
getting it into the right format for a given channel is slow and lossy — each manual
rewrite risks dropping the very discipline that made the read trustworthy.** OpenInterests
researches the data once, in one place, writes one disciplined, bias-free read, and can
deliver it in any format — starting with X — **which will result in Vincent having a read
he finds accurate and genuinely worth reading, produced reliably on a daily cadence, with
every number backed by data he can verify.**

**One-sentence test:** *Research once, write one disciplined read, deliver it anywhere —
asset, angle, and format are settings, not code.*

The defining design choice is that the three things most tools bake in — **which asset**,
**which analytical angle**, and **which output format** — are all **configuration** here
(plus a configurable **cadence**). The first release wires up one concrete path (Bitcoin,
the auction-market angle, a daily X-ready brief) and proves that each of those is a real
setting that could be changed, not a hardcoded assumption.

🔶 **Assumption:** A single disciplined read can be produced once and then re-shaped into
very different formats (a long brief, a short post) without losing accuracy or voice. This
is the central bet of the project — see §5 and §9.

---

## 2. Problem Statement

### Who Has This Problem?

Vincent — a discretionary trader whose central need is a fast, reliable read of the market
for his own decisions each session. Secondarily, when a read is worth sharing, he wants a
way to distribute it to an audience (starting with X) — but **not** under his own name and
**not** as a personal trading-content brand. He is willing to do the setup work; what slows
him down is assembling a correct picture in the first place, and later turning a good read
into something shippable without a manual rewrite.

### What Is the Problem?

The pains stack, in the order the work actually happens:

1. **Reading the market correctly is hard because the inputs are scattered.** The data and
   tools needed to read a market — price structure, positioning, funding, open interest,
   options, on-chain supply, flows, macro context — live across many separate sources,
   dashboards, and one-off scripts. Pulling them together into a single coherent picture
   every session is slow and error-prone: it's easy to miss something that matters, or to
   let a blind spot quietly bias the read. The raw work of *seeing the whole board at once*
   is itself a barrier, before a single word is written.

2. **The obvious fallback — reading someone else's analysis — fails too.** Good market
   reads are hard to find online. On crypto Twitter, people do share analysis, but it is
   scattered, has no consistent format, is hard to access when you need it, and **almost
   always carries personal bias**. So "just read what someone else posted" is not a
   reliable substitute for a disciplined read of your own.

3. **A sloppy read is worse than no read.** A market read that isn't disciplined —
   numbers that can't be checked, predictions dressed up as analysis, a personal opinion
   steering the conclusion, inconsistent language — doesn't just waste time; it installs a
   *wrong mental picture* that leads to bad decisions. So any read has to clear a high bar:
   every claim backed by data, no predictions, no bias, consistent vocabulary.

4. **A good read can't travel.** Once a disciplined read exists, it is typically locked to
   one asset, one analytical angle, and one output format. Serving a different asset,
   writing from a different angle, or posting to a different channel means rewriting it by
   hand — slow, lossy, and prone to drifting off-voice and quietly dropping the discipline
   from pain #3.

The net effect: getting to a trustworthy read is expensive *up front* (scattered inputs,
no good ready-made substitute) and the read is expensive to reuse *afterward* (locked
format). A lot of good analysis never gets made, and what does risks being a degraded copy.

### Why Is It Painful?

- **User impact:** Every session starts with the slog of gathering and reconciling data
  from many scattered places just to see the whole board — the point where something
  important is most easily missed — with no trustworthy shortcut, because the analysis
  floating around online is biased and inconsistent. Then, at the other end, reusing a good
  read across assets, angles, or channels means manual rewriting. The friction on both ends
  caps how often, and how reliably, Vincent gets a read he can actually trust.
- **Downstream impact:** Distributing a read to an audience (X first) is only worth doing
  if the shared read keeps the same discipline — checkable, bias-free — as the private one.
  Manual rewriting is exactly where that discipline leaks. Without a tool that carries the
  discipline all the way to the output, distribution is either slow or risky.

### Evidence

- 🔶 **Assumption:** Assembling scattered inputs, and the lack of a trustworthy ready-made
  read online, are the binding constraints on how reliably Vincent gets a good read. Drawn
  from Vincent's own workflow, not yet from logged data.
- 🔵 **Open Question:** How much of each session goes to gathering/reconciling data today,
  and how often is something missed? No baseline logged yet.
- 🔵 **Open Question:** How often does a manually-rewritten read actually drop a fact or a
  guardrail versus the original? Not currently measured.

---

## 3. Target Users & Personas

### Primary Persona

- **Name:** Vincent
- **Role:** Discretionary crypto trader. He is the **user** of the service and its
  **reviewer/validator** — **the tool gathers the data and writes the read; Vincent does
  not write it.** He judges whether the read works *for him* first; only once it does could
  it work for anyone else. There is no team.
- **Context:** Technical enough to run and build the pipeline himself. Keeps data costs
  near zero using free, public market-data sources. Cares more about the read being
  *correct, unbiased, and consistent* than about producing a high volume of content.
- **Goals:**
  1. Get a fast, correct, trustworthy read of the market each session — this is the core need.
  2. When a read is worth sharing, distribute it to an audience (X first) through a channel
     **not tied to his personal identity**, without paying a manual-rewrite tax.
  3. Over time, point the same engine at other assets and other analytical angles without
     rebuilding it.
- **Pain points:** (a) assembling a correct picture from scattered data is slow and
  error-prone; (b) the ready-made alternative — others' online analysis — is biased,
  scattered, and inconsistent; (c) a good read is locked to one asset, angle, and format,
  so reuse means a manual rewrite that erodes the discipline.
- **Current behaviour:** Gathers data and reads the market by hand, leaning on his own
  effort plus scattered, bias-prone external commentary; any reuse across formats or assets
  is manual and therefore rare.

### Secondary Personas

- 🔵 **Open Question / future:** A *public reader* — the eventual audience for distributed
  reads (Vincent's note: "before it can work for others"). Out of scope for the first,
  validate-by-use release, but the design keeps the read format-independent so this reader
  can be served later without a rebuild. A simpler, beginner-friendly version of the read
  is a plausible future need, not a target now.

### Jobs-to-Be-Done

- **Functional job:** *"Get everything I need to read the market pulled into one place and
  turned into one trustworthy read I can rely on — without me having to gather it or write
  it by hand, without any bias, and without losing the rule that every number is backed by
  data I can verify — then, when useful, get it into the exact format I need to share."*
- **Emotional job:** Confidence that the read is *right* and *unbiased*, so he can rely on
  it for his own decisions — and, when a read is distributed, trust that it stands on its
  own evidence without his name behind it.
- **Social job:** Deliberately none. Vincent does **not** want to be personified as a
  publisher of trading content or to build a personal brand around it. If a read reaches an
  audience, it does so on its own merits, unattached to his identity.

🔶 **Assumption:** OpenInterests's core value is producing a read that is **accurate,
unbiased, and genuinely worth reading**, assembled from otherwise-scattered inputs — that
is the central job. Configurability (asset, angle, format, cadence) is what keeps that read
reusable and shareable without loss. Personal publishing — Vincent as a named creator — is
explicitly *not* part of the value.

---

## 4. Strategic Context

### Business Goals

This is a **personal tool at the validate-by-use stage.** There is no revenue goal yet.
Its strategic purpose is:

1. **Prove the disciplined-read idea on one real path** that Vincent uses himself
   (Bitcoin → auction-market angle → daily brief), so the approach is validated by daily
   use before any external audience or business model is considered.
2. **Deliver good, accurate market analysis whose quality can be *measured* over time.**
   The point of the discipline (checkable numbers, no bias, no prediction) is that the
   read's accuracy can be tracked run over run, not just asserted — turning "is this any
   good?" into something with evidence behind it.
3. **Lay the groundwork for later reach — without a personal brand.** Distributing
   disciplined reads through a channel (X first) that is *not* attached to Vincent's
   identity could, if it works, become the foundation of an audience. That future is only
   reachable if the tool can deliver reads in native channel formats without the
   manual-rewrite tax — which is exactly what this project builds.

### Market Opportunity

- 🔵 **Open Question:** Market sizing (how many traders would want this) is **not relevant
  at the personal-tool stage** and is intentionally left unquantified. It becomes worth
  estimating only if the read proves valuable and a broader product is considered.

### Competitive Landscape

- **The alternatives Vincent uses today:** (a) doing it by hand — gather, read, then
  rewrite per format; and (b) reading others' analysis online. Both fail him: (a) is slow
  and locks the read to one shape; (b) is scattered, inconsistently formatted, and biased.
- 🔶 **Assumption:** Plenty of market-commentary tools and social feeds exist, but none
  combine (a) a *hard, automated* rule that every number is verifiable and no bias/
  prediction slips in, with (b) one format-independent read that renders into many
  channels. This bias-free, checkable discipline is the core differentiator. Not
  researched; flagged as an unvalidated belief.

### Why Now?

Vincent has already validated the hard part — the editorial discipline (checkable
numbers, no predictions, no bias, a consistent controlled vocabulary, an automated blocking
check) — in an earlier, narrower prototype that handled a single asset in a single format.
Because those rules are now proven to work, it is safe to generalize them into a
configurable engine. Generalizing before the discipline was proven would have meant
building flexibility on top of an unproven foundation.

🔶 **Assumption:** The discipline proven in the narrow prototype transfers intact to a
configurable, multi-format engine. This is restated as the project's central risk in §9.

---

## 5. Solution Overview

### Solution Description

OpenInterests runs a five-stage pipeline. The key idea is a clean split between **facts**,
**the read**, and **the output format** — so each can vary independently.

```
  ┌─ asset setting ─┐     ┌─ lens setting ─┐              ┌─ channel setting ─┐
  │                 │     │                │              │                   │
  ▼                 ▼     ▼                ▼              ▼                   ▼
data adapters ─► FACTS FILE ─► trader copywriter ─► READ ─► renderers ─► output(s)
(pull market      (every        (writes the         (format-   (one per        (an X-ready
 data; Bitcoin     number the    read from the        free      format)          brief today;
 wired first)      read may use, chosen lens's        read +                     email, thread,
 + simple          incl. chart   vocabulary;          simple                     etc. later)
 visuals)          data)         no bias)             visuals)         │
                                        │                              │
                                        └──── blocking check runs on the read ────┘
                                              and again on every rendered output
                          ( cadence: daily pre-Asia by default; per-session; weekly — a setting )
```

Stage by stage:

1. **Data adapters** pull market data from many separate free, public sources and
   consolidate it into one **facts file** — a single structured file holding every metric
   and level the read is permitted to cite. This stage is what directly answers the
   "scattered inputs" pain (§2, pain #1): the whole board is gathered in one place, once
   per run, so nothing has to be hunted down by hand. *Which* asset's data gets pulled is a
   **setting** (Bitcoin is the only one wired up at first, but the adapter is built behind
   an interface so another asset is a new adapter + a setting change, not a rewrite).

2. The **trader copywriter** reads the facts file and writes the **read**, using the
   vocabulary and narrative backbone of the selected **lens** — descriptively and without
   personal bias or prediction. The auction-market lens is the only one at first, but the
   lens is a **setting**, chosen at run time.

3. The output of the copywriter is a **read**: a structured but *format-free*
   representation of the market story — the narrative, each claim tied to the fact that
   backs it, the key price levels, the conditions that would invalidate the read, and
   **specs for simple visuals** (see Key Features). It carries no layout or channel-specific
   shaping.

4. **Renderers** turn that one read into concrete outputs. The first release ships an **X
   renderer** (a daily X-ready brief). Email, LinkedIn, and short-video-script renderers are
   later additions that reuse the *same* read.

5. The **blocking check** runs on the read *and* on every rendered output, and refuses to
   release anything that violates a rule — most importantly, **no number in any output may
   exist that is not in the facts file, and no bias or prediction may creep in.** The
   discipline is enforced all the way to the channel, not just in the middle.

The relationship is layered: the **facts file** is the single source of truth for numbers,
the **read** is the single source of truth for the narrative, and **renderers** are just
views. One source, many views — at two levels. *When* it all runs is the **cadence**
setting (default: a daily brief before the Asia session; optionally per-session or a weekly
planning brief).

### Key Features

- **The read (format-free intermediate):** the core artifact — one disciplined, bias-free,
  check-passing representation of the market story that any renderer can consume.
- **Simple visuals & charts:** lightweight visuals generated **from the facts file** (so
  they inherit the no-unbacked-numbers rule) and carried in the read, making the data
  easier to take in at a glance. Every renderer can include them.
- **Asset setting + adapter interface:** points the data stage at an instrument via a
  setting and a pluggable adapter (Bitcoin adapter shipped; the interface is what proves
  another asset would be additive, not a fork).
- **Lens setting:** selects the analytical angle and its controlled vocabulary
  (auction-market angle shipped as the first and only lens).
- **Cadence setting:** default daily brief before the Asia session; optionally per-session
  or a weekly planning brief.
- **X renderer:** turns a read into a native **X-ready draft thread** (standard character
  limits, no premium long-post dependency; not auto-posted) while keeping the verifiable-
  numbers and no-bias rules intact.
- **In-tool approval gate:** nothing is marked ready-to-post until Vincent approves it in
  the CLI. Release 1 produces a draft he posts by hand — no X API integration.
- **Blocking check, enforced end-to-end:** the automated pre-release review runs on the
  read and on each rendered output; it can stop a release. It is never downgraded to a
  warning just to get something out the door.
- **Honest "quiet day" behaviour:** when little has meaningfully changed since the last
  read, the tool produces a short, explicit read rather than manufacturing drama. This
  behaviour lives in the read and therefore carries into every format.

### User Flows

1. Vincent (or a schedule) starts a run with settings: asset = Bitcoin, lens =
   auction-market, channels = [X], cadence = daily pre-Asia.
2. Data adapters refresh the Bitcoin facts file (including data for simple visuals).
3. The trader copywriter writes the read from the facts file; the blocking check runs — a
   violation stops the run.
4. The X renderer produces an **X-ready draft thread** from the read; the blocking check
   runs again on that output.
5. Vincent reviews it — judging accuracy and whether it's worth reading, and giving the
   rating — then **approves it in-tool**. Only after approval is it marked ready; Vincent
   posts it to X **by hand** (no auto-post in release 1).

🔶 **Assumption:** One read schema can carry enough structure to render *both* a long,
brief-style output *and* a short X post without a lossy squeeze. If a channel needs special
shaping, the **renderer** absorbs it — the read stays neutral. (Design constraint; see the
§9 risk.)

### Build Order — ✅ confirmed with Vincent

The agreed sequence: (1) define the read schema and build one renderer that reproduces a
full long-form brief, to prove the read loses nothing against a known-good output; then
(2) add the X renderer; then (3) formalize the asset and lens settings. This puts the
riskiest bet (that the read abstraction works) first and cheapest.

---

## 6. Success Metrics

> **Priority order (per Vincent):** quality comes first. A read that is accurate and worth
> reading is the point; usage and distribution follow from that, and personal publishing is
> never a goal.

### Primary Metric — *Quality of the read* (accurate and worth reading)

Captured by a lightweight **daily read rating** — three 1–5 scores, prompted by the tool
and appended to `data/ratings.jsonl` so the trend is measurable over time (ties to §4
goal #2). Accuracy is split across two moments because it is partly retrospective:

| When | Score (1–5) | Question |
|---|---|---|
| **At read-time** (~15s) | **Worth reading** | Would I act on this — does it change or confirm what I'd do? |
| **At read-time** | **Trust** | Does every claim look backed, with no bias and no prediction? *(first-impression accuracy)* |
| **Next run** (~10s) | **Held up** | Did the previous read's levels / invalidations actually play out? *(claim survival — the real accuracy signal)* |

- **"Worth reading" = decision-usefulness.** Per Vincent, the test is *"I'd act on it"* — a
  read scores high when it changes or confirms what he'd do, not merely when it's
  interesting to read.
- **Capture:** the tool **prompts for Worth-reading + Trust in the CLI immediately after
  producing the read**, and for **Held-up on the previous read at the start of the next
  run**; all three are logged to `data/ratings.jsonl` (date, run id, asset, cadence, the
  three scores, optional one-line note).
- **Current:** 🔵 no baseline; the tool and rating log don't exist yet.
- **Target:** 🔶 **Worth-reading ≥4 AND Trust ≥4 on ≥80% of runs; Held-up ≥4 on ≥80%**,
  measured over a rolling 2-week window.
- **Timeline:** rating logged from the first release; first read at 2 weeks, firm at 4.

### Secondary Metric — *Adoption & cadence* (the validate-by-use signal)

- **Metric:** Vincent generates and uses a read on the intended cadence — **default a daily
  brief before the Asia session** — without falling back to gathering data and writing by
  hand. (Any distribution is identity-agnostic, never under his name.)
- **Current:** 🔵 ~0; the tool doesn't exist yet.
- **Target:** 🔶 **daily to start** (allowing for vacations). Cadence is a setting, so this
  extends to per-session briefs and a weekly planning brief later.
- **Timeline:** Measured over the first 4 weeks after the first release is live.

### Guardrail Metrics — *Flexibility must not dilute discipline*

- **No unbacked numbers — 100%:** every number in every output must exist in the facts
  file. Adding formats must **not** regress this. It is the invariant the whole project is
  forbidden to break.
- **No bias, no prediction:** reads stay descriptive and evidence-backed — the very thing
  that separates them from the biased commentary in §2, pain #2.
- **The blocking check stays blocking:** it may never be softened to a warning to ship a
  new channel.
- 🔶 **Assumption:** Read *quality* (story-first, descriptive, unbiased) does not degrade
  when the same read is compressed to X length. This needs to be watched explicitly.

---

## 7. User Stories & Requirements

### Epic Hypothesis

> We believe that building an engine that gathers scattered market data into one place and
> produces one format-free, disciplined, **bias-free** read — then renders it into
> channel-native outputs — will give Vincent a read he finds **accurate and worth reading**,
> reliably, on a daily cadence (the primary metric) **because** the value of a good read
> today is capped on both ends: by how expensive it is to *assemble* correctly from
> scattered inputs (with no trustworthy ready-made substitute online), and by how expensive
> it is to *reuse* across assets, angles, and formats. We'll measure success by read quality
> (claim survival + Vincent's "worth reading" rating), with daily adoption as the
> validate-by-use signal and the discipline rules as guardrails.

### User Stories

**Story 1: Produce a format-free read**
As Vincent, I want the trader copywriter to produce a structured read (narrative + each
claim tied to its supporting fact + key levels + invalidation conditions + visual specs)
from the facts file, so that one validated read can feed any renderer.

**Acceptance Criteria:**
- [ ] A read is produced from a given facts file.
- [ ] Every claim in the read references the fact(s) that back it.
- [ ] Every number, level, and time reference in the read exists in the facts file.
- [ ] The read is descriptive — no prediction, no personal opinion/bias.
- [ ] The blocking check runs on the read and fails the run on any violation.
- [ ] The read contains no channel-specific layout or formatting.

**Story 2: Render a read to a daily X draft thread**
As Vincent, I want a renderer that turns a read into a native X-ready **draft thread** and
lets me approve it before posting, so I can share it by hand without rewriting.

**Acceptance Criteria:**
- [ ] Given a read, the renderer produces a **thread** (multiple linked posts), not one
      cramped post.
- [ ] Each post respects X's standard character limit; the thread splits cleanly (no
      premium long-post dependency).
- [ ] No number appears in the output that is not in the facts file; no bias/prediction.
- [ ] The blocking check runs on the rendered output and blocks on any violation.
- [ ] Output keeps the story-first, descriptive voice.
- [ ] The draft is **not auto-posted**; it is presented for Vincent's in-tool approval and
      marked ready only once approved. Vincent posts it to X manually.

**Story 3: Prove the read against a known-good long-form output**
As Vincent, I want a long-form (brief-style) renderer built off the same read, so I can
confirm the read loses nothing compared to a full write-up.

**Acceptance Criteria:**
- [ ] A long-form renderer consumes the read and produces a full brief.
- [ ] The result is content-equivalent to a carefully hand-written brief for the same day.
- [ ] Any information the read cannot express is logged as a read-schema requirement.

**Story 4: Simple visuals from the facts file**
As Vincent, I want the read to include simple charts/visuals generated from the facts file,
so the data is easier to take in and every renderer can show them.

**Acceptance Criteria:**
- [ ] Visual specs are part of the read, derived only from facts-file data.
- [ ] No visual can display a number absent from the facts file.
- [ ] At least one renderer displays the visuals; renderers that can't fall back gracefully.

**Story 5: Make the asset a setting (proven by Bitcoin)**
As Vincent, I want the Bitcoin pipeline to run through an explicit asset setting and a
pluggable data-adapter interface, so that adding another asset later is a setting plus an
adapter, not a rewrite.

**Acceptance Criteria:**
- [ ] Bitcoin runs via an asset setting that names its data adapters.
- [ ] The facts-file structure is asset-neutral (no Bitcoin-only fields baked into the core).
- [ ] A documented adapter interface exists, with the Bitcoin adapter as its reference.
- [ ] Bitcoin-only for release 1; the seam is proven by the documented interface + the
      asset-neutral facts file, not by a second asset (resolved — see §8).

**Story 6: Make the lens and cadence settings**
As Vincent, I want the analytical angle (lens) and the run cadence selected via settings,
so a second angle or a different schedule can be added later without touching the pipeline.

**Acceptance Criteria:**
- [ ] The copywriter loads its vocabulary and narrative backbone from the selected lens.
- [ ] The auction-market angle is the reference lens, its controlled vocabulary governed by
      reviewed changes only (not ad-hoc edits).
- [ ] Cadence is a setting: daily pre-Asia by default, with per-session and weekly options.
- [ ] Changing lens or cadence requires no change to data adapters or renderers.

**Story 7: Capture the read rating**
As Vincent, I want the tool to prompt me for the quality rating right after each run, so
scoring is a habit and the read's quality becomes measurable over time.

**Acceptance Criteria:**
- [ ] After producing a read, the CLI prompts for **Worth reading (1–5)** and **Trust (1–5)**.
- [ ] At the start of the next run, the CLI prompts for **Held up (1–5)** on the prior read.
- [ ] All scores append to `data/ratings.jsonl` with date, run id, asset, cadence, and an
      optional one-line note.
- [ ] Prompts are skippable (a missed rating is not a failure) but the skip is logged.
- [ ] A simple summary can be produced: rolling 2-week % of runs meeting the §6 targets.

### Constraints & Edge Cases

- **Constraint:** Reuse Vincent's existing, proven data-pull scripts and blocking-check
  logic from the earlier prototype rather than rewriting them; they already work and cost
  nothing to run.
- **Constraint:** Data costs stay near zero by using free, public market-data sources.
- **Edge case — quiet day:** when nothing has meaningfully changed, produce a short,
  explicit read; this must live in the read and survive into every renderer.
- **Edge case — a fact that won't fit the format:** if a number can't fit an X post, the
  renderer must *omit or summarize it honestly*, never fabricate or restate it imprecisely.
- **Edge case — vacations:** the daily cadence tolerates gaps; a missed day is not a failure.
- **Review/approval (resolved):** an in-tool approve step gates every read before it's
  marked ready; release 1 produces a draft thread Vincent posts by hand.

---

## 8. Out of Scope

### Not Included in This Release

- **More than one asset, in practice.** The architecture must be asset-neutral, but **only
  Bitcoin is wired up.** The seam is designed; it is not populated with a second asset yet.
- **Any channel besides X.** Email, LinkedIn, and short-video-script renderers are
  deferred. The read must be *designed* so they're easy to add, but they are not built now.
- **More than one analytical angle.** The auction-market lens is the only one; the setting
  exists, the catalogue has a single entry.
- **Any public/external audience or business model.** No sharing product, no freemium, no
  acquisition mechanics. This release is for Vincent's own use.
- **Personal-brand or named-publisher identity for Vincent — a standing non-goal, not just
  a release scope.** Building a personal following, or attributing reads to Vincent by
  name, is never a goal. If reads are ever distributed, they are unattributed and stand on
  their own evidence.
- **Automated posting to X.** Confirmed out for release 1 — the tool produces a **draft
  thread** for Vincent to review, approve, and post by hand. No X API integration. (An
  auto-post option is a future consideration.)
- **A simplified, beginner-facing version of the read.** A plausible future; not now.

### Future Considerations

- Email / LinkedIn / short-video renderers off the same read.
- A second asset (e.g. Ethereum) to exercise the asset setting for real.
- A second analytical lens to exercise the lens setting.
- Richer visuals beyond the simple first-release charts.
- Exposing the read and the facts file as an API so other views can be built on them.

---

## 9. Dependencies & Risks

### Dependencies

- **Technical (starting point from the earlier prototype):** existing data-pull scripts,
  the blocking-check logic, the controlled vocabulary, and the facts-file structure. The
  project depends on these being adaptable rather than needing a from-scratch rewrite.
- **External:** free, public market-data sources (the same ones the prototype uses). No
  new paid data is required for the first release.
- **X publishing (resolved):** no X API integration for release 1 — the tool produces a
  draft thread Vincent posts by hand. An API integration is only relevant if auto-post is
  added later.

### Risks & Mitigations

Framed against the four classic product risks — value, usability, feasibility, viability.

- **Value risk (the real one now):** *Can the tool produce a read Vincent finds accurate
  and genuinely worth reading?* Quality is the whole point (§6 primary metric).
  - **Mitigation:** ship the one path Vincent uses daily (Bitcoin → auction-market → daily
    brief) and judge it on quality from day one. If the reads aren't accurate and enjoyable,
    it fails fast and cheaply — before any flexibility work.
- **Usability risk:** *Compressing a read into an X post produces awkward or lossy output.*
  - **Mitigation:** Story 3 proves the read against a full long-form output first; the
    renderer (not the read) owns channel-specific shaping; the blocking check guards
    against fabrication in the squeeze.
- **Feasibility risk (the central technical bet):** *The disciplined pipeline may not
  generalize into a configurable, multi-format engine without weakening the discipline.*
  - **Mitigation:** generalize only *after* the discipline was proven in the narrow
    prototype; keep the blocking check enforcing on every rendered output; sequence the
    read abstraction first (Stories 1 and 3) so the riskiest piece is validated before any
    asset/lens/channel work.
- **Viability risk:** not applicable at the personal-tool stage; deferred.

- 🔶 **Assumption-as-risk:** that one read schema serves both a long brief and a short X
  post (§5). If false, the read may need length-specific variants — a schema-design cost
  that Story 3 would surface early.

---

## 10. Open Questions

**All open questions from v0.1–v0.2 are now resolved.** New unknowns should be logged here
as they surface during build.

| Question | Resolution |
|---|---|
| Read-quality scoring | Three 1–5 scores — **Worth reading** ("I'd act on it") + **Trust** at read-time, **Held up** on the look-back; CLI prompt → `data/ratings.jsonl`. Target: WR≥4 & Trust≥4 on ≥80%, Held-up≥4 on ≥80% (rolling 2 wks). |
| Claim survival / accuracy tracked? | Yes — the **Held up** score is logged per run, giving a measurable accuracy trend. |
| Cadence target | **Daily brief before the Asia session** by default; cadence is a variable (also per-session, weekly). Daily to start, vacations allowed. |
| Auto-post vs draft | **Draft for manual posting.** No X API in release 1; a human posts. |
| X output shape | **Thread** (standard char limits; no premium long-post dependency). |
| Human review/approval | **In-tool approve step** after read + draft + rating; nothing is marked ready until approved. |
| Asset-seam proof (release 1) | **Bitcoin-only**, proven by a documented adapter interface + asset-neutral facts file (seam designed, not populated). |
| Build order | Read schema + long-form renderer → X renderer → asset/lens settings. |

---

## PRD Self-Assessment

### Strongest Section

**§2 Problem Statement and §5 Solution Overview.** The problem is concrete and rooted in a
real, recurring workflow (scattered inputs, biased substitutes, locked format), and the
solution is a precise, low-fabrication design: the split between facts, read, and renderers,
plus the settings (asset, lens, format, cadence), maps directly onto the pains named.

### Weakest Section

**§4 Strategic Context (competitive landscape).** §6 is now solid — quality-first with a
concrete daily rating (Worth-reading / Trust / Held-up → `data/ratings.jsonl`) — so the
remaining soft spot is the unresearched belief that no existing tool combines a hard
verifiable-numbers/no-bias rule with a format-independent read (§4, tagged 🔶). The §6
*targets* are also still placeholders, but that's inherent pre-build: they can only be
calibrated once the ratings log has real runs in it.

### Top Assumptions to Validate

| # | Assumption | Section | Risk if Wrong | Proposed Validation |
|---|------------|---------|---------------|---------------------|
| 1 | The tool can produce a read Vincent finds both **accurate and worth reading** | §6 | The core value fails; nothing else matters | Use it daily on the Bitcoin path; the read rating (Worth-reading / Trust / Held-up → `data/ratings.jsonl`) shows ≥80% at target over a rolling 2 weeks |
| 2 | A disciplined pipeline generalizes into a configurable, multi-format engine without weakening the discipline | §1, §9 | The flexibility premise fails | Build Stories 1 and 3 first: prove the read reproduces a full known-good brief before building settings |
| 3 | One read schema serves both a long brief and a short X post | §5 | Read needs length-specific variants; rework | Compare Story 3 (long) vs Story 2 (short) from the same read; inspect what's lost |

### Recommended Next Step

With every open question resolved, the next step is a first build spike: run **Stories 1 +
3** — define the read schema and prove it can reproduce a full, hand-quality brief for a
given day, with the read rating (§6) wired in so quality is measured from day one. That
tests the project's central bet (§1) at the lowest possible cost, before any X renderer,
asset, lens, or cadence work begins.

---

*End of PRD — OpenInterests v0.3.*
