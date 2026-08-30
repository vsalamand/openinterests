# OpenInterests — project memory

Automated BTC market-brief system. One reader: Vincent (swing trader, speaks
French — reply in French; code, briefs and commits in English). Production
runs unattended on an EU VPS; this repo is the whole system.

## Product decisions (do not re-litigate)

- **ROADMAP V4 IS THE PLAN OF RECORD — docs/PRODUIT-ROADMAP.md**
  (2026-08-29, Vincent, delivering the document himself: version 4,
  integrating two external reviews, "remplace les versions
  précédentes"; its two declared readers are Vincent and the executing
  Claude Code instance). **Where it conflicts with an earlier clause in
  this file, the roadmap wins** — notably: the panel and the comex are
  to be REMOVED (part 6), the 7-stage daily cycle stops being a rhythm
  and becomes functions of a continuous loop, the X harvest stops as a
  feed source (the x-setups witness arm of 08-23 stays, measured
  apart), the brief stays frozen in shadow. The end goal is an
  autonomous Hyperliquid trading bot; cards/hash/replay/veto/prereg are
  the control instrument around it, not the product. Execution order is
  its phase table — ONE PHASE AT A TIME, in order, each closing on its
  acceptance criterion PROVEN ON THE VPS (affirmation → observable →
  proof → timestamp), never "the tests pass". Invariant 10 is the
  document's own top rule: the experimental protocol is never modified
  to make an acceptance criterion pass — a protocol change is a new
  hashed version that invalidates prior results. No new version of the
  document itself before phase 3 has run. **Phase 0 executed
  2026-08-29** (this session): 0a — the 08-16 panel cut finally applied
  BY DESTINATION (guard in `panel.py::main` at the spend threshold; its
  three call paths, one behind `if true`, had paid rounds for 13 days
  against the decision; effect check `panel_spend_after_cut` reads the
  metrics journal); 0d — `deploy/watchdog.py`, VPS cron 07:40, last
  OBSERVABLE EFFECT per living mechanism, red beyond its budget (48h
  default), morning-message alert on the AGENT bot, no GitHub Actions
  dependency (invariant 6), its own dated trace watched by
  health_check, whose report now REPLAYS the table (phase 0 exit
  criterion made executable); 0b/0c — docs/DECISION-EFFECTS.md, the
  decision→executing-line→runtime-proof ledger since round 1 (5/5
  holes of the roadmap dispositioned: 2 repaired, 1 instrumented
  awaiting Monday's verdict, 2 deferred to phase 4b by the plan).
  **Phase 1 opened 2026-08-30** ("Go", Vincent): 1a — management
  extracted into `intraday/policy.py::PolicyV1`, `replay.walk` takes
  `policy=` (invariant 2 untouched: same one function, gate + live;
  `mgmt=` dicts still work); golden test captured BEFORE the refactor
  (191 cases, all six exit kinds, proven red under mutation); the
  byte-for-byte proof on the archived sessions is
  `analysis/policy_regression.py` (replays the REAL pre-refactor walk
  extracted from git at 02e6a29 against the new one — runs on the VPS).
  1g — docs/DEFINITIONS-R.md v1.0 (1R, portfolio R, realized R incl.
  hourly HL funding), sha256-pinned by test: editing it without a new
  protocol version breaks the build (invariant 10 made executable).
  Remaining in phase 1: 1b holdout lock, 1c metrics, 1d variance,
  1e permutation test, 1f execution interfaces.

- **THE WEEKLY COMEX CHECKPOINT GAINS A STANDING CTO LINE AND A CMO
  SEAT; CEO AND CPO GO DEEPER** (2026-08-17, Vincent, on the first
  weekly-review deliverable this session produced: *"Pourquoi il n'y a
  pas de point du comex sur le CTO ? C'est le siège le plus important à
  ce stade. Il manque aussi le CMO. En ce qui concerne le CPO et le
  CEO ils ne vont pas assez loin dans leur analyse."*).
  **CTO — standing weekly line, not only ad-hoc architecture consults.**
  Building the first real one surfaced the thread connecting every
  defect found that week: gate_failures.py (never once succeeded in
  production since its 08-14 birth), the smoke dead-lab guard's own
  bug, the RWA cache-path twin, the shadow-visibility environ bug —
  all the same shape, an instrument wrong since its own creation,
  caught only by a human reading `cron.log` by hand. Standing
  question: **what new failure surface did this week's shipping add,
  and did anything new go untested against its FIRST real production
  run** (a diff review is not that test). Instrumented now by
  `health_check.unread_tracebacks()` — a Python traceback sitting
  unread in `cron.log` is a daily FAIL, closing exactly the gap that
  let gate_failures.py stay silently broken for three days.
  **CMO — new standing seat, mandate proposed and confirmed 2026-08-17**:
  tracks EXTERNAL POSITIONING COHERENCE — what OpenInterests IS to a
  third party (the Priori data-supply agreement, a future public
  journal, the README) — is the story told outside honest about where
  the product actually stands, never oversold. First instance: the
  Priori agreement (v1.0→v1.3) explicitly scopes itself as a bilateral
  integration, not a commitment to serve future consumers — exactly
  the discipline this seat exists to keep.
  **CEO, deeper**: distinguish the null↔raw link (readable, N=13/side,
  `LINK_MIN_N` cleared) from the raw↔selected link — the one that
  actually answers "does selection add value" — stuck near 1 selected
  card out of 17 since inception. Under the current `SELECT_MIN=4`
  barrier the selected arm will likely never reach 8, let alone the
  16-per-side persistence bar: this is not a calendar problem waiting
  out will not fix — only the axis calibration moving the barrier
  (the comex-converged path) can unblock it.
  **CPO, deeper**: the shadow's own written exit condition — "phase 1
  réparée, phase 2 pré-enregistrée" — is MET as of this week (verified
  against `docs/PLAN-FINIR.md`: 1.1-1.4 and 2.1-2.2 all done). This
  does not mean exit now (N is still thin), but staying in shadow past
  a satisfied written condition needs its own NAMED reason instead of
  silently riding the original one.
  **Delivery, separately raised the same day** (*"où est-ce que je les
  reçois ?"*, on the weekly review's own report): a fresh, disposable
  Routine session's output sits in a NEW Claude session Vincent has to
  go find and open — nothing pushes it to him. Fixed by having the
  Routine speak over TELEGRAM on the AGENT bot (the channel Vincent
  already reads daily for cards/events), never by binding to any
  particular Claude session — Vincent's explicit correction to an
  earlier proposal of mine: *"je ne veux pas que cela dépende d'une
  session. Les sessions ne sont pas persistantes."* A Monday watchdog
  Routine (`trig_01WqfZtef6yjmxcXWasXUewC`, itself
  `create_new_session_on_fire` — session-independent, fresh-fired every
  time) checks via `git log` on `deploy/.notify` — no GitHub API/MCP
  dependency, since a fresh Routine session was found NOT to carry the
  GitHub connector by default — whether Sunday's review actually
  delivered, and re-runs the protocol itself if not: self-healing
  without depending on any session surviving to notice its own
  failure. The Sunday Routine itself is
  `trig_01PJbEyxubkbQXBMxtGKM6RU`.

- **THE GOAL IS TO MAKE SETUPS WORK, NOT TO CLOSE THEM WHEN THEY DON'T**
  (2026-08-23, Vincent, rejecting all three of the comex's decision
  rules on the per-family reading: *"Je ne suis pas satisfait des
  propositions. Le but est d'optimiser le produit et les setups, pas de
  les fermer dès que ça marche pas."*).
  **What every voice proposed, and it is the point**: cut a family under
  −0.3R; merge the thin ones into "Autres/rare"; "fusion ou abandon";
  or, at best, find the ONE family that survives. Four voices out of
  four, and every single proposal was SUBTRACTIVE. Not one asked what
  would make a losing family win.
  **This is the 2026-08-12 regularity, recurring**: *an AI asked to make
  a system more rigorous or cheaper will propose seeing less.* It was
  recorded after three deleted rules; it just reappeared at 4/4 on a
  measurement design, which says the clause is not a historical note —
  it is a standing property of the instrument, and the agent must
  correct for it BEFORE putting a proposal to Vincent, not after.
  **Why subtraction is the expensive direction here**: at zero capital
  the costly error is the FALSE NEGATIVE (2026-08-11 doctrine, and
  RESEARCH-INTEGRITY.md's own diagnosis — this project guarded heavily
  against false positives while its actual problem is finding nothing).
  A family at −0.3R is not a dead family; it is a family whose PLAN or
  SELECTION is wrong, and killing it destroys the evidence that would
  have said which.
  **What this changes in the measurement design**: a per-family reading
  whose output is a verdict (`keep`/`cut`) answers the wrong question. It
  must output the CONDITIONS — R per family crossed with regime, session,
  axis, geometry — so the finding reads *"this family works when X"*
  rather than *"this family is dead"*. Same for the two harmful axes:
  `spot_premium` and `funding` measured harmful does NOT mean delete
  them. Deleting loses the information; INVERTING or CONDITIONING keeps
  it, which is exactly what `sel-axes-inverted-v1` already
  pre-registers. **A death is a last resort with a demonstrated cost of
  keeping, never the default move when a number comes back negative.**

- **THE FIRST CANDIDATE RULE IS PRE-REGISTERED — AND `prereg` HAD NEVER
  ONCE BEEN CALLED IN PRODUCTION** (2026-08-23, Vincent, on the two
  selection axes measured as harmful: *"1. Oui maintenant"*).
  **What the measurement says**: the sealed calibration of 2026-08-23
  puts `spot_premium` at −0.706 uplift [CI95 −1.17, −0.28] and `funding`
  at −0.485 [−0.91, −0.03] — two intervals excluding zero, on 131
  test-group cards. When those axes say "take it", the trade LOSES;
  when they say "don't", it wins. That is most of why the selection
  term reads −0.247R per trade.
  **Why that is not a conclusion**: the reading is IN-SAMPLE. It burned
  those cards, which is exactly the case `prereg` exists for — so the
  same claim is re-registered to be judged on FUTURE cards only,
  `sel-axes-inverted-v1`, axes and expected sign frozen before looking.
  **No live rule moves.** A pre-registration is a falsifiable
  prediction, not a change; the bump stays Vincent's call (2026-08-12
  clause) and P3 requires a candidate to have held first.
  **The defect found while wiring it, and it is the point of this
  entry**: `research/prereg.py` shipped 2026-08-15 with tests and full
  documentation, and had **never been called once in production** —
  verified, zero call sites outside tests. Eight days of a mechanism
  built, reviewed, merged, and connected to nothing. The same shape as
  gate_failures.py and the shadow chart leak, in the module whose job is
  to protect the measurement. So the wiring ships with its own EFFECT
  CHECK (`health_check.prereg_applied`): a candidate declared in the
  repo but absent from the registry is a visible gap, because the runner
  line sits behind `|| true` and could fail every morning in silence.
  **The form**: candidates are DECLARED in `analysis/prereg_apply.py`, a
  git-tracked file, and `fixed_by` is filled from the sha of the commit
  that last touched it — the module's own demand ("une date qu'on
  s'attribue soi-même ne vaut rien"). Idempotent by construction, so the
  daily runner replays it harmlessly. The comex's one-candidate lock
  (2026-08-16, 4/4) ships here too, with the first candidate and not
  speculatively, as that round required.

- **THE SHADOW LEAKED THROUGH THE CHART FOR EIGHT DAYS; AND "DOES IT
  WORK END TO END" NOW HAS A DATED ANSWER** (2026-08-23, Vincent, on the
  weekly review that had delivered only a one-line status: *"le niveau de
  qualité du produit est très faible. Je ne sais tjs pas s'il marche de
  bout en bout."*).
  **The leak**: `shadow.wrap_send` replaced the TEXT sender once, at the
  entry point — the 2026-08-15 design whose whole point was that no call
  site carries a condition. But the plan chart has its OWN sender,
  `send_photo`, passed as an argument down to `_send_plan_chart`, and it
  was never wrapped. So every check-in (5 days of 7) and every same-day
  cache resend still pushed the plan PNG — caption naming entry, target
  and stop — to the READER bot while the text stayed silent. The losing
  brief the comex voted to stop publishing kept being published, as a
  picture, for eight days. `shadow.wrap_send_photo` closes it at the same
  spot.
  **The lesson, one level up, and it is the one to carry**: "cut by
  destination, not by call site" was the right doctrine and it was
  applied to ONE of the two senders. A surface with two transports needs
  the envelope on both — enumerate the transports, not the call sites.
  **What the QA gate caught, and it was right**: the first fix shipped
  with tests that exercised `wrap_send_photo` in ISOLATION. The gate
  blocked it — *"une preuve à un niveau présentée comme preuve à un
  autre"* — because nothing proved the reassignment in `run()` actually
  reaches `_send_plan_chart`. The replacement test captures the
  `send_photo` that `_run_asset` really receives, and was verified to
  FAIL with the fix removed (the PNG leaves with the real BRIEF token).
  A test that has never failed has never been shown to test anything.
  **The end-to-end proof**: `health_check` asserts invariants, `smoke`
  asserts shapes, the suite runs on fakes — none of the three walks the
  PATH, which is exactly why Vincent could not tell. The answer is a
  read-only probe that walks the seven stages of INTRADAY-CYCLE.md and
  prints, per stage, the most recent trace WITH ITS TIMESTAMP. First run
  (2026-08-23 19:30 UTC): every stage alive — 2 127 axis_gate deaths and
  a 50-idea pool at stage 1, 23 cards emitted today at stages 2-4, fills
  journalled all seven days, real resolutions today (+1.0, −1.0, +0.2108,
  +0.8137…), a stage-7 read sealed the same day and READABLE, today's
  market_history row; health 0 FAIL / 9 WARN (all the same: consult docs
  with no `-answers.md`), smoke 38 checks 0 failures. Dated traces beat
  any assertion, and this is the artefact to re-run whenever the question
  comes back.
- **THE `.qa` MARKER RIDES IN THE CODE COMMIT — Actions minutes, option
  C** (2026-08-23, Vincent at 90 % of the 3 000-minute quota for the
  SECOND time this month: *"Pour GitHub je choisis l'option C"* —
  reduce what the system consumes). `deploy/.qa` cannot join
  `tests.yml`'s `paths-ignore`: the gate would wait for a green that
  cannot exist. So a marker-ONLY commit pays a full suite (~4.5 min)
  whose green attests nothing new — the code was already tested one
  commit earlier — and the gate then waits for it on a billed runner.
  Two suites per ship loop instead of one. The rule is now in the ship
  skill: `git add <code> deploy/.qa` in ONE commit, and a marker-only
  commit is never pushed "to re-fire the gate". Recorded here because it
  is a method change (2026-08-03 clause). The enforceable version — a
  `workflow_run` trigger so the gate starts when the suite ENDS instead
  of polling it for ~4 min on a paid runner — is CI supervision
  semantics, so it needs the CTO seat before it ships.

- **THE DAILY X-SETUPS STREAM IS CAPTURED — witness ruleset
  `x-setups-1.0`, goal: discover setups that WORK and traders that
  PERFORM** (2026-08-23, Vincent, correcting the harvest design: *« Les
  traders sur X publient tous les jours des setups. Un setup publié un
  jour est périmé le lendemain. Il faut l'utiliser quotidiennement »*,
  then *« Ok go. Prend le chiffre qui a le plus de sens. Le but de tout
  ça est surtout de découvrir des setups qui marchent et des traders
  qui performent »*). He was right that the mechanism harvest discards
  the perishable stream BY DESIGN — it covers only half of his stage-1
  definition. Comex round daily-x-setups-v1 (4/4; Grok dissent on the
  LLM-extraction clause recorded): concrete X setups (instrument, side,
  entry, invalidation, target, author+URL, setup type) captured twice
  daily (06:33 7/7 + 13:00 weekdays, `fenetre_capture` field) into
  witness cards resolved on local Binance 5m — NEVER published, NEVER
  pooled; the measured object is X's alpha (R per author, R per setup
  type), `source: llm-extracted` explicit, the product's
  never-LLM-extracted clause untouched. Deterministic anti-hallucination
  guards before journalling, every rejection counted: mandatory URL,
  resolvable instrument, plan coherence, level within 5% of spot
  (majors) / 10% (alts) — the figure Vincent delegated — and level not
  already touched. Expiry: declared horizon else end-of-day UTC, 24h
  cap, mark-to-market close. Metric firewall: no product decision
  optimises on this arm without pre-registration; a health WARN fires
  after two quiet days. The schema serves the stated GOAL: author and
  setup-type ride every card so the read ranks both.

- **STANDARD VOCABULARY, ALWAYS — and prose that is easy to read**
  (2026-08-15, Vincent: *"Tu utilises beaucoup de termes que je ne
  connais pas. Tu peux utiliser les termes standards de la tech,
  product, design, market, finance et trading ?"*, then *"tu dois
  t'efforcer d'écrire du text qui soit plus facile à lire"*). The agent
  had built a private dialect — French coinages for concepts that
  already have accepted names — and every message cost Vincent a
  translation he never asked for.
  **The rule**: use the standard term of the relevant field (tech,
  product, design, market, finance, trading). Where a project-specific
  name genuinely exists (`setup card`, `R`, the ruleset versions), keep
  it — it names something the standard vocabulary does not.
  **The dialect and its replacements**, recorded so old logs stay
  readable: *bras* → **groupe test / groupe contrôle** (A/B testing);
  *jumeau* → **doublon**; *maillon* → **étape du funnel**; *sonde* →
  **script de diagnostic**; *plancher* → **taille d'échantillon minimum
  (n min)**; *creux maximal* → **drawdown**; *capital fictif* → **paper
  trading**; *hors échantillon* → **out-of-sample**; *pré-
  enregistrement* → **protocole figé avant test**; *constat* →
  **finding**.
  **And the writing itself**: short sentences, one idea each, no
  rhetorical inversions, no piled-up subordinate clauses. A report is
  read once, quickly, by someone deciding — not admired.
  **TLDR OBLIGATOIRE, TOUJOURS — et des explications qu'on comprend du
  premier coup** (2026-08-23, Vincent, sur la proposition week-end :
  *"Pour 2 j'ai rien compris. Tu peux t'exprimer de façon plus claire
  et facile à comprendre ? Garde ça en tête pour tout. Aussi enregistre
  de tjs faire un tldr facile à comprendre"*). Every report, proposal
  or status the agent sends Vincent OPENS with a TLDR in plain
  language: what it is, what changes for him, what he must decide —
  two or three short sentences, no jargon, no internal names
  (T6/T7/T8, bras témoin, in_window…) unless immediately explained in
  everyday words. The detail comes AFTER, for whoever wants it. The
  test: a proposal Vincent cannot understand was not proposed — it
  goes unarbitrated, which is the real cost (the weekend round's
  piece 2 had to be re-explained before he could decide).
  **THE RULE IS ABOUT THE AGENT'S MESSAGES — IT IS NOT A BUILD GATE**
  (2026-08-15 evening, and this clause records an agent error). Vincent
  had to repeat himself — *"Ça veut dire quoi la sonde ? Pourquoi tu
  n'utilises pas les termes standards comme on a convenu ? C'est
  fatiguant de lire du charabia"* — because I had used *sonde* fifteen
  times in the same session that recorded the ban. **My response was to
  build a feature he never asked for**: a glossary module and a test
  that failed the build on any banned word. His correction was
  immediate: *"Il ne faut absolument pas qu'un mot banni casse un build.
  Nous n'avons pas du tout validé cette feature. Je parlais de tes
  explications dans nos conversations."* Both files were removed the
  same evening.
  **The error class, which is the point of this entry**: a complaint
  about how the agent WRITES was turned into code, and shipped without
  the arbitration that any new shape requires (2026-08-15 clause: the
  seat is consulted, and Vincent arbitrates, BEFORE a solution is
  proposed). A style rule is not a product feature. Where the project
  already went the other way — the LEXICON whitelist on 2026-08-10 —
  Vincent's ruling was the same: *"au pire on le flag mais pas une
  erreur"*. **A word must never fail a build.**
  **What was kept**: the ~150 word replacements across nine documents,
  because better text is better text. Nothing enforces them.
  **What the sweep surfaced, and it outlives the feature that found
  it**: *plancher* was hiding THREE distinct concepts — the baseline R
  of the null arm (**référence**), the minimum sample size (**n
  minimum**), and the 0R bar on expectancy (**seuil minimum**). One
  house word had collapsed three things a reader needs to tell apart.
  The dialect did not merely cost a translation; it destroyed a
  distinction, silently, in the documents that carry the protocol.

- **A DERIVED READING REPLAYS THE PRODUCTION FUNCTION, IT NEVER
  RE-IMPLEMENTS IT** (2026-08-15, found by chasing an anomaly in the
  measurement built the same day). The agent had rebuilt the selection
  link by deriving it from the score each setup card carries —
  `sel_score >= 4`. **Production's rule has THREE conditions**: a
  structure veto (a setup that is not AT a level is rejected whatever
  its score), a floor on judgeable axes, and the 4-of-6 share computed
  on the axes actually judged. The threshold reproduced one of them, so
  the number published that day measured a rule production does not run
  — and the first figure reported to Vincent, a −0.432R lift, had to be
  withdrawn within the hour.
  **What surfaced it**: an arithmetic gap in the data, not a test. 11
  setup cards cleared the score while only 2 twins had ever been
  emitted. **A number that does not reconcile with a neighbouring count
  is the cheapest defect detector this project has**, and it works when
  every test is green.
  **The fix, and the general form**: `select_verdict` is now IMPORTED by
  the readout. Rewriting its conditions in the analysis layer would
  create two implementations of one decision, guaranteed to diverge at
  the first rule change — the twin-surface defect, in the instrument
  built to measure the thing. A card whose axes were not journalled is
  NOT guessed: without them the rule is unreplayable, and guessing would
  measure something else while looking like a measurement.
  **The companion error, same day**: the agent reported a 4% pass rate
  to Vincent and to the comex, which reasoned from it (the CPO: *"un
  filtre à 4% n'est pas un filtre, c'est un abandon de l'étape"*). The
  real figure is **79%** — 11 of the 14 scored cards. The 4% came from
  dividing emitted twins by ALL resolutions, mixing the control group
  and unscored cards into the denominator. **A rate whose numerator and
  denominator come from different populations is not a weak measurement,
  it is a different quantity** — and it had already been handed to four
  seats as a fact.

- **STAGE 5 CARRIES AT MOST FIVE POSITIONS — `cap5` is the live
  portfolio policy** (2026-08-15, Vincent, in two steps: *"Décision
  arbitrage = sans limite"*, then *"on suit ta recommandation cap5"*
  once his own 5R proposal turned out to be already expressible). The
  level at which a rule bites is his (2026-08-12 clause); the agent had
  priced the policies and had no business choosing. **What it means
  concretely**: at most five positions open at once, and a position that
  closes frees its slot — which is what separates it from `risk3r`, a
  DAILY budget that never recharges.
  **His proposal, and what was left of it**: *"capital fictif 10k, 1R =
  1%, max 5R toutes positions confondues"*. A card is 1R of risk by
  construction of its stop, so **"5R carried at once" IS "5 open
  positions"** — `max_open: 5`, and the machinery already existed. The
  10k/1% layer was a MULTIPLICATION: it converts R into euros, adds no
  constraint, and reintroduces the euro figures the 2026-08-07 clause
  banned precisely because no capital moves. It would only earn its
  place as **1% of CURRENT equity** (fixed-fractional) — a different
  behaviour rather than a rescaling.
  **ADOPTED the same day** (Vincent, shown the worked example: *"1% du
  courant"*). `equity.py`: 10 000 fictional dollars, 1R = 1% of CURRENT
  equity, rendered beside the R on the dashboard. What it buys:
  positions shrink after losses (at 7 400, 1R is 74 and not 100 — fixed
  sizing would risk 1.35% of what is left, i.e. MORE risk at the weakest
  moment), and **the account can never reach zero** — 0.99 compounded
  forever is an asymptote, not a floor. Worked example, tested: lose 30R
  then win 30R and fixed sizing returns to exactly 10 000, while
  fixed-fractional ends at 9 970.
  **Two corrections I owed, both from writing the tests**: the endpoint
  does NOT depend on trade order (`start × ∏(1+0.01r)` is a product, so
  commutative) — I had told Vincent the euro conversion needed the
  sequence replayed; and what governs the drawdown is not order but
  CLUSTERING (losses-first and gains-first give the identical trough;
  alternating gives a far shallower one).
  **The R stays the north star**: R adds, money multiplies, so a late R
  earns fewer dollars than an early one and "14R lost" never maps to a
  fixed amount. The EXPOSURE block stays in R with no money in it at
  all — it states what is carried NOW, where an amount would be a
  fiction — and every money figure on any surface carries the word
  FICTIF, asserted by a test.
  **`unlimited` stays in the table whatever happens**: without the
  reference arm, "what the cap cost" stops being a subtraction and
  becomes a story. Every other policy keeps replaying the same flow, so
  the day one beats the live one, the number already exists.
  `book.LIVE_POLICY`, rendered with a ← VIVE marker so the page never
  states a policy the code does not run.

- **THE VERDICT CLOCK IS N-GATED AND WEEKLY, NOT CALENDAR — and phase 3
  calibrates NOW, recalibrated every Sunday** (2026-08-16, Vincent, in
  three steps: *"4 semaines c'est trop. Notre asset le plus précieux
  est le temps. Il faut qu'on soit plus agile. A la semaine"*, then
  *"ok avec ta proposition de calibrer maintenant et recalibrer chaque
  semaine. L'approche itérative en cycle court est la bonne approche de
  manière générale au stade du projet"*, then — after the comex round
  he required first (*"je veux que tu valides avec les ia et le comex
  d'abord"*, 4/4 voices, docs/consult/2026-08-16-weekly-cadence-phase3-
  answers.md) — arbitrating the one divergence: *"Ok go avec B"*.)
  **What replaced the 4/8/12-week milestones** (INTRADAY-CYCLE.md §7 is
  the reference): event-based criteria — first dominant term at the
  first READABLE Sunday read (8 resolutions per side, the chain's own
  floor); a lever judged at the next readable read of its counterfactual
  arm; product-vs-raw at pooled N≥40, dateless. A calendar gate either
  waits past a readable term or forces a coin-flip below the floor —
  the floor is the gate, the date never was.
  **The persistence bar (option B, his level)**: a term motivates a
  bump of the LIVE rule only after its sign held **3 consecutive
  readable Sunday reads OR N ≥ 16 per side** (`optimise.PERSIST_READS`
  / `PERSIST_N`). The OR-form adapts to throughput instead of betting
  on it. Witness wirings stay free — at zero capital the expensive
  error is the false negative (2026-08-11 doctrine).
  **The comex's three locks, all wired the same day**: (1) the
  persistence counter is DERIVED from an immutable Sunday-read journal
  (`data/stage7_reads.jsonl`, one line per read even when nothing is
  readable, sealed with the card-journal hash — a counter nobody
  journals gets manipulated without intent, 4/4); (2) the P3 invariant
  — no bump of the live selection rule without a candidate rule
  pre-registered (axes, expected sign per axis, form, cut date), judged
  on future cards only, ONE active candidate at a time; enforcement at
  registration ships with the first candidate, not speculatively;
  (3) a stall alert when nothing is readable and N stopped progressing
  — silence is not absence of a problem.
  **Phase 3 machinery** (`analysis/axis_calibration.py`, Sundays):
  per-axis SIGN CHECKS only — fitted weights explicitly forbidden under
  N<40 per axis — net-of-friction means (FRICTION_R imported, never
  copied), deterministic bootstrap CIs, the set sealed by cut date +
  journal hash, and the six axis-looks billed to the shared denominator
  as six entries. An instrument that reads, never a rule that acts: a
  candidate rule is born only by registration.
- **THE SHADOW IS ZERO-COST — generation, judge and panels stop too**
  (2026-08-16, Vincent: *"comme les briefs sont en shadow, ils ne
  génèrent plus de coûts ? Si c'est le cas je veux qu'on passe à zéro à
  moins que ça empêche de faire tourner l'agent de trading"*). The
  shadow cut DELIVERY only: Sonnet generation (2 swing briefs/day + the
  weekday intraday), the judge and the daily panels kept paying
  ~$30-45/month for briefs nobody received. **The verification preceded
  the decision**: the trading agent's whole loop — scan, card
  emission/resolution, R chain, prereg, Sunday stage 7, calibration,
  dashboard, AGENT bot — consumes zero LLM by construction, so cutting
  to zero blocks nothing. **What stops**: brief generation (and with it
  the swing-cohort and 2R-control accumulation — the product already
  under repair), judge, panels, chart vision. **What stays paid**:
  `harvest_x` (stage 1 OF the agent, ~$1.50/mo) and the QA gate (build
  cost, per merge). **The wiring**: `OI_SHADOW_ZERO=1` beside
  `OI_SHADOW=1` in the three runners (in the repo, like the shadow —
  a cost decision reads where decisions read); `shadow.zero_cost(env)`
  is subordinate to `is_shadow` (an orphan zero flag is inert); the
  guard sits at the generation threshold in `_run_asset`, same spot as
  the daily budget cap, so it covers the 06:30 run, the 13:00 intraday
  and event_check's overnight regen through one site. Everything before
  it still runs: state assembly, the market_history archive (daily and
  unrecoverable), card resolution, level tracking, check-ins ($0), the
  dashboard. **`product_is_alive` changes instrument, not meaning**:
  under the zero notch, "no fresh full brief" is the decision — the
  check reads pipeline liveness off market_history freshness instead,
  and stale stays a hard red. Exit: remove both export lines in the
  three runners in the same PR (pinned by tests, like the shadow).
- **THE READER PRODUCT IS IN SHADOW — it runs, it no longer publishes**
  (2026-08-15, Vincent: *"Ok avec A"*, on the unanimous recommendation of
  all four comex voices, which scored the state of the product 2/5 · 2/5
  · 2/5). **The fact that decided it**: the reader product loses
  **−0.473R per trade** and a mechanical 2R control beats it (−0.166R;
  on BTC, −0.123 against −0.516). Publishing losing briefs while the
  measurement is being repaired was defensible to no seat — the CPO:
  *"le lecteur reçoit des briefs perdants aujourd'hui ; geler ou passer
  le produit en shadow jusqu'à ce que le maillon sélection soit mesuré
  proprement est la seule position défendable"*.
  **Shadow is not a freeze, and the difference is the whole point**:
  generation, gate, lint, `briefs/`, card EMISSION and RESOLUTION, the
  dashboard, the panel, the smoke and the AGENT bot all continue — the R
  keeps accumulating, which is what lets the phase-4 clock start. Only
  the BRIEF bot goes quiet.
  **The cut is by DESTINATION, not by call site**: the runner carries
  ~15 `telegram_send` calls, and a shadow that misses one publishes a
  losing brief while believing it is silent. `shadow.wrap_send` replaces
  the send function once, at the entry point, and mutes the BRIEF
  tokens — the two-products/two-channels boundary of 2026-08-06 doing
  the work. A call site added tomorrow is covered without anyone
  thinking about it.
  **It is ARMED IN THE REPO, not in `.env`** (`export OI_SHADOW=1` in
  both runners): a product decision belongs where it can be read, not in
  a secrets file nobody re-reads. health_check fails if it is armed in
  one runner and not the other — a half-applied decision publishes what
  it claims to silence.
  **And it is VISIBLE**: the dashboard carries the banner above every
  figure, asserted by health_check. A reader who stops receiving briefs
  with nothing said anywhere cannot tell a DECISION from an OUTAGE, and
  this project has already paid two days of dead product nobody saw.
  **Exit condition, written on the day of entry** so the shadow cannot
  become a permanent freeze nobody decided: when the selection link is
  properly measured (phase 1 repaired, phase 2 pre-registered) — and it
  is Vincent's call, never the agent's. Plan of record:
  **docs/PLAN-FINIR.md**, whose four phases each cite the seat that
  asked for them.
  **What the comex corrected in the agent's framing** (worth carrying):
  the expensive defect was neither throughput nor the threshold, but a
  *causal chain break between "candidate" and "measured"* — `axis_gate`
  killing setups with no trace, and the attribution reading the twin arm
  (n=2) instead of deriving on the raw population (n=17) that already
  carries the score. **A population-definition problem before an alpha
  problem.** And the order that follows: measure first, tune second —
  rebuilding selection rules before repairing the reading that measures
  them is the drift the CEO seat named outright.

- **THE RIGHT COMEX SEAT IS CONSULTED BEFORE A SOLUTION IS PROPOSED, NOT
  AFTER** (2026-08-15, Vincent: *"Je veux que tu consultes
  systématiquement les membres du comex approprié avant de proposer des
  solutions à partir de maintenant"*, in the same breath as *"je ne
  comprends pas les arbitrages que tu me demandes de faire"* — the two
  are one complaint, and the second names the cost of the first).
  **The order that was wrong**: the agent designed the answer, wrote it
  up as a decision doc, and sent it to a seat for a score. A seat asked
  to grade a finished plan can only rate the plan it was shown; it
  cannot say "you framed the question wrong", which is exactly what
  happened on 2026-08-14 — ChatGPT's seat had to volunteer *"le problème
  racine est la gouvernance d'évolution"* under a heading called *"ce
  que vous n'avez pas vu"*, because nothing in the format invited it.
  **The order now**: the FACT is established (measured, cited), the
  QUESTION goes to the seat, and the proposal is written AFTERWARDS,
  from the answer. What reaches Vincent is then one arbitrage he can
  read, not a design already sunk.
  **Which seat** — the same mandate grid the comex already carries:
  architecture and silent failure modes → CTO; reader value, scope and
  what an arbitrage costs the product → CPO; measurement integrity and
  adaptive drift → Risk; anything monetisation → CRO; reading
  experience → CDO; spend → CFO. Several seats when the question spans
  them; the multi-AI comex lens when it is a whole plan.
  **What does NOT need a seat**: a bug fix, a test, a doc, a renderer
  detail, or executing a decision already taken. A rule that covers
  everything gets ignored — this one covers PROPOSALS, i.e. anything the
  agent would ask Vincent to arbitrate or would build as a new shape.
  **The regularity to carry**: an AI asked to grade a plan grades the
  plan. Asked a question, it can answer a different one — and the
  different one is usually the expensive one.
  **And the verdicts are PERSISTED** (same day, same complaint one level
  down): every seat answer so far lived only in an ephemeral GitHub job
  log, so answering "what did the CTO say" required archaeology on run
  ids, and two CTO rounds had silently FAILED without anyone noticing.
  A verdict nobody can retrieve is a verdict that was not rendered.

- **NOTHING MERGES WITHOUT THE QA GATE** (2026-08-13, Vincent, after a
  day in which seven defects were found in PRODUCTION — *"Tu trouves
  des problèmes et des bugs à chaque message"* — then arbitrating the
  scope himself: *"Le passage QA n'est pas un comex. C'est un leader
  dans l'équipe du cto, qui est piloté avec sonnet, pas fable. Et il
  doit faire un gate complet. Rien ne merge sans passage qa"*).
  `analysis/qa.py --base origin/main` runs between the tests and the
  merge, every time; exit 0 merges, exit 1 is fixed in the SAME loop.
  **It fails CLOSED** — an unreadable verdict, an empty answer or a
  dead API all BLOCK, because a gate that passes when it cannot judge
  is decorative, which is the R-10 class one level up.
  **Why it is not `/code-review` twice**: the six questions are derived
  from the 13 August defects, not from a quality checklist, and code
  review alone would have caught ONE of the seven. The other six were
  GREEN — 1192 tests passing, health_check at zero failures,
  `systemctl status` on `active (running)`, the cron firing every five
  minutes. A daemon ran half an hour writing ZERO BYTES; an aggregator
  never started once and said so in the log every five minutes for
  hours. Nothing was false; everything was mute. So the gate asks one
  question — **is the evidence that this works REAL or merely
  ASSERTED?** — through six lenses that each carry the name of a real
  incident: effect-not-invocation, is-the-nominal-case-the-losing-case,
  who-reads-the-output, does-it-reach-production, green-by-absence,
  twin-surfaces.
  **Why a role and not a seat**: a comex gives weighted opinions, a QA
  renders a VERDICT on a diff. It sits in the CTO's team — the CTO
  answers BEFORE ("what breaks quietly, by design"), QA answers AFTER
  ("is the proof real"). **Sonnet, not Fable** (Vincent's call): defect
  volume against a written grid is exactly the 2026-08-10 model policy,
  Fable stays for frontier judgement.
  **AND NO FALLBACK** (2026-08-15, Vincent: *"CE N'EST PAS NORMAL
  D'UTILISER FABLE"*): the gate passed the shared model tuple, whose
  second entry is Fable, and `_anthropic_call` switches to it whenever
  Sonnet errors OR returns empty. That fired on every pass of that day —
  about ten times, at 3-5x the price. The warning line existed and
  prevented nothing: **an alert that does not block is a cost decision
  annulled by an exception nobody reads.** The gate now takes
  `(QA_MODEL,)`, a one-element tuple, and a model failure BLOCKS — which
  is already its doctrine everywhere else (unreadable verdict, empty
  answer, dead API). Buying a more expensive judge to route around a
  failure was the one exception, and it was silent. The silence is
  closed too: `_anthropic_call` now prints WHY it falls through — the
  error, or an empty answer with its token budget — because the cause
  was swallowed with the exception and nobody could tell an API overload
  from a starved reasoning budget.
  **The regularity to carry**: five of the seven defects were shouting
  their own error, in writing, continuously, into a log or a status
  page that nothing reads. The expensive gap in this project is not
  correctness, it is the distance between "the code is right" and "the
  deployed thing is doing its job" — and `health_check` cannot close it
  alone, because it greps SOURCE TEXT and can never observe that a
  daemon wrote zero bytes.
- **EVERY ARCHITECTURE DECISION GOES THROUGH THE CTO SEAT,
  SYSTEMATICALLY** (2026-08-13, Vincent: *"Toute décision d'architecture
  doit dorénavant être validé par le cto systématiquement"*, after the
  seat was added mid-session and immediately found two silent deaths
  nobody else had: the OOM killer on a 961 MB box, and a disk filled by
  an unbounded WAL).
  **Why the seat had to exist at all**: the first architecture round ran
  a six-seat comex — CEO, CPO, Risk, CRO, CDO, CFO — and the two whose
  mandate is monetisation and reading experience answered, correctly,
  that a WebSocket daemon had no bearing on either. **A committee with
  no engineer cannot arbitrate an engineering decision**, and this
  project's expensive failures are all engineering ones: things that
  break in silence. The seat's mandate is exactly that — failure modes,
  operational debt, maintainability, WHAT BREAKS QUIETLY.
  **What counts as an architecture decision** (narrow on purpose: a rule
  that covers everything gets ignored, a rule that covers nothing gets
  bypassed): introducing or removing a long-running process or service;
  changing how data is PERSISTED (format, atomicity, retention); changing
  a transport or a data source; adding a production dependency; changing
  failure, restart or supervision semantics. **Not** architecture: a
  detector's parameters, a renderer, a threshold LEVEL (that is Vincent's
  own clause), a doc, a test, or a bug fix inside an existing shape.
  **The regularity that earned this**: the round-1 recommendation was
  `Restart=always`, and the reference implementation is built AGAINST it
  — a service restarting silently for ever is the failure this project
  pays for most. No seat caught that until an engineer was in the room.
  Panels validate, they never decide (2026-08-12 clause) — but an
  architecture decision that never met the CTO seat has not been
  validated at all.
- **WHAT THE SYSTEM LOOKS AT IS VINCENT'S CALL TOO — AND A RULE IS
  NOT A DERIVATION** (2026-08-13, Vincent, rejecting an instrument list
  the agent picked on its own: *"Pas d'accord avec les instruments. Je
  ne veux pas AVAX. Utilises HYPE à la place. Tu peux aussi ajouter
  ZEC. Pour ce genre de décision je m'attends à ce que tu le demandes
  de valider"*). The 2026-08-12 clause said every threshold that
  REFUSES something is his to set. This extends it in the direction
  nobody had named: **the SCOPE of what the lab observes is his too** —
  which instruments, which venues, which universe. A choice that adds
  is as much a product decision as one that removes, because it decides
  what may ever be discovered.
  **The specific error, owned**: the agent shipped seven instruments
  under the banner *"chosen by a rule, not by taste — the most liquid
  perpetuals quoted on both venues"*. That sentence made a judgement
  call look checkable. It was not: the rule was picked BY the agent, to
  justify a list picked by the agent, and Vincent's own choices (HYPE,
  ZEC) are not the most liquid anything — HYPE is not even on Binance.
  The anti-cherry-picking guarantee never needed the liquidity rule at
  all; what it needs is that the list be FIXED AND DECLARED BEFORE the
  cards resolve, which is true of any list, his included.
  **The regularity to carry**: an objective-sounding selection rule
  invented alongside the selection it justifies is decoration, and it
  is worse than an admitted judgement call because it discourages the
  challenge. Say "I chose these, here is why, validate" — and wait.
- **EVERY RESTRICTIVE RULE IS VINCENT'S CALL; BUILD THE REST**
  (2026-08-12, closing the day on which three rules were deleted —
  the two-account bar on ideas, the ~1-wiring-per-fortnight quota, and
  the 2-setups/day floor: *"continue jusqu'à ce que tout le plan soit
  en prod et que le cycle d'itération du R fonctionne. Demande-moi
  quand il faut trancher. Valide ce que tu fais avec les IA. Si les
  règles ou filtres sont trop restrictifs je veux trancher moi-même"*).
  Three standing clauses. (1) **RUN LONG**: build the cycle through to
  production without asking permission for ordinary work. (2) **ANY
  THRESHOLD THAT REFUSES SOMETHING IS SURFACED, NEVER IMPOSED** — the
  machinery is the agent's to build, the level at which it bites is
  Vincent's to set. This includes stage 5's portfolio rules (max
  simultaneous exposure, correlation veto), any promotion bar, and any
  emission filter. (3) **The AI panel VALIDATES, it does not decide** —
  and the day's evidence is why the distinction matters: all three
  deleted rules came from panel suggestions adopted because they LOOKED
  like rigour, and the same day Grok's three cost recommendations all
  reduced spend by NARROWING THE APERTURE (an account whitelist, a
  `min_faves` search filter, a strength-based stopping rule). **The
  regularity to carry: an AI asked to make a system more rigorous or
  cheaper will propose seeing less.** In a discovery stage that is the
  expensive direction, so a proposed restriction needs a demonstrated
  cost of NOT having it, and goes to Vincent either way.
- **THE OBJECTIVE IS RE-DEFINED TOGETHER, ON A CADENCE — and the
  NORTH STAR IS TO MAXIMIZE R** (2026-08-12, Vincent: *"Ça vaut le
  coup de redéfinir ensemble régulièrement l'objectif. Enregistre ça
  pour le futur. Ça évitera de perdre du temps et d'optimiser les
  mauvaises choses"*, after stopping a five-round scored loop with
  *"Ça tourne en boucle. J'ai l'impression qu'on n'est pas aligné sur
  le produit"*). **The intraday trading agent is a DAILY CYCLE of
  seven stages** (Vincent's own definition, adopted verbatim):
  discovery of trade ideas → categorisation → trade-plan definition →
  trade selection → **execution** → analysis and learning →
  optimisation of the plans, the selection and the setups. The metric
  that arbitrates every trade-off is **cumulative R**.
  **The diagnosis, owned**: the agent had been building a RESEARCH
  APPARATUS whose output is a trustworthy verdict, not an agent whose
  output is R — so three days went into hardening stages 6 and 7,
  which never produce a single R, they only measure it cleanly, while
  stages 1 and 5 stayed empty. A system optimised against the false
  positive produces family deaths, not R. Two structural consequences:
  (1) R is measurable at ZERO capital (a card is 1R of risk, every
  resolution is journalled in R), so "maximise R" is executable today
  and is not blocked on money; (2) with R as the north star the
  priority order inverts — R can only come from stages 1 and 4
  (finding candidates, choosing well among them), which were the two
  least built. **Execution is IN SCOPE as stage 5, SIMULATED**
  (Vincent, arbitrating the three readings: *"Ok pour ta
  recommandation 1"*) — the agent takes its selected cards, measures
  fills, latency and slippage, and cumulative R becomes the day's
  metric; zero capital, which is exactly what CAPITAL-RULES.md already
  demanded (paper-live before any euro). The "execution is a separate
  app" clause still governs REAL capital, not the simulated stage.
  **The cadence**: the objective is re-stated and challenged at the
  Sunday weekly review (a line in WEEKLY-REVIEW.md, before the audit
  angles) and MANDATORILY at every round boundary — the question is
  "what is this product for, and is what we are building the shortest
  path to R", not "is the current plan well executed". Plan of record
  for the cycle: **docs/INTRADAY-CYCLE.md**.
- **A DEATH IS REVISABLE WHEN THE INSTRUMENT IS DEMONSTRABLY FAULTY —
  P3 ADOPTED** (2026-08-11, Vincent: *"Ok je valide"*, after
  *"ne rien changer à cause d'une règle alors qu'on sait qu'il faut
  changer c'est stupide"*): the standing rule "one grid, one verdict,
  no reparametering" presupposed the instrument was CORRECT. It was
  not, twice — and a real setup family (sweep-reclaim, one of trading's
  most standard patterns) stayed dead through two passes. The
  distinction now: **reparametering** (same instrument, new parameters,
  until green) stays FORBIDDEN — it is the definition of data mining;
  **re-measurement** (the instrument was faulty, redo with the
  corrected one) is MANDATORY. The guard that stops "the instrument was
  bad" becoming a universal excuse: a re-measurement requires a
  **DEMONSTRATED defect** — a cited, verifiable line of code or a
  written derivation — never an invoked doubt. The burden falls on
  whoever wants to reopen. Full protocol, diagnosis and the other three
  rules (P1 calibration of a rebuilt instrument, P2 findings become
  executable tests, P4 adversarial review of death verdicts) in
  **docs/RESEARCH-INTEGRITY.md**; the findings register with its tests
  is docs/RESEARCH-FINDINGS.md. Structural reason this was needed: the
  project guarded heavily against FALSE POSITIVES (pre-registration,
  veto lines, N floors, forward-only) and not at all against FALSE
  NEGATIVES — while its actual problem is finding nothing, which makes
  the false negative the expensive error. Both re-measurements made
  under this rule cite a demonstrated defect: the `grade` pooling
  (R-01) and the underivable veto line (R-04, now computed from
  declared constants at -0.875R instead of a chosen -0.15R).
- **GALAXY ROADMAP ADOPTED; ALTS UNLOCKED; THE FOUR LESSONS ARE
  DOCTRINE** (2026-08-09, Vincent: *"une galaxie d'agents qui track
  bitcoin et altcoins… Ok pour ton plan. Go."*): the reference doc is
  docs/GALAXY-ROADMAP.md (4 étapes; its **Statut** section is the
  plan's single source of truth, updated every shipped batch and
  rendered verbatim on the dashboard — that is how Vincent tracks
  progress at any moment). Doctrine: (1) data-advantage first, (2)
  multi-instrument by default, (3) the factory before the strategy,
  (4) volume of ideas (1-5% survive; deaths counted in the search
  ledger). **The SOL/alts refusal is LIFTED** — instruments extend
  BTC/ETH → SOL + liquid Binance alts at étape 2; RWA (tokenized
  stocks/commodities) on the exploration watchlist. Posture (Vincent):
  TIME is the scarcest asset; a small-capital launch is acceptable
  tuition when the moment comes — CAPITAL-RULES stays the frame,
  ceremony is not.
  **RE-STATED AS A STANDING BRIEF TO THE CPO SEAT** (2026-08-15,
  Vincent: *"Le cpo doit garder en tête que le temps est notre asset le
  plus précieux"*, after a comex round whose four voices converged on a
  7-to-14-day freeze). It is wired into `COMEX_PROMPT`, not left in this
  file: a seat only reads what it is handed. The clause it adds is
  narrow and testable — **any recommendation to WAIT (a freeze window, an
  extra round, a multi-stage validation) must price what the waiting
  COSTS, not only what it protects.** A seat that prices one side of the
  ledger is not arbitrating, it is deferring. Vincent has already ruled
  against a unanimous panel on exactly this axis (2026-08-09: *"Je ne
  suis pas convaincu. Je n'ai pas le temps d'attendre des semaines"*),
  and he was right — so the cost of delay belongs IN the seat's mandate
  rather than as a correction applied afterwards.
  **HARDENED 2026-08-23 — NO SOLUTION THAT REQUIRES WAITING; STARTUP
  MODE** (Vincent, on the weekend round: *« Qu'est-ce que ça coûte de
  faire tourner le week-end en parallèle ? Le temps est l'actif le plus
  précieux. Enregistre. Je ne veux plus de solution qui nécessite
  d'attendre ok ? Le CPO doit bien l'intégrer. […] Le but est
  d'augmenter le débit. Il faut être en mode startup »*). Pricing the
  wait is no longer enough: the DEFAULT shape of any proposal is the
  one that starts learning TODAY — parallel observation, witness arm,
  incremental delivery — and a solution whose first data point only
  arrives after a wait gets reformulated before being proposed. Wired
  into COMEX_PROMPT the same day (a seat only reads what it is
  handed). Corollary he stated in the same breath: the goal is
  THROUGHPUT (N per week) — weekend-specific setup families are a
  standing discovery target, not an afterthought.
- **BACKTESTS ARE A VETO, NEVER A PROOF; THE LAB IS FORWARD-FIRST**
  (2026-08-09, Vincent, closing the day's research loop: *"on change
  l'objectif des backtests. Ils ne servent plus à valider des setups
  et le plan. C'est un outil de veto mais pas central dans la prise de
  décision"* — after his diagnosis *"si tu te bases sur les data
  seulement et qu'en plus elles ne sont pas fiables, ça devient
  compliqué"*): the power math (±0.4R CI at n=20 OOS) means a replay
  can kill big losers and leaks but cannot certify thin edges — so no
  launch is justified by a passing gate alone. Validation = FORWARD:
  many witness arms in parallel (zero cost, zero reader), pre-
  registered reads, data we control end to end. The funding_fade
  candidate was DEMOTED to witness before launch under this doctrine
  (Vincent: funding is the least reliable indicator); the candidate
  slot stays empty until a selection-first proposal (his thesis: the
  edge lives in trigger/selection — regime + structure + spot/perps/
  options positioning + spot/perp CVD) is panel-validated. The HL
  top-trader on-chain study feeds it (v1 lesson: top-ROI accounts'
  visible intraday perp legs LOSE — their ROI lives in holds/hedges).
- **INTRADAY-2.0 DEAD AT ITS GATE; 2.1 IS A FORWARD EXPERIMENT**
  (2026-08-09, the full-day research loop under Vincent's mandate
  *"continue jusqu'à ce que tu trouves un produit intraday positif"*):
  the deterministic gate killed 2.0's two families for market reasons
  (after a code-review pass fixed 10 instrument defects — a family
  must die for market, not arithmetic, reasons); the 2.1 loop (Grok/
  Gemini practitioner consult → 4 flow-first families → 3 counted
  iterations + comex scoring 3/3/3.5/3) burned a fake +0.50R edge
  (router lookahead, caught by the comex and the causal re-run) and
  left ONE survivor: **funding_fade@95** (+0.23-0.30R OOS n=20,
  leak-impossible by construction, evidence graded exploratory). The
  framework-assumption audit answered Vincent's design challenge:
  management overlay guilty (removed — the experiment runs UNMANAGED,
  BE/scratch as virtual arms), R:R bar and the causal router
  acquitted, maker cost model adopted where executable. The
  experiment: candidate funding_fade BTC+ETH + per-regime witness
  arms (absorption/vwap-causal/funding@92), agent-bot only,
  EXPLORATORY-flagged, kill at N=30/freeze +0.10R@N=40; detection
  runner ($0 cron, no LLM) is the next build. intraday-1.0 continues
  unchanged. Witness ≠ caution: with zero capital all arms run in
  parallel; the label only controls what may COUNT as evidence
  (anti-survivorship). docs/INTRADAY-2.1-LAUNCH.md is the plan of
  record; the search ledger is the denominator of every claim.
- **INTRADAY-2.2 FORWARD LAB SHIPPED — "GO SUR LES 3"** (2026-08-09,
  Vincent, arbitrating the three docs/INTRADAY-2.2-SELECTION.md
  decisions after its comex round scored 4/4/3): all three GO — the
  selection-first forward lab, the smart-money archiver (top-ROI HL
  cohort, ~15min poll, archive-only until its own ablation), and the
  2-8h hold-hours reframe as the intraday identity. Two independent
  Claude sessions built this the same day (both reacting to the same
  "Go sur les 3"); the one in `src/openinterests/intraday/detect22.py`
  + `scripts/intraday_scan.py` (PR #212) shipped first and is the one
  in production — it ran the doctrine-required backtest-veto pass
  (`analysis/veto22.py`) BEFORE wiring anything live, which found T1
  sweep-reclaim fails (−0.166R net, n=85, below the pre-registered
  −0.15R line) and correctly froze it out; only T3 capitulation fade
  is wired. The parallel session's version (PR #213) skipped that veto
  step and was closed unmerged once the collision surfaced. All 2.2
  setups journal RAW+SELECTED pairs plus a null arm to
  `data/filtered_cards.jsonl` (ruleset `intraday-2.2`, unmanaged) —
  ALL WITNESS, no candidate slot until a pre-registered promotion read
  at pooled N≥40 (`analysis.intraday22_read`, not yet built). A
  follow-up code-review pass on the merged PR (2026-08-09) found and
  fixed: `MODEL_ID` still read `"detector-2.1"` for 2.2 cards
  (provenance mislabel, corrupts the `(lexicon_version, model_id,
  timeframe, asset)` cohort key); `refresh_oi` made one unpaginated
  fetch against an endpoint that hard-caps at 500 rows/call, silently
  dropping the older two-thirds of the 3-day cold-start lookback (same
  pagination-hole class `refresh_candles`/`refresh_perp` already
  guard against); `oi_fetcher` had no test-injectable seam, so every
  scan_once test call was silently hitting the real network; a dead
  `_card_from_setup`/`SLA_S` (leftover from the removed 2.1 candidate
  path) risked being reused to accidentally wire a future candidate
  straight to `cards_path`, breaking the witness-only doctrine.
  docs/INTRADAY-2.2-SELECTION.md is the plan of record.

- **TWO LAYERS, THREE ROLES — the reading grid for every feature**
  (2026-08-02, Vincent, confirmed twice): the BRIEF layer has two users —
  the reader (prose, chart, post-mortems, judging) and the agent (the
  structured read its measurement machinery consumes); the TRADING layer
  has ONE user — the agent (plans, cards, journal, executor). Every new
  feature must answer "which user, which layer" before existing.
  Confirmed boundaries: (1) reader ratings 1-5 evaluate the BRIEF layer
  only and NEVER become a trading-layer signal; (2) governance at round
  boundaries = the agent PROPOSES (slice analysis, selection-v2
  hypotheses, next round pre-registered), Vincent ARBITRATES (go/no-go,
  budget, risk) — agent autonomy grows only as its rounds prove
  convergence.
- **Swing-first** (2026-07-28): the reader trades swing. Full Swing Brief on
  Monday/Thursday (UTC); every other day a $0 deterministic check-in; a daily
  candle CLOSE beyond a standing trigger regenerates a full brief same-day.
- **Explicit trade plan is allowed** (2026-07-27): conditional only
  (Trigger/Then/Confirmation/Invalidation), every number state-backed and
  gate-checked. No sizing, no unconditional calls.
- **R:R minimum is 2** (2026-07-30, Vincent): a branch whose first-target
  R:R is under 2 renders with an "observation only" flag; the prompt asks
  for structural invalidations targeting R:R >= 2. Never dress a ratio.
- **Setup grades A/B/C** (2026-07-30): each branch declares a grade under a
  fixed rubric (confluence + R:R >= 2 + flow confirmation); it renders in the
  branch head and maps to card confidence (A high / B mod / C low) — the
  calibration breakdown in the cohort report tests whether grades order
  outcomes. No subjective probabilities — grades are the falsifiable form.
- **Setup Cards** (SPEC-setup-card-v1.md): every gated brief emits immutable,
  hashed prediction cards derived from the read (never LLM-extracted), auto-
  resolved against Hyperliquid 1h candles. Falsifiability layer — no capital.
- **Two semantics coexist on purpose**: brief triggers act on the daily candle
  CLOSE ("a wick doesn't count"); cards fill on TOUCH. `Previous call`
  measures the brief's rule, cards measure the touched plan.
- **Levels are frozen per session** (2026-07-30, Vincent): a same-day
  regeneration reuses the day's first brief's decision levels (levels block,
  weekly/30d value edges, gamma flip, AVWAP) — hashed cards must resolve
  against the plan of record, not levels that drift run-to-run. Live data
  (spot, OI, funding, IV) stays fresh; derived distances are recomputed.
- **Intraday product v1: Day Trade Brief** (2026-08-01, Vincent — "je préfère
  lancer l'intraday le plus rapidement"; renamed from "Tactical" 2026-08-02:
  "tactical ne veut rien dire pour un trader" — the -tactical artifact suffix
  stays as internal identifier): BTC-only session brief at 13:00 UTC
  (pre-New York), WEEKDAYS ONLY (2026-08-02, Vincent — weekend tape is thin;
  hard weekend guard in the runner + crons 1-5; primary fire = VPS crontab,
  self-installed/refreshed by run-intraday.sh — GitHub schedule fired 1h39
  late on day one and is now a $0 fallback behind flock + skip-if-published),
  on the SAME BTC bot as the swing brief (one bot per ASSET,
  both horizons — Vincent's UX call). OI_PROFILE=intraday → INTRADAY_OVERRIDE prompt (4h-candle-
  close triggers, session furniture legitimate, ~12h horizon, 0.2R friction
  honesty), "-tactical" artifact suffix (never collides with swing caches or
  the swing-only globs: check-ins/event check/panel), integrity gate judges
  triggers on the last 4h close (not daily), cards emit in the "intraday"
  cohort (12h expiry, 5m resolution; dedupe is per-timeframe), track-record
  lines are cohort-filtered. Fired by .github/workflows/intraday.yml (cron
  13:00 UTC → SSH → deploy/run-intraday.sh; marker deploy/.intraday for
  manual runs). Tactical exemplar = the auction gold for v1; the intraday
  cohort answers the selection-layer question in weeks, not months.
- **The scope freeze STANDS** (2026-08-08, Vincent, closing the question
  the dashboard opened): *"non le gel n'est pas levé. C'était une exception
  car sinon on construisait quelque chose qui n'avait pas de sens. Ne
  restons pas buter non plus par principe. Il faut rester pragmatique."*
  The HTML dashboard is a NAMED EXCEPTION, not a precedent: it was granted
  because the alternative was shipping a state surface nobody could read.
  The rule for the next one is the same test — does the freeze, applied
  here, make us build something that does not make sense? If yes, ask; if
  no, the freeze holds. Everything else stays frozen until the cohort
  verdict: no new data axes, no new products, no SOL, no execution, no
  1h/scalping.
- **THE DASHBOARD SURFACES THE 7-STAGE CYCLE** (2026-08-16, Vincent:
  *"il manque surtout un moyen de suivi. Tracking des étapes, trades en
  cours, performances"*): the last two already existed — Exposition,
  Ce qui est porté and Produits already covered the book and the R.
  What was missing: the three Sunday readings (stage 7, the selection
  census, the axis calibration) were written to `briefs/` with no page
  pointing at them — a reader had to know they existed to find them.
  `_cycle_reports()` reads the LATEST file of each artefact and renders
  it VERBATIM on the dashboard, same doctrine as the roadmap block: a
  derived reading replays the sealed report, it never recomputes it —
  the twin-drift defect is closed by construction, not by discipline.
  Best-effort like every dashboard input: a missing Sunday reading
  (not yet Sunday) costs a line, never the page.
- **THE DASHBOARD IS A PAGE, not a message** (2026-08-08, Vincent:
  *"je préfère un Dashboard html pour le suivi des états… je veux y accéder
  par une url"*, reversing the previous day's destination while KEEPING the
  events/state split): served from the same VPS that runs the bots, over
  HTTPS, behind basic auth. Caddy (one binary, automatic Let's Encrypt,
  ~30 MB on a 961 MB box); hostname `<ip-dashes>.sslip.io` — a wildcard DNS
  needing NO account anywhere, swapped for a real domain in one line when
  there is one. The password is generated on the box, kept in the VPS .env,
  delivered once on the private Telegram chat, and never touches git or a
  job log (asserted by health_check). `no-store` + `noindex`: the journal is
  private during calibration. Written by EVERY run (`_write_dashboard`), not
  only Friday — a page has no cadence, which is the whole reason it beats a
  message, and it removes the accepted cost of the previous arbitration (no
  view of open cards between Fridays). **It READS and never writes**: that
  clause is what keeps it non-contaminating for the round-1 verdict, which
  depends on emission, the resolver and the journal. `deploy/setup-web.sh`
  via the `deploy/.web` marker (a PRODUCTION action, so its own runner, not
  the read-only probe). Its effect check WAITS for the certificate — the
  first install went green on a `000` fired four seconds after the restart,
  before Let's Encrypt could have issued anything.
- **EVENTS vs STATE — the trading agent split** (2026-08-07, Vincent:
  *"s'il y a un use case notification et un use case tableau de bord,
  alors il faut 2 features différentes"*): the agent bot fires when
  something HAPPENED — a card resolved (post-mortem), a card emitted
  today conflicts with one carried. What is CARRIED has no deadline
  during calibration, because no capital moves, so the whole state half
  (positions, EXPOSURE in R, track record, the book's chart) moved to
  the Friday dashboard, which existed for exactly that. A quiet day
  sends nothing. One renderer (`_agent_book`, `include_events=False`
  for the weekly) — a second implementation of the same block is the
  twin-drift defect this project keeps paying for. The dashboard is a
  reviewed PRODUCT now: persisted as `{date}-dashboard.md`, its own
  `DASHBOARD_PROMPT` lens, its own `## Open — dashboard` register
  section, asserted by health_check. Diagnosis: one reviewer scored the
  merged message as a notification and found it bloated, the other as a
  dashboard and found it under-instrumented — both right, about two
  different products.
- **TWO PRODUCTS, TWO CHANNELS** (2026-08-06, Vincent: "ce sont 2 produits
  différents"): the two-layers grid applied to DELIVERY. The BRIEF bots
  (one per asset) carry the brief and its own scorecard — the `Previous
  call` line, judged on the candle close, the brief's own rule. The
  TRADING-AGENT bot (one, both assets — the portfolio view answers
  "another correlated position?") carries every card artefact: live
  positions, cards track record, resolution post-mortems. Wiring:
  OI_TG_TOKEN_AGENT / OI_TG_CHAT_AGENT (envsync secret TG_TRADING_AGENT;
  a private chat_id is the user's own id, so TELEGRAM_CHAT_ID serves).
  Absent the token, everything renders as before. The A/B/C grade left
  the brief with the split (a setup rating is trading-layer; it still
  rides the cards and H-G); net-of-friction R:R and the observation-only
  flag STAY — brief-layer honesty. Chart delivery: chart FIRST, then the
  text (the image is the entry point). Next: a brief chart carrying
  deterministic STRUCTURE (weekly value area, AVWAP — 2-3 elements max)
  vs an agent chart carrying card geometry.
- **Le check-in DIT ce qu'une clôture déclenche** (2026-08-08, Vincent,
  arbitrating two reviewers contradicting each other on the same
  sentence — one filing K-25 when the consequence was missing, the other
  filing C-07 when it was there): naming what a close TRIGGERS is
  mechanical, it reads off the standing plan, and it is allowed. What
  C-07 forbids is a market READING ("sellers no longer in control"). The
  distinction is now in the reviewers' brief, so the clause stops costing
  a slot every round. Each branch names the level, its distance from
  spot, the close that decides it, and what that close does. Extended the
  same evening (Vincent, reversing two of his own refusals): the clause
  names the ACTION — "triggers the short", K-23 — with "(observation
  only)" recomputed exactly as effective_grade computes it when the
  branch's net R:R is under 2, so the check-in never announces a setup
  the plan of record does not offer; and ONE event mention returns (K-10)
  when the event lands before tonight's close — the timing is the
  consequence, `macro.next_event` is the renderer's own pick.
- **Check-in = alerte, pas un mini-brief** (2026-08-07, Vincent, arbitrating
  a reviewer divergence repeated four rounds: one scored the full version
  4,5/5 and asked for MORE, the other 2/5 and asked for one sentence). The
  Swing Check is three lines: the posture, the distance to the NEAREST
  trigger, the standing brief + next brief. Gone: Status, Spot, the
  two-row Triggers block, the event-risk line, the bias clause. What each
  side of the range means is the BRIEF's job — the accepted cost is that
  the other side is no longer summarised in the check-in.
- **Agent exposure is measured in R, never in euros** (2026-08-07,
  Vincent, on three findings asking for position size): no capital is
  engaged by design during calibration, so a euro figure would be a
  fiction — but a card IS one unit of risk (defined by its stop, every
  outcome journalled in R). The book leads with `EXPOSURE`: open cards at
  1R each, waiting cards as additional risk if filled, upside as the sum
  of the ratios on the table.
- **Charts follow TRADER DISPLAY STANDARDS, per product** (2026-08-07,
  Vincent: "les charts n'ont pas les mêmes objectifs en fonction du
  produit… je veux que tu utilises les standards d'affichage des
  traders"). A trade is drawn with TradingView's long/short position
  tool — entry line, GREEN box to the target, RED box to the stop, net
  ratio — not three lines with TP/SL labels: the area carries the
  semantics, which is why five review rounds could not tell a short's
  target from its stop. The volume profile renders as POC + VAH + VAL in
  one colour (one indicator, not three levels). The current price is the
  library's own last-value line + axis tag. The plan occupies the empty space
  to the RIGHT of the candles (the future, where TradingView draws a
  trade not yet taken); market context is labelled on the left. Per
  product: the BRIEF chart answers "where are we and what would make me
  act" (structure + the two conditional branches); the AGENT chart
  answers "what am I carrying" (the book, each card its own box
  including the waiting ones, no market structure). **The plan is drawn
  by the library, not by hand** (2026-08-08, Vincent: *"pourquoi tu
  n'utilises pas les éléments natifs de TradingView ? On perd du temps
  à réinventer la roue"*): Lightweight Charts ships no indicator and no
  drawing tool — those live in the licensed Charting Library, which
  would recompute its own numbers from a datafeed, and the picture must
  show the numbers the brief states and the cards hash. But its
  `attachPrimitive` API exists for drawing in price/time space and we
  were using it zero times. So LAYOUT stays ours (every placement rule
  is a closed finding) and PAINTING is the library's canvas: the pane
  clips natively, and the layout is published on `window.__plan` so the
  render tests measure the object the renderer paints from. The plan
  space holds THREE boxes at a phone's width — measured, not guessed —
  so the book chart draws the nearest three and the footer counts the
  rest (`+N further out, not drawn`): no silent cap, the same rule the
  book's queue already follows. The no-trade band is no longer shaded — its edges
  ARE the two entry lines, and the header names it. **CUSTOM CHART WORK
  IS STOPPED** (2026-08-08 soir, Vincent: *"la référence c'est
  TradingView… ça reste du bricolage. Pour moi arrêtons d'optimiser cette
  partie en custom"*): the current renderer is frozen except bugs, no
  more panel rounds on chart pixels, and the direction is NATIVE
  TradingView — the licensed Advanced Charts widget (free, application
  required: Vincent's action), our own datafeed serving our own candles
  so the numbers stay the brief's, the native long/short position tool
  drawn via its API; spike when the license lands, Playwright screenshot
  pipeline unchanged. Same evening, images in hand: the
  pill carries STATE AND SIDE again (V-77 re-reversed — one chart per
  card killed the width constraint that forced state-only).
- **One asset per Telegram chat** (2026-08-01, Vincent): per-asset bots via
  OI_TG_TOKEN_<ASSET> / OI_TG_CHAT_<ASSET> in the VPS .env (BotFather-made;
  absent -> default bot, fully backward-compatible). Weekly report stays on
  the default bot.
- **Manual ratings retired** (2026-08-03, Vincent: "overkill et trop
  subjectif" once the automated loops existed): the whole 1-5 Telegram
  rating loop is gone — footer ask, ratings ingest + per-bot offsets,
  message-id map, weekly-report reader line, CLI rate prompt. Quality
  feedback = judge score + multi-AI panel + cards; reader feedback arrives
  directly in the build conversation. data/ratings.jsonl stays as a frozen
  archive (in DATA_KEEP/backup). The two-layers principle stands for any
  future reader-feedback channel: brief-layer only, never a trading signal.
- **Comex review package** (2026-08-05, Vincent "go sur tout"): (1)
  docs/VICTORY-CONDITIONS.md — the three verdict outcomes (H1 fort / H0
  persistant / zone grise) pre-committed BEFORE any verdict, incl. the
  two-H0-rounds sunk-cost guard; (2) docs/CAPITAL-RULES.md — engagement
  rules pre-committed at zero capital (verdict + paper-live before any
  euro, tiny initial size, −10R kill-switch, one lever at a time,
  model-change resets size); both are agent DRAFTS — Vincent amends,
  edits after the triggering events are recorded deviations; (3)
  fill-overlap independence disclosure pre-registered in
  ROUND-1-HYPOTHESES.md (N effectif < N nominal; cluster bootstrap at
  the readout — analysis-only); (4) **Friday reader-value ritual**: each
  Friday after the dashboard, the agent asks ONE open reader-value
  question in the build conversation (brief-layer only, NEVER a trading
  signal — replaces the retired ratings as the reader-feedback channel).
  **Comex cadence** (Vincent asked for a weekly comex): folded as a
  weekly checkpoint into the Sunday review (WEEKLY-REVIEW.md step 6,
  one line per seat incl. a standing CRO/revenue seat — revenue is 0 by
  design during calibration, the seat tracks revenue READINESS — and a
  standing CDO/design seat, 2026-08-06 Vincent: owns the reading
  experience, instrumented by the vision chart-review + panel
  copywriting scores; design serves the decision, never
  engagement/false authority); the full comex review re-runs at round
  boundaries.
- **Journal private during calibration** (~2-3 weeks from 2026-07-28), then
  decide on publication; hashes prove anteriority retroactively.
- **VALIDATION.md (pre-registered H0/H1 protocol) is deferred** until the end
  of calibration — swing verdict needs ~6 months; do not freeze the read yet.
- **Trade execution will be a separate app/process.** `data/cards.jsonl` is
  the one-way interface; an executor may import `cards/schema.py` only.
- **Scope freeze until the first cohort verdict** (2026-08-02, Vincent): no
  new data axes, no new products for ~3-4 weeks — only bugs, editorial
  SUBTRACTION, and reader-requested UX. Explicitly refused for now: SOL/3rd
  asset, real or paper-live execution, 1h/scalping product.
- **Editorial direction: "une histoire, une décision"** (2026-08-02,
  Vincent "100% d'accord, y compris pour le swing"; SHIPPED 2026-08-05,
  English, render-only = non-contaminating): both products open on a
  deterministic Decision Box (Regime / Action / the two candle-close
  branches with net R:R + Setup grade / Rule line), then the verdict
  prose and the Action close; ladder, branch cards, flow and bias check
  move to a collapsed appendix — <details class="appendix"> in the .md,
  an EXPANDABLE BLOCKQUOTE on Telegram (format.py converts; telegram.py
  balances blockquote tags across chunk splits). Still linted (the
  appendix sits before the sentinel). Lint hardening the same day: a raw
  "<" in prose (Decision Box comparators) no longer opens a fake "tag"
  that blinded the BAN/number scans to the verdict.
- **THE LEXICON WHITELIST NO LONGER BLOCKS — blacklist is the hard
  gate** (2026-08-10, Vincent, after four consecutive generations — 2
  assets × 2 runs, ~$4, ~10% of his credit — died on the acronym «CPI»
  absent from LEXICON.md: *"On ne peut pas se permettre de générer une
  erreur à cause d'un mot qui n'est pas dans un dictionnaire. Au pire
  on le flag mais pas une erreur. Cette règle du lexique est débile…
  au pire on fera l'inverse, un dictionnaire des mots black listés"*):
  brief_lint's out-of-lexicon acronym check is ADVISORY — a `~ WARN`
  line in the lint output, surfaced in cron.log by `run_lint`, never a
  gate failure, never a burned repair attempt. The BAN register (the
  blacklist he named) plus predictive/first-person, number
  reconciliation, bare-close, bridge and IV-expiry checks stay
  blocking. The lexicon file and its version are UNCHANGED (no cohort
  reopening); the whitelist still steers the generator via the prompt.
  Standing lesson from the same incident (agent error, owned): a gate
  failure that is DETERMINISTIC (same rejection on the in-run retry)
  must never be answered by relaunching the full pipeline — diagnose
  first, relaunch once the cause is removed.
- **BRIEF COMPRESSED; X FORMAT SHIPPED** (2026-08-10, Vincent, relaying
  Grok's reader review — content 4.2/5, UX 3.8/5, X fit 2/5, "le même
  message répété sous plusieurs formes": *"Améliore le brief jusqu'à
  obtenir la note de 5/5 sur grok. Tu peux condenser et couper des
  parties si besoin. Il faut que le format soit adapté pour Telegram et
  X"*): the ×4 repetition is cut — the bold "Action:" close and the
  execution opening paragraph are GONE (the Decision Box already says
  both; only the post-fill management/execution rule remains); each
  trade-plan branch is now head + ONE deterministic line `Target X ·
  Stop Y · R:R (r) · net (n)` + entry cap, scale-aware display (ETH's
  2.5 grid keeps its half-points) — the LLM prose_chain no longer
  renders (the read JSON keeps it for the judge; the plan line uses the
  same atoms as the Decision Box, so Grok's stop-misalignment class is
  closed by construction); prompt: story capped at 2-3 blocks of ≤2
  short sentences, bias check exactly 2 × 1 sentence. NEW
  `render_x_post`: a deterministic single-post X twin of the Decision
  Box, persisted as `{date}-{asset}-x.md` beside the brief (fresh AND
  cached paths) — persisted ONLY, nothing auto-publishes during
  calibration, copy-paste is the delivery, and the observation-only
  flags travel to it like every published surface. Iterated via the
  preview loop toward Grok 5/5; "-x.md" joined DERIVED_SUFFIXES.
- **Plain-first voice + tension hook** (2026-08-06, Vincent, from the
  Market Owl UX comparison — "si le nôtre se travaille, on fait fausse
  route"): the daily read must cost no effort. Prose leads with the
  plain-language reading, technical fact second; the core trade
  vocabulary stays bare (trigger/invalidation/R:R/candle close/value
  area/wall); CONVERGENCE keeps its numbers — one per clause, stacked,
  ONE conclusion after the colon (Vincent's explicit carve-out). Every
  brief may open with a `hook` — one state-backed tension sentence above
  the Decision Box (optional Read Block, gated + linted like any block;
  first CDO decision). Prompt-side only, non-contaminating. LEXICON-term
  revision deferred to the round boundary: a lexicon bump reopens the
  cohort and would restart the intraday count a third time.
- **ROUND 1 IS CLOSED** (2026-08-08, Vincent: *"Clos"*, after the −0.53R /
  17 swing resolutions discussion — *"On sait déjà que ça ne fonctionne
  pas en l'état… Ce n'est pas comme ça qu'on construit un produit de
  façon incrémentale"*): the round closes EARLY, before N=40, by product
  decision — so the readout is DESCRIPTIVE ONLY, no H0/H1 verdict is
  claimed (the VALIDATION decision rule needed N=40; closing early
  forfeits the verdict, not the honesty). `analysis/round1_readout.py`
  is the deterministic closure readout (funnel, realized vs declared,
  MFE/MAE, the five hypotheses as sign-checks at SLICE_MIN, the
  pre-registered overlap/cluster disclosure, product vs shadow, and the
  exploratory gamma-gate question from the 10x pass); it runs on the VPS
  where the journals live. **Round 2 does NOT start until its conditions
  are discussed with Vincent** (*"je veux bien qu'on discute des
  conditions du round 2 avant de le lancer"*) — production continues
  unchanged in the interim; the interim cards are journaled but belong
  to no decision count until round-2 pre-registration defines the
  restart. Carried to the round-2 agenda by Vincent: **entry/exit
  timeframe at 15m or 5m** (discussed in a previous session).
- **VERSIONED ITERATION replaces frozen rounds** (2026-08-09, Vincent,
  upholding his two objections to the round-2 proposal v1: *"Pourquoi
  devoir choisir une seule variable si on veut en tester plusieurs ?"*
  and *"8 semaines de tests c'est trop long pour un produit en
  construction… Que se passe-t-il si on trouve un edge au bout du 10e
  round ?"*): (1) several product changes may ship together because
  each carries its own INTERNAL counterfactual (filtered-out cards
  journaled and resolved in a `filtered` arm; every management policy
  computed on every fill from MFE/MAE; fill-semantics variants computed
  on the same touches) — the one-lever rule only protected before/after
  attribution, which we no longer rely on; (2) the journal never
  restarts — every card is stamped with the RULESET VERSION that
  produced it, rules may change any week via version bump + dated
  changelog (docs/RULESET.md at v2.0), evidence accumulates across
  versions, weekly looks steer while verdicts come from cumulative N;
  the one remaining sin is silent drift (a rule change without a bump).
  Late-edge guarantee: contexts + market_history archived since day one
  make a round-10 idea testable retroactively — time capitalizes, it
  does not expire. Stop rule pre-registered: a version at −15R
  cumulative (pooled product cards) stops itself. Full design:
  docs/ROUND-2-PROPOSAL.md (v2.0 = emission filter on breakouts +
  50%-partial+BE management + virtual policy set).
- **SCORED VALIDATION LOOP — both product plans converged**
  (2026-08-10, Vincent: *"valide avec le panel d'IA et le comex (je
  veux que le comex soit aussi multi IA) → demande leur de noter
  chaque plan produit sur 5, puis itère jusqu'à un plan de haute
  qualité… avec un vrai potentiel de performance/edge"*): three
  rounds, 8 reviews each (4 voices × expert + multi-AI comex lenses,
  `consult.py --lens comex`, `NOTE: x/5` contract). Trajectory —
  swing-2.2: 3.6 → 3.9 → **4.1/5** (launch-ready, 3 of 4 voices,
  residue = polish); intraday-2.0: 2.9 → 3.4 → **3.75/5** (launches
  ONLY behind its now-QUANTIFIED replay gate: OOS across
  router-labeled regimes, N≥20 setups, net expectancy>0, ≥70% grid
  cells positive — failure = family dead, no re-parametering). Every
  adopted amendment is a dated section in SWING-V2-RULES-REVIEW.md /
  INTRADAY-V2-SPEC.md; refusals and dissents recorded (one voice
  oscillated across rounds — the taste-oscillation convergence
  signal). Vincent arbitrated swing-2.2's core himself pre-loop:
  *"BE seul, oui, oui"* (BE-only at +1R on a 15m close, 15m-close
  entries, re-trigger — the latter demoted to witness-first by the
  loop). The 360 view is docs/PRODUCT-360-PLAN.md (brief improvement
  queue + four dashboard sections), sequenced after the two builds.
- **SWING MANAGEMENT SUSPENDED PRE-LAUNCH; RULES UNDER VALIDATION**
  (2026-08-10, Vincent: *"la règle n'est pas bonne. 50% à 0.5R n'est
  pas efficace. Fais le calcul… je ne vois pas la règle [du BE]… Je
  veux revoir les règles du round swing v2 pour valider. Notamment les
  entrées et sorties sur m15"*): the math proved him right — 50%@+0.5R
  banks 0.25R against a live −1R risk and caps winners at 1.25R; it
  only pays when round-trip losers dominate targets (round 1's exact
  pathology), i.e. it is a salvage patch that the emission filter
  should itself erode. Ruleset bumped to **swing-2.1 = filter only**
  (no card ever carried 2.0 — no cohort touched); Monday launches
  filter-only, v1 fill semantics. The redesign for validation is
  **docs/SWING-V2-RULES-REVIEW.md**: explicit BE rule (+1R on a 15m
  CLOSE, never a touch, nothing at +0.5R), 15m-close entries with
  touch stops/targets, re-trigger after a BE stop-out (never after an
  invalidation), pyramid deferred to virtual. Ships as swing-2.2 on
  Vincent's validation. Same day, intraday spec validated in part
  (13:00 slot kept + NEW 14:30 $0 check post-IB, BTC only) — the two
  deterministic setup families (sweep-reclaim, IB break-retest) are in
  **docs/INTRADAY-V2-SPEC.md** awaiting his validate/amend.
- **SWING-2.0 ARBITRATED AND SHIPPED; INTRADAY REBUILDS, NOT FROZEN**
  (2026-08-09, Vincent): filter = `ranging` alone, partial = 50% at
  +0.5R + BE, **launch Monday 2026-08-11** (the pre-registration is
  docs/RULESET.md; constants in cards/ruleset.py; guards in
  tests/test_ruleset_v2.py; filtered arm = data/filtered_cards.jsonl).
  On the panel's unanimous freeze-intraday recommendation Vincent ruled
  the OTHER way: *"Je ne suis pas convaincu. Je n'ai pas le temps
  d'attendre des semaines"* — the current intraday-1.0 brief keeps
  running (interim cards journaled, decision-count-free) while a
  DECORRELATED session product is built in parallel through the
  superpowers spec cycle and launched ASAP (docs/INTRADAY-V2-PLAN.md:
  session/orderflow levels only, deterministic setup detection —
  sweep-reclaim + IB break-retest, 5m-close fills from birth, shared
  R-management but never shared emission rules, target launch
  2026-08-14). **Rounds are per product** (Vincent) — each product
  iterates its own ruleset on its own clock, same journal, same
  stamps. The 2026-08-01 "one bot per asset, both horizons" UX
  decision stands; what the rebuild replaces is the intraday's EDGE
  THESIS, not its channel.
- **Weekly 10x pass** (2026-08-08, Vincent: "go pour la proposition
  weekly 10x… cela va alimenter le backlog d'idées pour le round 2"):
  Fridays after the dashboard, `panel.py --tenx` asks every voice ONE
  question per product — "qu'est-ce qui rendrait ceci 10x plus précieux
  pour un swing trader" — no defect lists, no REGISTRE, output in
  `briefs/{date}-tenx.md`. Ideas feed the ROUND-2 queue in the backlog,
  never a mid-round change (the defect lenses converge on zero; this is
  the lens that asks the other question). Manual fire: write "tenx" into
  deploy/.panel. Wiring asserted by health_check.
- **GENERATION RUNS SONNET 5** (2026-08-10, Vincent: *"Ok go"* on the
  recommendation, after the credit incident): the brief's Read is
  generated by `claude-sonnet-5` (a generation NEWER than the previous
  `claude-opus-4-8`, at ~1/5 the effective cost — generation was THE
  dominant budget line at ~$0.95/asset/day fresh). The cohort key
  includes model_id so the switch opens a new cohort — timed at
  swing-2.2's launch (first card Monday 2026-08-11): zero evidence
  lost. Guardrail: the judge scores every brief; a sustained drop vs
  the Opus-era baseline reverts the constant in one line. Fable vs
  Opus pricing answered the same day: Fable 5 ($10/$50 per MTok) is
  2× Opus-class ($5/$25) and ~4-5× Sonnet 5 ($3/$15, intro $2/$10
  through 2026-08-31).
- **Chart vision runs Sonnet first** (2026-08-08, Vincent, cost
  arbitration): judging pixels against a written standard does not need
  the deep model and four voices cross-check each other — Fable stays the
  fallback. `CHART_VISION_MODELS`. **Extended to the daily TEXT panel**
  (2026-08-10, Vincent: "pour optimiser les coûts, changer de Claude à
  Sonnet pour les panels IA ? — Go. J'ai ajouté du crédit aussi"): the
  daily defect-hunting lenses (expert personas, product REGISTREs) judge
  against written standards with four vendors cross-checking each other
  — the same volume-work argument as vision. `ANTHROPIC_MODELS` flips to
  Sonnet-first, Fable fallback. FRONTIER work keeps Fable first —
  `FRONTIER_ANTHROPIC_MODELS` — for comex/research consult rounds
  (protocol design, scoring product plans, e.g. the T2/T4 rounds) and
  the Friday 10x ideas pass: judgment/ideation, not defect volume. Same
  grid as the BUILD-session model policy below, applied to the pipeline.
- **Panel vendors** (2026-08-02; Gemini LIVE 2026-08-03; ChatGPT and
  Gemini FUNDED and probed live 2026-08-08 — envsync now flips
  OI_PANEL_CHATGPT=1 whenever it syncs the OpenAI key, so funding the
  account IS enabling the voice; the panel runs 4 voices: Fable, Grok,
  Gemini, ChatGPT); Gemini live as 3rd voice — GEMINI_API_KEY via envsync,
  OpenAI-compatible endpoint, model `gemini-3.6-flash` (free tier closed
  the 2.5 family to new accounts: 2.5-pro 429 quota-zero, 2.5-flash 404;
  the key serves the Gemini 3.x family — probed live). OI_GEMINI_MODEL
  overrides. Diagnostic runs (`--vendors`) = ONE call per vendor.
- **Budget cap ~50$/month** (2026-08-02): the Friday weekly report is the
  SYSTEM DASHBOARD (2026-08-03, reader ask "comment suivre facilement les
  performances ?") — 4 sections: PRODUITS (judge per product, calls),
  AGENT (per-cohort fill progress toward N=40, W/L, avg R, shadow count;
  intraday counts from the 2026-08-03 restart), OPS (health-check line,
  data gaps), COÛTS (per-product spend vs cap, monthly extrapolation;
  panels not yet instrumented). Metrics rows carry `product` since
  2026-08-03. Auto-throttle beyond the cap: still to implement.
- Telegram messages carry a "Live cards" status block (one line per open
  card of the asset: side, entry, waiting/filled + distance, target, stop,
  expiry) — reader ask 2026-08-02 ("difficile de suivre les cards").
- **THE AGENT IS THE LEARNER, not the reader** (2026-08-02, Vincent: "je
  ne cherche pas à devenir meilleur trader, je cherche à construire un
  meilleur agent de trade — c'est lui qui doit apprendre, optimiser et
  améliorer son edge"): UX serves the BUILDER (transparency, judgment,
  falsification), never trader-training. The pre-verdict reader question
  was removed same day it shipped. The agent's learning loop: cards =
  its commit-then-check; context instrumentation (setup_type, regime,
  grades, funding pctile…) = its memory; learning lands BETWEEN
  pre-registered rounds (round verdict → selection-layer v2 → new round),
  never mid-round (adaptive drift would contaminate the measurement).
  Continuous improvement is allowed only for data quality/integrity
  (panel loop) and form — the EDGE updates at round boundaries.
- **LEARNING PHASE, both products** (2026-08-02, Vincent: "pour l'instant
  c'est de l'apprentissage, y compris pour le swing"): the reader does NOT
  execute yet — UX serves learning + judging the system. 4h-activation
  alerts SHELVED until execution (Grok spec on file: one alert per plan at
  close+2min, TP/SL/R:R, no intermediate notifs, no FOMO tone).
- **UX v2 — post-mortem loop** (2026-08-02, from Grok's mentor review "le
  lien cause→résultat manque"): resolutions send a 3-line POST-MORTEM on
  the asset bot (outcome ±R; deterministic excursion story from MFE/MAE —
  "never advanced" / "reversed from +0.6R" / "clean run" / "deep pullback";
  "Since the exit: ±x% to P" from HL 1h candles). FILLS ARE SILENT (only
  the outcome teaches; Live cards tracks positions). The pre-verdict
  reader question shipped then was REMOVED same day (agent-is-the-learner
  decision); manual ratings followed on 2026-08-03.
  Cards context carries deterministic `setup_type` (reclaim/breakout/
  structural vs weekly value area, ±0.1% tol) — cohort report slices by it
  at SLICE_MIN (descriptive only). resolver.run_resolver has events_out.
  Filled cards draw a blue "IN long/short" line on the plan chart.
- **Plan chart** (2026-08-02, reader ask "un chart pour afficher le trade,
  TradingView le standard"): every full brief is followed by a PNG of the
  plan — TradingView Lightweight Charts (vendored), 48×4h candles, trigger/
  target/stop price lines per branch (shared stops merged), no-trade zone
  in the header, candle rule in the footer, caption = plan in one line.
  renderers/plan_chart.py → Playwright + headless Chromium screenshot (the
  chromium CLI applies a phantom ~0.9 zoom — probed; playwright only), 
  telegram.send_photo (multipart). Best-effort at every step: no browser/
  no playwright -> brief ships without chart. VPS needs `.venv pip install
  playwright` + `playwright install chromium` (one-time).
- **Shadow control cohort** (2026-08-02, Vincent "pourquoi ne pas commencer
  tout de suite ?" — collection cannot be backfilled): every published full
  brief silently emits a mechanical 2R control pair (entry = one trigger,
  stop = the other, target = entry ± 2×zone width) into
  data/shadow_cards.jsonl (own journal, own dedupe, same resolver, same
  context snapshot, model_id "control-2R"). NEVER published, NEVER in
  product-cohort stats; read at ROUND BOUNDARIES to answer "does the read
  beat bare structure?" forward. Rules pre-registered in
  docs/SHADOW-CARDS.md — a rule change restarts the shadow count. What
  still WAITS for round 1: policy fitting (selection-v2 rules) — fitting
  on tiny N is instant curve-fitting.
- Deterministic beats generated: anything computable from state (ladder, R/R
  line, check-ins, cards, weekly report) is rendered in code, never by the LLM.

## Architecture (src/openinterests)

assemble_state (Binance/Deribit/HL… via getter/poster seams) → Sonnet 5
generates a structured Read (`claude-sonnet-5`, effort low; Opus 4.8 until
2026-08-10) → gate = provenance check +
`brief_lint` → render_long_form → brief_to_telegram → judge (`claude-sonnet-5`,
scorer only, never blocks the send) → metrics. Entry point:
`scripts/daily_brief.py:run()` with injectable seams; tests drive it with
fakes, zero network.

- Profiles: `full` / `lite` / `swing` (SWING_OVERRIDE prompt + own exemplar
  `exemplars/BTC-swing-*.read.json`). `OI_PROFILE` env overrides.
- Multi-asset (2026-07-30): `OI_ASSETS` (default "BTC,ETH") drives one
  `_run_asset` pass per asset — per-asset briefs/caches/check-ins/metrics/
  history rows; shared journal, ingest, resolver (once) and weekly report.
  ETH doubles the cohort N and is the generalization test. All adapters are
  symbol-parametrized, including ETF flow (farside serves per-asset tables;
  the manual override file stays BTC). BTC exemplars serve as format gold
  for every asset. One asset's crash never blocks the next.
- Cohort report auto-extends (2026-07-30): excursion medians (MFE/MAE),
  fill-session slices (asia/london/ny/late + weekend/US-holiday "thin tape"
  buckets, NYSE closures 2025-27 embedded) and context slices (regime,
  funding pctile) render THEMSELVES in the weekly/report dumps once the
  journal crosses SLICE_MIN=8 filled cards — no one has to remember to ask.
  Paper executor policies: touch / retest0 / retest38 / morning (entry at
  the first candle open after 06:30 UTC following the touch — prices the
  reader's overnight latency); comparator = per-signal expectancy.
- Cards: `src/openinterests/cards/{schema,emit,resolver,journal,report}.py`.
  Resolver is a pure function of candle history — cadence only affects latency.
  Emission dedupes against still-open cards with an identical plan (same-day
  regenerations must not double-count in the cohort).
- Selection-layer instrumentation (2026-07-30): each card carries a `context`
  snapshot at emission (~20 deterministic fields: spot, trigger distance,
  ER regime, funding/OI/LS percentiles, IV, GEX, flip, taker/CVD, stablecoin
  z, declared vs effective grade, R:R) — hashed with the card, ignored by the
  resolver, optional (pre-existing cards carry None). `data/market_history.jsonl`
  archives one fingerprint line per day (check-in days included, dedupe by
  date, never blocks) because analytics APIs only serve 30-90d of history —
  the 6-month cohort slicing (regime/flows) is unrecoverable if not captured
  daily. In DATA_KEEP. Resolution events carry `mfe_r`/`mae_r` (excursion
  bounds, conservative at candle granularity: fill candle counts adverse only,
  exit candle counts the exit price only) — MFE prices scale-outs/runners,
  MAE prices retest entries; context + history rows carry `dist_7d/20d_
  high/low_pct` asymmetry markers (post-purge/extension detection).
  Capture audit 2026-08-03: card context and market_history now draw from
  ONE shared field list (`emit.market_fingerprint` — they were drifting
  twins), extended with the ephemeral no-history axes (options skew,
  quarterly basis, top-trader L/S divergence, coinbase premium, ETF net
  flow, whale gross sides, top depth walls px/size/stable). Recomputable
  axes (VA edges, AVWAP, EMAs, NQ/DXY corr) knowingly NOT captured.
  Instrumentation-only = non-contaminating under the VALIDATION clauses.
- **ROUND-1 GEOMETRY FREEZE** (2026-08-05, Vincent "go sur tout"): one
  final batch of plan-geometry changes, then the geometry is FROZEN until
  the round-1 verdict (panel findings queue for round 2). The batch:
  placement discipline in the prompt (targets in FRONT of observed
  liquidation zones/walls, sequenced paths, named crossings of walls/
  flip/max pain; modeled clusters citable as estimates only); target
  selection (nearest meaningful sourced level, farther sourced level when
  the nearest fails the minimum); R:R minimum/grades/entry cap evaluated
  NET of product friction (read.FRICTION_R: 0.2R intraday, 0.1R swing);
  branch-head distances computed from spot (deterministic beats
  generated). Explicitly EXCLUDED: any emission filtering (momentum/
  grade/regime/crowding) — those are the round-1 hypotheses' comparison
  arms. Intraday count restarts 2026-08-05 (VALIDATION Protocol notes).
- **Round-1 hypotheses pre-registered** (2026-08-03,
  docs/ROUND-1-HYPOTHESES.md): 5 fixed directional hypotheses (H-C product
  beats shadow control; H-G grades order outcomes; H-S unconfirmed
  breakouts underperform reclaims — momentum-conditional form, amended
  same-day pre-data on Vincent's arbitrage, taker+CVD alignment fixed as
  the confirmation rule; H-R regime interaction; H-F crowded-side fills
  underperform), evaluated
  once per product at its round boundary, SLICE_MIN=8 per side,
  sign-confirmation + descriptive CI. Non-decisional (VALIDATION H0/H1
  decides product life). Anything not listed is exploratory and can only
  graduate by pre-registration for round 2. Edits after data = recorded
  protocol deviation.
- Orderflow proxies (2026-07-31, reader request): `orderflow` block, present
  only when a signal fires — absorption (volume >= 2.5x 20d median inside
  <= 0.6x median range, effort-vs-result), delta divergence (5d price
  extreme unconfirmed by spot CVD), OI flush (-4%/24h). True footprint
  absorption needs tick data we don't have — never faked. Signals inform
  grades and the failure-rotation case via the prompt, NEVER triggers.
  Fields ride card context + market_history. Lexicon already covers
  "absorption"/"delta divergence" (no bump). `liquidations_hl` also carries
  the aggregate whale posture (whale_long/short/net_musd) — a no-recoverable-
  history data axis archived daily from ship date; a whale-positioning
  backtest (V6) is legitimate under the "new data axes" clause once months
  of archive exist.
- Liquidation zones (2026-07-31, reader request): two blocks coexist.
  `liquidations` = modeled estimate (OI builds x leverage tiers), excluded
  from swing narration. `liquidations_hl` = OBSERVED whale zones — HL
  positions are on-chain, clearinghouseState serves the engine's own
  liquidationPx for top-leaderboard accounts (~31 requests, safe()-wrapped,
  never blocks; leaderboard endpoint unverifiable from the dev container —
  validated on the VPS cron). Zones cluster on a 0.5% grid by notional;
  narrated in flow & structure as magnet context ONLY (never a plan level);
  biggest zone per side rides card context + market_history
  (liq_below/above_px/musd).
- Baselines come straight from analytics history at assemble time (no local
  accumulation): `perps.funding_pctile_90d` (Binance funding, 90d),
  `perps.oi_pctile_30d` (Binance OI, 30d max served),
  `positioning.ls_pctile_30d` (global L/S ratio, 30d) and
  `stablecoins.change_7d_z` (DefiLlama history). Prompt rules: "elevated"
  claims must cite the baseline; |z| < 1 or 30-70th percentile is noise;
  funding below the 0.01%/8h neutral convention is never "rich" on its
  level alone; IV level is event context, never a directional argument.
- `effective_grade` (read.py) demotes a declared A/B to C when the computed
  R:R is under 2 — the deterministic number outranks the model everywhere
  (renderer display AND card confidence). Sub-2 branches render "No swing
  entry under current risk parameters"; tradable branches carry a computed
  Entry cap ((target + 2*inv)/3 — the close where R:R falls to 2.0); the
  narrative ends on a deterministic "Action: flat inside X–Y" verdict
  (no-trade zone + best grade on offer; panel round 5 renamed Bottom line).
- Integrity gate (2026-07-31, first ETH brief panel): validate_integrity
  rejects pre-publication — identical up/down triggers (zero-width no-trade
  zone), a trigger the last daily close already satisfied, BTC units in a
  non-BTC brief. Volume-profile bins are price-proportional
  (structure.auto_bucket, ~0.16%, nice steps — BTC stays $100; the $100
  fixed bin collapsed ETH's weekly VA to one price). Regenerated plans must
  look forward of the breaking close.
- Lint: every number in the body must exist in state (half-unit tolerance);
  parenthesized signed percentages `(+1.0%)` and `R:R (x.x)` are renderer-
  computed and skipped; "close" must follow "candle"; footer carries the
  lexicon version.
- Trade plan renders a deterministic Execution block (no-trade zone between
  the triggers, what each candle close activates, time stop, candle spec =
  00:00 UTC Binance spot) and an R:R ratio per branch — sub-1 R:R is auto-
  flagged "observation only", never silently published (reader panel
  2026-07-30). The Telegram message carries `Previous call` plus a
  `Track record` line from the cards journal.

## Operations

- **VPS EU is the only place the pipeline runs.** This dev container and
  GitHub runners are geo-blocked by Binance and api.hyperliquid.xyz. Never
  "test" market APIs from here — delegate to the VPS.
- Event-driven regen (2026-08-01): eventcheck workflow ~00:10 UTC SSHes
  the VPS and runs scripts/event_check.py — if the just-completed daily
  close broke a standing swing trigger, the FULL pipeline fires immediately
  for the broken assets only (quiet nights: $0, silent). The 06:30 run then
  sends the Swing Check referencing the overnight brief
  (latest_prior_read include_today) instead of re-sending it.
- Cron 06:30 UTC daily → `deploy/run-daily.sh`: hard-resets to origin/main
  (DATA_KEEP preserves data/*.jsonl + offset), loads .env, runs the brief.
  Auto-panel (2026-08-01, Vincent): after the run, any FULL brief published
  today (event-driven overnight ones included) gets the multi-AI review
  automatically — results in briefs/{date}-panel-{asset}.md + cron.log,
  dumped by the report workflow ("panel du jour"). Check-in days: $0, no
  panel. Vendors live: Fable + Grok (grok-4); ChatGPT pending OpenAI
  credits. Throttle when quality plateaus (Vincent). The panel covers BOTH
  products (2026-08-02, Vincent: "le panel doit tout couvrir"): per-product
  CONTEXT (CONTEXT_TACTICAL = 4h close, session structure, 0.2R friction),
  `--products` scopes runners (run-daily → swing at 06:30, run-intraday →
  tactical at ~13:05), separate delta chains ({date}-panel-{asset}[-
  tactical].md). Cost order-of-magnitude: intraday gen ~14$/mo, panels
  ~20-25$/mo all-in — real costs to be surfaced in metrics.
- **Remote control via marker files** (Claude's GitHub integration cannot
  call workflow_dispatch — 403):
  - push touching `deploy/.trigger` → run-now workflow → SSH → full run.
    `[fresh]` in the commit message sets OI_FORCE_FRESH=1 (bypasses the
    same-day cache — costs one Opus generation, ~$0.45).
  - push touching `deploy/.report` → report workflow → read-only dump of
    metrics/ratings/outcomes/cards + resolver check + cohort report + today's
    brief into the job logs. Green on check-in days (prints a notice).
  - Both ignore pushes to main (merge commits must not double-fire).
- **The probe channel does NOT sync the tree** (2026-08-11, found running
  the HL trader study after PR #226 merged): `probe.yml` runs `git
  checkout FETCH_HEAD -- deploy/.probe` — it updates ONLY that one file,
  never the rest of `~/openinterests`. The VPS's actual code stays
  whatever the last `run-daily.sh`/`run-intraday.sh` hard-reset to
  origin/main left it at (06:30 / ~13:00 UTC), which can be hours behind
  a same-day merge. A probe that runs analysis code merged THIS session
  can silently execute the STALE version with no error — it ran, it
  printed a result, the result was just computed by code that no longer
  exists in the repo. Symptom: a probe's own diagnostic output (error
  message formats, section headers) can help catch this — compare it
  against what the CURRENT code would produce. Fix when it matters: open
  the probe with `git fetch --quiet origin main && git reset --hard
  --quiet origin/main` before running anything — the same DATA_KEEP-safe
  hard-reset the crons already do daily, not a new risk.
  **The reset does not save you from the ORDER** (2026-08-12, four panel
  voices spent scoring a superseded document): the probe fires on the
  push that TOUCHES the marker, and that push lands on the BRANCH — so
  a probe whose subject is merged in the same ship loop must be merged
  FIRST and the marker touched after, or the reset faithfully pulls a
  `main` that does not yet carry the thing under review. Every probe
  that depends on a specific version therefore greps a MARKER of that
  version and `exit 1`s when the count is zero: a probe that reviews
  the wrong artefact is worse than one that fails, because its output
  looks like an answer.
- Same-day caches `briefs/{date}-BTC.{state,read}.json`: a non-fresh re-run
  re-renders and resends for $0.
- Check-in days: the state cache means the spot shown is the 06:30 snapshot.
- Secrets (.env on VPS; VPS_SSH_KEY etc. in Actions) are never printed.

## Dev workflow

- **THE GUARDRAILS RUN WITHOUT THE AGENT** (2026-08-15, Vincent: *"go
  pour le noyau convergé"*, on the 4/4 CTO-seat convergence in
  docs/consult/2026-08-15-ci-enforcement.md — the week's review had
  found the deeper cause of every agent-error class: the agent was
  verified only by artifacts the agent writes). Four pieces:
  `tests.yml` runs the full suite on EVERY push and PR, chromium
  installed, a "no headless chromium" skip is a FAILURE (V-57 class);
  `qa.yml` REFUSES to judge a SHA without a green `tests` check (the
  agent merges via API, so a red check alone stops nothing — the gate's
  refusal is the net, branch protection the belt: Vincent's one manual
  step, Settings → Branches → require `tests`); `report.yml` runs DAILY
  at 07:45 UTC and the exit codes of health_check and smoke decide its
  conclusion (they were promised as "exit 1 = FAIL" and read by
  nothing), with INFRA (VPS unreachable, retried) separated from
  PRODUCT failure so red stays a signal; and **docs/CI-LIMITS.md** is
  the versioned boundary of what a green CI never attests (live
  market shapes, crons firing, daemon bytes, Telegram delivery) — the
  smoke/health/effect checks on the VPS answer those, and citing "CI
  is green" for them is a category error.
- Tests: `uv run --with pytest --with playwright python -m pytest tests -q`
  (system python has no pytest/pydantic). All green before any push.
  **`--with playwright` is not optional**: without it the 19 render tests
  SKIP, and a register row naming one of them is green-by-skip — the V-57
  failure mode with an extra step (2026-08-07, found by `/code-review`).
  A chart fix verified only by a skipped test is a chart fix nobody ran.
- Ship loop (standing, user-authorized): commit per task → push
  `claude/conversation-continuation-2b575u` → PR to main → self-merge →
  rebase branch on main → optional validation trigger → report results in
  French. See `.claude/skills/ship/SKILL.md`.
- **Claude model policy for BUILD sessions** (2026-08-08, Vincent: *"Peux
  tu me dire qd tu penses qu'il faut changer de modèle ? De façon
  proactive, à tout moment dans le projet"*): the agent ANNOUNCES model
  switches proactively at task transitions — one line, "this next block
  is X-type work, switch to Y / stay on Z", any time the work class
  changes, without waiting to be asked. The grid: **Sonnet 5** is the
  daily head (ship-loop iteration, mechanical fixes, tests, doc sweeps,
  readouts — most of the volume); **Fable** for round boundaries,
  arbitration prep, adversarial audits, protocol design, and as
  escalation after two failed Sonnet attempts on the same bug; **Opus 5**
  is near-never — its niche is fallback for HARD work when Fable credit
  is exhausted (it is deeper than Sonnet but slower and less sharp than
  Fable per credit; for everything mechanical Sonnet beats it on
  cost, for everything hard Fable beats it on quality). This grid is for
  the BUILD conversation; the PIPELINE's models are product decisions
  recorded elsewhere (generation `claude-sonnet-5` since 2026-08-10,
  judge Sonnet, chart vision Sonnet-first, panel voices Sonnet-first
  with Fable on frontier work). **STANDING DIRECTIVE — OPTIMIZE MODEL
  CHOICE EVERYWHERE** (2026-08-10, Vincent: *"De manière générale je
  veux que tu optimises le choix du modèle dans tout ce qu'on fait.
  Peux-tu faire ça ? Y compris dans ces échanges. Passe de l'un à
  l'autre s'il faut"*): every model call — pipeline AND build sessions
  — runs on the cheapest model that does the job at quality; the agent
  proposes up/downgrades proactively whenever the work class changes,
  without waiting to be asked. In BUILD sessions the agent cannot
  switch its own model: it ANNOUNCES ("this block is mechanical —
  /model claude-sonnet-5" / "this is an arbitration block — /model
  claude-fable-5") and Vincent runs the /model command. Pricing
  reference (per MTok in/out): Fable 5 $10/$50, Opus 4.8 & Opus 5
  $5/$25, Sonnet 5 $3/$15 (intro $2/$10 through 2026-08-31), Haiku
  4.5 $1/$5 — Fable is 2× Opus and ~4-5× Sonnet.
- **Method changes are explicit decisions** (2026-08-03, Vincent, after
  the silent spec-first drift): any change to the WAY we work that
  touches quality or traceability (dropping/reviving the spec cycle,
  review process, ship loop) is surfaced when it happens, gets a dated
  line here, and needs Vincent's go. Execution micro-choices (task
  order, dev tooling) stay with the agent. Retroactive entry: the
  superpowers spec-first cycle (docs/superpowers/, 28 specs + 10 plans,
  2026-07-17→23) was PAUSED ~2026-07-23 for the reader-iteration phase —
  rigor moved to pre-registered protocols + ship loop + audits; the
  full brainstorm→spec→plan cycle RESUMES for heavy design work
  (selection-policy v2 at the round-1 boundary, the executor app).
- **Defect review (2026-08-07, Vincent: "tu fais beaucoup d'erreurs et
  oublis… ces erreurs me coûtent beaucoup de crédit")**: 23 merges in 30h;
  the dominant defect class was COHERENCE — the same fact changed on one
  surface, stale on its twin — not logic. Four standing measures, in the
  ship skill: (1) BATCH by theme, not by idea; (2) run `/code-review` on
  the diff before merging (it existed and went unused for 23 merges);
  (3) coherence tests over content tests ("the caption agrees with the
  decision box" beats "the caption contains X"); (4) sweep
  docs/SURFACES.md — the registry of which render surface carries which
  fact — whenever a displayed fact changes. Measured: the Sunday review's
  CTO line counts post-merge defects; if it does not fall, the diagnosis
  was wrong and we look further.
- **The correction loop is the bottleneck, not the content** (2026-08-07,
  Vincent: "j'en ai assez de lire la prochaine mesure sera la bonne";
  Fable: "le produit ne s'améliore plus, il se réimprime"). Findings were
  precise, free, and repeated — the wall finding reached its 6th round.
  Instrument: `docs/PANEL-FINDINGS.md`, one row per finding, leaving
  `open` only as fixed (PR + **the test that keeps it fixed**), refused
  (reason) or deferred (what unblocks it); the open rows ride back into
  the next review so a repeat returns labelled REGRESSION. Asserted by
  health_check + a test that every open row names its test. Root cause of
  the specific failures: I shipped against TEXT findings and TEXT tests,
  so anything living only in pixels (label placement, weight, hierarchy)
  had no verification at all — hence the first render test
  (`test_no_two_chart_labels_overlap`, headless Chromium, label boxes).
  The register's last section lists what is still uncovered; the biggest
  is END-TO-END ON REAL DATA (every test drives fakes). **Cleared
  2026-08-07** (Vincent: "améliore les produits jusqu'à ce qu'il n'y ait
  plus de constats ouverts"): all 18 open findings closed — 7 brief bugs
  fixed AT THE SOURCE (lint on an IV claim about a later catalyst;
  macro.next_event owned by the renderer; liq zones beyond ±15% dropped;
  a crossed book row purged; a session VA under 6h or one bucket wide
  suppressed; confluence named on the ladder; every distance stating its
  reference), 2 agent-book relations (⚠ conflict / ↳ add-on), 5 chart
  fixes (spot carries its price, structure subordinated to the plan in
  one neutral grey, band contrast, footer size), 4 prose rules moved to
  the prompt + judge. Every row names the test that keeps it closed; the
  four prose ones say `judgement` and will come back — that is
  information too. The panel now covers EVERY product (swing brief, day
  trade, swing check, trading agent) and every chart, and the register
  ingests itself from the reviewers' REGISTRE blocks.
- **The real-data smoke** (2026-08-07, Vincent "go"): `deploy/smoke.py`,
  05:30 UTC daily, an hour before the product. Every unit test drives
  fakes; live state has shapes fixtures never have (a price bucketed onto
  both sides of the book, a 3h-old session value area, a liquidation zone
  at +427%, a wall the appendix cannot show) — each reached the reader
  through a fully green suite. It asserts those invariants on LIVE state,
  then runs the whole publication path on the day's cached read: gate,
  lint, renderers, a real chart screenshot. No LLM, no Telegram, $0.
  Asserted by health_check (script + cron + backup of the findings feed).
- **The preview review** (2026-08-07, Vincent: "fais ce qu'il faut pour
  que le panel juge la dernière version shippée"): the artefact of record
  is the day's FIRST one (a resend is a delivery, not a new edition), and
  the panel reviews only the record — so every fix shipped after 06:30
  waited for the next scheduled run to be judged while the reviewers kept
  scoring the morning's version and repeating findings already fixed.
  `deploy/preview.py` (marker deploy/.preview → preview.yml) rebuilds
  today's artefacts from HEAD into `briefs/.preview/` and panels THOSE:
  no Telegram, no cards, no delta chain, findings journalled under a
  `{date}-preview` round so a preview never consumes the real one. The
  standing loop: ship → preview → **wait** → read the findings → iterate →
  report only once the scores moved. **Nothing ships while a round is in
  flight** (2026-08-08, Vincent: *"pourquoi les rounds démarrent avant les
  dernières versions shippées ? Ce n'est pas normal"*): the preview resets
  to origin/main when it STARTS, so a merge landed during the ~11 minutes
  it runs is absent from the artefacts it built, and its findings come
  back against a version that no longer exists — the very failure the
  preview was created to end, one level up. Two guards, because the rule
  alone is what I broke: the round id carries the SHA it judged
  (`{date}-preview-{HHMM}-{sha}`), so every journalled finding is anchored
  to a version and a stale one is visible rather than confusing; and a
  batch waits for the round that measures it.
- **Guardrails (post-audit 2026-08-03, standing rules)**: (1) NEVER edit a
  production workflow for a probe — write the command into deploy/.probe
  and push (probe.yml runs it on the VPS, logs in the job; CTO review
  2026-08-05 — the old temp-edit pattern left the intraday workflow
  running a leftover playwright probe for two days, green); (2) a green job must assert its EFFECT —
  new automations add an effect check to deploy/health_check.py
  (workflows→runners wiring, forced guards, DATA_KEEP/gitignore
  coherence, crontabs, journal effects; run by report.yml + the weekly
  review); (3) new wiring ships with an end-to-end test, not just units;
  (4) **a renderer change ships with a RENDER assertion, not only a
  content one** (2026-08-06: the Decision Box and ladder wrapped twice on
  mobile for days with a fully green suite — nothing tested WIDTH).
  Monospace blocks are budgeted at 40 columns
  (`test_monospace_blocks_fit_a_phone_column_budget`, both BTC and ETH
  price scales); `scripts/dev/render_preview.py` shows the phone view
  (+ `--telegram` for the converted body) before shipping.
- **Weekly review** = Vincent's claude.ai Routine (web-created
  2026-08-03; session crons deprecated — died twice in-memory) → its
  prompt points at docs/WEEKLY-REVIEW.md, the protocol of record:
  health check first, then 4-angle adversarial audit
  (ops/measurement/delivery/coherence), fix+ship, French report. Agent
  fixes alone; protocol/product/budget findings go to Vincent.
- Reading Actions runs from the container: `actions_list` responses overflow
  context — save to file, then `python3 scripts/dev/gh_run_status.py <file>`.
- Automated review panel (2026-08-01): analysis/panel.py reproduces the
  reader's manual loop (paste the brief into Claude/Grok/ChatGPT). Vendors
  from keys in the VPS .env (ANTHROPIC always; OPENAI_API_KEY/XAI_API_KEY
  optional via envsync); several vendors -> same hybrid prompt to each,
  Anthropic alone -> 3 personas (data auditor / paying trader / product
  editor). Fired by deploy/.panel marker; output in job logs only —
  read-only input for iteration, never an action. `--vendors x,y` =
  diagnostic run (restricted reviewers, no panel-file persistence); vendor
  HTTP error bodies surface in HttpError. **Charts are a PANEL too**
  (2026-08-07, Vincent: *"pourquoi sur le chart Grok ne tourne pas ?"*)
  — `chart_review` was a fallback chain, so the first vendor that
  answered ended the pass and the trader's eye never saw a chart.
  Every vision-capable key now reviews the image; inside Anthropic
  the model list stays a fallback (two models of one provider are
  not two voices). Fable (`claude-fable-5`) reviews
  first, Sonnet fallback; delta mode feeds the prior panel back so only NEW
  findings appear. All marker workflows skip force-push events
  (`!github.event.forced`) — the post-merge rebase force-push must not
  re-fire them.
- Panel round 4 fixes (2026-08-01): audit trigger readings are reclaim-aware
  (bull trigger == VAL renders "weekly VAL reclaim", never a wrong VAH
  label); corr readings sign-aware ("moving inverse to equities");
  liquidation-estimate sizes render whole coins; appendix gained
  liquidations_hl (observed whale zones), baseline ranks (funding/OI/L-S
  pctile, stablecoin z) and AVWAP scalars (mirrored into
  structure.avwap_{low,high}_usd at assemble); pwh/pwl ride the swing
  ladder; `_px` keeps half-point trigger precision everywhere (ETH 2.5
  grid); the .md brief opens with the cards Track record line (lint-exempt
  — journal outcomes, not state facts); prompt: table-consistency rules
  (CVD sign, catalyst claims, L/S divergence clause, wall-at-trigger
  confluence).
- Iteration style: Vincent sends screenshots/feedback notes in the build
  conversation; implement the feedback, ship, fire a resend, show the
  rendered result. Brief went 2/5 → 9/10 and check-in 6.5 → 9/10 through
  this loop (scores from the retired manual-rating era).

## Current state (2026-08-03)

- Journals live on the VPS (not tracked): swing cohort since 2026-07-28
  (first pair resolved at the Aug 2 expiry), intraday cohort since
  2026-08-02 (grade capture enabled 2026-08-03 → intraday N restarts, see
  VALIDATION-intraday Protocol notes), shadow control journal collecting
  from 2026-08-03. Round-1 hypotheses pre-registered (5, H-S amended
  pre-data).
- Cost per trade (analysis/cost_per_trade.py): swing ≈ 0.08–0.15R,
  intraday ≈ 0.19–0.21R (hypotheses listed in the script) — input for H1.
- Backtests (analysis/backtest_structure.py, 3 pre-registered protocols,
  results in its header, 2026-07-30): structure levels alone carry NO edge
  net of costs on BTC swing (~-0.2R), in any config or regime; V2's
  in-sample "edge" died out-of-sample (data-mining lesson recorded). The
  edge burden is 100% on the selection layer — forward cards only. Do NOT
  run further mechanical families on this data without acknowledging the
  compounding false-discovery count. V4 (Tradingriot AMT cells): all
  IS-positive, OOS fails net of costs — rotation grammar kept as prompt
  discipline only. V5 (funding extremes, 2026-07-30): best IS cell
  +0.067R net → OOS -0.293R — flow family closed too. ALL mechanical
  families (price V1-V4, flow V5) now fail the bar: the edge burden is
  100% on the forward selection layer. Mechanical search on this data is
  finished — do not reopen without new data axes.
- Weekly report (Fridays, after the brief) includes a `Cards:` line.
- Lexicon v0.6; cohort = (lexicon_version, model_id, timeframe, asset) —
  bumping the model or lexicon opens a new cohort automatically.
