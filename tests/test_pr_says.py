"""A PULL REQUEST SAYS WHAT WAS CHECKED, OR IT IS NOT MERGED (`scripts/pr_says.py`; Vincent, 2026-11-21: « fais ce qu'il
faut pour déclencher les règles automatiquement »)."""
from __future__ import annotations

from scripts import pr_says as P

FULL = """**Result.** The asset page waits for its view after a Busy refusal.

**Risk.** No capital path; the asset page's script.

**Proof.** 8 tests failing before the change, 8 mutations killed.

**Review.** Codex adversarial, three passes on 99459de9: 4 defects fixed, then approved.

**Journeys.** Asset page as a visitor and signed, 400 and 1280 px, menus open; served 10483929 read back.
"""


def test_a_document_needs_its_three_points_only():
    assert P.needed(["docs/PILOTAGE.md"]) == ("Result", "Risk", "Proof")
    assert P.missing("**Result.** a new state written\n\n**Risk.** none, a document\n\n**Proof.** CI docs lane",
                     ["docs/PILOTAGE.md"]) == []


def test_code_needs_its_review_and_a_page_its_journeys():
    assert P.needed(["src/openinterests/orders/relay.py"]) == ("Result", "Risk", "Proof", "Review")
    assert P.needed(["src/openinterests/app/ui.py"]) == ("Result", "Risk", "Proof", "Review", "Journeys")
    assert P.needed(["tests/fixtures/manual/web/asset-empty.html"]) == ("Result", "Risk", "Proof", "Journeys")
    assert P.missing(FULL, ["src/openinterests/app/ui.py"]) == []


def test_a_label_alone_or_absent_is_missing():
    body = FULL.replace("**Journeys.** Asset page as a visitor and signed, 400 and 1280 px, menus open; served 10483929 "
                        "read back.", "**Journeys.**")
    assert P.missing(body, ["src/openinterests/app/ui.py"]) == ["Journeys"]
    assert P.missing(FULL.replace("**Review.**", "Review:"), ["scripts/x.py"]) == ["Review"]
    assert P.missing("", ["docs/a.md"]) == ["Result", "Risk", "Proof"]


def test_why_none_applies_is_an_answer():
    body = FULL.replace("**Journeys.** Asset page as a visitor and signed, 400 and 1280 px, menus open; served 10483929 "
                        "read back.", "**Journeys.** None visible: the references change in their head only, 140 "
                        "captures identical.")
    assert P.missing(body, ["tests/fixtures/manual/web/asset-empty.html"]) == []


def test_the_exit_says_what_is_missing(tmp_path, capsys):
    (tmp_path / "body").write_text("**Result.** something done here\n")
    (tmp_path / "changed").write_text("src/openinterests/app/ui.py\n")
    assert P.main([str(tmp_path / "body"), str(tmp_path / "changed")]) == 1
    said = capsys.readouterr().out
    assert "**Risk.**" in said and "**Journeys.**" in said and "**Result.**" not in said.split("required")[0]


def test_an_empty_label_never_borrows_the_next_one_s_words():
    """Codex review of a129f33b."""
    body = "**Result.**\n**Risk.**\n**Proof.** Twelve words here for proof only, and some more."
    assert P.missing(body, ["docs/a.md"]) == ["Result", "Risk"]


def test_the_idea_cards_and_filters_are_seen():
    """Codex review of a129f33b: drawn into the app's pages."""
    for f in ("idea_card.py", "idea_list.py", "markets_filters.py"):
        assert "Journeys" in P.needed([f"src/openinterests/app/{f}"])
    #: and the trader's and the strategies' former packages, wherever step 5 put them (docs/machine/ORG-STEP-5.md)
    for path in ("src/openinterests/execution/trader.py", "src/openinterests/ideas/strategies/engine.py",
                 "src/openinterests/ideas/plans.py", "src/openinterests/market/chart.py",
                 "src/openinterests/orders/record.py", "src/openinterests/notify/momentum_texts.py"):
        assert "Journeys" in P.needed([path]), path


def test_a_public_page_needs_its_marketing_review():
    """A PUBLIC PAGE IS REVIEWED FOR ITS PRODUCT AND ITS MARKETING BEFORE IT IS VALIDATED (Vincent, 2026-11-25: « je veux
    un process de review product UX et marketing avant validation finale, avec pour but de maximiser la note » ; « assure
    toi que cette règle soit appliquée automatiquement à travers le projet »): the presentation's files, its share image
    included, ask « **Marketing review.** » — its references, its note and the fate of its findings."""
    assert P.needed(["web/landing/index.html"]) == ("Result", "Risk", "Proof", "Journeys", "Marketing review")
    assert P.needed(["web/landing/assets/share.png"])[-1] == "Marketing review"
    body = FULL + ("\n**Marketing review.** Fresh-context marketer, 7 reference pages; 3.5/5 then 4.5/5; "
                   "4 findings fixed, 1 set aside with its reason.\n")
    assert P.missing(body, ["web/landing/index.html"]) == []
    assert P.missing(FULL, ["web/landing/index.html"]) == ["Marketing review"]
    assert "Marketing review" not in P.needed(["src/openinterests/app/ui.py"])


def test_what_does_not_undo_itself_is_held_for_vincent_and_nothing_else():
    """Vincent's « Ok » of 2026-11-27 (reviews/73 §4): his column only — the capital contract, the references he
    validated (every folder a VALIDATED.json pins, a new one included, the UX registry and its guard), a path naming a
    secret. Code, tests, workflows, CLAUDE.md, skills, documents and `deploy/` merge on their proof."""
    his = ["docs/CONTRAT-CAPITAL.md", "tests/fixtures/manual/web/asset.html", "tests/fixtures/momentum/ux/VALIDATED.json",
           "tests/fixtures/new_surface/web/VALIDATED.json", "tests/fixtures/ux/SURFACES.json", "tests/test_ux_coverage.py",
           ".env", "deploy/mainnet.env", "deploy/client_secret.json", "keys/agent.pem", "deploy/tls.key",
           ".claude/settings.json", "scripts/pr_says.py", "scripts/merge_when_green.sh", "tests/test_harness_rules.py",
           "scripts/session_rules.py", "scripts/presentation_check.py", "scripts/local_tests_guard.py",
           "scripts/phase_hint.py", "scripts/full_suite_green.py", "scripts/ci_ask.sh", "scripts/actions_minutes.py", "scripts/daily_digest.py"]
    left = ["src/openinterests/orders/relay.py", "tests/test_relay.py", ".github/workflows/tests.yml", "CLAUDE.md",
            ".claude/skills/livraison/SKILL.md", "docs/PILOTAGE.md", "deploy/mainnet-env.sh", "scripts/dora_week.py",
            "deploy/.envsync", "tests/fixtures/momentum/btc_plan.json", ".claude/skills/checkpoint/SKILL.md"]
    assert P.reserved(his + left) == his


def test_the_reserved_exit_says_the_paths(tmp_path, capsys):
    f = tmp_path / "files"
    f.write_text("src/x.py\ndocs/CONTRAT-CAPITAL.md\n")
    assert P.main(["--reserved", str(f)]) == 1 and capsys.readouterr().out.split() == ["docs/CONTRAT-CAPITAL.md"]
    f.write_text("src/x.py\nCLAUDE.md\n")
    assert P.main(["--reserved", str(f)]) == 0


def test_the_guardrails_cover_every_script_the_harness_runs():
    """Security review of this lot: a PR relaxing a hook would merge on the hook it relaxed. Each script a hook of
    `.claude/settings.json` runs is in the gate, held for Vincent."""
    import json
    import re
    from pathlib import Path
    settings = json.loads((Path(__file__).resolve().parents[1] / ".claude" / "settings.json").read_text())
    run = {m for e in settings["hooks"].values() for g in e for h in g["hooks"]
           for m in re.findall(r"(scripts/[\w/]+\.py)", h["command"])}
    assert run and run <= P.GATE, run - P.GATE


def test_the_root_of_the_validated_folders_can_be_named(tmp_path, capsys):
    """Main's copy runs from a temporary file: the folders it reads are the repository's, named by `--root`."""
    (tmp_path / "tests" / "fixtures" / "shots").mkdir(parents=True)
    (tmp_path / "tests" / "fixtures" / "shots" / "VALIDATED.json").write_text("{}")
    f = tmp_path / "files"
    f.write_text("tests/fixtures/shots/a.html\n")
    assert P.main(["--reserved", str(f), "--root", str(tmp_path)]) == 1
    assert capsys.readouterr().out.split() == ["tests/fixtures/shots/a.html"]
