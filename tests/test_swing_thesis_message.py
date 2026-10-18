"""« THESIS INVALID », SAID — LOT 5 (swing trader experience mandate §2, §7.4): the engine's event closes the position
by the circuit's own path and is said once by the trader's alert channel, with the close, the level and the hour —
and the close goes on when the message cannot be sent."""
from __future__ import annotations

from decimal import Decimal as D

from tests.test_after_fill_trader import H, THESIS, fill_ms, scene, write_invalid
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_thesis_invalid_is_said_once_with_its_close_level_and_hour(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path, monkeypatch, THESIS)
    write_invalid(s, close_ms=fill_ms(s) + H)
    for _ in range(3):
        s.tn.cycle(dt=11)
    said = [m for m in s.tn.sent if "Thesis invalid" in m]
    assert len(said) == 1 and "4H close 3.29 under C 3.30" in said[0] and s.tn.held() == 0
    #: ASKED, NOT DONE: « closing »; « Closed » only in the trade's message, once flat
    assert "closing the position" in said[0] and "closed" not in said[0].lower()
    assert any("Closed · Thesis exit" in m for m in s.tn.sent)


def test_the_close_goes_on_when_the_message_cannot_be_sent(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path, monkeypatch, THESIS)
    real = s.tn.trader.send

    def send(text):
        if "Thesis invalid" in text:
            raise ConnectionError("Telegram unreachable")
        return real(text)
    s.tn.trader.send = send
    write_invalid(s, close_ms=fill_ms(s) + H)
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0 and s.tn.log("closed")[0]["outcome"] == "thesis exit"
    assert not [m for m in s.tn.sent if "Thesis invalid" in m]


def test_a_close_left_incomplete_never_reads_closed(tmp_path, monkeypatch, sdk_types):
    """Half the position sold, then nothing: the alert said « closing », the rule's « not complete » says what remains
    open, and no message says Closed."""
    s = scene(tmp_path, monkeypatch, THESIS)
    s.tn.book.ioc_fraction = D("0.5")
    write_invalid(s, close_ms=fill_ms(s) + H)
    s.tn.cycle(dt=11)
    s.tn.book.ioc_fraction = D(0)
    for _ in range(8):
        s.tn.cycle(dt=11)
    assert s.tn.held() > 0
    assert [m for m in s.tn.sent if "Thesis invalid" in m and "closing the position" in m]
    assert [m for m in s.tn.sent if "thesis exit not complete" in m]
    assert not [m for m in s.tn.sent if "Closed" in m or "is closed" in m]
