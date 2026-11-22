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
        p.chmod(p.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def _unlocked(*paths):
    for p in paths:
        if p.exists():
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
    (root / G.MANIFEST).write_text(json.dumps(G.manifest_of(root, COMMIT)))
    dirs = [root, root / "src", root / "src" / "openinterests", root / "scripts", root / "scripts" / "machine"]
    files = [root / G.MANIFEST, *(p for p in root.rglob("*") if p.is_file())]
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
    assert G.installed(release, owner=ME) == COMMIT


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
        G.installed(release, owner=ME)


def test_a_release_the_service_could_rewrite_is_refused(release):
    _unlocked(release / "src" / "openinterests")
    with pytest.raises(G.NotAuthorized, match="writable"):
        G.installed(release, owner=ME)


def test_a_release_owned_by_another_than_root_is_refused(release):
    with pytest.raises(G.NotAuthorized, match="owned"):
        G.installed(release, owner=ME + 1)


# -- the GO ---------------------------------------------------------------------------------------------------------

def test_a_trial_go_names_its_accounts_and_its_bound(tmp_path):
    go = G.read_go(_go(tmp_path), commit=COMMIT, origin=ORIGIN, now_s=_inside(), owner=ME)
    assert go["scope"] == "trial" and go["accounts"] == {VINCENT} and str(go["max_order_usd"]) == "50"


@pytest.mark.parametrize("over, why", [
    ({"commit": "b" * 40}, "commit"), ({"origin": "https://other.example"}, "origin"),
    ({"network": "testnet"}, "network"), ({"scope": "everyone"}, "scope"),
    ({"accounts": None}, "accounts"), ({"accounts": []}, "accounts"), ({"accounts": ["0x12"]}, "accounts"),
    ({"max_order_usd": None}, "max_order_usd"), ({"max_order_usd": "0"}, "max_order_usd"),
    ({"max_order_usd": "lots"}, "max_order_usd"),
    ({"scope": "opening", "accounts": [VINCENT]}, "accounts"),
    ({"not_after": "2027-01-15T08:30:00Z"}, "window"), ({"not_before": "2027-01-15T10:00:00Z"}, "window"),
    ({"not_before": None}, "window"),
])
def test_a_go_that_does_not_name_exactly_this_is_refused(tmp_path, over, why):
    with pytest.raises(G.NotAuthorized, match=why):
        G.read_go(_go(tmp_path, **over), commit=COMMIT, origin=ORIGIN, now_s=_inside(), owner=ME)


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
    """The authorisation is Vincent's word, written by root on the machine — never by the code it authorises."""
    root = Path(__file__).resolve().parents[1]
    offenders = []
    for top in ("src", "scripts", "deploy"):
        for p in (root / top).rglob("*"):
            if p.is_file() and p.suffix in (".py", ".sh"):
                text = p.read_text(errors="replace")
                for name in ("go.json", "trading.env"):
                    for line in text.splitlines():
                        if name in line and any(w in line for w in ("write_text", "open(", "> ", ">>", "tee ", "install ")):
                            offenders.append(f"{p.relative_to(root)}: {line.strip()[:80]}")
    assert offenders == []
