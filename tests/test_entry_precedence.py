"""THE ENTRY BEFORE THE BACKGROUND (framing 66, « Décision du 2026-11-23, 18h »; Vincent: « J'autorise la priorité du
parcours d'entrée sur les tâches de fond, sans changement de la réserve des sorties, de la ligne des entrées ni des
contrôles de sécurité. Cette priorité doit couvrir aussi les lectures nécessaires pour préparer le ticket et rendre son
bouton utilisable. »).

Measured on Testnet at 17:05 UTC (198032b3): in one minute the Markets pass 294 (its share 300), the pages 130, the
strategy editor 82 (outside any share) — 506 under the entries' line of 800; the Testnet entry reserves R0_DISCOVERY 509:
the first entry « Busy », the ticket without its prices. Now a background reader — the Markets pass, a page's prices kept
warm, the editor — waits (deferred, never an error) when its read would leave under the line less than one entry's room
(its path's R0 and its ticket's reads), and goes on once that room is back; a ticket's reads are never held back for it.
The exits' reserve (400), the minute (1 200), the line (800) and every check unchanged."""
from __future__ import annotations

import pytest

from openinterests.market import candles as cd
from openinterests.orders import budget as B
from tests.test_orders_entry_reservation import ReadingDesk, _busy_watch, _r0, s, window  # noqa: F401 — the fixture
from tests.test_orders_relay import t  # noqa: F401 — the fixture
from tests.test_orders_sequences import run

#: THE READERS OF THE MINUTE OF 17:05 UTC, their weight each time and how often (s): the Markets pass 294 a minute (21 a
#: candle read), the editor 82 (20 a read, its light ones 2), a page's prices kept warm (20, its share's warm part), a
#: page's views (a ticket's reads among them, 2 each) — 130 for the pages
RATES = {"markets-facts": (21, 60 / 14), "strategy-editor": (20, 60 / 4), "editor-light": (2, 60 / 1),
         "warm": (20, 60 / 4.5), "view": (2, 60 / 20)}


class Background:
    """The minute's readers at their observed rates, each read due at its instant: a background one deferred when
    refused (its read waits, never lost), a page's view read refused said."""

    def __init__(self, s):
        self.s = s
        self.pass_ = cd.pacer_for(s.root, "markets-facts", budget_per_min=600, share=cd.PASS_SHARE, clock=s.clock_)
        self.editor = cd.pacer_for(s.root, "strategy-editor", clock=s.clock_)
        self.pages = B.Budget(s.root, clock=s.clock_)
        self.due = {k: 0.0 for k in RATES}
        self.owed = {k: 0 for k in RATES}               # reads due, not yet made: deferred
        self.done = {k: 0 for k in RATES}
        self.deferred = {k: 0 for k in RATES}
        self.refused_views = 0
        self.lock = __import__("threading").Lock()          # the entry's reads answered on several threads

    def _one(self, k, w) -> bool:
        if k == "markets-facts":
            return self.pass_._try(w) is None
        if k in ("strategy-editor", "editor-light"):
            return self.editor._try(w) is None
        try:
            with B.background(), B.warming(k == "warm"):
                self.pages.spend(w)
            return True
        except B.Yielded:
            return False

    def tick(self, dt: float, asking: bool = True) -> None:
        """`dt` seconds pass: each reader's reads due meanwhile asked (`asking`), those owed first."""
        with self.lock:
            self._tick(dt, asking)

    def _tick(self, dt: float, asking: bool) -> None:
        self.s.clock_.t += dt
        for k, (w, every) in RATES.items():
            self.due[k] += dt if asking else 0
            while self.due[k] >= every:
                self.due[k] -= every
                self.owed[k] += 1
            while self.owed[k]:
                if not self._one(k, w):
                    self.deferred[k] += 1
                    if k == "view":
                        self.refused_views += 1
                    break
                self.owed[k] -= 1
                self.done[k] += 1


def _loaded(s, monkeypatch):
    """A signed account on its path, the minute already a minute into the observed load."""
    monkeypatch.setenv("OI_NETWORK", s.path_)
    s.perp_dexes()
    bg = Background(s)
    for _ in range(120):
        bg.tick(0.5)
    return bg


def _meanwhile(s, bg):
    """The background goes on while the entry runs: its readers ask at each of the entry's reads — in their own process,
    never under the entry's draw (a context of their own)."""
    import contextvars
    info = s.hl_.info

    def read(body):
        contextvars.Context().run(bg.tick, 0.25)
        return info(body)
    s.hl_.info = read


def test_the_first_entry_under_the_observed_background_shows_its_ticket_and_is_placed_at_once(s, monkeypatch):
    """(1) Markets, the pages and the editor reading at their observed rates: the ticket's reads (its prices, the reads
    that make its button usable) all made; the press admitted AT ONCE — no wait, never « Busy » —; the entry placed,
    on both paths (Testnet R0 509, Mainnet 330)."""
    bg = _loaded(s, monkeypatch)
    ticket = B.Budget(s.root, clock=s.clock_)
    with B.background():                                    # its prices and its quote, a page's view reads
        for w in (20, 2, 2, 20, 2):
            ticket.spend(w)
    assert bg.refused_views == 0
    waited, raised = [], _busy_watch(s)
    s.budget.sleep = lambda dt: (waited.append(dt), setattr(s.clock_, "t", s.clock_.t + dt))
    _meanwhile(s, bg)
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    assert waited == [] and raised == [] and s.hl_.position > 0


def test_the_background_deferred_goes_on_once_the_room_is_back_nothing_lost(s, monkeypatch):
    """(2) Deferred, never lost: what the background could not read while an entry's room was short is read later, once
    it is back — within its own share —: its burst over (the pass's at :20–:50), its reads owed all made, later."""
    bg = _loaded(s, monkeypatch)
    _meanwhile(s, bg)
    assert run(s, "enter", gid="c" * 32)[1] == {"done": True, "say": None}
    assert sum(bg.deferred[k] for k in ("markets-facts", "strategy-editor", "warm")) > 0      # some waited
    #: THE MARKETS PASS AND THE EDITOR: their reads owed made later, none lost — at the pace one entry's room leaves them
    #: (on Testnet 79 a minute: R0 509, a builder's market 66, a cold ticket 146 — `budget.entry_room`). A PAGE'S PRICES
    #: KEPT WARM: within a share that leaves a cold ticket its room (`Budget.pages_warm`) — the page reads them on its
    #: next view otherwise
    readers = ("markets-facts", "strategy-editor")
    before, owed = dict(bg.done), {k: bg.owed[k] for k in readers}
    assert sum(owed.values()) > 0                           # owed when the entry ended
    end = s.clock_()
    for _ in range(2400):
        bg.tick(0.5, asking=False)
        #: ONE ENTRY'S ROOM KEPT UNDER THE LINE, WHATEVER IT ASKS — once the entry's own reads left the minute
        assert s.clock_() <= end + 60 or window(s) <= B.background_line()
        if not any(bg.owed[k] for k in readers):
            break
    assert all(bg.done[k] - before[k] == owed[k] for k in owed) and not any(bg.owed[k] for k in readers), (owed, bg.done)


def test_the_exits_keep_their_reserve_under_the_same_load(s, monkeypatch):
    """(3) Guard: the observed load and an entry at the line — a close still finds the exits' 400, never waits."""
    bg = _loaded(s, monkeypatch)
    _meanwhile(s, bg)
    assert run(s, "enter", gid="c" * 32)[1] == {"done": True, "say": None}
    others = cd.SharedPacer(s.root / "reads", "orders", clock=s.clock_)
    others.take(max(0, B.MINUTE - B.RESERVE - window(s)), 1 << 62)
    assert window(s) >= B.MINUTE - B.RESERVE
    waited = []
    s.budget.sleep = waited.append
    s.budget.spend(B.RESERVE, urgent=True)
    assert waited == [] and window(s) >= B.MINUTE


def test_a_ticket_s_reads_are_never_held_back_to_keep_an_entry_s_room(tmp_path, monkeypatch):
    """Vincent: « Ne bloque pas ces lectures pour préserver une réservation qu'on ne pourrait ensuite jamais utiliser » —
    the minute past the background's line (less than one entry's room left under the entries' line): a page's view —
    its ticket's prices, what makes its button usable — is read; a page's prices kept warm, a background read, wait."""
    monkeypatch.setenv("OI_NETWORK", "testnet")
    now = [1_800_000_000.0]
    b = B.Budget(tmp_path, clock=lambda: now[0])
    cd.SharedPacer(b.folder, "facts", clock=lambda: now[0]).count(B.background_line())
    with B.background():
        b.spend(2)                                          # its ticket's price: read
        with B.warming(), pytest.raises(B.Yielded):
            b.spend(2)                                      # kept warm: deferred
    assert cd.pacer_for(tmp_path, "markets-facts", clock=lambda: now[0], budget_per_min=600,
                        share=cd.PASS_SHARE)._try(2) is not None                    # the Markets pass: deferred
