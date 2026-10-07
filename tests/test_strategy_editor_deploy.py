"""THE STRATEGY EDITOR'S DEPLOYMENT (mandate §10, Vincent's decision): its unit serves
127.0.0.1:8790 only, reads no environment file — no key of any kind — and writes under the
Momentum data folder; the dashboard forwards /api/strategies/ to it; its installer touches
the editor and the dashboard only, never the approval service or the trader."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNIT = (ROOT / "deploy" / "openinterests-strategy-editor.service").read_text()
INSTALL = (ROOT / "deploy" / "install-strategy-editor.sh").read_text()


def _lines(text):
    return [line for line in text.splitlines() if line and not line.startswith("#")]


def test_the_editor_serves_localhost_only_and_reads_no_key():
    lines = _lines(UNIT)
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/strategy_editor.py --port 8790" in lines
    assert "Environment=OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout" in lines
    assert not [x for x in lines if x.startswith("EnvironmentFile")]
    assert 'ThreadingHTTPServer(("127.0.0.1", args.port), api)' in (ROOT / "scripts/machine/strategy_editor.py").read_text()
    assert "MemoryMax=150M" in lines


def test_the_dashboard_forwards_the_strategies_api_to_the_editor():
    unit = (ROOT / "deploy" / "openinterests-dashboard.service").read_text()
    assert [x for x in _lines(unit) if x.startswith("ExecStart=")][0].endswith("--port 8787 --api 8789 --strategies 8790")


def test_the_installer_touches_the_editor_and_the_dashboard_only():
    commands = [x.strip() for x in _lines(INSTALL) if x.strip().startswith(("systemctl", "install "))]
    assert commands == [
        "install -m 644 \"$OI_HOME/deploy/openinterests-strategy-editor.service\" /etc/systemd/system/openinterests-strategy-editor.service",
        "install -m 644 \"$OI_HOME/deploy/openinterests-dashboard.service\" /etc/systemd/system/openinterests-dashboard.service",
        "systemctl daemon-reload", "systemctl enable --now openinterests-strategy-editor.service",
        "systemctl restart openinterests-dashboard.service",
        "systemctl --no-pager --lines=3 status openinterests-strategy-editor.service openinterests-dashboard.service || true"]
    assert not [x for x in commands if "approval" in x or "trader" in x]
