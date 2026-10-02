"""Rules v3's units: the detection runs after each 4h close (UTC) and issues
the plans; the opening scans keep reading and issue none."""
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[1] / "deploy"


def test_the_detection_runs_after_each_4h_close_and_issues_the_plans():
    timer = (DEPLOY / "openinterests-momentum-detect.timer").read_text()
    assert "OnCalendar=*-*-* 00,04,08,12,16,20:00:05 UTC" in timer
    unit = (DEPLOY / "openinterests-momentum-detect.service").read_text()
    assert "Environment=OI_MOMENTUM_ISSUE_V3=1" in unit
    assert "momentum_detect.py" in unit and "openinterests-momentum-notify.service" in unit
    assert "KEY" not in unit.upper().replace("MONKEY", "")


def test_the_opening_scans_issue_no_plan_any_more():
    unit = (DEPLOY / "openinterests-momentum-scan@.service").read_text()
    assert "OI_MOMENTUM_ISSUE_PLANS=1" not in unit


def test_the_installer_installs_and_enables_the_detection():
    script = (DEPLOY / "install-momentum.sh").read_text()
    assert "openinterests-momentum-detect.timer" in script
    assert "systemctl enable --now openinterests-momentum-detect.timer" in script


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


def test_the_testnet_trader_unit_names_no_network_and_holds_no_key():
    unit = (DEPLOY / "openinterests-momentum-trader.service").read_text()
    assert "scripts/machine/momentum_trader.py" in unit
    assert "ExecStart=/root/openinterests/.venv-trader/bin/python" in unit
    #: the existing Testnet agent, in memory for the campaign, never a new file on disk
    assert "EnvironmentFile=/run/openinterests-momentum/testnet.env" in unit
    assert "EnvironmentFile=-" not in unit                 # absent: the unit does not start
    assert "mainnet" not in unit.lower() and "OI_NETWORK" not in unit and "0x" not in unit


def test_the_watch_holds_no_key_and_looks_every_minute():
    unit = (DEPLOY / "openinterests-momentum-watch.service").read_text()
    assert "momentum_trader_watch.py" in unit
    assert "testnet.env" not in unit and "HL_" not in unit
    assert "OnCalendar=*-*-* *:*:40 UTC" in (DEPLOY / "openinterests-momentum-watch.timer").read_text()
