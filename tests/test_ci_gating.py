"""Check the workflow triggers after the local validation cutover."""

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def triggers(workflow):
    return yaml.load((WORKFLOWS / workflow).read_text(), Loader=yaml.BaseLoader)["on"]


def test_pr_validation_and_mainnet_proof_are_manual():
    assert set(triggers("tests.yml")) == {"workflow_dispatch"}
    #: AND A WEEKLY NET ON MAIN, MONDAY 03:00 UTC (framing 89-livraison-continue, Vincent 2026-12-08)
    assert set(triggers("browser-nightly.yml")) == {"workflow_dispatch", "schedule"}
    assert triggers("browser-nightly.yml")["schedule"] == [{"cron": "0 3 * * 1"}]
    assert "sha" in triggers("browser-nightly.yml")["workflow_dispatch"]["inputs"]
    for file in WORKFLOWS.glob("*.yml"):
        assert not {"pull_request", "pull_request_target"} & triggers(file.name).keys(), file


def test_backup_stays_scheduled_and_envsync_is_explicitly_scoped():
    assert set(triggers("backup.yml")) == {"workflow_dispatch", "schedule"}
    assert triggers("envsync.yml")["push"]["paths"] == ["deploy/.envsync"]
    assert triggers("envsync.yml")["push"]["branches-ignore"] == ["main"]
