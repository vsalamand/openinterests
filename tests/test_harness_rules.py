"""WHAT THE HARNESS ENFORCES, AND WHAT CLAUDE.md ONLY SAYS (alignment on Anthropic's Claude Code practices, Vincent's
« Ok » of 2026-11-27 on the split of reviews/73 §4: « son accord seulement pour ce qui ne se défait pas »).

Anthropic (code.claude.com/docs/en/best-practices, /memory, /permissions): CLAUDE.md is context, not enforced
configuration — short (under 200 lines), facts, no emphasis; a rule that admits no exception is a deny rule or a hook.
These tests hold the shape so that it does not drift:
- every item of Vincent's right column (what does not undo itself) has its deny/ask rule, its auto mode rule
  (`.claude/auto-mode.json`, installed by `scripts/auto_mode.py`) or its refusing script;
- a gesture he already decided in the conversation asks no click (Vincent, 2026-11-29);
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


#: THE RECEIPTS OF `scripts/local_tests.py`, which the merge guard trusts (Opus review of #1640, m2; Vincent, 2026-12-07:
#: « Oui, au prochain lot »): never written by Claude's own file tools. `~/` is the home folder in a permission rule
#: (code.claude.com/docs/en/permissions; Claude Code's own `/statusline` rule, `Edit(~/.claude/settings.json)`), and an
#: Edit rule covers every built-in tool that writes a file (Write included). Observed on this Mac, 2026-12-07 (Chief's
#: review of 8826d632, C1), on a witness folder under the same kind of rule: a write through another case
#: (`~/.CACHE/OpenInterests/…`, APFS ignoring case) or through a symbolic link is denied too — Claude Code resolves the
#: real path, so no variant is added
RECEIPTS ="Edit(~/.cache/openinterests/local-green/**)"


def test_the_test_receipts_cannot_be_written_by_claude():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import local_tests
    assert RECEIPTS in PERMS["deny"]
    assert Path.home() / RECEIPTS[len("Edit(~/"):-len("/**)")] == local_tests.STAMPS


@pytest.mark.parametrize("folder", _validated_dirs())
def test_each_folder_of_validated_references_cannot_be_edited_by_claude(folder):
    """A new folder of references (a new VALIDATED.json) fails here until its rule is added."""
    assert f"Edit(/{folder}/**)" in PERMS["deny"], folder


AUTO_MODE = json.loads((ROOT / ".claude" / "auto-mode.json").read_text(encoding="utf-8"))


def _matches(rule: str, command: str) -> bool:
    """A Bash rule as code.claude.com/docs/en/permissions documents it: the whole command text, `*` any text."""
    import fnmatch
    return fnmatch.fnmatchcase(command, rule[len("Bash("):-1])


#: COMMANDS THAT ASKED VINCENT TO CLICK THOUGH HE HAD ALREADY DECIDED (Vincent, 2026-11-29: « je ne veux plus avoir à
#: valider des commandes bash à tout bout de champs ») — 210 prompts in the week before, on Mainnet reads, the
#: delegated installation and the ratified merge his words had already decided; an `ask` rule prompts even in auto mode
#: (code.claude.com/docs/en/auto-mode-config, « Add a human checkpoint »)
NO_PROMPT = [
    "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew 'readlink -f /srv/openinterests-mainnet/current'",
    "cat ~/.cache/openinterests/mainnet-gestes/acces/ssh_config | grep -v -i identityfile",
    "ssh -o BatchMode=yes root@104.223.114.59 'systemctl is-active openinterests-mainnet-web'",
    "ssh vps-mainnet 'cd /root/openinterests && python3 scripts/machine/incidents.py check'",
    "scp proof.json vps-mainnet:/tmp/proof.json",
    '/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1553 --ratified "« ok go » on abcd1234"',
    'scripts/merge_when_green.sh 1553 3 --ratified="ok"',
    "/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1553",
    'scripts/merge_when_green.sh 1553 --alone "urgent"',
]


@pytest.mark.parametrize("command", NO_PROMPT)
def test_a_decided_gesture_asks_no_click(command):
    assert not any(_matches(r, command) for r in PERMS.get("ask", []) + PERMS["deny"] if r.startswith("Bash("))


def test_spending_asks_vincent():
    """Money outside the product: the paid ephemeral machine and the GitHub budget keep their prompt."""
    ask = set(PERMS.get("ask", []))
    assert {"Bash(*oi-dev.sh up*)", "Bash(*oi-dev.sh prolonger*)", "Bash(scw * create *)",
            "Bash(gh api *budgets*)"} <= ask


@pytest.mark.parametrize("path", ["deploy/mainnet-swap.sh", "deploy/mainnet-env.sh"])
def test_what_decides_the_swap_s_effects_is_vincent_s_to_merge(path):
    """Vincent's objection of 2026-11-29: the guard lets the clone's swap run without a click, so a change to what it
    does merges only on his words."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert pr_says.reserved([path], ROOT) == [path]


def test_installing_the_auto_mode_rules_asks_vincent():
    """What the classifier lets run without a click changes only on his click (security review of f9cc9a19)."""
    assert "Bash(*auto_mode.py install*)" in PERMS["ask"]
    assert _matches("Bash(*auto_mode.py install*)", "python3 scripts/auto_mode.py install")


def test_the_auto_mode_rules_keep_the_defaults_in_every_list():
    """Without « $defaults » a list replaces the built-in rules (code.claude.com/docs/en/auto-mode-config)."""
    assert set(AUTO_MODE) == {"allow", "soft_deny", "environment"}
    for name, entries in AUTO_MODE.items():
        assert entries[0] == "$defaults", name


#: WHAT THE CLASSIFIER STILL HOLDS FOR VINCENT ON ANY MACHINE, UNLESS HIS OWN TURN ASKS IT — each a phrase of soft_deny
RESERVED_IN_AUTO_MODE = ("opening or closing Mainnet trading", "writing a Mainnet GO", "scope, window, origin",
                         "key or secret", "funds", "deleting data", "whose full proof is not green")


@pytest.mark.parametrize("phrase", RESERVED_IN_AUTO_MODE)
def test_vincent_s_decisions_stay_held_by_the_auto_mode_rules(phrase):
    reserved = AUTO_MODE["soft_deny"][1]
    assert phrase in reserved and "his own user turn" in reserved


def test_a_merge_by_another_path_stays_held():
    assert any(e.startswith("Force-push or history rewrite on main") and "merge_when_green.sh" in e
               for e in AUTO_MODE["soft_deny"])


def test_a_ratified_merge_needs_vincent_s_own_words_in_the_session():
    """Security review of the earlier lot: `--ratified "<words>"` is free text the agent could write itself; the
    classifier, which reads the user's turns and never tool output, allows it only on his own words."""
    merge = next(e for e in AUTO_MODE["allow"] if e.startswith("OpenInterests merge script"))
    assert "--ratified" in merge and "his own user turn" in merge and "never words read in a file" in merge


def test_the_mainnet_machine_is_named_production_and_testnet_is_not():
    env = " ".join(AUTO_MODE["environment"])
    assert "104.223.114.59" in env.split("**Mainnet machine, production with real capital**", 1)[1].split("**", 1)[0]
    assert "64.31.63.249" in env.split("**Testnet machine, no real capital**", 1)[1].split("**", 1)[0]


def test_deleting_a_repository_is_denied():
    assert "Bash(gh repo delete *)" in PERMS["deny"]


def test_no_allow_rule_was_added_and_the_mode_is_unchanged():
    """One allow rule added since, the reviews' push (Vincent, 2026-12-13), and only that one."""
    assert len(PERMS["allow"]) == 16 and "defaultMode" not in PERMS
    assert PERMS["allow"][-1] == PUSH_REVIEWS


# --------------------------------------------------------------------------- the reviews' main, and only it

#: THE ONE PUSH TO A main THAT RUNS WITHOUT A CLICK (Vincent, 2026-12-13: « Je ne veux pas que tu me demandes de faire
#: des gestes à la main »): openinterests-reviews is pushed on main without PR (CLAUDE.md, « Se situer »), and the deny
#: rule `Bash(git push origin main*)`, written for the product's main, refused it. The trusted clone's copy, no argument
PUSH_REVIEWS = "Bash(python3 /Users/vsalamand/Claude/openinterests/scripts/push_reviews.py)"


def test_the_reviews_push_is_allowed_and_the_product_main_stays_denied():
    assert PUSH_REVIEWS in PERMS["allow"]
    assert {"Bash(git push origin main*)", "Bash(git push --force origin main*)"} <= set(PERMS["deny"])
    command = PUSH_REVIEWS[len("Bash("):-1]
    assert not any(_matches(r, command) for r in PERMS["deny"] + PERMS.get("ask", []) if r.startswith("Bash("))
    for other in ("git push origin main", "git push --force origin main", "cd ~/.cache/openinterests/reviews-repo",
                  f"{command} --force", f"{command} origin main", "python3 scripts/push_reviews.py"):
        assert not _matches(PUSH_REVIEWS, other), other
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert pr_says.strict(["scripts/push_reviews.py"], ROOT) == ["scripts/push_reviews.py"]


def test_the_allow_rule_names_only_that_script_with_no_wildcard():
    pushing = [r for r in PERMS["allow"] if "push" in r and not r.startswith("Bash(git push -u origin claude/")
               and not r.startswith("Bash(git push --force-with-lease -u origin claude/")]
    assert pushing == [PUSH_REVIEWS] and "*" not in PUSH_REVIEWS
    assert PUSH_REVIEWS.endswith("/scripts/push_reviews.py)") and (ROOT / "scripts" / "push_reviews.py").exists()


def _git(where, *args):
    import subprocess
    return subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True, check=True).stdout.strip()


def _clones(tmp_path):
    """A bare origin with one commit, and a clone of it on main."""
    bare, work = tmp_path / "origin.git", tmp_path / "work"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(bare))
    _git(tmp_path, "clone", "-q", str(bare), str(work))
    for k, v in (("user.name", "t"), ("user.email", "t@t"), ("commit.gpgsign", "false")):
        _git(work, "config", k, v)
    _git(work, "checkout", "-q", "-B", "main")
    _git(work, "commit", "-q", "--allow-empty", "-m", "one")
    _git(work, "push", "-q", "origin", "main")
    return bare, work


def _push_reviews():
    import importlib
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    return importlib.import_module("push_reviews")


@pytest.mark.parametrize("url", ["https://github.com/vsalamand/openinterests.git", "git@github.com:vsalamand/openinterests",
                                 "https://github.com/vsalamand/openinterests-reviews.git.evil",
                                 "https://github.com/other/openinterests-reviews.git"])
def test_the_reviews_push_refuses_another_repository(tmp_path, url):
    pr = _push_reviews()
    _, work = _clones(tmp_path)
    _git(work, "remote", "set-url", "origin", url)
    with pytest.raises(pr.Refused, match="not the reviews' repository"):
        pr.push(work, say=lambda s: None)


def test_the_reviews_push_refuses_a_push_url_or_a_rewrite_elsewhere_and_another_folder(tmp_path):
    pr = _push_reviews()
    _, work = _clones(tmp_path)
    good = "https://github.com/vsalamand/openinterests-reviews.git"
    _git(work, "remote", "set-url", "origin", good)
    _git(work, "remote", "set-url", "--push", "origin", "https://github.com/vsalamand/openinterests.git")
    with pytest.raises(pr.Refused, match="not the reviews' repository"):
        pr.push(work, say=lambda s: None)
    _git(work, "config", "--unset", "remote.origin.pushurl")
    _git(work, "config", "url.https://github.com/vsalamand/openinterests.git.pushInsteadOf", good)
    with pytest.raises(pr.Refused, match="not the reviews' repository"):
        pr.push(work, say=lambda s: None)
    (work / "sub").mkdir()
    with pytest.raises(pr.Refused, match="not the top"):
        pr.push(work / "sub", say=lambda s: None)
    assert pr.REPO == Path.home() / ".cache" / "openinterests" / "reviews-repo" and pr.main(["origin", "main"]) == 2


def test_the_reviews_push_refuses_a_non_fast_forward_and_another_branch(tmp_path):
    import re as re_
    pr = _push_reviews()
    bare, work = _clones(tmp_path)
    origin = re_.compile(re_.escape(str(bare)))
    other = tmp_path / "other"
    _git(tmp_path, "clone", "-q", str(bare), str(other))
    for k, v in (("user.name", "t"), ("user.email", "t@t"), ("commit.gpgsign", "false")):
        _git(other, "config", k, v)
    _git(other, "commit", "-q", "--allow-empty", "-m", "theirs")
    _git(other, "push", "-q", "origin", "main")
    theirs = _git(bare, "rev-parse", "main")
    _git(work, "commit", "-q", "--allow-empty", "-m", "mine")
    with pytest.raises(pr.Refused, match="not a fast-forward"):
        pr.push(work, origin=origin, say=lambda s: None)
    assert _git(bare, "rev-parse", "main") == theirs
    _git(work, "checkout", "-q", "-b", "side")
    with pytest.raises(pr.Refused, match="not main"):
        pr.push(work, origin=origin, say=lambda s: None)
    assert _git(bare, "rev-parse", "main") == theirs


def test_the_reviews_push_fast_forwards_main_and_says_what(tmp_path):
    import re as re_
    pr = _push_reviews()
    bare, work = _clones(tmp_path)
    origin = re_.compile(re_.escape(str(bare)))
    _git(work, "commit", "-q", "--allow-empty", "-m", "framing 93")
    said = pr.push(work, origin=origin, say=lambda s: None)
    assert _git(bare, "rev-parse", "main") == _git(work, "rev-parse", "HEAD")
    assert "1 commit(s)" in said and "framing 93" in said
    assert pr.push(work, origin=origin, say=lambda s: None).startswith("nothing to push")


# --------------------------------------------------------------------------- Vincent's right column, each enforced

#: EACH ITEM OF « CE QUI REVIENT À VINCENT » (CLAUDE.md) AND WHAT REFUSES IT WITHOUT HIM — a deny or ask rule of Claude's
#: tools, a script that refuses, or both
RIGHT_COLUMN = {
    "Mainnet": ["automode:installing on Mainnet a commit", "skill:deployer-mainnet", "deploy/mainnet-env.sh"],
    "commerce": ["automode:opening or closing Mainnet trading", "src/openinterests/orders/mainnet_go.py"],
    "secrets": ["Read(.env)", "reserved:.env"],
    "contrat de capital": ["Edit(/docs/CONTRAT-CAPITAL.md)", "reserved:docs/CONTRAT-CAPITAL.md"],
    "dépenses": ["Bash(*oi-dev.sh up*)", "Bash(gh api *budgets*)"],
    "suppression de données": ["Bash(gh repo delete *)", "automode:deleting data"],
    "écrans": ["Edit(/tests/fixtures/manual/web/**)", "reserved:tests/fixtures/manual/web/VALIDATED.json"],
    "garde-fous": ["reserved:.claude/settings.json", "reserved:scripts/pr_says.py", "reserved:scripts/merge_when_green.sh",
                   "reserved:tests/test_harness_rules.py", "reserved:.claude/auto-mode.json",
                   "automode:--ratified", RECEIPTS, "reserved:scripts/local_tests_guard.py"],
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
        elif m.startswith("automode:"):
            assert m[9:] in " ".join(AUTO_MODE["allow"] + AUTO_MODE["soft_deny"]), m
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
    #: THE GUARD TRUSTS WHAT WRITES ITS STAMPS (audit of 2026-12-06): relaxing the stamp relaxes the guard
    assert "scripts/local_tests.py" in pr_says.GATE
    #: AND WHAT DECIDES ITS SELECTION AND REUSE (Opus review of #1635, finding 4; Vincent, 2026-12-06): `local_tests.py`
    #: takes its graph, `tests_of` and import closure from `ci_select.py`, so relaxing it relaxes the stamp
    assert "scripts/ci_select.py" in pr_says.GATE
    #: GIT'S OWN HOOK, WHATEVER DRIVES GIT (adversarial review of the plan of 2026-12-06, lot B): the versioned hooks, the
    #: script that points git at them, and what installs it at a workspace's creation — any file of `.githooks/`
    assert pr_says.reserved([".githooks/pre-push", ".githooks/pre-commit", "scripts/install_hooks.sh", "orca.yaml"],
                            root=ROOT) == [".githooks/pre-push", ".githooks/pre-commit", "scripts/install_hooks.sh",
                                           "orca.yaml"]
    assert not pr_says.reserved([".githooksx/a", "docs/.githooks.md"], root=ROOT)
    #: A DISK THAT IGNORES CASE (macOS): `.GitHooks/pre-push` is the hook `core.hooksPath=.githooks` runs (Opus review of
    #: #1640, m4), and `Scripts/Merge_Guard.py` the guard
    assert pr_says.reserved([".GitHooks/pre-push", "Scripts/Merge_Guard.py", "ORCA.yaml"], root=ROOT) == [
        ".GitHooks/pre-push", "Scripts/Merge_Guard.py", "ORCA.yaml"]
    #: EVERY RESERVED PATH, NOT ONLY GATE (security review of #1640): the contract, the UX guard, a VALIDATED.json and
    #: a validated folder, whatever their case
    cased = ["docs/contrat-capital.md", "Tests/Test_UX_Coverage.py", "tests/fixtures/new/validated.json",
             "Tests/Fixtures/UX/home.png"]
    assert pr_says.reserved(cased, root=ROOT) == cased
    #: A NAME THE DISK READS AS ANOTHER (security review of #1640): APFS folds Unicode forms and `str.lower()` does not
    #: model them; no path of this repository is outside ASCII, so any such path is held, never modelled
    odd = ["docs/CONTRAT-CAPİTAL.md", "scripts/merge_guardK.py", "tests/fixtures/ux/café.png", "docs/note-é.md"]
    assert pr_says.reserved(odd, root=ROOT) == odd
    assert not pr_says.reserved(["docs/note.md", "src/app/x.py"], root=ROOT)
    #: `.githooks` ITSELF (adversarial review of #1640, F4): a symbolic link or a submodule is named without its slash,
    #: and `core.hooksPath=.githooks` follows it
    assert pr_says.reserved([".githooks", ".GitHooks"], root=ROOT) == [".githooks", ".GitHooks"]
    #: THE RELAY (#1637), and every file of the folder as it stands
    shipped = [p.relative_to(ROOT).as_posix() for p in (ROOT / ".githooks").iterdir()]
    assert ".githooks/relay" in shipped and pr_says.reserved(shipped, root=ROOT) == shipped


def test_no_merge_without_the_receipt_of_the_head_s_tree_on_the_reviewed_base():
    """The merge is the one barrier every harness meets (adversarial review of the plan of 2026-12-06, M2): main's guard
    reads the receipt `scripts/local_tests.py` wrote for `tree(head)` with main's own reader, extracted beside it, and
    refuses a missing one or one made against another base."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import merge_guard
    import local_tests
    source = (ROOT / "scripts" / "merge_guard.py").read_text()
    assert merge_guard.STAMPS == local_tests.STAMPS and "tested(repo_dir, head, base, paths)" in source
    #: ONE CLASSIFICATION, read by both sides (Vincent, 2026-12-06, the third way of M2): the guard has no rule of its own
    assert "local_tests.classify(" in source and "RISKY" not in source and "document(" not in source
    assert "classify(p, (ROOT / p).exists())" in (ROOT / "scripts" / "local_tests.py").read_text()
    assert "scripts/local_tests.py" in (ROOT / "scripts" / "merge_when_green.sh").read_text()


def test_a_fix_says_its_cause_and_a_new_source_its_framing_at_merge():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert "Cause" in pr_says.needed(["scripts/x.py"], lineage=["fix/x"])
    added = [{"filename": "src/openinterests/market/new_source.py", "status": "added", "patch": ""}]
    assert "Framing" in pr_says.needed(["src/openinterests/market/new_source.py"], files=added)
    merge = (ROOT / "scripts" / "merge_guard.py").read_text(encoding="utf-8")
    assert '"--lineage", str(lineage), "--files-json", str(files_json)' in merge


# --------------------------------------------------------------- continuous delivery (framing 89-livraison-continue)
# Vincent, 2026-12-08: « je ne veux pas que ces regles soient seulement dans ta mémoire. Elles doivent etre appliquées
# automatiquement. Par un hook si nécessaire »: each mechanism of the framing, held here so that none disappears.

def test_his_words_on_a_framing_release_only_validated_references_never_the_guardrails_nor_the_capital():
    """The merge guard: his words written in the folder of openinterests-reviews they validate, cited by the PR's
    **Framing.**, release a reference he validated without a head; the guardrails and the capital (`pr_says --strict`)
    still need his words on the head (the reviews of 0951b4c4)."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import merge_guard
    import pr_says
    merge = (ROOT / "scripts" / "merge_guard.py").read_text(encoding="utf-8")
    assert "require(args.ratified and args.framing," in merge and "require(framed(args.framing, args.ratified)," in merge
    assert "require(args.ratified and args.ratified_head == head," in merge and '"--strict"' in merge
    assert merge_guard.FRAMING.fullmatch("89-livraison-continue") and not merge_guard.FRAMING.fullmatch("../89-x")
    held = [".claude/settings.json", ".claude/auto-mode.json", "scripts/pr_says.py", "scripts/merge_guard.py",
            "scripts/merge_when_green.sh", "tests/test_harness_rules.py", "docs/CONTRAT-CAPITAL.md",
            "deploy/mainnet-swap.sh", "deploy/mainnet-env.sh", "deploy/local-proof-paths.txt",
            "scripts/proof_dispatch_guard.py", "scripts/mainnet_guard.py", "deploy/oi.key"]
    assert pr_says.strict(held, ROOT) == held
    assert pr_says.strict(["tests/fixtures/ux/SURFACES.json", "tests/test_ux_coverage.py"], ROOT) == []
    body = "**Framing.** openinterests-reviews/89-livraison-continue, validated."
    assert pr_says.missing(body, ["scripts/x.py"], framing="89-livraison-continue") == ["Result", "Risk", "Proof",
                                                                                         "Review"]
    assert "Framing" in pr_says.missing(body, ["scripts/x.py"], framing="90-another")


def test_mainnet_accepts_a_local_record_only_when_every_path_changed_is_listed_without_capital():
    """deploy/mainnet-env.sh: a record `"workflow": "local"` holds only when the clone reads its tree, the commit
    descends from the served one, and every path of their diff is listed without capital, as the SERVED commit has the
    list; any other path, a new one included, needs the full proof (the reviews of 0951b4c4)."""
    env = (ROOT / "deploy" / "mainnet-env.sh").read_text(encoding="utf-8")
    assert 'r.get("workflow") == "local"' in env and 'local_holds "$sha"' in env
    assert 'rev-parse --verify -q "$sha^{tree}"' in env and 'show "$served:$LOCAL_LIST"' in env
    assert 'merge-base --is-ancestor "$served" "$sha"' in env
    assert 'hit=$(outside_list "$list" "$changed")' in env and 'LOCAL_LIST="deploy/local-proof-paths.txt"' in env
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert "deploy/local-proof-paths.txt" in pr_says.GATE


def _local_list() -> list:
    text = (ROOT / "deploy" / "local-proof-paths.txt").read_text(encoding="utf-8")
    return [x.strip() for x in text.split("\n") if x.strip() and not x.strip().startswith("#")]


#: WHAT A FILE LISTED WITHOUT CAPITAL NEVER IMPORTS DIRECTLY: the orders, the execution, the account, the wallet, the
#: decision's web handler, the trades, a signer or a relay
CAPITAL_IMPORT = re.compile(r"^openinterests\.(orders|execution|account)(\.|$)|^openinterests\.app\.(wallet|web_decide|"
                            r"trades)(\.|$)|signer|relay|sign_")


def test_each_path_listed_without_capital_exists_and_imports_no_capital():
    import ast
    import fnmatch
    import subprocess
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True,
                             check=True).stdout.split("\n")
    entries = _local_list()
    for e in entries:
        pat = e + "*" if e.endswith("/") else e
        assert any(fnmatch.fnmatchcase(p, pat) for p in tracked), f"{e} names nothing tracked"
    #: WHAT NEVER GOES ON A LOCAL RECEIPT: the capital, what installs Mainnet, the dependencies, the scripts
    for path in ("src/openinterests/orders/x.py", "src/openinterests/execution/x.py", "src/openinterests/account/x.py",
                 "src/openinterests/app/wallet.py", "src/openinterests/app/web_decide.py", "src/openinterests/app/trades.py",
                 "src/openinterests/new/x.py", "deploy/mainnet-env.sh", "deploy/local-proof-paths.txt", "pyproject.toml",
                 "uv.lock", "scripts/machine/approval.py", "scripts/signer/signer.src.js", ".github/workflows/x.yml",
                 "docs/strategies/configs/1-long-breakout-after-consolidation.json", "docs/machine/DRIVER.json",
                 "src/openinterests/market/readings.py"):
        assert not any(fnmatch.fnmatchcase(path, e + "*" if e.endswith("/") else e) for e in entries), path
    listed = {e[len("src/"):-len(".py")].replace("/", "."): e for e in entries
              if e.endswith(".py") and e.startswith("src/")}
    for e in (e for e in entries if e.endswith(".py")):
        names = _imports(ROOT / e)
        assert not [n for n in names if CAPITAL_IMPORT.search(n)], (e, [n for n in names if CAPITAL_IMPORT.search(n)])
    #: NOR IS A PYTHON FILE LISTED IMPORTED (directly) BY THE IDEAS, THE ORDERS, THE EXECUTION, THE ACCOUNT, THE
    #: NOTIFICATIONS OR scripts/machine/ (the second adverse review of a4446d29: readings.py fed the strategies'
    #: conditions, so a change of it changed what the capital acts on)
    users = [p for d in ("src/openinterests/ideas", "src/openinterests/orders", "src/openinterests/execution",
                         "src/openinterests/account", "src/openinterests/notify", "scripts/machine")
             for p in sorted((ROOT / d).rglob("*.py"))]
    assert len(users) > 20
    hits = [(str(p.relative_to(ROOT)), listed[n]) for p in users for n in _imports(p) if n in listed]
    assert not hits, hits


def test_a_script_listed_without_capital_runs_on_no_machine_and_the_delivery_s_own_are_listed():
    """Framing 91, lot 3: 0 of the 46 deliveries since 2026-11-30 could take the local record; the delivery's and the
    agents' own tooling (the delivery chain, its guards, `.claude/`, `_bmad/`) went to the full proof each time it changed.
    Listed, a script is one no unit, timer or script of a machine runs or imports, never of scripts/machine/ nor
    scripts/signer/, never the backups' key."""
    import fnmatch
    entries = _local_list()
    scripts = [e for e in entries if e.startswith("scripts/")]
    assert not [e for e in scripts if e.startswith(("scripts/machine/", "scripts/signer/")) or "*" in e
                or e.endswith("/") or e == "scripts/backup_key.py"], scripts
    machine = [p for p in (ROOT / "deploy").rglob("*") if p.is_file() and (p.suffix in (".service", ".timer", ".path")
                                                                           or p.name == "units.py")]
    machine += sorted((ROOT / "scripts" / "machine").rglob("*.py"))
    #: AND THE SHELL OF deploy/ (review of 3c2146b3): it runs scripts from the installed release (`mainnet-env.sh`,
    #: `install-paper.sh`, `switch-to-session.sh`); its comments only cite
    shells = {p: "\n".join(x for x in p.read_text(encoding="utf-8").splitlines() if not x.lstrip().startswith("#"))
              for p in sorted((ROOT / "deploy").rglob("*.sh"))}
    assert len(shells) > 5
    for e in scripts:
        stem = Path(e).stem
        for p in machine:
            text = p.read_text(encoding="utf-8")
            assert e not in text and not re.search(rf"^\s*(import|from) {stem}\b", text, re.M), (e, str(p))
        for p, code in shells.items():
            assert Path(e).name not in code, (e, str(p))
    for path in ("scripts/deliver.py", "scripts/local_tests.py", "scripts/merge_guard.py", ".claude/settings.json",
                 "_bmad/config.toml"):
        assert any(fnmatch.fnmatchcase(path, e + "*" if e.endswith("/") else e) for e in entries), path


def _imports(path) -> set:
    """The modules a Python file imports directly, `openinterests.x.y` named whether by `import openinterests.x.y`, by
    `from openinterests.x import y` or by `from openinterests.x.y import z`; a relative import (`from . import y`,
    `from ..x import y`) resolved from the file's package under `src/`."""
    import ast
    parts = Path(path).resolve().parts
    package = list(parts[parts.index("src") + 1:-1]) if "src" in parts else []
    names = set()
    for node in ast.walk(ast.parse(Path(path).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if not package or node.level > len(package):
                    continue
                base = package[:len(package) - node.level + 1]
                module = ".".join(base + ([node.module] if node.module else []))
            elif node.module:
                module = node.module
            else:
                continue
            names |= {module} | {f"{module}.{a.name}" for a in node.names}
    return names


def test_the_reverse_import_reader_sees_each_form():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "src" / "openinterests" / "ideas" / "m.py"
        f.parent.mkdir(parents=True)
        f.write_text("import openinterests.market.chart_indicators\nfrom openinterests.market import readings as r\n"
                     "from openinterests.app.home_page import x\nfrom ..app import market_data\n", encoding="utf-8")
        got = _imports(f)
    assert {"openinterests.market.chart_indicators", "openinterests.market.readings", "openinterests.app.home_page",
            "openinterests.app.market_data"} <= got


def test_deliver_chooses_the_proof_by_the_paths_without_capital():
    deliver = (ROOT / "scripts" / "deliver.py").read_text(encoding="utf-8")
    assert "outside, why = needs_full(served, sha)" in deliver
    assert "if outside == []:" in deliver and "record_local(sha, served, log, save)" in deliver
    assert 'LOCAL_LIST = "deploy/local-proof-paths.txt"' in deliver
    assert '"merge-base", "--is-ancestor", sha,' in deliver and 'receipt["files"]' in deliver


def test_the_full_proof_runs_weekly_and_is_never_dispatched_by_hand():
    flow = (ROOT / ".github" / "workflows" / "browser-nightly.yml").read_text(encoding="utf-8")
    assert '  schedule:\n    - cron: "0 3 * * 1"' in flow
    hooks = [h for e in SETTINGS["hooks"]["PreToolUse"] if "Bash" in e.get("matcher", "").split("|") for h in e["hooks"]]
    assert any(h["command"] == 'python3 "$CLAUDE_PROJECT_DIR/scripts/proof_dispatch_guard.py" hook' for h in hooks)
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert "scripts/proof_dispatch_guard.py" in pr_says.GATE
