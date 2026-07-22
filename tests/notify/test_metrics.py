from __future__ import annotations

import json

from openinterests import metrics


def _record(**over):
    base = dict(
        ts="2026-07-22T06:30Z", date="2026-07-22", asset="BTC", run_id="RUN_A",
        judge_accuracy=5, judge_recipe=5, judge_voice=4, passed=True,
        lint_pass=True, cost_usd=0.42, attempts=1,
        blocks_present=["structure", "flow"], gaps=0,
    )
    base.update(over)
    return base


def test_append_metrics_writes_parseable_line(tmp_path):
    path = tmp_path / "metrics.jsonl"
    metrics.append_metrics(_record(), path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    row = json.loads(lines[0])
    for field in ("ts", "date", "asset", "run_id", "judge_accuracy", "judge_recipe",
                  "judge_voice", "passed", "lint_pass", "cost_usd", "attempts",
                  "blocks_present", "gaps"):
        assert field in row
    assert row["blocks_present"] == ["structure", "flow"]


def test_append_metrics_appends(tmp_path):
    path = tmp_path / "metrics.jsonl"
    metrics.append_metrics(_record(run_id="RUN_A"), path=path)
    metrics.append_metrics(_record(run_id="RUN_B"), path=path)
    rows = metrics.load_metrics(path)
    assert [r["run_id"] for r in rows] == ["RUN_A", "RUN_B"]


def test_last_run_ids(tmp_path):
    path = tmp_path / "metrics.jsonl"
    assert metrics.last_run_ids(path) == (None, None)
    metrics.append_metrics(_record(run_id="RUN_A"), path=path)
    assert metrics.last_run_ids(path) == ("RUN_A", None)
    metrics.append_metrics(_record(run_id="RUN_B"), path=path)
    assert metrics.last_run_ids(path) == ("RUN_B", "RUN_A")
