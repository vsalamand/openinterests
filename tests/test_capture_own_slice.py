"""THE MOMENTUM CAPTURE'S OWN SLICE OF THE BACKGROUND (Fable's decision of 2026-11-24, option D): since #1506 the capture
(13 reads of 20: `perpDexs`, one `metaAndAssetCtxs` a market, `perpCategories` — 260) shares the background's ceiling
with the Markets pass, which reads it whole all the time (168 to 192 a minute, measured): 172 captures killed at their
60 s since 2026-11-23 22:38, none written. While a capture runs, the other background readers leave it the ceiling —
a living marker (`candles.CAPTURING`, its life CAPTURE_S), so a killed capture never holds the pass. Ceilings, smoothing,
the queue's head and the exits' reserve unchanged.

Driven clock, the real SharedPacer: the pass asks every half second while the capture reads."""
from __future__ import annotations

import pytest

from openinterests.market import candles as cd
from openinterests.orders import budget as B

READS = 13                                                 # perpDexs, 11 markets, perpCategories


@pytest.fixture(autouse=True)
def _testnet(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "testnet")


class World:
    """One fake time: the capture's sleeps move it, the pass asking every half second meanwhile."""

    def __init__(self, root, open_page: bool):
        self.t, self.root, self.open_page = 1_800_000_000.0, root, open_page
        self.passed = []
        self.capture = cd.pacer_for(root, "capture", clock=self.clock, sleep=self.sleep)
        self.pass_ = cd.pacer_for(root, "markets-facts", clock=self.clock, budget_per_min=600, share=cd.PASS_SHARE)
        self.touch()

    def clock(self):
        return self.t

    def touch(self):
        if self.open_page:                                  # a signed asset page asks every few seconds
            (self.root / "reads").mkdir(parents=True, exist_ok=True)
            cd._TOUCHED.clear()
            cd.touch_present(self.root / "reads", self.t)

    def tick(self, dt=0.5):
        self.t += dt
        assert self.t - 1_800_000_000.0 < 1200, "the capture still not done after 20 min of its time"  # fails fast
        self.touch()
        if self.pass_._try(21) is None:
            self.passed.append(self.t)

    def sleep(self, seconds):
        assert seconds < 3600
        end = self.t + seconds
        while self.t < end:
            self.tick(min(0.5, end - self.t))

    def run_capture(self, reads=READS, w=20):
        start = self.t
        for _ in range(reads):
            self.capture.spend(w)
        return self.t - start


def _pass_full(world, seconds=60):
    """The pass reading its ceiling, as it does all day (168 to 192 a minute measured)."""
    for _ in range(int(seconds * 2)):
        world.tick()


@pytest.mark.parametrize("open_page, reads, bound", ((True, 13, 260), (True, 11, 220), (False, 13, 75), (False, 11, 65)))
def test_a_full_capture_completes_beside_the_pass_the_pass_standing_aside(tmp_path, open_page, reads, bound):
    """The pass at its ceiling, then a capture of `reads` reads of 20 (13: 260; 11, its markets and categories known
    within the hour: 220): complete within `bound` — the signed asset page open (61 a minute), at rest (200) —, NOT ONE
    READ OF THE PASS while it runs; the pass back after it. MEASURED HERE: 240.5 s / 180.5 s open, 65.5 s / 60.5 s at
    rest (printed)."""
    w = World(tmp_path, open_page)
    _pass_full(w)
    took = w.run_capture(reads=reads)
    start = w.t - took
    print(f"capture open_page={open_page} reads={reads}: {took:.1f} s")
    assert took <= bound, took
    assert not [x for x in w.passed if start < x <= w.t], [x - start for x in w.passed if start < x <= w.t]
    _pass_full(w, seconds=cd.CAPTURE_S + 70)
    assert [x for x in w.passed if x > w.t - 60], "the pass never resumed"


def test_a_capture_killed_mid_run_holds_the_pass_no_longer_than_its_marker(tmp_path):
    """A capture killed after three reads (its unit's deadline): its marker left, the pass reads again within CAPTURE_S
    and the background's own wait — never held for longer."""
    w = World(tmp_path, True)
    w.run_capture(reads=3)
    killed = w.t
    _pass_full(w, seconds=cd.CAPTURE_S + 70)
    again = [x for x in w.passed if x > killed]
    assert again and again[0] - killed <= cd.CAPTURE_S + 60, (again[:1], killed)


def test_a_press_at_the_head_of_the_queue_still_holds_the_capture_and_an_exit_is_never_held(tmp_path):
    """The queue's head holds the capture as any background reader (the minute, its read and the head's target past the
    line); an exit's read, never — by the head nor by a capture."""
    w = World(tmp_path, False)
    bud = B.Budget(tmp_path, clock=w.clock, sleep=lambda s: None)
    bud.pacer.take(700, 1 << 62)                            # an entry's journey and its exits in the minute
    assert bud.pacer.ticket("someone", "r" * 16, 509, B.MINUTE - B.RESERVE) is not None      # a press at the head
    assert w.capture._try(20) is not None                   # held by the head
    cd.touch_capturing(tmp_path / "reads", w.t)
    assert bud.pacer.take(20, B.MINUTE, exits=True) is None  # an exit: read at once


def test_the_capture_marker_written_in_the_future_or_unreadable_never_holds_the_pass(tmp_path):
    """A marker not an instant, or ahead of now: not a capture running — the pass is never held by a bad file."""
    reads = tmp_path / "reads"
    reads.mkdir()
    for raw in ("not a number", "nan", repr(1_800_000_000.0 + 3600)):
        (reads / cd.CAPTURING).write_text(raw)
        assert not cd.capturing(reads, 1_800_000_000.0), raw


@pytest.mark.parametrize("reads", (13, 11))
def test_the_worst_case_a_press_at_the_head_holding_the_capture_mid_run(tmp_path, reads):
    """THE CAPTURE'S WORST CASE, for its unit's deadline: the signed asset page open (61 a minute), the pass at its
    ceiling, and mid-capture an entry's journey filling the minute (685, as at 12:46:32 on 2026-11-24) with a press at
    the head of the queue (509) asking every 10 s — the capture held until the head is admitted, then on. Printed;
    bounded by the capture alone + 60 s + the head's last ask."""
    w = World(tmp_path, True)
    bud = B.Budget(tmp_path, clock=w.clock, sleep=lambda s: None)
    _pass_full(w)
    start = w.t
    for _ in range(reads // 2):
        w.capture.spend(20)
    bud.pacer.take(685 - sum(x[1] for x in bud.pacer._minute(w.t)), 1 << 62)
    head = {"next": w.t, "admitted": None}
    tick = w.tick

    def ticking(dt=0.5):
        tick(dt)
        if head["admitted"] is None and w.t >= head["next"]:
            if bud.pacer.ticket("an-entry", "e" * 16, 509, B.MINUTE - B.RESERVE) is None:
                head["admitted"] = w.t
            head["next"] = w.t + 10
    w.tick = ticking
    for _ in range(reads - reads // 2):
        w.capture.spend(20)
    took = w.t - start
    print(f"worst case reads={reads}: {took:.1f} s (the head admitted after {head['admitted'] - start:.1f} s)")
    assert head["admitted"] is not None and took <= {13: 260, 11: 220}[reads] + 70, took
