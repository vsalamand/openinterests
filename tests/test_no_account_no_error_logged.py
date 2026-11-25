"""A VISITOR'S PAGE AND A PROCESS OF NOBODY ASK NO PERSONAL FILE (Mainnet's first day, 2026-11-25): every visitor
opening a strategy's page logged « ERROR no account named for a personal file » with a stack (`files.account` read the
risk profile with no address), and Markets' facts pass did the same once a pass (`columns.load`) — caught, the default
used, but an ERROR line that hides the real ones. No account named: no personal file asked, nothing logged."""
from __future__ import annotations

import logging

from openinterests.account import files
from openinterests.app import columns


def _errors(caplog) -> list:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]


def test_a_visitor_s_page_asks_no_risk_profile(tmp_path, caplog, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    asked = []
    with files.account(None, lambda: asked.append(1) or 3):
        assert files._ACCOUNT.get() == (None, None)          # unread: no dot on a guess
    assert asked == [] and _errors(caplog) == []


def test_an_account_s_page_still_reads_its_risk_profile(tmp_path):
    with files.account("0x" + "a" * 40, lambda: 2):
        assert files._ACCOUNT.get() == ("0x" + "a" * 40, 2)


def test_the_facts_pass_of_nobody_asks_the_default_columns_and_no_personal_file(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    asked = []

    def unnamed(root, net):                                  # the seam that logs at ERROR on the machine
        asked.append(root)
        raise files.NoAccount("no account named")
    monkeypatch.setattr(files, "_unnamed", unnamed)
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "markets_facts", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "markets_facts.py")
    mf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mf)
    assert mf._columns(tmp_path) == columns.default()
    assert asked == []
