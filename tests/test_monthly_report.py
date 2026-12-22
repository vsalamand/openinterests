"""THE MONTHLY REPORT ON PORTFOLIO (epic value measure, story 2.2; framing 96-value-measure, drawn on the served page in
framing 100-monthly-report, Vincent 2026-12-21: « Ok pour les mquattes du rapportmensuel »): « Your trades » one panel,
the month end's R between the month tile and « All trades », drawn from `account.month_ends`' record, computing none.
One test per row of the story's Verification table."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.account import files as af, history as AH, insights as I, month_ends as ME
from openinterests.app import portfolio_page as pf, your_trades as Y
from tests.test_your_trades import A, GAP, NET, NOW, many, record, texts, tiles

LG = {"insights": 1, "profiles": "aaaaaaaaaaaa", "month_ends": "bbbbbbbbbbbb"}


def end_of(month: str) -> int:
    y, m = map(int, month.split("-"))
    y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return int(datetime(y, m, 1, tzinfo=timezone.utc).timestamp() * 1000)


def result(r, trades=30, se="9.02", shows_r=True, logic=LG, flags=(), status=ME.COMPLETE) -> dict:
    return {"dollars": {"dollars": "-1.07", "trades": 30}, "r": {"r": r, "trades": trades}, "se": se,
            "shows_r": shows_r, "logic": logic, "flags": list(flags), "flags_status": status}


def ends(months: dict, logic=LG, through=None) -> dict:
    """A MONTH-END RECORD AS STORY 2.1 WRITES IT: `{month: its current}`."""
    return {"logic": logic, "through_ms": through or end_of("2026-12"),
            "months": {m: {"end_ms": end_of(m), "superseded": [], "current": c} for m, c in sorted(months.items())}}


#: 0x8e99'S MONTH ENDS ON MAINNET (framing 100, `dec-second`): April to December, R from April
FALL = {"2026-04": "-3.73", "2026-05": "-8.17", "2026-06": "-10.41", "2026-07": "-14.06", "2026-08": "-14.06",
        "2026-09": "-14.06", "2026-10": "-14.06", "2026-11": "-14.06", "2026-12": "-15.08"}


def panel(html: str) -> str:
    return re.search(r'<div class="vmrow vmr\d">.*?(?=<section class="rsec ilist irv"|</section>)', html, re.S).group(0)


# -- VM-REQ-27 to VM-REQ-30, VM-REQ-33: the panel with the month end's R ------------------------------------------------

def test_the_month_end_s_r_between_the_month_tile_and_all_trades_its_sample_its_se_its_day_and_every_month_end():
    rec = record(many(12))
    got = Y.block(rec, now_ms=NOW, ends=ends({m: result(r) for m, r in FALL.items()}))
    p = panel(got)
    assert p.startswith('<div class="vmrow vmr3">')
    assert p.index('data-t="month"') < p.index('class="vmp vmrp"') < p.index('data-t="all"')
    col = re.search(r'<a class="vmp vmrp".*?</a>', p, re.S).group(0)
    assert texts(col)[:4] == ["Last 30 with stop", Y.R_TIP, "−15.08R", "±9.02R"]
    assert texts(col)[-1] == "Dec 31" and 'href="portfolio/journal/"' in col
    #: EVERY MONTH END FROM THE FIRST THAT SHOWED R, OLDEST FIRST (departure 1), each said on a tap
    assert re.findall(r'data-tip="([^"]+)"', col)[1:] == [
        "Apr 30: −3.73R", "May 31: −8.17R", "Jun 30: −10.41R", "Jul 31: −14.06R", "Aug 31: −14.06R", "Sep 30: −14.06R",
        "Oct 31: −14.06R", "Nov 30: −14.06R", "Dec 31: −15.08R"]
    assert [x for x in texts(col) if re.fullmatch(r"[A-Z][a-z]{2}", x)] == [
        "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    #: ONE SCALE FROM ZERO: the deepest bar the area's 30 px, the others in proportion
    heights = [float(x) for x in re.findall(r'class="vb oii neg"[^>]*height:([\d.]+)px', col)]
    assert heights[-1] == 30.0 and abs(heights[0] - 30 * 3.73 / 15.08) < 0.1
    #: THE TILES' R LINE COUNTS « WITH STOP » (departure 6), NO « · » AND « WINS » IN « YOUR TRADES » (round 9)
    assert " · " not in got and " won" not in got


def test_ten_month_ends_at_most_none_under_two_a_dollars_only_month_end_gives_no_bar():
    rec = record(many(12))
    months = {f"{2025 + (i + 10) // 12}-{(i + 10) % 12 + 1:02d}": result(f"-{i + 1}.00") for i in range(14)}
    assert list(months)[-1] == "2026-12"
    col = panel(Y.block(rec, now_ms=NOW, ends=ends(months)))
    assert col.count('class="vb oii') == 10 and "Mar 31: −5.00R" in col and "Feb 28: −4.00R" not in col
    one = panel(Y.block(rec, now_ms=NOW, ends=ends({"2026-12": result("-6.34", trades=29, se="6.02")})))
    assert "Last 29 with stop" in one and "−6.34R" in one and "vbars" not in one
    gap = dict(FALL, **{"2026-06": result("-10.41", shows_r=False)})
    col = panel(Y.block(rec, now_ms=NOW, ends=ends({m: v if isinstance(v, dict) else result(v) for m, v in gap.items()})))
    assert col.count('class="vb oii') == 8 and "Jun 30" not in col


# -- VM-REQ-31, VM-REQ-32: dollars only ----------------------------------------------------------------------------------

def test_dollars_only_the_two_tiles_alone_no_r_column():
    rec = record(many(12))
    got = Y.block(rec, now_ms=NOW, ends=ends({"2026-12": result("0.25", trades=4, shows_r=False)}))
    p = panel(got)
    assert p.startswith('<div class="vmrow vmr2">') and "vmrp" not in p and "with stop" not in texts(p)[0]
    assert list(tiles(got)) == ["month", "all"]


# -- VM-REQ-28: the report only with the month's recap --------------------------------------------------------------------

def test_no_trade_closed_in_the_month_all_trades_alone_no_r_column_whatever_the_record():
    rec = record(many(12))
    got = Y.block(rec, now_ms=datetime(2027, 3, 5, tzinfo=timezone.utc).timestamp() * 1000,
                  ends=ends({"2027-02": result("-1.00")}))
    assert panel(got).startswith('<div class="vmrow vmr1">') and "vmrp" not in got


# -- C4, VM-REQ-37, VM-REQ-39: a result of the current logic only -----------------------------------------------------------

def test_a_kept_month_end_of_another_logic_shows_while_the_file_is_current_none_while_stale_and_a_pass_due():
    """Adversarial review of 3bb98e7f, finding 1: a month end no longer computable (a history cut at 10,000 fills) keeps
    its result of the former logic, the value a complete pass chose to keep: shown while the file is up to date; hidden
    only while the file is stale and a pass is due (`hide_logic`, the code's logic)."""
    rec = record(many(12))
    old = dict(LG, month_ends="0" * 12)
    mixed = {m: result(r, logic=old if m == "2026-05" else LG) for m, r in FALL.items()}
    col = panel(Y.block(rec, now_ms=NOW, ends=ends(mixed)))
    assert col.count('class="vb oii') == 9 and "May 31: −8.17R" in col
    kept = Y.block(rec, now_ms=NOW, ends=ends({"2026-12": result("-15.08", logic=old)}))
    assert "Last 30 with stop" in kept and "−15.08R" in kept
    #: THE FILE STALE, A PASS DUE: no value of another logic than the code's
    col = panel(Y.block(rec, now_ms=NOW, ends=ends(mixed, logic=old), hide_logic=LG))
    assert col.count('class="vb oii') == 8 and "May 31" not in col
    got = Y.block(rec, now_ms=NOW, ends=ends({"2026-12": result("-15.08", logic=old)}, logic=old), hide_logic=LG)
    assert "vmrp" not in got and panel(got).startswith('<div class="vmrow vmr2">')


# -- VM-REQ-34, VM-REQ-23 to VM-REQ-25, VM-REQ-35: a profile turned losing ------------------------------------------------

def _flag(p) -> dict:
    return {k: p[k] for k in ("key", "name", "n", "won", "mark", "dollars", "trades")}


def test_a_flag_among_what_costs_rows_carries_the_pill_in_the_place_of_its_mark_and_opens_its_recorded_trades():
    ts = many(12)
    rec = record(ts)
    listed = rec["profiles"]["costs"][0]
    listed["mark"] = "steady"
    assert f'{GAP}steady</div>' in Y.block(rec, now_ms=NOW)
    flagged = dict(_flag(listed), trades=listed["trades"][:2], n=2, won=0)
    me = ends({"2026-12": result("-15.08", flags=[flagged])})
    got = Y.block(rec, now_ms=NOW, ends=me)
    fid = Y.flag_id("2026-12", flagged)
    assert fid.startswith("f-2026-12-") and f'href="portfolio/journal/?f={fid}"' in got
    row = re.search(rf'<a class="row hold jrow irow" href="portfolio/journal/\?f={fid}">.*?</a>', got, re.S).group(0)
    assert Y.TURNED in row and "steady" not in row                     # the pill in the place of the mark (departure 7)
    assert "vmflag" not in got                                          # no row across the panel
    f = Y.filters(rec, now_ms=NOW, ends=me)[fid]
    assert (f["group"], f["name"]) == ("", Y.plain_name(listed["name"]))       # by its address, in no menu
    held = [t for t in Y.trades(rec) if pf.trade_href(t) in f["hrefs"]]
    assert Y.stats(held) == (2, 0, sum(D(str(t["net"])) for t in ts if t["k"] in flagged["trades"]))
    assert sorted(f["hrefs"]) == sorted(pf.trade_href(t) for t in ts if t["k"] in flagged["trades"])


def test_a_flag_outside_what_costs_rows_sits_across_the_panel_with_its_sample_and_mark_pending_or_none_nothing():
    ts = many(12)
    rec = record(ts)
    gone = {"key": [["market", "ZEC"], ["side", "Shorts"]], "name": "Shorts · ZEC", "n": 10, "won": 2,
            "mark": "mixed", "dollars": "-307.84", "trades": [t["k"] for t in ts[:3]]}
    got = Y.block(rec, now_ms=NOW, ends=ends({"2026-12": result("-15.08", flags=[gone])}))
    across = re.search(r'<div class="vmflag">.*?</a></div>', got, re.S).group(0)
    assert texts(across)[:4] == ["Shorts, ZEC", "Turned losing", "10 trades  2 wins  mixed", "−$307.84"]
    assert f'?f={Y.flag_id("2026-12", gone)}"' in across
    for status, flags in ((ME.PENDING, [gone]), (ME.COMPLETE, [])):
        none = Y.block(rec, now_ms=NOW, ends=ends({"2026-12": result("-15.08", flags=flags, status=status)}))
        assert "vmturn" not in none and "vmflag" not in none


# -- AD-27: one read, loading in the render that started the pass, never on an absent or unreadable record ----------------

def _keep(root, insights_rec, me=None, raw=None):
    AH._keep(AH.folder(root, NET) / I.FILE, insights_rec)
    p = ME.path(root, NET)
    if raw is not None:
        p.write_text(raw)
    elif me is not None:
        AH._keep(p, me)


def test_portfolio_reads_the_record_loading_only_in_the_render_that_started_the_pass_absent_or_unreadable_as_served(
        tmp_path, monkeypatch):
    rec = record(many(12))
    passes = {"due": True}
    monkeypatch.setattr(I, "due", lambda root, net, now_ms: passes["due"])
    with af.account(A):
        current = ends({m: result(r, logic=ME.logic()) for m, r in FALL.items()}, logic=ME.logic())
        _keep(tmp_path, rec, current)
        for due in (False, True):
            got = pf.yours(tmp_path, A, now_ms=NOW, due=due, net=NET, rec=rec)[0]
            assert "Last 30 with stop" in got and "aria-busy" not in got
        #: A RECORD OF ANOTHER LOGIC (story 2.3) OR MISSING THE LAST MONTH END: loading in the signed view whose pass is
        #: due (`insights.due`, the rule by which the view starts it), never in the minute's render
        for stale in (dict(current, logic=LG), dict(current, through_ms=end_of("2026-11"))):
            _keep(tmp_path, rec, stale)
            passes["due"] = True
            assert Y.R_LOADING in pf.yours(tmp_path, A, now_ms=NOW, due=True, net=NET, rec=rec)[0]
            assert Y.R_LOADING not in pf.yours(tmp_path, A, now_ms=NOW, due=False, net=NET, rec=rec)[0]
            #: NO PASS DUE (the last one failed within the minute): the recorded value, never a skeleton (adversarial
            #: review of 3bb98e7f, finding 2)
            passes["due"] = False
            got = pf.yours(tmp_path, A, now_ms=NOW, due=True, net=NET, rec=rec)[0]
            assert Y.R_LOADING not in got and "Last 30 with stop" in got and "−15.08R" in got
        #: THE FILE OF ANOTHER LOGIC, A PASS DUE, THE MINUTE'S RENDER: no value of another logic than the code's
        _keep(tmp_path, rec, dict(current, logic=LG, months={m: dict(e, current=dict(e["current"], logic=LG))
                                                             for m, e in current["months"].items()}))
        passes["due"] = True
        got = pf.yours(tmp_path, A, now_ms=NOW, due=False, net=NET, rec=rec)[0]
        assert "vmrp" not in got and Y.R_LOADING not in got
        for raw in ("{truncated", "[]"):
            _keep(tmp_path, rec, raw=raw)
            got = pf.yours(tmp_path, A, now_ms=NOW, due=True, net=NET, rec=rec)[0]
            assert panel(got).startswith('<div class="vmrow vmr2">') and "aria-busy" not in got
        ME.path(tmp_path, NET).unlink()
        got = pf.yours(tmp_path, A, now_ms=NOW, due=True, net=NET, rec=rec)[0]
        assert panel(got).startswith('<div class="vmrow vmr2">') and "aria-busy" not in got


def test_a_due_check_that_raises_is_not_due_your_trades_still_drawn(tmp_path, monkeypatch):
    """Delta review of 9ba45eb6: `insights.due` reads journal.json and the kept fills; one unreadable never takes « Your
    trades » and the journal's filters with it: not due, the recorded value."""
    rec = record(many(12))

    def broken(root, net, now_ms):
        raise ValueError("fills line malformed")
    monkeypatch.setattr(I, "due", broken)
    with af.account(A):
        stale = ends({m: result(r, logic=LG) for m, r in FALL.items()}, logic=LG)
        _keep(tmp_path, rec, stale)
        block, filters = pf.yours(tmp_path, A, now_ms=NOW, due=True, net=NET, rec=rec)
        assert "Your trades" in block and filters and Y.R_LOADING not in block
        assert "Last 30 with stop" in block and "−15.08R" in block


# -- VM-REQ-36, VM-REQ-38, VM-REQ-19: no row waiting, every figure as recorded, no band word -------------------------------

def test_no_row_for_r_avoided_or_protected_no_approximation_no_band_word():
    rec = record(many(12))
    me = ends({m: dict(result(r), band="below", sqn="-2.10") for m, r in FALL.items()})
    got = Y.block(rec, now_ms=NOW, ends=me)
    assert not re.search(r"≈|≤|avoided|protected|Below|Passable|Good|Excellent|SQN", got.replace("Avoided", ""))
    assert json.loads(json.dumps(me)) == me                             # the record read, never written
