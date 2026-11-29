"""WHAT THE HARNESS ENFORCES, AND WHAT CLAUDE.md ONLY SAYS (alignment on Anthropic's Claude Code practices, Vincent's
« Ok » of 2026-11-27 on the split of reviews/73 §4: « son accord seulement pour ce qui ne se défait pas »).

Anthropic (code.claude.com/docs/en/best-practices, /memory, /permissions): CLAUDE.md is context, not enforced
configuration — short (under 200 lines), facts, no emphasis; a rule that admits no exception is a deny rule or a hook.
These tests hold the shape so that it does not drift:
- every item of Vincent's right column (what does not undo itself) has its deny/ask rule or its refusing script;
- the deny rules stay in `.claude/settings.json` (a rule removed fails here);
- CLAUDE.md stays under 120 lines, without bold or capital emphasis, and carries the capital contract's fingerprint,
  checked against the file itself;
- docs/LIVRAISON.md is retired: no living file points to it;
- the path-scoped rules (`.claude/rules/`) each name paths that exist;
- the skills stay under 500 lines, and the ones with side effects are invoked by hand only."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
PERMS = SETTINGS["permissions"]
CLAUDE = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
MAINNET_HOST = "104.223.114.59"

#: THE DENY RULES THAT EXISTED BEFORE THIS ALIGNMENT — never removed (only restrictions are ever added)
KEPT = ("Bash(git push origin main*)", "Bash(git push --force origin main*)", "Read(.env)", "Read(**/.env)")


def _validated_dirs() -> list:
    """Each folder of references Vincent validated: the ones whose shas a VALIDATED.json pins, and the UX registry."""
    dirs = {p.parent.relative_to(ROOT).as_posix() for p in (ROOT / "tests" / "fixtures").rglob("VALIDATED.json")}
    return sorted(dirs | {"tests/fixtures/ux"})


# --------------------------------------------------------------------------- the deny and ask rules

def test_the_rules_that_existed_are_kept():
    assert set(KEPT) <= set(PERMS["deny"])


def test_a_merge_by_hand_and_an_admin_bypass_are_denied():
    """Only `scripts/merge_when_green.sh` merges (it calls `gh pr merge` itself, which no rule of Claude's sees)."""
    deny = set(PERMS["deny"])
    assert {"Bash(gh pr merge *)", "Bash(* --admin *)", "Bash(* --admin)"} <= deny
    assert not any("gh pr merge" in r for r in PERMS.get("allow", []))


def test_the_capital_contract_cannot_be_edited_by_claude():
    assert "Edit(/docs/CONTRAT-CAPITAL.md)" in PERMS["deny"]


@pytest.mark.parametrize("folder", _validated_dirs())
def test_each_folder_of_validated_references_cannot_be_edited_by_claude(folder):
    """A new folder of references (a new VALIDATED.json) fails here until its rule is added."""
    assert f"Edit(/{folder}/**)" in PERMS["deny"], folder


def test_a_shell_on_mainnet_asks_vincent():
    ask = set(PERMS.get("ask", []))
    for tool in ("ssh", "scp", "rsync"):
        assert f"Bash({tool} *{MAINNET_HOST}*)" in ask and f"Bash({tool} *vps-mainnet*)" in ask, tool
    assert "Bash(*mainnet-gestes*)" in ask                  # the access kit's ssh_config, -F …/mainnet-gestes/…


def test_spending_asks_vincent():
    ask = set(PERMS.get("ask", []))
    assert {"Bash(*oi-dev.sh up*)", "Bash(*oi-dev.sh prolonger*)", "Bash(scw * create *)",
            "Bash(gh api *budgets*)"} <= ask


RATIFIED = "Bash(*merge_when_green.sh* --ratified*)"


def _matches(rule: str, command: str) -> bool:
    """A Bash rule as code.claude.com/docs/en/permissions documents it: the whole command text, `*` any text."""
    import fnmatch
    return fnmatch.fnmatchcase(command, rule[len("Bash("):-1])


@pytest.mark.parametrize("command", [
    '/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1553 --ratified "« ok go » on abcd1234"',
    'scripts/merge_when_green.sh 1553 3 --ratified="ok"',
    'bash scripts/merge_when_green.sh --ratified "ok" 1553',
    'cd /x && /Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1553 --alone "y" --ratified "ok"'])
def test_a_merge_on_vincent_s_words_asks_him_to_confirm_that_exact_call(command):
    """Security review of this lot: `--ratified "<words>"` is free text the agent could write itself; the harness asks
    the human to confirm the call (his words in chat, then his click on that prompt)."""
    assert RATIFIED in PERMS["ask"]
    assert _matches(RATIFIED, command.split(" && ")[-1])


@pytest.mark.parametrize("command", ["/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1553",
                                     'scripts/merge_when_green.sh 1553 --alone "urgent"'])
def test_an_ordinary_merge_asks_nothing(command):
    assert not any(_matches(r, command) for r in PERMS["ask"] + PERMS["deny"] if r.startswith("Bash("))


def test_deleting_a_repository_is_denied():
    assert "Bash(gh repo delete *)" in PERMS["deny"]


def test_no_allow_rule_was_added_and_the_mode_is_unchanged():
    assert len(PERMS["allow"]) == 15 and "defaultMode" not in PERMS


# --------------------------------------------------------------------------- Vincent's right column, each enforced

#: EACH ITEM OF « CE QUI REVIENT À VINCENT » (CLAUDE.md) AND WHAT REFUSES IT WITHOUT HIM — a deny or ask rule of Claude's
#: tools, a script that refuses, or both
RIGHT_COLUMN = {
    "Mainnet": ["Bash(ssh *104.223.114.59*)", "skill:deployer-mainnet", "deploy/mainnet-env.sh"],
    "commerce": ["Bash(ssh *104.223.114.59*)", "src/openinterests/orders/mainnet_go.py"],
    "secrets": ["Read(.env)", "reserved:.env"],
    "contrat de capital": ["Edit(/docs/CONTRAT-CAPITAL.md)", "reserved:docs/CONTRAT-CAPITAL.md"],
    "dépenses": ["Bash(*oi-dev.sh up*)", "Bash(gh api *budgets*)"],
    "suppression de données": ["Bash(gh repo delete *)", "Bash(ssh *104.223.114.59*)"],
    "écrans": ["Edit(/tests/fixtures/manual/web/**)", "reserved:tests/fixtures/manual/web/VALIDATED.json"],
    "garde-fous": ["reserved:.claude/settings.json", "reserved:scripts/pr_says.py", "reserved:scripts/merge_when_green.sh",
                   "reserved:tests/test_harness_rules.py", "Bash(*merge_when_green.sh* --ratified*)"],
}


@pytest.mark.parametrize("item", sorted(RIGHT_COLUMN))
def test_each_item_of_the_right_column_is_said_and_enforced(item):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    section = CLAUDE.split("## Ce qui revient à Vincent", 1)[1].split("\n## ", 1)[0]
    assert item in section, item
    rules = set(PERMS["deny"]) | set(PERMS.get("ask", []))
    for m in RIGHT_COLUMN[item]:
        if m.startswith("Bash(") or m.startswith(("Edit(", "Read(")):
            assert m in rules, m
        elif m.startswith("skill:"):
            skill = (ROOT / ".claude" / "skills" / m[6:] / "SKILL.md").read_text(encoding="utf-8")
            assert re.search(r"^disable-model-invocation: true$", skill, re.M), m
        elif m.startswith("reserved:"):
            assert pr_says.reserved([m[9:]], ROOT) == [m[9:]], m
        else:
            assert (ROOT / m).exists(), m


# --------------------------------------------------------------------------- CLAUDE.md

#: WORDS THAT ARE NAMES IN CAPITALS, NOT EMPHASIS
NAMES = {"DORA", "GO", "CI", "PR", "HL", "VPS", "SSH", "UTC", "API", "MCP", "UX", "HIP", "CVD", "SHA", "TTC", "UNKNOWN",
         "FLAT", "README", "PILOTAGE", "LIVRAISON", "BRIQUES", "DEVBOX", "CLAUDE", "CONTRAT", "CAPITAL", "MOMENTUM",
         "TESTNET", "MAINNET", "READINESS", "PLAN", "BETA", "MANDATE", "JSON", "CSS", "HTML", "R7", "L4", "PNL", "EUR"}


def test_claude_md_is_short_and_says_facts_without_emphasis():
    lines = CLAUDE.splitlines()
    assert len(lines) <= 120, len(lines)
    assert "**" not in CLAUDE, "bold emphasis in CLAUDE.md"
    prose = re.sub(r"`[^`]*`|\[[^\]]*\]\([^)]*\)|https?://\S+", " ", CLAUDE)
    shouted = sorted({w for w in re.findall(r"\b[A-ZÀ-Ý][A-ZÀ-Ý0-9-]{2,}\b", prose) if w not in NAMES})
    assert not shouted, f"capital emphasis in CLAUDE.md: {shouted}"


def test_claude_md_carries_the_capital_contract_fingerprint_of_the_file_itself():
    """The fingerprint moved here from docs/LIVRAISON.md: a modification of the contract is a hashed revision Vincent
    decides — the file and its fingerprint change together, or this fails."""
    said = re.findall(r"sha256 ([0-9a-f]{64})", CLAUDE)
    got = hashlib.sha256((ROOT / "docs" / "CONTRAT-CAPITAL.md").read_bytes()).hexdigest()
    assert said == [got]


def test_livraison_is_retired_and_no_living_file_points_to_it():
    assert not (ROOT / "docs" / "LIVRAISON.md").exists()
    living = [ROOT / "CLAUDE.md", ROOT / "README.md", ROOT / "docs" / "README.md", ROOT / "docs" / "PILOTAGE.md",
              ROOT / "docs" / "CI-LIMITS.md", ROOT / "docs" / "DEVBOX.md", ROOT / "docs" / "DESIGN-SYSTEM.md",
              ROOT / "docs" / "BRIQUES.md"]
    living += list((ROOT / "scripts").rglob("*.py")) + list((ROOT / "scripts").rglob("*.sh"))
    living += list((ROOT / ".claude").rglob("*.md")) + list((ROOT / ".github").rglob("*.yml"))
    living += [p for p in (ROOT / "tests").glob("test_*.py") if p.name != Path(__file__).name]
    #: ITS HISTORY, READ AT A COMMIT, IS NOT A POINTER TO IT
    history = re.compile(r"git show [0-9a-f]{7,40}:docs/LIVRAISON\.md")
    pointing = [str(p.relative_to(ROOT)) for p in living
                if "LIVRAISON.md" in history.sub("", p.read_text(encoding="utf-8"))]
    assert not pointing, pointing


# --------------------------------------------------------------------------- path-scoped rules and skills

RULES = {"ci.md": ".github/workflows/tests.yml", "mainnet.md": "deploy/mainnet-env.sh",
         "capital.md": "src/openinterests/orders/relay.py", "ecrans.md": "src/openinterests/app/pages.py"}


def _front(text: str) -> str:
    assert text.startswith("---\n"), "no frontmatter"
    return text.split("---\n", 2)[1]


@pytest.mark.parametrize("name", sorted(RULES))
def test_each_rule_loads_with_the_files_it_governs(name):
    import fnmatch
    text = (ROOT / ".claude" / "rules" / name).read_text(encoding="utf-8")
    globs = re.findall(r'^  - "([^"]+)"$', _front(text), re.M)
    assert globs, name
    import subprocess
    files = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True,
                           check=True).stdout.splitlines()

    def hits(g):
        return [f for f in files if fnmatch.fnmatch(f, g.replace("**/", "*").replace("/**", "/*"))]
    for g in globs:
        assert hits(g), f"{name}: {g} matches no file"
    assert any(RULES[name] in hits(g) for g in globs), name
    assert "**" not in text.split("---\n", 2)[2], f"{name}: bold emphasis"


def _skills() -> list:
    return sorted((ROOT / ".claude" / "skills").glob("*/SKILL.md"))


@pytest.mark.parametrize("skill", _skills(), ids=lambda p: p.parent.name)
def test_each_skill_is_under_500_lines_with_a_description(skill):
    text = skill.read_text(encoding="utf-8")
    front = _front(text)
    desc = re.search(r"^description: (.+)$", front, re.M)
    assert len(text.splitlines()) < 500 and desc and len(desc.group(1)) <= 1024


def test_the_skills_with_effects_outside_are_invoked_by_hand_only():
    for name in ("deployer-mainnet", "checkpoint"):
        front = _front((ROOT / ".claude" / "skills" / name / "SKILL.md").read_text(encoding="utf-8"))
        assert re.search(r"^disable-model-invocation: true$", front, re.M), name


def test_the_phase_skills_carry_the_procedures_that_left_livraison():
    """Their content redistributed (reviews/73 §5, item 4): the list before presenting and the reduced review chain in
    `qualite`; merging, the daily digest and DORA in `livraison`."""
    q = (ROOT / ".claude" / "skills" / "qualite" / "SKILL.md").read_text(encoding="utf-8")
    l_ = (ROOT / ".claude" / "skills" / "livraison" / "SKILL.md").read_text(encoding="utf-8")
    assert "<!-- checklist -->" in q and "deux passes au plus" in q.lower() and "justesse" in q
    assert "merge_when_green.sh" in l_ and "daily_digest.py" in l_ and "DORA" in l_


# --------------------------------------------------------------------------- the cause before the fix, the framing first

def test_a_builder_s_brief_is_judged_before_every_agent_launch():
    """Vincent, 2026-11-28 (« Il faut aussi automatiser ces réflexes dans le process. Contrôle, hook ») — twice a builder
    agent was launched to build or fix with neither a framing nor an established cause: the `Agent` hook refuses it."""
    for tool in ("Agent", "SendMessage"):          # a launch, and a message redirecting an agent already running
        hooks = [h for e in SETTINGS["hooks"]["PreToolUse"] if tool in e.get("matcher", "").split("|")
                 for h in e["hooks"]]
        assert any(h["command"] == 'python3 "$CLAUDE_PROJECT_DIR/scripts/brief_guard.py" hook' for h in hooks), tool
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import brief_guard
    import pr_says
    assert brief_guard.refused({"prompt": "Fix the collector.", "subagent_type": "general-purpose"})
    assert "scripts/brief_guard.py" in pr_says.GATE


def test_nothing_is_pushed_that_did_not_pass_its_tests_on_this_mac():
    """Vincent, 2026-11-29 (« Moi je veux de l'assurance et un système automatique. Je n'ai aucune confiance en toi et ta
    mémoire ») — five CI rounds on #1568 found what a local run would have shown: a `git push` needs the stamp
    `scripts/local_tests.py` leaves on the tree it passed."""
    hooks = [h for e in SETTINGS["hooks"]["PreToolUse"] if "Bash" in e.get("matcher", "").split("|") for h in e["hooks"]]
    assert any(h["command"] == 'python3 "$CLAUDE_PROJECT_DIR/scripts/push_guard.py" hook' for h in hooks)
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert "scripts/push_guard.py" in pr_says.GATE


def test_a_fix_says_its_cause_and_a_new_source_its_framing_at_merge():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert "Cause" in pr_says.needed(["scripts/x.py"], lineage=["fix/x"])
    added = [{"filename": "src/openinterests/market/new_source.py", "status": "added", "patch": ""}]
    assert "Framing" in pr_says.needed(["src/openinterests/market/new_source.py"], files=added)
    merge = (ROOT / "scripts" / "merge_when_green.sh").read_text(encoding="utf-8")
    assert '--lineage "$lineage" --files-json "$filesjson"' in merge
