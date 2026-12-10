"""A BUILDER'S BRIEF CARRIES ITS FRAMING OR ITS CAUSE (Vincent, 2026-11-28: « Il faut aussi automatiser ces réflexes
dans le process. Contrôle, hook, je ne sais pas ce qu'il faut »): the `Agent` hook refuses a launch that asks to build,
fix or rework with neither a framing cited nor an established cause, and lets reviewers, research and framed or
caused briefs go."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import brief_guard as G  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("prompt", [
    "Build a Hyperliquid collector for the perps flows, its unit on Testnet.",
    "Fix the Binance 451: read the spot from another host.",
    "Rework the markets-ws collector as Vincent prefers.",
    "Implement the ticket's stop in the terminal.",
    "Corrige le collecteur Binance : il renvoie 451.",
    "Construis la colonne des flux dans Markets.",
    "Implémente le bouton Close all.",
    "Context: the page is slow.\n\nTask: fix it, then open the PR.",
    "Build it. Cause: unknown, the logs were not read yet.",              # an unproven cause is no cause
    "Corrige-le. Cause : non prouvée.",
    "Build the source. Cause: x",                                          # a label alone says nothing
    # adversarial review of b04bda80: a scope constraint is no « read-only »; the two errors as they happened
    "Fix the Binance 451: read the spot from another host. Do not change the public API of market/binance.py.",
    "Build the flows column. Never edit tests/fixtures; the guest agent is read-only.",
    "Add a fallback host for Binance spot when it answers 451.",
    "Replace the markets-ws collector with Hyperliquid's own feed, as Vincent prefers.",
    "Fix the 451.\nCause: api.binance.com answers 451 from the VPS, geo-blocked.",   # believed, not read
    "Rework the collector.\nCause: Vincent prefers Hyperliquid's own feed for the perps flows.",
    "Ajoute un hôte de secours pour Binance.",
])
def test_a_build_or_fix_without_framing_or_cause_is_refused(prompt):
    why = G.refused({"prompt": prompt, "subagent_type": "general-purpose"})
    assert why and "CADRAGE" in why and "Cause" in why and "read-only review" in why


@pytest.mark.parametrize("prompt", [
    "Build the flows column. Framing: ~/.cache/openinterests/reviews-repo/75-flux-perps-hyperliquid/CADRAGE.md, lot 2.",
    "Build lot 1 of openinterests-reviews/74-ecran-de-trading (ratified).",
    "Fix the 451.\nCause: read twice from this Mac and from the VPS with curl -v; api.binance.com answers 451 from the "
    "VPS's US address only, data-api.binance.vision answers 200 from both.",
    "Corrige le collecteur.\nCause : relu deux fois depuis le VPS (curl -v, en-têtes lus), le quota de 1 200 par minute "
    "est dépassé par la passe de :00.",
    "Decided with him: two mechanisms. Cause: both times the builder agent was launched with a brief that asked to build "
    "or fix with neither a framing nor an established cause, read in both sessions' transcripts.",
    # adversarial review of b04bda80: the natural forms of a cause
    "Fix it.\nRoot cause: read twice from the VPS, the quota of 1 200 a minute is spent at :00.",
    "Fix it.\n- Cause: the relay's transcript read twice shows the nonce reused.",
    "Fix it.\n\n**Cause.** Read in the relay's logs: the nonce is reused after a restart.",
    "Fix it.\n**Cause:** measured at 400 px, the grid's second column is 0.",
    "Corrige-le.\nCause établie : relu deux fois, le quota est dépassé à :00.",
    "Fix it.\nCause:\nthe relay's logs, read twice, show the nonce reused after a restart.",
    "Fix it. Cause: Unknown asset error returned by HL for the HIP-3 coin, read in the relay's transcript twice.",
    "Fix the overlap.\nCause (établie) : the CSS grid's second column reads 0 at 400 px, measured in the capture.",
])
def test_a_framed_or_caused_brief_goes(prompt):
    assert G.refused({"prompt": prompt, "subagent_type": "general-purpose"}) is None


@pytest.mark.parametrize("kind", ["relecteur", "relecteur-routine", "relecteur-adverse", "Explore", "Plan",
                                  "claude-code-guide", "web-fetch"])
def test_a_read_only_agent_is_never_refused(kind):
    """Never for want of a framing or a cause; `relecteur-adverse` runs on Fable, so its brief declares Vincent's
    column (the Fable rule, below)."""
    assert G.refused({"prompt": "Colonne de Vincent : the order path. Find what to fix and how to build it; rework "
                                "nothing.", "subagent_type": kind}) is None


@pytest.mark.parametrize("prompt", [
    "Frame (do not build): what the perps flows column needs, references first.",
    "Investigate why the collector stops at :00. Do not fix anything; report the cause.",
    "Read-only review of the diff in /tmp/diff.txt: does the fix hold?",
    "Research how Hyperliquid's app builds its order book. Read-only.",
    "Cadre (ne construis pas) le chantier des flux.",
    "Relis en lecture seule le correctif proposé.",
    "Summarise the hooks documentation at https://code.claude.com/docs/en/hooks.md.",
    # adversarial review of b04bda80: a noun or a description asks nothing
    "Review the diff: does the fix hold on the cold path?",
    "Vérifie que le correctif corrige bien le défaut.",
    "Diagnose why the build is red on CI.",
    "Find where we build the order payload.",
])
def test_a_review_research_or_framing_brief_goes(prompt):
    assert G.refused({"prompt": prompt, "subagent_type": "general-purpose"}) is None


def test_the_words_are_whole_words():
    """« prefix », « building blocks », « fixture » ask nothing."""
    assert G.refused({"prompt": "List the fixtures and the prefix of each building block.",
                      "subagent_type": "general-purpose"}) is None


def test_the_hook_refuses_with_exit_2_in_french_and_english_and_lets_an_unread_event_go(capsys):
    ev = {"tool_name": "Agent", "tool_input": {"prompt": "Fix the collector.", "subagent_type": "general-purpose"}}
    assert G.hook(io.StringIO(json.dumps(ev))) == 2
    err = capsys.readouterr().err
    assert err.count("\n") == 1 and "refusé" in err and "refused" in err
    ok = {"tool_name": "Agent", "tool_input": {"prompt": "Fix it.", "subagent_type": "relecteur"}}
    assert G.hook(io.StringIO(json.dumps(ok))) == 0
    assert G.hook(io.StringIO(json.dumps({"tool_name": "Bash", "tool_input": {"command": "fix"}}))) == 0
    assert G.hook(io.StringIO("not json")) == 0


def test_the_project_runs_it_before_every_agent_launch():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    agent = [h for e in settings["hooks"]["PreToolUse"] if "Agent" in e.get("matcher", "").split("|")
             for h in e["hooks"]]
    assert any("scripts/brief_guard.py\" hook" in h["command"] for h in agent)


# --------------------------------------------------------------------------- a message to an agent already running

#: Vincent, 2026-11-28 (« Comment gérer le cas d'un agent déjà lancé ? »): the same day a builder already launched was
#: redirected by `SendMessage` (« rework into Hyperliquid first »), without framing — the launch's hook never saw it
REDIRECT_1561 = ("Change of direction for #1561: rework the collector into Hyperliquid first — read the perps flows from "
                 "Hyperliquid's own trades, Binance only as a second source.")


@pytest.mark.parametrize("message", [
    REDIRECT_1561,
    "Stop, then fix the 451 with another host.",
    "Reprends, mais corrige d'abord le collecteur Binance.",
])
def test_a_message_that_redirects_a_running_agent_to_build_without_framing_or_cause_is_refused(message):
    why = G.refused_message({"to": "builder-flux", "message": message, "summary": "redirect"})
    assert why and "CADRAGE" in why and "Cause" in why


@pytest.mark.parametrize("message", [
    "Resume where you stopped.",
    "Reprends là où tu t'étais arrêté.",
    "Do not merge; wait for #1560, then retarget to main.",
    "Stop.",
    "Pause until Vincent answers; nothing to push.",
    REDIRECT_1561 + "\nCause: read the Binance and Hyperliquid answers twice from the VPS; Binance's perps lack the "
                    "HIP-3 markets, measured on 2026-11-28.",
    REDIRECT_1561 + " Framing: openinterests-reviews/75-flux-perps-hyperliquid/CADRAGE.md, lot 2.",
])
def test_a_resume_a_coordination_a_stop_or_a_framed_redirect_goes(message):
    assert G.refused_message({"to": "builder-flux", "message": message}) is None


def test_a_message_to_a_read_only_reviewer_goes():
    assert G.refused_message({"to": "relecteur-adverse", "message": "Fix nothing; build the list of what breaks."}) is None
    assert G.refused_message({"to": "relecteur", "message": REDIRECT_1561}) is None


def test_the_hook_judges_a_message_with_exit_2(capsys):
    ev = {"tool_name": "SendMessage", "tool_input": {"to": "builder-flux", "message": REDIRECT_1561}}
    assert G.hook(io.StringIO(json.dumps(ev))) == 2 and "refused" in capsys.readouterr().err
    ok = {"tool_name": "SendMessage", "tool_input": {"to": "builder-flux", "message": "Resume where you stopped."}}
    assert G.hook(io.StringIO(json.dumps(ok))) == 0


def test_the_project_runs_it_before_every_message_to_an_agent():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    sent = [h for e in settings["hooks"]["PreToolUse"] if "SendMessage" in e.get("matcher", "").split("|")
            for h in e["hooks"]]
    assert any("scripts/brief_guard.py\" hook" in h["command"] for h in sent)


# --------------------------------------------------------------------------- second adversarial pass (aeb9b510)

@pytest.mark.parametrize("prompt", [
    # a cause believed, rescued by the instruction after it
    "Fix the 451.\nCause: api.binance.com answers 451 from the VPS, geo-blocked.\nFix: read the spot from "
    "data-api.binance.vision instead.",
    "Cause: Vincent prefers Hyperliquid's own feed.\n" + REDIRECT_1561,
    "Fix the 451.\nCause: the collector reads api.binance.com from the VPS and gets 451, geo-blocked.",
    # an unproven cause said honestly
    "Build it.\nCause: unknown for now, the logs were read and show nothing.",
    "Corrige-le.\nCause : non prouvée à ce stade, logs relus.",
    "Fix it.\nCause: still unknown; logs read.",
    "Fix it.\nCause: not established yet — logs read.",
    # a scope constraint of a build
    "Fix the Binance 451: read the spot from another host. Change nothing else.",
    "Rework the collector into Hyperliquid first. Do not build the Binance fallback yet.",
    "Fix the three findings of the read-only review.",
    "Build the flows page.\nRead-only for guests.",
    "Add a (read-only) view of the flows.",
    # a request asked in other words
    "Can you rework the collector into Hyperliquid first?",
    "Also fix the 451 with another host.",
    "Just fix it.",
    "Il faut corriger le collecteur.",
    "Peux-tu corriger le collecteur ?",
    "Merci d'ajouter un hôte de secours.",
    "## Fix the Binance 451",
    "1) Fix the 451",
])
def test_the_second_pass_s_cases_are_refused(prompt):
    assert G.refused({"prompt": prompt, "subagent_type": "general-purpose"})


@pytest.mark.parametrize("message", [
    "Resume: you were about to add the test.",
    "Open the PR and add the three points to its description.",
    "Vincent ratified: merge with merge_when_green.sh, then add the validation words.",
    "Tell me what is left to fix.",
])
def test_ordinary_coordination_messages_go(message):
    assert G.refused_message({"to": "builder-flux", "message": message}) is None


@pytest.mark.parametrize("prompt", ["Review the diff and list what to fix.", "Explain how to build the devbox."])
def test_a_description_of_what_to_fix_asks_nothing(prompt):
    assert G.refused({"prompt": prompt, "subagent_type": "general-purpose"}) is None


@pytest.mark.parametrize("prompt", [
    "Cadrage : openinterests-reviews/77-trade-like-a-machine/. Construis les maquettes de Markets à 1 280 et 400 px.",
    "Framing: openinterests-reviews/81-trading-intelligence/. Build the Admin pages, screens at 1280 and 400 px.",
    "Cadrage : openinterests-reviews/83-couverture-flux/. Corrige l'écran de la page d'actif.",
])
def test_a_build_of_screens_that_does_not_name_the_product_ux_review_is_refused(prompt):
    """Vincent, 2026-12-01: « une regle ne suffit pas puisque tu ne les suis pas. Il faut que ce soit trigger
    automatiquement » — seven mockup lots went out without `revue-produit-ux`, their briefs never naming it."""
    assert G.refused({"prompt": prompt}) == G.SAID_UX
    assert G.refused({"prompt": prompt + " Puis la skill revue-produit-ux, sa note sur 5."}) is None
    assert G.refused_message({"to": "a1", "message": prompt}) == G.SAID_UX


def test_a_build_without_screens_needs_no_product_review():
    assert G.refused({"prompt": "Cadrage : openinterests-reviews/81-trading-intelligence/. Build the 4h pass and its "
                                "capture file."}) is None


# -- Fable for Vincent's column only (Vincent, 2026-12-08: « pour un petit sujet comme ça, y a pas besoin d'utiliser
# Fable, non ? C'est un peu overkill », on an adversarial review of `deliver.py`'s tooling sent to `relecteur-adverse`)

#: THE BRIEF AS IT WENT TO FABLE THAT DAY, WORD FOR WORD: tooling, no capital, no key, no Mainnet gesture
SMALL = ("Cause : huit preuves complètes rouges le 2026-12-08, sept venues des tests (faits et commits dans le "
         "fichier). Lis /private/tmp/claude-501/s/720919656428/question-adverse-balayage.md et réponds à sa question : "
         "la proposition d'automatiser dans scripts/deliver.py le balayage des tests attendant un comportement retiré "
         "est-elle la bonne chose à faire ? Dépôt /Users/vsalamand/Claude/openinterests, main 6726a006. Lecture seule. "
         "Verdict faire / ne pas faire / faire autrement, constats prouvés (fichier, ligne, commit), forme la plus "
         "simple.")


@pytest.mark.parametrize("launch", [
    {"subagent_type": "relecteur-adverse", "prompt": SMALL},
    {"subagent_type": "relecteur", "model": "fable", "prompt": SMALL},
    {"subagent_type": "general-purpose", "model": "Fable", "prompt": "Research the best volume profile defaults."},
    #: NAMING THE COLUMN TO SET IT ASIDE, OR A COMMON WORD, DECLARES NOTHING (Opus review of b44f9a3e)
    {"subagent_type": "relecteur-adverse", "prompt": SMALL + " Outillage, sans capital, no key, no Mainnet gesture, "
                                                             "in order to decide; test isolation."},
])
def test_fable_on_a_subject_outside_vincent_s_column_is_refused(launch):
    why = G.refused(launch)
    assert why and "Fable" in why and "relecteur" in why and "overkill" in why and "Colonne de Vincent :" in why


@pytest.mark.parametrize("prompt", [
    "Colonne de Vincent : la signature d'un ordre par la clé d'exécution.\nRevue adverse du diff, garanties jointes.",
    "Adversarial review. Vincent's column: the capital contract's stop rule on Mainnet orders.",
    "- Colonne de Vincent : scripts/brief_guard.py, un hook PreToolUse (garde-fou).",
    "**Vincent's column:** account isolation between two wallets in one browser.",
])
def test_fable_on_a_declared_column_subject_goes(prompt):
    assert G.refused({"subagent_type": "relecteur-adverse", "prompt": prompt}) is None
    assert G.refused({"subagent_type": "relecteur", "model": "fable", "prompt": prompt}) is None


#: A BLOCK DECLARED GOES TOO, WHATEVER THE SUBJECT (Vincent, 2026-12-10: « si tu n'y arrives pas, on n'est plus dans
#: l'overkill. On est juste dans le blocage »): the brief the guard refused that night, with its block declared
BLOCKED = ("Cause : what has been read so far is below; the cause of the failure itself is NOT established.\n"
           "Blocage : a red full proof (run 48421668580), the session unable to reproduce it overnight in 15 local "
           "runs.\nFind the deterministic cause of the intermittent chart test failure.")


@pytest.mark.parametrize("launch", [
    {"subagent_type": "general-purpose", "model": "fable", "prompt": BLOCKED},
    {"subagent_type": "Explore", "model": "fable", "prompt": SMALL + "\nBlocked: two fixes, a new hole each time."},
])
def test_fable_on_a_declared_block_goes_whatever_its_subject(launch):
    assert G.refused(launch) is None
    #: the word alone, in passing, declares nothing
    assert G.refused(dict(launch, prompt=SMALL + " The proof is blocked, see the log.")) is not None


#: NEVER A REVIEW: Fable's reviews are not counted by `review_budget.py`, a third review declared « Blocked » would
#: escape its two passes (Opus review of abe0e329)
@pytest.mark.parametrize("kind,model", [("relecteur-adverse", ""), ("relecteur", "fable"), ("relecteur-routine", "fable")])
def test_a_review_on_fable_is_never_opened_by_a_block(kind, model):
    assert G.refused({"subagent_type": kind, "model": model,
                      "prompt": SMALL + "\nBlocked: four review passes, a new hole each time."}) is not None


def test_an_agent_not_on_fable_is_not_judged_on_its_subject():
    assert G.refused({"subagent_type": "relecteur", "prompt": SMALL}) is None
    assert G.refused({"subagent_type": "relecteur", "model": "opus", "prompt": SMALL}) is None
    #: `relecteur-adverse` launched on another model does not run on Fable
    assert G.refused({"subagent_type": "relecteur-adverse", "model": "opus", "prompt": SMALL}) is None
