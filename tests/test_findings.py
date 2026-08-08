"""The register maintains itself, or it decays into a snapshot.

Left to a human it is written once and rots — which is exactly how the
same finding reached its sixth round. These tests pin the merge, because
the merge is the only reason the register will still be true in a month.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "findings", REPO / "analysis" / "findings.py")
findings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(findings)

REG = """# Panel findings

## Open — brief

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|
| B-01 | IV cited for a later event | 08-04 → 08-07 (4×) | `lint` |

## Open — chart

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|

## Fixed

| ID | Finding | Fixed | Test |
|---|---|---|---|
| A-03 | live price missing | #126 | `test_x` |
"""


def test_a_returning_finding_is_counted_not_re_filed():
    out = findings.merge(REG, [{"id": "B-01", "verdict": "persiste",
                                "text": "still there", "product": "brief"}],
                         today="08-08")
    row = next(l for l in out.splitlines() if l.startswith("| B-01"))
    assert "08-04 → 08-08 (5×)" in row
    # the wording of the row is OURS, not the reviewer's paraphrase
    assert "IV cited for a later event" in row and "still there" not in row


def test_a_new_finding_lands_in_its_product_section_without_a_test():
    out = findings.merge(
        REG, [{"id": "NEW", "verdict": "ouvert",
               "text": "no spot marker on the axis", "product": "chart"}],
        today="08-08")
    chart = out.split("## Open — chart")[1].split("## ")[0]
    assert "| V-01 | no spot marker on the axis | 08-08 (1×) | (à définir) |" \
        in chart
    # and it lands nowhere else
    assert "no spot marker" not in out.split("## Open — chart")[0]


def test_a_new_id_never_collides_with_an_existing_one():
    out = findings.merge(REG, [{"id": "NEW", "verdict": "ouvert",
                                "text": "one", "product": "brief"}],
                         today="08-08")
    out = findings.merge(out, [{"id": "NEW", "verdict": "ouvert",
                                "text": "two", "product": "brief"}],
                         today="08-08")
    ids = [l.split("|")[1].strip() for l in out.splitlines()
           if l.startswith("| B-")]
    # newest first, like the regression path that shares this insertion —
    # what matters is that no id is reused
    assert len(ids) == len(set(ids)), ids
    assert "B-02" in ids and "B-03" in ids


def test_a_regression_is_marked_in_the_row():
    out = findings.merge(REG, [{"id": "B-01", "verdict": "regression",
                                "text": "back", "product": "brief"}],
                         today="08-08")
    row = next(l for l in out.splitlines() if l.startswith("| B-01"))
    assert "**RÉGRESSION**" in row


def test_an_invented_id_is_ignored():
    """A reviewer that hallucinates B-99 must not create a row: the register
    is the project's memory, not the model's."""
    out = findings.merge(REG, [{"id": "B-99", "verdict": "persiste",
                                "text": "invented", "product": "brief"}],
                         today="08-08")
    assert "B-99" not in out


def test_parse_reads_every_vendor_block_and_routes_chart_rows():
    text = (
        "## claude\n\nblah\n\nREGISTRE:\n"
        "B-01 | persiste | IV again\n"
        "NEW | ouvert | prose too dense\n\n"
        "## chart\n\nblah\n\nREGISTRE:\n"
        "NEW | ouvert | labels too small\n")
    got = findings.parse(text, product="brief")
    assert [(g["id"], g["product"]) for g in got] == [
        ("B-01", "brief"), ("NEW", "brief"), ("NEW", "chart")]


def test_ingest_is_a_no_op_when_no_reviewer_emitted_a_block(tmp_path):
    jrn = tmp_path / "findings.jsonl"
    p = tmp_path / "2026-08-08-panel-BTC.md"
    p.write_text("## claude\n\nno structured block here\n", encoding="utf-8")
    assert findings.ingest([p], journal=jrn, today="08-08") == []
    assert not jrn.exists()


def test_ingest_journals_because_the_vps_tree_is_reset_every_run(tmp_path):
    """The register is a TRACKED file and every run does `git reset --hard`.
    Writing it on the VPS would be writing to /dev/null with extra steps."""
    import json as _j
    jrn = tmp_path / "findings.jsonl"
    p = tmp_path / "2026-08-08-panel-BTC-checkin.md"
    p.write_text("## claude\n\nREGISTRE:\nNEW | ouvert | too long\n",
                 encoding="utf-8")
    assert len(findings.ingest([p], journal=jrn, today="2026-08-08")) == 1
    row = _j.loads(jrn.read_text(encoding="utf-8").strip())
    assert row["product"] == "checkin" and row["round"] == "2026-08-08"


def test_applying_the_same_round_twice_never_inflates_a_count():
    """An inflated count is worse than no count: the whole point of the
    register is that "sixth round" is a fact, not a feeling."""
    entries = [{"id": "B-01", "verdict": "persiste", "text": "again",
                "product": "brief", "round": "2026-08-08"}]
    once = findings.apply_journal(REG, entries)
    twice = findings.apply_journal(once, entries)
    assert once == twice
    row = next(l for l in once.splitlines() if l.startswith("| B-01"))
    assert "(5×)" in row
    assert "2026-08-08" in findings.applied_rounds(once)


def test_apply_folds_rounds_in_order_and_stamps_each():
    entries = [
        {"id": "B-01", "verdict": "persiste", "text": "x", "product": "brief",
         "round": "2026-08-09"},
        {"id": "B-01", "verdict": "persiste", "text": "x", "product": "brief",
         "round": "2026-08-08"},
    ]
    out = findings.apply_journal(REG, entries)
    row = next(l for l in out.splitlines() if l.startswith("| B-01"))
    assert "(6×)" in row and "→ 2026-08-09" in row
    assert findings.applied_rounds(out) == ["2026-08-08", "2026-08-09"]


def test_three_vendors_reporting_the_same_thing_make_one_row():
    """They review the same artefact under the same lens, so a real problem
    comes back three times. Without merging, the register would grow three
    rows a round and become the pile it exists to prevent."""
    entries = [
        {"id": "NEW", "verdict": "ouvert", "product": "chart",
         "round": "08-08", "text": "Empilement d'étiquettes à gauche (AVWAP, spot, no-trade zone)"},
        {"id": "NEW", "verdict": "ouvert", "product": "chart",
         "round": "08-08", "text": "Étiquettes empilées à gauche : AVWAP et spot se chevauchent"},
        {"id": "NEW", "verdict": "ouvert", "product": "chart",
         "round": "08-08", "text": "Le contraste des bougies rouges est réduit par le fond"},
    ]
    out = findings.merge(REG, entries, today="08-08")
    rows = [l for l in out.splitlines() if l.startswith("| V-")]
    assert len(rows) == 2, rows       # the two DISTINCT findings


def test_a_returning_id_is_never_deduped_away():
    entries = [{"id": "B-01", "verdict": "persiste", "text": "a",
                "product": "brief", "round": "08-08"},
               {"id": "B-01", "verdict": "persiste", "text": "a",
                "product": "brief", "round": "08-08"}]
    out = findings.merge(REG, entries, today="08-08")
    row = next(l for l in out.splitlines() if l.startswith("| B-01"))
    assert "(6×)" in row              # counted once per vendor, on purpose


def test_the_fold_in_reads_the_path_the_backup_actually_writes():
    """The register feeds itself only if the two halves agree on where the
    journal lives. The backup commits under `data/`; `--from-backup` read
    the repository root and printed "no journal on the backup branch yet"
    — politely, forever. An automation that reports success while doing
    nothing is precisely what the register exists to catch, and it was
    sitting inside the register's own feed."""
    src = (REPO / "analysis" / "findings.py").read_text(encoding="utf-8")
    wf = (REPO / ".github" / "workflows" / "backup.yml").read_text(
        encoding="utf-8")
    assert "findings.jsonl" in wf and "cp -f backup/* data/" in wf
    assert "origin/vps-data-backup:data/findings.jsonl" in src


def test_every_test_the_register_names_actually_exists():
    """Vincent, 2026-08-07: *"il faut les mettre à jour de façon continue
    pour éviter un max les bugs."* The register's whole claim is that a
    fixed finding names the test that keeps it fixed — and NOTHING was
    checking that the name resolves. Twice in one afternoon a row cited a
    test that had been renamed or deleted with the code it tested, and
    twice a row was filed with prose instead of a name. A register that
    points at tests which do not exist is worse than no register: it says
    the finding is guarded when nothing guards it."""
    import re
    reg = (REPO / "docs" / "PANEL-FINDINGS.md").read_text(encoding="utf-8")
    named = set()
    for row in reg.splitlines():
        if not row.startswith("| "):
            continue
        for m in re.findall(r"`(test_[a-z0-9_]+)`", row):
            named.add(m)
    assert len(named) >= 25, named          # the register cites tests at all
    have = set()
    for f in (REPO / "tests").rglob("test_*.py"):
        have |= set(re.findall(r"^def (test_[a-z0-9_]+)",
                               f.read_text(encoding="utf-8"), re.MULTILINE))
    missing = sorted(named - have)
    assert missing == [], missing

def test_a_closed_row_cited_again_reopens_as_a_regression():
    """The closed rows travel to the reviewers now, so a cited ID can be
    one of them — and column 3 there is `Fixed` (a PR number), not
    `Raised`. Stamping the round count over it destroyed the fix reference
    AND left the row filed as fixed, so the regression never came back as
    open and no test could see it."""
    reg = ("# R\n\n## Open — chart\n\n"
           "| ID | Finding | Raised | Test that closes it |\n|---|---|---|---|\n\n"
           "## Fixed\n\n| ID | Finding | Fixed | Test |\n|---|---|---|---|\n"
           "| V-65 | stop label dropped | #156 | test_x |\n")
    out = findings.merge(reg, [{"id": "V-65", "verdict": "regression",
                         "text": "revu", "product": "chart"}], "08-08")
    open_part = out.split("## Fixed")[0]
    assert "V-65" in open_part                     # back where it can be seen
    assert "RÉGRESSION" in open_part
    assert "#156" in open_part                     # the fix reference survives
    assert "V-65" not in out.split("## Fixed")[1]  # and left the closed list

def test_a_row_that_confirms_a_fix_is_not_journalled():
    """Round 12, Grok: `K-24 | persiste | date résolue, pas de double
    datation`. `persiste` means "the DEFECT is still there"; the reviewer
    used it for "the FIX persists" — the opposite polarity — and both rows
    were journalled as open findings. A register that files a confirmation
    as open lies about how much work is left."""
    text = ("REGISTRE:\n"
            "K-24 | tient | date résolue, pas de double datation\n"
            "K-19 | tient | « One thing today » correct, pas de « Nothing »\n"
            "A-38 | regression | agrégat +28.4R toujours incohérent\n"
            "NEW | ouvert | le tri WAITING n'affiche pas la distance\n")
    rows = findings.parse(text, product="checkin")
    ids = [r["id"] for r in rows]
    assert "K-24" not in ids and "K-19" not in ids     # confirmations
    assert ids == ["A-38", "NEW"], rows                # real defects only


def test_a_defect_is_never_dropped_for_the_words_it_uses():
    """The first attempt inferred confirmations from PROSE and swallowed
    seven realistic defect rows out of eight — "la date n'est toujours pas
    corrigée" contains "corrigée". Silent under-reporting is the one
    failure this register exists to prevent, and it is strictly worse than
    a confirmation showing up as a row someone can see and delete."""
    text = ("REGISTRE:\n"
            "K-01 | persiste | la date n'est toujours pas corrigée\n"
            "K-02 | persiste | l'ordre des cartes n'est pas correct\n"
            "K-03 | aggrave | toujours pas résolu, et pire qu'avant\n"
            "K-04 | regression | aucune régression ailleurs mais ce libellé est faux\n"
            "NEW | ouvert | la légende dit OK alors que la boîte est tronquée\n")
    rows = findings.parse(text, product="checkin")
    assert len(rows) == 5, rows

def test_no_closed_row_is_closed_on_nothing():
    """A row said `fixed` and named no guard at all — 44 of them, all the
    oldest, written before the "no row without a test" rule existed. They
    were closed on my word, which is exactly what produced the two check-in
    regressions of 2026-08-08: a fix nobody could re-check.

    Three verdicts are legitimate and no fourth is: a NAMED test, the word
    `judgement` (taste, prose — it WILL come back, which is information),
    or `SUPERSEDED` (the behaviour it describes no longer exists, and the
    row says so because the closed rows travel to the reviewers verbatim).
    """
    import re
    text = (REPO / "docs" / "PANEL-FINDINGS.md").read_text(encoding="utf-8")
    section, naked, seen = None, [], 0
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].split("—")[0].strip()
        elif (section.startswith("Fixed") if section else False) and \
                line.startswith("| ") and not line.startswith(("| ID", "|---")):
            seen += 1
            # THE LAST COLUMN ONLY. Scanning the whole row let a finding
            # whose DESCRIPTION quotes a test name pass with an empty guard
            # column — the same "looks guarded, is not" defect this test
            # exists to end, one level up.
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            guard = cells[-1] if len(cells) >= 4 else ""
            if not re.search(r"`test_\w+`|judgement|SUPERSEDED", guard):
                naked.append(cells[0].strip())
    # A FLOOR, or a renamed heading makes this scan zero rows and stay green
    # — which is how a guard becomes decoration.
    assert seen >= 100, f"only {seen} closed rows scanned; the heading moved?"
    assert naked == [], (
        f"{len(naked)} closed row(s) name no guard: {naked}. A fix with no "
        "test has a re-offence date; say `judgement` if none can exist.")

def test_a_dashboard_panel_file_is_filed_under_the_dashboard(tmp_path):
    """A-45. `ingest()` inferred the product from a fixed tuple that did
    not know `dashboard`, so its findings would have landed as `B-nn` brief
    rows and the `## Open — dashboard` section could never fill."""
    p = tmp_path / "2026-08-08-panel-dashboard.md"
    p.write_text("## claude\n\nnote 3/5\n\nREGISTRE:\n"
                 "NEW | ouvert | l'arithmétique ne boucle pas\n",
                 encoding="utf-8")
    jp = tmp_path / "findings.jsonl"
    n = findings.ingest([p], journal=jp, today="2026-08-08")
    assert len(n) == 1
    import json
    row = json.loads(jp.read_text(encoding="utf-8").splitlines()[0])
    assert row["product"] == "dashboard", row


def test_the_same_defect_filed_in_two_rounds_stays_one_row():
    """Per-run preview round ids fixed the silent drop and opened a second
    hole: `_dedupe` merges the three vendors of ONE round, so the same
    defect filed at 10:00 and again at 14:00 landed as two rows with two
    IDs, each demanding its own test citation — the register inflating its
    own backlog."""
    reg = ("# R\n\n## Open — chart\n\n| ID | Finding | Raised | Test |\n"
           "|---|---|---|---|\n"
           "| V-01 | VAH absent du profil de volume : seuls POC et VAL "
           "affichés | 08-08 (1×) | (à définir) |\n\n## Fixed\n\n"
           "| ID | Finding | Fixed | Test |\n|---|---|---|---|\n")
    after = findings.merge(reg, [{
        "id": "NEW", "verdict": "ouvert", "product": "chart",
        "text": "VAH absent du profil de volume, seuls POC et VAL "
                "affichés"}], "08-08-preview-1423")
    assert "V-02" not in after, after
    assert "08-08 → 08-08-preview-1423 (2×)" in after


def test_a_genuinely_different_defect_still_opens_its_own_row():
    """The merge keys on word overlap; it must not swallow a second finding
    about the same surface. Under-reporting is the one failure this
    register exists to prevent."""
    reg = ("# R\n\n## Open — chart\n\n| ID | Finding | Raised | Test |\n"
           "|---|---|---|---|\n"
           "| V-01 | VAH absent du profil de volume | 08-08 (1×) | x |\n\n"
           "## Fixed\n\n| ID | Finding | Fixed | Test |\n|---|---|---|---|\n")
    after = findings.merge(reg, [{
        "id": "NEW", "verdict": "ouvert", "product": "chart",
        "text": "pastille IN chevauche la boîte rouge sur le chart agent"}],
        "08-08-preview-1423")
    assert "V-02" in after


def test_two_opposite_defects_are_never_merged_into_one_row():
    """Word overlap says these are the same finding — 0.67 — and they name
    opposite bugs. Across rounds the bar is 0.8 for exactly this: an extra
    row costs a line, a swallowed one costs a defect nobody sees again."""
    reg = ("# R\n\n## Open — brief\n\n| ID | Finding | Raised | Test |\n"
           "|---|---|---|---|\n"
           "| B-01 | le ratio net de friction est absent de la branche "
           "haussière | 08-08 (1×) | x |\n\n## Fixed\n\n"
           "| ID | Finding | Fixed | Test |\n|---|---|---|---|\n")
    after = findings.merge(reg, [{
        "id": "NEW", "verdict": "ouvert", "product": "brief",
        "text": "le ratio net de friction est faux dans la branche "
                "haussière"}], "08-08-preview-1500")
    assert "B-02" in after, after


def test_one_round_never_bumps_the_same_row_twice():
    """`_dedupe` is pairwise and word overlap is not transitive: A matched
    B, B matched C, A did not match C, so three phrasings survived and
    bumped one row three times. "Sixth round" is the register's whole
    claim — an inflated count is worse than no count."""
    reg = ("# R\n\n## Open — chart\n\n| ID | Finding | Raised | Test |\n"
           "|---|---|---|---|\n"
           "| V-01 | les ratios R sont trop petits sur mobile | 08-08 (1×) "
           "| x |\n\n## Fixed\n\n| ID | Finding | Fixed | Test |\n"
           "|---|---|---|---|\n")
    twice = [{"id": "NEW", "verdict": "ouvert", "product": "chart",
              "round": "r", "text": "les ratios R sont trop petits sur "
                                    "mobile"},
             {"id": "NEW", "verdict": "ouvert", "product": "chart",
              "round": "r", "text": "les ratios sont R trop petits sur "
                                    "mobile aussi"}]
    after = findings.merge(reg, twice, "08-08-preview-1500")
    row = next(l for l in after.splitlines() if l.startswith("| V-01"))
    assert "(2×)" in row, row
