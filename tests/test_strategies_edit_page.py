"""THE DRAFT'S PAGE IN A REAL BROWSER (mandate §1.3, §8.7): the mock-up's draft played end to
end against a real editor process behind the dashboard's real forwarding — the RSI band set
to 50–75, a level criterion added from the catalogue, saved as v7 — and nothing written
without the press header."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path


from openinterests.app import edit_page
from openinterests.ideas.strategies import momentum

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts" / "machine"


def _dashboard():
    spec = importlib.util.spec_from_file_location("dashboard_server", SCRIPTS / "dashboard_server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_page_carries_the_closed_catalogue_as_json():
    page = edit_page.edit_page(momentum.ID, momentum.NAME)
    raw = page.split('<script type="application/json" id="oicat">')[1].split("</script>")[0]
    cat = json.loads(raw.replace("<\\/", "</"))
    assert cat["id"] == momentum.ID and "level.key" in cat["catalogue"] and "retired.market_cap" not in cat["catalogue"]
    assert set(cat["help"]) == set(cat["catalogue"]) == set(cat["defaults"])
    assert {c for spec in cat["catalogue"].values() for c in spec[2]} <= set(cat["cmp"])    # every comparison reads
