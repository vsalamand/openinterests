"""THE PREVIEW'S PAGE IN A REAL BROWSER (mandate §1.4, §8.7): the three verdicts of mock-up
screens 7–9 on one page — AVAX selected with its plan, SUI not selected with its failing
criterion, DOGE undecidable on its open interest — at 2026-10-07 12:00 UTC, a draft against
its base and a version alone, behind the dashboard's real forwarding."""
from __future__ import annotations





def test_a_plan_row_s_label_never_shrinks_under_its_figure():
    from openinterests.app import preview_page
    assert ".prow b{font-weight:500;min-width:84px;flex:none}" in preview_page.CSS
