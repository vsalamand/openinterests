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
