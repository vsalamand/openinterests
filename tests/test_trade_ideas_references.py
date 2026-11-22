"""TRADE IDEAS' VALIDATED SURFACES, PINNED (Trade Ideas mandate rev. 7 and its amendment of 2026-11-12; checkpoint UX-I2
validated by Vincent: « Écrans validés, avec le raccord du Stop en pourcentage décrit sur eff86e6c. »): the Playbook's
list, a simple strategy's fiche, its Builder and a new strategy's (`playbook.files`, `pages.render`), and the recap of
new ideas the notifier sends (`ideas.notify`, `scripts/machine/recommendations_notify.py`) — each by its sha256 in
`tests/fixtures/ideas/web/VALIDATED.json`. A visible change changes a hash and waits for Vincent's validation."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from openinterests.ideas import trade_ideas as ideas
from openinterests.app import strategy_pages as pages
from tests.test_ideas_judge import C, _born
from tests.test_ideas_judge import NOW as NOW_ISO
from tests.test_parcours_common import pinned, pinned_part
from tests.test_strategies_ideas_references import part

HERE = Path(__file__).parent / "fixtures" / "ideas" / "web"


def states(tmp_path) -> dict:
    ideas.install(tmp_path, now_iso=NOW_ISO)
    files = pages.render(tmp_path)
    #: THE PLAYBOOK'S LIST IS LIBRARY'S « FOLLOWED » (Strategies › Ideas mandate §4): Library pinned in its place
    out = {"library-list": files["watchlist/library/index.html"],
           "playbook-fiche": files["watchlist/short-build-up-breakdown/index.html"],
           "playbook-builder": files["watchlist/short-build-up-breakdown/simple/index.html"],
           "playbook-new": files["watchlist/new/index.html"]}
    book = _born()
    second = dict(next(iter(book["ideas"].values())), id="short-x", coin="BTC", strategy="short-build-up-breakdown",
                  name="Short build-up · Breakdown", direction="short", close_ms=C)
    book["ideas"]["short-x"] = second
    ideas.save(tmp_path, book, now_ms=C)
    sent = []
    ideas.notify(tmp_path, now_ms=C + 600_000, send=sent.append, url="https://app.example")
    out["recap-message"] = "\n\n".join(sent)
    return out


def test_each_surface_reads_as_its_validated_reference(tmp_path):
    for name, text in states(tmp_path).items():
        pinned(f"{name}.html", text, "../ideas/web")
    #: LIBRARY EVERYBODY'S (plan A3, lot 2): its account part beside it
    pinned_part("library-list.part.json", part(tmp_path), "../ideas/web")


def test_no_surface_changes_without_vincent_s_validation():
    manifest = json.loads((HERE / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob("*.html"))}
    assert manifest.get("validated") and got == manifest["states"], "a Trade Ideas surface changed without Vincent's validation"
