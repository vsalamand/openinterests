"""« WATCHING · CHANGED » IN A CLOSE'S LIST — LOT 5 (swing trader experience mandate §2, §7.8): the list of a close
says, in its own group, the configurations armed, invalidated or expired at that close — emitted once with the list,
nothing when nothing changed; replaced, consumed or superseded are not said; the full state lives on Markets."""
from __future__ import annotations

import json

from tests.test_recommendations_telegram import ETH, SOL, Scene

CLOSE = "2026-10-10T12:00:00.000Z"


def cycle(root, *events):
    p = root / "recommendations" / "arming.jsonl"
    p.write_text("".join(json.dumps({"close": close, "strategy": "ttttt", "version": 3, "coin": coin,
                                     "configuration": "c", "event": what}) + "\n" for close, coin, what in events))


def test_the_close_s_changes_are_said_once_in_their_own_group(tmp_path):
    s = Scene(tmp_path, SOL, ETH, scan=False)
    cycle(s.root, (CLOSE, "AAVE", "armed"), (CLOSE, "SUI", "invalidated"), (CLOSE, "DOGE", "expired"),
          (CLOSE, "INJ", "replaced"), (CLOSE, "TIA", "consumed"), ("2026-10-10T08:00:00.000Z", "WLD", "armed"))
    s.run()
    [msg] = s.double.envoyes.values()
    group = msg["text"].split("\n\n")[-2]
    assert group.splitlines() == ["<b>Watching · changed</b>", "AAVE · ttttt · armed", "SUI · ttttt · invalidated",
                                  "DOGE · ttttt · expired"]
    assert s.run()["lists"] == [] and len(s.double.envoyes) == 1


def test_nothing_changed_says_nothing(tmp_path):
    s = Scene(tmp_path, SOL, ETH, scan=False)
    cycle(s.root, ("2026-10-10T08:00:00.000Z", "WLD", "armed"), (CLOSE, "INJ", "replaced"))
    s.run()
    [msg] = s.double.envoyes.values()
    assert "Watching" not in msg["text"]
