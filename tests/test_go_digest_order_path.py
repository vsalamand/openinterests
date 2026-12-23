"""THE GO'S DIGEST COVERS THE ORDER PATH, NOT THE SCREENS (Vincent, 2026-10-15, « l'exploitation minimale »):
the Testnet campaign's digest covered every unit of deploy/, every script they run and their whole import
closure — 221 files — so that any page fix closed the campaign. It now covers what decides or sends an order:
the units that send (the trader, and any unit given the Testnet key), decide (the approval service) or write the
figures an order carries (the follow, the recommendations' notifier, the strategies' engine — Momentum's detection
and notifier retired, timeframe mandate §5, lot 6), the units writing data
the order path reads (the open-interest capture first), the scripts they run, and the import closure of those
scripts and of the order path — never entering a module that only renders a page. These tests pin the cut: a
screen changed leaves the digest; an order-path file changed, a unit that sends, or a collector writing what the
order path reads, changes it; and no renderer is ever imported where an order is decided."""
from __future__ import annotations

import ast
import shutil

import pytest

from openinterests.execution import campaign
from tests.ux_surfaces import inventory


def _repo_copy(tmp_path):
    repo = tmp_path / "repo"
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(campaign._REPO / "src" / "openinterests", repo / "src" / "openinterests", ignore=ignore)
    shutil.copytree(campaign._REPO / "scripts", repo / "scripts", ignore=ignore)
    shutil.copytree(campaign._REPO / "deploy", repo / "deploy", ignore=ignore)
    return repo


def _digest(repo):
    campaign._CLOSURES.clear()
    return campaign.closure_digest(repo / "src" / "openinterests", repo)


def _touch(path, line="# a screen's fix\n"):
    path.write_text(path.read_text(encoding="utf-8") + line, encoding="utf-8")


# -- (a) a screen changed leaves the digest ------------------------------------------------------------------

@pytest.mark.parametrize("path", [
    "src/openinterests/app/strategy_pages.py",
    "src/openinterests/app/web.py",
    "src/openinterests/app/pages.py",
    "src/openinterests/app/market_page.py",
    "src/openinterests/app/dashboard.py",
    "src/openinterests/app/builder_page.py",
    "src/openinterests/app/edit_page.py",
    "src/openinterests/app/preview_page.py",
    "scripts/machine/admin.py",
    "scripts/machine/dashboard_server.py",
], ids=lambda p: p.rsplit("/", 1)[-1])
def test_a_ui_only_change_leaves_the_digest_unchanged(tmp_path, path):
    repo = _repo_copy(tmp_path)
    before = _digest(repo)
    _touch(repo / path)
    assert _digest(repo) == before


# -- (b) an order-path file changed changes it ---------------------------------------------------------------

@pytest.mark.parametrize("path", [
    "src/openinterests/execution/trader.py",
    "src/openinterests/execution/testnet.py",
    "src/openinterests/execution/execution.py",
    "src/openinterests/app/web_decide.py",
    "src/openinterests/ideas/strategies/template.py",
    "src/openinterests/ideas/targets.py",
    #: the recommendations' notifier's module, which seals the proposal a Confirm authorizes (in place of the
    #: detection's, off the order path since its units were retired — timeframe mandate §5, lot 6)
    "src/openinterests/notify/recommendations.py",
    "src/openinterests/account/risk.py",
    "scripts/machine/momentum_trader.py",
    "scripts/machine/approval.py",
], ids=lambda p: p.rsplit("/", 1)[-1])
def test_an_order_path_change_changes_the_digest(tmp_path, path):
    repo = _repo_copy(tmp_path)
    before = _digest(repo)
    _touch(repo / path, "# a change on the order path\n")
    assert _digest(repo) != before


# -- (c) the units: those that send or decide are pinned, the others are not ---------------------------------

@pytest.mark.parametrize("unit", ["openinterests-dashboard.service", "openinterests-spot-trades.service",
                                  "openinterests-admin.service", "openinterests-momentum-watch.service",
                                  #: the recommendations' notifier is an order unit since lot 6 (timeframe mandate
                                  #: §5): the heartbeat takes its place among the units the digest leaves
                                  "openinterests-heartbeat.service"])
def test_a_non_order_unit_changed_leaves_the_digest_unchanged(tmp_path, unit):
    repo = _repo_copy(tmp_path)
    before = _digest(repo)
    u = repo / "deploy" / unit
    u.write_text(u.read_text().replace("[Unit]\n", "[Unit]\nOnFailure=openinterests-alert@%n.service\n", 1))
    assert _digest(repo) == before


def test_a_new_unit_without_the_key_leaves_the_digest_unchanged(tmp_path):
    """A backup, an alert, a heartbeat: a unit that neither holds the key nor is one of the order units."""
    repo = _repo_copy(tmp_path)
    before = _digest(repo)
    (repo / "scripts" / "machine" / "backup_state.py").write_text("print('backup')\n")
    (repo / "deploy" / "openinterests-backup.service").write_text(
        "[Service]\nType=oneshot\n"
        "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/backup_state.py\n")
    (repo / "deploy" / "openinterests-alert@.service").write_text(
        "[Service]\nType=oneshot\nEnvironmentFile=/etc/openinterests/approval.env\n"
        "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/momentum_unit_alert.py %i\n")
    assert _digest(repo) == before


#: THE ORDER UNITS: the trader sends; the approval service decides (Approve, Confirm, the web desk); the follow
#: writes the plan states that gate a proposal and an exit; the recommendations' notifier seals the proposal a
#: Confirm authorizes; the engine writes the recommendations' prices (Momentum's detection and notifier retired,
#: timeframe mandate §5, lot 6)
ORDER_UNITS = ("openinterests-momentum-trader.service", "openinterests-approval.service",
               "openinterests-momentum-follow.service", "openinterests-recommendations-notify.service",
               "openinterests-strategies-engine.service")


@pytest.mark.parametrize("unit", ORDER_UNITS)
def test_an_order_unit_changed_changes_the_digest(tmp_path, unit):
    repo = _repo_copy(tmp_path)
    before = _digest(repo)
    u = repo / "deploy" / unit
    u.write_text(u.read_text().replace("[Unit]\n", "[Unit]\nOnFailure=openinterests-alert@%n.service\n", 1))
    after = _digest(repo)
    assert after != before and after[f"deploy/{unit}"] != before[f"deploy/{unit}"]


def test_a_new_unit_given_the_key_is_pinned_with_its_script(tmp_path):
    """A unit given the Testnet key can send an order: it is pinned whatever its name, and its script too."""
    repo = _repo_copy(tmp_path)
    before = _digest(repo)
    (repo / "scripts" / "machine" / "new_sender.py").write_text("print('x')\n")
    (repo / "deploy" / "openinterests-new.service").write_text(
        "[Service]\nEnvironmentFile=/run/openinterests-momentum/testnet.env\n"
        "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/new_sender.py\n")
    after = _digest(repo)
    assert "deploy/openinterests-new.service" in after and "scripts/machine/new_sender.py" in after
    assert after != before


def test_a_second_unit_running_an_order_script_is_pinned(tmp_path):
    """The Scan-now unit runs the engine's script: any unit running an order unit's script is an order unit."""
    repo = _repo_copy(tmp_path)
    assert "deploy/openinterests-strategies-scan.service" in _digest(repo)
    (repo / "deploy" / "openinterests-engine-again.service").write_text(
        "[Service]\nExecStart=/root/openinterests/.venv/bin/python "
        "/root/openinterests/scripts/machine/strategies_engine.py --again\n")
    assert "deploy/openinterests-engine-again.service" in _digest(repo)


def test_an_order_unit_pointed_at_another_script_pins_that_script(tmp_path):
    repo = _repo_copy(tmp_path)
    before = _digest(repo)
    (repo / "scripts" / "machine" / "other_engine.py").write_text("print('another engine')\n")
    u = repo / "deploy" / "openinterests-strategies-engine.service"
    u.write_text(u.read_text().replace("scripts/machine/strategies_engine.py", "scripts/machine/other_engine.py"))
    after = _digest(repo)
    assert after != before and "scripts/machine/other_engine.py" in after


#: THE UNITS WRITING DATA THE ORDER PATH READS, as the rule derives them from the source on 2026-10-15 — a change of
#: this list is a change of what a campaign protects, and this test says it; the opening scans' unit, which wrote
#: scans/scan-*.json, is retired (timeframe mandate §5, lot 6)
DATA_WRITERS = {
    "openinterests-momentum-capture.service": "asset-ctx- — the open interest the 4h detection filters on",
    "openinterests-momentum-charts.service": "charts/ — the card's picture the notifier sends with the proposal",
    "openinterests-paper.service": "positioning.json — read through the trade's top (strategies/trade_top.py)",
    "openinterests-strategy-editor.service": "watchlist/ — the strategies' store the engine reads",
    #: manual trade process, lot 3: Markets' and the asset page's Context values, which the approval service renders
    "openinterests-markets-facts.service": "markets-facts.json — the hourly facts pass the approval service shows",
    #: the Break / Bounce pass (#1603) keeps the same candle series as Markets' pass, under its own writer role
    "openinterests-hypotheses.service": "markets-facts/candles/ and the Daily cache — the kept series the asset page reads",
    #: spotting (epic-spotting-notifications, S1) keeps the same series under its own writer role, and the closed
    #: hour's row the asset page shows (spotting/facts.json, AD-15)
    "openinterests-spotting.service": "markets-facts/candles/, the Daily cache and spotting/facts.json — the asset page's",
    #: its day counters (S3, « Quiet at the limits »): the accounts' counters and spotting/followed.json, which Risk and
    #: the asset page's view read for the limits' cards and the quiet or held banner
    "openinterests-spotting-counters.service": "spotting/ counters and followed.json — Risk's and the banner's",
    #: the scan behind the Home's « Trending » (framing 109-spotting) keeps the same series under its own writer role
    "openinterests-spotting-scan.service": "markets-facts/candles/, the Daily cache and spotting/trending.json — the Home's",
    #: the open interest by price and the liquidation levels (framing 106, lot 7): Market data's Positioning and the
    #: chart's two indicators; no order is decided from them
    "openinterests-oi-levels-pull.service": "oi-levels/ — the asset page's Positioning and its chart",
    #: the pre-order review's night (AD-81): each account's history record and review outcomes, and the person's
    #: catalogue version (coach/<person>/catalogue/current.json), which the review's route reads at a ticket
    "openinterests-night.service": "history-insights.json, preorder/ outcomes and coach/ — the review's catalogue",
}


def test_the_production_digest_pins_the_order_units_and_the_writers_of_their_data():
    units = sorted(k for k in campaign.modules_digest() if k.startswith("deploy/"))
    assert units == sorted(f"deploy/{u}" for u in (*ORDER_UNITS, "openinterests-strategies-scan.service",
                                                     *DATA_WRITERS))
    assert set(campaign.ORDER_UNITS) == set(ORDER_UNITS)


# -- (d) data, not only imports: a collector writing what the order path reads is pinned (Vincent, 2026-10-15) --

def test_the_open_interest_capture_is_pinned_with_its_script():
    """The 4h detection filters on the open interest captured 72 h and 24 h before (`capture.open_interest_at`):
    the capture decides as much as the code that reads it."""
    d = campaign.modules_digest()
    assert "deploy/openinterests-momentum-capture.service" in d and "scripts/machine/momentum_capture.py" in d


def _collector(repo, body, name="new_collector"):
    (repo / "scripts" / "machine" / f"{name}.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        "from openinterests.market import capture as cap\n\n\n"
        f"def main():\n{body}\n")
    (repo / "deploy" / f"openinterests-{name}.service").write_text(
        "[Service]\nType=oneshot\nEnvironment=OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout\n"
        f"ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/{name}.py\n")


@pytest.mark.parametrize("body", [
    "    cap.append(sys.argv[1], {'t_ms': 0, 'ctx': {}})",                      # through the store's writer
    "    (Path(sys.argv[1]) / 'scans' / 'scan-x.json').write_text('{}')",       # a raw path the notifier reads
], ids=["through-the-store", "raw-path"])
def test_a_new_collector_writing_what_the_order_path_reads_is_pinned(tmp_path, body):
    repo = _repo_copy(tmp_path)
    before = _digest(repo)
    _collector(repo, body)
    after = _digest(repo)
    assert "deploy/openinterests-new_collector.service" in after and "scripts/machine/new_collector.py" in after
    assert after != before


def test_a_new_collector_writing_its_own_file_is_not_pinned(tmp_path):
    repo = _repo_copy(tmp_path)
    before = _digest(repo)
    _collector(repo, "    (Path(sys.argv[1]) / 'my-own-collection.jsonl').write_text('{}')")
    assert _digest(repo) == before


# -- the cut: renderers, by the surfaces' registry, never imported where an order is decided ------------------

def _page_modules() -> set:
    return {k.split("::")[0].removeprefix("src/openinterests/") for k in inventory()["pages"]}


def _module_level_imports(path) -> list:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]


def test_the_renderers_are_the_registry_s_page_modules_that_no_order_module_loads():
    """RENDERERS is not a hand's choice: it is every module that builds a registered page (tests/ux_surfaces.py),
    minus any that an order-path module imports at module level (`ui.py`, whose formatting `trade_top.py` uses,
    stays pinned)."""
    base = campaign._PACKAGE
    closure = campaign.order_path_closure(scripts=[campaign._REPO / s for s in campaign.unit_scripts()])
    loaded = {str(t.relative_to(base)) for m in closure for node in _module_level_imports(base / m)
              for t in campaign._imported(base / m, node, base)}
    assert set(campaign.RENDERERS) == _page_modules() - loaded


SENDERS = ("execution/trader.py", "execution/testnet.py",
           "execution/campaign.py", "execution/plan_intention.py",
           "account/risk.py", "execution/margin.py",
           "orders/quotes.py", "execution/execution.py",
           "execution/hl_transport.py", "execution/wiring.py", "execution/prelive.py",
           "execution/l4/approved_order.py")


@pytest.mark.parametrize("sender", SENDERS)
def test_no_module_that_sizes_or_sends_an_order_imports_a_renderer_at_any_level(sender):
    base = campaign._PACKAGE
    tree = ast.parse((base / sender).read_text(encoding="utf-8"))
    reached = {str(t.relative_to(base)) for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
               for t in campaign._imported(base / sender, node, base)}
    assert not reached & set(campaign.RENDERERS), sender


def test_no_order_path_module_imports_a_renderer_at_module_level():
    """A renderer reached at module level would run with every order: it would have to be pinned. Only a
    function that shows something (a page's address, a quote's rows, the /scan reply) imports one."""
    base = campaign._PACKAGE
    closure = campaign.order_path_closure(scripts=[campaign._REPO / s for s in campaign.unit_scripts()])
    bad = [(m, str(t.relative_to(base))) for m in closure for node in _module_level_imports(base / m)
           for t in campaign._imported(base / m, node, base) if str(t.relative_to(base)) in campaign.RENDERERS]
    assert bad == []
    assert not set(closure) & set(campaign.RENDERERS)

