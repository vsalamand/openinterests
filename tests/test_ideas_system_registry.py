"""LOT C2 — THE SYSTEM REGISTRY, APPEND-ONLY, EVERY LINE WITH ITS IDENTITY (framing
`openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §5, lot C2: « rien ne s'efface ; ligne sans
identifiant refusée » ; §6 identity; 03 M9 « Le registre »): each line carries `system_id`, the version (number and
sha256 of its rules file), `setup_id` (null only where the line is about no setup), the mode; a line without them is
refused and nothing of its batch is written; nothing written is ever rewritten nor erased; the file lives where the
daily backup reaches; the registry imports no order, account or execution module, and holds no executed result."""
from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from openinterests.ideas import registry as reg
from openinterests.ideas import system_rules

REPO = Path(__file__).resolve().parents[1]
PKG = REPO / "src" / "openinterests"
SHA = system_rules.PINNED["rdt-swing"][1]
CLOSE = 1_796_000_400_000                                   # a 4h close, the instant the line judges
DAY = 86_400_000


def line(**over):
    base = {"system_id": "rdt-swing", "version": 1, "sha256": SHA, "setup_id": "compression",
            "mode": "relative-strength", "kind": "plan", "close_ms": CLOSE, "instrument": "SOL", "direction": "long"}
    return {k: v for k, v in {**base, **over}.items() if v is not ...}


def test_a_line_with_its_identity_is_appended_and_read_back(tmp_path):
    assert reg.append(tmp_path, [line(), line(kind="market", setup_id=None, instrument="BTC")]) == 2
    got = reg.read(tmp_path, "rdt-swing")
    assert [(g["kind"], g["setup_id"], g["version"], g["sha256"], g["schema"]) for g in got] == [
        ("plan", "compression", 1, SHA, reg.SCHEMA), ("market", None, 1, SHA, reg.SCHEMA)]
    assert reg.path(tmp_path, "rdt-swing") == tmp_path / "system-registry" / "rdt-swing.jsonl"


@pytest.mark.parametrize("field", ["system_id", "version", "sha256", "setup_id", "mode", "kind", "close_ms"])
def test_a_line_without_its_identity_is_refused_and_nothing_of_its_batch_is_written(tmp_path, field):
    with pytest.raises(reg.RegistryRefusal, match=f"without its identity: {field} missing"):
        reg.append(tmp_path, [line(), line(**{field: ...})])
    assert not reg.path(tmp_path, "rdt-swing").exists()


@pytest.mark.parametrize("over, why", [
    ({"system_id": "rdt-swing-2"}, "no released version"),
    ({"version": 2}, "no released version"),
    ({"version": "1"}, "no released version"),
    ({"sha256": "0" * 64}, "is sha256"),
    ({"setup_id": "trendline"}, "not a setup of rdt-swing v1"),
    ({"setup_id": None}, "its setup_id cannot be null"),
    ({"kind": "market"}, "about no setup"),
    ({"mode": "momentum"}, "mode is one of"),
    ({"mode": None}, "mode is one of"),
    ({"close_ms": "2026-11-30T00:00:00Z"}, "close_ms"),
    ({"close_ms": True}, "close_ms"),
    ({"entry": float("nan")}, "plain JSON"),
])
def test_an_identity_that_is_not_the_released_one_is_refused(tmp_path, over, why):
    with pytest.raises(reg.RegistryRefusal, match=why):
        reg.append(tmp_path, [line(**over)])
    assert not reg.path(tmp_path, "rdt-swing").exists()


def test_setup_id_is_null_for_a_market_state_a_setup_for_a_plan_either_for_a_selection(tmp_path):
    for kind in ("plan", "cancel", "signal", "unfilled", "step", "end"):
        reg.append(tmp_path, [line(kind=kind, setup_id="breakout")])
    reg.append(tmp_path, [line(kind="selection", setup_id=None, why="liquid"), line(kind="selection")])
    assert [g["setup_id"] for g in reg.read(tmp_path, "rdt-swing")] == ["breakout"] * 6 + [None, "compression"]


@pytest.mark.parametrize("kind", ["fill", "executed", "order", "position", "trade"])
def test_no_executed_result_shares_the_registry(tmp_path, kind):
    with pytest.raises(reg.RegistryRefusal, match="no registry line is a"):
        reg.append(tmp_path, [line(kind=kind)])


def test_nothing_written_is_rewritten_or_erased(tmp_path):
    old = [line(kind="market", setup_id=None, close_ms=CLOSE - 60 * DAY, instrument="BTC"),
           line(kind="end", close_ms=CLOSE - 45 * DAY, why="target")]
    reg.append(tmp_path, old)
    p = reg.path(tmp_path, "rdt-swing")
    before = p.read_bytes()
    reg.append(tmp_path, [line()])
    with pytest.raises(reg.RegistryRefusal):
        reg.append(tmp_path, [line(), line(setup_id=...)])
    after = p.read_bytes()
    assert after.startswith(before) and after.count(b"\n") == 3
    #: older than the ideas' book keeps an ended idea (30 days), still there
    assert [g["close_ms"] for g in reg.read(tmp_path, "rdt-swing")] == [CLOSE - 60 * DAY, CLOSE - 45 * DAY, CLOSE]


def test_a_line_torn_by_a_crash_stays_as_it_is_and_the_next_one_starts_whole(tmp_path):
    reg.append(tmp_path, [line()])
    p = reg.path(tmp_path, "rdt-swing")
    with p.open("ab") as f:
        f.write(b'{"system_id":"rdt-sw')
    torn = p.read_bytes()
    reg.append(tmp_path, [line(kind="signal")])
    assert p.read_bytes().startswith(torn)
    assert [g["kind"] for g in reg.read(tmp_path, "rdt-swing")] == ["plan", "signal"]


def test_the_module_offers_no_write_but_the_append():
    tree = ast.parse((PKG / "ideas" / "registry.py").read_text())
    public = {n.name for n in tree.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")}
    assert public == {"path", "append", "read"}
    calls = {getattr(n.func, "attr", getattr(n.func, "id", None)) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert not calls & {"unlink", "rmtree", "remove", "replace", "rename", "write_text", "write_bytes", "truncate",
                        "ftruncate"}
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert "O_TRUNC" not in names and "O_APPEND" in names


def test_the_registry_lives_where_the_daily_backup_reaches(tmp_path):
    spec = importlib.util.spec_from_file_location("state_backup", REPO / "scripts" / "machine" / "state_backup.py")
    backup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(backup)
    #: every product service's root, OI_MOMENTUM_DIR, sits under the backed-up state root
    unit = (REPO / "deploy" / "openinterests-strategies-engine.service").read_text()
    assert f"OI_MOMENTUM_DIR={backup.ROOT}/momentum-breakout" in unit
    momentum = tmp_path / "state" / "momentum-breakout"
    reg.append(momentum, [line()])
    rel = reg.path(momentum, "rdt-swing").relative_to(tmp_path / "state").as_posix()
    assert backup.excluded(rel) is None
    manifest = backup.build_archive(tmp_path / "state", tmp_path / "a.tar.gz", now_s=0)
    assert rel in manifest["files"]


def test_the_registry_imports_no_order_account_or_execution_module():
    code = ("import sys; import openinterests.ideas.registry; "
            "print([m for m in sys.modules if m.startswith(('openinterests.orders', 'openinterests.account', "
            "'openinterests.execution', 'openinterests.app'))])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=REPO,
                         env={"PYTHONPATH": f"{REPO / 'src'}", "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]"


def test_no_order_account_or_execution_module_imports_the_registry():
    found = []
    for path in sorted(p for d in ("orders", "account", "execution") for p in (PKG / d).rglob("*.py")):
        for n in ast.walk(ast.parse(path.read_text())):
            names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                     [f"{n.module}.{a.name}" for a in n.names] if isinstance(n, ast.ImportFrom) and n.module else [])
            found += [f"{path.relative_to(PKG)}: {x}" for x in names
                      if x.endswith(("ideas.registry", "ideas.system_rules"))]
    assert found == []


def test_a_line_torn_inside_a_multibyte_character_never_hides_the_others(tmp_path):
    reg.append(tmp_path, [line(why="volume × 1,2")])
    p = reg.path(tmp_path, "rdt-swing")
    assert p.read_bytes().isascii()                          # every character escaped: no byte to tear inside one
    with p.open("ab") as f:
        f.write('{"why":"volume ×'.encode()[:-1])            # a crash in the middle of « × », by any writer
    reg.append(tmp_path, [line(kind="signal")])
    assert [(g["kind"], g.get("why")) for g in reg.read(tmp_path, "rdt-swing")] == [("plan", "volume × 1,2"),
                                                                                  ("signal", None)]


def test_a_value_holding_a_unicode_line_separator_stays_one_line(tmp_path):
    reg.append(tmp_path, [line(why="a b c\x85d")])
    assert [g["why"] for g in reg.read(tmp_path, "rdt-swing")] == ["a b c\x85d"]


def test_a_line_is_written_once_by_its_id_and_a_disagreeing_one_is_refused(tmp_path):
    # lot C4: « une clôture rejouée rend les mêmes lignes » — a line without an id is known by its content's sha256
    assert reg.append(tmp_path, [line(), line()]) == 1
    assert reg.append(tmp_path, [line()]) == 0
    assert reg.read(tmp_path, "rdt-swing")[0]["id"].startswith("sha256:")
    assert reg.append(tmp_path, [line(id="rdt-swing/v1/SOL/compression/1/signal")]) == 1
    assert reg.append(tmp_path, [line(id="rdt-swing/v1/SOL/compression/1/signal")]) == 0
    before = reg.path(tmp_path, "rdt-swing").read_bytes()
    with pytest.raises(reg.RegistryRefusal, match="already written with another content"):
        reg.append(tmp_path, [line(kind="end"), line(id="rdt-swing/v1/SOL/compression/1/signal", why="other")])
    with pytest.raises(reg.RegistryRefusal, match="non-empty string"):
        reg.append(tmp_path, [line(id="")])
    assert reg.path(tmp_path, "rdt-swing").read_bytes() == before


def test_two_writers_replaying_the_same_close_write_it_once(tmp_path, monkeypatch):
    # each reads what is written, then both would append: the registry file's lock makes the second read after the
    # first write
    import threading
    barrier, real = threading.Barrier(2, timeout=1), reg.read

    def slow_read(root, system_id):
        got = real(root, system_id)
        try:
            barrier.wait()                                           # both readers meet here when nothing holds them
        except threading.BrokenBarrierError:
            pass
        return got

    monkeypatch.setattr(reg, "read", slow_read)
    batch = [line(id="rdt-swing/v1/SOL/compression/1/signal"), line(id="rdt-swing/v1/SOL/compression/1/end",
                                                                     kind="end")]
    written = []
    threads = [threading.Thread(target=lambda: written.append(reg.append(tmp_path, batch))) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(written) == [0, 2]
    assert len(real(tmp_path, "rdt-swing")) == 2
