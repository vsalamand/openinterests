"""A FRESH ENVIRONMENT RUNS ITS MINUTE (load bench L1, 2026-11-17: two defects its smoke runs found on an empty root).

A copy of the product started on an empty root — the beta's, the bench's — has no paper journal and no trader: no
market was ever read into the journal (the EMA driver is retired before any read) and no account is configured. Both
are its normal first state, never an error: the minute's render writes its pages, and the recommendations' notifier
names the operator's account when one is configured, and otherwise does nothing, said once in its journal."""
from __future__ import annotations

import importlib.util
import json
import logging
from pathlib import Path

import pytest

from openinterests.market.hl_info import Market
from tests.l4_telegram_double import TelegramDouble
from tests.paper_scene import ADRESSE, CHAT, JETON, Marche, closes_flip, tick_of

ROOT = Path(__file__).resolve().parents[1]


def _script(name):
    spec = importlib.util.spec_from_file_location(f"fresh_{name}", ROOT / "scripts" / "machine" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# -- 1 · the minute's render on an empty paper journal ---------------------------------------------------------------

def _paper_run(tmp_path, monkeypatch, *, t):
    paper = _script("paper")
    momentum = tmp_path / "momentum"
    momentum.mkdir(exist_ok=True)
    (tmp_path / "approval").mkdir(exist_ok=True)
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(momentum))
    environ = {"OI_PAPER_DIR": str(tmp_path / "paper"), "OI_APPROVAL_DIR": str(tmp_path / "approval"),
               "OI_TG_TOKEN_AGENT": JETON, "OI_TG_CHAT_AGENT": str(CHAT), "OI_PAPER_ACCOUNT": ADRESSE,
               "OI_MOMENTUM_DIR": str(momentum)}
    marche = Marche(closes_flip(), lambda: t)
    return paper.main(["run"], environ=environ, transport=TelegramDouble(jeton=JETON, chat=CHAT),
                      market=Market(post=marche.post, clock=lambda: t))


@pytest.mark.real_account
def test_an_empty_paper_journal_renders_its_minute_and_the_next(tmp_path, monkeypatch, caplog):
    """The bench's first finding: `paper.py run` on an empty journal retired its driver before any market read, then
    failed every minute on the absent market (`dashboard.page_home`); the VPS hid it behind its 157,728-line journal.
    No account configured either (no trader): the render reads no personal file and says no error."""
    t = tick_of(210) + 70
    with caplog.at_level(logging.INFO):
        assert _paper_run(tmp_path, monkeypatch, t=t) == 0
        site = tmp_path / "paper" / "site"
        #: MOMENTUM'S ROOT THERE, NO PLAN (#1532, Mainnet's first install, 2026-11-25): Markets, the style and the script
        #: written; the root's index.html a former address (`pages.FORMER`, Markets at /markets/)
        for page in ("journal.html", "performance.html", "catalogue.html", "snapshot.json", "markets/index.html",
                     "oi.js", "oi.css"):
            assert (site / page).is_file(), page
        assert not (site / "index.html").exists()
        assert _paper_run(tmp_path, monkeypatch, t=t + 60) == 0      # the next minute, on the journal it wrote
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR], caplog.text


def test_the_home_page_of_a_journal_that_never_read_a_market(tmp_path):
    """The derivation says no market as None until a candle is read (`derive._market`); a retired driver never reads
    one: the Positions page renders without it, as « Nothing open »."""
    from openinterests.app import dashboard
    from openinterests.simulation.model import driver_path
    from openinterests.simulation import derive as dv
    st = dv.State(driver_path().read_bytes())
    snap = dv.snapshot(st)
    assert snap["market"] is None
    page = dashboard.page_home(snap, dashboard.context(rendered=0, driver_sha="0" * 64))
    assert "Nothing open" in page


# -- 2 · the recommendations' notifier without a configured account --------------------------------------------------

OPERATOR = "0x" + "0a" * 20
TRADER = "0x" + "7b" * 20


def _notifier_root(tmp_path, *, trader=None, operator=None):
    root = tmp_path / "momentum"
    (root / "testnet").mkdir(parents=True)
    (tmp_path / "approval").mkdir()
    if trader:
        (root / "testnet" / "state.json").write_text(json.dumps({"account": trader}))
    if operator is not None:
        (root / "operator.json").write_text(operator if isinstance(operator, str) else json.dumps(operator))
    return root, {"OI_MOMENTUM_DIR": str(root), "OI_APPROVAL_DIR": str(tmp_path / "approval"),
                  "OI_TG_TOKEN_AGENT": JETON, "OI_TG_CHAT_AGENT": str(CHAT)}


def _named_by_the_run(monkeypatch):
    """The account each step of the run names: the ideas' recap and the recommendations' notifier, both replaced."""
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.notify import recommendations as rt
    from openinterests.account import files as account_files
    seen = []
    monkeypatch.setattr(ideas, "notify", lambda *a, **kw: seen.append(("ideas", account_files.named())) or [])

    class Notifier:
        def __init__(self, **kw):
            pass

        def run(self):
            seen.append(("recommendations", account_files.named()))
            return {}
    monkeypatch.setattr(rt, "Notifier", Notifier)
    return seen


@pytest.mark.real_account
def test_no_account_configured_the_notifier_does_nothing_and_says_it_once(tmp_path, capsys, caplog):
    """The bench's second finding: a fresh environment has no trader, so no configured account; the notifier failed
    every minute on `NoAccount` (its unit's `OnFailure` alert with it). Now: no personal file read, nothing sent, one
    line in its journal per run, exit 0."""
    _root, environ = _notifier_root(tmp_path)
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    with caplog.at_level(logging.INFO):
        for _ in range(2):                                          # two minutes, the same quiet run
            assert _script("recommendations_notify").main(environ, transport=double, clock=lambda: 1_789_000_000) == 0
            out = capsys.readouterr()
            lines = (out.out + out.err).strip().splitlines()
            assert lines == ["recommendations: no operator account configured — nothing notified"], lines
    assert not double.envoyes
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR], caplog.text


@pytest.mark.real_account
def test_the_notifier_names_the_operator_s_account_when_one_is_configured(tmp_path, monkeypatch, capsys):
    """Its address comes from `<root>/operator.json` (plans A4 §5 and A6 lot 1), never the trader's in its place."""
    _root, environ = _notifier_root(tmp_path, trader=TRADER, operator={"address": OPERATOR})
    seen = _named_by_the_run(monkeypatch)
    assert _script("recommendations_notify").main(environ, transport=TelegramDouble(jeton=JETON, chat=CHAT),
                                                  clock=lambda: 1_789_000_000) == 0
    assert seen == [("ideas", OPERATOR), ("recommendations", OPERATOR)]


@pytest.mark.real_account
def test_without_an_operator_file_the_single_mode_names_the_configured_account_as_today(tmp_path, monkeypatch):
    """Today's Testnet has no `operator.json`: in « single » mode the operator is the configured account, as before."""
    _root, environ = _notifier_root(tmp_path, trader=TRADER)
    monkeypatch.delenv("OI_ACCOUNT_MODE", raising=False)
    seen = _named_by_the_run(monkeypatch)
    assert _script("recommendations_notify").main(environ, transport=TelegramDouble(jeton=JETON, chat=CHAT),
                                                  clock=lambda: 1_789_000_000) == 0
    assert seen == [("ideas", TRADER), ("recommendations", TRADER)]


@pytest.mark.real_account
def test_in_session_mode_without_an_operator_file_the_trader_s_account_is_never_taken(tmp_path, monkeypatch, capsys):
    """« session » mode: the trader's account is one account among others, never the operator by default (plan A4 §5):
    nothing is notified, said once."""
    _root, environ = _notifier_root(tmp_path, trader=TRADER)
    monkeypatch.setenv("OI_ACCOUNT_MODE", "session")
    seen = _named_by_the_run(monkeypatch)
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    assert _script("recommendations_notify").main(environ, transport=double, clock=lambda: 1_789_000_000) == 0
    assert seen == [] and not double.envoyes
    assert "no operator account configured" in capsys.readouterr().out


@pytest.mark.real_account
@pytest.mark.parametrize("written", ["{", "[]", json.dumps({"address": "0x123"}), json.dumps({"address": None}),
                                     json.dumps({"address": "0x" + "0g" * 20})])
def test_an_operator_file_that_names_no_address_is_a_refusal_never_none(tmp_path, monkeypatch, capsys, written):
    """A file there that does not name one address is a misconfiguration: refused (2), named — never read as « no
    operator », never the configured account in its place."""
    _root, environ = _notifier_root(tmp_path, trader=TRADER, operator=written)
    seen = _named_by_the_run(monkeypatch)
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    assert _script("recommendations_notify").main(environ, transport=double, clock=lambda: 1_789_000_000) == 2
    assert seen == [] and not double.envoyes
    assert "refused: " in capsys.readouterr().err


@pytest.mark.real_account
@pytest.mark.parametrize("unread", ["folder", "rights", "bytes"])
def test_an_operator_file_there_but_unread_is_a_refusal_never_the_trader(tmp_path, monkeypatch, capsys, unread):
    """Codex review of b03212ba: a folder in its place, rights that forbid it, bytes that are no text — a refusal (2),
    named, never an exception every minute, never the configured account in its place."""
    root, environ = _notifier_root(tmp_path, trader=TRADER)
    path = root / "operator.json"
    if unread == "folder":
        path.mkdir()
    elif unread == "bytes":
        path.write_bytes(b"\xff\xfe\x00")
    else:
        path.write_text(json.dumps({"address": OPERATOR}))
        real = Path.read_text

        def refused(self, *a, **kw):
            if self == path:
                raise PermissionError(13, "Permission denied", str(self))
            return real(self, *a, **kw)
        monkeypatch.setattr(Path, "read_text", refused)
    seen = _named_by_the_run(monkeypatch)
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    assert _script("recommendations_notify").main(environ, transport=double, clock=lambda: 1_789_000_000) == 2
    assert seen == [] and not double.envoyes
    assert "refused: " in capsys.readouterr().err



# -- 3 · Testnet's listing, written whole (plan A4, lot 2) -------------------------------------------------------------

def test_testnet_s_listing_is_written_whole_or_not_at_all(tmp_path, monkeypatch):
    """Fable's review m1: Ideas reads the listing while the notifier writes it — replaced in one step (`os.replace`), a
    write that fails leaves the one before, never half of one."""
    import io
    import os
    import urllib.request
    from openinterests.app import pages
    path = tmp_path / pages.LISTING_FILE
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"at_ms": 0, "markets": ["ETH"]}))
    universe = json.dumps({"universe": [{"name": "BTC"}, {"name": "SOL"}]}).encode()
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: io.BytesIO(universe))
    with monkeypatch.context() as m:
        m.setattr(os, "replace", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
        with pytest.raises(OSError):
            pages._testnet_listing(tmp_path, 1_789_000_000_000)
    assert json.loads(path.read_text()) == {"at_ms": 0, "markets": ["ETH"]}
    assert pages._testnet_listing(tmp_path, 1_789_000_000_000) == frozenset({"BTC", "SOL"})
    assert json.loads(path.read_text()) == {"at_ms": 1_789_000_000_000, "markets": ["BTC", "SOL"]}
