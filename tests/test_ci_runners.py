"""NO CI JOB RUNS ON THE PRODUCTION VPS (Vincent, 2026-10-15: the self-hosted runner leaves the VPS).

The runner lived beside the trader and the approval service on one vCPU and 961 MB, as a second
process that GitHub can make run arbitrary workflow code. Every job now runs on a GitHub-hosted
machine; a job that needs the VPS reaches it by SSH, as `qa.yml` already did."""
from __future__ import annotations

from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((REPO / ".github" / "workflows").glob("*.yml"))


def _runs_on(job: dict) -> list:
    r = job.get("runs-on")
    return [r] if isinstance(r, str) else list(r or [])


def test_no_workflow_job_runs_on_a_self_hosted_runner():
    offenders = [f"{w.name}:{name}" for w in WORKFLOWS
                 for name, job in (yaml.safe_load(w.read_text(encoding="utf-8")).get("jobs") or {}).items()
                 if any("self-hosted" in str(x) or str(x) == "vps" for x in _runs_on(job))]
    assert WORKFLOWS and not offenders, f"jobs still on the VPS runner: {offenders}"


def test_nothing_left_installs_the_runner_on_the_vps():
    for path in (".github/workflows/runner.yml", "deploy/setup-runner.sh", "deploy/.runner"):
        assert not (REPO / path).exists(), f"{path} would reinstall the self-hosted runner"
