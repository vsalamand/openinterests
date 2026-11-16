"""THE ACCOUNT'S FILES LIVE UNDER ITS ADDRESS (beta Mainnet mandate rev. 3, §4.1; plan A2, lot L2).

Every personal file — the Profile that sizes an order, the manual trades the trader admits, their events, the follows,
the account's history — lived at one bare root: two accounts wrote one `profile.json`. Now each lives under
`<root>/<network>/accounts/<address>/`, the account named by the request, the render or the process; none named reaches
none. The move is one command run with the writers stopped, by renaming (a reader left on the bare path finds nothing,
never a stale file), reversible byte for byte, and refused while both layouts hold data — every start is refused
while the bare layout holds any."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import re
import tokenize
from contextlib import redirect_stderr
from pathlib import Path

import pytest

from openinterests.research import manual, recommendations as recs
from openinterests.research.momentum_breakout import account_files as af, account_history, columns, profile, trader
from openinterests.research.momentum_breakout import trades
from openinterests.research.strategies import store

pytestmark = pytest.mark.real_account
REPO = Path(__file__).resolve().parents[1]
A, B = "0x" + "a1" * 20, "0x" + "b2" * 20
NOW = 1_793_000_000_000


def _script(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / "machine" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tree(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _manual(root, coin="AVAX"):
    return manual.create(root, coin=coin, direction="long", entry={"kind": "limit", "price": "100"}, stop="99",
                         target="101", now_ms=NOW)


# -- two accounts, two Profiles -------------------------------------------------------------------------------------

def test_two_accounts_write_two_profiles_each_sized_on_its_own(tmp_path):
    with af.account(A):
        profile.write_profile(tmp_path, "1000", at_ms=NOW)
    with af.account(B):
        profile.write_profile(tmp_path, "50", at_ms=NOW)
    with af.account(A):
        assert profile.allocated(tmp_path)["amount"] == "1000"
    with af.account(B.upper().replace("0X", "0x")):                     # one address, whatever its case
        assert profile.allocated(tmp_path)["amount"] == "50"
    #: THE FOLDER'S OWN NAME, lower-cased — not the disk's answer: this Mac's disk ignores case, the VPS's does not
    assert af.account_root(tmp_path, B.upper().replace("0X", "0x")).name == B
    assert not (tmp_path / "profile.json").exists()
    assert (tmp_path / "testnet" / "accounts" / A / "profile.json").exists()


def test_no_account_named_reaches_no_personal_file(tmp_path):
    """UNKNOWN IS NEVER EMPTY: no account, no Profile read (no size, no order) and nothing written anywhere."""
    with af.account(A):
        profile.write_profile(tmp_path, "1000", at_ms=NOW)
    before = _tree(tmp_path)
    assert profile.read_profile(tmp_path) is None and profile.allocated(tmp_path) is None
    for write in (lambda: profile.write_profile(tmp_path, "5", at_ms=NOW), lambda: _manual(tmp_path),
                  lambda: recs.note(tmp_path, "x", {"kind": "filled"})):
        with pytest.raises(af.NoAccount):
            write()
    assert _tree(tmp_path) == before


def test_every_personal_file_resolves_under_the_account_never_at_the_bare_root(tmp_path):
    """Exercised: each writer of a personal file, as the processes call it with their bare root."""
    with af.account(A):
        profile.write_risk(tmp_path, "pct", "1", at_ms=NOW)
        columns.save_scope(tmp_path, {"tf": "4h", "types": [], "where": []}, at_ms=NOW)
        m = _manual(tmp_path)
        manual.save_draft(tmp_path, "BTC", {"direction": "long"}, now_ms=NOW)
        recs.revoke(tmp_path, m["id"], at_ms=NOW)
        store._following_write(tmp_path, {"x"}, "2026-11-16T00:00:00Z")
        trades.fills(tmp_path, A, [{"event": "ack", "cloid": "c", "oid": 1}, {"event": "fill", "cloid": "c"}],
                     read=lambda a: [{"oid": 1, "px": "1"}])
        account_history.portfolio(tmp_path, "testnet", A, now_ms=NOW, read=lambda b: 1 / 0)
        assert trader.admissible(tmp_path, {"origin": "manual", "plan_id": m["id"]}) == trader.MANUAL_CANCELLED
    names = {Path(new).name for old, new in af.MOVES if "*" not in old} | {"drafts", f"{m['id']}{recs.EVENTS}"}
    mine = tmp_path / "testnet" / "accounts" / A
    found = [p for p in tmp_path.rglob("*") if p.name in names]
    assert found and all(p.is_relative_to(mine) for p in found), [str(p) for p in found if not p.is_relative_to(mine)]


#: THE DEFINITIONS OF THE PERSONAL FILES' NAMES: no other line of the code names one, so none is joined to a bare root
DEFINED = {*{("research/momentum_breakout/profile.py", n) for n in ("PROFILE", "LOCK")},
           ("research/strategies/store.py", "FOLLOWING"), ("research/momentum_breakout/idea_list.py", "FOLLOWING_FILE"),
           ("research/recommendations.py", "EVENTS"),
           *{("research/momentum_breakout/trades.py", n) for n in ("FILLS_FILE", "FUNDING_FILE", "MARGIN_FILE")},
           *{("research/momentum_breakout/account_history.py", n)
             for n in ("PORTFOLIO_FILE", "LEDGER_FILE", "FILLS_FILE", "SPOT_FILE")}}
PERSONAL = re.compile(r"""^["'](profile\.json(\.lock)?|profile-account\.json|following\.json|markets-states\.json|"""
                      r"""web-(fills|funding|margin|portfolio|ledger|account-fills|spot)\.json|\.events\.jsonl)["']$""")
BARE = re.compile(r"Path\((root|self\.root|[\w.]*_momentum)\)\s*/\s*(\w+\.)?(PROFILE|LOCK|FOLLOWING|MARKET_STATES|"
                  r"FILLS_FILE|FUNDING_FILE|MARGIN_FILE|PORTFOLIO_FILE|LEDGER_FILE|SPOT_FILE|DIR / (recs\.)?MANUAL)\b"
                  r"|Path\(root\)\.joinpath\(\*FOLLOWING_FILE")


def test_no_line_of_the_code_builds_a_personal_file_at_the_bare_root():
    """Read: a personal file's name is written once, where it is defined, and no path joins one to a bare root."""
    src, out = REPO / "src" / "openinterests", []
    for path in sorted([*src.rglob("*.py"), *(REPO / "scripts" / "machine").glob("*.py")]):
        rel = str(path.relative_to(src)) if path.is_relative_to(src) else str(path.relative_to(REPO))
        if rel.endswith("account_files.py"):
            continue
        text = path.read_text(encoding="utf-8")
        out += [f"{rel}:{n}" for n, line in enumerate(text.splitlines(), 1) if BARE.search(line)]
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.STRING and PERSONAL.match(tok.string):
                name = tok.line.split("=")[0].strip()
                if (rel, name) not in DEFINED and rel != "scripts/machine/state_backup.py":
                    out.append(f"{rel}:{tok.start[0]} {tok.string}")
    assert out == []


# -- the migration --------------------------------------------------------------------------------------------------

def _bare_layout(root: Path) -> dict:
    """Vincent's Testnet as it stands before the move: every personal file at the bare root, and common files beside."""
    files = {"profile.json": '{"allocated_usd": "1000", "allocated_at": "2026-11-01T00:00:00.000Z"}',
             "profile.json.lock": "", "markets-states.json": '{"words": {}}', "web-fills.json": "{}",
             "web-funding.json": '{"rows": []}', "web-margin.json": "{}", "strategies/following.json": '{"following": []}',
             "recommendations/manual/m-1.json": json.dumps({"id": "m-1", "origin": "manual", "instrument": "AVAX"}),
             "recommendations/manual/drafts/BTC.json": '{"coin": "BTC"}', "recommendations/m-1.events.jsonl": "{}\n",
             "testnet/web-portfolio.json": "{}", "testnet/web-funding.json": '{"rows": [1]}',
             #: COMMON, OR THE TRADER'S: they never move
             "recommendations/ttttt--INJ.json": "{}", "positioning.json": "{}", "testnet/state.json": json.dumps(
                 {"account": A}), "testnet/journal.jsonl": "{}\n", "strategies/activations.jsonl": "{}\n"}
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    return _tree(root)


@pytest.fixture
def m(tmp_path):
    root = tmp_path / "momentum-breakout"
    return _script("migrate_account_files"), root, _bare_layout(root)


def test_the_move_renames_each_personal_file_under_the_account_and_backs_it_up_outside(m):
    mig, root, before = m
    done = mig.forward(root, "testnet", now_s=0)
    mine = root / "testnet" / "accounts" / A
    assert sorted(str(new.relative_to(mine)) for _old, new in done) == sorted(
        ["profile.json", "profile.json.lock", "markets-states.json", "web-fills.json", "web-funding.json",
         "web-margin.json", "strategies/following.json", "recommendations/manual", "recommendations/m-1.events.jsonl",
         "web-portfolio.json", "portfolio/web-funding.json"])
    after = _tree(root)
    assert {k for k in after if not k.startswith("testnet/accounts/")} == {
        "recommendations/ttttt--INJ.json", "positioning.json", "testnet/state.json", "testnet/journal.jsonl",
        "strategies/activations.jsonl"}
    assert sorted(after.values()) == sorted(before.values())                    # renamed, never rewritten
    assert _tree(root.parent / "account-migration" / "19700101T000000Z") == {
        k: v for k, v in before.items() if k in {str(old.relative_to(root)) for old, _ in done}
        or k.startswith("recommendations/manual/")}
    #: A READER LEFT ON THE BARE PATH FINDS NOTHING — the trader's own admission reads the moved record
    assert not (root / "profile.json").exists() and not (root / "recommendations" / "manual").exists()
    with af.account(A):
        assert trader.admissible(root, {"origin": "manual", "plan_id": "m-1"}) is None
        assert profile.allocated(root)["amount"] == "1000"
    with af.account(B):
        assert trader.admissible(root, {"origin": "manual", "plan_id": "m-1"}) == trader.MANUAL_CANCELLED
        assert profile.allocated(root) is None


def test_the_move_run_twice_changes_nothing(m):
    mig, root, _before = m
    mig.forward(root, "testnet", now_s=0)
    once = _tree(root.parent)
    assert mig.forward(root, "testnet", now_s=60) == [] and _tree(root.parent) == once
    assert mig.main(["forward", "--root", str(root)]) == 0 and _tree(root.parent) == once


def test_the_reverse_gives_back_every_file_byte_for_byte_and_keeps_a_write_made_after(m):
    mig, root, before = m
    mig.forward(root, "testnet", now_s=0)
    assert _tree(root) != before
    assert mig.reverse(root, "testnet") and _tree(root) == before
    assert not (root / "testnet" / "accounts" / A).exists()
    mig.forward(root, "testnet", now_s=60)
    with af.account(A):
        profile.write_profile(root, "2000", at_ms=NOW)                        # a write after the move
    mig.reverse(root, "testnet")
    assert json.loads((root / "profile.json").read_text())["allocated_usd"] == "2000"   # never the backup's


def test_both_layouts_holding_data_refuse_the_move_its_reverse_and_every_start(m, monkeypatch):
    mig, root, before = m
    with af.account(A):
        profile.write_profile(root, "7", at_ms=NOW)                           # a new writer ran before the move
    both = _tree(root)
    for way in (lambda: mig.forward(root, "testnet", now_s=0), lambda: mig.reverse(root, "testnet")):
        with pytest.raises(mig.Refused, match="layout"):
            way()
    assert _tree(root) == both and not (root.parent / "account-migration").exists()
    with pytest.raises(af.BareLayout, match="migrate_account_files"):
        af.refuse_bare_layout(root)
    #: THE TRADER REFUSES TO START, SAYING WHY
    script = _script("momentum_trader")
    env = {"OI_MOMENTUM_DIR": str(root), "OI_APPROVAL_DIR": str(root), "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1",
           "HL_ACCOUNT_ADDRESS": A, "OI_NETWORK": "testnet"}
    monkeypatch.setattr(script, "build", lambda environ: object())
    err = io.StringIO()
    with redirect_stderr(err):
        assert script.main(env) == 2
    assert "refused" in err.getvalue() and "bare root" in err.getvalue()


def test_a_forgotten_move_refuses_every_start_and_the_move_then_opens_it(m):
    """The bare layout alone: a process started would read an empty Profile and write the account's first files —
    after which the move would meet both layouts. It refuses; once moved, it starts."""
    mig, root, _before = m
    with pytest.raises(af.BareLayout, match="bare root"):
        with af.acting(root):
            pytest.fail("no process runs on the bare layout")
    mig.forward(root, "testnet", now_s=0)
    with af.acting(root):
        assert af.named() == A and profile.allocated(root)["amount"] == "1000"


def test_the_trader_names_its_key_s_account_for_every_cycle(tmp_path, monkeypatch):
    script = _script("momentum_trader")
    seen = []

    class Trader:
        def open_campaign(self):
            seen.append(af.named())
            return {"open": False, "why": "test"}

        def cycle(self):
            seen.append(af.named())
            raise KeyboardInterrupt

        def close(self):
            pass
    monkeypatch.setattr(script, "build", lambda environ: Trader())
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_APPROVAL_DIR": str(tmp_path), "OI_TG_TOKEN_AGENT": "t",
           "OI_TG_CHAT_AGENT": "1", "HL_ACCOUNT_ADDRESS": A, "OI_NETWORK": "testnet"}
    with pytest.raises(KeyboardInterrupt):
        script.main(env)
    assert seen == [A, A] and af.named() is None


# -- an interrupted move: its manifest resumes it or rolls it back ---------------------------------------------------

class Cut(Exception):
    """The k-th rename fails: the machine stopped there."""


def _cut_at(monkeypatch, mig, k):
    done, real = [], mig._rename

    def rename(old, new):
        if len(done) + 1 == k:
            raise Cut(k)
        done.append(old)
        real(old, new)
    monkeypatch.setattr(mig, "_rename", rename)
    return lambda: monkeypatch.setattr(mig, "_rename", real)


N_MOVES = 11                                         # the personal entries of `_bare_layout`


@pytest.mark.parametrize("way", ["forward", "reverse"])
def test_a_move_cut_after_any_rename_resumes_or_rolls_back_byte_for_byte(tmp_path, monkeypatch, way):
    mig = _script("migrate_account_files")
    for k in range(1, N_MOVES + 1):
        for finish in ("forward", "reverse"):
            root = tmp_path / f"{k}-{finish}" / "momentum-breakout"
            original = _bare_layout(root)
            if way == "reverse":
                mig.forward(root, "testnet", now_s=0)
            start = _tree(root)
            heal = _cut_at(monkeypatch, mig, k)
            with pytest.raises(Cut):
                getattr(mig, way)(root, "testnet", now_s=0)
            heal()
            assert af.pending(root).is_file() and (k == 1 or _tree(root) != start)
            with pytest.raises(af.BareLayout, match="interrupted"):           # no process starts on half a move
                af.refuse_bare_layout(root)
            getattr(mig, finish)(root, "testnet", now_s=60)
            assert not af.pending(root).exists()
            if finish == "reverse":
                assert _tree(root) == original, (k, way)
            else:
                assert not af.bare(root) and sorted(_tree(root).values()) == sorted(original.values()), (k, way)
                af.refuse_bare_layout(root)                                   # the services start again


def test_an_interrupted_move_still_refuses_data_it_did_not_plan(tmp_path, monkeypatch):
    mig = _script("migrate_account_files")
    root = tmp_path / "momentum-breakout"
    _bare_layout(root)
    heal = _cut_at(monkeypatch, mig, 4)
    with pytest.raises(Cut):
        mig.forward(root, "testnet", now_s=0)
    heal()
    (root / "testnet" / "web-spot.json").write_text("{}")                     # an old writer ran after the cut
    cut = _tree(root)
    for way in ("forward", "reverse"):
        with pytest.raises(mig.Refused, match="not in the interrupted move"):
            getattr(mig, way)(root, "testnet", now_s=60)
    assert _tree(root) == cut and af.pending(root).is_file()


def _mutate_after_cut(root, how):
    mine = af.account_root(root, A)
    if how == "changed":
        (mine / "profile.json").write_text('{"allocated_usd": "9"}')               # moved before the cut, then edited
    elif how == "added":
        (mine / "recommendations" / "manual" / "m-2.json").write_text("{}")       # under a planned directory
    else:
        (root / "markets-states.json").unlink()                                    # planned, not moved yet, gone


@pytest.mark.parametrize("how", ["changed", "added", "missing"])
def test_a_resume_or_a_rollback_verifies_every_file_of_the_inventory_first(tmp_path, monkeypatch, how):
    """The manifest holds every planned file's size and sha256: a file changed, added or gone since the cut is named
    and refused before any further rename — in both directions."""
    mig = _script("migrate_account_files")
    root = tmp_path / "momentum-breakout"
    _bare_layout(root)
    heal = _cut_at(monkeypatch, mig, 5)                       # profile, its lock, the manual trades, the events moved
    with pytest.raises(Cut):
        mig.forward(root, "testnet", now_s=0)
    heal()
    _mutate_after_cut(root, how)
    cut = _tree(root)
    for way in ("forward", "reverse"):
        with pytest.raises(mig.Refused, match=how):
            getattr(mig, way)(root, "testnet", now_s=60)
    assert _tree(root) == cut and af.pending(root).is_file()


def test_every_step_reaches_the_disk_before_the_next(tmp_path, monkeypatch):
    """The backups, then the manifest (its file, then its folder) before the first rename; both folders of each rename
    before the next; the manifest's folder last, once it is removed."""
    mig = _script("migrate_account_files")
    root = tmp_path / "momentum-breakout"
    _bare_layout(root)
    pending, events, real_sync, real_rename = af.pending(root), [], mig._fsync, mig._rename
    monkeypatch.setattr(mig, "_fsync", lambda p: (events.append(("sync", Path(p), pending.exists())), real_sync(p)))
    monkeypatch.setattr(mig, "_rename", lambda a, b: (events.append(("rename", a, b)), real_rename(a, b)))
    mig.forward(root, "testnet", now_s=0)
    first = next(i for i, e in enumerate(events) if e[0] == "rename")
    before = [e[1] for e in events[:first]]
    backup = root.parent / "account-migration" / "19700101T000000Z"
    copies = [p for p in backup.rglob("*") if p.is_file()]
    assert copies and all(c in before for c in copies)                     # every copy, flushed before any rename
    tmp = pending.with_name(pending.name + ".tmp")
    assert ("sync", pending.parent, True) in events[before.index(tmp) + 1:first]   # the manifest in place, flushed
    assert max(before.index(c) for c in copies) < before.index(tmp)        # the backups, then the manifest
    renames = [i for i, e in enumerate(events) if e[0] == "rename"]
    for i, nxt in zip(renames, renames[1:] + [len(events)]):
        _r, a, b = events[i]
        assert {a.parent, b.parent} <= {e[1] for e in events[i + 1:nxt]}      # both folders, before the next rename
    assert events[-1] == ("sync", pending.parent, False)                    # the manifest's removal, flushed last


@pytest.mark.parametrize("way", ["forward", "reverse"])
def test_every_new_folder_and_the_record_reach_the_disk_in_order(tmp_path, monkeypatch, way):
    """A folder made — the account's, the backup's, `account-migration/` — is flushed in its parent, up to the first
    that existed, before a live entry moves into it; the completed record is flushed before the pending one goes."""
    mig = _script("migrate_account_files")
    root = tmp_path / "momentum-breakout"
    _bare_layout(root)
    if way == "reverse":
        mig.forward(root, "testnet", now_s=0)
    existed = {p for p in tmp_path.rglob("*") if p.is_dir()} | {tmp_path}
    mine = af.account_root(root, A)
    live = ({p for old, _new in af.bare(root, data=False) for p in ([old] if old.is_file() else old.rglob("*"))}
            if way == "forward" else set(mine.rglob("*")))                  # every live file and folder that moves
    pending, events, real_sync, real_replace = af.pending(root), [], mig._fsync, mig.os.replace
    monkeypatch.setattr(mig, "_fsync", lambda p: (events.append(("sync", Path(p), pending.exists())), real_sync(p)))

    def replace(a, b):                                  # the live entry's move itself, the manifest's aside
        if not str(a).endswith(".tmp"):
            events.append(("rename", Path(a), Path(b)))
        real_replace(a, b)
    monkeypatch.setattr(mig.os, "replace", replace)
    getattr(mig, way)(root, "testnet", now_s=60)
    renames = [i for i, e in enumerate(events) if e[0] == "rename"]
    for i in renames:
        synced = {e[1] for e in events[:i] if e[0] == "sync"}
        made = [d for d in events[i][2].parents if d not in existed and d.is_relative_to(tmp_path)]
        assert all(d.parent in synced for d in made), (events[i], made)
    made = [d for d in tmp_path.rglob("*") if d.is_dir() and d not in existed]
    synced = {e[1] for e in events[:renames[0]] if e[0] == "sync"}
    assert all(d.parent in synced for d in made if not d.is_relative_to(root)), "the backup's folders first"
    #: EVERY LIVE FILE OF THE INVENTORY, AND ITS FOLDERS, ON THE DISK BEFORE THE FIRST RENAME — both directions
    assert live and all(p in synced for p in live) and all(p.parent in synced for p in live), \
        sorted(str(p) for p in live if p not in synced or p.parent not in synced)
    record = next(i for i, e in enumerate(events) if e[0] == "sync" and e[1].name.endswith(f".{way}.done.json"))
    assert events[record][2] and events[-1] == ("sync", pending.parent, False) and record < len(events) - 1


def test_a_completed_move_leaves_its_durable_record_beside_the_backup(m):
    mig, root, before = m
    mig.forward(root, "testnet", now_s=0)
    mig.reverse(root, "testnet", now_s=60)
    folder = root.parent / "account-migration"
    fwd = json.loads((folder / "19700101T000000Z.forward.done.json").read_text())
    rev = json.loads((folder / "19700101T000100Z.reverse.done.json").read_text())
    assert (fwd["account"], fwd["net"], fwd["backup"]) == (A, "testnet", str(folder / "19700101T000000Z"))
    assert (rev["account"], rev["net"], rev["backup"]) == (A, "testnet", None)
    for rec in (fwd, rev):
        files = {str((Path(b) / rel if rel else Path(b)).relative_to(root)): h[1]
                 for b, _a, inv in rec["moves"] for rel, h in inv.items()}
        assert files == {k: v for k, v in before.items() if k in files} and "profile.json" in files
        assert len(files) == 12 and rec["renamed"]
    assert not (folder / "19700101T000000Z.forward.done.json").stat().st_mode & 0o222        # never rewritten
    assert not af.pending(root).exists()
