"""THE PUBLIC GATE (beta Mainnet mandate §9.1, §11.2 — lot L10 needs real names in HTTPS): the Testnet copy served at
`https://testnet.openinterests.trade`, its signer at `https://sign-testnet.openinterests.trade`, by Caddy, closed by
password. Its settings pass the code's own checks (security review M3, I4), the Caddy sites match them and never reach
the admin, the decisions service or the editor, the signer's calls pass the gate, and `deploy/public-gate.sh` installs,
checks and puts everything back — in a sandbox (fake systemctl, curl, caddy, ufw, getent, ss)."""
from __future__ import annotations

import importlib.util
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
PUBLIC = DEPLOY / "gate"
SESSION = DEPLOY / "session"
APP, SIGNER = "https://testnet.openinterests.trade", "https://sign-testnet.openinterests.trade"
HERE_IP = "203.0.113.7"
PASSWORD = "Gate0pass0word0Test1"


def _load(name):
    sys.path.insert(0, str(ROOT / "scripts" / "machine"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "machine" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


P = _load("switch_preflight")


def _merged():
    return {**P.read_settings(SESSION / "session.env"), **P.read_settings(PUBLIC / "public.env")}


def _unit_port(unit, pattern):
    return P.unit_setting(DEPLOY / unit, pattern)


# -- the settings, judged by the code that reads them -------------------------------------------------------------------

def test_the_public_settings_pass_the_code_s_own_checks():
    """The switch's settings with the gate's two origins over them: session mode without a trader, https, the signer on
    another host (M3), trading on the units' network (I4) — the signer's port being the one its unit serves."""
    network = _unit_port("openinterests-approval.service", r"^Environment=OI_NETWORK=(\S+)$")
    port = _unit_port("openinterests-signer.service", r"^ExecStart=.*--port (\d+)$")
    said = P.check_settings(_merged(), network, port)
    assert f"app {APP}, signer {SIGNER}" in said and "trading on testnet" in said


def test_the_gate_changes_the_two_origins_only_and_holds_no_secret():
    gate = P.read_settings(PUBLIC / "public.env")
    assert gate == {"OI_PUBLIC_ORIGIN": APP, "OI_SIGNER_ORIGIN": SIGNER}
    assert not re.search(r"TOKEN|KEY|SECRET|PASSWORD|HL_", "".join(gate))


def test_the_pages_that_sign_frame_the_public_signer_and_the_signer_is_framed_by_the_public_app():
    from openinterests.orders import signer
    from openinterests.research.momentum_breakout import policy
    env = _merged()
    assert signer.origin(env) == SIGNER
    assert policy.strict("", SIGNER).endswith(f"frame-src 'self' {SIGNER}")
    csp = dict(signer.headers(APP))["Content-Security-Policy"]
    assert f"frame-ancestors {APP};" in csp and f"connect-src {APP};" in csp


def test_the_drop_in_is_read_after_the_switch_s():
    """systemd reads drop-ins in the order of their names: the gate's file must come after oi-session.conf, or the
    tunnel's origins would win again."""
    assert sorted(["oi-session.conf", "zz-oi-public.conf"])[-1] == "zz-oi-public.conf"
    assert (PUBLIC / "zz-oi-public.conf").read_text().strip().endswith("EnvironmentFile=/etc/openinterests/public.env")


# -- the Caddy sites ----------------------------------------------------------------------------------------------------

def _sites(text):
    """{host: (snippet, port)} of a sites file."""
    return {h: (s, int(p)) for h, s, p in re.findall(r"^([a-z0-9.-]+) \{\n\timport (oi_\w+) (\d+)\n\}", text, re.M)}


def test_the_sites_are_the_settings_names_on_the_units_ports():
    sites = _sites((PUBLIC / "testnet.caddy").read_text())
    dash = int(_unit_port("openinterests-dashboard.service", r"^ExecStart=.*--port (\d+)"))
    sign = int(_unit_port("openinterests-signer.service", r"^ExecStart=.*--port (\d+)$"))
    assert sites == {APP.split("://")[1]: ("oi_app", dash), SIGNER.split("://")[1]: ("oi_signer", sign)}


def test_no_site_reaches_the_admin_the_decisions_service_or_the_editor():
    text = (PUBLIC / "Caddyfile").read_text() + (PUBLIC / "testnet.caddy").read_text()
    code = "\n".join(x for x in text.splitlines() if not x.lstrip().startswith("#"))
    for port in ("8788", "8789", "8790"):
        assert port not in code
    assert re.findall(r"reverse_proxy (\S+)", code) == ["127.0.0.1:{args[0]}"] * 4


def test_every_host_has_hsts_and_noindex_and_the_app_is_closed_by_password():
    text = (PUBLIC / "Caddyfile").read_text()
    common = text.split("(oi_common) {", 1)[1].split("\n}", 1)[0]
    assert 'Strict-Transport-Security "max-age=31536000"' in common and 'X-Robots-Tag "noindex, nofollow"' in common
    app = text.split("(oi_app) {", 1)[1].split("\n}", 1)[0]
    assert "import oi_common" in app and "basic_auth {\n\t\t\t\timport /etc/caddy/oi-gate.users" in app
    assert "import oi_common" in text.split("(oi_signer) {", 1)[1].split("\n}", 1)[0]
    assert "cert_issuer acme" in text and "import /etc/caddy/oi/*.caddy" in text


def test_the_signer_s_calls_pass_the_gate_and_only_they():
    """A cross-origin fetch carries no password: every path the signer's script calls on the app is exempted from the
    gate — a new call fails here before it fails in Safari — and nothing else is."""
    called = set(re.findall(r'APP \+ "(/[a-z/]+)', (ROOT / "scripts" / "signer" / "signer.src.js").read_text()))
    exempted = re.search(r"@signer_calls path (.+)", (PUBLIC / "Caddyfile").read_text()).group(1).split()
    assert called == set(exempted) == {"/api/orders/prepared", "/api/orders/agent/register"}


def _block(text, opening):
    """The lines of the block that opens with `opening`, up to its closing brace at the same indentation."""
    lines = text.splitlines()
    start = next(i for i, x in enumerate(lines) if x.strip() == opening)
    indent = lines[start][:len(lines[start]) - len(lines[start].lstrip())]
    end = next(i for i in range(start + 1, len(lines)) if lines[i] == indent + "}")
    return [x.strip() for x in lines[start + 1:end]]


def test_a_browser_let_in_comes_back_by_the_gate_s_cookie_given_after_the_password_only():
    """Chrome forgets its cached password when the app answers 401 to a request that carried it (Caddy's log,
    2026-11-20): the password, once accepted, gives a cookie that passes the gate instead. Inside `route` the directives
    run as written, so `basic_auth` refuses before `oi_gate_set` ever runs — a 401 never carries the cookie. The
    signer's calls are still tried first, and the bare `handle` (the password) last."""
    text = (PUBLIC / "Caddyfile").read_text()
    code = [x for x in text.splitlines() if not x.lstrip().startswith("#")]
    #: THE SNIPPETS' FILE IMPORTED BEFORE ANY SNIPPET USES THEM, and its token never in the repo
    assert code.index("import /etc/caddy/oi-gate.caddy") < code.index("(oi_app) {")
    assert not re.search(r"oi_gate=[0-9a-f]{16,}", text)
    app = _block(text, "(oi_app) {")
    assert app[:5] == ["import oi_common", "@signer_calls path /api/orders/prepared /api/orders/agent/register",
                       "handle @signer_calls {", "reverse_proxy 127.0.0.1:{args[0]}", "}"]
    assert app[5:9] == ["import oi_gate_passed", "handle @oi_gate_passed {", "reverse_proxy 127.0.0.1:{args[0]}", "}"]
    assert app[9] == "handle {" and app.count("handle {") == 1
    route = _block(text, "route {")
    assert route == ["basic_auth {", "import /etc/caddy/oi-gate.users", "}", "import oi_gate_set",
                     "reverse_proxy 127.0.0.1:{args[0]}"]
    #: THE COOKIE SET IN ONE PLACE ONLY, AND THE PASSWORD ASKED IN ONE PLACE ONLY: both inside that route
    assert "\n".join(code).count("import oi_gate_set") == 1 and "\n".join(code).count("basic_auth") == 1


# -- deploy/public-gate.sh, in a sandbox ---------------------------------------------------------------------------------

FAKE_SYSTEMCTL = r'''#!{py}
import os, sys
d, log = os.environ["FAKE_UNITS"], os.environ["FAKE_LOG"]
args = [a for a in sys.argv[1:] if a != "--quiet"]
open(log, "a").write("systemctl " + " ".join(args) + "\n")
verb, units = args[0], [a for a in args[1:] if a != "--now"]
#: WHETHER THE GATE'S LOCK IS HELD WHEN CADDY RELOADS, said apart from the calls
if verb == "reload" and os.environ.get("FAKE_LOCK_SEEN"):
    held = os.path.isdir(os.path.join(os.environ["OI_GATE_DIR"], ".lock"))
    open(os.environ["FAKE_LOCK_SEEN"], "a").write("held\n" if held else "free\n")
if verb == "reload" and os.environ.get("FAKE_RELOAD_FAIL"):
    sys.exit(1)
#: THE RELOADS AFTER THE FIRST N FAIL
if verb == "reload" and "FAKE_RELOAD_FAIL_AFTER" in os.environ:
    done = sum(1 for x in open(log).read().splitlines() if x.startswith("systemctl reload"))
    sys.exit(1 if done > int(os.environ["FAKE_RELOAD_FAIL_AFTER"]) else 0)
if verb == "is-active":
    p = os.path.join(d, units[0])
    v = open(p).read() if os.path.exists(p) else "active"
    print(v); sys.exit(0 if v == "active" else 3)
'''

FAKE_UFW = r'''#!{py}
import json, os, re, sys
p, log, conf = os.environ["FAKE_UFW"], os.environ["FAKE_LOG"], os.environ["OI_UFW_DEFAULTS"]
s = json.load(open(p)) if os.path.exists(p) else {"active": False, "rules": []}
POLICY = {"deny": "DROP", "allow": "ACCEPT", "reject": "REJECT"}
a = [x for x in sys.argv[1:] if x != "--force"]
open(log, "a").write("ufw " + " ".join(a) + "\n")
if a[0] == "version":
    print("ufw 0.36.2"); sys.exit(0)
if a[:2] == ["show", "added"]:
    print("Added user rules (see 'ufw status' for running firewall):")
    for r in s["rules"]:
        print("ufw allow " + r)
    sys.exit(0)
if a[0] == "status":
    print("Status: " + ("active" if s["active"] else "inactive"))
    if s["active"]:
        for r in s["rules"]:
            print(f"{r:<27}ALLOW       Anywhere")
    sys.exit(0)
if a[0] == "allow" and a[1] not in s["rules"]:
    s["rules"].append(a[1])
if a[0] == "delete" and a[2] in s["rules"]:
    s["rules"].remove(a[2])
if a[0] == "default":
    key = {"incoming": "INPUT", "outgoing": "OUTPUT"}[a[2]]
    text = re.sub(rf'^DEFAULT_{key}_POLICY=.*$', f'DEFAULT_{key}_POLICY="{POLICY[a[1]]}"', open(conf).read(), flags=re.M)
    open(conf, "w").write(text)
if a[0] in ("enable", "disable"):
    s["active"] = a[0] == "enable"
json.dump(s, open(p, "w"))
'''

FAKE_CADDY = r'''#!{py}
import os, sys
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write("caddy " + a[0] + "\n")
if a[0] == "version":
    print("v2.10.0"); sys.exit(0)
if a[0] == "hash-password":
    pw = a[a.index("--plaintext") + 1] if "--plaintext" in a else sys.stdin.read().strip()
    print("$2a$14$" + str(abs(hash(pw)))[:22].ljust(53, "x")); sys.exit(0)
if a[0] == "validate":
    conf = open(a[a.index("--config") + 1]).read()
    sys.exit(int(os.environ.get("FAKE_INVALID", "0")) if "import" in conf else 1)
'''

FAKE_GETENT = r'''#!/bin/sh
case "$1" in
  ahostsv4) [ -n "$FAKE_DNS4" ] && printf '%s STREAM %s\n' "$FAKE_DNS4" "$2" ;;
  ahostsv6) [ -n "$FAKE_DNS6" ] && printf '%s STREAM %s\n' "$FAKE_DNS6" "$2"
            [ -n "$FAKE_DNS4" ] && printf '::ffff:%s STREAM %s\n' "$FAKE_DNS4" "$2" ;;
  group) [ -n "$FAKE_CADDY_GROUP" ] && [ "$2" = caddy ] && echo 'caddy:x:996:' && exit 0; exit 2 ;;
  passwd) exit 2 ;;
esac
exit 0
'''

FAKE_SS = r'''#!/bin/sh
printf 'LISTEN 0 5 127.0.0.1:8787 0.0.0.0:*\nLISTEN 0 5 127.0.0.1:8788 0.0.0.0:*\nLISTEN 0 5 127.0.0.1:8789 0.0.0.0:*\n'
printf 'LISTEN 0 5 127.0.0.1:8790 0.0.0.0:*\nLISTEN 0 5 127.0.0.1:8791 0.0.0.0:*\nLISTEN 0 4096 *:443 *:*\n'
printf 'LISTEN 0 4096 *:80 *:*\nLISTEN 0 128 0.0.0.0:22 0.0.0.0:*\n'
[ -n "$FAKE_EXPOSED" ] && printf 'LISTEN 0 5 0.0.0.0:%s 0.0.0.0:*\n' "$FAKE_EXPOSED"
exit 0
'''

FAKE_CURL = r'''#!{py}
import os, re, sys
a = sys.argv[1:]
url = a[-1]
#: THE PASSWORD AND THE COOKIE COME BY A CONFIGURATION ON STDIN (`-K -`), A FORGED COOKIE BY `-b`
said = sys.stdin.read().splitlines() if "-K" in a else []
authed = 'user = "vincent:{pw}"' in said
cookie = a[a.index("-b") + 1] if "-b" in a else next(
    (x.split('"')[1] for x in said if x.startswith("cookie = ")), "")
#: CADDY'S GATE AS ITS CONFIGURATION SAYS: the token of the installed cookie file, given after the password only
gate = os.path.join(os.environ["OI_CADDY_ETC"], "oi-gate.caddy")
token = re.search(r"oi_gate=([0-9a-f]{64});", open(gate).read()) if os.path.exists(gate) else None
token = token.group(1) if token else None
by_cookie = bool(token) and cookie == "oi_gate=" + token
given = ["Set-Cookie: oi_gate=%s; Path=/; Max-Age=2592000; Secure; HttpOnly; SameSite=Lax" % token] if token else []
etc = os.environ["FAKE_ETC"]
public = os.path.exists(os.path.join(etc, "public.env"))
app = "{app}" if public else "http://localhost:8787"
host, _, path = url.split("://", 1)[1].partition("/")
path = "/" + path
status, head, body = 404, [], ""
if host.endswith("openinterests.trade") and not os.path.exists(os.path.join(os.environ["OI_CADDY_ETC"], "oi",
                                                                           "testnet.caddy")):
    print("000", end="") if "-w" in a else None
    sys.exit(7)
if url.startswith("http://") and host.endswith("openinterests.trade"):
    status, head = 308, ["Location: https://" + host + path]
elif host == "{app_host}":
    head = ["Strict-Transport-Security: max-age=31536000", "X-Robots-Tag: noindex, nofollow"]
    if path.startswith("/api/orders/prepared"):
        status = 404
    elif not authed and not by_cookie:
        status, head = 401, head + ['Www-Authenticate: Basic realm="restricted"']
        #: A GATE THAT GIVES ITS COOKIE ON A REFUSAL — always, or while the installed Caddyfile holds a text
        broken = os.environ.get("FAKE_BROKEN_WITH")
        if os.environ.get("FAKE_COOKIE_ON_401") or (broken and broken in open(
                os.path.join(os.environ["OI_CADDY_ETC"], "Caddyfile")).read()):
            head += given
    else:
        head.append("Content-Security-Policy: frame-ancestors 'self'; object-src 'none'")
        if not by_cookie:
            head += given
        status, body = {"/markets/": (200, ""), "/api/account/me": (200, '{"address": null, "chainId": null}')}.get(
            path, (401, ""))
elif host == "{signer_host}":
    status = 200
    head = ["Strict-Transport-Security: max-age=31536000", "X-Robots-Tag: noindex, nofollow",
            "Content-Security-Policy: default-src 'none'; script-src 'self'; connect-src " + os.environ.get(
                "FAKE_FRAMED", "{app}") + "; frame-ancestors " + os.environ.get("FAKE_FRAMED", "{app}") + "; base-uri 'none'"]
elif host.startswith("127.0.0.1:8791"):
    status = 200
    head = ["Content-Security-Policy: default-src 'none'; frame-ancestors " + app + "; base-uri 'none'"]
elif host.startswith("127.0.0.1:8787"):
    session = os.path.exists(os.path.join(etc, "session.env"))
    status = {"/markets/": 200, "/asset/btc/": 200}.get(path, 401) if session else 200
    body = '{"address": null, "chainId": null}' if path == "/api/account/me" else ""
    if path == "/api/account/me":
        status = 200
if "-D" in a:
    print("HTTP/1.1 %d X\r\n%s\r\n" % (status, "\r\n".join(head)))
elif "-w" in a:
    print(status, end="")
else:
    print(body, end="")
'''.replace("{pw}", PASSWORD).replace("{app}", APP).replace("{app_host}", APP.split("://")[1]).replace(
    "{signer_host}", SIGNER.split("://")[1])

#: the settings check, the only Python the script runs
FAKE_PY = r'''#!/bin/sh
exit "${FAKE_SETTINGS:-0}"
'''

FAKE_IP = r'''#!/bin/sh
printf '2: eth0    inet {ip}/24 brd 203.0.113.255 scope global eth0\n'
'''.replace("{ip}", HERE_IP)

FAKE_SSHD = "#!/bin/sh\necho 'port 22'\n"

#: CHGRP TO A GROUP THIS MACHINE MAY NOT HAVE: said in the calls, its file left as it is (`PATH` of the tests that ask)
FAKE_CHGRP = '#!/bin/sh\necho "chgrp $*" >> "$FAKE_LOG"\n'


@pytest.fixture
def box(tmp_path):
    home = tmp_path / "home"
    (home / "deploy").mkdir(parents=True)
    for f in ("public-gate.sh", "switch-to-session.sh", "openinterests-signer.service"):
        (home / "deploy" / f).write_bytes((DEPLOY / f).read_bytes())
    #: THE CODE THE SETTINGS CHECK RUNS, as it is (`OI_PY` real in the tests that ask for it)
    for d in ("src", "scripts"):
        (home / d).symlink_to(ROOT / d)
    for d in ("gate", "session"):
        (home / "deploy" / d).mkdir()
        for f in (DEPLOY / d).iterdir():
            (home / "deploy" / d / f.name).write_bytes(f.read_bytes())
    (home / ".env").write_text(f"SOMETHING=else\nOI_WEB_PASSWORD={PASSWORD}\n")
    bins = tmp_path / "bin"
    bins.mkdir()
    for name, text in (("systemctl", FAKE_SYSTEMCTL), ("ufw", FAKE_UFW), ("caddy", FAKE_CADDY), ("getent", FAKE_GETENT),
                       ("ss", FAKE_SS), ("curl", FAKE_CURL), ("python", FAKE_PY), ("ip", FAKE_IP), ("sshd", FAKE_SSHD)):
        (bins / name).write_text(text.replace("{py}", sys.executable))
        (bins / name).chmod(0o755)
    (tmp_path / "path").mkdir()
    (tmp_path / "path" / "chgrp").write_text(FAKE_CHGRP)
    (tmp_path / "path" / "chgrp").chmod(0o755)
    etc, caddy = tmp_path / "etc", tmp_path / "caddy"
    etc.mkdir()
    #: SWITCHED: session mode, as the VPS is since 2026-11-19
    (etc / "session.env").write_bytes((SESSION / "session.env").read_bytes())
    caddy.mkdir()
    (caddy / "Caddyfile").write_text("old.sslip.io {\n\tfile_server\n}\n")
    (tmp_path / "ufw.conf").write_text('IPV6=yes\nDEFAULT_INPUT_POLICY="DROP"\nDEFAULT_OUTPUT_POLICY="ACCEPT"\n')
    units = tmp_path / "units"
    units.mkdir()
    #: NO TRADER, as the switch leaves it
    for u in ("openinterests-momentum-trader.service", "openinterests-momentum-watch.timer"):
        (units / u).write_text("inactive")
    env = {**os.environ, "OI_HOME": str(home), "OI_ETC": str(etc), "OI_SYSTEMD": str(tmp_path / "systemd"),
           "OI_CADDY_ETC": str(caddy), "OI_GATE_DIR": str(tmp_path / "backups"), "OI_SWITCH_DIR": str(tmp_path / "sw"),
           "SYSTEMCTL": str(bins / "systemctl"), "CURL": str(bins / "curl"), "CADDY": str(bins / "caddy"),
           "UFW": str(bins / "ufw"), "GETENT": str(bins / "getent"), "SS": str(bins / "ss"), "IP_CMD": str(bins / "ip"),
           "SSHD": str(bins / "sshd"), "OI_PY": str(bins / "python"), "OI_GATE_SETTLE_S": "0",
           "OI_SWITCH_SETTLE_S": "0", "FAKE_UNITS": str(units), "FAKE_LOG": str(tmp_path / "calls.log"),
           "FAKE_UFW": str(tmp_path / "ufw.json"),
           "OI_UFW_DEFAULTS": str(tmp_path / "ufw.conf"), "OI_CADDY_LOG": str(tmp_path / "log"), "FAKE_ETC": str(etc), "FAKE_DNS4": HERE_IP}

    class Box:
        path, log = tmp_path, tmp_path / "calls.log"

        def run(self, verb, **more):
            return subprocess.run(["bash", str(home / "deploy" / "public-gate.sh"), verb], env={**env, **more},
                                  capture_output=True, text=True)

        def switch(self, verb, **more):
            return subprocess.run(["bash", str(home / "deploy" / "switch-to-session.sh"), verb], env={**env, **more},
                                  capture_output=True, text=True)

        def calls(self):
            return self.log.read_text().splitlines() if self.log.exists() else []

        def changes(self):
            return [c for c in self.calls() if not re.match(r"(systemctl is-active|ufw (status|version|show)|caddy "
                                                             r"(version|validate|hash-password))", c)]

        def ufw(self):
            import json
            p = tmp_path / "ufw.json"
            got = json.loads(p.read_text()) if p.exists() else {"active": False, "rules": []}
            conf = (tmp_path / "ufw.conf").read_text()
            for k, key in (("incoming", "INPUT"), ("outgoing", "OUTPUT")):
                got[k] = re.search(rf'^DEFAULT_{key}_POLICY="(\w+)"', conf, re.M).group(1)
            return got
    return Box()


def _installed(box):
    p = box.path
    return sorted(str(f.relative_to(p)) for d in ("etc", "systemd", "caddy") if (p / d).exists()
                  for f in (p / d).rglob("*") if f.is_file())


GATE_FILES = [
    "caddy/Caddyfile", "caddy/oi-gate.caddy", "caddy/oi-gate.users", "caddy/oi/testnet.caddy", "etc/public.env", "etc/session.env",
    "systemd/openinterests-approval.service.d/zz-oi-public.conf",
    "systemd/openinterests-dashboard.service.d/zz-oi-public.conf",
    "systemd/openinterests-signer.service.d/zz-oi-public.conf",
    "systemd/openinterests-strategy-editor.service.d/zz-oi-public.conf"]


def test_prepare_reads_everything_and_changes_nothing(box):
    done = box.run("prepare")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "testnet.openinterests.trade" in done.stdout and "sign-testnet.openinterests.trade" in done.stdout
    assert box.changes() == [] and _installed(box) == ["caddy/Caddyfile", "etc/session.env"]


@pytest.mark.parametrize("more, why", [
    ({"FAKE_DNS4": ""}, "does not resolve"),
    ({"FAKE_DNS4": "104.21.3.4"}, "not this machine"),                 # proxied (orange cloud), or another machine
    ({"FAKE_DNS6": "2001:db8::1"}, "AAAA"),                           # this VPS's IPv6 does not route
    ({"FAKE_SETTINGS": "1"}, "settings"),
    ({"FAKE_INVALID": "1"}, "caddy"),
])
def test_apply_refused_by_a_precondition_changes_nothing(box, more, why):
    done = box.run("apply", **more)
    assert done.returncode == 1 and "nothing changed" in done.stderr, done.stdout + done.stderr
    assert why in done.stdout
    assert box.changes() == [] and _installed(box) == ["caddy/Caddyfile", "etc/session.env"]


def test_the_settings_check_runs_the_code_s_own_and_refuses_a_signer_on_the_app_s_host(box):
    """The script's check is the code's (`switch_preflight.check_settings`), run by a real Python: a signer on the app's
    own host (M3) is refused in its words, and nothing changes."""
    done = box.run("prepare", OI_PY=sys.executable)
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"ok       settings: session, no trader; app {APP}, signer {SIGNER} on 127.0.0.1:8791" in done.stdout
    public = box.path / "home" / "deploy" / "gate" / "public.env"
    public.write_text(public.read_text().replace(SIGNER, "https://testnet.openinterests.trade:8443"))
    done = box.run("apply", OI_PY=sys.executable)
    assert done.returncode == 1 and "REFUSED  settings: OI_SIGNER_ORIGIN=" in done.stdout
    assert box.changes() == []


def test_apply_refused_before_the_switch_or_without_the_august_password(box):
    (box.path / "etc" / "session.env").unlink()
    done = box.run("apply")
    assert done.returncode == 1 and "session mode" in done.stdout
    (box.path / "etc" / "session.env").write_bytes((SESSION / "session.env").read_bytes())
    (box.path / "home" / ".env").write_text("SOMETHING=else\n")
    done = box.run("apply")
    assert done.returncode == 1 and "OI_WEB_PASSWORD" in done.stdout and box.changes() == []


def test_apply_installs_the_gate_opens_ssh_before_the_firewall_and_restarts(box):
    done = box.run("apply")
    assert done.returncode == 0, done.stdout + done.stderr
    assert _installed(box) == GATE_FILES
    calls = box.changes()
    assert calls.index("ufw allow 22/tcp") < calls.index("ufw allow 80/tcp") < calls.index("ufw enable")
    assert calls.index("ufw allow 443/tcp") < calls.index("ufw enable")
    assert calls.index("systemctl daemon-reload") < calls.index("systemctl restart openinterests-approval.service")
    assert "systemctl reload caddy" in calls
    assert box.ufw() == {"active": True, "rules": ["22/tcp", "80/tcp", "443/tcp"], "incoming": "DROP",
                         "outgoing": "ACCEPT"}
    #: CADDY CREATES ITS OWN LOG, AS ITS OWN USER: root makes the folder only, never a file inside it
    assert (box.path / "log").is_dir() and not (box.path / "log" / "openinterests.log").exists()
    assert (box.path / "backups" / "Caddyfile.before").read_text().startswith("old.sslip.io")
    #: twice: refused
    again = box.run("apply")
    assert again.returncode == 1 and "already applied" in again.stderr


def test_a_link_planted_at_caddy_s_log_is_neither_followed_nor_given_away(box):
    """Security review of 905acf13: root never touches nor chowns a file in a folder Caddy can write — a link planted at
    the log's path would hand its target to Caddy's user. The link stays a link, its target untouched; a folder that is
    itself a link refuses the gate before anything changes."""
    target = box.path / "precious"
    target.write_text("root's own\n")
    before = target.stat()
    (box.path / "log").mkdir()
    (box.path / "log" / "openinterests.log").symlink_to(target)
    assert box.run("apply").returncode == 0
    assert (box.path / "log" / "openinterests.log").is_symlink()
    after = target.stat()
    assert target.read_text() == "root's own\n" and (after.st_mtime_ns, after.st_uid) == (before.st_mtime_ns, before.st_uid)
    assert not [c for c in box.calls() if "chown" in c]


def test_a_log_folder_that_is_a_link_refuses_the_gate(box):
    (box.path / "elsewhere").mkdir()
    (box.path / "log").symlink_to(box.path / "elsewhere")
    done = box.run("apply")
    assert done.returncode == 1 and "is a link" in done.stdout and box.changes() == []


def test_the_password_is_never_written_out_nor_put_in_a_file_but_its_hash(box):
    done = box.run("apply")
    assert done.returncode == 0
    check = box.run("check")
    for out in (done.stdout, done.stderr, check.stdout, check.stderr, box.log.read_text()):
        assert PASSWORD not in out
    users = (box.path / "caddy" / "oi-gate.users").read_text()
    assert users.startswith("vincent $2a$14$") and PASSWORD not in users
    assert stat.S_IMODE((box.path / "caddy" / "oi-gate.users").stat().st_mode) == 0o600
    for f in GATE_FILES:
        assert PASSWORD not in (box.path / f).read_text()


def test_apply_puts_the_previous_caddyfile_back_when_the_installed_one_does_not_validate(box):
    """The staged copy validates; the installed one may not (another Caddy file, a path): the previous configuration is
    put back and nothing else installed."""
    marker = box.path / "fail-second"

    def run_with_second_validation_failing():
        text = (box.path / "bin" / "caddy").read_text().replace(
            'if a[0] == "validate":',
            f'if a[0] == "validate" and "/oi-stage" not in a[a.index("--config") + 1] and os.path.exists("{marker}"):\n'
            '    sys.exit(1)\nif a[0] == "validate":')
        (box.path / "bin" / "caddy").write_text(text)
        marker.write_text("")
        return box.run("apply")
    done = run_with_second_validation_failing()
    assert done.returncode == 1 and "does not validate" in done.stderr
    assert _installed(box) == ["caddy/Caddyfile", "etc/session.env"]
    assert (box.path / "caddy" / "Caddyfile").read_text().startswith("old.sslip.io")
    assert not box.ufw()["active"]


def test_check_reads_the_served_gate(box):
    assert box.run("apply").returncode == 0
    done = box.run("check")
    assert done.returncode == 0, done.stdout + done.stderr
    for said in ("401 without the password", "markets/ 200", "signer framed by " + APP, "308",
                 "prepared 404 without the password"):
        assert said in done.stdout


@pytest.mark.parametrize("more", [{"FAKE_FRAMED": "http://localhost:8787"}, {"FAKE_EXPOSED": "8788"}])
def test_check_fails_on_a_signer_framed_by_another_origin_or_a_port_exposed(box, more):
    assert box.run("apply").returncode == 0
    done = box.run("check", **more)
    assert done.returncode == 1


def test_rollback_puts_the_tunnel_s_origins_the_caddyfile_and_the_firewall_back(box):
    assert box.run("apply").returncode == 0
    done = box.run("rollback")
    assert done.returncode == 0, done.stdout + done.stderr
    assert _installed(box) == ["caddy/Caddyfile", "etc/session.env"]
    assert (box.path / "caddy" / "Caddyfile").read_text().startswith("old.sslip.io")
    assert box.ufw() == {"active": False, "rules": ["22/tcp"], "incoming": "DROP", "outgoing": "ACCEPT"}
    assert "no longer served" in done.stdout
    #: the switch's own check, on the tunnel's origins again
    assert "frame-ancestors http://localhost:8787" in done.stdout
    assert box.run("rollback").returncode == 1


def test_rollback_on_a_firewall_already_on_removes_only_what_the_gate_added_and_restores_both_defaults(box):
    """Codex review of fce0f6c1: both defaults are put back, whatever ufw's state was."""
    import json
    (box.path / "ufw.json").write_text(json.dumps({"active": True, "rules": ["22/tcp", "443/tcp"]}))
    (box.path / "ufw.conf").write_text('DEFAULT_INPUT_POLICY="ACCEPT"\nDEFAULT_OUTPUT_POLICY="DROP"\n')
    assert box.run("apply").returncode == 0
    assert (box.ufw()["incoming"], box.ufw()["outgoing"]) == ("DROP", "ACCEPT")
    assert box.run("rollback").returncode == 0
    assert box.ufw() == {"active": True, "rules": ["22/tcp", "443/tcp"], "incoming": "ACCEPT", "outgoing": "DROP"}


def test_rollback_stops_caddy_when_it_had_no_configuration_and_refuses_a_reload_that_fails(box):
    """Codex review of fce0f6c1: Caddy is never left serving the gate from memory."""
    (box.path / "caddy" / "Caddyfile").unlink()
    assert box.run("apply").returncode == 0
    done = box.run("rollback")
    assert done.returncode == 0 and "systemctl stop caddy" in box.calls()
    assert not (box.path / "caddy" / "Caddyfile").exists()
    (box.path / "caddy" / "Caddyfile").write_text("old.sslip.io {\n\tfile_server\n}\n")
    assert box.run("apply").returncode == 0
    done = box.run("rollback", FAKE_RELOAD_FAIL="1")
    assert done.returncode == 1 and "did not reload" in done.stderr


# -- the gate's cookie --------------------------------------------------------------------------------------------------

def _token(box):
    return re.search(r"oi_gate=([0-9a-f]{64});", (box.path / "caddy" / "oi-gate.caddy").read_text()).group(1)


def test_apply_writes_the_cookie_file_for_caddy_only_with_a_fresh_token_never_printed(box):
    """32 bytes of /dev/urandom, hex, in /etc/caddy/oi-gate.caddy: 640 and group caddy when the group exists (as the
    users file), never in the output, the calls or another installed file."""
    done = box.run("apply", FAKE_CADDY_GROUP="1", PATH=f"{box.path / 'path'}:{os.environ['PATH']}")
    assert done.returncode == 0, done.stdout + done.stderr
    cookie = box.path / "caddy" / "oi-gate.caddy"
    assert stat.S_IMODE(cookie.stat().st_mode) == 0o640 and f"chgrp caddy {cookie}" in box.calls()
    token = _token(box)
    assert re.fullmatch(r"[0-9a-f]{64}", token) and token != "0" * 64
    check = box.run("check")
    assert check.returncode == 0, check.stdout + check.stderr
    assert "the password gives the gate's cookie" in check.stdout and "200 with the gate's cookie" in check.stdout
    for out in (done.stdout, done.stderr, check.stdout, check.stderr, box.log.read_text()):
        assert token not in out
    assert [f for f in GATE_FILES if token in (box.path / f).read_text()] == ["caddy/oi-gate.caddy"]
    #: A NEW GATE, A NEW TOKEN
    assert box.run("rollback").returncode == 0 and box.run("apply").returncode == 0
    assert _token(box) != token


def test_the_cookie_file_s_matcher_takes_the_exact_token_as_its_own_cookie_and_gives_it_secure(box):
    """The two snippets the Caddyfile imports, as `apply` writes them: the matcher anchored on the cookie's own name and
    its whole token (Go's RE2 and Python's `re` agree on this pattern), the cookie HttpOnly, Secure, SameSite=Lax."""
    assert box.run("apply").returncode == 0
    text = (box.path / "caddy" / "oi-gate.caddy").read_text()
    token = _token(box)
    assert _block(text, "(oi_gate_set) {") == [
        f'header Set-Cookie "oi_gate={token}; Path=/; Max-Age=2592000; Secure; HttpOnly; SameSite=Lax"']
    (matcher,) = _block(text, "(oi_gate_passed) {")
    pattern = re.fullmatch(r'@oi_gate_passed header_regexp Cookie "(.+)"', matcher).group(1)
    assert pattern == rf"(^|;\s*)oi_gate={token}(;|$)"
    for cookie in (f"oi_gate={token}", f"a=1; oi_gate={token}", f"oi_gate={token}; b=2", f"a=1;oi_gate={token};b=2"):
        assert re.search(pattern, cookie), cookie
    for cookie in (f"oi_gate={token}0", f"xoi_gate={token}", f"oi_gate={token[:-1]}", f"a=oi_gate={token}",
                   "oi_gate=" + "0" * 64, ""):
        assert not re.search(pattern, cookie), cookie


def test_check_fails_when_a_refusal_gives_the_gate_s_cookie(box):
    assert box.run("apply").returncode == 0
    done = box.run("check", FAKE_COOKIE_ON_401="1")
    assert done.returncode == 1 and "GIVES THE GATE'S COOKIE (anon)" in done.stdout
    assert _token(box) not in done.stdout


def test_rollback_removes_the_cookie_file(box):
    assert box.run("apply").returncode == 0 and (box.path / "caddy" / "oi-gate.caddy").exists()
    assert box.run("rollback").returncode == 0
    assert not (box.path / "caddy" / "oi-gate.caddy").exists()


# -- refresh: an applied gate's Caddy files from the repo ---------------------------------------------------------------

def _previous(box, cookie=True):
    """An applied gate whose Caddy files are older than the repo's — the cookie file absent when the gate was applied
    before it existed. {file: its text}, the files a failed refresh puts back."""
    assert box.run("apply").returncode == 0
    caddy = box.path / "caddy"
    (caddy / "Caddyfile").write_text("# previous\nimport /etc/caddy/oi/*.caddy\n")
    (caddy / "oi" / "testnet.caddy").write_text("# previous site\n")
    if cookie:
        (caddy / "oi-gate.caddy").write_text("# previous\n" + (caddy / "oi-gate.caddy").read_text())
    else:
        (caddy / "oi-gate.caddy").unlink()
    box.log.unlink()
    return {f: (caddy / f).read_text() for f in ("Caddyfile", "oi/testnet.caddy", "oi-gate.caddy") if (caddy / f).exists()}


def _untouched(box):
    """What refresh never touches: the firewall, the units' drop-ins, public.env, the password's hash."""
    files = [f for f in GATE_FILES if not f.startswith("caddy/") or f == "caddy/oi-gate.users"]
    return box.ufw(), {f: (box.path / f).read_bytes() for f in files}


def test_refresh_is_refused_when_the_gate_is_not_applied(box):
    done = box.run("refresh")
    assert done.returncode == 1 and "not applied" in done.stderr
    assert box.changes() == [] and _installed(box) == ["caddy/Caddyfile", "etc/session.env"]
    assert (box.path / "caddy" / "Caddyfile").read_text().startswith("old.sslip.io")


def test_refresh_installs_the_repo_s_files_keeps_the_token_and_touches_nothing_else(box):
    _previous(box)
    token, before = _token(box), _untouched(box)
    done = box.run("refresh")
    assert done.returncode == 0, done.stdout + done.stderr
    caddy = box.path / "caddy"
    assert (caddy / "Caddyfile").read_text() == (PUBLIC / "Caddyfile").read_text()
    assert (caddy / "oi" / "testnet.caddy").read_text() == (PUBLIC / "testnet.caddy").read_text()
    assert _token(box) == token and not (caddy / "oi-gate.caddy").read_text().startswith("# previous")
    assert box.changes() == ["systemctl reload caddy"] and _untouched(box) == before
    assert token not in done.stdout + done.stderr and "refreshed" in done.stdout
    assert not list((box.path / "backups").glob("refresh.*"))


def test_refresh_of_a_gate_applied_before_the_cookie_draws_a_token(box):
    _previous(box, cookie=False)
    done = box.run("refresh")
    assert done.returncode == 0, done.stdout + done.stderr
    assert re.fullmatch(r"[0-9a-f]{64}", _token(box)) and _token(box) not in done.stdout


@pytest.mark.parametrize("cookie", [True, False])
@pytest.mark.parametrize("more, why", [({"FAKE_INVALID": "1"}, "does not validate"),
                                       ({"FAKE_RELOAD_FAIL": "1"}, "did not reload")])
def test_a_refresh_that_fails_puts_the_three_files_back(box, cookie, more, why):
    previous = _previous(box, cookie)
    before = _untouched(box)
    done = box.run("refresh", **more)
    assert done.returncode == 1 and why in done.stderr, done.stdout + done.stderr
    caddy = box.path / "caddy"
    assert {f: (caddy / f).read_text() for f in ("Caddyfile", "oi/testnet.caddy", "oi-gate.caddy")
            if (caddy / f).exists()} == previous
    assert box.changes() == (["systemctl reload caddy"] if "FAKE_RELOAD_FAIL" in more else [])
    assert _untouched(box) == before and not list((box.path / "backups").glob("refresh.*"))


def test_a_refreshed_gate_that_fails_its_check_is_put_back_reloaded_and_checked_again(box):
    """Codex review of c232d5d7: the refreshed configuration validates and reloads, but its served check fails (here, a
    refusal gives the cookie): the previous files are put back, reloaded, checked again — that check passes, the
    snapshot is removed, and the refresh is refused."""
    previous = _previous(box)
    before = _untouched(box)
    done = box.run("refresh", FAKE_BROKEN_WITH="oi_gate_passed")
    assert done.returncode == 1 and "their check passes" in done.stderr, done.stdout + done.stderr
    caddy = box.path / "caddy"
    assert {f: (caddy / f).read_text() for f in previous} == previous
    assert box.changes() == ["systemctl reload caddy", "systemctl reload caddy"] and _untouched(box) == before
    assert not list((box.path / "backups").glob("refresh.*"))


@pytest.mark.parametrize("more, why", [({"FAKE_COOKIE_ON_401": "1"}, "their check fails too"),
                                       ({"FAKE_BROKEN_WITH": "oi_gate_passed", "FAKE_RELOAD_FAIL_AFTER": "1"},
                                        "did not reload them")])
def test_a_put_back_that_does_not_recover_keeps_the_snapshot_and_names_it(box, more, why):
    """The previous files back, but their reload or their check fails as well: the snapshot is kept, named in the
    refusal, holding the previous files."""
    previous = _previous(box)
    done = box.run("refresh", **more)
    assert done.returncode == 1 and why in done.stderr, done.stdout + done.stderr
    (kept,) = (box.path / "backups").glob("refresh.*")
    assert str(kept) in done.stderr
    assert {f: (kept / f.split("/")[-1]).read_text() for f in previous} == previous
    caddy = box.path / "caddy"
    assert {f: (caddy / f).read_text() for f in previous} == previous
    assert box.changes() == ["systemctl reload caddy", "systemctl reload caddy"]


# -- one gate command that changes things at a time ---------------------------------------------------------------------

def _state(box):
    files = {f: (box.path / f).read_bytes() for f in _installed(box)}
    return files, box.ufw()


@pytest.mark.parametrize("verb", ["apply", "refresh", "rollback"])
def test_a_held_lock_refuses_apply_refresh_and_rollback_and_changes_nothing(box, verb):
    """Codex review of 928474f9: two refreshes at once could snapshot each other's unchecked configuration. A command
    that changes the gate while another holds the lock refuses at once, names the lock, and never breaks it."""
    if verb != "apply":
        assert box.run("apply").returncode == 0
        box.log.unlink()
    lock = box.path / "backups" / ".lock"
    lock.mkdir(parents=True)
    before = _state(box)
    done = box.run(verb)
    assert done.returncode == 1 and str(lock) in done.stderr and "remove it by hand" in done.stderr
    assert _state(box) == before and box.changes() == [] and lock.is_dir()


@pytest.mark.parametrize("more", [{}, {"FAKE_RELOAD_FAIL": "1"}])
def test_refresh_holds_the_lock_while_it_works_and_releases_it_after_success_or_refusal(box, more):
    assert box.run("apply").returncode == 0
    seen = box.path / "seen"
    done = box.run("refresh", FAKE_LOCK_SEEN=str(seen), **more)
    assert done.returncode == (1 if more else 0), done.stdout + done.stderr
    assert seen.read_text() == "held\n" and not (box.path / "backups" / ".lock").exists()
    assert box.run("refresh").returncode == 0


def test_the_switch_s_rollback_waits_for_the_gate_s_and_its_check_reads_the_public_origin(box):
    assert box.run("apply").returncode == 0
    (box.path / "sw").mkdir()
    (box.path / "sw" / "before.txt").write_text("trader_enabled=disabled\n")
    done = box.switch("rollback")
    assert done.returncode == 1 and "public-gate.sh rollback" in done.stderr
    assert (box.path / "etc" / "session.env").exists()
    check = box.switch("check")
    assert f"frame-ancestors {APP}" in check.stdout


def test_the_gate_script_is_executable_shell():
    assert (DEPLOY / "public-gate.sh").stat().st_mode & stat.S_IXUSR
    assert subprocess.run(["bash", "-n", str(DEPLOY / "public-gate.sh")]).returncode == 0
