"""MAINNET TRADING ONLY ON VINCENT'S GO, FOR THE CODE ACTUALLY INSTALLED, NEVER SELF-GRANTED (capital contract, R7, point 2:
« Le Mainnet n'est servi qu'après le GO d'ouverture de Vincent, nommant le commit et le nom »; Vincent, 2026-11-22: « Un
seul mécanisme, mais deux portées distinctes : mon essai privé, limité au compte et aux bornes de mon futur GO, puis
l'ouverture sur un GO distinct. Le mot de passe ne doit pas être la seule restriction de l'essai privé. Le code doit
vérifier la version réellement installée et ne pas pouvoir modifier sa propre autorisation. »).

The release is the commit's frozen tree (`deploy/mainnet-env.sh`), its manifest written by root at its build: every
file of `src/` and `scripts/` and its git blob id. The GO is a file root writes on Vincent's word; nothing in this
repository writes it. Here, in folders of the test's own, the owner the code requires is this test's user."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from openinterests.orders import mainnet_go as G

ME = os.getuid()

COMMIT = "a" * 40
ORIGIN = "https://openinterests.trade"
VINCENT = "0x" + "1" * 40
NOW = 1_800_000_000


def _locked(*paths):
    for p in paths:
        if p.is_symlink():                                  # a link's mode is its target's: never through it
            continue
        p.chmod(p.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def _unlocked(*paths):
    for p in paths:
        if p.exists() and not p.is_symlink():
            p.chmod(p.stat().st_mode | stat.S_IWUSR)


@pytest.fixture
def release(tmp_path):
    """A frozen release: two modules, a script, its manifest — the tree and the manifest read-only to the process."""
    root = tmp_path / "releases" / COMMIT
    (root / "src" / "openinterests").mkdir(parents=True)
    (root / "scripts" / "machine").mkdir(parents=True)
    (root / "src" / "openinterests" / "__init__.py").write_text("")
    (root / "src" / "openinterests" / "relay.py").write_text("SENT = 1\n")
    (root / "scripts" / "machine" / "approval.py").write_text("print('service')\n")
    #: its venv: a library, and its interpreter, a link to the system's Python
    site = root / ".venv" / "lib" / "python3.12" / "site-packages"
    site.mkdir(parents=True)
    (site / "eth_lib.py").write_text("SIGN = 1\n")
    (root / ".venv" / "bin").mkdir()
    system_py = tmp_path / "usr" / "python3.12"               # the system's Python: outside the release, read-only
    system_py.parent.mkdir()
    system_py.write_text("#!/bin/sh\n")
    (root / ".venv" / "bin" / "python").symlink_to(system_py)
    (root / G.MANIFEST).write_text(json.dumps(G.manifest_of(root, COMMIT)))
    dirs = [root.parent, root, *(p for p in root.rglob("*") if p.is_dir() and not p.is_symlink())]
    files = [root / G.MANIFEST, system_py, *(p for p in root.rglob("*") if p.is_file() and not p.is_symlink())]
    _locked(*files, *dirs)
    yield root
    _unlocked(*dirs, *files)


def _go(tmp_path, **over) -> Path:
    folder = tmp_path / "etc"
    folder.mkdir(exist_ok=True)
    _unlocked(folder)
    body = {"scope": "trial", "network": "mainnet", "commit": COMMIT, "origin": ORIGIN,
            "not_before": "2027-01-15T08:00:00Z", "not_after": "2027-01-15T12:00:00Z",
            "accounts": [VINCENT], "max_order_usd": "50", **over}
    body = {k: v for k, v in body.items() if v is not None}
    path = folder / "go.json"
    _unlocked(path)
    path.write_text(json.dumps(body))
    _locked(path, folder)
    return path


AT = 1_800_000_000 + 0    # replaced per test by an instant inside the GO's window
INSIDE = 1_800_000_000


@pytest.fixture(autouse=True)
def _restore(tmp_path):
    yield
    _unlocked(*(p for p in tmp_path.rglob("*")), tmp_path)


def _inside() -> float:
    from datetime import datetime, timezone
    return datetime(2027, 1, 15, 9, 0, tzinfo=timezone.utc).timestamp()


# -- the version installed ------------------------------------------------------------------------------------------

def test_the_installed_commit_is_read_from_its_manifest_when_every_file_is_its_own(release):
    assert G.installed(release, owner=ME, trusted_above=release.parents[1]) == COMMIT


@pytest.mark.parametrize("change", ["a module changed", "a module added", "a module removed", "no manifest"])
def test_a_release_that_is_not_its_commit_s_tree_is_refused(release, change):
    pkg = release / "src" / "openinterests"
    _unlocked(release, pkg, *pkg.iterdir(), release / G.MANIFEST)
    if change == "a module changed":
        (pkg / "relay.py").write_text("SENT = 2\n")
    elif change == "a module added":
        (pkg / "extra.py").write_text("x = 1\n")
    elif change == "a module removed":
        (pkg / "relay.py").unlink()
    else:
        (release / G.MANIFEST).unlink()
    _locked(release, pkg, *pkg.iterdir(), *([release / G.MANIFEST] if (release / G.MANIFEST).exists() else []))
    with pytest.raises(G.NotAuthorized):
        G.installed(release, owner=ME, trusted_above=release.parents[1])


def test_a_release_the_service_could_rewrite_is_refused(release):
    _unlocked(release / "src" / "openinterests")
    with pytest.raises(G.NotAuthorized, match="writable"):
        G.installed(release, owner=ME, trusted_above=release.parents[1])


def test_a_release_owned_by_another_than_root_is_refused(release):
    with pytest.raises(G.NotAuthorized, match="owned"):
        G.installed(release, owner=ME + 1, trusted_above=release.parents[1])


# -- the GO ---------------------------------------------------------------------------------------------------------

def test_a_trial_go_names_its_accounts_and_its_bound(tmp_path):
    go = G.read_go(_go(tmp_path), commit=COMMIT, origin=ORIGIN, now_s=_inside(), owner=ME)
    assert go["scope"] == "trial" and go["accounts"] == {VINCENT} and str(go["max_order_usd"]) == "50"


@pytest.mark.parametrize("over, why", [
    ({"commit": "b" * 40}, "commit"), ({"origin": "https://other.example"}, "origin"),
    ({"network": "testnet"}, "network"), ({"scope": "everyone"}, "scope"),
    ({"accounts": None}, "accounts"), ({"accounts": []}, "accounts"), ({"accounts": ["0x12"]}, "accounts"),
    ({"max_order_usd": "0"}, "max_order_usd"), ({"max_order": "50"}, "unknown fields"),
    ({"max_order_usd ": "50"}, "unknown fields"),
    ({"max_order_usd": "lots"}, "max_order_usd"),
    ({"scope": "opening", "accounts": [VINCENT]}, "accounts"),
    ({"not_after": "2027-01-15T08:30:00Z"}, "window"), ({"not_before": "2027-01-15T10:00:00Z"}, "window"),
    ({"not_before": None}, "window"),
])
def test_a_go_that_does_not_name_exactly_this_is_refused(tmp_path, over, why):
    with pytest.raises(G.NotAuthorized, match=why):
        G.read_go(_go(tmp_path, **over), commit=COMMIT, origin=ORIGIN, now_s=_inside(), owner=ME)


def test_a_trial_go_may_name_no_bound(tmp_path):
    """Vincent, 2026-12-11: « j'ai pas besoin de limite, de borne de valeur [...] Tout ce que je veux, c'est juste qu'il y
    ait un gatekeeping sur l'enable trading » — a trial names its accounts; its bound per order is optional, as an
    opening's: none written, no bound applied."""
    go = G.read_go(_go(tmp_path, accounts=[VINCENT, "0x" + "2e" * 20], max_order_usd=None), commit=COMMIT,
                   origin=ORIGIN, now_s=_inside(), owner=ME)
    assert go["scope"] == "trial" and go["accounts"] == {VINCENT, "0x" + "2e" * 20} and go["max_order_usd"] is None


def test_a_null_bound_is_refused_never_read_as_none(tmp_path):
    """Adversarial review of #1706: with the bound optional, `"max_order_usd": null` would have read as no bound."""
    path = _go(tmp_path)
    body = json.loads(path.read_text())
    body["max_order_usd"] = None
    _unlocked(path.parent)
    _unlocked(path)
    path.write_text(json.dumps(body))
    _locked(path, path.parent)
    with pytest.raises(G.NotAuthorized, match="null"):
        G.read_go(path, commit=COMMIT, origin=ORIGIN, now_s=_inside(), owner=ME)


def test_an_opening_go_names_no_account(tmp_path):
    go = G.read_go(_go(tmp_path, scope="opening", accounts=None, max_order_usd=None), commit=COMMIT, origin=ORIGIN,
                   now_s=_inside(), owner=ME)
    assert go["scope"] == "opening" and go["accounts"] is None and go["max_order_usd"] is None


def test_a_go_the_service_could_write_is_refused(tmp_path):
    path = _go(tmp_path)
    _unlocked(path)
    with pytest.raises(G.NotAuthorized, match="writable"):
        G.read_go(path, commit=COMMIT, origin=ORIGIN, now_s=_inside(), owner=ME)


def test_a_go_in_a_folder_the_service_could_write_is_refused(tmp_path):
    path = _go(tmp_path)
    _unlocked(path.parent)
    with pytest.raises(G.NotAuthorized, match="writable"):
        G.read_go(path, commit=COMMIT, origin=ORIGIN, now_s=_inside(), owner=ME)


def test_a_go_owned_by_another_than_root_is_refused(tmp_path):
    with pytest.raises(G.NotAuthorized, match="owned"):
        G.read_go(_go(tmp_path), commit=COMMIT, origin=ORIGIN, now_s=_inside(), owner=ME + 1)


def test_no_go_no_trading(tmp_path):
    with pytest.raises(G.NotAuthorized, match="no GO"):
        G.read_go(tmp_path / "absent.json", commit=COMMIT, origin=ORIGIN, now_s=_inside(), owner=ME)


def test_nothing_in_the_repository_writes_the_go_or_the_trading_switch():
    """The authorisation is Vincent's word, written by root on the machine — never by the code it authorises. One
    exception, Vincent's of 2026-11-29: `deploy/mainnet-swap.sh`, which rewrites the GO's `commit` field alone and puts
    the switch back from its own copy (tests/test_mainnet_swap.py)."""
    root = Path(__file__).resolve().parents[1]
    offenders = []
    for top in ("src", "scripts", "deploy"):
        for p in (root / top).rglob("*"):
            if p == root / "deploy" / "mainnet-swap.sh":
                continue
            if p.is_file() and p.suffix in (".py", ".sh"):
                text = p.read_text(errors="replace")
                for name in ("go.json", "trading.env"):
                    for line in text.splitlines():
                        if name in line and any(w in line for w in ("write_text", "open(", "> ", ">>", "tee ", "install ")):
                            offenders.append(f"{p.relative_to(root)}: {line.strip()[:80]}")
    assert offenders == []


def test_every_file_of_the_release_must_be_out_of_the_service_s_reach(release):
    """Codex adversarial review of b9c44969: a file the service can write, its bytes still the commit's, passed."""
    f = release / "src" / "openinterests" / "relay.py"
    _unlocked(f)
    with pytest.raises(G.NotAuthorized, match="writable"):
        G.installed(release, owner=ME, trusted_above=release.parents[1])


@pytest.mark.parametrize("where", ["a module", "a folder"])
def test_a_link_in_the_release_is_refused(release, where, tmp_path):
    """A module linked to a folder the service writes would change after the check."""
    outside = tmp_path / "writable"
    outside.mkdir()
    pkg = release / "src" / "openinterests"
    _unlocked(pkg)
    if where == "a module":
        (outside / "x.py").write_text("x = 1\n")
        (pkg / "x.py").symlink_to(outside / "x.py")
    else:
        (pkg / "sub").symlink_to(outside)
    _locked(pkg)
    with pytest.raises(G.NotAuthorized, match="a link in the release"):
        G.installed(release, owner=ME, trusted_above=release.parents[1])


def test_a_bytecode_cache_in_the_release_is_refused(release):
    """A cached `.pyc` would run other code than the source the manifest proves."""
    pkg = release / "src" / "openinterests"
    _unlocked(pkg)
    (pkg / "__pycache__").mkdir()
    (pkg / "__pycache__" / "relay.cpython-312.pyc").write_bytes(b"\x00" * 16)
    _locked(pkg / "__pycache__" / "relay.cpython-312.pyc", pkg / "__pycache__", pkg)
    with pytest.raises(G.NotAuthorized, match="bytecode"):
        G.installed(release, owner=ME, trusted_above=release.parents[1])


def test_a_library_of_the_venv_changed_is_refused(release):
    """The venv's libraries run before any check: their files are the manifest's too."""
    lib = release / ".venv" / "lib" / "python3.12" / "site-packages" / "eth_lib.py"
    _unlocked(lib)
    lib.write_text("SIGN = 2\n")
    _locked(lib)
    with pytest.raises(G.NotAuthorized, match="changed"):
        G.installed(release, owner=ME, trusted_above=release.parents[1])


@pytest.mark.parametrize("size", [0, 1, (1 << 20) - 1, 1 << 20, (1 << 20) + 1, 3 * (1 << 20) + 5])   # around CHUNK
def test_a_file_read_by_parts_has_git_s_blob_id(tmp_path, size):
    """`blob_of` reads by parts what `blob` hashes whole: the same id, git's (`git hash-object`)."""
    data = os.urandom(size)
    (tmp_path / "f").write_bytes(data)
    assert G.blob_of(tmp_path / "f") == G.blob(data)
    if size == 1:
        import subprocess
        got = subprocess.run(["git", "hash-object", str(tmp_path / "f")], capture_output=True, text=True)
        assert got.returncode != 0 or got.stdout.strip() == G.blob(data)


def test_the_release_s_proof_holds_one_part_of_a_file_in_memory_whatever_its_size(release):
    """MAINNET, 2026-11-25 14:27:35Z: the approval service and the signer took about 20 s to listen after a restart, each
    at its unit's MemoryMax (150 and 60 MiB) and swapping — the proof read each file whole and hashed a copy of it: the
    venv's browser driver, about 120 MB, 240 MB at once; 370 MiB at its peak on a copy of a release. Now by parts: a
    release holding a 48 MiB library is proven with a few MiB more at most — every file still its commit's."""
    import tracemalloc
    site = release / ".venv" / "lib" / "python3.12" / "site-packages"
    big = site / "driver.bin"
    _unlocked(site, release, release / G.MANIFEST)
    big.write_bytes(os.urandom(48 << 20))
    (release / G.MANIFEST).write_text(json.dumps(G.manifest_of(release, COMMIT)))
    _locked(big, site, release, release / G.MANIFEST)
    tracemalloc.start()
    try:
        assert G.installed(release, owner=ME, trusted_above=release.parents[1]) == COMMIT
        _now, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 4 << 20, f"{peak / (1 << 20):.1f} MiB at its peak"
    #: ITS LAST BYTE CHANGED: refused, as before
    _unlocked(big)
    with open(big, "r+b") as f:
        f.seek(-1, 2)
        last = f.read(1)
        f.seek(-1, 2)
        f.write(bytes([last[0] ^ 1]))
    _locked(big)
    with pytest.raises(G.NotAuthorized, match="driver.bin changed"):
        G.installed(release, owner=ME, trusted_above=release.parents[1])


@pytest.mark.parametrize("want", [None, "", "x" * 40, 1])
def test_a_manifest_naming_no_blob_id_for_a_file_is_refused(release, want):
    """A file with no id read (`blob_of` None) never matches a manifest's: the manifest names a blob id for each."""
    m = json.loads((release / G.MANIFEST).read_text())
    m["files"]["src/openinterests/relay.py"] = want
    _unlocked(release, release / G.MANIFEST)
    (release / G.MANIFEST).write_text(json.dumps(m))
    _locked(release / G.MANIFEST, release)
    with pytest.raises(G.NotAuthorized, match="no blob id"):
        G.installed(release, owner=ME, trusted_above=release.parents[1])


@pytest.mark.parametrize("how", ["a part already hashed rewritten, its length kept", "the path given another file"])
def test_a_file_changed_while_read_gets_no_blob_id(tmp_path, monkeypatch, how):
    """Codex adversarial review of de0415d8: read by parts, a part already hashed could be rewritten — its length kept —
    and the file still get its former id. Now the same file, length and times before and after, and the path still
    naming it — else no id."""
    import builtins
    path = tmp_path / "lib.so"
    path.write_bytes(os.urandom(3 * (1 << 20)))
    want = G.blob(path.read_bytes())
    real_open = builtins.open

    class Reader:
        def __init__(self, f):
            self.f, self.n = f, 0

        def __getattr__(self, k):
            return getattr(self.f, k)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return self.f.__exit__(*a)

        def readinto(self, b):
            got = self.f.readinto(b)
            self.n += 1
            if self.n == 1:                                 # its first part hashed: changed behind it
                if how.startswith("a part"):
                    with real_open(path, "r+b") as w:
                        w.write(b"\0" * 16)
                else:
                    (tmp_path / "other").write_bytes(path.read_bytes())
                    os.replace(tmp_path / "other", path)
            return got
    monkeypatch.setattr(G, "open", lambda p, *a, **k: Reader(real_open(p, *a, **k)), raising=False)
    assert G.blob_of(path) is None
    monkeypatch.undo()
    assert G.blob_of(path) == G.blob(path.read_bytes()) and (how.startswith("the path") or G.blob_of(path) != want)


def test_a_file_whose_length_moves_while_read_gets_no_blob_id(tmp_path, monkeypatch):
    """Its bytes not as many as when it was opened (changed while read): no id — never a manifest's, the release
    refused."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "f").write_bytes(b"SENT = 1\n")
    real = os.fstat

    def fstat(fd):
        st = real(fd)
        return os.stat_result((*st[:6], st.st_size + 1, *st[7:]))
    monkeypatch.setattr(G.os, "fstat", fstat)
    assert G.blob_of(tmp_path / "src" / "f") is None
    with pytest.raises(ValueError, match="changed while"):
        G.manifest_of(tmp_path, COMMIT)


def test_a_folder_above_the_release_the_service_could_write_is_refused(release):
    _unlocked(release.parent)
    with pytest.raises(G.NotAuthorized, match="above the release"):
        G.installed(release, owner=ME, trusted_above=release.parents[1])


def test_a_link_inside_the_release_is_checked_where_it_points(release):
    """The venv's `lib64` → `lib` (Linux): a link that stays inside the release is not a way out."""
    venv = release / ".venv"
    _unlocked(venv)
    (venv / "lib64").symlink_to(venv / "lib")
    _locked(venv)
    assert G.installed(release, owner=ME, trusted_above=release.parents[1]) == COMMIT


@pytest.mark.parametrize("case", ["out of the checked trees", "named as bytecode"])
def test_a_link_inside_the_release_must_point_into_its_checked_trees_and_never_be_bytecode(release, case):
    """Codex adversarial review of d7fffeb4: a link to the release's data (no manifest, no guard), or a link named .pyc."""
    pkg = release / "src" / "openinterests"
    _unlocked(release, pkg)
    if case == "out of the checked trees":
        (release / "data").mkdir()
        (release / "data" / "extra.py").write_text("x = 1\n")
        (pkg / "extra.py").symlink_to(release / "data" / "extra.py")
        why = "out of its checked trees"
    else:
        (pkg / "relay.cpython-312.pyc").symlink_to(pkg / "relay.py")
        why = "bytecode"
    _locked(release, pkg)
    with pytest.raises(G.NotAuthorized, match=why):
        G.installed(release, owner=ME, trusted_above=release.parents[1])
