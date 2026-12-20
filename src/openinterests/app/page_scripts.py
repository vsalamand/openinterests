"""THE PAGES' INLINE SCRIPTS, LISTED FROM THE CODE (framing 91, lot 6) — what `app.policy` and the dashboard read from
`scripts/machine/page_scripts.json`, written by

    PYTHONPATH=src python3 -m openinterests.app.page_scripts --write

after any change of an inline script (tests/test_pages_policy.py compares the file with this module). Never imported by a
service: it imports every page module, which no service's reach must gain through the policy."""
from __future__ import annotations

import hashlib
import json
import sys

from openinterests.app import policy

#: THE CHART'S CALL WITH ITS DATA (`chart.web_script`)
_CHART = ('oiTimeframes(document.getElementById("oichart"),document.getElementById("oitf"),', ");")


def bodies() -> list:
    """Every inline script the code writes whole, as a page carries it."""
    from openinterests.app import asset_page, columns, dashboard, home_page, idea_list, markets_filters
    from openinterests.app import notifications_page, portfolio_page, profile_page, trades, ui, web
    from openinterests.execution import network
    out = [asset_page.SCRIPT, markets_filters.SCRIPT, columns.SCRIPT, columns.PANE_SCRIPT, idea_list.SCRIPT,
           policy.HANDLER, ui.VISITOR_BODY, home_page.JS, dashboard.JS, web.ENTRY_JS]
    from openinterests.app import limits_view
    for wrapped in (ui.SEARCH_JS, home_page.HOLD, notifications_page.JS, portfolio_page.JOURNAL_FILTER_JS,
                    profile_page.SET_JS, profile_page.STYLE_JS, trades.CHIPS_JS, trades.VIEWS_JS, limits_view.JS):
        out += policy._SCRIPT.findall(wrapped)
    #: THE DECISION PANEL'S SCRIPT, EVERY CASE OF IT (`web.panel_js`): each network's words, each page's panel
    for net in ("testnet", "mainnet"):
        for prepared in (False, True):
            for watch_only in (False, True):
                for chooser in (False, True):
                    out.append(web.panel_js(network.where(net), prepared=prepared, watch_only=watch_only,
                                            chooser=chooser))
    return out


def shapes() -> tuple:
    """THE SCRIPTS THAT CARRY THE RENDER'S DATA: `(head, tail, data)`, our exact words before and after, the data between
    them a JSON document (`policy.JSON`) — the seed of the asset's page (`ui.seed_script`), the chart's call
    (`chart.web_script`, its library a file or inlined) — or our own site's path (`policy.PATH`), a former address's
    redirect (`ui.redirect`): never another site's (adversarial review of c57d13c4, finding 1)."""
    from openinterests.app import ui
    from openinterests.market import chart
    inlined = (chart.VENDOR.read_text(encoding="utf-8") + chart.DRAW_JS + chart.CVD_JS + chart.SWITCH_JS
               + chart._ind_js() + _CHART[0])
    return (("window.oiNow=", ";" + ui.SEED_GUARD, policy.JSON), (*_CHART, policy.JSON),
            (inlined, _CHART[1], policy.JSON), ("location.replace(", " + location.hash)", policy.PATH))


def served() -> dict:
    """The list: the hashes; each shape by its head's SHA-256 and length in bytes (a head is up to the chart library
    itself), its tail and its data's kind; the reads and the images."""
    return {"connect": policy.CONNECT, "img": policy.IMG, "hashes": sorted({policy._sha(b) for b in bodies()}),
            "shapes": [{"head_sha256": hashlib.sha256(head.encode()).hexdigest(), "head_length": len(head.encode()),
                        "tail": tail, "data": data} for head, tail, data in shapes()]}


def served_text() -> str:
    return json.dumps(served(), indent=1, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python3 -m openinterests.app.page_scripts --write")
    policy.SERVED.write_text(served_text(), encoding="utf-8")
    print(f"wrote {policy.SERVED}")
