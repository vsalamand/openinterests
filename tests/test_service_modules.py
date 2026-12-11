"""EACH SERVICE, THE MODULES IT REACHES — pinned before any file moves (beta Mainnet mandate, rev. 3, §10.3 step 1).

The code is to be reorganized by moves (§10.3, steps 2 to 5). A move is mechanical only if every service still
reaches the same modules under their new names: this test pins, per unit of `deploy/`, the scripts its ExecStart
runs and every module of the `openinterests` package their imports can reach (imports inside functions included,
no module cut). A move changes the pin in the same commit, and the diff shows, service by service, what moved; a
module that leaves or joins a service's reach without a move is a change of behaviour, said here.

Regenerate after a deliberate change: OI_SERVICE_MODULES=write <the fast suite or this file>."""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path

from openinterests.execution import campaign

PIN = Path(__file__).with_name("service_modules.json")
#: AN INVENTORY TEST: it reads every unit and every module, so every local control plays it (framing 91, lot 3)
PLAYED_BY_EVERY_CONTROL = True


def _reach(base: Path, roots: list) -> list:
    seen, todo = set(), list(roots)
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                todo += campaign._imported(f, node, base)
    return sorted(str(p.relative_to(base)) for p in seen if p.is_relative_to(base))


def service_modules(repo: Path) -> dict:
    base = repo / "src" / "openinterests"
    out = {}
    for unit in sorted((repo / "deploy").glob("*.service")):
        scripts = sorted(campaign._scripts_of(unit.read_text(encoding="utf-8")))
        absent = [s for s in scripts if not (repo / s).is_file()]
        assert not absent, f"{unit.name} runs {absent}, absent"
        out[unit.name] = {"scripts": scripts, "modules": _reach(base, [repo / s for s in scripts])}
    return out


def test_each_service_reaches_the_modules_pinned():
    now = service_modules(campaign._REPO)
    if os.environ.get("OI_SERVICE_MODULES") == "write":
        PIN.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    pinned = json.loads(PIN.read_text(encoding="utf-8"))
    changed = {u: {"left": sorted(set(pinned.get(u, {}).get("modules", [])) - set(v["modules"])),
                   "joined": sorted(set(v["modules"]) - set(pinned.get(u, {}).get("modules", [])))}
               for u, v in now.items() if pinned.get(u) != v}
    gone = sorted(set(pinned) - set(now))
    assert not changed and not gone, (
        f"the services' reach changed — a move updates {PIN.name} in the same commit "
        f"(OI_SERVICE_MODULES=write): {changed} {gone}")

