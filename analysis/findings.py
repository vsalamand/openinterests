"""Keep `docs/PANEL-FINDINGS.md` alive without anyone remembering to.

The register works only if it is written every round. Left to a human (or
to me at the end of a build day) it decays into a snapshot — which is
exactly how the same wall finding reached its sixth round.

So each reviewer ends its review with a machine-readable block:

    REGISTRE:
    B-01 | persiste | IV front citee pour un evenement posterieur
    NEW  | ouvert   | la ligne de spot manque sur l'axe
    A-03 | regression | le prix courant a disparu du livre

Two steps, because the register lives in git and the VPS hard-resets its
working tree on every run — an edit written there would be destroyed by
the next `git reset --hard`:

  `--ingest` (VPS, every round) appends the parsed entries to
      `data/findings.jsonl`, an append-only journal like every other one,
      carried across the reset by DATA_KEEP;
  `--apply` (dev container, at ship time) folds the journal into
      `docs/PANEL-FINDINGS.md`: bumps the seen-count and last-seen date of
      an ID that came back, appends a NEW finding to its product's Open
      section with its test column set to `(à définir)` — so the register
      test fails until someone names one — and marks a regression.

`--apply` is exactly-once by construction: the register carries the list
of rounds already folded in, and a round is never counted twice.

Everything is a pure text transform (`merge`) so it is testable without
files, and the CLI is a thin shell around it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REGISTER = REPO / "docs" / "PANEL-FINDINGS.md"
#: Append-only, on the VPS, in DATA_KEEP — the register itself is a
#: tracked file that every run's `git reset --hard` would destroy.
JOURNAL = REPO / "data" / "findings.jsonl"

#: product -> (Open section heading, ID prefix)
SECTIONS = {
    "brief": ("## Open — brief", "B"),
    "tactical": ("## Open — brief", "B"),
    "swing": ("## Open — brief", "B"),
    "checkin": ("## Open — check-in", "K"),
    "agent": ("## Open — trading agent", "A"),
    "dashboard": ("## Open — dashboard", "D"),
    "chart": ("## Open — chart", "V"),
}
_BLOCK = re.compile(r"^\s*REGISTRE\s*:\s*$", re.IGNORECASE)
_ROW = re.compile(r"^\s*\|?\s*(NEW|[A-Z]-\d{2})\s*\|\s*([^|]+?)\s*\|\s*(.+?)\s*\|?\s*$",
                  re.IGNORECASE)


def parse(text: str, product: str = "brief") -> list:
    """Every REGISTRE block in a panel file -> [{id, verdict, text, product}].

    A review may carry several (one per vendor, plus the chart pass); a
    chart section's rows belong to the CHART product whatever the artefact
    under review, because that is where their fix lives.
    """
    out, on, section = [], False, product
    for line in text.splitlines():
        low = line.strip().lower()
        if low.startswith("## chart"):
            section = "chart"
        elif line.startswith("## "):
            section = product
        if _BLOCK.match(line):
            on = True
            continue
        if not on:
            continue
        m = _ROW.match(line)
        if not m:
            if line.strip():          # a non-row line ends the block
                on = False
            continue
        fid, verdict, body = m.group(1).upper(), m.group(2).lower(), m.group(3)
        # A CONFIRMATION IS NOT A FINDING, and it says so in the VERDICT.
        # `persiste` means "the defect is still there"; a reviewer used it
        # for "the FIX persists" and both rows were journalled as work
        # (round 12). The protocol now has a slot for that — `tient` — so
        # nothing has to be inferred from prose. The first attempt DID
        # infer it, and swallowed seven realistic defect rows out of eight
        # ("la date n'est toujours pas corrigée" contains "corrigée"):
        # silent under-reporting is the one failure this register exists
        # to prevent, and it is strictly worse than a confirmation showing
        # up as a row I can see and delete.
        if verdict in _CONFIRMATIONS:
            continue
        out.append({"id": fid, "verdict": verdict, "text": body.strip(),
                    "product": section})
    return out


#: Verdicts that report a fix HOLDING, not a defect. They carry no work,
#: and a register that files them as open lies about how much is left.
_CONFIRMATIONS = {"tient", "ok", "resolu", "résolu", "corrige", "corrigé"}


def _rows(text: str) -> dict:
    """{finding id: (line index, cells)} across the whole register."""
    found = {}
    for i, line in enumerate(text.splitlines()):
        if not line.startswith("| "):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells and re.fullmatch(r"[A-Z]-\d{2}", cells[0]):
            found[cells[0]] = (i, cells)
    return found


def _next_id(text: str, prefix: str) -> str:
    used = [int(m) for m in re.findall(rf"^\| {prefix}-(\d+) ", text,
                                       re.MULTILINE)]
    return f"{prefix}-{max(used) + 1 if used else 1:02d}"


def _key(text: str) -> frozenset:
    """Words that carry meaning in a finding, for near-duplicate detection."""
    words = re.findall(r"[a-zàâçéèêëîïôûùüÿñ]{4,}", text.lower())
    return frozenset(words) - {"dans", "pour", "avec", "sans", "plus", "sont",
                               "chart", "check", "brief"}


def _dedupe(entries: list) -> list:
    """Three vendors reporting the same thing is ONE finding.

    They review the same artefact under the same lens, so a real problem
    comes back three times — as three `NEW` rows unless something merges
    them. Overlap on the meaningful words is enough: these are one-line
    findings, not essays.
    """
    out: list = []
    for e in entries:
        if e["id"] != "NEW":
            out.append(e)
            continue
        twin = next((o for o in out if o["id"] == "NEW"
                     and o["product"] == e["product"]
                     and o.get("round") == e.get("round")
                     and _overlap(o["text"], e["text"]) >= SAME_ROUND),
                    None)
        if twin is None:
            out.append(e)
    return out


def _overlap(a: str, b: str) -> float:
    ka, kb = _key(a), _key(b)
    return len(ka & kb) / len(ka | kb) if ka and kb else 0.0


#: Word-overlap bars for calling two findings the same one. They differ on
#: purpose. WITHIN one round, three vendors are describing the same
#: artefact under the same lens, so a near-miss is far more likely to be a
#: paraphrase than a second defect. ACROSS rounds the prior is much weaker,
#: and the failure is asymmetric: an extra row costs a line, a swallowed
#: one costs a defect nobody ever sees again. Measured on real pairs, 0.4
#: across rounds merges opposites — *"le ratio est absent"* and *"le ratio
#: est faux"* overlap 0.67 on words while naming different bugs.
SAME_ROUND = 0.4
ACROSS_ROUNDS = 0.8


def _open_twin(lines: list, head: str, text: str) -> "tuple | None":
    """An OPEN row of this product describing the same defect, if any.

    Only the product's own Open section: matching against Fixed rows on
    word overlap would file regressions on a coincidence, and a regression
    has its own evidence — the reviewer citing the ID.
    """
    if head not in lines:
        return None
    at = lines.index(head)
    end = next((i for i in range(at + 1, len(lines))
                if lines[i].startswith("## ")), len(lines))
    for i in range(at, end):
        if not lines[i].startswith("| "):
            continue
        cells = [c.strip() for c in lines[i].strip("|").split("|")]
        if (len(cells) >= 3 and re.fullmatch(r"[A-Z]-\d{2}", cells[0])
                and _overlap(cells[1], text) >= ACROSS_ROUNDS):
            return i, cells
    return None


def _section_of(lines: list, i: int) -> str:
    """The `## ` heading a row sits under."""
    for j in range(i, -1, -1):
        if lines[j].startswith("## "):
            return lines[j]
    return ""


def _insert_open(lines: list, product: str, row: str) -> None:
    """Put a row at the top of its product's Open section, creating it."""
    head, _ = SECTIONS.get(product, SECTIONS["brief"])
    if head not in lines:
        anchor = next((i for i, l in enumerate(lines)
                       if l.startswith("## Fixed")), len(lines))
        lines[anchor:anchor] = [head, "",
                                "| ID | Finding | Raised | Test that closes it |",
                                "|---|---|---|---|", ""]
    at = lines.index(head)
    sep = next(i for i in range(at, len(lines)) if lines[i].startswith("|---"))
    lines.insert(sep + 1, row)


def merge(register: str, entries: list, today: str) -> str:
    """Apply one round's entries to the register text. Pure function."""
    entries = _dedupe(entries)
    lines = register.splitlines()
    bumped: set = set()
    for e in entries:
        rows = _rows("\n".join(lines))
        if e["id"] != "NEW" and e["id"] in rows:
            i, cells = rows[e["id"]]
            if len(cells) < 3:
                continue
            # A CLOSED ROW CITED AGAIN IS A REGRESSION, and it goes back to
            # the Open section it belongs to. The closed rows travel to the
            # reviewers now, so a cited ID can be one of them — and column 3
            # there is `Fixed` (a PR number), not `Raised`: stamping the
            # round count over it destroyed the fix reference AND left the
            # row filed as fixed, so the regression never reappeared as
            # open and no test could see it.
            if _section_of(lines, i).startswith("## Fixed"):
                lines.pop(i)
                # The fix reference moves into the finding rather than
                # being overwritten: "it was closed by #156 and came back"
                # is the whole content of a regression.
                cells[1] = (f"**RÉGRESSION** (corrigé en {cells[2].strip()}) "
                            f"— {cells[1]}")
                cells[2] = f"{today} (1× depuis la correction)"
                _insert_open(lines, e.get("product") or "brief",
                             "| " + " | ".join(cells) + " |")
                continue
            # Column 3 is the life of the finding: first sighting, last,
            # and how many rounds it has survived. A number nobody can
            # argue with is the whole point of the register.
            seen = cells[2]
            first = seen.split("→")[0].strip().split(" ")[0] or today
            n = int((re.search(r"\((\d+)×\)", seen) or ["", "1"])[1]) + 1
            cells[2] = (f"{first} → {today} ({n}×)" if first != today
                        else f"{today} ({n}×)")
            if "regress" in e["verdict"]:
                cells[1] = "**RÉGRESSION** — " + cells[1]
            lines[i] = "| " + " | ".join(cells) + " |"
            continue
        if e["id"] != "NEW":
            continue                      # unknown ID: never invent a row
        head, prefix = SECTIONS.get(e["product"], SECTIONS["brief"])
        # A DEFECT ALREADY OPEN IS NOT A NEW ONE, even when it arrives in a
        # different round. `_dedupe` merges the three vendors of ONE round;
        # since previews became one round per run, the same defect filed at
        # 10:00 and again at 14:00 landed as two rows with two IDs, each
        # demanding its own test citation — the register inflating its own
        # backlog. A reviewer citing an ID still goes through the branch
        # above; this only catches the ones filed as NEW.
        twin = _open_twin(lines, head, e["text"])
        if twin is not None and twin[1][0] in bumped:
            # ONCE PER ROUND on this path. `_dedupe` is pairwise and word
            # overlap is not transitive: A matched B, B matched C, A did
            # not match C, so three phrasings survived dedupe and bumped
            # one row three times. An inflated recurrence count is worse
            # than no count — "sixth round" is the register's whole claim.
            # An EXPLICIT id citation still counts per vendor, on purpose.
            continue
        if twin is not None:
            i, cells = twin
            bumped.add(cells[0])
            seen = cells[2]
            first = seen.split("→")[0].strip().split(" ")[0] or today
            n = int((re.search(r"\((\d+)×\)", seen) or ["", "1"])[1]) + 1
            cells[2] = (f"{first} → {today} ({n}×)" if first != today
                        else f"{today} ({n}×)")
            lines[i] = "| " + " | ".join(cells) + " |"
            continue
        fid = _next_id("\n".join(lines), prefix)
        # `(à définir)` on purpose: the register test fails on an open row
        # with no test, so a new finding cannot quietly join the pile.
        # THROUGH `_insert_open`, the one implementation. This path used to
        # anchor on the last `| ` line of the section, which in an EMPTY
        # section is the header row — so the new row landed ABOVE the
        # `|---|` separator and broke the table. Every Open section is
        # empty right now, so the next finding filed would have hit it. The
        # regression path already anchored on the separator and got it
        # right: two implementations of one insertion, disagreeing.
        _insert_open(lines, e["product"],
                     f"| {fid} | {e['text']} | {today} (1×) | (à définir) |")
    return "\n".join(lines) + ("\n" if register.endswith("\n") else "")


def ingest(paths, journal=JOURNAL, today: str = "") -> list:
    """VPS side: append the round's entries to the journal, and RETURN them.

    Never edits the register — the working tree is hard-reset on every run,
    so an edit there would not survive to the next one. It returns the rows
    rather than a count so the caller can print them: the round's findings
    reach the dev session through a job log, and a log that says only "34
    finding(s) journalled" costs a whole retrieval round-trip to read.
    """
    entries = []
    for p in paths:
        p = Path(p)
        try:
            body = p.read_text(encoding="utf-8")
        except OSError:
            continue
        product = "brief"
        for key in ("checkin", "agent", "dashboard", "tactical"):
            if key in p.name:
                product = key
                break
        for e in parse(body, product):
            e["round"] = today
            entries.append(e)
    if not entries:
        return []
    journal = Path(journal)
    journal.parent.mkdir(parents=True, exist_ok=True)
    with journal.open("a", encoding="utf-8") as fh:
        for e in entries:
            fh.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    return entries


def digest(entries: list) -> str:
    """The round's findings, one line each, for the JOB LOG.

    The journal lives on the VPS and reaches the dev session only through a
    nightly backup or a log. Printing `34 finding(s) journalled` and
    nothing else meant every round cost a retrieval round-trip before a
    single fix could start — and the retrieval read a full panel transcript
    to recover forty short lines. Deduped, so three vendors filing one
    defect print once.
    """
    rows = _dedupe(entries)
    if not rows:
        return "findings: (none)"
    out = ["--- findings digest (deduped) ---"]
    for e in rows:
        out.append(f"{e['id']:5} {e['product']:9} {e['verdict']:11} "
                   f"{e['text']}")
    return "\n".join(out)


_APPLIED = re.compile(r"^<!-- rounds applied: (.*) -->$", re.MULTILINE)


def applied_rounds(register: str) -> list:
    m = _APPLIED.search(register)
    return [r.strip() for r in m.group(1).split(",") if r.strip()] if m else []


def apply_journal(register: str, entries: list) -> str:
    """Fold every not-yet-applied round into the register text.

    Exactly-once by construction: the register carries the rounds it has
    already absorbed, so re-running never inflates a count — and an
    inflated count would be worse than no count at all.
    """
    done = applied_rounds(register)
    fresh = [e for e in entries if e.get("round") and e["round"] not in done]
    if not fresh:
        return register
    for rnd in sorted({e["round"] for e in fresh}):
        register = merge(register, [e for e in fresh if e["round"] == rnd], rnd)
        done.append(rnd)
    stamp = "<!-- rounds applied: " + ", ".join(sorted(set(done))) + " -->"
    if _APPLIED.search(register):
        register = _APPLIED.sub(stamp, register)
    else:
        register = register.rstrip("\n") + "\n\n" + stamp + "\n"
    return register


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("panels", nargs="*", help="panel .md files of the round")
    ap.add_argument("--date", help="round id, required with --ingest")
    ap.add_argument("--ingest", action="store_true",
                    help="VPS: append the round's findings to the journal")
    ap.add_argument("--apply", action="store_true",
                    help="dev: fold the journal into docs/PANEL-FINDINGS.md")
    ap.add_argument("--journal", default=str(JOURNAL))
    ap.add_argument("--from-backup", action="store_true",
                    help="read the journal from the vps-data-backup branch "
                         "(where the nightly backup lands it) instead of the "
                         "local data/ — the dev container has no VPS journal")
    args = ap.parse_args(argv)
    if args.apply:
        entries = []
        text = None
        if args.from_backup:
            # The nightly backup already carries every journal off the VPS
            # into `vps-data-backup`. Reading it from there makes the
            # fold-in ONE command with no probe round-trip — the last
            # manual step in the correction loop (2026-08-07).
            import subprocess
            subprocess.run(["git", "fetch", "--quiet", "origin",
                            "vps-data-backup"], cwd=REPO)
            # The backup commits the journals UNDER data/ — reading
            # `findings.jsonl` at the root found nothing and said so
            # politely, forever. An automation that reports success while
            # doing nothing is the exact failure the register exists to
            # catch, and it was sitting inside the register's own feed.
            for ref in ("origin/vps-data-backup:data/findings.jsonl",
                        "origin/vps-data-backup:findings.jsonl"):
                r = subprocess.run(["git", "show", ref], cwd=REPO,
                                   capture_output=True, text=True)
                if r.returncode == 0:
                    break
            else:
                print("findings: no journal on the backup branch yet")
                return 0
            text = r.stdout
        try:
            for line in (text if text is not None
                         else Path(args.journal).read_text(
                             encoding="utf-8")).splitlines():
                if line.strip():
                    entries.append(json.loads(line))
        except OSError:
            print("findings: no journal to apply")
            return 0
        reg = Path(REGISTER)
        before = reg.read_text(encoding="utf-8")
        after = apply_journal(before, entries)
        reg.write_text(after, encoding="utf-8")
        print("findings: register updated"
              if after != before else "findings: nothing new to apply")
        return 0
    if not args.date:
        ap.error("--date is required when ingesting")
    rows = ingest(args.panels, journal=Path(args.journal), today=args.date)
    print(f"findings: {len(rows)} entr{'y' if len(rows) == 1 else 'ies'} "
          "journalled")
    print(digest(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
