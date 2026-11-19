"""THE TESTNET SWITCH TO THE BETA PRODUCT (`57-beta-mainnet-cadrage/BASCULE-TESTNET.md` §3): its settings pass the code's
own checks (security review I4, M3), the signer's page is served on the VPS, the preflight refuses unless each
precondition holds, and `deploy/switch-to-session.sh` installs the switch, stops the trader and puts everything back."""
from __future__ import annotations

import http.client
import importlib.util
import json
import os
import re
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
SESSION = DEPLOY / "session"
ADDRESS = "0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7"
NOW_MS = 1_800_000_000_000


def _load(name):
    sys.path.insert(0, str(ROOT / "scripts" / "machine"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "machine" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


P = _load("switch_preflight")
SIGNER = _load("signer_server")


def _committed():
    settings = P.read_settings(SESSION / "session.env")
    network = P.unit_setting(DEPLOY / "openinterests-approval.service", r"^Environment=OI_NETWORK=(\S+)$")
    port = P.unit_setting(DEPLOY / "openinterests-signer.service", r"^ExecStart=.*--port (\d+)$")
    return settings, network, port


# -- the settings, judged by the code that reads them -------------------------------------------------------------------

def test_the_committed_settings_pass_the_code_s_own_checks():
    """Session mode without a trader; the tunnel's origin; the signer's apart (M3 holds over the tunnel: both on
    localhost, other ports); trading on the units' network (I4)."""
    settings, network, port = _committed()
    said = P.check_settings(settings, network, port)
    assert "session, no trader" in said and "http://localhost:8787" in said and "http://localhost:8791" in said
    assert settings["OI_TRADING"] == network == "testnet"


@pytest.mark.parametrize("change", [
    {"OI_TRADING": "mainnet"},                                  # Mainnet is not built
    {"OI_SIGNER_ORIGIN": "http://localhost:8787"},              # the app's own origin
    {"OI_SIGNER_ORIGIN": "http://signer.example.org:8791"},     # outside this machine, http
    {"OI_SIGNER_ORIGIN": "http://localhost:8792"},              # a port the signer's unit does not serve
    {"OI_NO_TRADER": "0"},                                      # the trader's account would keep its unsigned path
    {"OI_ACCOUNT_MODE": "single"},
    {"OI_PUBLIC_ORIGIN": "localhost:8787"},
])
def test_a_wrong_setting_is_refused(change):
    settings, network, port = _committed()
    with pytest.raises(P.Refused):
        P.check_settings({**settings, **change}, network, port)


def test_trading_on_another_network_than_the_units_is_refused():
    settings, _, port = _committed()
    with pytest.raises(P.Refused):
        P.check_settings(settings, "mainnet", port)


def test_the_tunnel_carries_the_signer_s_port_and_every_session_unit_reads_one_file():
    tunnel = (DEPLOY / "dashboard-tunnel.sh").read_text()
    assert "-L 8791:127.0.0.1:8791" in tunnel
    assert P.read_settings(SESSION / "session.env")["OI_SIGNER_ORIGIN"].endswith(":8791")
    assert "EnvironmentFile=/etc/openinterests/session.env" in (SESSION / "oi-session.conf").read_text()
    assert "ConditionPathExists=!/etc/openinterests/session.env" in (SESSION / "oi-no-trader.conf").read_text()
    unit = (DEPLOY / "openinterests-signer.service").read_text()
    assert "EnvironmentFile=/etc/openinterests/session.env" in unit and "ConditionPathExists=/etc/openinterests/session.env" in unit
    assert json.loads((SESSION / "operator.json").read_text()) == {"address": ADDRESS}


def test_the_pages_that_sign_frame_the_signer_the_switch_serves():
    """Lot L6's enforced policy (`momentum_breakout.policy.strict`) frames the origin the desk reads (`signer.origin`),
    never a port written in the code: under the switch's settings, the tunnel's 8791 — the port the signer serves."""
    from openinterests.orders import signer
    from openinterests.research.momentum_breakout import policy
    origin = signer.origin(P.read_settings(SESSION / "session.env"))
    assert origin == "http://localhost:8791"
    assert policy.strict("", origin).endswith("frame-src 'self' http://localhost:8791")


def test_the_settings_file_holds_no_secret():
    text = (SESSION / "session.env").read_text()
    keys = set(P.read_settings(SESSION / "session.env"))
    assert keys == {"OI_ACCOUNT_MODE", "OI_NO_TRADER", "OI_PUBLIC_ORIGIN", "OI_SESSION_STORE", "OI_TRADING",
                    "OI_SIGNER_ORIGIN"}
    assert not re.search(r"TOKEN|KEY|SECRET|HL_", text.split("\n# ")[0] + "".join(keys))


# -- the signer's page on the VPS ---------------------------------------------------------------------------------------

def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_the_signer_s_page_is_served_framed_by_the_app_only(monkeypatch):
    port = _free_port()
    settings, network, _ = _committed()
    for k, v in {**settings, "OI_NETWORK": network, "OI_SIGNER_ORIGIN": f"http://localhost:{port}"}.items():
        monkeypatch.setenv(k, v)
    app, own = SIGNER.settings(port)
    server = SIGNER.signer.serve(port, app)
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", "/")
        r = c.getresponse()
        body = r.read().decode()
        assert r.status == 200 and "signer.js" in body
        assert "frame-ancestors http://localhost:8787;" in r.getheader("Content-Security-Policy")
        c.request("GET", "/state.json")
        r = c.getresponse()
        r.read()
        assert r.status == 404
    finally:
        server.shutdown()


def test_the_signer_refuses_to_start_without_trading_or_on_another_port(monkeypatch):
    settings, network, port = _committed()
    for k, v in {**settings, "OI_NETWORK": network}.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(ValueError):
        SIGNER.settings(int(port) + 1)
    monkeypatch.delenv("OI_TRADING")
    with pytest.raises(ValueError):
        SIGNER.settings(int(port))


# -- the preflight ------------------------------------------------------------------------------------------------------

class Info:
    """Hyperliquid Testnet's public `/info`, as the account reads: flat, unified (standard reads as well), one named agent of
    the trader's."""

    def __init__(self, **over):
        self.dexes = over.get("dexes", [None, {"name": "xyz"}])
        self.positions = over.get("positions", {})            # dex -> [(coin, szi)]
        self.orders = over.get("orders", {})                  # dex -> [coin]
        self.mode = over.get("mode", "unifiedAccount")
        self.agents = over.get("agents", [{"name": "oi-bot-testnet", "address": "0x" + "1" * 40,
                                           "validUntil": NOW_MS + 1}])
        self.asked = []

    def __call__(self, body):
        self.asked.append(body)
        t = body["type"]
        if t == "perpDexs":
            return self.dexes
        if t == "clearinghouseState":
            return {"assetPositions": [{"position": {"coin": c, "szi": s}}
                                       for c, s in self.positions.get(body["dex"], [])]}
        if t == "frontendOpenOrders":
            return [{"coin": c} for c in self.orders.get(body["dex"], [])]
        if t == "userAbstraction":
            return self.mode
        if t == "extraAgents":
            return self.agents
        raise AssertionError(body)


def test_flat_reads_every_perp_dex_and_refuses_a_hip3_position_or_any_order():
    info = Info()
    assert "2 perp dex" in P.check_flat(ADDRESS, info)
    assert {b.get("dex") for b in info.asked if b["type"] == "clearinghouseState"} == {"", "xyz"}
    for over in ({"positions": {"xyz": [("xyz:TSLA", "0.5")]}}, {"positions": {"": [("BTC", "-0.001")]}},
                 {"orders": {"": ["ETH"]}}, {"orders": {"xyz": ["xyz:NVDA"]}}):
        with pytest.raises(P.Refused):
            P.check_flat(ADDRESS, Info(**over))
    assert P.check_flat(ADDRESS, Info(positions={"": [("BTC", "0.0")]}))


@pytest.mark.parametrize("answer", [
    {"perpDexs": None}, {"perpDexs": {"name": "xyz"}},
    {"clearinghouseState": {}}, {"clearinghouseState": None}, {"clearinghouseState": {"assetPositions": None}},
    {"frontendOpenOrders": None}, {"frontendOpenOrders": {}},
])
def test_an_incomplete_answer_is_never_read_flat(answer):
    """Codex review of a10e4ef7: UNKNOWN is never FLAT — a missing field or another shape is refused, never « nothing »."""
    info = Info()

    def partial(body):
        return answer[body["type"]] if body["type"] in answer else info(body)
    with pytest.raises(P.Refused):
        P.check_flat(ADDRESS, partial)


@pytest.mark.parametrize("agents", [None, {}, "x"])
def test_an_unread_agent_list_is_refused(agents):
    with pytest.raises(P.Refused):
        P.check_agent(ADDRESS, Info(agents=agents), NOW_MS)


@pytest.mark.parametrize("mode", ["unifiedAccount", "disabled", "default"])
def test_a_standard_or_unified_account_is_served_as_it_is(mode):
    """His existing account, standard or unified, is never asked to change mode (Vincent, 2026-11-19): the relay's free
    margin reads either; only the preflight's read of it, never a switch of it."""
    info = Info(mode=mode)
    assert mode in P.check_mode(ADDRESS, info)
    assert info.asked == [{"type": "userAbstraction", "user": ADDRESS}]


@pytest.mark.parametrize("mode", ["portfolioMargin", "dexAbstraction", None, "", "unknownMode", 0, {"mode": "default"}])
def test_portfolio_margin_dex_abstraction_or_an_unread_mode_is_refused(mode):
    with pytest.raises(P.Refused):
        P.check_mode(ADDRESS, Info(mode=mode))


def test_a_named_agent_slot():
    assert "a slot is free" in P.check_agent(ADDRESS, Info(), NOW_MS)
    full = [{"name": n, "address": "0x" + "2" * 40, "validUntil": NOW_MS + 1} for n in ("a", "b", "c")]
    with pytest.raises(P.Refused):
        P.check_agent(ADDRESS, Info(agents=full), NOW_MS)
    #: ours already listed: its approval replaces it
    ours = full[:2] + [{"name": "openinterests valid_until 1", "address": "0x" + "3" * 40, "validUntil": NOW_MS + 1}]
    assert "replace" in P.check_agent(ADDRESS, Info(agents=ours), NOW_MS)
    #: an agent past its end holds no slot
    assert "a slot is free" in P.check_agent(ADDRESS, Info(agents=full[:2] + [{**full[2], "validUntil": NOW_MS - 1}]), NOW_MS)


def _trader(root, account=ADDRESS):
    (root / "testnet").mkdir(parents=True, exist_ok=True)
    (root / "testnet" / "state.json").write_text(json.dumps({"account": account}))


def test_the_operator_is_the_trader_s_account(tmp_path):
    root = tmp_path / "momentum-breakout"
    _trader(root)
    assert "to be written" in P.check_operator(ADDRESS, root)
    (root / "operator.json").write_text(json.dumps({"address": ADDRESS.upper().replace("0X", "0x")}))
    assert "already names it" in P.check_operator(ADDRESS, root)
    (root / "operator.json").write_text(json.dumps({"address": "0x" + "4" * 40}))
    with pytest.raises(P.Refused):
        P.check_operator(ADDRESS, root)
    (root / "operator.json").unlink()
    _trader(root, "0x" + "5" * 40)
    with pytest.raises(P.Refused):
        P.check_operator(ADDRESS, root)


def _backup(tmp_path, *, state=True):
    sb = _load("state_backup")
    root = tmp_path / "state"
    if state:
        _trader(root / "momentum-breakout")
    else:
        (root / "other").mkdir(parents=True)
        (root / "other" / "x.json").write_text("{}")
    out = tmp_path / "backup.tar.gz"
    sb.build_archive(root, out, now_s=time.time())
    return out


def test_a_backup_that_restores_made_within_two_hours(tmp_path):
    archive = _backup(tmp_path)
    assert "every digest checked" in P.check_backup(archive, time.time())
    with pytest.raises(P.Refused):
        P.check_backup(archive, time.time() + 3 * 3600)
    with pytest.raises(P.Refused):
        P.check_backup(tmp_path / "none.tar.gz", time.time())
    archive.write_bytes(archive.read_bytes()[:-40])
    with pytest.raises(P.Refused):
        P.check_backup(archive, time.time())
    with pytest.raises(P.Refused):                              # not the production state
        P.check_backup(_backup(tmp_path / "other", state=False), time.time())


def test_the_desk_s_python_must_import_the_signing_libraries(monkeypatch):
    with pytest.raises(P.Refused):
        P.check_desk("/nonexistent/python")
    monkeypatch.setattr(P, "DESK_IMPORTS", "import json")
    assert "imports" in P.check_desk(sys.executable)
    monkeypatch.setattr(P, "DESK_IMPORTS", "import no_such_module_here")
    with pytest.raises(P.Refused):
        P.check_desk(sys.executable)


def test_the_preflight_holds_only_when_every_precondition_does(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(P, "check_desk", lambda python: "ok")
    archive = _backup(tmp_path)
    root = tmp_path / "state" / "momentum-breakout"
    argv = ["--backup", str(archive), "--root", str(root)]
    assert P.main(argv, info=Info()) == 0
    assert P.main(argv, info=Info(mode="disabled")) == 0
    assert P.main(argv, info=Info(mode="portfolioMargin")) == 1
    out = capsys.readouterr().out
    assert "ok       mode" in out and "REFUSED  mode" in out and "no switch" in out
    #: one check again: a position opened after the preflight
    assert P.main(argv + ["--only", "flat"], info=Info(positions={"": [("BTC", "1")]})) == 1
    assert P.main(argv + ["--only", "flat"], info=Info()) == 0
    #: a read that fails is never « holds »
    def down(body):
        raise OSError("unreachable")
    assert P.main(argv + ["--only", "flat"], info=down) == 1


# -- deploy/switch-to-session.sh, in a sandbox ---------------------------------------------------------------------------

FAKE_SYSTEMCTL = r'''#!{py}
import os, sys
d, log = os.environ["FAKE_UNITS"], os.environ["FAKE_LOG"]
args = [a for a in sys.argv[1:] if a != "--quiet"]
open(log, "a").write(" ".join(args) + "\n")
verb, units = args[0], [a for a in args[1:] if a != "--now"]
def get(u, k, default):
    p = os.path.join(d, u + "." + k)
    return open(p).read() if os.path.exists(p) else default
def put(u, k, v):
    open(os.path.join(d, u + "." + k), "w").write(v)
if verb in ("is-enabled", "is-active"):
    v = get(units[0], verb, "disabled" if verb == "is-enabled" else "inactive")
    print(v); sys.exit(0 if v in ("enabled", "active") else 1)
for u in units:
    if verb == "disable": put(u, "is-enabled", "disabled")
    if verb == "enable": put(u, "is-enabled", "enabled")
    if (verb in ("stop",) or (verb == "disable" and "--now" in args)) and u != os.environ.get("FAKE_STUCK"):
        put(u, "is-active", "inactive")
    if u == os.environ.get("FAKE_STUCK") and verb in ("stop", "disable"):
        sys.exit(1)
    if verb in ("start", "restart") or (verb == "enable" and "--now" in args): put(u, "is-active", "active")
'''

FAKE_CURL = r'''#!{py}
import os, sys
args = sys.argv[1:]
url = args[-1]
session = os.path.exists(os.path.join(os.environ["FAKE_ETC"], "session.env"))
if "-D" in args:
    print("HTTP/1.0 200 OK\r\nContent-Security-Policy: default-src 'none'; frame-ancestors http://localhost:8787; base-uri 'none'\r\n")
    sys.exit(0)
path = url.split("8787", 1)[-1]
if "-w" in args:
    if not session:
        print(409 if path == "/api/account/me" else 200, end="")
    else:
        print({"/markets/": 200, "/asset/btc/": 200}.get(path, 401), end="")
    sys.exit(0)
print('{"address": null, "chainId": null}' if session else '{"say": "Not in session mode."}')
'''

FAKE_PY = r'''#!/bin/sh
case "$*" in
  *state_backup.py*) out=""; prev=""; for a in "$@"; do [ "$prev" = "--out" ] && out="$a"; prev="$a"; done; : > "$out" ;;
  *"--only flat"*) exit "${FAKE_FLAT:-0}" ;;
  *switch_preflight.py*) exit "${FAKE_PREFLIGHT:-0}" ;;
esac
exit 0
'''


@pytest.fixture
def box(tmp_path):
    home = tmp_path / "home"
    (home / "deploy").mkdir(parents=True)
    for f in ("switch-to-session.sh", "openinterests-signer.service"):
        (home / "deploy" / f).write_bytes((DEPLOY / f).read_bytes())
    (home / "deploy" / "session").mkdir()
    for f in SESSION.iterdir():
        (home / "deploy" / "session" / f.name).write_bytes(f.read_bytes())
    bins = tmp_path / "bin"
    bins.mkdir()
    for name, text in (("systemctl", FAKE_SYSTEMCTL), ("curl", FAKE_CURL), ("python", FAKE_PY)):
        (bins / name).write_text(text.replace("{py}", sys.executable))
        (bins / name).chmod(0o755)
    units, state = tmp_path / "units-state", tmp_path / "var-lib"
    units.mkdir()
    (state / "momentum-breakout").mkdir(parents=True)
    #: TODAY: the trader enabled and running, its watch every minute, the services up
    for u, k, v in (("openinterests-momentum-trader.service", "is-enabled", "enabled"),
                    ("openinterests-momentum-trader.service", "is-active", "active"),
                    ("openinterests-momentum-watch.timer", "is-enabled", "enabled"),
                    ("openinterests-momentum-watch.timer", "is-active", "active")):
        (units / f"{u}.{k}").write_text(v)
    for u in ("openinterests-approval", "openinterests-strategy-editor", "openinterests-dashboard"):
        (units / f"{u}.service.is-active").write_text("active")
    keyfile = tmp_path / "run" / "testnet.env"
    keyfile.parent.mkdir()
    keyfile.write_text("")
    env = {**os.environ, "OI_HOME": str(home), "OI_ETC": str(tmp_path / "etc"), "OI_SYSTEMD": str(tmp_path / "systemd"),
           "OI_STATE": str(state), "OI_SWITCH_DIR": str(tmp_path / "backups"), "SYSTEMCTL": str(bins / "systemctl"),
           "CURL": str(bins / "curl"), "OI_PY": str(bins / "python"), "OI_PIP": "/bin/true",
           "OI_TRADER_KEY_FILE": str(keyfile), "OI_SWITCH_SETTLE_S": "0", "FAKE_UNITS": str(units),
           "FAKE_LOG": str(tmp_path / "systemctl.log"), "FAKE_ETC": str(tmp_path / "etc")}

    class Box:
        path, log = tmp_path, tmp_path / "systemctl.log"

        def run(self, verb, **more):
            return subprocess.run(["bash", str(home / "deploy" / "switch-to-session.sh"), verb], env={**env, **more},
                                  capture_output=True, text=True)

        def calls(self):
            return self.log.read_text().splitlines() if self.log.exists() else []

        def unit(self, name, key):
            p = units / f"{name}.{key}"
            return p.read_text() if p.exists() else None
    return Box()


def _installed(box):
    p = box.path
    return sorted(str(f.relative_to(p)) for d in ("etc", "systemd") if (p / d).exists() for f in (p / d).rglob("*")
                  if f.is_file())


def test_apply_stops_the_trader_first_then_installs_the_switch_and_restarts(box):
    done = box.run("apply")
    assert done.returncode == 0, done.stdout + done.stderr
    calls = box.calls()
    stop = calls.index("disable --now openinterests-momentum-trader.service")
    assert calls.index("disable --now openinterests-momentum-watch.timer") < stop
    assert stop < calls.index("daemon-reload") < calls.index("restart openinterests-approval.service")
    assert "enable --now openinterests-signer.service" in calls
    assert _installed(box) == [
        "etc/session.env",
        "systemd/openinterests-approval.service.d/oi-session.conf",
        "systemd/openinterests-dashboard.service.d/oi-session.conf",
        "systemd/openinterests-momentum-trader.service.d/oi-no-trader.conf",
        "systemd/openinterests-momentum-watch.service.d/oi-no-trader.conf",
        "systemd/openinterests-signer.service",
        "systemd/openinterests-strategy-editor.service.d/oi-session.conf"]
    assert json.loads((box.path / "var-lib/momentum-breakout/operator.json").read_text()) == {"address": ADDRESS}
    assert box.unit("openinterests-momentum-trader.service", "is-active") == "inactive"
    assert list((box.path / "backups").glob("state-*.tar.gz"))
    #: twice: refused
    again = box.run("apply")
    assert again.returncode == 1 and "already switched" in again.stderr


def test_apply_refused_by_the_preflight_changes_nothing(box):
    done = box.run("apply", FAKE_PREFLIGHT="1")
    assert done.returncode == 1 and "nothing changed" in done.stderr
    assert _installed(box) == [] and not [c for c in box.calls() if not c.startswith("is-")]
    assert box.unit("openinterests-momentum-trader.service", "is-active") == "active"


def test_a_position_opened_before_the_trader_stopped_puts_it_back(box):
    done = box.run("apply", FAKE_FLAT="1")
    assert done.returncode == 1 and "no longer flat" in done.stderr
    assert _installed(box) == [] and not (box.path / "var-lib/momentum-breakout/operator.json").exists()
    assert box.unit("openinterests-momentum-trader.service", "is-active") == "active"
    assert box.unit("openinterests-momentum-watch.timer", "is-enabled") == "enabled"


@pytest.mark.parametrize("stuck", ["openinterests-momentum-trader.service", "openinterests-momentum-watch.timer"])
def test_a_trader_that_does_not_stop_stops_the_switch(box, stuck):
    """Codex review of a10e4ef7: a stop that fails leaves a process able to send an order once the desk opens the
    signed path — the switch is refused before anything is installed, the trader as it was."""
    done = box.run("apply", FAKE_STUCK=stuck)
    assert done.returncode == 1 and "did not stop" in done.stderr
    assert _installed(box) == [] and not (box.path / "var-lib/momentum-breakout/operator.json").exists()
    assert box.unit("openinterests-momentum-trader.service", "is-enabled") == "enabled"


def test_rollback_puts_every_unit_and_the_trader_back(box):
    assert box.run("apply").returncode == 0
    done = box.run("rollback")
    assert done.returncode == 0, done.stdout + done.stderr
    assert _installed(box) == []
    assert not (box.path / "var-lib/momentum-breakout/operator.json").exists()
    assert box.unit("openinterests-momentum-trader.service", "is-active") == "active"
    assert box.unit("openinterests-momentum-trader.service", "is-enabled") == "enabled"
    assert box.unit("openinterests-momentum-watch.timer", "is-active") == "active"
    assert box.unit("openinterests-signer.service", "is-active") == "inactive"
    assert "/api/account/me 409" in done.stdout
    #: a second rollback has nothing to put back
    assert box.run("rollback").returncode == 1


def test_rollback_keeps_an_operator_file_it_did_not_write_and_a_trader_without_its_key(box):
    (box.path / "var-lib/momentum-breakout/operator.json").write_text(json.dumps({"address": ADDRESS}))
    assert box.run("apply").returncode == 0
    done = box.run("rollback", OI_TRADER_KEY_FILE=str(box.path / "run" / "gone.env"))
    assert done.returncode == 0
    assert (box.path / "var-lib/momentum-breakout/operator.json").exists()
    assert box.unit("openinterests-momentum-trader.service", "is-active") == "inactive"
    assert "checkpoint" in done.stdout


def test_rollback_never_starts_the_trader_on_a_position_placed_by_signature(box):
    """A position or an order Vincent placed while switched is not the trader's: a trader started on it would judge it by
    its rules. The rollback leaves it stopped and disabled, said; `trader`, once the account is flat, puts it back."""
    assert box.run("apply").returncode == 0
    done = box.run("rollback", FAKE_FLAT="1")
    assert done.returncode == 0 and "the trader stays stopped" in done.stdout
    assert box.unit("openinterests-momentum-trader.service", "is-active") == "inactive"
    assert box.unit("openinterests-momentum-trader.service", "is-enabled") == "disabled"
    assert box.unit("openinterests-momentum-watch.timer", "is-active") == "active"
    assert box.run("trader", FAKE_FLAT="1").returncode == 1
    assert box.unit("openinterests-momentum-trader.service", "is-active") == "inactive"
    assert box.run("trader").returncode == 0
    assert box.unit("openinterests-momentum-trader.service", "is-active") == "active"


def test_trader_is_refused_while_switched(box):
    assert box.run("apply").returncode == 0
    done = box.run("trader")
    assert done.returncode == 1 and "switched" in done.stderr
    assert box.unit("openinterests-momentum-trader.service", "is-active") == "inactive"


# -- the deploy after the switch ----------------------------------------------------------------------------------------

def test_the_testnet_deploy_restarts_no_trader_once_switched():
    text = (ROOT / "scripts" / "deploy_testnet.sh").read_text()
    assert 'ssh_vps "test -f /etc/openinterests/session.env"' in text
    branch = text.split('if ssh_vps "test -f /etc/openinterests/session.env"; then', 1)[1].split("else", 1)[0]
    assert '[ "$s" = openinterests-momentum-trader ] || KEPT+=("$s")' in branch and "openinterests-signer" in branch
    pages = re.search(r"^SESSION_PAGES=\((.*)\)$", text, re.M).group(1)
    assert '"portfolio/:401"' in pages and '"markets/:200"' in pages


def test_the_switch_script_is_executable_shell():
    mode = (DEPLOY / "switch-to-session.sh").stat().st_mode
    assert mode & stat.S_IXUSR
    assert subprocess.run(["bash", "-n", str(DEPLOY / "switch-to-session.sh")]).returncode == 0
