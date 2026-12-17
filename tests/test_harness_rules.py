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
    does merges only on his words; kept in the core on 2026-12-17 (security review of #1750): `mainnet-env.sh` checks
    the proof record on the machine, the capital lane's own enforcement."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert pr_says.reserved([path], ROOT) == [path] and path in pr_says.GATE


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


def test_claude_md_holds_the_anti_ratchet_rule_and_the_two_lanes():
    """Postmortem of the delivery circuit, ratified by Vincent on 2026-12-15 (« Oui, OK, je vais y aller. Tu peux tout
    mettre en place maintenant. »): the controls only ever grew; a control enters only when another leaves, by his words,
    one that stopped no product defect in 30 days leaves at the weekly review, and the 20 minutes are read weekly."""
    flat = re.sub(r"\s+", " ", CLAUDE)
    assert ("Règle anti-cliquet : un contrôle n'entre que si un autre sort, par les mots de Vincent ; un contrôle qui "
            "n'a arrêté aucun défaut du produit en 30 jours est retiré à la revue hebdomadaire.") in flat
    assert "Voie rapide, aucun chemin de `deploy/capital-paths.txt` changé depuis le commit servi" in flat
    assert "Voie capital" in flat and "preuve complète verte avant l'installation" in flat
    assert "la preuve complète quotidienne de la tête de `main` (03:00 UTC) couvre toutes les livraisons rapides" in flat
    assert "20 min de la demande au produit servi" in flat and "`tests/quarantine.txt`" in flat
    agents = re.sub(r"\s+", " ", (ROOT / "AGENTS.md").read_text(encoding="utf-8"))
    assert "A control enters only when another leaves, by Vincent's words" in agents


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

def test_what_writes_and_reads_the_receipts_is_held_and_no_push_is_guarded():
    """The lighter circuit (Vincent, 2026-12-15): the push guard and git's pre-push hook are gone, the merge stays the
    barrier (it requires the receipt of the head's tree). What writes the receipts and decides their selection stays
    Vincent's to merge; a hook folder brought back by a branch is held, since an older installation's relay may run it."""
    hooks = [h["command"] for e in SETTINGS["hooks"].values() for g in e for h in g["hooks"]]
    assert not [h for h in hooks if any(x in h for x in ("push_guard", "brief_guard", "phase_hint"))], hooks
    assert "UserPromptSubmit" not in SETTINGS["hooks"]
    for gone in ("scripts/push_guard.py", "scripts/brief_guard.py", "scripts/phase_hint.py", "scripts/install_hooks.sh",
                 "orca.yaml", ".githooks"):
        assert not (ROOT / gone).exists(), gone
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert {"scripts/local_tests.py", "scripts/ci_select.py"} <= pr_says.GATE
    assert pr_says.reserved([".githooks/pre-push", ".githooks", ".GitHooks/pre-push"], root=ROOT) == [
        ".githooks/pre-push", ".githooks", ".GitHooks/pre-push"]
    assert not pr_says.reserved([".githooksx/a", "docs/.githooks.md"], root=ROOT)
    #: A DISK THAT IGNORES CASE (macOS): `Scripts/Merge_Guard.py` is the guard (Opus review of #1640, m4)
    assert pr_says.reserved(["Scripts/Merge_Guard.py"], root=ROOT) == ["Scripts/Merge_Guard.py"]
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


def test_a_pr_says_result_risk_and_proof_whatever_its_words():
    """L4 of the lighter circuit (Vincent, 2026-12-15): three labels, whatever the paths and their vocabulary; the merge
    guard hands pr_says no lineage nor files, so no other label can come back through them."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    for changed in (["scripts/x.py"], ["src/openinterests/app/ui.py"], ["web/landing/index.html"]):
        assert pr_says.needed(changed) == ("Result", "Risk", "Proof")
    merge = (ROOT / "scripts" / "merge_guard.py").read_text(encoding="utf-8")
    assert "--lineage" not in merge and "--files-json" not in merge


# --------------------------------------------------------------- continuous delivery (framing 89-livraison-continue)
# Vincent, 2026-12-08: « je ne veux pas que ces regles soient seulement dans ta mémoire. Elles doivent etre appliquées
# automatiquement. Par un hook si nécessaire »: each mechanism of the framing, held here so that none disappears.

def test_his_words_on_a_framing_release_validated_references_and_the_agent_s_guardrails_never_the_core():
    """The merge guard: his words written in the folder of openinterests-reviews they validate, cited by the PR's
    **Framing.**, release a reference he validated without a head; the guardrails and the capital (`pr_says --strict`)
    still need his words on the head (the reviews of 0951b4c4)."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import merge_guard
    import pr_says
    merge = (ROOT / "scripts" / "merge_guard.py").read_text(encoding="utf-8")
    assert "require(args.ratified and args.framing," in merge and "require(framed(args.framing, args.ratified)," in merge
    assert "require(args.ratified and holds(args.ratified_head, head, base, root)," in merge and '"--strict"' in merge
    assert merge_guard.FRAMING.fullmatch("89-livraison-continue") and not merge_guard.FRAMING.fullmatch("../89-x")
    held = [".claude/settings.json", ".claude/auto-mode.json", "scripts/pr_says.py", "scripts/merge_guard.py",
            "scripts/merge_when_green.sh", "tests/test_harness_rules.py", "docs/CONTRAT-CAPITAL.md",
            "deploy/mainnet-swap.sh", "deploy/mainnet-env.sh", "deploy/capital-paths.txt", "scripts/deliver.py",
            "scripts/local_tests.py",
            "scripts/proof_dispatch_guard.py", "scripts/mainnet_guard.py", "deploy/oi.key"]
    assert pr_says.strict(held, ROOT) == held
    assert pr_says.strict(["tests/fixtures/ux/SURFACES.json", "tests/test_ux_coverage.py"], ROOT) == []
    #: the guardrails of the agent's own work, released by a framing too (Vincent, 2026-12-17: « arrêter ce cinéma »)
    agent = ["scripts/daily_digest.py", "scripts/session_rules.py", "scripts/review_budget.py",
             "scripts/presentation_check.py"]
    assert pr_says.reserved(agent, ROOT) == agent and pr_says.strict(agent, ROOT) == []
    body = "**Framing.** openinterests-reviews/89-livraison-continue, validated."
    assert pr_says.missing(body, ["scripts/x.py"], framing="89-livraison-continue") == ["Result", "Risk", "Proof"]
    assert "Framing" in pr_says.missing(body, ["scripts/x.py"], framing="90-another")


def test_mainnet_accepts_a_local_record_only_when_no_capital_path_changed():
    """deploy/mainnet-env.sh: a record `"workflow": "local"` holds only when the clone reads its tree, the commit
    descends from the served one, the SERVED commit lists the capital paths, and no path of their diff is one of them
    (the lighter circuit, Vincent 2026-12-15: a short deny-list in place of the list of the paths without capital)."""
    env = (ROOT / "deploy" / "mainnet-env.sh").read_text(encoding="utf-8")
    assert 'r.get("workflow") == "local"' in env and 'local_holds "$sha"' in env
    assert 'rev-parse --verify -q "$sha^{tree}"' in env and 'show "$served:$CAPITAL_LIST"' in env
    assert 'merge-base --is-ancestor "$served" "$sha"' in env
    assert 'hit=$(inside_list "$list" "$changed")' in env and 'CAPITAL_LIST="deploy/capital-paths.txt"' in env
    assert "local-proof-paths" not in env
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert "deploy/capital-paths.txt" in pr_says.GATE and "deploy/local-proof-paths.txt" not in pr_says.GATE


def _capital_list() -> list:
    text = (ROOT / "deploy" / "capital-paths.txt").read_text(encoding="utf-8")
    return [x.strip() for x in text.split("\n") if x.strip() and not x.strip().startswith("#")]


def _in_capital(path: str, entries: list) -> bool:
    import fnmatch
    return any(fnmatch.fnmatchcase(path, e + "*" if e.endswith("/") else e) for e in entries)


def test_each_capital_line_names_something_tracked_and_the_capital_is_covered():
    """The capital list is short and exact: each line names a tracked path (a pattern of secrets, `*.pem`, may name
    none); it covers the capital rule's paths (`.claude/rules/capital.md`), the review budget's (`review_budget.CAPITAL`),
    the signer, the keys, what installs Mainnet, and itself; the delivery's own tooling and the product's screens are not
    capital (the fast lane)."""
    import subprocess
    import sys
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True,
                             check=True).stdout.split("\n")
    entries = _capital_list()
    assert len(entries) <= 25, len(entries)
    for e in entries:
        assert e.startswith("*.") or any(_in_capital(p, [e]) for p in tracked), f"{e} names nothing tracked"
    rule = (ROOT / ".claude" / "rules" / "capital.md").read_text(encoding="utf-8").split("---")[1]
    globs = re.findall(r'^\s*- "([^"]+)"', rule, re.M)
    sys.path.insert(0, str(ROOT / "scripts"))
    import review_budget
    assert len(globs) == 4 and len(review_budget.CAPITAL) == 4
    for g in globs + list(review_budget.CAPITAL):
        sample = g.replace("**", "x/y.py").replace("*", "x.py")
        assert _in_capital(sample, entries), g
    for path in ("src/openinterests/orders/x.py", "src/openinterests/execution/x.py", "src/openinterests/account/x.py",
                 "docs/CONTRAT-CAPITAL.md", "src/openinterests/app/wallet.py", "src/openinterests/app/web_decide.py",
                 "src/openinterests/app/vendor/" + "a.js", "scripts/signer/signer.src.js", "scripts/machine/signer_server.py",
                 "scripts/backup_key.py", "deploy/mainnet-env.sh", "deploy/mainnet-swap.sh", "deploy/mainnet/units.py",
                 "deploy/capital-paths.txt", "deploy/.envsync", "deploy/session/session.env", "deploy/oi.key",
                 #: what the machines' services run and read (security review of the circuit, 2026-12-15)
                 "deploy/openinterests-paper.service", "deploy/install-paper.sh", "scripts/machine/x.py",
                 "pyproject.toml", "uv.lock", "deploy/requirements.txt", "deploy/probe-requirements.txt",
                 "docs/strategies/configs/1-long-breakout-after-consolidation.json", "scripts/deliver.py",
                 "tests/conftest.py", "conftest.py", "tests/sub/conftest.py",
                 ".github/workflows/browser-nightly.yml", "scripts/proof_coverage.py"):
        assert _in_capital(path, entries), path
    for path in ("scripts/local_tests.py", "scripts/merge_guard.py", ".claude/settings.json",
                 "src/openinterests/app/home_page.py", "src/openinterests/market/chart_indicators.py",
                 "docs/PILOTAGE.md", "tests/test_x.py"):
        assert not _in_capital(path, entries), path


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


def test_a_capital_test_or_the_harness_rules_is_never_quarantined(tmp_path, monkeypatch):
    """Security review and review 1 of the circuit (2026-12-15): tests/quarantine.txt takes a test out of every run; the
    harness rules, a test that imports a capital module or a guardrail script, or names one in a string, may never
    leave one — every run stops instead. Review 1: the former rule matched the test's path against the list's src/
    lines and never fired; the files are read here, with the real list."""
    import pytest
    from tests import conftest
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_capital_orders.py").write_text("from openinterests.orders import sizing\n")
    (tests / "test_account_view.py").write_text("import openinterests.account.keys as k\n")
    (tests / "test_relative.py").write_text("from openinterests.app import wallet\n")
    (tests / "test_gate.py").write_text("import sys\nimport mainnet_guard\n")
    (tests / "test_loaded.py").write_text("def _load(f): ...\nD = _load(\"deliver.py\")\n")
    (tests / "test_env.py").write_text("SCRIPT = 'deploy/mainnet-env.sh'\n")
    (tests / "test_web.py").write_text("from openinterests.market import chart\nfrom tests.test_x import helper\n")
    held = {f"tests/{n}.py::test_a" for n in ("test_capital_orders", "test_account_view", "test_relative", "test_gate",
                                              "test_loaded", "test_env", "test_web", "test_broken")} | {
        "tests/test_harness_rules.py::test_x", "tests/test_gone.py::test_y"}
    (tests / "test_harness_rules.py").write_text("")
    (tests / "test_broken.py").write_text("def (:\n")              # unread: held
    never = conftest.never_quarantined(held, root=tmp_path)
    assert never == held - {"tests/test_web.py::test_a", "tests/test_gone.py::test_y"}
    #: THE LIST UNREAD: EVERY ONE
    assert conftest.never_quarantined(held, tmp_path / "absent", root=tmp_path) == held
    #: THE LIST IN FORCE PASSES IT
    assert conftest.never_quarantined(set(conftest.quarantine_lines()[0] + conftest.quarantine_lines()[1])) == set()
    monkeypatch.setattr(conftest, "quarantined", lambda: ["tests/test_harness_rules.py::test_x"])
    with pytest.raises(pytest.exit.Exception, match="never quarantined"):
        conftest._out_of_quarantine(None, [])


def test_a_quarantine_line_expires_after_14_days_and_one_without_a_date_is_played(tmp_path):
    """Review 1 of the circuit (2026-12-15): a quarantine that never ends is a test removed."""
    import datetime as dt
    from tests import conftest
    lines = tmp_path / "quarantine.txt"
    lines.write_text("# why\n2026-12-15 tests/test_a.py::test_b[x]\n2026-11-30 tests/test_c.py::test_d\n"
                     "tests/test_e.py::test_f\n2026-13-40 tests/test_g.py::test_h\n")
    held, over = conftest.quarantine_lines(lines, dt.date(2026, 12, 29))
    assert held == ["tests/test_a.py::test_b[x]"]
    assert over == ["tests/test_c.py::test_d", "tests/test_e.py::test_f", "tests/test_g.py::test_h"]
    assert conftest.quarantined(lines, dt.date(2026, 12, 30)) == []


    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert {"tests/conftest.py", "scripts/deliver.py"} <= pr_says.GATE
    assert "tests/quarantine.txt" not in pr_says.GATE


def test_deliver_chooses_the_lane_by_the_capital_paths_and_runs_mainnet_under_the_guard():
    deliver = (ROOT / "scripts" / "deliver.py").read_text(encoding="utf-8")
    assert "hits, why = needs_full(served, sha)" in deliver and 'lane = "fast" if hits == [] else "capital"' in deliver
    assert "if not hold(sha, served, lane):" in deliver and "swap(previous, rollback=True)" in deliver
    assert 'CAPITAL_LIST = "deploy/capital-paths.txt"' in deliver and "record_local(sha, served, log, save)" in deliver
    assert "rollback(target, served, log, save)" in deliver and "said = mainnet_guard.reason(command)" in deliver
    assert '"merge-base", "--is-ancestor", sha,' in deliver and 'receipt["files"]' in deliver
    #: THE DAILY PROOF (Vincent, 2026-12-17): the fast lane marks its proof due, `--resume` and each delivery read it
    assert 'log["proof_due"] = "daily"' in deliver and "state, said = settle(act=True)" in deliver
    assert "state, said = settle(act=False)" in deliver and "target = last_proven(served)" in deliver


def test_the_full_proof_runs_daily_and_is_never_dispatched_by_hand():
    flow = (ROOT / ".github" / "workflows" / "browser-nightly.yml").read_text(encoding="utf-8")
    assert '  schedule:\n    - cron: "0 3 * * *"' in flow
    assert "needs.due.outputs.prove == 'true'" in flow
    hooks = [h for e in SETTINGS["hooks"]["PreToolUse"] if "Bash" in e.get("matcher", "").split("|") for h in e["hooks"]]
    assert any(h["command"] == 'python3 "$CLAUDE_PROJECT_DIR/scripts/proof_dispatch_guard.py" hook' for h in hooks)
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import pr_says
    assert "scripts/proof_dispatch_guard.py" in pr_says.GATE


def test_the_guardrails_a_framing_releases_reach_mainnet_only_through_the_core_and_allow_nothing():
    """Adversarial and security reviews of #1750: the guardrails his words on a framing release (`BY_FRAMING`) run
    without a click at each session, where no hook judges them. They name neither the machine nor an ssh command: their
    Mainnet reads go through `scripts/mainnet_reads.py` (core), which judges each one with the Mainnet guard and reads
    only exact files of two folders; and none of them allows a tool call or writes a test receipt. A limit, said: a
    check of their text, not a sandbox: code written to hide what it runs is for the review to stop."""
    import ast
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import daily_digest
    import mainnet_reads
    import mainnet_guard
    import pr_says
    assert "scripts/mainnet_reads.py" in pr_says.GATE and pr_says.strict(["scripts/mainnet_reads.py"], ROOT)
    receipts = "local" + "-green"
    for name in sorted(pr_says.BY_FRAMING):
        source = (ROOT / name).read_text(encoding="utf-8")
        words = [n.value for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        assert not [w for w in words if w in ("ssh", "mnew") or "mnew" in w or w.lstrip().startswith("ssh -")
                    or "vps-mainnet" in w or "104.223.114.59" in w], name
        assert receipts not in source and '"allow"' not in source and "'allow'" not in source, name
    #: THE CORE'S READS: exact files of two folders, the guard first, a stand-in judge only with a stand-in runner
    for bad in (["/etc/openinterests-mainnet/go.json"], ["/var/lib/openinterests-mainnet/momentum-breakout/spotting/*"],
                ["/var/lib/openinterests-mainnet/momentum-breakout/spotting/../x"], []):
        with pytest.raises(mainnet_reads.Refused):
            mainnet_reads.argv(bad)
    with pytest.raises(mainnet_reads.Refused):
        mainnet_reads.cat([daily_digest.SPOTTING_RUNS.format(day="2026-12-17")], judged=lambda line: None)
    #: THE TWO REAL READS, AS THE DIGEST BUILDS THEM, PASS THE REAL GUARD (a guard that asked would silence their lines)
    for line in (mainnet_reads.command([daily_digest.SPOTTING_RUNS.format(day="2026-12-17")], quiet=True),
                 daily_digest.month_end_command()):
        assert mainnet_guard.reason(line) is None, line
