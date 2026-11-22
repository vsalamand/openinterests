"""MAINNET TRADING, ONLY ON VINCENT'S GO FOR THE CODE ACTUALLY INSTALLED — never granted by the code to itself.

Capital contract, R7, point 2: « Le Mainnet n'est servi qu'après le GO d'ouverture de Vincent, nommant le commit et le
nom. » Vincent, 2026-11-22: « Un seul mécanisme, mais deux portées distinctes : mon essai privé, limité au compte et aux
bornes de mon futur GO, puis l'ouverture sur un GO distinct. Le mot de passe ne doit pas être la seule restriction de
l'essai privé. Le code doit vérifier la version réellement installée et ne pas pouvoir modifier sa propre
autorisation. »

THE VERSION INSTALLED (`installed`): the Mainnet release is the commit's frozen tree (`deploy/mainnet-env.sh`); root writes
its manifest at its build (`manifest_of`): the commit and, for every file of `src/` and `scripts/`, its git blob id. A
release is the commit's only when every listed file has its blob id, no file of those trees is unlisted, and the tree
and its manifest are root's and not writable by this process.

THE GO (`read_go`): a file root writes on Vincent's word (`/etc/openinterests-mainnet/go.json`; nothing in this
repository writes it). It counts only when it is root's, neither it nor its folder writable by this process, and it
names exactly: the network `mainnet`, the installed commit, the public name served (`OI_PUBLIC_ORIGIN`), a window
(`not_before`, `not_after`, UTC) holding now, and its scope:
- `trial`, Vincent's private trial: the accounts it allows (`accounts`, never empty) and its bound per order
  (`max_order_usd`) — any other account is refused enabling trading and entries, whatever the gate's password;
- `opening`: no account named — a GO distinct from the trial's; a bound per order optional.
Any other value, field missing or unreadable: no trading."""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

GO_PATH = Path("/etc/openinterests-mainnet/go.json")
GO_ENV = "OI_MAINNET_GO"
MANIFEST = ".release.json"
SCOPES = ("trial", "opening")
TREES = ("src", "scripts")
_HEX40 = re.compile(r"[0-9a-f]{40}")
_ADDRESS = re.compile(r"0x[0-9a-f]{40}")
_UTC = "%Y-%m-%dT%H:%M:%SZ"


class NotAuthorized(ValueError):
    """No Mainnet trading: the reason, said."""


def blob(data: bytes) -> str:
    """Git's blob id of these bytes (`git hash-object`)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _files(root: Path) -> list:
    return sorted(str(p.relative_to(root)) for top in TREES for p in (root / top).rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")


def manifest_of(root, commit: str) -> dict:
    """The release's manifest, written by root at its build from the commit's extracted tree."""
    root = Path(root)
    return {"commit": commit, "files": {rel: blob((root / rel).read_bytes()) for rel in _files(root)}}


def _guarded(path: Path, owner: int, what: str) -> None:
    """Root's, and not writable by this process — the authorisation never in reach of what it authorises."""
    try:
        st = path.stat()
    except OSError:
        raise NotAuthorized(f"{what} unreadable: {path}") from None
    if st.st_uid != owner:
        raise NotAuthorized(f"{what} not owned by root: {path}")
    if os.access(path, os.W_OK):
        raise NotAuthorized(f"{what} writable by this service: {path}")


def installed(root=None, *, owner: int = 0) -> str:
    """The commit of the release this code runs from — refused unless every file is that commit's."""
    root = Path(root) if root is not None else Path(__file__).resolve().parents[3]
    manifest = root / MANIFEST
    _guarded(root, owner, "the release")
    _guarded(manifest, owner, "the release's manifest")
    try:
        m = json.loads(manifest.read_text())
        commit, files = m["commit"], m["files"]
    except (OSError, ValueError, KeyError, TypeError):
        raise NotAuthorized(f"the release's manifest unreadable: {manifest}") from None
    if not isinstance(commit, str) or not _HEX40.fullmatch(commit) or not isinstance(files, dict) or not files:
        raise NotAuthorized("the release's manifest names no commit or no file")
    for top in TREES:
        for d in [root / top, *(p for p in (root / top).rglob("*") if p.is_dir() and "__pycache__" not in p.parts)]:
            if d.exists():
                _guarded(d, owner, "the release")
    present = set(_files(root))
    if present != set(files):
        extra, gone = sorted(present - set(files)), sorted(set(files) - present)
        raise NotAuthorized(f"the release is not its commit's tree: {'added ' + extra[0] if extra else 'missing ' + gone[0]}")
    for rel, want in files.items():
        if blob((root / rel).read_bytes()) != want:
            raise NotAuthorized(f"the release is not its commit's tree: {rel} changed")
    return commit


def _instant(v) -> float:
    try:
        return datetime.strptime(v, _UTC).replace(tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        raise NotAuthorized(f"the GO's window unreadable: {v!r}") from None


def read_go(path=None, *, commit: str, origin: str, now_s: float, owner: int = 0) -> dict:
    """The GO in force now for this commit and this name: `{scope, accounts, max_order_usd, not_after}`."""
    path = Path(path) if path is not None else Path(os.environ.get(GO_ENV) or GO_PATH)
    if not path.exists():
        raise NotAuthorized(f"no GO: {path}")
    _guarded(path, owner, "the GO")
    _guarded(path.parent, owner, "the GO's folder")
    try:
        go = json.loads(path.read_text())
    except (OSError, ValueError):
        raise NotAuthorized("the GO unreadable") from None
    if not isinstance(go, dict):
        raise NotAuthorized("the GO unreadable")
    if go.get("network") != "mainnet":
        raise NotAuthorized(f"the GO's network is {go.get('network')!r}, not mainnet")
    if go.get("commit") != commit:
        raise NotAuthorized(f"the GO's commit {go.get('commit')!r} is not the installed {commit}")
    if go.get("origin") != origin:
        raise NotAuthorized(f"the GO's origin {go.get('origin')!r} is not the name served {origin!r}")
    scope = go.get("scope")
    if scope not in SCOPES:
        raise NotAuthorized(f"the GO's scope {scope!r} is not one of {SCOPES}")
    start, end = _instant(go.get("not_before")), _instant(go.get("not_after"))
    if not start <= now_s < end:
        raise NotAuthorized("the GO's window does not hold now")
    accounts = go.get("accounts")
    if scope == "trial":
        if not isinstance(accounts, list) or not accounts or not all(
                isinstance(a, str) and _ADDRESS.fullmatch(a.lower()) for a in accounts):
            raise NotAuthorized("a trial GO names its accounts (0x addresses), at least one")
        accounts = {a.lower() for a in accounts}
    elif accounts is not None:
        raise NotAuthorized("an opening GO names no accounts: the trial's is a GO of its own")
    bound = go.get("max_order_usd")
    if bound is not None or scope == "trial":
        try:
            bound = Decimal(str(bound))
        except (InvalidOperation, ValueError):
            raise NotAuthorized(f"the GO's max_order_usd unreadable: {go.get('max_order_usd')!r}") from None
        if not bound.is_finite() or bound <= 0:
            raise NotAuthorized("the GO's max_order_usd must be a positive amount")
    return {"scope": scope, "accounts": accounts if scope == "trial" else None, "max_order_usd": bound,
            "not_after": end}


def authorized(environ=None, *, now_s: "float | None" = None, root=None, path=None, owner: int = 0) -> dict:
    """The GO in force for the release installed and the name served — else `NotAuthorized`, said."""
    import time
    env = os.environ if environ is None else environ
    origin = env.get("OI_PUBLIC_ORIGIN") or ""
    commit = installed(root, owner=owner)
    if path is None and env.get(GO_ENV):
        path = env[GO_ENV]
    go = read_go(path, commit=commit, origin=origin, now_s=time.time() if now_s is None else now_s, owner=owner)
    return dict(go, commit=commit, origin=origin)
