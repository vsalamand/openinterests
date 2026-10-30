"""THE ENGINE'S OWN RECORD, END TO END (review of #1113, 2026-10-30): the engine's real pass (`engine.pass_close`) runs
on a frozen scene IN the trader's own Testnet scene (`tests/test_momentum_testnet_trader.TN`), so the record it writes
is the one the Notifier lists, the approval service seals and the trader sends — untouched, nothing built by the test.
Its trigger, for a wait, is the engine's own next pass. Markets and books: the exchange double's."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from openinterests.research.machine.l4 import registry
from openinterests.research.strategies import engine, store


def short_exchange(T):
    """The Short mirror scene (`tests/test_strategies_preview_order`): its Daily A′–B′–C′, close 9.6, C′ 11.0."""
    from openinterests.research.momentum_breakout import candles as cd
    from tests.test_strategies_arming import hourly
    from tests.test_strategies_preview_order import _short_daily

    def read(coin, interval, start, end, pacer=None):
        if interval == "1d":
            return _short_daily()
        if interval == "1h":
            return hourly(T)
        raise cd.Unavailable("4h candles not served")

    def contexts(pacer=None, sizes=False):
        return {"t_ms": T + 60_000, "ctx": {"AVAX": ("1", "9.6", "9.6", "0", "1000000000")}, "sizes": {"AVAX": 2}}
    return read, contexts


class OnTheDouble:
    """The trader's Testnet scene, AVAX served by the double, a version put in service in its own root; `pass_at`
    runs the engine's real pass there."""

    def __init__(self, tmp_path, monkeypatch, d, *, mark, short=False, key_refs=None, capital="10000"):
        from tests.profile_scene import allocated_at, set_profile
        from tests.test_momentum_testnet_trader import TN
        from tests.test_strategies_hourly_engine import put_in_service
        self.tn, self.short, self.coin, self.n = TN(tmp_path), short, "AVAX", 0
        sc, book = self.tn.sc, self.tn.book
        book.szd["AVAX"], book.marks["AVAX"] = 2, D(str(mark))
        if hasattr(book, "max_leverage"):
            book.max_leverage.setdefault("AVAX", book.max_leverage.get("COINA", 10))
        self.tn.main.mids["AVAX"] = str(mark)
        store.seed(sc.root)
        allocated_at(sc.root, capital, "2026-09-01T08:00:00Z")
        set_profile(sc.root, capital)
        monkeypatch.setattr(store, "cadence", lambda v: None)
        if key_refs is not None:
            from tests.test_key_level import scene
            scene(monkeypatch, sc.root, d)
        else:
            put_in_service(sc.root, d=d)

    def at(self, T):
        """The scene's clock at `T` + 2 min, the trader's state and GO read then."""
        sc = self.tn.sc
        sc.t = (T + 120_000) // 1000
        self.tn.book.t = max(self.tn.book.t, sc.t * 1000)
        self.tn.write_go()
        self.tn.restart()
        self.tn.cycle(dt=1)

    def pass_at(self, T):
        from tests.test_strategies_hourly_engine import pass_at
        self.at(T)
        if self.short:
            read, contexts = short_exchange(T)
            return engine.pass_close(self.tn.sc.root, now_ms=T + 120_000, read=read, contexts=contexts,
                                     oi_at=lambda c, t: (None, None), approval=self.tn.sc.approval)
        return pass_at(self.tn.sc.root, T, approval=self.tn.sc.approval)

    def record(self) -> dict:
        [r] = engine.recommendations(self.tn.sc.root)
        return r

    def wait(self) -> dict:
        [w] = recs.waiting(self.tn.sc.root)
        return w

    # -- an issued recommendation: the Notifier's list, its card, Confirm --------------------------------------------
    def notify(self):
        from tests.test_momentum_notify import CHAT, JETON
        sc = self.tn.sc
        self.out = rt.Notifier(root=sc.root, approval_dir=sc.approval, transport=sc.double, jeton=JETON, chat=CHAT,
                               now_ms=sc.t * 1000, testnet_info=self.tn.book.http).run()
        return self.out

    def proposal(self):
        return next(l for l in self.tn.lines("intentions.jsonl") if l.get("event") == "proposée")

    def tap(self, gesture, message_id):
        from tests.test_momentum_notify import CHAT
        self.n += 1
        p = self.proposal()
        appui = {"id": f"r{self.n}", "from": {"id": CHAT}, "message": {"message_id": message_id, "chat": {"id": CHAT}},
                 "data": f"{gesture}:{p['nonce']}"}
        return self.tn.sc.service.traiter({"update_id": 900 + self.n, "callback_query": appui})

    def confirm(self):
        self.tap("o", self.proposal()["message_id"])
        card = registry.read(self.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
        got = self.tap("a", card)
        assert got["verdict"] == "confirmation_demandee", got
        return self.tap("c", card)

    # -- a wait: proposed, its figures shown then confirmed, approved — the service's own paths ---------------------
    def authorise_wait(self):
        from openinterests.research.machine.l4.approval_click import DECISION_APPROUVEE
        from openinterests.research.momentum_breakout import quotes
        from tests.test_momentum_testnet_trader import ACCOUNT
        sc, w = self.tn.sc, self.wait()
        line = rt.propose_wait(sc.root, sc.approval, w, account=ACCOUNT, sz_decimals=2, now_ms=sc.t * 1000)
        svc = sc.service
        assert svc.coter(line, "show")["ok"]
        svc._decideur.enregistrer({"verdict": DECISION_APPROUVEE, "proposition": line})
        assert svc.coter(line, "confirm")["ok"]
        return line, quotes.last(sc.approval, line["intention_id"], quotes.CONFIRMED)

    # -- the orders the double received ---------------------------------------------------------------------------
    def entries(self):
        return [c for c in self.tn.book.calls if c["verb"] in ("order", "bulk") and not c["reduce_only"]
                and c.get("coin") == self.coin]

    def resting(self, *, trigger: bool):
        return [o for o in self.tn.book.resting.values() if o["reduce_only"] and (o["trigger"] is not None) == trigger
                and o.get("coin") == self.coin]

    def fill_at(self, px, cycles=3):
        self.tn.book.tick(self.coin, px)
        self.tn.main.mids[self.coin] = str(px)
        for _ in range(cycles):
            self.tn.cycle()

    def held(self):
        return self.tn.book.positions.get(self.coin, D(0))
