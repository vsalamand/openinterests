"""A POSITION IS CLOSED AFTER A RESTART, WHATEVER THE GO (Vincent's objection to #1490, BLOCKER: « les sorties sans GO ne
survivent pas au redémarrage du service […] position existante puis GO expiré ou retiré, redémarrer et vérifier que
les entrées restent refusées tandis que la clôture reste possible. Préserver le refus d'une version altérée et
l'interdiction d'activer un nouveau compte sans GO. »).

On a release proven as installed (`tests/test_mainnet_go.release`, the owner required this test's user): the account
enabled and holding a position under a trial GO; the GO then ended, or removed; the service started again on the same
disk — its entries refused, a new account's enabling refused, its close done; an altered release refuses the start."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal as D

import pytest

from openinterests.orders import mainnet_go as G
from openinterests.orders import relay as RL
from tests.test_mainnet_go import COMMIT, ME, ORIGIN, VINCENT, _locked, _unlocked, release  # noqa: F401 — fixture
from tests.test_orders_relay import A, B, call, enable, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk, run, step


def _utc(s: float) -> str:
    return datetime.fromtimestamp(s, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def mainnet(t, release, tmp_path, monkeypatch):
    """The relay `t` started again as Mainnet's, on the proven release, under a trial GO naming A."""
    monkeypatch.setattr(G, "OWNER", ME)
    monkeypatch.setattr(G, "TRUSTED_ABOVE", release.parents[1])
    monkeypatch.setenv("OI_PUBLIC_ORIGIN", ORIGIN)
    folder = tmp_path / "etc"
    folder.mkdir()
    go = folder / "go.json"
    monkeypatch.setenv(G.GO_ENV, str(go))

    def write(**body):
        _unlocked(folder, go)
        if body:
            go.write_text(json.dumps({"scope": "trial", "network": "mainnet", "commit": COMMIT, "origin": ORIGIN,
                                      "not_before": _utc(t.clock_.t - 60), "not_after": _utc(t.clock_.t + 3600),
                                      "accounts": [A], "max_order_usd": "1000", **body}))
        elif go.exists():
            go.unlink()
        _locked(folder, *([go] if go.exists() else []))
    write(scope="trial")
    t.desk = Desk()

    def start():
        """The service started (again) on the same disk: a new relay, its sessions and test seams carried over."""
        r = RL.Trading(t.root, net="mainnet", signer=t.signer, hl=t.hl_, clock=t.clock_, desk=t.desk, release=release)
        r._recover_l1, r._recover_typed = t._recover_l1, t._recover_typed
        r.l1_signed, r.typed_signed = t.l1_signed, t.typed_signed
        r.store, r.cookies, r.clock_, r.hl_ = t.store, t.cookies, t.clock_, t.hl_
        return r
    return start, write


@pytest.mark.parametrize("how", ["ended", "removed"])
def test_after_a_restart_without_a_go_in_force_the_position_is_closed_and_nothing_enters(mainnet, how):
    start, write = mainnet
    m = start()
    enable(m)                                                # A enabled under the trial
    m.hl_.position, m.hl_.entry = D("2"), D("10.5")          # holding
    if how == "ended":
        write(not_after=_utc(m.clock_.t - 1))
    else:
        write()
    again = start()                                          # restarted: it starts, its GO not asked
    assert step(again, "enter", gid="c" * 32)[:2] == (403, {"say": "Trading is not open."})
    assert call(again, RL.APPROVAL_PATH, {}, who="B")[:2] == (403, {"say": "Trading is not open."})
    assert run(again, "close", gid="e" * 32) == (200, {"done": True, "say": "Closed"})
    assert again.hl_.position == 0


def test_an_altered_release_still_refuses_the_start(mainnet, release):
    start, _write = mainnet
    pkg = release / "src" / "openinterests"
    _unlocked(pkg, pkg / "relay.py")
    (pkg / "relay.py").write_text("SENT = 2\n")
    _locked(pkg / "relay.py", pkg)
    with pytest.raises(ValueError, match="mainnet"):
        start()


def test_no_go_no_new_account_enabled_even_right_after_a_start(mainnet):
    start, write = mainnet
    write()
    m = start()
    assert call(m, RL.APPROVAL_PATH, {}, who="A")[:2] == (403, {"say": "Trading is not open."})
