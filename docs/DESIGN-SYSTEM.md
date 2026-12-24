# Open Interests design system

*Written 2026-11-16 at Vincent's request (UX-B1 review, mockup 10: « Qu'on ait une bonne pratique, il faut qu'on ait un
design system et qu'on le respecte »). Derived from what is served — the stylesheet `ui.assets()["oi.css"]` and the
components Vincent validated — and from his rules, gathered here with their dates. **Ratified by Vincent on 2026-11-16** at head `77461847` (« ok go »); only this line changed since.
Every mockup and every screen is checked against this page before it is shown to him (skill `revue-produit-ux`;
skill `qualite`, §5). A rule changes here, with his words, never on a screen alone.*

The references are Hyperliquid's app and pump.fun: dark, dense, plain text, one figure per idea, hierarchy by
importance. The computer is the preferred device; every screen also works at 400 px.

## 1. Rules

Each rule is Vincent's; the date says where he set it.

1. **No explanatory text in the interface.** Short labels (one to three words), values, coloured states, standard
   controls. No sentence, no help under a field, no repeated warning. (2026-10-09, reaffirmed 2026-10-19)
2. **Secondary information behind an ⓘ**, on the field it concerns, one line on a tap. Never a message placed in the
   flow. (2026-11-08)
3. **No interface for rare cases.** No explanation, mention or permanent element for a situation the trader does not
   meet every week. The ACTION a rare situation needs is not removed: it appears when, and only while, that situation
   exists — « Set stop » on a position without a stop, « Renew » on a trading key near its end. (2026-11-09,
   2026-11-16)
4. **Every field serves a decision.** Reuse or replace before adding; rather remove than add. (2026-10-18)
5. **One thing, one place.** If explaining where something is starts with « it exists in several places », the screen
   is wrong. (2026-10-27)
6. **A message never moves an existing element.** No button, menu or value shifts, shrinks or wraps to make room for a
   message; if one is needed it goes below or to the left. (2026-11-16, mockup 09)
7. **Errors live in two places only** (2026-11-16, mockups 10 and 19), by what they are, not by how rare they are:
   - an EVENT — an order refused, a send interrupted, a stop removed — is announced by a **toast**, and is over;
   - a STATE that lasts and still constrains the user — a position without a stop, an order whose outcome is being
     confirmed while new entries on its market are paused, a trading key ended — stays in the **alert banner** at the
     top of the page, visible on arrival and as long as it lasts, with the one action it needs (if any); it leaves
     when the state ends.
   An event that leaves a state behind gets both: the toast when it happens, the banner while the state lasts.
   Never a status line beside a clickable element, never inside a block. The user is never sent to read Hyperliquid
   to learn what happened.
8. **Recovery has no screen of its own**: its event is a toast with at most one action, its lasting state the
   banner of rule 7 — no amber line, no second button in a ticket. (2026-11-16, mockups 19 and 21)
9. **Load blurred.** A figure read asynchronously shows the skeleton until it arrives; « — » only on a real failure;
   never « unknown » or « not read ». The server render makes no network call. (2026-10-14)
10. **One object, one dominant action per state.** A button says its effect. A button that removes a protection is
    never the green primary.
11. **Engaging the wallet is a moment of its own**: « Connect » and « Enable trading » open a centred dialog on a
    dimmed page (computer) or a bottom sheet (phone), never a panel melted into the page. (2026-11-16, mockup 03)
12. **Only « Testnet » names a network** in the journeys; Mainnet is the unmarked default. (2026-10-19)

## 2. Tokens

The values are those of `:root` in `oi.css`; a screen uses the token, never the value.

**Colours** (framing 107, `SYSTEM.md`, validated by Vincent on 2026-12-22: one palette, one font for the whole app; the
asset page's second set, `--oi-t-*`, is folded in)

| Token | Value | Role |
|---|---|---|
| `--oi-bg` | `#0B0C0E` | page |
| `--oi-raise` | `#14161A` | hover on the page, controls |
| `--oi-chip` | `#1C1F24` | selected pill, neutral button, key |
| `--oi-panel` | `#15171B` | what floats: menu, dialog, sheet, tooltip, toast; the cards of the pages not redrawn yet |
| `--oi-hover` | `#22252B` | hover and selected row on a raised surface |
| `--oi-line` / `--oi-div` / `--oi-line2` | `#1A1C21` / `#23262C` / `#262A31` | hairlines / separators in a bar / borders of controls and raised surfaces |
| `--oi-field` / `--oi-check` | `#3A3F48` / `#4A505A` | search field and a sheet's handle / checkbox |
| `--oi-text` | `#ECEDEF` | values |
| `--oi-soft` | `#ECEDEF` | the former secondary value, now the text's; leaves with the last page redrawn |
| `--oi-sub` | `#9299A3` | labels |
| `--oi-quiet` / `--oi-trace` | `#7D838D` / `#6B717B` | an ordinary reading beside a strong one / the ordinary part of a card's curve (framing 109) |
| `--oi-dim` | `#5C626C` | disabled, `N/A` |
| `--oi-up` / `--oi-down` | `#3DD68C` / `#F0616D` | long, gain / short, loss |
| `--oi-amber` | `#E9B44C` | a fact before a gesture; the alert banner (rule 7) |
| `--oi-long` / `--oi-short` | `#2DD4BF` / `#F472B6` | longs and shorts held by the market |
| `--oi-blue` | `#58A6FF` | a chart's lines; links out (↗) until their pages are redrawn |
| `--oi-logo` | `#4ADE80` | the mark, nowhere else |
| `--oi-scrim`, `--oi-shadow` | black at 55 % | behind and under a raised surface |

**Type**: Inter (`--oi-font`), weight 500, 600 for what leads; tabular figures. Scale: `--oi-fs-xxs` 11 · `xs` 12 · `sm`
13 · `md` 15 (body of the pages not redrawn yet) · `lg` 17 · `xl` 20 px; on a phone `phsm` 14 and `ph` 16. No other size.

**Radii**: `--oi-r-tag` 4 · `--oi-r-sm` 6 (nav controls, fields) · `--oi-r-md` 8 (menus, tooltips) · `--oi-r-lg` 10 (dialogs) ·
`--oi-r-xl` 14 px (a sheet's top). The pages not redrawn yet keep their own until their lot.

**Shell** (`--oi-nav`, `--oi-tape`): the bar 48 px, 56 on a phone; the market banner 44; the phone's bottom bar 64.

**Spacing** — 4 · 8 · 12 · 16 · 24 px. Page gutter 16 px. Rows 44 – 48 px high (the touch target).

**Breakpoint** — one: 900 px. Below, the phone layout; at and above, the computer's.

**Debt**, measured by the test (§6): the hex colours still written outside `:root`, value by value (`HEX_DEBT`). Framing 107
folded the greys, greens, reds and ambers of the former palette; what stays is folded with its page. No font size is
written in pixels. A test forbids new ones.

## 3. Components

The validated components. A screen is built from these; a new component is added here first, with Vincent's
validation.

| Component | Class today | Use | Rules |
|---|---|---|---|
| **Button** | `.btn` (`.go` primary) | an action | 44 px high; primary green = the screen's dominant action; destructive = red outline (« Close position »); **disabled** = the same button at reduced opacity (0.35), in its place — Hyperliquid's convention (0.3, observed) — (to build: missing today) |
| **Ticket** | `.tb` with `.hr` rows | an order or a position: label left, value right | values right-aligned in one column; a row never carries a message (rule 6) |
| **Price menu** | `.cpop` | choose a price, a risk, a leverage | popover on the computer, bottom sheet on the phone (`.cpop.sheet`) |
| **Dialog / sheet** | `.psheet` (`.scrim` + `.pbox`) | a moment of its own: Connect, Enable trading, an edit | centred, 400 – 480 px wide, radius 16, on a page dimmed at 60 % with a 2 px blur (Hyperliquid's, observed) on the computer; bottom sheet on the phone; a close ✕ top right; one primary action |
| **Toast** | `.oitoast` (`.oitoast.no` for an error) | an event: a confirmation or an error | bottom right on the computer; on the phone at the top today (product as served); one line of title, one of detail; at most one action; the error variant (red mark) exists (`asset_page.py`, Markets' filters and columns) |
| **Alert banner** | — (to build) | a state that lasts (rule 7) | one per page, under the navigation bar, present on arrival and while the state lasts; one line, at most one action; amber; several states: the most serious first, « +N » |
| **ⓘ** | `.oii` | secondary information on a field | one line on a tap; never beside a button where it narrows it |
| **Pill** | `.pill` | the side (Long / Short), a neutral tag | uppercase, 12 px; in the bar's menus the side is a word, green or red |
| **Skeleton** | `.oi-sk` | a figure not read yet | no words; the size of what it replaces |
| **Tabs** | `.btabs`, `.ptab` | sections of one page | the active one underlined in green; in white on the pages redrawn by framing 107 |
| **Top bar** | `.top` | every page | the mark, Home, Markets, Portfolio (the open one in `text`), the positions button, `Available`, Search, the account; on a phone the mark, `Available` and the button (without an account the page's name), Search's icon, the wallet |
| **Positions button** | `.posb`, its list `.cpop[data-of=oipos]` (`app/account_bar.py`) | the account's positions and open orders | their count and P&L, the orders' count only without a position; a row per line, a link to its asset: name and dex, side, mark price small and live, then P&L and ROE, or the order's kind and price; the two heads only when both are there |
| **Account chip** | `.achip`, its menu `.cpop[data-of=oiacct]` | the connected address | Copy, the network (Testnet), Set my risk and its dot, Settings, Sign out; `Connect` for a visitor; its place held while the account loads |
| **Search** | `.kpal`, a row `.krow` | any market from any page, ⌘K | names that begin by the words, then those that hold them, by volume, 10 (12 on a phone); the nearest level within 1 % on the computer; `N/A` for a figure not read |
| **Market banner** | `.tape` | every page | 44 px; its contents and motion those of framing 93 |
| **Trending card** | `.tcd`, its detail `.tday` or a sheet (`app/home_page.py`) | a market that moved (framing 109, validated 2026-12-23) | one link to the asset; logo, name over price, 24h change (price, colours: 2026-12-24); 24 hours of price in the 24h change's colour, the spotted hour in white; five readings of that hour, from a z-score of 2 the value white and the z-score green or red by its sign, on a tinted ground from 3; the rest under the pointer over the neighbour, or in a sheet under a finger held; a row swiped sideways on a phone |

**Connect** (decided 2026-11-16: our own dialog, the `wagmi` library, the wallets the browser holds; WalletConnect and
Privy stay outside the beta, beta mandate §2): pump.fun's head — the logo centred, a title, one line under it — over
Hyperliquid's list — one full-width row per wallet found in the browser, 48 – 53 px high, icon then name.

## 4. States

| State | How it looks |
|---|---|
| Loading | skeleton (rule 9) |
| Empty | one short line in the block's place (« No ideas »), with its next event when there is one |
| Disabled | the disabled style of its component, the element in its usual place |
| Error that passes | toast (rule 7) |
| Error that lasts | alert banner (rule 7) |
| Waiting for an outcome | the button says it (« Placing… ») and stays where it is |

## 5. The references, observed

Read on 2026-11-16 in the browser, without an account (computed styles of the served pages); what was not observed is
said.

| | Hyperliquid (app.hyperliquid.xyz) | pump.fun |
|---|---|---|
| Text | 12 px nearly everywhere; one weight (400) | 12 and 14 px; weights 400 – 700; Geist |
| Buttons | 33 px high, radius 8 | 32 – 40 px high, radius 6 – 10 |
| Primary colour | teal `#50D2C1` on near-black text | green `#86EFAC` on dark-green text |
| Disabled | opacity 0.3, in place (« Withdraw ») | not observed |
| Connect | its own dialog, 520 px, radius 16, page dimmed 60 % + 2 px blur; « Log in with Email » then one 53 px row per wallet; Privy only in a hidden frame for the email login | dialog 400 px, radius 16, page black; logo, « Welcome back », Google first, email, then « or connect a wallet »; external-wallet sign-in announced as retired on 2026-11-30 |
| Toasts | not observed without an account | the standard `sonner` library |
| Errors in the order form | not observed without an account | not observed |

What we take from them: the dialogs and Connect as above; disabled by opacity. What stays ours, validated by
Vincent: the 44 px touch height. The type scale is denser since framing 107 (12 px on the computer, 14 and 16 on a phone).

## 6. How it holds

- Before Vincent sees a mockup or a screen, its review checks it against §1 – §4 (`revue-produit-ux`, controls 5 bis.1
  and 6) and names every departure.
- A test reads the served stylesheet (`tests/test_design_system.py`). What it guarantees, and no more:
  - a colour written in hex outside `:root` is one of the values measured above, at most as often as today — a new
    value fails even if another disappears; colours written otherwise (`rgb()`, names) are not checked;
  - no font size is written in pixels; a `--oi-fs-*` named is a step of the scale; sizes in
    `em`, `rem` or `%` are not checked;
  - the tokens §2 names are served.
  It does not check components, rules or screens: the review does (first point).
