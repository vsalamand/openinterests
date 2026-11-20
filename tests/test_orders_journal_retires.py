"""A TRADE CLOSED WHILE ITS USER WAS AWAY LEAVES NO RECORD BEHIND (lot L4; beta Mainnet mandate §11.4: « un trade
entièrement exécuté en l'absence de l'utilisateur rapproché ensuite, sans aucune action »). The simulated load of
2026-11-20 found 14 records « opened » after their stops triggered page closed: the journal closed each trade from its
fills, the relay's record stayed — the next position on that market dressed in its stop, Target and risk, its dex read
for the pause. Fable's plan of 2026-11-20 (part B, B-1): the journal, once a trade `coin@at` is proved flat by its own
fills — its entry's fill carrying the record's cloid, a limit only if wholly filled —, retires THAT record
(`State.retire`, compare-and-swap on `at`, never while a sequence runs on the market), again at each pass. UNKNOWN is
never FLAT: unread fills, a broken chain, a turned or ambiguous position, a record without its entry's cloid, a limit
filled in part — nothing retired."""
from __future__ import annotations

from openinterests.orders import journal as J
from openinterests.orders import sequences as S
from openinterests.orders import state as ST
from tests.test_orders_journal import AT, CLOSE_MS, LATER, NET, OPEN_MS, A, Hyperliquid, fill, round_trip
from tests.test_orders_journal import enter as _journal_enter


def enter(root, account, coin="AVAX", **k) -> str:
    """The relay's write of an entry ended placed, its record as `relay.opened_record` keeps it — its entry's cloid."""
    cloid = _journal_enter(root, account, coin, **k)
    st = ST.State(root, account, NET)
    st.set_opened(coin, dict(st.opened(coin), cloid=cloid))
    return cloid


def _pass(root, hl):
    return J.reconcile(root, A, NET, now_ms=LATER, read=hl)


def _opened(root, coin="AVAX"):
    return ST.State(root, A, NET).opened(coin)


def test_a_trade_whose_stop_filled_page_closed_is_reconciled_and_its_record_retired(tmp_path):
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))                  # its stop filled at Hyperliquid, page closed
    got = _pass(tmp_path, hl)
    assert got[f"AVAX@{AT}"]["status"] == J.RECONCILED
    assert _opened(tmp_path) is None
    assert ST.State(tmp_path, A, NET).journaled()[1] == set()


def test_a_newer_record_on_the_same_market_is_never_retired(tmp_path):
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))
    later = CLOSE_MS + 60_000                              # a new entry on AVAX, placed before the pass
    enter(tmp_path, A, at=later)
    _pass(tmp_path, hl)
    assert _opened(tmp_path)["at"] == later


def test_a_record_written_again_after_its_retirement_is_retired_at_the_next_pass(tmp_path):
    """The relay writes a record it read before (`relay._put`, outside the sequence's compare-and-swap): a retirement
    fallen between its read and its write is undone — the next pass retires it again, its trade already final."""
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))
    rec = dict(_opened(tmp_path))
    _pass(tmp_path, hl)
    ST.State(tmp_path, A, NET).set_opened("AVAX", rec)
    _pass(tmp_path, hl)
    assert _opened(tmp_path) is None


def test_nothing_is_retired_while_its_fills_are_unread(tmp_path):
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))
    hl.down = True
    _pass(tmp_path, hl)
    assert _opened(tmp_path) is not None


def test_nothing_is_retired_on_a_chain_of_fills_broken(tmp_path):
    hl = Hyperliquid()
    cloid = enter(tmp_path, A)
    hl.fills[A] = [fill("AVAX", "B", "7.14", "1.74", "0.0", OPEN_MS, 1, "0.005", cloid),
                   fill("AVAX", "A", "7.13", "1.0", "1.0", CLOSE_MS, 2, "0.005")]     # starts where none left it
    _pass(tmp_path, hl)
    assert _opened(tmp_path) is not None


def test_nothing_is_retired_when_the_position_turned(tmp_path):
    hl = Hyperliquid()
    cloid = enter(tmp_path, A)
    hl.fills[A] = [fill("AVAX", "B", "7.14", "1.74", "0.0", OPEN_MS, 1, "0.005", cloid),
                   fill("AVAX", "A", "7.13", "3.0", "1.74", CLOSE_MS, 2, "0.005")]    # past flat: short now
    _pass(tmp_path, hl)
    assert _opened(tmp_path) is not None


def test_a_record_without_its_entry_s_cloid_is_never_retired(tmp_path):
    """A record kept before its entry's cloid was (its first fill matched by time and side): never proved its own."""
    hl = Hyperliquid()
    ST.State(tmp_path, A, NET).set_opened("AVAX", {"stop": "7.0", "target": "7.5", "at": AT, "long": True, "risk": "0.35"})
    round_trip(hl, A, None)
    _pass(tmp_path, hl)
    assert _opened(tmp_path) is not None


def test_a_limit_filled_in_part_then_flat_keeps_its_record(tmp_path):
    """Its rest may still be on the book and fill again: fills do not prove it left — its record kept."""
    hl = Hyperliquid()
    cloid = enter(tmp_path, A, gtc=True)
    hl.fills[A] = [fill("AVAX", "B", "7.2", "1.0", "0.0", OPEN_MS, 1, "0.005", cloid),
                   fill("AVAX", "A", "7.0", "1.0", "1.0", CLOSE_MS, 2, "0.005")]      # 1.0 of 1.74, then stopped
    _pass(tmp_path, hl)
    assert _opened(tmp_path) is not None


def test_a_limit_is_never_retired_by_the_journal_even_wholly_filled(tmp_path):
    """Codex adversarial review of 44b8334c: a limit's record keeps the size on the book after a « Modify order »
    (`sequences.kept`), not what was ordered — « wholly filled » cannot be proved from fills; its rest may still be on
    the book. Left to the relay's fresh read at the next gesture (B-2), never retired here."""
    hl = Hyperliquid()
    cloid = enter(tmp_path, A, gtc=True)
    hl.fills[A] = [fill("AVAX", "B", "7.2", "1.74", "0.0", OPEN_MS, 1, "0.005", cloid),
                   fill("AVAX", "A", "7.0", "1.74", "1.74", CLOSE_MS, 2, "0.005")]
    _pass(tmp_path, hl)
    assert _opened(tmp_path) is not None


def test_another_entry_at_the_same_instant_is_never_retired_for_a_trade_proved_flat(tmp_path):
    """Codex adversarial review of 44b8334c: two entries on one market at one instant (a clock set back) — the record of
    the second is never retired for the first's trade proved flat: its entry's cloid must be the proved trade's."""
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))
    _pass(tmp_path, hl)                                    # the first trade reconciled, its record retired
    assert _opened(tmp_path) is None
    second = enter(tmp_path, A)                            # another entry, same instant, another cloid
    _pass(tmp_path, hl)
    assert _opened(tmp_path) is not None and second != J.trades(tmp_path, A, NET)[f"AVAX@{AT}"].get("cloid")


def test_nothing_is_retired_while_a_sequence_runs_on_its_market(tmp_path):
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))
    assert ST.State(tmp_path, A, NET).begin(S.close("AVAX", LATER))                     # a gesture under way
    _pass(tmp_path, hl)
    assert _opened(tmp_path) is not None


def test_retire_is_a_compare_and_swap_on_the_record_s_instant_and_entry(tmp_path):
    cloid = enter(tmp_path, A)
    st = ST.State(tmp_path, A, NET)
    st.set_opened("AVAX", dict(st.opened("AVAX"), cloid=cloid))
    assert st.retire("AVAX", at=AT + 1, cloid=cloid) is False and st.opened("AVAX") is not None
    assert st.retire("AVAX", at=AT, cloid="0x" + "9" * 32) is False and st.opened("AVAX") is not None
    assert st.retire("AVAX", at=AT, cloid=None) is False and st.opened("AVAX") is not None
    assert st.retire("AVAX", at=AT, cloid=cloid) is True and st.opened("AVAX") is None
    assert st.retire("AVAX", at=AT, cloid=cloid) is False


def test_a_proof_waiting_for_its_funding_never_retires_another_entry_at_its_instant(tmp_path):
    """Codex adversarial review of f8d53f17: a trade proved flat but « to reconcile » (its funding unread) keeps its
    proof; another entry at the same instant merges its cloid into that row — the proof stays its own entry's, and the
    next pass, its fills unread, retires nothing of the new one."""
    hl = Hyperliquid()
    cloid = enter(tmp_path, A)
    out = (OPEN_MS // J.HOUR_MS + 1) * J.HOUR_MS + 120_000          # held across a funding hour
    hl.fills[A] = [fill("AVAX", "B", "7.14", "1.74", "0.0", OPEN_MS, 1, "0.005", cloid),
                   fill("AVAX", "A", "7.13", "1.74", "1.74", out, 2, "0.005")]
    hl.funding_down = True
    now = out + J.SETTLE_MS + 60_000
    got = J.reconcile(tmp_path, A, NET, now_ms=now, read=hl)
    assert got[f"AVAX@{AT}"]["status"] == J.TO_RECONCILE and _opened(tmp_path) is None
    enter(tmp_path, A)                                     # another entry, same instant, another cloid
    hl.down = True                                         # its fills unread: the sweep before any read
    J.reconcile(tmp_path, A, NET, now_ms=now + 60_000, read=hl)
    assert _opened(tmp_path) is not None


def test_a_limit_s_record_is_never_retired_whatever_proof_is_kept(tmp_path):
    """Codex adversarial review of f8d53f17: the exclusion of limits held where the record is removed, under the state's
    lock — never trusting a proof kept in the journal."""
    cloid = enter(tmp_path, A, gtc=True)
    assert ST.State(tmp_path, A, NET).retire("AVAX", at=AT, cloid=cloid) is False
    assert _opened(tmp_path) is not None
