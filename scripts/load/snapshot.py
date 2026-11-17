#!/usr/bin/env python3
"""THE SNAPSHOT OF THE VPS'S MARKET DATA, BY CLOSED LIST (plan A8 rev. 2, §4; amendment 3.3, point 6): taken from the Mac,
read only (`tar` to the standard output, at the lowest priority), with each file's sha256. Only the captures, the kept
candles and Markets' facts, the ideas' book and the documents of the catalogue's strategies — never an account's folder,
`following.json`, a preparation, a session, a state or journal of the trader, the reads' register, an environment file:
a snapshot that holds one is refused, here and again on the box.

    python3 scripts/load/snapshot.py root@<vps> <out.tar> [--days 3]
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import gzip
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path

SOURCE = "/var/lib/openinterests/momentum-breakout"
CLOSED = ("asset-ctx-????-??-??.jsonl.gz", "candles-4h/*.json.gz", "candles-1d/*.json.gz", "markets-facts.json",
          "markets-facts/candles/*/*.json.gz", "trade-ideas/ideas.json", "strategies/activations.jsonl",
          "strategies/.seeded", "strategies/*/strategy.json", "strategies/*/v*.json", "strategies/*/draft.json")
FORBIDDEN = ("accounts", "following.json", "reads", "plans", "follow", "testnet", "sessions", "approval", "paper",
             "recommendations", "state.json", "journal.jsonl", "trades.jsonl", "profile.json",
             #: A SAVED PREVIEW HOLDS THE ACCOUNT'S CAPITAL (Codex review): the editor sizes it on the trader's account
             "preview.json")
#: NO FILE OF A SNAPSHOT NAMES AN ADDRESS OR AN ACCOUNT'S VALUE, whatever its name
ACCOUNT_BYTES = re.compile(rb"0x[0-9a-fA-F]{40}|accountValue|withdrawable|allocated capital")


def check(names) -> None:
    for n in names:
        parts = Path(n).parts
        if any(p in FORBIDDEN or p.endswith(".env") for p in parts) or ".." in parts or n.startswith("/"):
            raise ValueError(f"the snapshot holds {n!r}: account or trader data, refused")
        if not any(fnmatch.fnmatchcase(n, pat) for pat in CLOSED):
            raise ValueError(f"the snapshot holds {n!r}, outside the closed list")


def command(days: int, today: dt.date) -> str:
    dated = [f"asset-ctx-{today - dt.timedelta(days=i)}.jsonl.gz" for i in range(days)]
    globs = [g for g in CLOSED if not g.startswith("asset-ctx")]
    #: a glob that matches nothing names nothing; a capture appended while read is « changed as read », exit 1
    return (f"shopt -s nullglob; cd {SOURCE} && nice -n 19 tar cf - --exclude=following.json "
            + " ".join(dated + globs) + "; [ $? -le 1 ]")


def manifest(tar: "Path | bytes") -> dict:
    """Every member's name, kind and content checked, and its sha256 — from the archive's bytes, the ones extracted."""
    data = tar if isinstance(tar, bytes) else Path(tar).read_bytes()
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        check(m.name for m in t.getmembers())
        members = [m for m in t.getmembers() if m.isfile()]
        if len(members) != len(t.getmembers()):
            raise ValueError("the snapshot holds something other than files")
        files = {}
        for m in members:
            data = t.extractfile(m).read()
            raw = gzip.decompress(data) if m.name.endswith(".gz") else data
            if ACCOUNT_BYTES.search(raw):
                raise ValueError(f"the snapshot's {m.name!r} names an account: refused")
            files[m.name] = hashlib.sha256(data).hexdigest()
    return {"sha256": hashlib.sha256(data).hexdigest(), "files": files}


if __name__ == "__main__":
    vps, out = sys.argv[1], Path(sys.argv[2])
    days = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 3
    with out.open("wb") as f:
        subprocess.run(["ssh", "-o", "BatchMode=yes", vps, command(days, dt.datetime.now(dt.timezone.utc).date())],
                       stdout=f, check=True)
    m = manifest(out)
    out.with_suffix(".manifest.json").write_text(json.dumps(m, indent=1))
    print(f"snapshot {out}: {len(m['files'])} files, sha256 {m['sha256']}")
