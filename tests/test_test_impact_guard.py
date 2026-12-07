"""No browser test for a rare case without impact is added (Vincent, 2026-12-07; `scripts/test_impact_guard.py`)."""
import json
from pathlib import Path

from scripts.test_impact_guard import judge

ROOT = Path(__file__).resolve().parents[1]
NEW = "def test_the_legend_wraps_on_three_lines(browser):\n    pass\n"


def edit(path, old, new):
    return {"tool_name": "Edit", "tool_input": {"file_path": str(path), "old_string": old, "new_string": new}}


def test_a_test_added_to_a_layout_browser_file_is_refused(tmp_path):
    f = tmp_path / "tests" / "test_asset_chart_ergonomics.py"
    f.parent.mkdir()
    f.write_text("def test_a(browser):\n    pass\n")
    assert judge(edit(f, "    pass\n", "    pass\n\n\n" + NEW))
    #: the usual shape: a render-marked test calling the file's own helper that launches the browser
    usual = "@pytest.mark.render\ndef test_the_names_fit(width):\n    p = _open(width)\n    assert p.evaluate('1')\n"
    assert judge(edit(f, "    pass\n", "    pass\n\n\n" + usual))
    new = tmp_path / "tests" / "test_legend_lines.py"
    assert judge({"tool_name": "Write", "tool_input": {"file_path": str(new), "content": NEW}})


def test_capital_journeys_tooling_unit_tests_and_changes_always_go(tmp_path):
    (tmp_path / "tests").mkdir()
    for name in ("test_orders_gestures_journey.py", "test_account_stop.py", "test_merge_when_green.py"):
        f = tmp_path / "tests" / name
        f.write_text("def test_a(browser):\n    pass\n")
        assert judge(edit(f, "    pass\n", "    pass\n\n\n" + NEW)) is None
    for name in ("test_trade_page_after_the_fill.py", "test_size_editable.py", "test_exit_settle.py"):
        f = tmp_path / "tests" / name
        f.write_text("def test_a(browser):\n    pass\n")
        assert judge(edit(f, "    pass\n", "    pass\n\n\n" + NEW)) is None
    #: a unit test beside browser tests, its docstring saying « browser »: it goes
    unit = tmp_path / "tests" / "test_markets_filters.py"
    unit.write_text('"""The browser-nightly lane."""\ndef test_a(browser):\n    assert 1\n')
    assert judge(edit(unit, "    assert 1\n", '    assert 1\n\n\ndef test_b():\n    """browser-nightly"""\n    assert 2\n')) is None
    layout = tmp_path / "tests" / "test_asset_chart_ergonomics.py"
    layout.write_text("def test_a(browser):\n    pass\n" + NEW)
    assert judge(edit(layout, NEW, "")) is None                                   # removing a test
    assert judge(edit(layout, "    pass\n", "    assert True\n")) is None         # changing one


def test_the_hook_is_registered_on_edit_and_write():
    hooks = json.loads((ROOT / ".claude/settings.json").read_text())["hooks"]["PreToolUse"]
    for tool in ("Edit", "MultiEdit", "Write"):
        assert any(tool in h["matcher"].split("|") and any("test_impact_guard.py" in c["command"] for c in h["hooks"])
                   for h in hooks), tool
