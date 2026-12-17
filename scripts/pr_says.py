"""A PULL REQUEST SAYS ITS RESULT, ITS RISK AND ITS PROOF, OR IT IS NOT MERGED (skill `livraison`; lighter delivery
circuit ratified by Vincent on 2026-12-15: « Oui, OK, je vais y aller. Tu peux tout mettre en place maintenant. »,
`pr_says.py` reduced to Result, Risk, Proof, with no police of their vocabulary).

    python3 scripts/pr_says.py BODY_FILE CHANGED_FILE [--framing NN-FOLDER]

CHANGED_FILE: the paths the PR changes, one per line. Required, each a bold label followed by a few words on the same
paragraph (« **Result.** … »): **Result.**, **Risk.**, **Proof.**, whatever their words. With `--framing` (passed by the
merge guard with Vincent's words on a framing): **Framing.**, citing that very folder of openinterests-reviews (framing
89-livraison-continue). Exit 0 when it says them all, 1 with what is missing. Run by `scripts/merge_when_green.sh` on
the description of the head it merges.

    python3 scripts/pr_says.py --reserved CHANGED_FILE [--root REPO]
    python3 scripts/pr_says.py --strict CHANGED_FILE [--root REPO]

WHAT DOES NOT UNDO ITSELF IS VINCENT'S (his « Ok » of 2026-11-27 on reviews/73 §4): the paths of the change that belong to
his column — the capital contract, the references he validated (every folder a VALIDATED.json pins, the UX registry,
`tests/test_ux_coverage.py`), any path naming a secret — and the core of the guardrails (`GATE`): the permissions and
hooks of `.claude/settings.json`, this file, the merge script and what it trusts, what runs without a click (but
`BY_FRAMING`),
`tests/test_harness_rules.py`, the capital list (`deploy/capital-paths.txt`), what decides the Mainnet swap's effects and
the presentation check. The guardrails of the agent's own work (`BY_FRAMING`, Vincent 2026-12-17) are released by his
words on the framing of their work, as the references he validated. The merge script runs THIS FILE AS
ON origin/main, never the checkout being merged. Exit 0 when there is none, 1 with them, one per line: the merge script
holds such a PR until his words. `--strict` names those his words ratify on a head, never by a framing."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ALWAYS = ("Result", "Risk", "Proof")
#: AT LEAST A FEW WORDS AFTER ITS LABEL — never the label alone
SAID = 12

#: HIS COLUMN, AS PATHS (CLAUDE.md, « Ce qui revient à Vincent »)
CONTRACT = "docs/CONTRAT-CAPITAL.md"
UX_GUARD = "tests/test_ux_coverage.py"
#: THE GUARDRAILS, HIS WORDS ON THE HEAD FOR THEIR CORE, ON A FRAMING FOR `BY_FRAMING` BELOW (Vincent, 2026-12-17: « je veux qu'on trouve un moyen pour arrêter
#: ce cinéma afin que tu puisses livrer de bout en bout sans validation, jusqu'à la livraison complète du cadrage
#: validé »): what judges a merge and what it trusts (its receipts, the full proof, the lane), what runs without a
#: click (the auto mode rules, the Mainnet guard, the one push to a main), and the harness rules that hold them
GATE = frozenset({".claude/settings.json", "scripts/pr_says.py", "scripts/merge_when_green.sh",
                  "scripts/merge_guard.py",
                  "tests/test_harness_rules.py", "scripts/local_tests_guard.py",
                  #: the one push to a main an allow rule lets run without a click, the reviews' (Vincent, 2026-12-13)
                  "scripts/push_reviews.py",
                  #: no full proof dispatched by hand (framing 89-livraison-continue, Vincent 2026-12-08)
                  "scripts/proof_dispatch_guard.py",
                  #: what writes the receipts the merge guard trusts (audit of 2026-12-06)
                  "scripts/local_tests.py",
                  #: and what decides its selection and reuse (Opus review of #1635, finding 4; Vincent, 2026-12-06)
                  "scripts/ci_select.py",
                  "scripts/full_suite_green.py", "scripts/ci_delivery_lane.py",
                  #: the auto mode rules (what the classifier lets run without a click) and the script that installs them
                  ".claude/auto-mode.json", "scripts/auto_mode.py", "scripts/mainnet_guard.py",
                  #: what Mainnet installs before its full proof: any diff that touches none of these paths (lighter
                  #: circuit, 2026-12-15)
                  "deploy/capital-paths.txt",
                  #: the chain that runs the Mainnet gestures itself, and the code that takes a
                  #: test out of every run (security review and review 1 of the circuit, 2026-12-15; the list of the
                  #: tests in quarantine, tests/quarantine.txt, is not held: it expires, and never holds a capital test)
                  "scripts/deliver.py", "tests/conftest.py",
                  #: the plugin every part of the full proof loads (`-p tests.proof_plugin`): it writes its outcomes
                  "tests/proof_plugin.py",
                  #: and the verifier of the full proof (its workflows are a folder, below)
                  "scripts/proof_coverage.py",
                  #: what decides the effects of the swap on Mainnet and checks the proof record there (`proof_holds`,
                  #: `local_holds`): the capital lane's own enforcement (Vincent's objection of 2026-11-29: « c'est le
                  #: script appelé qui décide de ses effets sur Mainnet »; security review of #1750)
                  "deploy/mainnet-swap.sh", "deploy/mainnet-env.sh",
                  #: the only way the guardrails a framing releases reach Mainnet: judged by the guard, then run
                  "scripts/mainnet_reads.py"})
#: THE GUARDRAILS HIS WORDS ON A FRAMING RELEASE, NO HEAD NAMED (same words of 2026-12-17): they run without a click
#: (a session hook, the session's start), so they stay held, but they shape the agent's own work, never what judges a
#: merge, a receipt, a proof, the swap, the auto mode or what he validates: the session's message, the day's digest and
#: the Actions budget it reads, the review budget, the browser-test guard. They reach Mainnet only through
#: `scripts/mainnet_reads.py` (core), never write a test receipt nor allow a tool call (`tests/test_harness_rules.py`)
BY_FRAMING = frozenset({"scripts/session_rules.py", "scripts/review_budget.py", "scripts/test_impact_guard.py",
                        "scripts/actions_minutes.py", "scripts/daily_digest.py",
                        #: the check of a page asking him to validate screens (Vincent, 2026-12-17: « j'ai dit OUI déjà
                        #: mille fois »: the guardrails of the agent's own work released by the framing)
                        "scripts/presentation_check.py"})
GATE = GATE | BY_FRAMING
#: WHAT CHANGES WHAT PYTEST COLLECTS AND RUNS, by its name in any folder (security review of the circuit, 2026-12-15)
GATE_NAMES = ("conftest.py", "pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml", "tox.ini", "setup.cfg",
              "pyproject.toml")
#: THE GUARDRAILS AS FOLDERS: every hook git would run from the repository (the relay an older installation left in a
#: clone's hooks folder runs `.githooks/pre-push` when a branch brings one back), and the workflows, the full proof's
#: own definition among them (security review of the circuit, 2026-12-15)
GATE_DIRS = (".githooks/", ".github/workflows/")
SECRET = re.compile(r"\.env($|\.)|secret|credential|\.pem$|\.key$", re.I)

#: A FRAMING CITED: its file, or its folder in the reviews repository (or that repository's clone, skill `cadrage` §5)
FRAMED = re.compile(r"CADRAGE[\w.-]*\.md|(?:openinterests-reviews|reviews-repo)/\d{2,}-")


def validated(root) -> list:
    """The folders of references Vincent validated, as this checkout has them: each one a VALIDATED.json pins, and the
    UX registry."""
    fixtures = Path(root) / "tests" / "fixtures"
    dirs = {p.parent.relative_to(root).as_posix() + "/" for p in fixtures.rglob("VALIDATED.json")}
    return sorted(dirs | {"tests/fixtures/ux/"})


def reserved(changed: list, root=Path(__file__).resolve().parents[1]) -> list:
    """The changed paths that are Vincent's to decide. A VALIDATED.json anywhere counts, even in a folder this checkout
    does not have yet (a new folder of references)."""
    folders = tuple(d.lower() for d in validated(root))
    #: A DISK THAT IGNORES CASE (macOS): every reserved path is compared without case (Opus review of #1640, m4), and a
    #: name outside ASCII, which the disk may fold to another, is held, never modelled (its security review); a reserved
    #: folder's own name (a symbolic link, a submodule: `.githooks`, no slash) too (adversarial review, F4)
    exact = {g.lower() for g in GATE | {CONTRACT, UX_GUARD}} | {d.rstrip("/") for d in GATE_DIRS}
    return [p for p in changed if p.lower() in exact or p.lower().startswith(GATE_DIRS + folders) or SECRET.search(p)
            or p.rsplit("/", 1)[-1].lower() in GATE_NAMES
            or p.rsplit("/", 1)[-1].lower() == "validated.json" or not p.isascii()]


def strict(changed: list, root=Path(__file__).resolve().parents[1]) -> list:
    """THE RESERVED PATHS HIS WORDS RATIFY ON A HEAD, NEVER BY A FRAMING (the reviews of 0951b4c4 on framing 89): the
    core of the guardrails, the capital contract, a path naming a secret, a name outside ASCII. The references he
    validated (a folder a VALIDATED.json pins, the UX registry, the UX guard) and the guardrails of the agent's own work
    (`BY_FRAMING`, Vincent 2026-12-17) are released by his words on the framing of their work."""
    folders = tuple(d.lower() for d in validated(root))

    def by_framing(p):
        low = p.lower()
        return p.isascii() and not SECRET.search(p) and (
            low.startswith(folders) or low.rsplit("/", 1)[-1] == "validated.json" or low == UX_GUARD.lower()
            or low in {g.lower() for g in BY_FRAMING})
    return [p for p in reserved(changed, root) if not by_framing(p)]


def cites(words: str, framing: str) -> bool:
    """The folder `framing` (« 89-livraison-continue ») named whole in `words`, never as a part of another name."""
    return bool(re.search(rf"(?<![\w-]){re.escape(framing)}(?![\w-])", words or ""))


def needed(changed: list = (), framing=None) -> tuple:
    """Result, Risk and Proof, whatever the paths; and the framing his words validate, when the merge names one."""
    return ALWAYS + (("Framing",) if framing else ())


def missing(body: str, changed: list = (), framing=None) -> list:
    out = []
    for label in needed(changed, framing):
        #: ITS WORDS UP TO A BLANK LINE, THE NEXT LABEL OR THE END (Codex review of a129f33b: labels on following lines
        #: lent their words to the empty ones before them)
        m = re.search(rf"\*\*{label}\.?\*\*\.?(.*?)(?=\n\s*\n|\n\s*\*\*[A-Z]|\Z)", body or "", re.S)
        words = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
        if (len(words) < SAID
                or (label == "Framing" and not (FRAMED.search(words) and cites(words, framing)))):
            out.append(label)
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] in (["--reserved"], ["--strict"]):
        root = Path(argv[3]) if argv[2:3] == ["--root"] and len(argv) > 3 else Path(__file__).resolve().parents[1]
        judge = reserved if argv[0] == "--reserved" else strict
        held = judge([x for x in Path(argv[1]).read_text().split("\n") if x.strip()], root)
        print("\n".join(held))
        return 1 if held else 0
    body = Path(argv[0]).read_text(encoding="utf-8") if Path(argv[0]).exists() else ""
    changed = [x for x in Path(argv[1]).read_text().split("\n") if x.strip()]
    framing = dict(zip(argv[2::2], argv[3::2])).get("--framing")
    gone = missing(body, changed, framing)
    if gone:
        print("The PR's description does not say: " + ", ".join(f"**{x}.**" for x in gone)
              + " (each a bold label and a few words)"
              + (f"; a **Framing.** cites the folder Vincent's words validate (openinterests-reviews/{framing})"
                 if framing else "")
              + ". Edit the description: the merge script judges it again.")
        return 1
    print("The PR says " + ", ".join(needed(changed, framing)) + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
