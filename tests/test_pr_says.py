"""A PULL REQUEST SAYS WHAT WAS CHECKED, OR IT IS NOT MERGED (`scripts/pr_says.py`; Vincent, 2026-11-21: « fais ce qu'il
faut pour déclencher les règles automatiquement »)."""
from __future__ import annotations

import json

import pytest

from scripts import pr_says as P

#: THE PATHS BELOW ARE DATA HERE (what a PR says for them), never tested here: this test aims at none of them
#: (`scripts/local_tests.py`, `aimed_at`)
NAMES_FILES_AS_DATA = True

FULL = """**Result.** The asset page waits for its view after a Busy refusal.

**Risk.** No capital path; the asset page's script.

**Proof.** 8 tests failing before the change, 8 mutations killed.

**Review.** Codex adversarial, three passes on 99459de9: 4 defects fixed, then approved.

**Journeys.** Asset page as a visitor and signed, 400 and 1280 px, menus open; served 10483929 read back.
"""


UX = "\n**UX review.** revue-produit-ux: self-review then independent ergonomics review, 3/5 then 4/5.\n"


def test_a_document_needs_its_three_points_only():
    assert P.needed(["docs/PILOTAGE.md"]) == ("Result", "Risk", "Proof")
    assert P.missing("**Result.** a new state written\n\n**Risk.** none, a document\n\n**Proof.** CI docs lane",
                     ["docs/PILOTAGE.md"]) == []


def test_code_needs_its_review_and_a_page_its_journeys():
    assert P.needed(["src/openinterests/orders/relay.py"]) == ("Result", "Risk", "Proof", "Review")
    assert P.needed(["src/openinterests/app/ui.py"]) == ("Result", "Risk", "Proof", "Review", "Journeys", "UX review")
    assert P.needed(["tests/fixtures/manual/web/asset-empty.html"]) == ("Result", "Risk", "Proof", "Journeys",
                                                                        "UX review")
    assert P.missing(FULL + UX, ["src/openinterests/app/ui.py"]) == []


def test_a_label_alone_or_absent_is_missing():
    body = FULL.replace("**Journeys.** Asset page as a visitor and signed, 400 and 1280 px, menus open; served 10483929 "
                        "read back.", "**Journeys.**")
    assert P.missing(body + UX, ["src/openinterests/app/ui.py"]) == ["Journeys"]
    assert P.missing(FULL.replace("**Review.**", "Review:"), ["scripts/x.py"]) == ["Review"]
    assert P.missing("", ["docs/a.md"]) == ["Result", "Risk", "Proof"]


def test_why_none_applies_is_an_answer():
    body = FULL.replace("**Journeys.** Asset page as a visitor and signed, 400 and 1280 px, menus open; served 10483929 "
                        "read back.", "**Journeys.** None visible: the references change in their head only, 140 "
                        "captures identical.")
    assert P.missing(body + UX, ["tests/fixtures/manual/web/asset-empty.html"]) == []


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
    assert P.needed(["web/landing/index.html"]) == ("Result", "Risk", "Proof", "Journeys", "UX review",
                                                    "Marketing review")
    assert P.needed(["web/landing/assets/share.png"])[-1] == "Marketing review"
    body = FULL + ("\n**Marketing review.** Fresh-context marketer, 7 reference pages; 3.5/5 then 4.5/5; "
                   "4 findings fixed, 1 set aside with its reason.\n")
    assert P.missing(body + UX, ["web/landing/index.html"]) == []
    assert P.missing(FULL + UX, ["web/landing/index.html"]) == ["Marketing review"]
    assert "Marketing review" not in P.needed(["src/openinterests/app/ui.py"])


def test_what_does_not_undo_itself_is_held_for_vincent_and_nothing_else():
    """Vincent's « Ok » of 2026-11-27 (reviews/73 §4): his column only — the capital contract, the references he
    validated (every folder a VALIDATED.json pins, a new one included, the UX registry and its guard), a path naming a
    secret, and what decides the Mainnet swap's effects (Vincent, 2026-11-29). Code, tests, workflows, CLAUDE.md, skills,
    documents and the rest of `deploy/` merge on their proof."""
    his = ["docs/CONTRAT-CAPITAL.md", "tests/fixtures/manual/web/asset.html", "tests/fixtures/momentum/ux/VALIDATED.json",
           "tests/fixtures/new_surface/web/VALIDATED.json", "tests/fixtures/ux/SURFACES.json", "tests/test_ux_coverage.py",
           ".env", "deploy/mainnet.env", "deploy/client_secret.json", "keys/agent.pem", "deploy/tls.key",
           ".claude/settings.json", "scripts/pr_says.py", "scripts/merge_when_green.sh", "tests/test_harness_rules.py",
           "scripts/session_rules.py", "scripts/presentation_check.py", "scripts/local_tests_guard.py",
           "scripts/phase_hint.py", "scripts/brief_guard.py", "scripts/full_suite_green.py",
           "scripts/merge_guard.py", "scripts/actions_minutes.py", "scripts/daily_digest.py",
           "deploy/mainnet-swap.sh", "deploy/mainnet-env.sh"]
    left = ["src/openinterests/orders/relay.py", "tests/test_relay.py", ".github/workflows/tests.yml", "CLAUDE.md",
            ".claude/skills/livraison/SKILL.md", "docs/PILOTAGE.md", "deploy/update.sh", "scripts/dora_week.py",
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


# --------------------------------------------------------------------------- the cause of a fix, the framing of a source

#: Vincent, 2026-11-28 (« Il faut aussi automatiser ces réflexes dans le process »): a Binance 451 taken as final without
#: a second read built two workarounds; a Hyperliquid collector was reworked on a stated preference without checking it
#: answered the data need. A fix says its cause, a new source its framing — judged at merge.
CAUSE = ("\n**Cause.** Read twice, from this Mac and the VPS (curl -v): api.binance.com answers 451 to the VPS's US "
         "address only; data-api.binance.vision answers 200 from both.\n")
FRAMING = "\n**Framing.** openinterests-reviews/75-flux-perps-hyperliquid/CADRAGE.md, lot 2 (the source it names).\n"
UNITS_PATCH = ("@@ -40,6 +40,7 @@ RENDERED = {\n     \"openinterests-spot-trades.timer\": \"\",\n"
               "+    \"openinterests-markets-ws.service\": \"Markets' candle collector\",\n"
               "     \"openinterests-strategies-scan.service\": \"the Builder's « Scan now »\",\n"
               "@@ -70,7 +71,6 @@ LEFT_OUT = {\n"
               "-    \"openinterests-markets-ws.service\": \"Markets' candle collector, a shadow on Testnet\",\n"
               "     \"openinterests-momentum-watch.timer\": \"the trader's watch\",\n")


def _f(name, status="modified", patch=""):
    return {"filename": name, "status": status, "patch": patch}


@pytest.mark.parametrize("lineage", [["fix/flux-spot-perps"],
                                     ["integration/terminal-et-flux", "Terminal: tighter rows",
                                      "Merge remote-tracking branch 'origin/fix/flux-spot-perps' into integr…"],
                                     ["integration/x", "Merge #1537 (fix/proposed-prices-cold, 85ba9a88) into the batch"]])
def test_a_fix_branch_needs_its_cause(lineage):
    changed = ["src/openinterests/market/binance.py"]
    assert P.needed(changed, lineage=lineage)[-1] == "Cause"
    assert P.missing(FULL, changed, lineage=lineage) == ["Cause"]
    assert P.missing(FULL + CAUSE, changed, lineage=lineage) == []


def test_an_unproven_cause_is_no_cause():
    for said in ("**Cause.** Unknown, not read yet: the logs were rotated.", "**Cause.** Non prouvée : relire demain."):
        assert P.missing(FULL + "\n" + said + "\n", ["scripts/x.py"], lineage=["fix/x"]) == ["Cause"]


def test_a_feature_branch_or_a_merge_of_main_needs_no_cause():
    lineage = ["feat/terminal", "Merge remote-tracking branch 'origin/main' into feat/terminal-lot-1-2",
               "Fix the ticket's stop"]
    assert "Cause" not in P.needed(["src/openinterests/app/ui.py"], lineage=lineage)


@pytest.mark.parametrize("files", [
    [_f("src/openinterests/market/hl_flows.py", "added")],
    [_f("src/openinterests/market/spot/okx.py", "added")],
    [_f("scripts/machine/flows_collect.py", "added")],
    [_f("deploy/openinterests-flows.service", "added"), _f("deploy/openinterests-flows.timer", "added")],
    [_f("deploy/mainnet/units.py", patch=UNITS_PATCH)],                     # a Testnet unit moved to Mainnet
])
def test_a_new_source_collector_or_service_needs_its_framing(files):
    changed = [f["filename"] for f in files]
    assert "Framing" in P.needed(changed, files=files)
    assert "Framing" in P.missing(FULL, changed, files=files)
    assert "Framing" not in P.missing(FULL + FRAMING, changed, files=files)


def test_a_framing_cites_its_cadrage():
    files = [_f("src/openinterests/market/hl_flows.py", "added")]
    said = FULL + "\n**Framing.** Vincent prefers Hyperliquid's own feed, said in chat today.\n"
    assert P.missing(said, ["src/openinterests/market/hl_flows.py"], files=files) == ["Framing"]
    for cited in ("~/.cache/openinterests/reviews-repo/75-flux-perps-hyperliquid/CADRAGE.md",
                  "openinterests-reviews/74-ecran-de-trading, ratified"):
        ok = FULL + f"\n**Framing.** {cited} — the data need and the source.\n"
        assert P.missing(ok, ["src/openinterests/market/hl_flows.py"], files=files) == [], cited


@pytest.mark.parametrize("files", [
    [_f("src/openinterests/market/binance.py")],                            # an existing source changed
    [_f("src/openinterests/market/flows.py", "renamed")],                   # a module moved
    [_f("scripts/machine/heartbeat.py")],
    [_f("deploy/openinterests-heartbeat.service")],
    [_f("tests/test_hl_flows.py", "added")],
    [_f("deploy/mainnet/units.py", patch="@@ -45,7 +45,7 @@ RENDERED = {\n"
        "-    \"openinterests-paper.service\": \"the minute's render\",\n"
        "+    \"openinterests-paper.service\": \"the minute's render of the pages\",\n")],   # a description edited
    [_f("deploy/mainnet/units.py", patch="@@ -60,6 +60,8 @@ def render(unit):\n+    text = text.replace(a, b)\n")],
])
def test_a_change_that_adds_no_source_needs_no_framing(files):
    assert "Framing" not in P.needed([f["filename"] for f in files], files=files)


def test_a_unit_added_where_its_list_cannot_be_read_asks_its_framing():
    """A hunk whose list (RENDERED or LEFT_OUT) cannot be told: the line naming a unit counts as an addition."""
    patch = "@@ -1,3 +1,4 @@\n+    \"openinterests-flows.service\": \"the flows\",\n"
    assert "Framing" in P.needed(["deploy/mainnet/units.py"], files=[_f("deploy/mainnet/units.py", patch=patch)])


def test_the_merge_script_s_lineage_and_files_are_read(tmp_path, capsys):
    (tmp_path / "body").write_text(FULL)
    (tmp_path / "changed").write_text("src/openinterests/market/hl_flows.py\n")
    (tmp_path / "lineage").write_text("fix/flows\nAdd the flows source\n")
    (tmp_path / "files").write_text(json.dumps(_f("src/openinterests/market/hl_flows.py", "added")) + "\n")
    argv = [str(tmp_path / "body"), str(tmp_path / "changed"), "--lineage", str(tmp_path / "lineage"),
            "--files-json", str(tmp_path / "files")]
    assert P.main(argv) == 1
    said = capsys.readouterr().out
    assert "**Cause.**" in said and "**Framing.**" in said
    (tmp_path / "body").write_text(FULL + CAUSE + FRAMING)
    assert P.main(argv) == 0


def test_an_unreadable_files_json_refuses(tmp_path):
    """An absence is proven, never inferred from a failure: a line that is not JSON stops the judgement."""
    (tmp_path / "body").write_text(FULL)
    (tmp_path / "changed").write_text("docs/a.md\n")
    (tmp_path / "files").write_text("docs/a.md\n")
    with pytest.raises(ValueError):
        P.main([str(tmp_path / "body"), str(tmp_path / "changed"), "--files-json", str(tmp_path / "files")])


def test_an_unproven_cause_is_the_claim_never_an_error_s_own_words():
    """Adversarial review of b04bda80: « Unknown asset » is Hyperliquid's error, read — a cause."""
    said = FULL + "\n**Cause.** Unknown asset error returned by HL for the HIP-3 coin, read twice in the transcript.\n"
    assert P.missing(said, ["scripts/x.py"], lineage=["fix/x"]) == []


def test_a_cause_names_what_was_read():
    said = FULL + "\n**Cause.** api.binance.com answers 451 from the VPS, geo-blocked.\n"
    assert P.missing(said, ["scripts/x.py"], lineage=["fix/x"]) == ["Cause"]


@pytest.mark.parametrize("branch, fix", [("hotfix/x", True), ("bugfix/y", True), ("claude/fix-z", True),
                                         ("feat/prefix-x", False), ("chore/fixtures", False)])
def test_every_fix_branch_s_name_is_read(branch, fix):
    assert ("Cause" in P.needed(["scripts/x.py"], lineage=[branch])) is fix


def test_a_fix_of_documents_only_needs_no_cause():
    assert "Cause" not in P.needed(["docs/PILOTAGE.md", "README.md"], lineage=["fix/typo"])


@pytest.mark.parametrize("name", ["src/openinterests/market/_types.py", "src/openinterests/market/spot/__init__.py"])
def test_a_private_module_or_a_package_adds_no_source(name):
    assert "Framing" not in P.needed([name], files=[_f(name, "added")])


@pytest.mark.parametrize("line", ['+    out[f"{FLOWS}.service"], out[f"{FLOWS}.timer"] = FLOWS_SERVICE, FLOWS_TIMER',
                                  '+    out[FLOWS] = FLOWS_SERVICE'])
def test_a_mainnet_unit_rendered_beside_its_lists_needs_its_framing(line):
    """Adversarial review of b04bda80: the SSH keys' check is rendered by name, outside RENDERED."""
    patch = "@@ -240,6 +240,7 @@ def units(deploy):\n" + line + "\n"
    assert "Framing" in P.needed([P.UNITS], files=[_f(P.UNITS, patch=patch)])


def test_a_merge_into_a_fix_named_branch_is_not_a_fix():
    """Adversarial review of aeb9b510: the branch a merge brings in, never the one it lands into."""
    assert "Cause" not in P.needed(["scripts/x.py"], lineage=[
        "feat/terminal-fix-stop", "Merge remote-tracking branch 'origin/main' into feat/terminal-fix-stop"])
    assert "Cause" in P.needed(["scripts/x.py"], lineage=[
        "integration/x", "Merge pull request #1556 from vsalamand/fix/defauts-2026-11-27"])


@pytest.mark.parametrize("said, ok", [
    ("Verified twice on the VPS, ten minutes apart: the quota is spent at :00.", True),
    ("The Journal shows the trade twice.", False),
    ("Unknown for now, the logs were read and show nothing.", False),
])
def test_what_a_cause_must_say(said, ok):
    assert (P.missing(FULL + f"\n**Cause.** {said}\n", ["scripts/x.py"], lineage=["fix/x"]) == []) is ok


@pytest.mark.parametrize("words", ["Product review done, looks good.", "relecteur Opus, two passes",
                                   "revue-produit-ux done", "none visible"])
def test_a_screen_change_names_the_product_ux_review_and_its_score(words):
    """Vincent, 2026-12-01: « une regle ne suffit pas puisque tu ne les suis pas. Il faut que ce soit trigger
    automatiquement ». A page's fixture changed: only the skill and its score say it; « none visible » is refused."""
    body = FULL + f"\n**UX review.** {words}\n"
    assert "UX review" in P.missing(body, ["tests/fixtures/manual/web/asset-empty.html"])
    assert "UX review" not in P.missing(FULL + UX, ["tests/fixtures/manual/web/asset-empty.html"])


def test_a_backend_change_of_the_app_may_say_none_visible():
    body = FULL + "\n**UX review.** None visible: a route's cache header only, no page changes.\n"
    assert P.missing(body, ["src/openinterests/app/web.py"]) == []
