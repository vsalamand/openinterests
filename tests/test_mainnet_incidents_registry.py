"""MAINNET'S INCIDENTS ARE READ IN MAINNET'S REGISTER (2026-11-30: after three installs the procedure ran
`incidents.py check` bare — it reads `/var/lib/openinterests/alerts`, Testnet's register, so « 0 open » said nothing of
Mainnet, whose alert writes `/var/lib/openinterests-mainnet-alerts`). The procedures read Mainnet's through
`mainnet-env.sh inspect`, which passes that register; a bare check is Testnet's alone."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _units():
    spec = importlib.util.spec_from_file_location("mainnet_units", ROOT / "deploy" / "mainnet" / "units.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_mainnet_s_alert_register_is_not_the_default_one_incidents_reads():
    default = re.search(r'os\.environ\.get\("OI_ALERT_STATE"\) or "([^"]+)"',
                        (ROOT / "scripts" / "machine" / "incidents.py").read_text()).group(1)
    assert _units().ALERT_STATE == "/var/lib/openinterests-mainnet-alerts" != default


def test_the_mainnet_procedures_read_its_incidents_through_inspect_never_a_bare_check():
    for skill in ("deployer-mainnet", "livraison"):
        text = (ROOT / ".claude" / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        mainnet = text if skill == "deployer-mainnet" else text[text.index("Mainnet"):]
        for line in mainnet.splitlines():
            if "incidents.py check" in line and "Testnet" not in line:
                assert "inspect" in line or "OI_ALERT_STATE" in line, (skill, line)
        assert "mainnet-env.sh inspect" in text, skill
