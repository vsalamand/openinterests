"""WHAT MAINNET INSTALLS FROM `deploy/`, AS IT IS WRITTEN (adversarial review M2 of #1640, 2026-12-06): the release's
virtual environment comes from two pinned files, `pip install --no-deps -r deploy/requirements.txt -r
deploy/desk-requirements.txt` (`deploy/mainnet-env.sh`), and the pages render every minute by Testnet's paper timer,
rendered for Mainnet (`deploy/mainnet/units.py`). No test read either before: CI and the full proof install from
`pyproject.toml` and `deploy/probe-requirements.txt`, so a pin changed here reached Mainnet played by nothing.

What these tests hold, each the way it would break an installation:
- every line of the two files is one exact pin, each package once: `--no-deps` installs nothing that is not named;
- the two files share no package: two pins of one package make the install refuse, or install one silently;
- the decisions service's signing libraries are the trader's closure (`deploy/probe-requirements.txt`) less what
  `deploy/requirements.txt` already pins, at the closure's versions (the header of `deploy/desk-requirements.txt`);
- the product's own dependencies (`pyproject.toml`) are pinned for Mainnet, at a version they accept;
- Mainnet's paper timer fires every minute at its tenth second, and starts Mainnet's paper service, never Testnet's."""
from __future__ import annotations

import configparser
import importlib.util
import re
import tomllib
from pathlib import Path

from packaging.requirements import Requirement
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
REQUIREMENTS, DESK, PROBE = "requirements.txt", "desk-requirements.txt", "probe-requirements.txt"
TIMER = "openinterests-paper.timer"
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([0-9][0-9A-Za-z.+!-]*)$")


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pins(file: str) -> dict:
    """{normalized name: version} of a pinned file; a line that is not one exact pin, or a package twice, fails."""
    out = {}
    for n, raw in enumerate((DEPLOY / file).read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        m = PIN.match(line)
        assert m, f"{file}:{n}: not one exact pin: {raw!r}"
        name = _norm(m.group(1))
        assert name not in out, f"{file}:{n}: {name} pinned twice"
        out[name] = m.group(2)
    assert out, f"{file}: no pin"
    return out


def test_mainnet_installs_exactly_these_two_files_without_dependencies():
    """One install line, these two files and nothing else (Opus review of 6b72be80: a third `-r` before `--no-deps`, or a
    second install line, passed the first pattern)."""
    env = (DEPLOY / "mainnet-env.sh").read_text(encoding="utf-8")
    installs = [line.strip() for line in env.splitlines() if re.search(r"\bpip\S*\s+install\b", line)]
    assert installs == ['"$part/.venv/bin/pip" install --quiet --no-compile --no-deps '
                        '-r "$part/deploy/requirements.txt" -r "$part/deploy/desk-requirements.txt"'], installs


def test_each_line_is_one_exact_pin_and_the_two_files_share_no_package():
    venv, desk = _pins(REQUIREMENTS), _pins(DESK)
    assert not set(venv) & set(desk), sorted(set(venv) & set(desk))


def test_the_signing_libraries_are_the_trader_closure_less_the_venv_s_pins():
    venv, desk, probe = _pins(REQUIREMENTS), _pins(DESK), _pins(PROBE)
    assert set(desk) == set(probe) - set(venv), (sorted(set(desk) - set(probe)), sorted(set(probe) - set(venv) - set(desk)))
    assert {n: v for n, v in desk.items() if probe[n] != v} == {}
    #: the closure's other packages, kept at the venv's own versions, are pinned there
    assert set(probe) - set(desk) <= set(venv)


def test_the_product_s_own_dependencies_are_pinned_for_mainnet_at_a_version_they_accept():
    venv = _pins(REQUIREMENTS)
    deps = [Requirement(d) for d in tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"]]
    assert deps
    for r in deps:
        name = _norm(r.name)
        assert name in venv, f"{r.name}: a dependency of pyproject.toml, not installed on Mainnet"
        assert r.specifier.contains(Version(venv[name]), prereleases=True), (r.name, str(r.specifier), venv[name])


def _units():
    spec = importlib.util.spec_from_file_location("mainnet_units_install", DEPLOY / "mainnet" / "units.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _ini(text: str) -> configparser.ConfigParser:
    c = configparser.ConfigParser(strict=False, interpolation=None, comment_prefixes=("#", ";"))
    c.optionxform = str
    c.read_string(text)
    return c


def test_mainnet_s_paper_timer_fires_every_minute_at_its_tenth_second_and_starts_mainnet_s_paper_service():
    u = _units()
    rendered = u.units(DEPLOY)
    timer, service = u.name(TIMER), u.name("openinterests-paper.service")
    assert (timer, service) == ("openinterests-mainnet-paper.timer", "openinterests-mainnet-paper.service")
    assert timer in rendered and service in rendered
    c = _ini(rendered[timer])
    assert c.sections() == ["Unit", "Timer", "Install"]
    assert c["Unit"]["Description"].startswith("OpenInterests Mainnet - ")
    t = dict(c["Timer"])
    #: no `Unit=`: systemd starts the service of the timer's own name, Mainnet's
    assert t == {"OnCalendar": "*:*:10", "AccuracySec": "1s", "Persistent": "false"}, t
    assert dict(c["Install"]) == {"WantedBy": "timers.target"}
    assert rendered[timer] == u.render(TIMER, (DEPLOY / TIMER).read_text(encoding="utf-8"))
