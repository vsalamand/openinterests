"""THE SIGNED REQUEST'S EXPIRY IS NOT THE PROPOSAL'S — Builder framing 42, independent review of 2026-11-01.

How long an opportunity lasts and how fresh an authorization to send must be are two needs. A proposal without duration
carries `not_after` 2100 (`recommendations.NO_END_MS`); its signed request must not be valid until 2100. The request is
signed with `min(now + SIGNED_REQUEST_WINDOW_MS, not_after)`: bounded, never past the fiche, never extending it.
Everything is real except the signer, a strict double; the real SDK's payload is `test_wiring_sdk_contract`."""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import approved_order as AO
from openinterests.research.machine.l4 import lifecycle as LC
from openinterests.research.machine.l4 import registry as R
from tests.l4_signer_double import StrictSigner, transport
from tests.test_l4_approved_order import (APRES, ID, OUVERTURE, QUAND, _accord, _chemins, _envoyer,
                                          _fiche_ordre)
from tests.test_prepared_entry_port import CHILD, LIMIT, STOP, GroupedSigner, both
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

pytestmark = pytest.mark.usefixtures("sdk_types")

QUAND_MS = AO.millisecondes(QUAND)
ENDLESS = "2100-01-01T00:00:00Z"                        # `recommendations.NO_END_MS`, in the fiche's format


def test_the_window_is_thirty_seconds_and_no_user_parameter():
    assert AO.SIGNED_REQUEST_WINDOW_MS == 30_000
    assert AO.expiration_signee({"expires_after": AO.millisecondes(ENDLESS)}, QUAND_MS) == QUAND_MS + 30_000


def test_the_request_is_signed_for_the_window_from_now_not_until_the_fiche_s_end(tmp_path):
    _accord(tmp_path)
    signer = StrictSigner()
    _envoyer(tmp_path, signer)
    assert [a["expires_after"] for a in signer.appels] == [QUAND_MS + AO.SIGNED_REQUEST_WINDOW_MS]
    assert signer.expires_after is None


def test_a_proposal_without_duration_never_signs_a_request_valid_until_2100(tmp_path):
    _accord(tmp_path, not_after=ENDLESS)
    signer = StrictSigner()
    issue = _envoyer(tmp_path, signer)
    assert (issue["nature"], issue["issue"]) == ("exchange", "ack")
    assert [a["expires_after"] for a in signer.appels] == [QUAND_MS + 30_000]


def test_the_request_never_outlives_the_fiche(tmp_path):
    """Ten seconds before `not_after`, the window would pass it: the fiche's end bounds the request."""
    _accord(tmp_path)
    signer = StrictSigner()
    _envoyer(tmp_path, signer, now=lambda: "2026-09-15T23:59:49Z")
    assert [a["expires_after"] for a in signer.appels] == [AO.millisecondes("2026-09-15T23:59:59Z")]


def test_a_fiche_past_its_not_after_is_still_refused_and_nothing_is_signed(tmp_path):
    _accord(tmp_path)
    signer = StrictSigner()
    with pytest.raises(ExecutionRefusal, match="hors de sa fenêtre"):
        _envoyer(tmp_path, signer, now=lambda: APRES)
    assert signer.appels == [] and signer.expires_after is None


def test_the_grouped_prepared_call_is_bounded_too_and_its_expiry_cleared():
    signer = GroupedSigner(reponse=both())
    fiche = _fiche_ordre(**{**LIMIT, "not_after": ENDLESS})
    port = AO.ApprovedOrderPort(transport(signer), fiche, stop=STOP, child_cloid=CHILD, now=lambda: QUAND)
    assert port.place(dict(OUVERTURE))["outcome"] == "accepted"
    [call] = signer.appels
    assert call["verbe"] == "bulk" and call["expires_after"] == QUAND_MS + 30_000
    assert signer.expires_after is None
    port.cancel(CHILD, OUVERTURE["coin"])
    assert signer.appels[-1]["expires_after"] is None                    # a later call carries no expiry


def test_an_unreadable_clock_signs_nothing():
    signer = StrictSigner()
    port = AO.ApprovedOrderPort(transport(signer), _fiche_ordre(not_after=ENDLESS), now=lambda: "not a time")
    with pytest.raises(ExecutionRefusal, match="clock unreadable"):
        port.place(dict(OUVERTURE))
    assert signer.appels == [] and signer.expires_after is None


@pytest.mark.parametrize("answer", [
    {"status": "err", "response": "Action expired"},                    # an expired request, as an envelope error
    {"status": "ok"}])                                                   # an answer without its status
def test_an_unknown_answer_stays_unknown_and_is_never_resent(tmp_path, answer):
    _accord(tmp_path, not_after=ENDLESS)
    signer = StrictSigner(reponse=answer)
    issue = _envoyer(tmp_path, signer)
    assert (issue["nature"], issue["issue"]) == ("exchange", "undetermined")
    with pytest.raises(ExecutionRefusal):
        _envoyer(tmp_path, signer)                                       # consumed: one approval, one signed call
    assert len(signer.appels) == 1
    assert len([l for l in R.read(_chemins(tmp_path)[0])["lines"] if l.get("event") == "consommée"]) == 1


def test_a_raised_call_is_unknown_and_the_port_never_signs_twice():
    signer = StrictSigner(leve=TimeoutError("read timed out"))
    port = AO.ApprovedOrderPort(transport(signer), _fiche_ordre(not_after=ENDLESS), now=lambda: QUAND)
    assert port.place(dict(OUVERTURE))["outcome"] == "unknown"
    with pytest.raises(ExecutionRefusal, match="déjà émis"):
        port.place(dict(OUVERTURE))
    assert len(signer.appels) == 1 and signer.expires_after is None


def test_an_accepted_gtc_limit_rests_after_its_request_expired_no_cancel_no_change(tmp_path, monkeypatch):
    """Hyperliquid's `expiresAfter` gates the action's acceptance, not the order's life (SDK 0.24.0, `exchange.py`:
    « expires_after will cause actions to be rejected after that timestamp in milliseconds »; docs, exchange
    endpoint: « GTC (good til canceled) orders have no special behavior »). A contract-form limit, accepted, still
    rests hours after its signed request expired: the trader cancels nothing and changes nothing at that moment."""
    from openinterests.research.paper.model import utc
    import tests.test_recommendations_trader as RTT
    base = RTT.a_rec
    monkeypatch.setattr(RTT, "a_rec", lambda t, **o: base(
        t, order={"kind": "limit", "price": "3.30"}, ends={"contract": True, "fails": []},
        valid_until=utc(t + 3600), valid_until_ms=(t + 3600) * 1000, **o))
    s = RTT.RecTN(tmp_path)
    s.confirm()
    before = s.tn.sc.t
    s.tn.cycle(dt=2)
    p = s.proposal()
    [sent] = [c for c in s.tn.book.calls if c["verb"] in ("bulk", "order") and not c["reduce_only"]]
    signed_at = sent["expires_after"] - AO.SIGNED_REQUEST_WINDOW_MS
    assert before * 1000 <= signed_at <= s.tn.sc.t * 1000                 # signed now, for 30 s
    assert any(o["cloid"] == p["cloid"] for o in s.tn.book.resting.values())
    calls, log = len(s.tn.book.calls), len(s.tn.trader.ex.journal.read())
    s.tn.sc.t = sent["expires_after"] // 1000 + 4 * 3600                  # hours past the request's expiry
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.log("entry_cancel") == []
    assert any(o["cloid"] == p["cloid"] for o in s.tn.book.resting.values())
    assert not [c for c in s.tn.book.calls[calls:] if c["verb"] in ("cancel", "bulk", "order")]
    assert [l for l in s.tn.trader.ex.journal.read()[log:] if l.get("event") in ("target", "cancel", "ack")] == []
