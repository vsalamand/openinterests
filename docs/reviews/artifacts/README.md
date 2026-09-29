# Artifacts for review — the recent pages that matter, as files

Recent design and review pages of the project were published as private
claude.ai artifacts, which ChatGPT cannot open. This folder holds the ones
relevant now, each as files: its source (`index.html`), the files it
references, and two full-page screenshots (`mobile.jpg` at 400 px,
`desktop.jpg` at 1280 px). Copied on 2026-09-29. **An artifact is not a
decision**: the sources of truth remain `docs/PILOTAGE.md` and the ratified
mandates.

Interactive pages are captured in their first state; their source holds the
full behaviour. The Failed Auction Lab also has `state-after-two-corrections.jpg`
(a specialist built, one moment studied, two corrections, back to v2, kept). Figures marked as examples are examples.

## How to review (for ChatGPT)

Review what a user understands, not the code or the strategy. For each
objection, name the artifact folder, the screen or section, what is
misunderstood or misleading, and a severity: BLOCKER (prevents acting or
makes one act wrongly), IMPORTANT (slows or misleads without preventing
action), MINOR. Propose no fix unless asked; describe what hinders. Judge an
artifact against its **status** below: a stopped page is evidence, not a
direction.

## Index

| folder | title | date | status | what it is |
|---|---|---|---|---|
| 01-momentum-breakout-ux-review | Momentum Breakout UX Review | 2026-09-29 | **current — under review**, awaiting Vincent's surface choice | The single UX review before any interface code of the Momentum Breakout Swing specialist (mandate PR #646): a scan with no candidate, a ranked candidate and its ten-second plan, a followed plan, one surface option not chosen, four questions |
| 02-dossier-de-revue-mvp2 | Dossier de revue MVP 2 | 2026-09-28 | **reference** — screens and texts in service (code b58a5ad3) | Real admin screens and the exact Telegram texts of the current approval flow, for consistency with what already exists |
| 03-failed-auction-lab | Failed Auction Lab | 2026-09-28 | **stopped** — not a UX direction (Vincent, 2026-09-28) | The last rejected attempt: a creation prototype judged too loaded ("I don't know what to do when I arrive"); kept to avoid repeating it. Its calculations are in `docs/machine/t3/failed-auction-prototype/` |
