"""A PULL REQUEST SAYS ITS RESULT, ITS RISK AND ITS PROOF, OR IT IS NOT MERGED (`scripts/pr_says.py`; the lighter
delivery circuit Vincent ratified on 2026-12-15)."""
from __future__ import annotations

from scripts import pr_says as P

#: THE PATHS BELOW ARE DATA HERE (what a PR says for them), never tested here: this test aims at none of them
#: (`scripts/local_tests.py`, `aimed_at`)
NAMES_FILES_AS_DATA = True

FULL = """**Result.** The asset page waits for its view after a Busy refusal.

**Risk.** No capital path; the asset page's script.

**Proof.** 8 tests failing before the change, 8 mutations killed.
"""


def test_three_labels_whatever_the_paths():
    """L4 of the lighter circuit (Vincent, 2026-12-15): Result, Risk and Proof, for a document, the code, a page, a fix,
    a new source alike; no other label is asked."""
    for changed in (["docs/PILOTAGE.md"], ["src/openinterests/orders/relay.py"], ["src/openinterests/app/ui.py"],
                    ["web/landing/index.html"], ["tests/fixtures/manual/web/asset-empty.html"],
                    ["src/openinterests/market/new_source.py"]):
        assert P.needed(changed) == ("Result", "Risk", "Proof"), changed
        assert P.missing(FULL, changed) == [], changed


def test_their_vocabulary_is_free():
    """No word is required nor refused inside a label: « not proven », « unknown », no reading verb, all pass."""
    body = ("**Result.** The key levels show for a visitor, not proven on Mainnet yet.\n\n"
            "**Risk.** Unknown for now beyond the chart's route, no capital.\n\n"
            "**Proof.** tests/test_key_levels.py, 4 tests failing before the change.")
    assert P.missing(body, ["src/openinterests/app/web.py"]) == []


def test_a_label_alone_or_absent_is_missing():
    assert P.missing(FULL.replace("**Proof.** 8 tests failing before the change, 8 mutations killed.", "**Proof.**"),
                     ["src/openinterests/app/ui.py"]) == ["Proof"]
    assert P.missing(FULL.replace("**Risk.**", "Risk:"), ["scripts/x.py"]) == ["Risk"]
    assert P.missing("", ["docs/a.md"]) == ["Result", "Risk", "Proof"]


def test_the_exit_says_what_is_missing(tmp_path, capsys):
    (tmp_path / "body").write_text("**Result.** something done here\n")
    (tmp_path / "changed").write_text("src/openinterests/app/ui.py\n")
    assert P.main([str(tmp_path / "body"), str(tmp_path / "changed")]) == 1
    said = capsys.readouterr().out
    assert "**Risk.**" in said and "**Proof.**" in said and "**Result.**" not in said
    (tmp_path / "body").write_text(FULL)
    assert P.main([str(tmp_path / "body"), str(tmp_path / "changed")]) == 0


def test_an_empty_label_never_borrows_the_next_one_s_words():
    """Codex review of a129f33b."""
    body = "**Result.**\n**Risk.**\n**Proof.** Twelve words here for proof only, and some more."
    assert P.missing(body, ["docs/a.md"]) == ["Result", "Risk"]


def test_a_framing_named_by_the_merge_is_cited_by_the_pr(tmp_path):
    framed = FULL + "\n**Framing.** openinterests-reviews/89-livraison-continue, validated.\n"
    assert P.missing(framed, ["tests/fixtures/ux/x.png"], framing="89-livraison-continue") == []
    assert P.missing(FULL, ["tests/fixtures/ux/x.png"], framing="89-livraison-continue") == ["Framing"]
    assert P.missing(framed, ["tests/fixtures/ux/x.png"], framing="90-another") == ["Framing"]
    (tmp_path / "body").write_text(framed)
    (tmp_path / "changed").write_text("tests/fixtures/ux/x.png\n")
    assert P.main([str(tmp_path / "body"), str(tmp_path / "changed"), "--framing", "89-livraison-continue"]) == 0


def test_what_does_not_undo_itself_is_held_for_vincent_and_nothing_else():
    """His column only (Vincent, 2026-12-17: « supprime-moi toutes les règles qui demandent mon accord. J'en ai marre. Je veux juste valider les maquettes »): the references he validated (every folder a VALIDATED.json pins,
    a new one included, the UX registry and its guard), the capital contract and a path naming a secret. The
    guardrails merge on their review and their receipt, as code, tests, workflows, CLAUDE.md, skills, documents and
    `deploy/`."""
    his = ["docs/CONTRAT-CAPITAL.md", "tests/fixtures/manual/web/asset.html", "tests/fixtures/momentum/ux/VALIDATED.json",
           "tests/fixtures/new_surface/web/VALIDATED.json", "tests/fixtures/ux/SURFACES.json", "tests/test_ux_coverage.py",
           ".env", "deploy/mainnet.env", "deploy/client_secret.json", "keys/agent.pem", "deploy/tls.key"]
    left = ["src/openinterests/orders/relay.py", "tests/test_relay.py", "CLAUDE.md",
            ".claude/skills/livraison/SKILL.md", "docs/PILOTAGE.md", "deploy/update.sh", "scripts/dora_week.py",
            "deploy/.envsync", "tests/fixtures/momentum/btc_plan.json", ".claude/skills/checkpoint/SKILL.md",
            ".claude/settings.json", "scripts/pr_says.py", "scripts/merge_when_green.sh", "tests/test_harness_rules.py", "scripts/local_tests_guard.py", "scripts/full_suite_green.py", "deploy/capital-paths.txt", "scripts/merge_guard.py", "scripts/mainnet_guard.py", ".claude/auto-mode.json", "scripts/deliver.py", "scripts/presentation_check.py", "deploy/mainnet-swap.sh", "deploy/mainnet-env.sh", "scripts/session_rules.py", "scripts/actions_minutes.py", "scripts/daily_digest.py", "scripts/review_budget.py", "scripts/test_impact_guard.py", "scripts/push_reviews.py", "scripts/mainnet_reads.py", "tests/conftest.py", ".github/workflows/browser-nightly.yml", ".githooks/pre-push"]
    assert P.reserved(his + left) == his


def test_the_reserved_exit_says_the_paths(tmp_path, capsys):
    f = tmp_path / "files"
    f.write_text("src/x.py\ndocs/CONTRAT-CAPITAL.md\n")
    assert P.main(["--reserved", str(f)]) == 1 and capsys.readouterr().out.split() == ["docs/CONTRAT-CAPITAL.md"]
    f.write_text("src/x.py\nCLAUDE.md\n")
    assert P.main(["--reserved", str(f)]) == 0


def test_no_guardrail_asks_his_words_any_more():
    """Vincent, 2026-12-17: « supprime-moi toutes les règles qui demandent mon accord. J'en ai marre. Je veux juste valider les maquettes ». Every script a hook of `.claude/settings.json` runs merges on its review and its
    receipt, none on his words; the page of mock-ups he validates is still checked at publication."""
    import json
    import re
    from pathlib import Path
    settings = json.loads((Path(__file__).resolve().parents[1] / ".claude" / "settings.json").read_text())
    run = {m for e in settings["hooks"].values() for g in e for h in g["hooks"]
           for m in re.findall(r"(scripts/[\w/]+\.py)", h["command"])}
    assert run and "scripts/presentation_check.py" in run
    assert P.reserved(sorted(run)) == [] and P.strict(sorted(run)) == []


def test_the_root_of_the_validated_folders_can_be_named(tmp_path, capsys):
    """Main's copy runs from a temporary file: the folders it reads are the repository's, named by `--root`."""
    (tmp_path / "tests" / "fixtures" / "shots").mkdir(parents=True)
    (tmp_path / "tests" / "fixtures" / "shots" / "VALIDATED.json").write_text("{}")
    f = tmp_path / "files"
    f.write_text("tests/fixtures/shots/a.html\n")
    assert P.main(["--reserved", str(f), "--root", str(tmp_path)]) == 1
    assert capsys.readouterr().out.split() == ["tests/fixtures/shots/a.html"]
