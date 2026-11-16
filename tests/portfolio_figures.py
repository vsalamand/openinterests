"""Portfolio's render figures for a test (plan A2, lot L1): they are the render's own, in a context variable, no longer
module globals a test can assign. `given(monkeypatch, VALUE=…, SPOT=…)` makes Portfolio rendered in the test read
them over the current ones; monkeypatch puts everything back after the test."""
from __future__ import annotations

from contextvars import ContextVar

from openinterests.research.momentum_breakout import portfolio_page


def given(monkeypatch, **values):
    unknown = set(values) - set(portfolio_page._EMPTY)
    assert not unknown, f"unknown Portfolio figures {sorted(unknown)}"
    monkeypatch.setattr(portfolio_page, "_SCOPE",
                        ContextVar("oi_portfolio_scope_test", default={**portfolio_page._SCOPE.get(), **values}))
