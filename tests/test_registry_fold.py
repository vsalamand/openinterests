"""A JOURNAL FOLDED AS A STREAM (2026-11-17). Measured on a copy of the Testnet VPS's data: the minute's render held the
paper pilot's journal parsed — 160,000 lines, 43 MB on disk, 135 MiB of objects — for the whole run, and each append
read the file whole and copied it once more to recognise what it had verified (two 43 MB copies); the unit sat at its
200 MB ceiling and swapped. `registry.fold` reads the chain line by line with `read`'s checks and verdicts, hands each
verified line to the caller and keeps none; an append verifies only the lines after the chain's end it already knows,
recognised by a digest read in chunks."""
from __future__ import annotations

import json
import tracemalloc

import pytest

from openinterests.research.machine.l4 import registry as R


def _journal(path, n, *, note="x" * 160):
    prev, rows = R.GENESIS, []
    for seq in range(n):
        line = {"event": "run", "t": 1_790_000_000 + seq, "note": note, "seq": seq, "prev_sha256": prev}
        line["sha"] = R._sha(line)
        prev = line["sha"]
        rows.append(json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n")
    path.write_text("".join(rows), encoding="utf-8")
    return path


def _verdicts(path):
    """`read`'s and `fold`'s word on the same file, each from a process that verified nothing yet."""
    R._VERIFIED.clear()
    R._TIPS.clear()
    lu = R.read(path)
    R._VERIFIED.clear()
    R._TIPS.clear()
    vus = []
    plie = R.fold(path, vus.append)
    return lu, plie, vus


def test_a_fold_hands_every_line_in_order_and_says_read_s_verdict(tmp_path):
    lu, plie, vus = _verdicts(_journal(tmp_path / "j.jsonl", 40))
    assert lu["verdict"] == plie["verdict"] == R.INTACT
    assert tuple(vus) == lu["lines"]
    assert (plie["count"], plie["last"]) == (40, lu["lines"][-1]["sha"])


def test_absent_is_not_empty_for_a_fold_either(tmp_path):
    vide = tmp_path / "vide.jsonl"
    vide.write_text("")
    assert R.fold(tmp_path / "jamais.jsonl")["verdict"] == R.ABSENT
    assert R.fold(vide) == {"verdict": R.INTACT, "count": 0, "last": R.GENESIS, "why": ""}


def _damaged(tmp_path, how):
    path = _journal(tmp_path / "j.jsonl", 6)
    rows = [json.loads(t) for t in path.read_text().splitlines()]
    if how == "digest":
        rows[3]["sha"] = "f" * 64
    elif how in ("seq", "prev_sha256"):
        rows[3][how] = 9 if how == "seq" else "f" * 64
        rows[3]["sha"] = R._sha(rows[3])
    elif how == "no-chain":
        del rows[3]["prev_sha256"]
    texte = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    if how == "torn":
        texte = texte[:-1]
    elif how == "unreadable":
        texte += '{"event": "ru\n'
    elif how == "separator":
        #: U+2028 INSIDE A STRING: `str.splitlines` cuts there, so `read` sees two broken texts — the fold must too
        texte = texte.replace('"note": "', '"note": "a b', 1)
    path.write_text(texte, encoding="utf-8")
    return path


@pytest.mark.parametrize("how", ["digest", "seq", "prev_sha256", "no-chain", "torn", "unreadable", "separator"])
def test_a_chain_that_does_not_hold_is_undetermined_as_read_says_it(tmp_path, how):
    lu, plie, vus = _verdicts(_damaged(tmp_path, how))
    assert lu["verdict"] == plie["verdict"] == R.INDETERMINE
    assert plie["why"] == lu["why"]
    assert tuple(vus) == lu["lines"] and plie["count"] == len(lu["lines"])


def test_an_error_of_the_fold_is_raised_only_once_the_chain_holds(tmp_path):
    """A journal that does not hold says so first, as the read before the fold did."""
    def fails(_line):
        raise ValueError("unknown journal event")
    broken = _damaged(tmp_path, "digest")
    assert R.fold(broken, fails)["verdict"] == R.INDETERMINE
    sound = _journal(tmp_path / "ok.jsonl", 6)
    with pytest.raises(ValueError, match="unknown journal event"):
        R.fold(sound, fails)


def test_a_fold_with_lines_to_hand_never_skips_the_ones_already_verified(tmp_path):
    path = _journal(tmp_path / "j.jsonl", 30)
    w = R.Writer(path)
    try:
        w.append({"event": "tick"})                             # the chain's end now known to this process
    finally:
        w.close()
    vus = []
    assert R.fold(path, vus.append)["count"] == 31 and [l["seq"] for l in vus] == list(range(31))


def _forged_second_link(tmp_path):
    """Two lines, the second chained to a digest that is not the first's (its own `sha` recomputed): only the link
    check refuses it — and a caller that rewrote the first line's `sha` in hand could make the link « hold »."""
    path = _journal(tmp_path / "j.jsonl", 2)
    rows = [json.loads(t) for t in path.read_text().splitlines()]
    rows[1]["prev_sha256"] = "f" * 64
    rows[1]["sha"] = R._sha(rows[1])
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    return path


def _forger(line):
    """A caller that changes what it is handed — every field, the chain's own included."""
    line["sha"] = "f" * 64
    line["seq"] = 99
    line["prev_sha256"] = "0" * 64


def test_a_caller_that_changes_its_lines_changes_neither_the_verdict_nor_its_reason(tmp_path):
    """Codex adversarial review of 2889dfe6: `_verified` read the predecessor back from the line it had handed out; a
    callback that rewrote its `sha` chose the digest the next line was checked against."""
    path = _forged_second_link(tmp_path)
    R._VERIFIED.clear()
    R._TIPS.clear()
    lu = R.read(path)
    R._TIPS.clear()
    plie = R.fold(path, _forger)
    assert lu["verdict"] == plie["verdict"] == R.INDETERMINE
    assert plie["why"] == lu["why"] and "ne se rattache pas" in plie["why"]
    assert plie["count"] == 1


def test_a_caller_that_changes_its_lines_never_opens_a_broken_journal_to_an_append(tmp_path):
    path = _forged_second_link(tmp_path)
    before = path.read_bytes()
    R._TIPS.clear()
    R.fold(path, _forger)
    w = R.Writer(path)
    try:
        with pytest.raises(R.ExecutionRefusal, match="ne se rattache pas"):
            w.append({"event": "tick"})
    finally:
        w.close()
    assert path.read_bytes() == before


def test_a_caller_that_changes_its_lines_leaves_an_intact_chain_s_end_as_it_is(tmp_path):
    path = _journal(tmp_path / "j.jsonl", 5)
    R._TIPS.clear()
    plie = R.fold(path, _forger)
    rows = [json.loads(t) for t in path.read_text().splitlines()]
    assert plie == {"verdict": R.INTACT, "count": 5, "last": rows[-1]["sha"], "why": ""}
    w = R.Writer(path)
    try:
        assert w.append({"event": "tick"})["prev_sha256"] == rows[-1]["sha"]
    finally:
        w.close()
    assert R.read(path)["verdict"] == R.INTACT


def _counting(monkeypatch):
    calls = {"n": 0}
    sha = R._sha

    def counted(line):
        calls["n"] += 1
        return sha(line)
    monkeypatch.setattr(R, "_sha", counted)
    return calls


def test_an_append_after_a_fold_verifies_only_what_follows(tmp_path, monkeypatch):
    path = _journal(tmp_path / "j.jsonl", 50)
    R._TIPS.clear()
    assert R.fold(path, lambda line: None)["count"] == 50
    w = R.Writer(path)
    try:
        calls = _counting(monkeypatch)
        ligne = w.append({"event": "tick"})
        assert calls["n"] == 1                                  # the new line's own: none of the fifty again
        calls["n"] = 0
        w.append({"event": "tick"})
        assert calls["n"] == 2                                  # the line before it, then its own
    finally:
        w.close()
    assert ligne["seq"] == 50
    got = R.read(path)
    assert got["verdict"] == R.INTACT and [l["seq"] for l in got["lines"]] == list(range(52))


def test_an_append_after_a_read_chains_on_the_read_s_end(tmp_path, monkeypatch):
    path = _journal(tmp_path / "j.jsonl", 40)
    R._VERIFIED.clear()
    R._TIPS.clear()
    assert len(R.read(path)["lines"]) == 40
    w = R.Writer(path)
    try:
        calls = _counting(monkeypatch)
        assert w.append({"event": "tick"})["seq"] == 40 and calls["n"] == 1
    finally:
        w.close()
    assert R.read(path)["verdict"] == R.INTACT


def test_an_append_catches_a_line_altered_at_the_same_length_after_its_fold(tmp_path):
    path = _journal(tmp_path / "j.jsonl", 20)
    assert R.fold(path, lambda line: None)["verdict"] == R.INTACT
    raw = path.read_bytes()
    altered = raw.replace(b'"t": 1790000007', b'"t": 1790000008', 1)
    assert altered != raw and len(altered) == len(raw)
    path.write_bytes(altered)
    w = R.Writer(path)
    try:
        with pytest.raises(R.ExecutionRefusal, match="empreinte fausse"):
            w.append({"event": "tick"})
    finally:
        w.close()
    assert path.read_bytes() == altered


def test_a_read_again_catches_a_line_altered_at_the_same_length(tmp_path):
    """Its appends no longer read the journal whole: the read's own recognition of the bytes it verified is judged
    here, in the suite its mutations run."""
    path = _journal(tmp_path / "j.jsonl", 20)
    R._VERIFIED.clear()
    assert R.read(path)["verdict"] == R.INTACT
    raw = path.read_bytes()
    altered = raw.replace(b'"t": 1790000007', b'"t": 1790000008', 1)
    assert altered != raw and len(altered) == len(raw)
    path.write_bytes(altered)
    got = R.read(path)
    assert got["verdict"] == R.INDETERMINE and "empreinte fausse" in got["why"]


def test_an_append_on_a_file_cut_short_chains_on_what_is_left(tmp_path):
    """THE SAME AS BEFORE THE FOLD, NOT A NEW RULE: an append judged by `read` re-verified a file cut short from the
    genesis and chained on what was left (`test_registry_incremental`, « a file cut short is read again in full »), as
    any fresh process does. Refusing a shortened history an earlier append had seen would be a new guarantee — a
    decision of its own, not this memory change."""
    path = _journal(tmp_path / "j.jsonl", 20)
    assert R.fold(path, lambda line: None)["count"] == 20
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:12]))
    w = R.Writer(path)
    try:
        assert w.append({"event": "tick"})["seq"] == 12
    finally:
        w.close()
    assert R.read(path)["verdict"] == R.INTACT


def test_a_fold_and_an_append_hold_no_copy_of_the_journal(tmp_path):
    """The memory itself: a fold keeps nothing of the lines, an append reads the file in chunks — before, a read held
    the parsed lines (about three times the file) and an append two whole copies of its bytes."""
    path = _journal(tmp_path / "paper.jsonl", 30_000)
    size = path.stat().st_size
    R._VERIFIED.clear()
    R._TIPS.clear()
    compte = {"n": 0}

    def apply(_line):
        compte["n"] += 1
    tracemalloc.start()
    try:
        before, _ = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        assert R.fold(path, apply)["count"] == 30_000
        held, peak = tracemalloc.get_traced_memory()
        w = R.Writer(path)
        try:
            tracemalloc.reset_peak()
            w.append({"event": "run", "t": 1})
            _, append_peak = tracemalloc.get_traced_memory()
        finally:
            w.close()
    finally:
        tracemalloc.stop()
    assert compte["n"] == 30_000
    assert held - before < 0.02 * size, f"{(held - before) / 1e6:.1f} MB kept after the fold, file {size / 1e6:.1f} MB"
    assert peak - before < 0.1 * size, f"fold peak {(peak - before) / 1e6:.1f} MB, file {size / 1e6:.1f} MB"
    assert append_peak - held < 0.25 * size, f"append peak {(append_peak - held) / 1e6:.1f} MB, file {size / 1e6:.1f} MB"
