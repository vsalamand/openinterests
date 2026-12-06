"""THE TICKET NEVER SHOWS A SILENT, PRESSABLE-LOOKING ORDER (scene S-A rehearsal on Testnet D2, 2026-11-19: AVAX, Market
buy, Risk $0.40, the ticket said « Size 1.59–1.62 AVAX · $11–12 » and « Place order » was disabled with no reason —
the sheet, sized at the market's worst entry, refused « under Hyperliquid's +$10.00 minimum » and the reason was
dropped):

- a Market is sized as the order is sent — at the limit the quote sends (the size rule, `sizing.size_at` at the IOC
  limit) —, never refused for the worst entry its cap allows: a quote above the minimum is pressable, its Size line the
  quote's;
- a size the rule refuses — under Hyperliquid's minimum, rounding to zero — is said by the button, the Size line « — »,
  never a sentence above it, whether the page's price or the quote's limit refuses it;
- no reason is dropped: a sheet refused, a quote's inputs refused or a read that fails is said; a failure, in the
  existing words of a read that failed;
- the minimum is said without a sign: « $10.00 », not « +$10.00 »."""
from __future__ import annotations

import re

import pytest

from openinterests.orders import sizing
from tests.test_asset_page import scene, text
from tests.test_trade_block_never_blocked import _no_profile
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _ticket(tmp_path, risk, **kw):
    """The AVAX scene (Testnet price $10.500, ask $10.500): a Market buy, stop $10, Target $12, its risk typed."""
    s = scene(tmp_path)
    _no_profile(s)
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12", "risk": risk, **kw})
    return s


def _panel(s) -> str:
    return s.desk.asset_page("avax", "0").split('id="oiprep"')[1].split('<div class="tabs')[0]


def _go(panel: str) -> str:
    return re.search(r'<div class="bact">.*?</div></div></div>', panel).group(0)


def test_a_market_whose_quote_is_above_the_minimum_is_pressable_its_size_the_quote_s(tmp_path, sdk_types):
    """$0.55 at risk: $11.55 at the page's price, $11.05 at the quote's limit ($10.521), $9.54 at the worst entry its 1 %
    cap allows — the order sends the quote's, so the button is open and the Size line is the quote's."""
    s = _ticket(tmp_path, "0.55")
    panel = _panel(s)
    st = s.desk.asset("AVAX")
    q = st["figures"]["quote"]
    assert q and q["qty"] == "1.05" and q["limit_px"] == "10.521" and not st["why"]
    #: ITS SIZE IN ITS FIELD, ITS VALUE BESIDE IT (framing 74, lot 4: typed in place) — estimated at the price now, said
    #: by the ⓘ beside « Size », never « ≈ » before the figure (review 85's lot 2)
    assert 'value="1.05"' in panel and '<em class="szv">$11</em>' in panel
    assert '<span>Size<button type="button" class="oii" aria-label="More" data-tip="Estimated at the price now"' in panel
    assert re.search(r'<button type="button" class="go" data-go="place" data-quote="[0-9a-f]{32}">Place order</button>',
                     _go(panel))


@pytest.mark.parametrize("risk", ["0.5", "0.3"])
def test_a_size_under_the_minimum_is_said_at_its_size_never_above_the_button(tmp_path, sdk_types, risk):
    """$0.50: $10.50 at the page's price but $9.99 at the quote's limit; $0.30: under it at the page's price already.
    Either way the order cannot be sent: the refusal is said where the size is decided, under the Size row with its way
    back (mock-up 1796555864-7b22, C8, GO of 2026-12-06), « Place order » greyed, never a sentence above it; the Size
    line shows no size the order would not send."""
    s = _ticket(tmp_path, risk)
    panel = _panel(s)
    go = _go(panel)
    assert '<button type="button" class="go" disabled>Place order</button>' in go
    assert '<span class="szw">Under Hyperliquid&#x27;s $10 minimum</span>' in panel and "Reset size</button>" in panel
    assert 'class="why"' not in go and "data-quote" not in go
    assert "Size —" in text(panel)
    assert s.desk.asset("AVAX")["figures"].get("quote") is None


def test_the_minimum_is_said_without_a_sign():
    plan = {"initial_stop": "10", "direction": "long", "risk_budget": {"usd": "0.3", "allocated_usd": None}}
    size, why = sizing.size_at(plan, "10.5", 2)
    assert size is None and why == "the size at $0.30 risk is worth under Hyperliquid's $10.00 minimum"


def test_a_quote_not_read_says_so_on_its_button(tmp_path, sdk_types):
    """A read that fails while quoting: no quote, nothing to press — and the button says the existing words of a read
    that failed, never a silent « Place order » greyed."""
    s = _ticket(tmp_path, "0.6")

    def fails(*_a, **_k):
        raise OSError("unread")
    s.desk._quote_inputs = fails
    go = _go(_panel(s))
    assert '<button type="button" class="go" disabled>Testnet could not be read</button>' in go
    assert 'class="why"' not in go


def test_a_quote_s_inputs_refused_are_said(tmp_path, sdk_types):
    s = _ticket(tmp_path, "0.6")
    s.desk._quote_inputs = lambda *_a, **_k: "the authorisations prepared could not be read"
    go = _go(_panel(s))
    assert '<button type="button" class="go" disabled>The authorisations prepared could not be read</button>' in go


def test_a_sheet_refused_is_never_dropped(tmp_path, sdk_types, monkeypatch):
    """Whatever refuses the sheet Approve would propose, its reason reaches the block."""
    from openinterests.notify import recommendations as rt
    s = _ticket(tmp_path, "0.6")
    monkeypatch.setattr(rt, "prepared_sheet", lambda *a, **k: (None, "the buy limit is not representable on this "
                                                                      "contract"))
    st = s.desk.asset("AVAX")
    assert st["why"] == "the buy limit is not representable on this contract"
    assert 'data-go="place" disabled' in _go(_panel(s))


@pytest.mark.parametrize("risk, sent", [("0.55", True), ("0.5", False)])
def test_what_the_ticket_shows_is_what_approve_proposes(tmp_path, sdk_types, risk, sent):
    """THE SHEET AGREES WITH THE QUOTE: a Market whose quote passes is proposed at Approve; one refused is not, with the
    reason the button said."""
    s = _ticket(tmp_path, risk)
    out = s.desk.approve_asset("AVAX")
    assert bool(out.get("ok")) is sent, out
