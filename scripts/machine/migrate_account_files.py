#!/usr/bin/env python3
"""THE ACCOUNT'S FILES MOVED UNDER ITS ADDRESS, AND BACK (beta Mainnet mandate rev. 3, §4.1; plan A2, lot L2).

    OI_NETWORK=testnet python scripts/machine/migrate_account_files.py forward [--root DIR] [--account 0x…] [--backup DIR]
    OI_NETWORK=testnet python scripts/machine/migrate_account_files.py reverse [--root DIR] [--account 0x…]

RUN WITH THE WRITERS STOPPED (the trader, the approval service, the minute's render, the notifier, the engine, the
editor): a move « at the start » would race the old code still writing. `forward` RENAMES each personal file of the bare
layout (`account_files.MOVES`) into `<root>/<network>/accounts/<address>/` — never a copy left in place, so that a reader
forgotten on the bare path finds nothing instead of a stale file — after copying it to a backup OUTSIDE the root
(`<root>/../account-migration/<UTC instant>/`, or `--backup`), each copy's sha256 checked. `reverse` renames the account's
files back to the bare layout — the files as they are now, never the backup: a write made after the move is kept.

Both refuse when both layouts hold data (the services refuse to start on any data left at the bare root); run
twice, the second run moves nothing.
The account is `--account`, else the one the trader's state names. Exit 0 done or nothing to do, 2 refused.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.momentum_breakout import account_files as af, network  # noqa: E402

DEFAULT_ROOT = "/var/lib/openinterests/momentum-breakout"


class Refused(Exception):
    """Nothing moved, and why."""


def _account(root, net, account) -> Path:
    address = account or af.configured(root, net)
    if not address:
        raise Refused("no account: --account, or a trader's state naming one")
    return af.account_root(root, address, net)


def _fsync(path) -> None:
    """ON THE DISK, NOT IN THE CACHE: a file's bytes, or a folder's entries (a rename, a file made or removed)."""
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _inventory(p: Path) -> dict:
    """Every file under `p` (or `p` itself, ""): `{relative path: [size, sha256]}`."""
    files = [p] if p.is_file() else sorted(q for q in p.rglob("*") if q.is_file()) if p.is_dir() else []
    return {str(q.relative_to(p)) if q != p else "": [q.stat().st_size, hashlib.sha256(q.read_bytes()).hexdigest()]
            for q in files}


def _rename(old: Path, new: Path) -> None:
    """ONE MOVE: a rename, never a copy, both folders flushed after it (the one seam the interruption tests cut)."""
    new.parent.mkdir(parents=True, exist_ok=True)
    os.replace(old, new)
    _fsync(old.parent)
    _fsync(new.parent)


def _settle(root, net, mine, plan, *, to_account: bool) -> list:
    """THE PLANNED MOVES BROUGHT TO ONE SIDE, the manifest — every planned file with its size and sha256 — written and
    flushed before the first rename and removed after the last (outside the root, `account_files.pending`): cut
    anywhere, the next `forward` finishes exactly these moves and the next `reverse` undoes them, once every file is
    found where and as it was — and no process starts meanwhile."""
    p = af.pending(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps({"account": mine.name, "net": net,
                               "moves": [[str(b), str(a), files] for b, a, files in plan]}, indent=1))
    _fsync(tmp)
    os.replace(tmp, p)
    _fsync(p.parent)
    done = []
    for bare, acct, _files in plan:
        src, dst = (bare, acct) if to_account else (acct, bare)
        if not src.exists():
            continue                                    # moved before the cut: its inventory was checked
        _rename(src, dst)
        done.append((src, dst))
    if not to_account:
        for d in sorted((q for q in mine.rglob("*") if q.is_dir()), key=lambda q: -len(q.parts)) + [mine]:
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
                _fsync(d.parent)
    p.unlink()
    _fsync(p.parent)
    return done


def _resumed(root, net, mine) -> "list | None":
    """AN INTERRUPTED MOVE'S PLAN, or None. Before any rename, the whole inventory: each planned file in exactly one
    of its two places, with its recorded size and sha256 — nothing changed, added or missing —, and no data in either
    layout outside the plan; else refused, the difference named."""
    p = af.pending(root)
    if not p.is_file():
        return None
    doc = json.loads(p.read_text())
    if doc["account"] != mine.name or doc["net"] != net:
        raise Refused(f"the interrupted move {p} is {doc['account']}'s on {doc['net']}")
    plan = [(Path(b), Path(a), files) for b, a, files in doc["moves"]]
    wrong = []
    for bare, acct, files in plan:
        here, there = _inventory(bare), _inventory(acct)
        for rel in sorted(set(here) | set(there) | set(files)):
            name = bare / rel if rel else bare
            if rel not in files:
                wrong.append(f"added {name}")
            elif rel in here and rel in there:
                wrong.append(f"in both layouts {name}")
            elif rel not in here and rel not in there:
                wrong.append(f"missing {name}")
            elif (here.get(rel) or there.get(rel)) != files[rel]:
                wrong.append(f"changed {name}")
    planned = {b for b, _, _ in plan}
    wrong += [f"not in the interrupted move {b}" for b, _ in af.bare(root, net) if b not in planned]
    wrong += [f"not in the interrupted move {q}" for q in (mine.rglob("*") if mine.is_dir() else ())
              if q.is_file() and af._has_data(q) and not any(q == a or q.is_relative_to(a) for _, a, _ in plan)]
    if wrong:
        raise Refused(f"the interrupted move {p} does not match its inventory: {'; '.join(wrong[:5])}")
    return plan


def forward(root, net, *, account=None, backup=None, now_s=None) -> list:
    """The bare layout's personal files renamed into the account's folder, each one backed up and flushed first: the
    moves made. An interrupted move is finished first."""
    root = Path(root)
    mine = _account(root, net, account)
    plan = _resumed(root, net, mine)
    if plan is not None:
        return _settle(root, net, mine, plan, to_account=True)
    moves = [(old, mine / new) for old, new in af.bare(root, net, data=False) if old.is_file() or af._has_data(old)]
    if not moves:
        return []
    if af.bare(root, net) and af.accounts_with_data(root, net):
        raise Refused(f"both layouts hold data ({', '.join(map(str, af.accounts_with_data(root, net)))}): nothing moved")
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(time.time() if now_s is None else now_s))
    kept = Path(backup) if backup else root.parent / "account-migration" / stamp
    if kept.resolve().is_relative_to(root.resolve()):
        raise Refused(f"the backup {kept} is inside the live root {root}: a reader would find it")
    plan = []
    for old, new in moves:
        copy = kept / old.relative_to(root)
        copy.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if old.is_dir() else shutil.copy2)(old, copy)
        files = _inventory(old)
        if _inventory(copy) != files:
            raise Refused(f"the backup of {old} differs from it: nothing moved")
        plan.append((old, new, files))
    #: THE BACKUP ON THE DISK BEFORE ANY RENAME: each copy, then each of its folders up to the backups' own
    for q in sorted(kept.rglob("*"), key=lambda q: (q.is_dir(), -len(q.parts))):
        _fsync(q)
    _fsync(kept)
    _fsync(kept.parent)
    return _settle(root, net, mine, plan, to_account=True)


def reverse(root, net, *, account=None, now_s=None) -> list:
    """The account's files renamed back to the bare layout, as they are now: the moves made. An interrupted move — a
    forward or a reverse — is undone or finished from its manifest."""
    root = Path(root)
    mine = _account(root, net, account)
    plan = _resumed(root, net, mine)
    if plan is not None:
        return _settle(root, net, mine, plan, to_account=False)
    if af.bare(root, net):
        raise Refused("the bare layout holds data already: nothing moved back")
    plan = []
    for old, new in af.MOVES:
        bare = Path(old.format(net=net))
        found = sorted((mine / new).glob(bare.name)) if "*" in old else [mine / new]
        plan += [(root / (bare.parent / q.name if "*" in old else bare), q, _inventory(q)) for q in found if q.exists()]
    return _settle(root, net, mine, plan, to_account=False) if plan else []


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("way", choices=("forward", "reverse"))
    a.add_argument("--root", default=os.environ.get("OI_MOMENTUM_DIR", DEFAULT_ROOT))
    a.add_argument("--account")
    a.add_argument("--backup")
    args = a.parse_args(argv)
    try:
        net = network.current()
        done = (forward(args.root, net, account=args.account, backup=args.backup) if args.way == "forward"
                else reverse(args.root, net, account=args.account))
    except (Refused, network.NetworkUnset) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    for old, new in done:
        print(f"{old} -> {new}")
    print(f"{args.way}: {len(done)} moved" if done else f"{args.way}: nothing to move")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
