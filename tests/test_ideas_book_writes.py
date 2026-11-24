"""THE BOOK OF IDEAS WRITTEN WHEN ITS IDEAS CHANGE, NOT AFTER EACH MARKET (A6 plan, lot 7; A8 load bench, L1: the
facts pass rewrote the whole book after each of its 350 markets). The same book, byte for byte, at the pass's end; the
same ideas for the pages after every market; the same closes for the Builder's Check; and a pass stopped anywhere loses
nothing it judged and never leaves a torn book."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import shutil
import types
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import trade_ideas as ideas
from tests.test_ideas_judge import C, H, H4, _doc, _four, _ones, _reading, _spot_bid

T0 = C + 20 * 60_000
DOCS = [_doc(0), _doc(1)]


def _preloaded() -> dict:
    """A book as a former pass left it: a live idea on D, judged at the close before, and an idea on E ended 30 days
    before the pass's fifth market — forgotten by the book written at that market, not before."""
    early = C - H4
    idea, why = ideas.judge(_doc(0), _reading(coin="D", at=early + 20 * 60_000, four=_four(close=early)), _spot_bid(),
                            sz=2)
    assert why == ""
    old = dict(copy.deepcopy(idea), id=f"{idea['strategy']}-E-{early}", coin="E",
               end={"reason": ideas.EXPIRED, "at_ms": T0 + 4 * 60_000 - ideas.KEEP_ENDED_MS - 1})
    return {"ideas": {idea["id"]: idea, old["id"]: old},
            "judged": {f"spot-bid-breakout|D": early, f"spot-bid-breakout|E": early},
            "how": {"spot-bid-breakout|D": {"close_ms": early, "at_ms": early + 20 * 60_000, "version": 1,
                                            "unit": "4h"}}}


def _markets() -> list:
    """`(coin, reading, row, instant)` of a pass at the 4h close C, a minute apart: an idea born (A), a « no » (B), a
    close not read (C), an idea ended at its stop (D), the old idea forgotten (E), two « no » (F, G), a close not read (H)."""
    low = _spot_bid(volume=D(1))
    stop = _ones((103, 104, 99.79, 100), start=C - H4)
    plan = [("A", None, _spot_bid()), ("B", None, low), ("C", None, {}), ("D", stop, {}), ("E", None, low),
            ("F", None, low), ("G", None, low), ("H", None, {})]
    return [(coin, _reading(coin=coin, at=T0 + i * 60_000, ones=ones), row, T0 + i * 60_000)
            for i, (coin, ones, row) in enumerate(plan)]


def _start(root: Path) -> Path:
    ideas.save(root, _preloaded(), now_ms=T0 - H)
    return root


def _file(root) -> bytes:
    return (Path(root) / ideas.DIR / ideas.FILE).read_bytes()


def _former(root, update=None) -> list:
    """THE FORMER JUDGE, as it was (`Judge.__call__` before this lot): the book written whole after each market that
    changed something or said why — a market that failed, none —; the file after each market."""
    book, files = ideas.load(root), []
    for coin, r, row, t in _markets():
        try:
            out = (update or ideas.update)(book, DOCS, r, row, sz=2, now_ms=t)
        except RuntimeError:
            files.append(_file(root))
            continue
        if out["born"] or out["ended"] or out["why"]:
            ideas.save(root, book, now_ms=t)
        files.append(_file(root))
    return files


def _judge(root) -> ideas.Judge:
    rows = {coin: row for coin, _r, row, _t in _markets()}
    j = ideas.Judge(root, DOCS, sizes={c: 2 for c in rows}, latest=lambda t: {}, bases_at=lambda t: {}, now_ms=T0)
    j.row = lambda coin, got, t: rows[coin]
    return j


def _section(raw: bytes, part: str) -> str:
    return json.dumps(json.loads(raw)[part], separators=(",", ":"))


def test_the_book_and_every_idea_are_byte_identical_and_written_only_when_its_ideas_change(tmp_path, monkeypatch):
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    writes = []
    real = ideas.save
    monkeypatch.setattr(ideas, "save", lambda *a, **k: (writes.append(k["now_ms"]), real(*a, **k)))
    j = _judge(root)
    seen = []
    for (coin, r, _row, t), before in zip(_markets(), former):
        j(coin, r, {}, t)
        #: THE PAGES READ THE SAME IDEAS, IN THE SAME ORDER, AFTER EVERY MARKET
        assert _section(_file(root), "ideas") == _section(before, "ideas"), coin
        #: THE BUILDER'S CHECK READS THE SAME CLOSES (`check`: the book with the records pending)
        now = ideas._replayed(root)[0]
        was = json.loads(before)
        assert (now["judged"], now["how"]) == (was["judged"], was["how"]), coin
        seen.append(coin)
    j.flush()
    assert _file(root) == former[-1]
    assert j.born == [f"spot-bid-breakout-A-{C}"] and len(j.ended) == 1
    #: WRITTEN AT A (born), D (ended), E (forgotten) AND AT THE END — never after B, C, F, G or H, where the former
    #: judge wrote the whole book each time
    assert writes == [T0, T0 + 3 * 60_000, T0 + 4 * 60_000, T0 + 7 * 60_000]
    assert not (root / ideas.DIR / ideas.PENDING).exists()


@pytest.mark.parametrize("k", range(len(_markets()) + 1))
def test_a_pass_stopped_after_any_market_loses_nothing_it_judged(tmp_path, k):
    """A pass killed after its k-th market (the unit's deadline, a restart, memory): the next judge replays what the
    book lacked and writes the book the former judge had written at that market — byte for byte."""
    former = [_file(_start(tmp_path / "start"))] + _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    j = _judge(root)
    for coin, r, _row, t in _markets()[:k]:
        j(coin, r, {}, t)
    del j                                                # stopped: no flush
    book = _judge(root).book                             # the next pass's judge
    assert _file(root) == former[k]
    assert book == ideas.load(root)
    assert not (root / ideas.DIR / ideas.PENDING).exists()


def test_a_market_failed_midway_is_written_by_the_next_market_s_write_as_before(tmp_path, monkeypatch):
    """A market whose judging failed after it changed the book (C: D's idea ended, then the failure): the former judge
    wrote that change with the next market's book; so does this one — the same ideas after every market."""
    real = ideas.update

    def failing(book, docs, r, row, **k):
        if r.coin == "C":
            book["ideas"][next(i for i in book["ideas"] if "-D-" in i)]["end"] = {"reason": ideas.OFF,
                                                                                    "at_ms": k["now_ms"]}
            raise RuntimeError("judging broke")
        return real(book, docs, r, row, **k)
    former = _former(_start(tmp_path / "former"), update=failing)
    root = _start(tmp_path / "now")
    monkeypatch.setattr(ideas, "update", failing)
    j = _judge(root)
    for (coin, r, _row, t), before in zip(_markets(), former):
        try:
            j(coin, r, {}, t)
        except RuntimeError:
            pass                                          # the pass's hook logs it and goes on
        assert _section(_file(root), "ideas") == _section(before, "ideas"), coin
    j.flush()
    assert _file(root) == former[-1]


@pytest.mark.parametrize("k", range(1, len(_markets()) + 1))
def test_a_record_refused_writes_the_book_at_once_as_before(tmp_path, monkeypatch, k):
    """The pending record of the k-th market refused (disk full, rights): the book is written at that market, as the
    former judge wrote it; a pass then stopped after the next market loses nothing, and one that ends writes the
    same book."""
    former = [_file(_start(tmp_path / "start"))] + _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    j = _judge(root)
    real = open

    def refused(path, mode="r", *a, **kw):
        if str(path).endswith(ideas.PENDING):
            raise OSError("disk full")
        return real(path, mode, *a, **kw)
    for i, (coin, r, _row, t) in enumerate(_markets(), start=1):
        if i == k:
            monkeypatch.setattr(ideas, "open", refused, raising=False)
        j(coin, r, {}, t)
        monkeypatch.undo()
        if i == k:
            assert _file(root) == former[k]
        if i == min(k + 1, len(_markets())):
            stopped = tmp_path / "stopped"
            shutil.copytree(root, stopped)
            _judge(stopped)
            assert _file(stopped) == former[i]
    j.flush()
    assert _file(root) == former[-1]


class Killed(BaseException):
    """The process stopped there: nothing after it runs."""


def test_a_market_failed_midway_then_a_stop_at_the_next_write_loses_nothing(tmp_path, monkeypatch):
    """C fails after ending D's idea; the pass is killed while D writes the book: the next judge writes the book D's
    write would have been — C's change in it, though D's own record never names it."""
    real = ideas.update

    def failing(book, docs, r, row, **k):
        if r.coin == "C":
            book["ideas"][next(i for i in book["ideas"] if "-D-" in i)]["end"] = {"reason": ideas.OFF,
                                                                                    "at_ms": k["now_ms"]}
            raise RuntimeError("judging broke")
        return real(book, docs, r, row, **k)
    former = _former(_start(tmp_path / "former"), update=failing)
    root = _start(tmp_path / "now")
    j = _judge(root)
    monkeypatch.setattr(ideas, "update", failing)
    for coin, r, _row, t in _markets()[:3]:
        try:
            j(coin, r, {}, t)
        except RuntimeError:
            pass

    def killed(*a, **kw):
        raise Killed
    monkeypatch.setattr(ideas, "save", killed)
    coin, r, _row, t = _markets()[3]
    with pytest.raises(Killed):
        j(coin, r, {}, t)
    monkeypatch.undo()
    _judge(root)
    assert _file(root) == former[3]


@pytest.mark.parametrize("k", [1, 4, 5])
def test_a_pass_stopped_between_a_market_s_record_and_the_book_s_write_loses_nothing(tmp_path, monkeypatch, k):
    """Killed while writing the book at A (an idea born), D (an idea ended) or E (an idea forgotten), its record kept:
    the next judge writes the book that market's write would have been."""
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    j = _judge(root)
    for coin, r, _row, t in _markets()[:k - 1]:
        j(coin, r, {}, t)

    def killed(*a, **kw):
        raise Killed
    monkeypatch.setattr(ideas, "save", killed)
    coin, r, _row, t = _markets()[k - 1]
    with pytest.raises(Killed):
        j(coin, r, {}, t)
    monkeypatch.undo()
    _judge(root)
    assert _file(root) == former[k - 1]


def test_a_record_cut_by_the_stop_is_the_market_being_written_then(tmp_path):
    """Killed while appending the 6th market's record: the five markets before are kept, the 6th is as a write of the
    book cut by a stop was before — not written; and a record appended after it still counts."""
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    j = _judge(root)
    for coin, r, _row, t in _markets()[:5]:
        j(coin, r, {}, t)
    pending = root / ideas.DIR / ideas.PENDING
    with open(pending, "ab") as f:
        f.write(b'\n{"t":1,"judged":{"spot-bid-breakout|F":')
    ideas.recover(root)
    assert _file(root) == former[4]
    j = _judge(root)
    with open(pending, "ab") as f:
        f.write(b'\n{"t":1,"judged":{"x|F"')
    coin, r, _row, t = _markets()[5]
    j(coin, r, {}, t)
    ideas.recover(root)
    assert _file(root) == former[5]


def test_a_write_refused_never_tears_the_book_and_keeps_what_was_judged(tmp_path, monkeypatch):
    """The disk refusing the book's write at the birth on A: the book stays whole, as it was; the next judge writes it
    with A's idea and every market judged after."""
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    before = _file(root)
    j = _judge(root)
    real = os.replace

    def refused(src, dst):
        if str(dst).endswith(ideas.FILE):
            raise OSError("disk full")
        return real(src, dst)
    monkeypatch.setattr(ideas.os, "replace", refused)
    for coin, r, _row, t in _markets()[:3]:
        try:
            j(coin, r, {}, t)
        except OSError:
            pass                                          # the pass's hook logs it and goes on
    assert _file(root) == before
    monkeypatch.setattr(ideas.os, "replace", real)
    ideas.recover(root)
    assert _file(root) == former[2]


def test_a_write_refused_is_tried_again_at_the_next_market_as_before(tmp_path, monkeypatch):
    """The write of A's idea refused once: the next market writes the book, as the former judge did — A's idea on
    the pages from B on."""
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    j = _judge(root)
    real = os.replace
    monkeypatch.setattr(ideas.os, "replace", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    coin, r, _row, t = _markets()[0]
    with pytest.raises(OSError):
        j(coin, r, {}, t)
    monkeypatch.setattr(ideas.os, "replace", real)
    coin, r, _row, t = _markets()[1]
    j(coin, r, {}, t)
    assert _file(root) == former[1]


def test_records_left_by_a_drop_refused_are_replayed_in_order(tmp_path, monkeypatch):
    """The records pending not dropped after the book's write (a refusal): replayed again with the later ones, in their
    order, the book is the same."""
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    j = _judge(root)
    real = Path.unlink

    def kept(self, *a, **k):
        if self.name == ideas.PENDING:
            raise PermissionError("kept")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "unlink", kept)
    for coin, r, _row, t in _markets()[:6]:
        try:
            j(coin, r, {}, t)
        except PermissionError:
            pass
    monkeypatch.setattr(Path, "unlink", real)
    ideas.recover(root)
    assert _file(root) == former[5]


def _script():
    path = Path(__file__).resolve().parents[1] / "scripts" / "machine" / "markets_facts.py"
    spec = importlib.util.spec_from_file_location("markets_facts_script", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_facts_pass_writes_the_book_at_its_end_even_when_it_fails(tmp_path, monkeypatch):
    """The script's pass: whatever ends it, what its markets judged is in the book (`Judge.flush`)."""
    from openinterests.ideas.strategies import starting
    script = _script()
    late = C + 3 * H + 20 * 60_000                     # a close past its pass: a final « no » for each strategy

    def run(root, coins, *, on_valued, **_k):
        on_valued("X", _reading(coin="X", at=late), {}, late)
        raise RuntimeError("the pass broke")
    mf = types.SimpleNamespace(yielding=lambda f, **k: f, engine_reading=lambda *a, **k: False, run=run,
                               asked=lambda cols: {}, composing=lambda root, f: f)
    cd = types.SimpleNamespace(pacer_for=lambda *a, **k: types.SimpleNamespace(total=0), PASS_SHARE=300)
    capture = types.SimpleNamespace(latest=lambda root, now_ms: {"ctx": {"X": []}})
    daily = types.SimpleNamespace(reader=lambda root, read: read)
    with pytest.raises(RuntimeError):
        script._pass(tmp_path, cd, capture, mf, daily)
    judged = ideas.load(tmp_path)["judged"]
    assert {k.split("|")[0] for k in judged} == {i for i, _, _ in starting.STARTING}
    assert not (tmp_path / ideas.DIR / ideas.PENDING).exists()


def test_the_builder_s_check_reads_the_closes_judged_so_far_as_before(tmp_path, monkeypatch):
    """« Judging · N markets so far » (`produced`, the Builder's Check): the closes judged since the book's last write
    are read with it — the same answer, mid-pass, as when the book was written after each market."""
    from openinterests.ideas.strategies import starting
    from tests.test_ideas_judge import PREVIEW, _preview_root
    at = T0 + 6 * 60_000
    former = _former(_start(tmp_path / "former"))
    root = tmp_path / "now"
    root.mkdir()
    _preview_root(root, monkeypatch, at)
    starting.install(root, now="2026-11-12T12:00:00.000Z")
    _start(root)
    j = _judge(root)
    for coin, r, _row, t in _markets()[:7]:              # F and G judged « no » after the last write, at E
        j(coin, r, {}, t)
    got = ideas.check(root, {"fields": PREVIEW, "id": "spot-bid-breakout"}, now_ms=at)["produced"]
    was = tmp_path / "was" / ideas.DIR
    was.mkdir(parents=True)
    (was / ideas.FILE).write_bytes(former[6])
    want = ideas.produced(ideas.load(was.parent), "spot-bid-breakout", unit="4h", now_ms=at)
    assert {k: got[k] for k in want} == want and want["state"] == "judging"
    alone = ideas.produced(ideas.load(root), "spot-bid-breakout", unit="4h", now_ms=at)
    assert alone != want                                 # the file alone lags
    #: THE RECORDS UNREADABLE: the Check answers on the book as written, never fails
    real = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda self: (_ for _ in ()).throw(PermissionError("no"))
                        if self.name == ideas.PENDING else real(self))
    got = ideas.check(root, {"fields": PREVIEW, "id": "spot-bid-breakout"}, now_ms=at)["produced"]
    assert {k: got[k] for k in alone} == alone


def test_records_not_read_are_kept_and_no_judge_starts_without_them(tmp_path, monkeypatch):
    """The records pending there but unreadable (rights, a disk error): never read as none — kept, no judge starts
    from a book that lacks them, the facts pass goes on without ideas; read again, they are written as before."""
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    j = _judge(root)
    for coin, r, _row, t in _markets()[:7]:
        j(coin, r, {}, t)
    pending = root / ideas.DIR / ideas.PENDING
    kept = pending.read_bytes()
    real = Path.read_bytes

    def unreadable(self):
        if self.name == ideas.PENDING:
            raise PermissionError("not readable")
        return real(self)
    monkeypatch.setattr(Path, "read_bytes", unreadable)
    with pytest.raises(PermissionError):
        ideas.recover(root)
    with pytest.raises(PermissionError):
        _judge(root)
    assert real(pending) == kept
    script = _script()
    monkeypatch.setattr(ideas, "install", lambda root, now_iso: [])
    monkeypatch.setattr(ideas, "active", lambda root: DOCS)
    assert script._ideas(root, now_ms=T0, pacer=None) is None
    assert real(pending) == kept
    monkeypatch.undo()
    _judge(root)
    assert _file(root) == former[6]


def test_the_check_reads_the_book_and_its_records_as_one_moment(tmp_path, monkeypatch):
    """The pass writes the book (D: an idea ended) and drops its records while the Check reads: the Check reads again,
    never the book of before without the records it held, nor records older than the book."""
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    j = _judge(root)
    for coin, r, _row, t in _markets()[:3]:
        j(coin, r, {}, t)
    real, calls = ideas._read, []

    def load_then_write(at):
        got = real(at)
        if not calls:
            calls.append(1)
            coin, r, _row, t = _markets()[3]
            j(coin, r, {}, t)                            # the pass writes the book meanwhile
        return got
    monkeypatch.setattr(ideas, "_read", load_then_write)
    book = ideas._replayed(root)[0]
    was = json.loads(former[3])
    assert (book["judged"], book["how"]) == (was["judged"], was["how"])
    assert json.dumps(book["ideas"], separators=(",", ":")) == _section(former[3], "ideas")


def test_records_are_never_replayed_on_a_book_not_read(tmp_path, monkeypatch):
    """The book there but not read once (rights, a disk error) while records wait: no recovery writes the records on
    an empty book — both files kept, no judge —; read again, the book the former judge wrote."""
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    j = _judge(root)
    for coin, r, _row, t in _markets()[:7]:
        j(coin, r, {}, t)
    book, pending = _file(root), (root / ideas.DIR / ideas.PENDING).read_bytes()
    real = Path.read_text

    def unreadable(self, *a, **k):
        if self.name == ideas.FILE:
            raise PermissionError("not readable")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", unreadable)
    with pytest.raises(OSError):
        ideas.recover(root)
    with pytest.raises(OSError):
        _judge(root)
    monkeypatch.undo()
    assert _file(root) == book and (root / ideas.DIR / ideas.PENDING).read_bytes() == pending
    _judge(root)
    assert _file(root) == former[6]


def test_a_book_not_read_without_records_is_an_empty_book_as_before(tmp_path):
    (tmp_path / ideas.DIR).mkdir()
    (tmp_path / ideas.DIR / ideas.FILE).write_text("{half")
    assert ideas.recover(tmp_path) == ideas.load(tmp_path) == {"ideas": {}, "judged": {}, "how": {}}
    assert (tmp_path / ideas.DIR / ideas.FILE).read_text() == "{half"


# -- the pass's three corrections of cost (plan A6, lot 7, simplified 2026-11-17) ---------------------------------------

def test_a_pass_reads_the_book_by_market_once_never_the_whole_book_per_market(tmp_path, monkeypatch):
    """The book was walked whole twice for each market (`update`): with a hundred accounts' strategies, ideas × markets.
    It is indexed by market once, at the pass's start, and kept with the ideas born — the same ideas at the end."""
    former = _former(_start(tmp_path / "former"))
    root = _start(tmp_path / "now")
    calls = []
    real = ideas.by_coin
    monkeypatch.setattr(ideas, "by_coin", lambda book: (calls.append(1), real(book))[1])
    j = _judge(root)
    for coin, r, _row, t in _markets():
        j(coin, r, {}, t)
    j.flush()
    assert len(calls) == 1
    assert _section(_file(root), "ideas") == _section(former[-1], "ideas")
    assert j.index == real(j.book)


def test_the_closes_judged_are_forgotten_with_the_ideas_of_their_age(tmp_path):
    """`judged` and `how` were never purged: a strategy archived or deleted, a market delisted, kept for ever."""
    old, recent = T0 - ideas.KEEP_ENDED_MS - 1, T0 - H4
    how = {"close_ms": old, "at_ms": old, "version": 1, "unit": "4h"}
    ideas.save(tmp_path, {"ideas": {}, "judged": {"gone|X": old, "kept|X": recent},
                          "how": {"gone|X": how, "kept|X": dict(how, close_ms=recent)}}, now_ms=T0)
    got = ideas.load(tmp_path)
    assert got["judged"] == {"kept|X": recent} and list(got["how"]) == ["kept|X"]


def test_a_close_past_its_pass_is_counted_by_strategy_for_the_journal(tmp_path):
    """A close no pass judged in time is lost (`COVER_MS`): the judge counts it by strategy, the facts pass says it."""
    j = _judge(_start(tmp_path))
    late = C + 2 * H
    j("A", _reading(coin="A", at=late), {}, late)
    assert j.late == {d["id"]: 1 for d in DOCS}


def test_the_facts_pass_s_hook_carries_the_closes_it_lost(tmp_path, monkeypatch):
    """Codex code review of 33e3a050: the facts pass reads the count on the hook `_ideas` returns, not on the judge."""
    script = _script()
    _start(tmp_path)
    monkeypatch.setattr(ideas, "install", lambda root, now_iso: [])
    monkeypatch.setattr(ideas, "active", lambda root: DOCS)
    hook = script._ideas(tmp_path, now_ms=T0, pacer=None)
    late = C + 2 * H
    hook("A", _reading(coin="A", at=late), {}, late)
    assert hook.late == {d["id"]: 1 for d in DOCS}
