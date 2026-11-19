"""Momentum's units. Its own detection, notifier and opening scans are RETIRED (timeframe mandate §5, lot 6):
every strategy, Momentum's v6 included, is judged by the engine and proposed by the recommendations' notifier.

THE PROOF OF CHECKPOINT C (mandate §5, « Critère de fin »): the retired units are no longer installed — deploy/ has
none of their eight files, no installer installs or enables them, the engine's installer removes them first —, and
neither `watchlist/` nor the engine's script imports `detect`."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"

#: THE EIGHT RETIRED UNITS (timeframe mandate §5, lot 6): the detection, Momentum's notifier, the opening scans
RETIRED_TIMERS = ("openinterests-momentum-detect.timer", "openinterests-momentum-notify.timer",
                  "openinterests-momentum-scan-asia.timer", "openinterests-momentum-scan-london.timer",
                  "openinterests-momentum-scan-us.timer")
RETIRED = RETIRED_TIMERS + ("openinterests-momentum-detect.service", "openinterests-momentum-notify.service",
                            "openinterests-momentum-scan@.service")
RETIRED_SCRIPTS = ("momentum_detect.py", "momentum_notify.py", "momentum_scan.py")


def _code(text):
    """A shell script's or a unit's lines, without its comments."""
    return [x for x in text.splitlines() if x.strip() and not x.lstrip().startswith("#")]


def test_the_retired_units_and_scripts_are_gone():
    assert not [u for u in RETIRED if (DEPLOY / u).exists()]
    assert not [s for s in RETIRED_SCRIPTS if (ROOT / "scripts" / "machine" / s).exists()]


def test_no_installer_installs_or_enables_a_retired_unit():
    """Only `install-strategies-engine.sh` names them — to remove them; no unit starts or names a retired one."""
    for path in sorted(DEPLOY.glob("install-*.sh")):
        body = "\n".join(_code(path.read_text()))
        if path.name == "install-strategies-engine.sh":
            body = re.sub(r'RETIRED_(TIMERS|UNITS)="[^"]*"', "", body)
        for name in RETIRED + ("momentum-detect", "momentum-notify", "momentum-scan") + RETIRED_SCRIPTS:
            assert name not in body, (path.name, name)
    for path in sorted(DEPLOY.iterdir()):
        if path.suffix in (".service", ".timer", ".path"):
            body = "\n".join(_code(path.read_text()))
            for name in ("momentum-detect", "momentum-notify", "momentum-scan") + RETIRED_SCRIPTS:
                assert name not in body, (path.name, name)


def test_the_engine_s_installer_removes_the_retired_units_first_then_enables_the_one_notifier():
    lines = _code((DEPLOY / "install-strategies-engine.sh").read_text())
    text = "\n".join(lines)
    timers = re.search(r'RETIRED_TIMERS="([^"]*)"', text).group(1).replace("\\\n", " ").split()
    units = re.search(r'RETIRED_UNITS="([^"]*)"', text).group(1).replace("\\\n", " ").split()
    assert sorted(timers) == sorted(RETIRED_TIMERS)
    assert "$RETIRED_TIMERS" in units and sorted(u for u in units if u != "$RETIRED_TIMERS") == sorted(
        set(RETIRED) - set(RETIRED_TIMERS))

    def at(fragment):
        [i] = [i for i, x in enumerate(lines) if fragment in x]
        return i
    disabled, removed = at('systemctl disable --now "$u"'), at('rm -f "/etc/systemd/system/$u"')
    assert at("for u in $RETIRED_TIMERS; do") < disabled < at("for u in $RETIRED_UNITS; do") < removed
    installed = at('install -m 644 "$OI_HOME/deploy/$u"')
    enabled = at("systemctl enable --now openinterests-recommendations-notify.timer")
    assert removed < installed < at("systemctl daemon-reload") < enabled
    for unit in ("openinterests-recommendations-notify.service", "openinterests-recommendations-notify.timer",
                 "openinterests-momentum-charts.service"):
        assert unit in text


def test_the_one_notifier_runs_every_minute_at_second_40_beside_its_alert():
    timer = _code((DEPLOY / "openinterests-recommendations-notify.timer").read_text())
    assert "OnCalendar=*:*:40" in timer and "WantedBy=timers.target" in timer
    unit = _code((DEPLOY / "openinterests-recommendations-notify.service").read_text())
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/recommendations_notify.py" \
        in unit
    for line in ("EnvironmentFile=/etc/openinterests/approval.env", "EnvironmentFile=/etc/openinterests/paper.env",
                 "TimeoutStartSec=50", "MemoryMax=150M", "OnFailure=openinterests-alert@%n.service"):
        assert line in unit
    assert "testnet.env" not in "\n".join(unit)


def test_the_engine_waits_for_no_detection():
    assert "OI_WAIT_DETECTION_S" not in (DEPLOY / "openinterests-strategies-engine.service").read_text()


def test_strategies_and_the_engine_s_script_import_no_detection():
    files = sorted((ROOT / "src" / "openinterests" / "research" / "strategies").rglob("*.py")) + [
        #: the strategies' modules the code organisation's step 2 moved to `market/` (docs/machine/ORG-STEP-2.md)
        *(ROOT / "src" / "openinterests" / "market" / f for f in ("daily_cache.py", "markets_facts.py",
                                                                 "markets_sources.py", "binance.py")),
        #: and its pages, moved to `app/` by step 3 (docs/machine/ORG-STEP-3.md)
        *(ROOT / "src" / "openinterests" / "app" / f for f in ("builder_page.py", "edit_page.py",
                                                              "notifications_page.py", "strategy_pages.py",
                                                              "playbook.py", "preview_page.py")),
        ROOT / "scripts" / "machine" / "strategies_engine.py"]
    assert len(files) > 10
    found = []
    for f in files:
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.ImportFrom):
                names = [a.name for a in node.names]
                if "detect" in (node.module or "").split(".") or "detect" in names:
                    found.append((f.name, node.module, names))
            elif isinstance(node, ast.Import):
                found += [(f.name, a.name) for a in node.names if "detect" in a.name.split(".")]
        found += [(f.name, "dynamic") for x in re.findall(r"""import_module\(\s*["']([^"']+)""", f.read_text())
                  if "detect" in x.split(".")]
    assert found == []


def test_captures_run_off_the_4h_closes():
    timer = (DEPLOY / "openinterests-momentum-capture.timer").read_text()
    assert "OnCalendar=*-*-* *:02/5:00 UTC" in timer


def test_no_risk_cap_is_ever_enforced_the_benchmarks_only_alert():
    assert "OI_MOMENTUM_RISK_CAPS" not in (DEPLOY / "openinterests-approval.service").read_text()
    #: installed with the Momentum units, then restarted by the same script
    assert "openinterests-approval.service; do" in (DEPLOY / "install-momentum.sh").read_text()


def test_the_v3_go_live_installer_does_not_touch_the_testnet_trader():
    """Vincent, 2026-10-02: preparing the trader is apart from activating the
    v3 recommendations — each installer does its own act."""
    script = (DEPLOY / "install-momentum.sh").read_text()
    assert "trader" not in script and "watch" not in script


def test_the_trader_preparation_changes_no_recommendation_and_starts_nothing():
    script = (DEPLOY / "install-momentum-trader.sh").read_text()
    body = "\n".join(l for l in script.splitlines() if not l.startswith("#"))
    for unit in ("openinterests-momentum-trader.service", "openinterests-momentum-watch.service",
                 "openinterests-momentum-watch.timer"):
        assert unit in body
    assert "systemctl enable --now openinterests-momentum-watch.timer" in body
    for verb in ("enable", "start", "restart"):
        assert f"{verb} openinterests-momentum-trader" not in body
        assert f"{verb} --now openinterests-momentum-trader" not in body
    for other in ("detect", "approval", "notify", "follow", "scan", "capture"):
        assert other not in body
    assert ('.venv-trader/bin/pip" install --quiet --no-deps -r '
            '"$OI_HOME/deploy/probe-requirements.txt"') in body


def test_the_testnet_trader_unit_declares_testnet_and_holds_no_key():
    unit = (DEPLOY / "openinterests-momentum-trader.service").read_text()
    assert "scripts/machine/momentum_trader.py" in unit
    assert "ExecStart=/root/openinterests/.venv-trader/bin/python" in unit
    #: the existing Testnet agent, in memory for the campaign, never a new file on disk
    assert "EnvironmentFile=/run/openinterests-momentum/testnet.env" in unit
    assert "EnvironmentFile=-" not in unit                 # absent: the unit does not start
    #: THE NETWORK IS THE UNIT'S, declared once, Testnet (Mainnet readiness plan, M1); still no address on disk
    assert unit.count("Environment=OI_NETWORK=testnet") == 1 and "OI_NETWORK=mainnet" not in unit and "0x" not in unit


def test_the_watch_holds_no_key_and_looks_every_minute():
    unit = (DEPLOY / "openinterests-momentum-watch.service").read_text()
    assert "momentum_trader_watch.py" in unit
    assert "testnet.env" not in unit and "HL_" not in unit
    assert "OnCalendar=*-*-* *:*:40 UTC" in (DEPLOY / "openinterests-momentum-watch.timer").read_text()
