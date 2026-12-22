"""THE GREEN DOT ON « PORTFOLIO », MEASURED (epic history report, S5: HR-REQ-100 to HR-REQ-104, HR-REQ-107,
HR-REQ-112; Vincent, 2026-12-16: « ok je valide les cinq recommandations », the third). One test per row of the
story's I/O matrix, on `usage.dot` and the route (`web_decide.Desk.history_dot`), on synthetic records built as the
pass builds them (`tests/test_your_trades.record`); the page's script by its text. No browser test in the repository:
`scripts/test_impact_guard.py` refuses one for this surface (Vincent, 2026-12-07); its journeys were played in a
browser at delivery, said in the pull request."""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from openinterests.account import files as af, history as AH, insights as I
from openinterests.app import ui, usage, web_decide, your_trades as Y
from tests.test_your_trades import A, NET, NOW, karim, many, ms, record

#: THE FIRST COMPLETE READ: 16 Dec 2026 (the baseline's time, as `insights.run` writes it)
FIRST = ms(2026, 12, 16)
#: A VIEW BEFORE THE MONTH ENDS: the last full month November, without a trade in `many`
DEC = ms(2026, 12, 20)


def read(ts, *, at=FIRST, superseded=(), **kw) -> dict:
    """A RECORD WITH ITS FIRST COMPLETE READ: `baseline` at `at`, older baselines in `superseded`."""
    rec = record(ts, **kw)
    rec["baseline"] = {"version": I.VERSION, "at_ms": at}
    if superseded:
        rec["superseded"] = [{"version": 1, "at_ms": x} for x in superseded]
    return rec


def counts(root) -> dict:
    """The dot's counts in the account's usage, summed over the days."""
    out = {}
    for day in usage.load(root).values():
        for k, n in day.items():
            if k.startswith("dot|"):
                out[k] = out.get(k, 0) + n
    return out


def state(root) -> dict:
    return json.loads((af.mine(root) / usage.DOT_FILE).read_text())


# -- HR-REQ-100: the first read ---------------------------------------------------------------------------------------

def test_the_first_complete_read_holding_a_trade_raises_the_dot_once_counted_once(tmp_path):
    rec = read(karim())
    with af.account(A):
        assert usage.dot(tmp_path, rec, now_ms=DEC) == {"portfolio": True, "month": False}
        assert usage.dot(tmp_path, rec, now_ms=DEC + 60_000) == {"portfolio": True, "month": False}
        assert counts(tmp_path) == {"dot|first|raised": 1}
        assert state(tmp_path) == {"first_ms": FIRST, "portfolio": "first", "recap": None, "recap_new": False}


def test_the_first_read_s_time_is_the_oldest_baseline_superseded():
    assert Y.first_read_ms(read(karim(), at=FIRST, superseded=(ms(2026, 12, 2), ms(2026, 12, 9)))) == ms(2026, 12, 2)
    assert Y.first_read_ms(record(karim())) is None


# -- HR-REQ-102: kept from any page, cleared by the Portfolio tab -------------------------------------------------------

def test_kept_on_every_read_cleared_by_the_portfolio_tab_the_clear_counted_with_its_cause(tmp_path):
    rec = read(karim())
    with af.account(A):
        for _page in ("risk", "journal", "home"):
            assert usage.dot(tmp_path, rec, now_ms=DEC)["portfolio"] is True
        assert usage.dot(tmp_path, rec, now_ms=DEC, seen="portfolio") == {"portfolio": False, "month": False}
        assert usage.dot(tmp_path, rec, now_ms=DEC, seen="portfolio") == {"portfolio": False, "month": False}
        assert usage.dot(tmp_path, rec, now_ms=DEC)["portfolio"] is False
        assert counts(tmp_path) == {"dot|first|raised": 1, "dot|first|cleared": 1}


def test_a_dot_raised_by_the_very_read_that_says_portfolio_seen_is_shown_not_cleared(tmp_path):
    """Independent review of d4bc7153: the history pass starts on Portfolio; its first dot is drawn, never counted seen
    before it was, and cleared at the next opening."""
    rec = read(karim())
    with af.account(A):
        assert usage.dot(tmp_path, rec, now_ms=DEC, seen="portfolio") == {"portfolio": True, "month": False}
        assert counts(tmp_path) == {"dot|first|raised": 1}
        assert usage.dot(tmp_path, rec, now_ms=DEC + 60_000, seen="portfolio") == {"portfolio": False, "month": False}
        assert counts(tmp_path) == {"dot|first|raised": 1, "dot|first|cleared": 1}


def test_a_recap_already_new_at_the_first_read_is_one_dot_counted_once_as_the_first_read_s(tmp_path):
    rec = read(many(14))                                # first read 16 Dec, first view in January
    with af.account(A):
        assert usage.dot(tmp_path, rec, now_ms=NOW) == {"portfolio": True, "month": True}
        assert usage.dot(tmp_path, rec, now_ms=NOW + 60_000, seen="portfolio") == {"portfolio": False, "month": True}
        assert counts(tmp_path) == {"dot|first|raised": 1, "dot|first|cleared": 1}


# -- HR-REQ-101, HR-REQ-103, HR-REQ-112: the month ends ------------------------------------------------------------------

def test_a_month_ended_after_the_first_read_raises_both_dots_once_last_month_clears_its_own(tmp_path):
    rec = read(many(14))                                # 14 trades, 5 of them in December 2026
    with af.account(A):
        assert usage.dot(tmp_path, rec, now_ms=DEC) == {"portfolio": True, "month": False}
        assert usage.dot(tmp_path, rec, now_ms=DEC, seen="portfolio") == {"portfolio": False, "month": False}
        assert usage.dot(tmp_path, rec, now_ms=NOW) == {"portfolio": True, "month": True}
        assert usage.dot(tmp_path, rec, now_ms=NOW + 60_000) == {"portfolio": True, "month": True}
        assert usage.dot(tmp_path, rec, now_ms=NOW, seen="portfolio") == {"portfolio": False, "month": True}
        #: « LAST MONTH » OPENED: its dot alone (HR-REQ-112)
        assert usage.dot(tmp_path, rec, now_ms=NOW, seen="month") == {"portfolio": False, "month": False}
        assert usage.dot(tmp_path, rec, now_ms=NOW + 86_400_000) == {"portfolio": False, "month": False}
        assert counts(tmp_path) == {"dot|first|raised": 1, "dot|first|cleared": 1, "dot|month|raised": 1,
                                    "dot|month|cleared": 1}
        assert state(tmp_path)["recap"] == Y.month_id((2026, 12))


def test_last_month_opened_while_the_portfolio_dot_is_up_clears_only_its_own(tmp_path):
    rec = read(many(14))
    with af.account(A):
        usage.dot(tmp_path, rec, now_ms=DEC)
        usage.dot(tmp_path, rec, now_ms=DEC, seen="portfolio")
        assert usage.dot(tmp_path, rec, now_ms=NOW) == {"portfolio": True, "month": True}
        assert usage.dot(tmp_path, rec, now_ms=NOW, seen="month") == {"portfolio": True, "month": False}
        assert counts(tmp_path) == {"dot|first|raised": 1, "dot|first|cleared": 1, "dot|month|raised": 1}


def test_the_month_dot_goes_once_its_month_is_no_longer_the_last_full_one(tmp_path):
    rec = read(many(14))
    with af.account(A):
        usage.dot(tmp_path, rec, now_ms=DEC, seen="portfolio")
        assert usage.dot(tmp_path, rec, now_ms=NOW)["month"] is True
        #: FEBRUARY: January holds no trade — no new recap, December's no longer the last full month
        assert usage.dot(tmp_path, rec, now_ms=ms(2027, 2, 3)) == {"portfolio": True, "month": False}


# -- HR-REQ-101: no monthly dot ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("case,rec,now", [
    ("month ended before the first read", lambda: read(many(14), at=ms(2027, 1, 3)), NOW),
    ("last full month without a trade", lambda: read(many(14)), DEC),
    ("under 10 trades", lambda: read(karim()), NOW),
])
def test_no_monthly_dot(tmp_path, case, rec, now):
    with af.account(A):
        assert usage.dot(tmp_path, rec(), now_ms=now) == {"portfolio": True, "month": False}
        assert counts(tmp_path) == {"dot|first|raised": 1}


# -- HR-REQ-78, HR-REQ-80: no figure, no dot ---------------------------------------------------------------------------

@pytest.mark.parametrize("case,rec", [
    ("no trade", lambda: dict(record([]), baseline={"at_ms": FIRST})),
    ("fills read stopped", lambda: dict(read(many(14)), last={"status": I.NOT_READ, "at_ms": NOW})),
    ("no record yet", lambda: None),
    ("trades, no complete read", lambda: record(many(14), status=I.PARTIAL)),
])
def test_nothing_raised_nothing_shown_nothing_written(tmp_path, case, rec):
    with af.account(A):
        assert usage.dot(tmp_path, rec(), now_ms=NOW) == {"portfolio": False, "month": False}
        assert usage.dot(tmp_path, rec(), now_ms=NOW, seen="portfolio") == {"portfolio": False, "month": False}
        assert counts(tmp_path) == {} and not (af.mine(tmp_path) / usage.DOT_FILE).exists()


def test_a_dot_raised_is_hidden_while_the_history_is_not_read_and_never_cleared_unseen(tmp_path):
    rec = read(many(14))
    with af.account(A):
        assert usage.dot(tmp_path, rec, now_ms=NOW)["portfolio"] is True
        failed = dict(rec, last={"status": I.NOT_READ, "at_ms": NOW})
        assert usage.dot(tmp_path, failed, now_ms=NOW, seen="portfolio") == {"portfolio": False, "month": False}
        assert usage.dot(tmp_path, rec, now_ms=NOW) == {"portfolio": True, "month": True}
        assert "dot|month|cleared" not in counts(tmp_path) and "dot|first|cleared" not in counts(tmp_path)


# -- HR-REQ-104: per account, per UTC day, the state never overwritten --------------------------------------------------

def test_each_account_its_own_state_and_counts_per_utc_day(tmp_path):
    rec = read(many(14))
    with af.account(A):
        usage.dot(tmp_path, rec, now_ms=DEC)
        usage.dot(tmp_path, rec, now_ms=NOW, seen="portfolio")
        assert usage.load(tmp_path) == {"2026-12-20": {"dot|first|raised": 1},
                                        #: THE CLEAR CARRIES THE CAUSE OF THE DOT DRAWN: the first read's, up since
                                        "2027-01-05": {"dot|month|raised": 1, "dot|first|cleared": 1}}
    with af.account("0x" + "d4" * 20):
        assert usage.load(tmp_path) == {} and not (af.mine(tmp_path) / usage.DOT_FILE).exists()


def test_a_state_that_no_longer_reads_is_set_aside_never_overwritten(tmp_path):
    with af.account(A):
        path = af.mine(tmp_path) / usage.DOT_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{not json")
        assert usage.dot(tmp_path, read(karim()), now_ms=DEC)["portfolio"] is True
        assert [p.read_text() for p in path.parent.glob(usage.DOT_FILE + ".unread-*")] == ["{not json"]
        assert state(tmp_path)["portfolio"] == "first"


def test_the_dot_s_counts_are_the_server_s_alone():
    for what in (("dot", "first", "raised"), ("dot", "month", "cleared")):
        with pytest.raises(ValueError):
            usage.key(*what)
    with pytest.raises(ValueError):
        usage.dot(None, None, now_ms=NOW, seen="home")


# -- the route --------------------------------------------------------------------------------------------------------

def _desk(root, at_ms):
    return SimpleNamespace(service=SimpleNamespace(_momentum=root), clock=lambda: at_ms / 1000)


def test_the_route_reads_and_clears_the_account_s_own_dot_a_visitor_refused(tmp_path, monkeypatch):
    import openinterests.execution.network as network
    monkeypatch.setattr(network, "current", lambda: NET)
    desk = _desk(tmp_path, DEC)
    with af.account(A):
        AH._keep(AH.folder(tmp_path, NET) / I.FILE, read(karim()))
        assert web_decide.Desk.history_dot(desk) == (200, {"ok": True, "portfolio": True, "month": False})
        for bad in ({}, {"seen": "home"}, {"seen": 3}, {"seen": None}, []):
            assert web_decide.Desk.history_dot(desk, bad)[0] == 400
        assert counts(tmp_path) == {"dot|first|raised": 1}
        assert web_decide.Desk.history_dot(desk, {"seen": "portfolio"}) == (
            200, {"ok": True, "portfolio": False, "month": False})
        assert counts(tmp_path) == {"dot|first|raised": 1, "dot|first|cleared": 1}
        monkeypatch.setattr(usage, "_bump", lambda *a, **k: (_ for _ in ()).throw(OSError(28, "No space left")))
        AH._keep(AH.folder(tmp_path, NET) / I.FILE, read(many(14)))
        assert web_decide.Desk.history_dot(_desk(tmp_path, NOW)) == (503, {"ok": False, "say": "Not saved"})
        #: ITS COUNT NOT WRITTEN, THE STATE AS IT WAS: the month raised and counted at the next read
        assert state(tmp_path)["recap"] is None and state(tmp_path)["portfolio"] is None
        monkeypatch.undo()
        monkeypatch.setattr(network, "current", lambda: NET)
        assert web_decide.Desk.history_dot(_desk(tmp_path, NOW))[1]["month"] is True
        assert counts(tmp_path)["dot|month|raised"] == 1
    assert web_decide.Desk.history_dot(desk)[0] == 401
    assert web_decide.Desk.history_dot(desk, {"seen": "portfolio"})[0] == 401


def test_the_dot_route_is_an_account_s_own_get_and_post():
    from openinterests.account.request import OWN
    assert web_decide.ROUTES[("GET", web_decide.HISTORY_DOT_PATH)] == OWN
    assert web_decide.ROUTES[("POST", web_decide.HISTORY_DOT_PATH)] == OWN


# -- the drawing ------------------------------------------------------------------------------------------------------

def test_the_page_script_draws_the_design_system_s_dot_spoken_new_and_the_risk_dots_keep_their_own_logic():
    #: THE MODULE'S PARTS, NEVER THE ASSETS' BUNDLE (it imports the asset's page: `tests/test_local_tests.py` keeps that
    #: selection targeted); the bundle holds the script, `tests/test_momentum_ui.py` counting its reads
    js = ui.LIVE_JS
    assert '<i class="odot" data-oi-new aria-label="New"></i>' in ui.DOT_JS
    assert '"/api/history/dot"' in ui.DOT_JS and "localStorage" not in ui.DOT_JS
    #: THE RISK PROFILE'S `steps()` NEVER TAKES A « NEW » DOT; THE MINUTE'S SWAP DRAWS THEM AGAIN
    steps = re.search(r"function steps\(\)\{.*?\n", js).group(0)
    assert '".odot:not([data-oi-new])"' in steps and 'querySelectorAll(".odot")' not in steps
    assert "pg.innerHTML=served;steps();tabs();if(window.oiPfDraw)window.oiPfDraw();if(window.oiNewDraw)" in js
    css = ui.CSS
    for rule in ('nav.desk a[href="portfolio/"],nav.tabs a[href="portfolio/"]{position:relative}',
                 'nav.desk a[href="portfolio/"] .odot{top:0;right:-9px}',
                 'nav.tabs a[href="portfolio/"] .odot{top:12px;right:auto;left:calc(50% + 12px)}',
                 ".mdn.idot{display:inline-flex;align-items:center;gap:6px}.mdn.idot .odot{position:static}"):
        assert rule in css
