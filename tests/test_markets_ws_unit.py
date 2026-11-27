"""MARKETS' CANDLE COLLECTOR'S UNIT, IN SHADOW (framing 68, step A; Vincent 2026-11-24: « J'autorise le démarrage du
collecteur de bougies en mode ombre, dans le périmètre annoncé »): it runs the collector and nothing else, bounded on a
1-vCPU machine, restarted later each time it fails and said when it keeps failing; it sets no serving switch; a Testnet
deploy installs and restarts it like the other long services; Mainnet runs it too since 2026-11-27 (the perps' flow)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNIT = ROOT / "deploy" / "openinterests-markets-ws.service"


def _service() -> list:
    text = UNIT.read_text()
    body = text.split("[Service]\n", 1)[1].split("[Install]", 1)[0]
    return [x.strip() for x in body.splitlines() if x.strip() and not x.strip().startswith("#")]


def test_the_unit_runs_the_collector_bounded_and_restarted_later_each_time():
    lines = _service()
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/markets_ws_shadow.py " \
           "collect" in lines
    assert "Restart=on-failure" in lines and "RestartSec=30" in lines and "RestartSteps=5" in lines
    memory = next(int(x.split("=")[1].rstrip("M")) for x in lines if x.startswith("MemoryMax="))
    cpu = next(int(x.split("=")[1].rstrip("%")) for x in lines if x.startswith("CPUQuota="))
    nice = next(int(x.split("=")[1]) for x in lines if x.startswith("Nice="))
    assert memory <= 150 and cpu <= 50 and nice >= 10
    text = UNIT.read_text()
    assert "OnFailure=openinterests-alert@%n.service" in text and "StartLimitBurst=" in text


def test_the_unit_sets_no_serving_switch_and_no_key():
    text = UNIT.read_text()
    code = "\n".join(x for x in text.splitlines() if not x.startswith("#"))
    assert "SERVE" not in code and "EnvironmentFile" not in code
    assert not re.search(r"KEY|SECRET|PRIVATE", code)


def test_a_testnet_deploy_installs_and_restarts_it_and_mainnet_renders_it():
    deploy = (ROOT / "scripts" / "deploy_testnet.sh").read_text()
    services = re.search(r"^SERVICES=\((.*?)\)$", deploy, re.M | re.S).group(1).split()
    installed = re.search(r"^INSTALLED=\((.*?)\)$", deploy, re.M).group(1).split()
    assert "openinterests-markets-ws" in services and installed == ["openinterests-markets-ws"]
    #: INSTALLED BEFORE THE RESTART, only when the served unit differs
    assert deploy.index("for s in ${INSTALLED[*]}") < deploy.index("systemctl restart \\$s.service")
    assert "cmp -s" in deploy and "systemctl daemon-reload" in deploy
    install = (ROOT / "deploy" / "install-momentum.sh").read_text()
    assert "openinterests-markets-ws.service" in install
    assert "systemctl enable openinterests-markets-ws.service" in install
    mainnet = (ROOT / "deploy" / "mainnet" / "units.py").read_text()
    #: MAINNET RUNS IT SINCE 2026-11-27 (the perps' flow, `perp_flow`): rendered, no longer left out
    assert '"openinterests-markets-ws.service":' in mainnet.split("RENDERED = {", 1)[1].split("}", 1)[0]
    assert '"openinterests-markets-ws.service":' not in mainnet.split("LEFT_OUT = {", 1)[1].split("}", 1)[0]


def _value(text: str, key: str) -> int:
    return int(re.search(rf"^{key}=(\d+)", text, re.M).group(1))


def test_its_failures_reach_the_start_limit_within_its_window_so_the_alert_fires():
    """Codex's review of 0823bfda: with the delays growing (RestartSteps), the sixth start came at about 695 s, past a
    600 s window — the limit never reached, the unit never failed for good, its alert never sent. The attempts' times
    computed from the unit's own values, as systemd spaces them: from RestartSec to RestartMaxDelaySec in RestartSteps
    exponential steps; each failed run counted 10 s besides."""
    text = UNIT.read_text()
    sec, top, steps = (_value(text, k) for k in ("RestartSec", "RestartMaxDelaySec", "RestartSteps"))
    window, burst = _value(text, "StartLimitIntervalSec"), _value(text, "StartLimitBurst")
    starts, t = [0.0], 0.0
    for n in range(burst):
        t += 10 + min(top, sec * (top / sec) ** (n / steps))
        starts.append(t)
    #: THE START PAST THE BURST, REFUSED: within the window counted from the first
    assert starts[burst] - starts[0] < window, (starts, window)
    #: and not so long that a failing collector goes unsaid for more than half an hour
    assert window <= 1800
