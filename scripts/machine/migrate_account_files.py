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


def _digests(p: Path) -> dict:
    files = [p] if p.is_file() else sorted(q for q in p.rglob("*") if q.is_file())
    return {str(q.relative_to(p)) if q != p else "": hashlib.sha256(q.read_bytes()).hexdigest() for q in files}


def _account(root, net, account) -> Path:
    address = account or af.configured(root, net)
    if not address:
        raise Refused("no account: --account, or a trader's state naming one")
    return af.account_root(root, address, net)


def forward(root, net, *, account=None, backup=None, now_s=None) -> list:
    """The bare layout's personal files renamed into the account's folder, each one backed up first: the moves made."""
    root = Path(root)
    mine, moves = _account(root, net, account), af.bare(root, net, data=False)
    if not moves:
        return []
    if af.bare(root, net) and af.accounts_with_data(root, net):
        raise Refused(f"both layouts hold data ({', '.join(map(str, af.accounts_with_data(root, net)))}): nothing moved")
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(time.time() if now_s is None else now_s))
    kept = Path(backup) if backup else root.parent / "account-migration" / stamp
    if kept.resolve().is_relative_to(root.resolve()):
        raise Refused(f"the backup {kept} is inside the live root {root}: a reader would find it")
    for old, _new in moves:
        copy = kept / old.relative_to(root)
        copy.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if old.is_dir() else shutil.copy2)(old, copy)
        if _digests(copy) != _digests(old):
            raise Refused(f"the backup of {old} differs from it: nothing moved")
    done = []
    for old, new in moves:
        target = mine / new
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(old, target)
        done.append((old, target))
    return done


def reverse(root, net, *, account=None) -> list:
    """The account's files renamed back to the bare layout, as they are now: the moves made."""
    root = Path(root)
    mine = _account(root, net, account)
    if af.bare(root, net):
        raise Refused("the bare layout holds data already: nothing moved back")
    done = []
    for old, new in af.MOVES:
        bare = Path(old.format(net=net))
        found = sorted((mine / new).glob(bare.name)) if "*" in old else [mine / new]
        for p in (q for q in found if q.exists()):
            target = root / (bare.parent / p.name if "*" in old else bare)
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(p, target)
            done.append((p, target))
    for d in sorted((p for p in mine.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)) + [mine]:
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
    return done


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
