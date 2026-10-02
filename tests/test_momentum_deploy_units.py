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


def test_the_proposed_risk_caps_are_not_enforced_until_ratified():
    unit = (DEPLOY / "openinterests-approval.service").read_text()
    assert "\nEnvironment=OI_MOMENTUM_RISK_CAPS=enforce" not in unit
    assert "#   Environment=OI_MOMENTUM_RISK_CAPS=enforce" in unit
    #: installed with the Momentum units, then restarted by the same script
    assert "openinterests-approval.service; do" in (DEPLOY / "install-momentum.sh").read_text()
