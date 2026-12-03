"""Check the workflow triggers after the local validation cutover."""

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def triggers(workflow):
    return yaml.load((WORKFLOWS / f"{workflow}.yml").read_text(), Loader=yaml.BaseLoader)["on"]


def test_pr_validation_and_mainnet_proof_are_manual():
    assert set(triggers("tests")) == {"workflow_dispatch"}
    assert set(triggers("browser-nightly")) == {"workflow_dispatch"}
    assert "sha" in triggers("browser-nightly")["workflow_dispatch"]["inputs"]
    for file in WORKFLOWS.glob("*.yml"):
        assert not {"pull_request", "pull_request_target"} & triggers(file.stem).keys(), file


def test_backup_stays_scheduled_and_envsync_is_explicitly_scoped():
    assert set(triggers("backup")) == {"workflow_dispatch", "schedule"}
    assert triggers("envsync")["push"]["paths"] == ["deploy/.envsync"]
    assert triggers("envsync")["push"]["branches-ignore"] == ["main"]
