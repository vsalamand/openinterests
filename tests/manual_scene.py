"""A MANUAL TRADE ON THE TESTNET DOUBLE (manual trade process mandate §0bis point 7): the trader's own scene
(`tests/test_momentum_testnet_trader.TN`), AVAX served by the exchange double, no strategy anywhere — the record the
trader's gesture writes (`manual.create`), proposed at Approve (`propose_manual`), shown then confirmed by the approval
service, sent by the trader. Nothing built by the test between the record and the order."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research import manual
from openinterests.research import recommendations_telegram as rt
from openinterests.research.momentum_breakout import quotes


class Manual:
    def __init__(self, tmp_path, *, mark, capital="10000", max_usd="50", coin="AVAX"):
        from tests.profile_scene import set_profile
        from tests.test_momentum_testnet_trader import TN
        self.tn, self.coin = TN(tmp_path), coin
        book = self.tn.book
        book.szd[coin], book.marks[coin] = 2, D(str(mark))
        if hasattr(book, "max_leverage"):
            book.max_leverage.setdefault(coin, book.max_leverage.get("COINA", 10))
        self.tn.main.mids[coin] = str(mark)
        set_profile(self.tn.sc.root, capital, risk=("usd", max_usd))

    @property
    def root(self):
        return self.tn.sc.root

    def now_ms(self) -> int:
        return self.tn.sc.t * 1000

    def create(self, *, kind, direction="long", price, stop, target) -> dict:
        return manual.create(self.root, coin=self.coin, direction=direction, entry={"kind": kind, "price": price},
                             stop=stop, target=target, now_ms=self.now_ms(), approval_dir=self.tn.sc.approval)

    def confirm(self, m) -> tuple:
        """Approve then Confirm, the service's own paths: the proposal line and the quote confirmed."""
        from openinterests.research.machine.l4.approval_click import DECISION_APPROUVEE
        from tests.test_momentum_testnet_trader import ACCOUNT
        sc = self.tn.sc
        line = rt.propose_manual(sc.root, sc.approval, m, account=ACCOUNT, sz_decimals=2, now_ms=self.now_ms())
        shown = sc.service.coter(line, "show")
        assert shown["ok"], shown
        sc.service._decideur.enregistrer({"verdict": DECISION_APPROUVEE, "proposition": line})
        got = sc.service.coter(line, "confirm")
        assert got["ok"], got
        return line, quotes.last(sc.approval, line["intention_id"], quotes.CONFIRMED)

    # -- what the double received ---------------------------------------------------------------------------------
    def entries(self):
        return [c for c in self.tn.book.calls if c["verb"] in ("order", "bulk") and not c["reduce_only"]
                and c.get("coin") == self.coin]

    def resting(self, *, trigger: bool, reduce_only=True):
        return [o for o in self.tn.book.resting.values() if o["reduce_only"] == reduce_only
                and (o["trigger"] is not None) == trigger and o.get("coin") == self.coin]

    def fill_at(self, px, cycles=3):
        self.tn.book.tick(self.coin, px)
        self.tn.main.mids[self.coin] = str(px)
        for _ in range(cycles):
            self.tn.cycle()

    def held(self):
        return self.tn.book.positions.get(self.coin, D(0))

    def log(self, event):
        return self.tn.log(event)
