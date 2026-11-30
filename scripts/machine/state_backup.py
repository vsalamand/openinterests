#!/usr/bin/env python3
"""THE PRODUCTION STATE, ARCHIVED FOR THE DAILY OFF-VPS COPY, AND ITS VERIFIED RESTORE (Vincent, 2026-10-15).

    python scripts/machine/state_backup.py archive --out -           # on the VPS: the archive on stdout
    python scripts/machine/state_backup.py archive --out FILE
    python scripts/machine/state_backup.py restore --archive FILE --into DIR

The copy leaves the VPS by the existing GitHub workflow `.github/workflows/backup.yml`: once a day it runs
`archive --out -` over SSH, restores the archive on the runner into an empty directory (every digest checked),
and only then keeps it as a workflow artifact, for a bounded number of days. Nothing is installed on the VPS
and no credential is added to it: the workflow pulls with the SSH key it already holds.

WHAT IS IN: everything under /var/lib/openinterests that cannot be rebuilt — the strategies and their
activations, the recommendations, the plans and their follow, the Testnet GO files and trades, the approval
registries, the captured asset contexts, the agents' store, the paper journals, the spot trades store.

WHAT NEVER IS (`excluded`): secrets, wherever they sit (`*.env`, `*.pem`, `*.key`, any name holding
« secret », « credential » or « token », the web desk's sessions), and what the code rebuilds by itself — the
4h candles and the charts drawn from them, the daily context, the shared read budget, the account and funding
caches, the rendered site, the alert stamps, temporary files.

AND SINCE LOT A0 (framing `openinterests-reviews/77-trade-like-a-machine/v2/build/D1/KPI.md`): the incident register
(`alerts/incidents.jsonl`, its stamps still left out; Mainnet's, root's, outside its data root, read where it is —
`ELSEWHERE`), the usage events (`momentum-breakout/<net>/events/`), the hourly passes (`momentum-breakout/passes.jsonl`)
and the heartbeat's beats (`health.jsonl`). THE USAGE EVENTS' KEY (`SEALED_ONLY`) only in Mainnet's sealed archive, never
in a clear one.

THE ARCHIVE holds the files under `state/` and, last, MANIFEST.json (every file and its sha256). Each file is
read once, one at a time: the bytes archived are the bytes hashed, even while a journal grows. THE RESTORE
writes into an absent or empty directory only, checks every digest and every member's path, and moves the
tree into place only when all match.

Exit 0 done, 2 refused (bad arguments, a damaged archive, a target not empty).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/var/lib/openinterests")
SCHEMA = "state-backup/1"

#: SECRETS — never copied, whatever directory holds them
SECRET_SUFFIXES = (".env", ".pem", ".key")
SECRET_WORDS = ("secret", "credential", "token")
#: the sessions' store: digests only, never a token, but a session is rebuilt by signing in again — never kept off the
#: machine (Mainnet's state, 2026-11-26)
SECRET_NAMES = ("web-sessions.json", "account-sessions.json")
#: RE-FETCHABLE OR REBUILT BY THE CODE — directories and files relative to the state root
CACHE_DIRS = ("momentum-breakout/candles-4h", "momentum-breakout/charts", "momentum-breakout/context",
              "momentum-breakout/reads", "paper/site", "alerts")
CACHE_FILES = ("momentum-breakout/web-funding-rates.json", "momentum-breakout/positioning.json")
#: AN ACCOUNT'S CACHES, under its address (plan A2, lot L2): `momentum-breakout/<network>/accounts/<address>/<name>`
ACCOUNT_CACHES = ("web-fills.json", "web-funding.json", "profile-account.json")
TRANSIENT_SUFFIXES = (".tmp", ".lock", ".pyc")
#: KEPT INSIDE A CACHE FOLDER: the incident register (lot A0) — its quiet-hour stamps beside it are not
KEPT = ("alerts/incidents.jsonl",)
#: IN THE SEALED (ENCRYPTED) ARCHIVE ONLY — a secret in a clear one: the usage events' key (`account/usage.py`)
SEALED_ONLY = ("momentum-breakout/usage-hmac-key",)
#: STATE OUTSIDE THE ROOT, KEPT WITH IT: Mainnet's incident register, written by its alert as root in its own folder
#: (`deploy/mainnet/units.py`, `ALERT_STATE`, group `oi-mainnet` 0750) — {root: {path in the archive: path on disk}}
#: — ALWAYS THE LIVE ONE: a copy left under the root by a restore (`alert-state/…`) never takes its place (adversarial
#: review of lot A0: the restored copy, frozen, would have hidden every later incident). A restore puts it back under
#: `<into>/alert-state/`; moved to the alert's folder by hand when the machine is rebuilt
ELSEWHERE = {"/var/lib/openinterests-mainnet": {
    "alert-state/incidents.jsonl": "/var/lib/openinterests-mainnet-alerts/incidents.jsonl"}}
#: IN A CLEAR ARCHIVE, AN INCIDENT WITHOUT ITS WORDS (adversarial review of lot A0: a journal's tail, its last error line
#: or the text made of it may print what no file name says is a secret): its unit, instant, result, runbook and the
#: analysis lines kept; the sealed archive keeps every byte. A line that is not an object is left out of the clear one
CLEAR_DROPS = {"alerts/incidents.jsonl": ("journal", "error", "text")}


class BackupRefusal(Exception):
    """A backup or a restore that would be wrong: nothing is written."""


def excluded(rel: str, *, sealed: bool = False) -> "str | None":
    """Why this path (relative to the state root) stays out of the backup, or None when it is copied. `sealed`: the
    archive leaves encrypted (Mainnet's, `seal`)."""
    parts = rel.split("/")
    name = parts[-1].lower()
    if name.endswith(SECRET_SUFFIXES) or name in SECRET_NAMES or any(w in name for w in SECRET_WORDS):
        return "secret"
    if rel in SEALED_ONLY and not sealed:
        return "secret"
    if rel in KEPT:
        return None
    if any(rel == d or rel.startswith(d + "/") for d in CACHE_DIRS) or rel in CACHE_FILES:
        return "cache"
    if len(parts) == 5 and parts[0] == "momentum-breakout" and parts[2] == "accounts" and parts[4] in ACCOUNT_CACHES:
        return "cache"
    if name.endswith(TRANSIENT_SUFFIXES) or "__pycache__" in parts:
        return "transient"
    return None


def selected(root: Path, *, sealed: bool = False) -> list:
    """The regular files to copy, by their path relative to the root; links are never followed."""
    out = []
    for dirpath, _dirnames, filenames in os.walk(root, followlinks=False):
        for f in filenames:
            p = Path(dirpath) / f
            rel = p.relative_to(root).as_posix()
            if p.is_file() and not p.is_symlink() and excluded(rel, sealed=sealed) is None:
                out.append(rel)
    return sorted(out)


def _iso(now_s: float) -> str:
    return datetime.fromtimestamp(now_s, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _elsewhere(root: Path, elsewhere) -> dict:
    """{path in the archive: bytes} of the state kept outside `root` (`ELSEWHERE`), each read without following a link;
    one absent or unreadable is said and left out — never the backup's failure."""
    out = {}
    for rel, src in sorted(((elsewhere if elsewhere is not None else ELSEWHERE).get(str(root)) or {}).items()):
        try:
            fd = os.open(src, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            try:
                with os.fdopen(os.dup(fd), "rb") as f:
                    out[rel] = f.read()
            finally:
                os.close(fd)
        except FileNotFoundError:
            continue
        except OSError as exc:
            print(f"not archived: {src} ({type(exc).__name__})", file=sys.stderr, flush=True)
    return out


def _without(data: bytes, fields) -> bytes:
    """JSON lines, each object without `fields`; a line that is not an object is left out."""
    out = []
    for raw in data.splitlines():
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(json.dumps({k: v for k, v in row.items() if k not in fields}, ensure_ascii=False) + "\n")
    return "".join(out).encode()


def build_archive(root, out, *, now_s: float, sealed: bool = False, elsewhere=None) -> dict:
    """Writes the archive of `root` to `out` — a path, or a binary stream (stdout, for the copy over SSH);
    returns its manifest. `sealed`: the archive leaves encrypted (`SEALED_ONLY` in it); `elsewhere`: `ELSEWHERE`'s
    shape, for tests."""
    root = Path(root)
    if not root.is_dir():
        raise BackupRefusal(f"no state directory at {root}")
    if isinstance(out, (str, Path)):
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        opened = tarfile.open(out, "w:gz")
    else:
        opened = tarfile.open(fileobj=out, mode="w|gz")
    files = {}
    #: THE LIVE STATE KEPT ELSEWHERE FIRST: its path under the root, a restored copy, never archived in its place
    away = _elsewhere(root, elsewhere)
    #: ONE FILE IN MEMORY AT A TIME, and the manifest last: the state grows (the follow, the journals)
    with opened as t:
        for rel in selected(root, sealed=sealed):
            if rel in away:
                continue
            try:
                data, mtime = (root / rel).read_bytes(), (root / rel).stat().st_mtime
            except FileNotFoundError:                   # removed between the walk and the read: not state any more
                continue
            if not sealed and rel in CLEAR_DROPS:
                data = _without(data, CLEAR_DROPS[rel])
            files[rel] = hashlib.sha256(data).hexdigest()
            _add(t, f"state/{rel}", data, mtime)
        for rel, data in away.items():
            files[rel] = hashlib.sha256(data).hexdigest()
            _add(t, f"state/{rel}", data, now_s)
        manifest = {"schema": SCHEMA, "created": _iso(now_s), "root": str(root), "files": files}
        _add(t, "MANIFEST.json", json.dumps(manifest, indent=1, sort_keys=True).encode(), now_s)
    return manifest


def _add(t: tarfile.TarFile, name: str, data: bytes, mtime: float) -> None:
    info = tarfile.TarInfo(name)
    info.size, info.mtime, info.mode = len(data), int(mtime), 0o600
    t.addfile(info, io.BytesIO(data))


def restore_archive(archive, into) -> dict:
    """Rebuilds the tree of `archive` into `into` (absent or empty), every digest checked; returns the manifest."""
    archive, into = Path(archive), Path(into)
    if into.exists() and (not into.is_dir() or any(into.iterdir())):
        raise BackupRefusal(f"{into} is not empty — a restore never writes over a tree")
    partial = into.with_name(into.name + ".partial")
    if partial.exists():
        shutil.rmtree(partial)
    try:
        try:
            t = tarfile.open(archive, "r:gz")
        except (OSError, tarfile.TarError) as exc:
            raise BackupRefusal(f"unreadable archive ({type(exc).__name__})") from None
        with t:
            try:
                manifest = json.loads(t.extractfile("MANIFEST.json").read())
            except (KeyError, AttributeError, ValueError):
                raise BackupRefusal("no readable MANIFEST.json in the archive") from None
            if manifest.get("schema") != SCHEMA:
                raise BackupRefusal(f"unknown archive schema {manifest.get('schema')!r}")
            seen = set()
            for member in t.getmembers():
                if member.name == "MANIFEST.json":
                    continue
                rel = member.name[len("state/"):] if member.name.startswith("state/") else None
                parts = (rel or "").split("/")
                if not member.isfile() or rel is None or rel in ("", ".") or ".." in parts or rel.startswith("/"):
                    raise BackupRefusal(f"member {member.name!r} is not a file of the state")
                if rel not in manifest["files"]:
                    raise BackupRefusal(f"{rel} is not in the manifest")
                data = t.extractfile(member).read()
                if hashlib.sha256(data).hexdigest() != manifest["files"][rel]:
                    raise BackupRefusal(f"{rel}: digest differs from the manifest — the archive is damaged")
                target = partial / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                os.chmod(target, 0o600)
                os.utime(target, (member.mtime, member.mtime))
                seen.add(rel)
            if seen != set(manifest["files"]):
                raise BackupRefusal(f"{len(set(manifest['files']) - seen)} file(s) of the manifest missing")
        partial.mkdir(exist_ok=True)
        for d in (partial, *(p for p in partial.rglob("*") if p.is_dir())):
            os.chmod(d, 0o700)                          # the state is root's only, as on the VPS
        if into.exists():
            into.rmdir()
        partial.rename(into)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    return manifest


def seal(root, recipient, out, *, now_s: float, run=None) -> dict:
    """MAINNET'S ARCHIVE, VERIFIED THEN SEALED ON ITS MACHINE (stabilisation, 2026-11-26, security review: the beta's
    users' state — addresses, journals, profiles — never leaves in clear). The archive is built in a private temporary
    folder, RESTORED there (every digest checked: an archive one cannot restore is not a backup), then encrypted with
    gpg to `recipient`, a public key whose private half Vincent alone holds, and written to `out` (a binary stream).
    No recipient: refused, nothing written. Run by the backup key's forced command as the app's own user, never root —
    the state is that user's to read, so no link it plants can make the archive read anything else."""
    import subprocess
    import tempfile
    run = run or subprocess.run
    recipient = Path(recipient)
    if not recipient.is_file() or recipient.stat().st_size == 0:
        raise BackupRefusal(f"no recipient public key at {recipient}: nothing leaves in clear")
    with tempfile.TemporaryDirectory(prefix="oi-backup-") as tmp:
        os.chmod(tmp, 0o700)
        archive = Path(tmp) / "state.tar.gz"
        manifest = build_archive(root, archive, now_s=now_s, sealed=True)
        restore_archive(archive, Path(tmp) / "restored")
        home = Path(tmp) / "gnupg"
        home.mkdir(mode=0o700)
        got = run(["gpg", "--batch", "--no-tty", "--quiet", "--homedir", str(home), "--trust-model", "always",
                   "--recipient-file", str(recipient), "--encrypt", "--output", "-", str(archive)],
                  capture_output=True)
        if got.returncode != 0 or not got.stdout:
            said = (got.stderr or b"").decode("utf-8", "replace").strip().splitlines()[-3:]
            raise BackupRefusal(f"gpg could not seal the archive (exit {got.returncode}): {' | '.join(said)}")
        out.write(got.stdout)
        out.flush()
    return manifest


def _arg(argv: list, name: str, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def main(argv=None, *, stdout=None, clock=time.time) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        if not argv or argv[0] not in ("archive", "restore", "sealed"):
            raise BackupRefusal("usage: archive --out (FILE | -) [--root DIR] | restore --archive FILE --into DIR"
                                " | sealed --root DIR --recipient PUBKEY")
        if argv[0] == "sealed":
            root, recipient = _arg(argv, "--root"), _arg(argv, "--recipient")
            if not root or not recipient:
                raise BackupRefusal("sealed needs --root DIR and --recipient PUBKEY")
            manifest = seal(Path(root), Path(recipient), stdout or sys.stdout.buffer, now_s=clock())
            print(f"sealed {len(manifest['files'])} files, verified by a restore", file=sys.stderr, flush=True)
            return 0
        if argv[0] == "archive":
            out = _arg(argv, "--out")
            if not out:
                raise BackupRefusal("archive needs --out FILE or --out -")
            target = (stdout or sys.stdout.buffer) if out == "-" else Path(out)
            manifest = build_archive(Path(_arg(argv, "--root", str(ROOT))), target, now_s=clock())
            print(f"archived {len(manifest['files'])} files", file=sys.stderr, flush=True)
            return 0
        archive, into = _arg(argv, "--archive"), _arg(argv, "--into")
        if not archive or not into:
            raise BackupRefusal("restore needs --archive FILE and --into DIR")
        manifest = restore_archive(Path(archive), Path(into))
        print(f"restored {len(manifest['files'])} files of {manifest['created']} into {into}", flush=True)
        return 0
    except BackupRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
