"""Append-only card journal (SPEC §7): JSONL source of truth + SQLite mirror.

One line per EVENT — emission, fill, resolution. No mutation ever: the JSONL
is the record, the SQLite file is a disposable query mirror rebuilt from it.
The emission event embeds the card and its canonical hash (proof of
anteriority, verifiable a posteriori with `verify_hash`).
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from openinterests.cards.schema import SetupCard, canonical_hash

DEFAULT_JOURNAL = Path("data/cards.jsonl")


def append_event(event: dict, path=DEFAULT_JOURNAL) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


def load_events(path=DEFAULT_JOURNAL) -> list:
    path = Path(path)
    if not path.exists():
        return []
    out = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            try:
                out.append(json.loads(ln))
            except ValueError:
                continue
    return out


def emit_event(card: SetupCard, ts: str, path=DEFAULT_JOURNAL,
               reason: "str | None" = None,
               extra: "dict | None" = None) -> str:
    """Journal an emission. `reason` (why this card sits in a non-product
    arm) and `extra` (e.g. re-trigger lineage) ride the EVENT, not the
    card: they are derived facts, recomputable from the rules — the hash
    covers the prediction itself."""
    h = canonical_hash(card)
    ev = {"event": "emitted", "ts": ts, "card_id": card.card_id,
          "card": card.model_dump(), "hash": h}
    if reason is not None:
        ev["arm_reason"] = reason
    if extra:
        ev.update(extra)
    append_event(ev, path)
    return h


def emit_raw(card_dict: dict, ts: str, path=DEFAULT_JOURNAL,
             reason: "str | None" = None,
             extra: "dict | None" = None) -> str:
    """Journal a card given as a plain dict, hashed exactly like
    canonical_hash. Witness-arm use only (swing-2.2 re-triggers): a
    re-trigger keeps its PARENT's expiry, so its remaining horizon can sit
    below the schema's 2-day floor — legitimate for a card that is never
    published and never in product stats."""
    payload = json.dumps(card_dict, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False)
    h = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    ev = {"event": "emitted", "ts": ts, "card_id": card_dict["card_id"],
          "card": card_dict, "hash": h}
    if reason is not None:
        ev["arm_reason"] = reason
    if extra:
        ev.update(extra)
    append_event(ev, path)
    return h


def verify_hash(card_id: str, path=DEFAULT_JOURNAL) -> bool:
    """Recompute the emitted card's canonical hash and compare to the record.

    Hashes the STORED dict exactly as journaled — never a model round-trip.
    Round-tripping through SetupCard injects fields added to the schema
    since emission (audit 2026-08-03: `context: null` on pre-2026-07-30
    rows) and would flag every legitimate old card as tampered. The stored
    dict IS what was hashed at emit time; new schema fields never
    retroactively break anteriority proofs."""
    for ev in load_events(path):
        if ev.get("event") == "emitted" and ev.get("card_id") == card_id:
            payload = json.dumps(ev["card"], sort_keys=True,
                                 separators=(",", ":"), ensure_ascii=False)
            return hashlib.sha256(payload.encode("utf-8")).hexdigest() == ev.get("hash")
    return False


def cards_state(events: list) -> dict:
    """Fold the event log into the current view of every card.

    Returns {card_id: {"card": dict, "hash": str, "status": str,
                       "entry_ref": float|None, "exit_price": float|None,
                       "r": float|None, "resolved_ts": str|None}}.
    Later events win; unknown events are ignored (forward compatibility).
    """
    state: dict = {}
    for ev in events:
        cid = ev.get("card_id")
        if not cid:
            continue
        kind = ev.get("event")
        if kind == "emitted":
            state[cid] = {"card": ev["card"], "hash": ev.get("hash"),
                          "status": "open", "entry_ref": None,
                          "exit_price": None, "r": None, "resolved_ts": None,
                          "mfe_r": None, "mae_r": None, "filled_ts": None}
        elif cid in state and kind == "filled":
            state[cid]["status"] = "filled"
            state[cid]["entry_ref"] = ev.get("entry_ref")
            state[cid]["filled_ts"] = ev.get("ts")  # session-of-fill slicing
        elif cid in state and kind == "resolved":
            state[cid]["status"] = ev.get("status")
            state[cid]["entry_ref"] = ev.get("entry_ref", state[cid]["entry_ref"])
            state[cid]["exit_price"] = ev.get("exit_price")
            state[cid]["r"] = ev.get("r")
            state[cid]["resolved_ts"] = ev.get("ts")
            # Excursion bounds (absent on pre-2026-07-30 resolutions).
            state[cid]["mfe_r"] = ev.get("mfe_r")
            state[cid]["mae_r"] = ev.get("mae_r")
    return state


def build_sqlite(journal_path=DEFAULT_JOURNAL, db_path=None) -> Path:
    """Rebuild the SQLite mirror from the JSONL. The mirror is disposable."""
    journal_path = Path(journal_path)
    db_path = Path(db_path) if db_path else journal_path.with_suffix(".sqlite")
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.execute("""CREATE TABLE cards (
        card_id TEXT PRIMARY KEY, created_at TEXT, asset TEXT, timeframe TEXT,
        direction TEXT, confidence TEXT, lexicon_version TEXT, model_id TEXT,
        status TEXT, entry_ref REAL, exit_price REAL, r REAL, resolved_ts TEXT,
        hash TEXT)""")
    for cid, st in cards_state(load_events(journal_path)).items():
        c = st["card"]
        con.execute("INSERT OR REPLACE INTO cards VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            cid, c["created_at"], c["asset"], c["timeframe"], c["direction"],
            c["confidence"], c["source"]["lexicon_version"], c["source"]["model_id"],
            st["status"], st["entry_ref"], st["exit_price"], st["r"],
            st["resolved_ts"], st["hash"]))
    con.commit()
    con.close()
    return db_path
