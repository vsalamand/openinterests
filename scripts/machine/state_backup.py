#!/usr/bin/env python3
"""THE DAILY OFF-VPS BACKUP OF THE PRODUCTION STATE, AND ITS RESTORE (Vincent, 2026-10-15).

    python scripts/machine/state_backup.py backup                    # the timer, once a day
    python scripts/machine/state_backup.py restore --day 2026-10-15 --into /var/lib/openinterests.restored
    python scripts/machine/state_backup.py restore --archive FILE --into DIR

WHAT IS COPIED: everything under /var/lib/openinterests that cannot be rebuilt —
the strategies and their activations, the recommendations, the plans and their
follow, the Testnet GO files and trades, the approval registries, the captured
asset contexts, the agents' store, the paper journals, the spot trades store.

WHAT NEVER IS (`excluded`): secrets, wherever they sit (`*.env`, `*.pem`,
`*.key`, any name holding « secret », « credential » or « token », the web
desk's sessions), and what the code rebuilds by itself — the 4h candles and the
charts drawn from them, the daily context, the shared read budget, the account
and funding caches, the rendered site, the alert stamps, temporary files.

WHERE: an S3-compatible object store off the VPS (Scaleway Object Storage),
one object per day, `<prefix><YYYY-MM-DD>.tar.gz`, signed here with AWS
Signature Version 4 — no new dependency. The store's ETag must equal the
archive's MD5, or the backup fails (and its unit's alert speaks). Retention is
the bucket's lifecycle rule (30 days), never a delete from the VPS: the VPS's
key needs no right to destroy a backup.

THE ARCHIVE holds the files under `state/` and, last, MANIFEST.json (every file
and its sha256). Each file is read once, one at a time: the bytes archived are the bytes hashed, even
while a journal grows. THE RESTORE writes into an absent or empty directory
only, checks every digest, and moves the tree into place only when all match.

Exit 0 done, 1 failed, 2 refused (no store configured, bad arguments).
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/var/lib/openinterests")
WORK = Path("/var/tmp")
SCHEMA = "state-backup/1"
ENV = ("OI_BACKUP_ENDPOINT", "OI_BACKUP_REGION", "OI_BACKUP_BUCKET", "OI_BACKUP_ACCESS_KEY",
       "OI_BACKUP_SECRET_KEY")
PREFIX = "state/"

#: SECRETS — never copied, whatever directory holds them
SECRET_SUFFIXES = (".env", ".pem", ".key")
SECRET_WORDS = ("secret", "credential", "token")
SECRET_NAMES = ("web-sessions.json",)
#: RE-FETCHABLE OR REBUILT BY THE CODE — directories and files relative to the state root
CACHE_DIRS = ("momentum-breakout/candles-4h", "momentum-breakout/charts", "momentum-breakout/context",
              "momentum-breakout/reads", "paper/site", "alerts")
CACHE_FILES = ("momentum-breakout/web-fills.json", "momentum-breakout/web-funding.json",
               "momentum-breakout/web-funding-rates.json", "momentum-breakout/profile-account.json",
               "momentum-breakout/positioning.json")
TRANSIENT_SUFFIXES = (".tmp", ".lock", ".pyc")


class BackupRefusal(Exception):
    """A backup or a restore that would be wrong: nothing is written."""


def excluded(rel: str) -> "str | None":
    """Why this path (relative to the state root) stays out of the backup, or None when it is copied."""
    parts = rel.split("/")
    name = parts[-1].lower()
    if name.endswith(SECRET_SUFFIXES) or name in SECRET_NAMES or any(w in name for w in SECRET_WORDS):
        return "secret"
    if any(rel == d or rel.startswith(d + "/") for d in CACHE_DIRS) or rel in CACHE_FILES:
        return "cache"
    if name.endswith(TRANSIENT_SUFFIXES) or "__pycache__" in parts:
        return "transient"
    return None


def selected(root: Path) -> list:
    """The regular files to copy, by their path relative to the root; links are never followed."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for f in filenames:
            p = Path(dirpath) / f
            rel = p.relative_to(root).as_posix()
            if p.is_file() and not p.is_symlink() and excluded(rel) is None:
                out.append(rel)
    return sorted(out)


def _iso(now_s: float) -> str:
    return datetime.fromtimestamp(now_s, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_archive(root, archive, *, now_s: float) -> dict:
    """Writes the archive of `root` to `archive`; returns its manifest."""
    root, archive = Path(root), Path(archive)
    if not root.is_dir():
        raise BackupRefusal(f"no state directory at {root}")
    archive.parent.mkdir(parents=True, exist_ok=True)
    files = {}
    #: ONE FILE IN MEMORY AT A TIME, and the manifest last: the state grows (the follow, the journals)
    with tarfile.open(archive, "w:gz") as t:
        for rel in selected(root):
            try:
                data, mtime = (root / rel).read_bytes(), (root / rel).stat().st_mtime
            except FileNotFoundError:                   # removed between the walk and the read: not state any more
                continue
            files[rel] = hashlib.sha256(data).hexdigest()
            _add(t, f"state/{rel}", data, mtime)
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
        with tarfile.open(archive, "r:gz") as t:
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
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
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


# -- the object store: S3 API, AWS Signature Version 4 ----------------------------------------------

def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def authorization(*, method: str, host: str, path: str, headers: dict, region: str, access: str,
                  secret: str) -> str:
    """The Authorization header of a request without query string. `headers` carries x-amz-date and
    x-amz-content-sha256 (and any other header to sign); host is signed too."""
    signed = {"host": host, **{k.lower(): v.strip() for k, v in headers.items()}}
    names = sorted(signed)
    canonical = "\n".join([method, path, "", *(f"{n}:{signed[n]}" for n in names), "", ";".join(names),
                           signed["x-amz-content-sha256"]])
    amz_date = signed["x-amz-date"]
    scope = f"{amz_date[:8]}/{region}/s3/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    key = _hmac(_hmac(_hmac(_hmac(("AWS4" + secret).encode(), amz_date[:8]), region), "s3"), "aws4_request")
    signature = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
    return f"AWS4-HMAC-SHA256 Credential={access}/{scope},SignedHeaders={';'.join(names)},Signature={signature}"


def _http(method, url, headers, body):
    req = urllib.request.Request(url, data=body if method == "PUT" else None, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


def _signed(method: str, env: dict, key: str, body: bytes, now_s: float) -> "tuple[str, dict]":
    endpoint = env["OI_BACKUP_ENDPOINT"].rstrip("/")
    host = urllib.parse.urlsplit(endpoint).netloc
    path = "/" + urllib.parse.quote(f"{env['OI_BACKUP_BUCKET']}/{key}", safe="/-_.~")
    headers = {"x-amz-content-sha256": hashlib.sha256(body).hexdigest(),
               "x-amz-date": datetime.fromtimestamp(now_s, timezone.utc).strftime("%Y%m%dT%H%M%SZ")}
    headers["Authorization"] = authorization(method=method, host=host, path=path, headers=headers,
                                             region=env["OI_BACKUP_REGION"], access=env["OI_BACKUP_ACCESS_KEY"],
                                             secret=env["OI_BACKUP_SECRET_KEY"])
    return endpoint + path, headers


def _store(environ) -> dict:
    missing = [n for n in ENV if not environ.get(n)]
    if missing:
        raise BackupRefusal(f"no object store configured: {missing} absent (/etc/openinterests/backup.env)")
    if not environ["OI_BACKUP_ENDPOINT"].startswith("https://"):
        raise BackupRefusal("OI_BACKUP_ENDPOINT must be https")
    return {n: environ[n] for n in ENV} | {"prefix": environ.get("OI_BACKUP_PREFIX") or PREFIX}


def _arg(argv: list, name: str, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def main(argv=None, environ=None, *, http=_http, clock=time.time) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    try:
        if not argv or argv[0] not in ("backup", "restore"):
            raise BackupRefusal("usage: backup | restore (--day YYYY-MM-DD | --archive FILE) --into DIR")
        work = Path(_arg(argv, "--work", str(WORK)))
        if argv[0] == "backup":
            store = _store(environ)
            now = clock()
            key = f"{store['prefix']}{datetime.fromtimestamp(now, timezone.utc):%Y-%m-%d}.tar.gz"
            work.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=work) as tmp:
                archive = Path(tmp) / "state.tar.gz"
                manifest = build_archive(Path(_arg(argv, "--root", str(ROOT))), archive, now_s=now)
                body = archive.read_bytes()
            url, headers = _signed("PUT", store, key, body, now)
            status, answer, _ = http("PUT", url, headers, body)
            etag = {k.lower(): v for k, v in answer.items()}.get("etag", "").strip('"')
            if status != 200 or etag != hashlib.md5(body).hexdigest():
                print(f"backup failed: the store answered {status}, ETag {etag or 'none'}", file=sys.stderr)
                return 1
            print(f"backup {key}: {len(manifest['files'])} files, {len(body)} bytes", flush=True)
            return 0
        into = _arg(argv, "--into")
        if not into:
            raise BackupRefusal("restore needs --into DIR")
        archive = _arg(argv, "--archive")
        if archive:
            manifest = restore_archive(Path(archive), Path(into))
        else:
            day = _arg(argv, "--day")
            if not day or len(day) != 10:
                raise BackupRefusal("restore needs --day YYYY-MM-DD or --archive FILE")
            store = _store(environ)
            url, headers = _signed("GET", store, f"{store['prefix']}{day}.tar.gz", b"", clock())
            status, _, body = http("GET", url, headers, b"")
            if status != 200:
                print(f"restore failed: the store answered {status} for {day}", file=sys.stderr)
                return 1
            work.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=work) as tmp:
                (Path(tmp) / "state.tar.gz").write_bytes(body)
                manifest = restore_archive(Path(tmp) / "state.tar.gz", Path(into))
        print(f"restored {len(manifest['files'])} files of {manifest['created']} into {into}", flush=True)
        return 0
    except BackupRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
