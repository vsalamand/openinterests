# The rules of framing, delivery and quality — what enforces each one

*2026-11-26. Vincent: « Encore un exemple de règle censée être automatique et qui n'est pas respectée. Je me sens
démuni. Je ne sais pas quoi faire pour imposer un cadre c'est quoi que l'on fasse il n'est pas suivi », then « Si c'est
ça la bonne approche Je veux que ce contrôle soit fait pour toutes les règles établies pour le cadrage, la livraison et
la qualité ».*

**The finding.** The rules that held had something that refused: the CI's `says` check, `merge_when_green.sh`, the
deployment script, the permission check. The rules that drifted relied on the assistant remembering them at the right
moment: DORA at a chantier's closure, one integration PR per lot, one validation question per lot, never a command for
Vincent to paste, a recommendation rather than options. A reminder injected at each session is not a mechanism
(docs/LIVRAISON.md, « Ce qui se déclenche seul »: « Une règle écrite que rien ne déclenche est une consigne, pas une
garantie »).

**What this file is.** One row per written rule of framing, delivery, quality and presentation to Vincent — from
CLAUDE.md §5–§6, docs/LIVRAISON.md, the skills under `.claude/skills/` and the feedback memories — with the mechanism
that enforces it and the test that proves the mechanism. A rule no machine can judge says so, with the reason. It
holds no rule of its own: docs/LIVRAISON.md stays the authority. A rule added there takes a row here.

**The mechanisms added on 2026-11-26.**
- `scripts/message_rules.py`, the **Stop hook** (`.claude/settings.json`, `hooks.Stop`): before a turn ends, the last
  assistant message is judged; a broken rule refuses the end of the turn with its reason in French, and the message is
  fixed before Vincent reads it. Loop guard: a rule already refused that still fails after the correction gives a
  warning, never a second refusal. It fails open: its own error lets the turn end with a warning. `OI_MESSAGE_RULES=off`
  turns it off for a session.
- `scripts/command_rules.py`, a **PreToolUse hook on Bash**, beside `scripts/local_tests_guard.py`: a command breaking
  a delivery rule is refused before it runs. Its merge gate does not parse shell — two security reviews and Codex's
  found a dozen ways a parser reads a command differently from the shell —: a command whose raw text names a merge
  goes only when it is exactly the canonical call of the merge script, and fails closed. **It is a guard for this
  assistant, not a security boundary**: the robust layer is GitHub's ruleset « Merga », which requires only the `tests`
  check today.
- `scripts/merge_ratified.py`, judged by the hook before the canonical merge and by `scripts/merge_when_green.sh` on
  the final head: a PR touching a merge exclusion — the gate itself among them — merges only on Vincent's own
  « Je ratifie #<n> à <sha> » in the session's own transcript; fail closed. The hook also guards `Write`, `Edit`,
  `MultiEdit` and `NotebookEdit`: none writes a transcript or the handoff. docs/LIVRAISON.md, « Merger », lists the gate's
  files among the exclusions (to be ratified with this change).
- Two records the hooks read: `scripts/local_tests.py --references` writes `~/.cache/openinterests/references-ran.json`
  (the head it ran on, pytest's exit, the pinned pages that differ); `scripts/codex_review.py` appends each review and
  its exit to `~/.cache/openinterests/codex-ran.json`.
- `tests/test_capital_contract_hash.py`: the capital contract's sha256 is the one docs/LIVRAISON.md holds.

**Counts.** 81 rules: 33 already enforced by an existing mechanism (12 of them partly), 17 newly enforced by these
mechanisms (5 of them partly), 31 not mechanically checkable.

## Framing (cadrage)

| # | rule | source | mechanism | proof |
|---|---|---|---|---|
| F1 | Research before any proposal: reference products, primary sources, what the user asks himself | LIVRAISON « Rechercher avant de proposer », « La chaîne de qualité »; memory « Rechercher avant de faire trancher » | **existing, partly** — `scripts/presentation_check.py` refuses a page asking a decision without its `sources` line. In chat: not checkable — whether a subject needed research, and whether a recommendation rests on it, is a judgement | `tests/test_presentation_check.py::test_any_explicit_request_to_decide_needs_its_box` |
| F2 | Architecture and load start from reference products at scale and the usage envelope | LIVRAISON « L'architecture et la tenue en charge aussi » | **not checkable** — the content of a framing | — |
| F3 | Compare, choose, announce in one line, move on; never a menu of options | LIVRAISON « Décider et avancer »; memories « Comparer, choisir, annoncer, avancer », « Recommander avant de demander » | **existing** — the SessionStart hook prints the section itself; **new** — Stop rule `recommandation`: a choice asked of Vincent without « je recommande », « recommandé », « Approche retenue », « je retiens », « ma proposition » is refused | `tests/test_session_rules.py::test_each_session_hears_how_to_decide_and_move_on_read_from_livraison`; `tests/test_message_rules.py::test_a_choice_left_to_vincent_without_a_recommendation_is_refused`, `::test_options_asked_as_a_question_without_a_recommendation_are_refused` |
| F4 | Ask Vincent only for scope, risk, contract, budget or a reserved gesture | LIVRAISON « Décider et avancer » | **not checkable** — the materiality of a decision is a judgement | — |
| F5 | Check fast the hypothesis that could invalidate a large chantier | LIVRAISON « Décider et avancer » | **not checkable** — judgement | — |
| F6 | One consolidated presentation; one validation question per lot | LIVRAISON « Décider et avancer »; memory « Détails groupés sans arrêt » | **new, partly** — Stop rule `references` makes every pinned page that differs known before the question is asked. Across turns, « one question per lot » is not judged: one message cannot see the lot | `tests/test_message_rules.py::test_a_validation_asked_without_the_references_run_is_refused` |
| F7 | The score judges the solution for the user, never the document; two passes without change for him: stop | LIVRAISON « La note juge la solution »; memories « La note juge la solution », « Revues : s'arrêter quand c'est démontré » | **existing, partly** — `scripts/codex_review.py` says the passes since the framing and, at the third, « RETURN TO THE FRAMING ». The rest is a judgement | `tests/test_codex_review.py::test_the_third_pass_or_a_recurring_place_says_return_to_the_framing_before_any_fix` |
| F8 | A second finding on one mechanism: redesign before any fix | memory « Fable après deux constats »; LIVRAISON « La chaîne de qualité », code review | **existing** — `scripts/codex_review.py` says « found again near » and the return to the framing | `tests/test_codex_review.py::test_a_finding_again_near_an_earlier_one_is_said_even_after_the_framing_was_touched` |
| F9 | UX validated (whole journeys, phone and computer) before building any interface | memories « UX validée avant la construction », « Un go UX = montre les maquettes » | **existing, partly** — a visible surface without a validated pinned reference fails the CI; building before the validation is not itself judged | `tests/test_ux_coverage.py::test_every_surface_in_the_source_is_registered_and_none_registered_is_gone`, `::test_each_reference_is_pinned_and_validated` |
| F10 | Never create or change a journey without Vincent's validation | memory « Jamais changer un parcours sans validation »; LIVRAISON « Merger », exclusions `tests/fixtures/` | **existing** — pinned references and his words named in their manifests | `tests/test_ux_coverage.py::test_each_reference_is_pinned_and_validated`; `tests/test_name_validation.py::test_a_page_added_or_removed_is_never_named_silently` |
| F11 | Functional parity of the beta: no removal without a reason he validated | memory « Parité fonctionnelle de la bêta » | **existing, partly** — a surface removed fails `test_ux_coverage`; a behaviour removed is a judgement | `tests/test_ux_coverage.py::test_every_surface_in_the_source_is_registered_and_none_registered_is_gone` |
| F12 | No explanatory sentence in the interface; every field serves a decision; simplify rather than add; nothing for rare cases; a message never moves an element | memories « Aucun texte explicatif… », « Tout champ sert une décision », « Simplifier plutôt qu'ajouter », « Pas d'interface pour les cas rares », « Un message ne déplace jamais un élément » | **not checkable** — design judgement; the pinned references only make each change visible to Vincent | — |
| F13 | Journeys, not screens; the base experience and the current path before rare cases | memories « Parcours, pas des écrans », « Expérience de base… », « Parcours courant avant cas rares » | **not checkable** — judgement | — |
| F14 | Elementary economics checked before any plan | memory « Fail-fast : préconditions économiques d'abord » | **not checkable** — judgement | — |
| F15 | A measure follows a named market standard | memory « Une mesure suit un standard du marché » | **not checkable** — judgement | — |
| F16 | A product fix names the rule violated and covers every path and surface; a defect becomes a test of its family | memory « Correctif produit, jamais tactique »; LIVRAISON « Les références d'écran se complètent de tests de comportement » | **not checkable** — judgement | — |
| F17 | Read the repository's notes before saying something is missing | memory « Lire les notes du dépôt… » | **not checkable** — an absence of search is not visible in a message | — |

## Delivery (livraison)

| # | rule | source | mechanism | proof |
|---|---|---|---|---|
| D1 | A PR says **Result.**, **Risk.**, **Proof.**; **Review.** for code; **Journeys.** for what a user sees | LIVRAISON « Le chemin ordinaire », « Ce qui se déclenche seul »; CLAUDE.md §6 | **existing** — CI check `says` (`scripts/pr_says.py`), required by `scripts/merge_when_green.sh` | `tests/test_pr_says.py`; `tests/test_merge_when_green.py::test_a_pr_whose_description_does_not_say_what_was_checked_is_never_merged` |
| D2 | The CI lanes on every PR, never on a bare push | LIVRAISON « Le chemin ordinaire » | **existing** — `.github/workflows/tests.yml` | `tests/test_ci_triggers.py` |
| D3 | Heavy tests on their perimeter only; all of them each night | LIVRAISON « Le chemin ordinaire » | **existing** — `tests.yml`, `browser-nightly.yml` | `tests/test_ci_heavy_lane.py::test_a_pr_touching_a_perimeter_runs_its_heavy_tests_and_only_its_group` |
| D4 | No suite on a draft or a `stop` PR | LIVRAISON « Ce qui se déclenche seul » | **existing** — the first step of `tests.yml` fails | `tests/test_ci_gating.py::test_both_suites_fail_at_once_on_a_draft_or_a_stop_pr_never_skip` |
| D5 | A second red of the same cause is a stop | LIVRAISON « Le chemin ordinaire » | **existing, partly** — `merge_when_green.sh` re-runs the journeys once and stops at the second red; « the same cause » elsewhere is a judgement | the script itself (no dedicated test) |
| D6 | Every autonomous merge goes through `scripts/merge_when_green.sh` (a branch behind updated, the CI judged on the final head) | LIVRAISON « Merger », « La convergence… déléguée »; memory « Merger une branche en retard » | **existing** — the script; **new** — `command_rules.py`: a command whose raw text, here-documents included, names a merge (`gh` and `merge` on one line, `pulls/…/merge`, `repos/…/merges`, any `gh api graphql`, `gh alias set\|import`, a `gh` whose group or verb is not a plain word (`$verb`, even behind `--repo`), the script given an argument or fed by `xargs`, `source`, `.`) goes only when the whole command is `[nohup] [caffeinate -i] [bash] $CLAUDE_PROJECT_DIR/scripts/merge_when_green.sh <digits> [--alone "<reason>"] [> <log>] [2>&1] [\| tail -<n>]` — this project's script by its absolute path; a `gh api` that writes (`-X PUT\|POST\|PATCH\|DELETE`, `-f`/`-F` attached or not, `--field`, `--raw-field`, `--input`) goes only for a PR or issue comment and a PR opened; no tokenising, fail closed — and, the script missing, `.claude/settings.json` itself refuses a merge-ish command. A guard for this assistant; the security boundary is GitHub's ruleset « Merga », which requires only the `tests` check today | `tests/test_merge_when_green.py::test_a_branch_behind_is_updated_even_when_github_says_unknown`; `tests/test_command_rules.py::test_every_other_command_naming_a_merge_is_refused_with_the_allowed_form` (each bypass found by the three security reviews and Codex's), `::test_a_gh_api_write_outside_the_project_s_own_is_refused`, `::test_the_canonical_merge_of_this_project_s_script_goes_to_its_judgement`, `::test_a_merge_check_that_fails_refuses_fail_closed` |
| D7 | Several PRs ready together: one integration PR, one CI, one merge (#1482) | memories « Un lot, une intégration », « Déviances du 2026-11-25 » (1, 6); `merge_when_green.sh` | **existing** — the script refuses a PR alone while another is ready; **new** — the canonical command takes one number: two merges, a loop or a variable in one command are refused | `tests/test_merge_when_green.py::test_a_pr_is_never_merged_alone_while_another_is_green`; `tests/test_command_rules.py::test_every_other_command_naming_a_merge_is_refused_with_the_allowed_form` |
| D8 | One merge window at a time | memory « Dérive des délais des petits correctifs » | **existing** — the script's lock | `tests/test_merge_when_green.py::test_one_merge_window_a_live_holder_keeps_another_merge_waiting` |
| D9 | A PR touching a merge exclusion waits for Vincent's single ratification; then the agent merges | LIVRAISON « Merger »; CLAUDE.md §6 | **new** — `scripts/merge_ratified.py`, judged by the hook itself before the canonical merge runs, and by `merge_when_green.sh` on the final head just before `gh pr merge --match-head-commit`: a PR touching the capital contract, the workflows, `deploy/` (but `run-qa.sh`), the `checkpoint` skill, LIVRAISON, CLAUDE.md, a secret's path — or the gate itself (`.claude/settings.json`, `merge_ratified.py`, `merge_when_green.sh`, `command_rules.py`, `message_rules.py`) — merges only when Vincent typed, in the session that merges, exactly « Je ratifie #<n> à <sha> », or « Je ratifie [#<n>] » as his next message after the assistant's message naming only #<n> and one head; the head merged is that head or has byte-identical protected files. Source: the transcript the harness gives the hook, accepted only under `~/.claude/projects/` (a PR comment is written by the agent and proves nothing). Files from `gh api --paginate`, a renamed file's former path included, the files counted against `changedFiles`; the transcript must be the session's own file (its name is the session the hook saw), resolved once at the start of the script and kept while it waits; the hook refuses any Bash, Write or Edit that writes a transcript or the handoff — any Bash command naming `.claude` and `projects` in any spelling (`~`, `$HOME`, `${HOME}`, `/Users/<u>`, `..`, a glob, an unresolved variable) or `merge-session` is refused unless every such path is a `memory/` note — and any Write or Edit of the gate's own code in the checkout the hooks run from. FAIL CLOSED: a list truncated or unread, no transcript, a head unknown. The pinned references stay with the CI (F10) | `tests/test_merge_ratified.py` (all); `tests/test_merge_when_green.py::test_a_merge_exclusion_without_vincent_s_ratification_is_never_merged`, `::test_a_merge_exclusion_ratified_by_vincent_merges_judged_again_on_the_head_merged` |
| D10 | No `--admin`, no bypass; `tests` required | LIVRAISON « Merger »; memory « Le ruleset Merga » | **existing** — GitHub's ruleset « Merga » (outside the repository) and D6 | GitHub's refusal; no test here |
| D11 | The agent integrates up to the delivered result and never offers Vincent to merge — « ratifiée par Vincent, puis mergée par l'agent » | LIVRAISON « Merger »; memory « L'agent intègre jusqu'au résultat livré » | **new** — Stop rule `fusion` | `tests/test_message_rules.py::test_merging_offered_to_vincent_is_refused` |
| D12 | A refused permission never moves the gesture to Vincent: a command to paste (`! …`) only after the permission check refused the agent's own attempt, said in one sentence | LIVRAISON « Merger »; memories « Déviances du 2026-11-25 » (3), « Aucune commande pour Vincent » | **new, partly** — Stop rule `commande`. A plain code block handed to him without `!` is not judged: of the 8 found in the transcripts, most were legitimately his (a secret typed, a reserved skill) | `tests/test_message_rules.py::test_a_command_to_paste_without_a_refused_attempt_is_refused` |
| D13 | Vincent's words are recorded in the session where he wrote them, never relayed to another agent | memory « Déviances du 2026-11-25 » (8) | **existing** — Claude Code's permission check refuses relayed words; **new, partly** — D9 reads only what he typed in the session that merges | `tests/test_merge_ratified.py::test_only_vincent_typing_counts` |
| D14 | No Testnet, key or capital without Vincent's explicit GO; `checkpoint` the only delivery skill, never loaded alone | CLAUDE.md §6; LIVRAISON « Ce que la CI n'atteste jamais » | **existing** — `checkpoint` is `disable-model-invocation`; the trader opens nothing on a GO naming another code | `tests/test_momentum_testnet_trader.py::test_a_go_for_anything_else_opens_nothing` |
| D15 | Mainnet needs its explicit consent in code; the agent key is never the master key | LIVRAISON « Ce qui ne s'accélère jamais »; CLAUDE.md §5 | **existing** — code refusals | `tests/test_hl_transport.py::test_the_mainnet_needs_a_word_that_cannot_be_typed_by_accident`; `tests/test_l4_canary_porte.py::test_mainnet_without_its_explicit_flag_is_refused_before_any_call`; `tests/test_identity_check.py::test_an_agent_that_is_the_account_blocks` |
| D16 | The capital contract is protected by its hash; any change is a hashed revision Vincent decides | CLAUDE.md §1; LIVRAISON « Ce qui reste protégé par empreinte » | **new** — the hash LIVRAISON holds was checked by nothing; the test runs on every non-documentary PR (a docs-only PR takes the documentary lane, where D9 holds the merge) | `tests/test_capital_contract_hash.py::test_the_capital_contract_is_the_revision_whose_hash_livraison_holds` |
| D17 | Deploy only an exact commit of main, fast-forward only | skill `deployer-testnet` | **existing** — `scripts/deploy_testnet.sh` refuses | the script itself (no dedicated test) |
| D18 | After a deployment, the served product is walked read-only at 400 and 1 280 px | LIVRAISON « Les contrôles de parcours », « Ce qui se déclenche seul » | **existing** — `deploy_testnet.sh` → `scripts/journey_check.py`, exit 3 on anything new | `tests/test_journey_check.py::test_a_new_failure_flash_slow_settle_or_asks_doubled_is_said` |
| D19 | After a validation: re-pin and name his words in one commit and one push; a page added or removed never named silently | LIVRAISON « Une validation, un seul push » | **existing** — `scripts/name_validation.py` refuses a silent page; « one push » itself is not judged | `tests/test_name_validation.py::test_a_page_added_or_removed_is_never_named_silently` |
| D20 | Before any validation question, `local_tests.py --references` played every pinned reference on the head presented, and each page it lists as different is in the request | LIVRAISON « Avant de présenter à Vincent — la liste », `ecrans`; memory « Détails groupés sans arrêt » | **new** — `--references` records its run; Stop rule `references` refuses a validation question when no run matches the head (the session's worktree, or a worktree under twelve hours that has not moved since). « Each differing page in the request » is said in the refusal, not checked | `tests/test_message_rules.py::test_a_validation_asked_without_the_references_run_is_refused`, `::test_a_validation_asked_after_the_head_moved_is_refused`, `::test_a_run_whose_pytest_failed_does_not_count`; `tests/test_local_tests.py::test_the_command_runs_every_reference_and_names_the_pages` |
| D21 | Screens to validate are shown on a published page, never as a GitHub folder | memory « Valider sur une page, pas dans GitHub » | **not checkable** — from one message: the page is often sent earlier in the lot | — |
| D22 | Every validation page also goes to the reviews repository for GPT | memory « Écrans accessibles à GPT » | **not checkable** — another repository | — |
| D23 | The five DORA lines at each delivered chantier's closure and each week | LIVRAISON « DORA », « Sans rappel »; skill `dora` | **new** — Stop rule `dora`: a message announcing a delivery or a closed chantier carries délai, fréquence, taux d'échec, temps de rétablissement, taux de reprise. The weekly lines in PILOTAGE: not judged (nothing runs on a clock) | `tests/test_message_rules.py::test_a_delivery_announced_without_its_five_dora_lines_is_refused`, `::test_a_delivery_announced_with_its_five_dora_lines_passes`; `tests/test_dora_week.py` |
| D24 | DORA leads to process changes, written with the figure that will judge them | memory « DORA : en tirer des conséquences » | **not checkable** — content | — |
| D25 | Each merge says its lead time and CI runs; a small fix past 45 min or 3 runs is « DRIFT » | memory « Dérive des délais… » | **existing** — `merge_when_green.sh` | `tests/test_merge_when_green.py::test_each_merge_says_its_lead_time_and_ci_runs`, `::test_a_small_fix_past_45_minutes_or_3_ci_runs_is_flagged` |
| D26 | GitHub Actions spending said at each session and each merge | LIVRAISON « Ce qui se déclenche seul » | **existing** — `session_rules.py`, `actions_minutes.py`, `merge_when_green.sh` | `tests/test_session_rules.py::test_each_session_hears_the_actions_spending_and_how_to_spare_it`; `tests/test_actions_minutes.py` |
| D27 | The rules in force at each session; a stale worktree said | LIVRAISON « À chaque session » | **existing** — SessionStart hook | `tests/test_session_rules.py::test_an_old_worktree_is_told_its_rules_are_stale_and_where_main_s_are` |
| D28 | One visible clone, worktrees hidden and removed after merge; cleanup only after the merge is read back | LIVRAISON « Où vit le travail »; memories « Nettoyage seulement après fusion relue », « Un arbre propre… » | **not checkable** — a state over time; what an untracked file is worth is a judgement | — |
| D29 | What leaves main is kept by a verified tag and the bricks registry | LIVRAISON « Le legacy »; CLAUDE.md §2 | **existing** | `tests/test_briques_registry.py` |
| D30 | A PR body through `--body-file`: the shell runs backquotes in a double-quoted body | memory « Accents graves dans un corps de PR » | **new** — `command_rules.py`; a quoted heredoc goes | `tests/test_command_rules.py::test_a_pr_body_the_shell_would_run_is_refused`, `::test_a_pr_body_from_a_file_or_a_quoted_heredoc_goes` |
| D31 | A calendar claim is checked with `date -u` before it is written | LIVRAISON « Rapporter » | **not checkable** — from the message alone; what is a calendar claim is fuzzy | — |
| D32 | The report starts with the result | LIVRAISON « Rapporter » | **not checkable** — judgement | — |
| D33 | Each message of Vincent's acknowledged first; long steps in the background | memory « Confirmer chaque message » | **not checkable** at the end of a turn; and it conflicts with « Tout en français », which observed that a line written before a tool reaches him as an English summary | — |
| D34 | An estimate is an end time measured on real durations | memory « Déviances du 2026-11-25 » (4) | **not checkable** | — |
| D35 | CLAUDE.md updated in the same commit when a decision or convention changes | LIVRAISON « Rapporter » | **not checkable** — whether a change is a decision | — |
| D36 | The delegated convergence: tests, CI green, adversarial review obtained, no unresolved BLOCKER | LIVRAISON « La convergence vers Mainnet, déléguée » | **existing, partly** — D6 for the CI, Q3 for a review obtained; « no unresolved BLOCKER » is a judgement | see D6, Q3 |
| D37 | The ephemeral machine's spending within its envelope, each resource deleted | LIVRAISON « La convergence… déléguée » | **not checkable** by these hooks — a billing state outside the repository | — |
| D38 | The full mutation campaign at the capital gates | LIVRAISON « Trois niveaux de risque » | **not checkable** — when a gate is reached is a decision; the campaign is the `checkpoint`'s | — |

## Quality (qualité) and presentation to Vincent

| # | rule | source | mechanism | proof |
|---|---|---|---|---|
| Q1 | Every bug becomes a test before its fix; a test that fails without the change | CLAUDE.md §5; LIVRAISON « Ce que vaut une preuve » | **existing, partly** — **Proof.** must say it (D1); whether the test fails without the fix is not verified per PR (targeted mutations at Testnet, full campaign at the capital gates) | `tests/test_pr_says.py` |
| Q2 | The exact counter-case; the observable result, not the call; a guarantee confronted to failures | LIVRAISON « Ce que vaut une preuve »; skill `verification-contradictoire` | **not checkable** — judgement | — |
| Q3 | Codex is the independent review, through `scripts/codex_review.py`; only an obtained output counts | LIVRAISON « La chaîne de qualité » (« jamais un avis Codex écrit sans sortie obtenue ») | **existing** — the script's exit codes; **new** — its record and Stop rule `codex`: a Codex finding or verdict reported needs a review obtained (exit 0) in the last 24 hours on this Mac | `tests/test_codex_review.py::test_every_failure_is_said_and_never_counted_as_a_review`, `::test_each_review_s_outcome_is_recorded_for_the_stop_hook`; `tests/test_message_rules.py::test_a_codex_verdict_without_a_review_obtained_is_refused` |
| Q4 | Codex reviews read-only | LIVRAISON « Pourquoi un script pour Codex » | **existing** — the folder's state compared before and after | `tests/test_codex_review.py::test_an_untracked_file_or_a_folder_outside_git_changed_is_never_read_only` |
| Q5 | An adversarial review for orders, capital, authorisations, isolation; proportionate, two or three passes | LIVRAISON « La chaîne de qualité »; memory « Revue proportionnée » | **existing, partly** — the pass history of `codex_review.py`; which change needs it is a judgement | F7's test |
| Q6 | Security: an explicit review when access, sessions, keys or permissions are touched | LIVRAISON « La chaîne de qualité », Sécurité | **existing, partly** — plugin `security-guidance`'s automatic warnings (outside the repository); the explicit review is a judgement | — |
| Q7 | The product designer's self-review with each screens delivery; the short pass of `revue-produit-ux` §0 bis on each screen change | LIVRAISON « Revue de product designer »; skill `revue-produit-ux` | **existing, partly** — `presentation_check.py`'s `besoin` and `revue` lines on a page asking a decision | `tests/test_presentation_check.py` |
| Q8 | Journeys followed at 400 and 1 280 px, one object coherent across pages, menus open, useful states, one consolidated independent review | LIVRAISON « Les contrôles de parcours, systématiques » | **existing, partly** — the `ecrans` line on pages, the CI `journeys` lane, `journey_check.py` at each deployment; the aesthetic judgement is not checkable | `tests/test_presentation_check.py`; `tests/test_journey_check.py` |
| Q9 | Before presenting: the nine-point box on any page asking a decision | LIVRAISON « Avant de présenter à Vincent — la liste » | **existing** — `presentation_check.py` (PreToolUse on `Artifact`) | `tests/test_presentation_check.py::test_the_lines_count_only_inside_the_box` |
| Q10 | The list holds in chat, in a PR, in a review folder too | LIVRAISON « La liste vaut pour toute demande » | **new, partly** — three of its nine points are judged in chat: `recommandation`, `ecrans` (rule `references`), `revue` (rule `codex`); `besoin`, `sources`, `servi`, `preuves`, `mots`, `limites` are judgements of content | the tests of F3, D20, Q3 |
| Q11 | Local tests targeted, one process, `nice`; never a whole suite nor every journey on the Mac or the VPS | LIVRAISON « Ce qui se déclenche seul »; CLAUDE.md §4 | **existing** — `local_tests_guard.py` (PreToolUse on Bash) | `tests/test_local_tests_guard.py` |
| Q12 | Everything in French; no English word in a message to Vincent | CLAUDE.md (« Répondre en français »); memory « Tout en français » | **new** — Stop rule `francais`: English sentences outside code, paths, quotations, links and quoted labels; the words he named (push, fetch, relay, single send) and kin (rebase, flaky, feedback). « review » and « Busy » are left out: the product's own buttons say them, unquoted in 7 of the 9 uses measured | `tests/test_message_rules.py::test_english_sentences_are_refused`, `::test_quoted_labels_code_paths_quotations_and_links_are_never_english_prose`, `::test_the_english_words_vincent_named_are_refused_in_a_french_message` |
| Q13 | No code without its name: each label named at its first occurrence | CLAUDE.md §5; memory « Reports open with four plain questions » | **not checkable** with a low false-block rate: 48 of the last 600 messages (8 %) carry a label not followed by its name, mostly names Vincent uses (D2, R7, P2) | — |
| Q14 | A filtered test run never decides a commit (`pytest … \| tail && git commit`) | memory « Un pipe vers tail masque l'échec avant un commit » | **new** — `command_rules.py`; `set -o pipefail` lets it go | `tests/test_command_rules.py::test_a_filtered_test_run_then_a_commit_is_refused` |
| Q15 | `UNKNOWN` is never `FLAT`; one position per (coin, hypothesis); the execution key never the master key | CLAUDE.md §5 | **existing** — the execution core's invariants and their tests (D15 for the key) | D15's tests |
| Q16 | An absence is proven, never inferred from a failure | memory « Une absence se prouve… » | **existing, partly** — `merge_when_green.sh` refuses when the open PRs cannot be read; elsewhere a judgement | `tests/test_merge_when_green.py::test_open_prs_that_cannot_be_read_refuse_the_merge` |
| Q17 | Never `git checkout` to undo a trial edit | memory « Jamais git checkout pour annuler un essai » | **not checkable** — `git checkout -- <file>` has legitimate uses | — |
| Q18 | A wait loop never waits on itself (`pgrep -f` matching its own command line) | memory « Déviances du 2026-11-25 » (6) | **not checkable** without false blocks: macOS's `pgrep` leaves out its own ancestors, so the self-match needs a second, detached shell; refusing `pgrep -f` would have hit 586 legitimate polls in the transcripts | — |
| Q19 | A flaky test made deterministic in the next lot; a render test waits two frames | memory « Déviances du 2026-11-25 » (7) | **not checkable** | — |
| Q20 | A review of the whole rather than bugs one by one | memory « Revue d'ensemble plutôt que bugs un par un » | **not checkable** | — |
| Q21 | A reviewer's recommendation is never Vincent's decision; only his words name a validation | LIVRAISON la liste, `mots`; memory « Une recommandation de revue n'est pas une décision de Vincent » | **existing** — `name_validation.py` names his words; **new, partly** — D9 reads only what he typed | `tests/test_name_validation.py::test_only_the_manifests_whose_pages_changed_are_named_with_vincent_s_words`; D9's tests |
| Q22 | A public page passes a product review and a marketing review | memory « Revue produit ET marketing avant validation » | **not checkable** — judgement | — |
| Q23 | Fable sparingly, Codex for reviews, Opus builds | memory « Fable avec parcimonie » | **not checkable** — judgement | — |
| Q24 | Comments answered in their thread, not resolved; no republication at each comment | memories « Réponses de commentaires visibles », « Pas de republication par commentaire » | **not checkable** by these hooks | — |
| Q25 | Screens opened in his browser, never a link to fetch | memory « Ouvrir les écrans moi-même » | **not checkable** | — |
| Q26 | A render capture is believed after checking the server that served it | memory « Capturer un rendu local… » | **not checkable** | — |

## What each new rule was measured against

**The Stop rules** were run on the project's own transcripts: the turn-final assistant message of every turn of the 29
main sessions under `~/.claude/projects/-Users-vsalamand-Claude-openinterests/` — 3 252 messages, 2026-09-24 to
2026-11-26 — and, apart, on the last 600 (2026-11-21 to 2026-11-26). A **false block** is a message refused that broke
no rule (read one by one); a refusal of a real breach is the rule working. `references` and `codex` were measured on
their trigger with no record present, the worst case: their records are new.

| rule | refused, whole corpus | of which false | refused, last 600 | of which false |
|---|---|---|---|---|
| `dora` | 56 (1.7 %) | 4 (0.12 %): « la valeur admin est livrée au tiers du chemin », « ce qui est livré » describing a file twice, « celle qui est livrée » | 3 (0.5 %) | 0 |
| `references` | 98 (3.0 %) | 5 (0.15 %): a plan listing « les points à valider », a page's layout described, a DORA cause, a future heading, a rule to validate | 7 (1.2 %) | 1 (0.17 %) |
| `recommandation` | 6 (0.2 %) | 0 | 0 | 0 |
| `commande` | 20 (0.6 %) | 2 (0.06 %): an API key he had to type, a GitHub sign-in in his browser — both reserved gestures not said as such | 13 (2.2 %) | 0 |
| `francais` | 186 (5.7 %): 157 messages in English, 29 with a named word | 0 — the hits in French messages were quotations, links and product copy, now left out | 146 (24.3 %): the sessions of 2026-11-23 and 24, in English | 0 |
| `fusion` | 1 (0.03 %) | 0 | 0 | 0 |
| `codex` | 24 claims (0.7 %) | not measurable: the record did not exist; each claim followed a real review | 2 | — |

All rules together: 11 false blocks in 3 252 messages (0.34 %), 1 in the last 600 (0.17 %). Claude Code's own lines
(an API error, a usage limit) are never judged.

**The command rules** were run on every Bash command of the same transcripts and their subagents' — 79 675 commands;
9 676 distinct ones since 2026-11-21, when the merge script and rule #1482 were in force.

| rule, since 2026-11-21 | refused | of which a breach | of which false | of which a form to change |
|---|---|---|---|---|
| merge gate | 134 (1.4 %) | 5 — commands merging several PRs | 16 (0.17 %) — « merge » as a word on a line with `gh` (a jq label, a PR body in a here-document, a grep), and 6 texts (a test file, hook tests, edits of the gate) | 113 (1.17 %) — the script by a relative path, or run then its log read in the same command: the canonical command by its absolute path, or `run_in_background`, does it |
| PR body run by the shell | 0 (15 before) | — | 0 | — |
| filtered tests then a commit | 37 (0.38 %) | 37 — each `pytest … \| tail …; git commit` | 0 | — |

Over the whole corpus the gate refused 772 direct `gh pr merge`, all before the merge script was the rule.

**The ratification**, on this session's real transcript (`scripts/merge_ratified.py`): both real ratifications would
now be asked again. #1519 — he had written « Oui ok », which no longer ratifies a merge exclusion. #1543 — his « Je
ratifie » answered « Réponds « Je ratifie #1543 » », a request that named no head, so the ratification binds to none
(Codex, 2dccd609: a ratification must bind to the head merged). The request to make: « Réponds « Je ratifie #1543 à
159fb276 » » — LIVRAISON already asks for « la tête exacte ».

**How the gate came to be coarse.** A first gate parsed shell. A security review found three bypasses (a PR number in a
variable, files unread — both failing open —, wrappers and nested shells); Codex's adversarial review of the fix found
four more (`gh --repo … pr merge`, line continuations, a substitution in an unquoted here-document, `bash -s --`, the
script's own `--alone` swallowing a token, a quoted question taken for a ratification); a second security review six
more (shell options, `.`/`source`, `env -S`, `exec -a`, functions, `$'…'`, piped here-documents); a third review five
(a `cd … &&` or another copy of the script, `gh api graphql`, `repos/…/merges`, `gh alias`, an API write; a test
override of the transcript; a truncated file list; the gate not protected by itself) and Codex, on the redesign, three
(a check judged once before the wait, a context not spent, a ratification not bound to its head); a fourth review three (a rename escaping the exclusions, forgeable evidence, attached API flags and GraphQL) and Codex, again, four (a variable verb behind `--repo`, a rename, a handoff expiring during the wait, a compliant message refused by `fusion`); Codex on the next head, two (the gate's own code editable in place, a quoted « Le chantier est clos » taken for an announcement); a fifth review, two (path strings for the evidence; `gh` by any path, a merge named on another line, a variable as the command). Each is a test. A trigger on any mention of the script would have refused 183 of the
197 commands that named it since 2026-11-21 (reading, editing, testing it): the gate triggers on the script given an
argument, or fed by `xargs`, `source` or `.`.

## Limits

- The Stop hook judges words. It sees a breach the message states; it cannot see what the message leaves unsaid, nor
  a judgement it should have made. 31 rules stay judgements, listed above.
- A message refused twice for the same rule ends the turn with a warning: the hook never loops, so a stubborn breach
  reaches Vincent with its warning.
- `references` and `codex` trust records written on this Mac by the scripts themselves; a record can be fresher than the
  head presented when the work is spread over worktrees (twelve hours, unmoved worktree).
- The hooks read `.claude/settings.json` of the session's project folder: they hold in a session opened on a checkout
  that has them.
- String-level command checks can always be bypassed by a determined actor with shell access. The out-of-band
  channel would be a GitHub required review — which Vincent cannot give on his own PRs — or a ruleset rule on the
  protected paths: the follow-up, a repository setting for Vincent to decide.
- The merge gate is a guard against this assistant's drift, not against an adversary with shell access: a transcript
  forged by a program the assistant writes and runs elsewhere, or by a script whose text does not name the path,
  is not seen; GitHub's ruleset is the security boundary.
- The merge gate is a guard for this assistant, not a security boundary. A renamed copy of the merge script, a
  program calling GitHub itself, an encoded command, a terminal or GitHub's web page are not seen. The robust layer is GitHub's: the
  ruleset « Merga » requires only the `tests` check today; a required review or a rule on the protected paths
  (`docs/CONTRAT-CAPITAL.md`, `.github/workflows/`, `deploy/`, `docs/LIVRAISON.md`, `CLAUDE.md`) would hold everywhere —
  a change of the repository's settings, Vincent's to decide.
