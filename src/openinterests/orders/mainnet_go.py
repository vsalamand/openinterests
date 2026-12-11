"""MAINNET TRADING, ONLY ON VINCENT'S GO FOR THE CODE ACTUALLY INSTALLED — never granted by the code to itself.

Capital contract, R7, point 2: « Le Mainnet n'est servi qu'après le GO d'ouverture de Vincent, nommant le commit et le
nom. » Vincent, 2026-11-22: « Un seul mécanisme, mais deux portées distinctes : mon essai privé, limité au compte et aux
bornes de mon futur GO, puis l'ouverture sur un GO distinct. Le mot de passe ne doit pas être la seule restriction de
l'essai privé. Le code doit vérifier la version réellement installée et ne pas pouvoir modifier sa propre
autorisation. »

THE VERSION INSTALLED (`installed`): the Mainnet release is the commit's frozen tree (`deploy/mainnet-env.sh`); root writes
its manifest at its build (`manifest_of`): the commit and, for every file of `src/`, `scripts/` and its own `.venv/` (the
libraries, installed without bytecode), its git blob id. A release is the commit's only when every listed file has its
blob id, no file of those trees is unlisted, NO FILE OR FOLDER IN THEM IS A LINK OUT OF THE RELEASE (but the venv's interpreter, a
link to the system's, itself root's and read-only), NO BYTECODE CACHE IS THERE, and every one of those files and folders, the
manifest, the release and every folder above it are root's and not writable by this process (Codex adversarial review of
b9c44969: content alone would let a writable file, a link out or a cached `.pyc` change what runs after the check).
Root stays trusted: what root writes, the GO included, is Vincent's word or nothing.

THE GO (`read_go`): a file root writes on Vincent's word (`/etc/openinterests-mainnet/go.json`; only
`deploy/mainnet-swap.sh` touches it, its `commit` field alone, under the GO in force — docs/machine/MAINNET-GO.md). It counts only when it is root's, neither it nor its folder writable by this process, and it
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
#: EVERY FIELD A GO MAY NAME (docs/machine/MAINNET-GO.md); any other refuses it
KEYS = frozenset({"scope", "network", "commit", "origin", "not_before", "not_after", "accounts", "max_order_usd"})
TREES = ("src", "scripts", ".venv")
#: THE VENV'S INTERPRETER: a link to the system's Python, the only link a release may hold
_INTERPRETER = re.compile(r"\.venv/bin/python[0-9.]*")
_HEX40 = re.compile(r"[0-9a-f]{40}")
_ADDRESS = re.compile(r"0x[0-9a-f]{40}")
_UTC = "%Y-%m-%dT%H:%M:%SZ"
#: WHO MUST OWN THE RELEASE AND THE GO, AND ABOVE WHICH FOLDER NOTHING IS CHECKED: root and `/` on the machine — a test's
#: own user and folder in the tests
OWNER = 0
TRUSTED_ABOVE = None


class NotAuthorized(ValueError):
    """No Mainnet trading: the reason, said."""


def blob(data: bytes) -> str:
    """Git's blob id of these bytes (`git hash-object`)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


#: THE PROOF READS EACH FILE BY PARTS OF THIS SIZE (Mainnet, 2026-11-25 14:27:35Z: the approval service and the signer,
#: each at its unit's MemoryMax — 150 and 60 MiB — and swapping, took about 20 s to listen: the release's largest file,
#: the browser driver of the venv, about 120 MB, was read whole and copied once more to be hashed — 370 MiB at its peak
#: on a copy of a release)
CHUNK = 1 << 20


def blob_of(path: Path) -> "str | None":
    """GIT'S BLOB ID OF THE FILE AT `path` (`blob` of its bytes), READ BY PARTS: at most CHUNK of it in memory, and the
    pages it read given back to the system once hashed (a service's memory counts them) — the same id as `blob` of
    its bytes. None when the bytes read are not as many as the file had when opened (changed meanwhile): no id, so
    never a manifest's."""
    with open(path, "rb", buffering=0) as f:
        before = os.fstat(f.fileno())
        size = before.st_size
        h, part, got = hashlib.sha1(b"blob %d\0" % size), bytearray(CHUNK), 0
        view = memoryview(part)
        while True:
            n = f.readinto(part)
            if not n:
                break
            h.update(view[:n])
            got += n
        #: NOTHING CHANGED WHILE IT WAS READ (Codex adversarial review of de0415d8: a part already hashed rewritten, its
        #: length kept): the same file, length, content and status times before and after, and the path still names it
        after = os.fstat(f.fileno())
        if hasattr(os, "posix_fadvise"):
            try:
                os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            except OSError:
                pass
    try:
        named = os.stat(path, follow_symlinks=False)
    except OSError:
        return None
    same = all(getattr(before, k) == getattr(after, k) == getattr(named, k)
               for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))
    return h.hexdigest() if got == size and same else None


def _walk(root: Path):
    """(relative path, is a link, is a folder) of everything under the release's trees, links never followed."""
    for top in TREES:
        base = root / top
        if not base.exists() and not base.is_symlink():
            continue
        yield top, base.is_symlink(), base.is_dir() and not base.is_symlink()
        for here, dirs, files in os.walk(base, followlinks=False):
            for name in dirs + files:
                p = Path(here) / name
                yield str(p.relative_to(root)), p.is_symlink(), p.is_dir() and not p.is_symlink()


def _files(root: Path) -> list:
    return sorted(rel for rel, link, folder in _walk(root) if not link and not folder)


def manifest_of(root, commit: str) -> dict:
    """The release's manifest, written by root at its build from the commit's extracted tree."""
    root = Path(root)
    files = {rel: blob_of(root / rel) for rel in _files(root)}
    changed = sorted(rel for rel, b in files.items() if b is None)
    if changed:
        raise ValueError(f"a file of the release changed while its manifest was written: {changed[0]}")
    return {"commit": commit, "files": files}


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


def installed(root=None, *, owner: "int | None" = None, trusted_above=None) -> str:
    """The commit of the release this code runs from — refused unless every file is that commit's, and nothing of it,
    nor any folder above it, can be changed by this process. `trusted_above`: a folder above which nothing is checked
    (a test's own); none on the machine, every folder up to `/`."""
    root = Path(root) if root is not None else Path(__file__).resolve().parents[3]
    owner = OWNER if owner is None else owner
    trusted_above = TRUSTED_ABOVE if trusted_above is None else trusted_above
    manifest = root / MANIFEST
    stop = Path(trusted_above).resolve() if trusted_above is not None else None
    for above in Path(root).resolve().parents:            # the nearest first, up to `/`
        if stop is not None and above == stop:
            break
        _guarded(above, owner, "a folder above the release")
    _guarded(root, owner, "the release")
    _guarded(manifest, owner, "the release's manifest")
    present = set()                                       # its files, from this one walk
    for rel, link, folder in _walk(root):
        if "__pycache__" in Path(rel).parts or rel.endswith((".pyc", ".pyo")):
            raise NotAuthorized(f"a bytecode cache in the release: {rel}")
        if link:
            target = (root / rel).resolve()
            inside = root.resolve() in target.parents
            if inside and target.relative_to(root.resolve()).parts[0] in TREES and target.exists():
                continue                                  # into the trees checked here (the venv's `lib64` → `lib`)
            if inside:
                #: Codex adversarial review of d7fffeb4: a link into the release but out of its checked trees (its data)
                #: would run code no manifest names, in a folder no guard reads
                raise NotAuthorized(f"a link in the release out of its checked trees: {rel}")
            if not _INTERPRETER.fullmatch(rel):
                raise NotAuthorized(f"a link in the release: {rel}")
            _guarded(target, owner, "the venv's interpreter")
            continue
        _guarded(root / rel, owner, "the release")
        if not folder:
            present.add(rel)
    try:
        m = json.loads(manifest.read_text())
        commit, files = m["commit"], m["files"]
    except (OSError, ValueError, KeyError, TypeError):
        raise NotAuthorized(f"the release's manifest unreadable: {manifest}") from None
    if not isinstance(commit, str) or not _HEX40.fullmatch(commit) or not isinstance(files, dict) or not files:
        raise NotAuthorized("the release's manifest names no commit or no file")
    if present != set(files):
        extra, gone = sorted(present - set(files)), sorted(set(files) - present)
        raise NotAuthorized(f"the release is not its commit's tree: {'added ' + extra[0] if extra else 'missing ' + gone[0]}")
    #: EACH FILE READ BY PARTS (`blob_of`): the start's memory far under the units' ceilings, whatever the file
    for rel, want in files.items():
        if not isinstance(want, str) or not _HEX40.fullmatch(want):
            raise NotAuthorized(f"the release's manifest names no blob id for {rel}")
        if blob_of(root / rel) != want:
            raise NotAuthorized(f"the release is not its commit's tree: {rel} changed")
    return commit


def _instant(v) -> float:
    try:
        return datetime.strptime(v, _UTC).replace(tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        raise NotAuthorized(f"the GO's window unreadable: {v!r}") from None


def read_go(path=None, *, commit: str, origin: str, now_s: float, owner: "int | None" = None) -> dict:
    """The GO in force now for this commit and this name: `{scope, accounts, max_order_usd, not_after}`."""
    owner = OWNER if owner is None else owner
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
    #: A KEY MISSPELT IS NEVER A BOUND DROPPED IN SILENCE (adversarial review of #1706: with the bound optional, a
    #: `"max_order": "50"` or a `null` bound would have let every entry through without a word)
    unknown = sorted(set(go) - KEYS)
    if unknown:
        raise NotAuthorized(f"the GO names unknown fields: {unknown}")
    if "max_order_usd" in go and go["max_order_usd"] is None:
        raise NotAuthorized("the GO's max_order_usd is null: name a bound or leave the field out")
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
    if bound is not None:                           # optional in both scopes (Vincent, 2026-12-11: no bound needed)
        try:
            bound = Decimal(str(bound))
        except (InvalidOperation, ValueError):
            raise NotAuthorized(f"the GO's max_order_usd unreadable: {go.get('max_order_usd')!r}") from None
        if not bound.is_finite() or bound <= 0:
            raise NotAuthorized("the GO's max_order_usd must be a positive amount")
    return {"scope": scope, "accounts": accounts if scope == "trial" else None, "max_order_usd": bound,
            "not_after": end}


def started(environ=None, *, root=None) -> dict:
    """WHAT MAINNET TRADING STARTS ON: the release installed, proven (`installed`), and the name served — NO GO ASKED
    (Vincent's objection to #1490, BLOCKER: a GO ended or removed must not keep a restarted service from closing a
    position; the GO is asked at every step that enables trading or adds exposure, `relay`)."""
    env = os.environ if environ is None else environ
    return {"commit": installed(root), "origin": env.get("OI_PUBLIC_ORIGIN") or ""}


def authorized(environ=None, *, now_s: "float | None" = None, root=None, path=None, owner: "int | None" = None) -> dict:
    """The GO in force for the release installed and the name served — else `NotAuthorized`, said."""
    import time
    env = os.environ if environ is None else environ
    origin = env.get("OI_PUBLIC_ORIGIN") or ""
    commit = installed(root, owner=owner)
    if path is None and env.get(GO_ENV):
        path = env[GO_ENV]
    go = read_go(path, commit=commit, origin=origin, now_s=time.time() if now_s is None else now_s, owner=owner)
    return dict(go, commit=commit, origin=origin)
