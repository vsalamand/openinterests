"""Exercise the gate against mocked GitHub responses and a real Git origin."""
import copy
import fcntl
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import merge_guard as guard

HEAD, BASE, MERGED = "a" * 40, "b" * 40, "c" * 40
#: THE GIT TREE OF HEAD: what `scripts/local_tests.py` names its receipt after
TREE = "d" * 40
PR, APP = 7, 19
PATH = "docs/PILOTAGE.md"


def receipt(**changes):
    """A receipt as `scripts/local_tests.py` writes it, green on TREE against BASE."""
    got = {"version": 1, "tree": TREE, "base": BASE, "since": None, "files": ["tests/test_gate.py"], "whole": [],
           "journeys": False, "selector": {}, "env": {}, "mode": "complete: no receipt", "ran": 1,
           "started": "2026-12-06T10:00:00Z", "ended": "2026-12-06T10:01:00Z", "seconds": {"total": 60.0}}
    got.update(changes)
    return got


def proof():
    pair = {"head": HEAD, "base": BASE}
    return dict(pair, repository=guard.REPO, pr=PR, builder="builder-session",
                local=dict(pair, verdict="pass", commands=["pytest tests/test_gate.py"], receipt="log-1"),
                review=dict(pair, verdict="approve", reviewer="review-session", receipt="review-1"))


def proposal(path=PATH):
    return {"state": "open", "draft": False, "labels": [], "changed_files": 1, "commits": 1,
            "body": "**Result.** Describes the resulting change.\n\n**Risk.** Describes the affected scope."
                    "\n\n**Proof.** Targeted tests demonstrated the expected outcome.",
            "base": {"sha": BASE, "ref": "main", "repo": {"full_name": guard.REPO}},
            "head": {"sha": HEAD, "ref": "example"}, "test_path": path}


def fake_github(data=None):
    data = data or proposal()
    restrictions = {"type": "update", "ruleset_id": 1}
    baseline = [{"type": kind, "ruleset_id": 2} for kind in ("pull_request", "deletion", "non_fast_forward")]
    app = {"actor_id": APP, "actor_type": "Integration", "bypass_mode": "pull_request"}
    return {
        "rules/branches/main": [restrictions, *baseline],
        "rulesets/1": {"enforcement": "active", "rules": [restrictions], "bypass_actors": [app]},
        "rulesets/2": {"enforcement": "active", "rules": baseline, "bypass_actors": []},
        "rulesets?includes_parents=true&per_page=100": [[{"id": 3, "name": guard.TARGET_FENCE,
                                                        "enforcement": "active"}]],
        "rulesets/3": {"target": "branch", "enforcement": "active", "rules": [restrictions], "bypass_actors": [],
                       "conditions": {"ref_name": {"include": ["~ALL"], "exclude": ["refs/heads/main"]}}},
        "git/ref/heads/main": {"object": {"sha": BASE}},
        f"pulls/{PR}": data,
        f"pulls/{PR}/files?per_page=100": [[{"filename": data["test_path"], "status": "modified"}]],
        f"pulls/{PR}/commits?per_page=100": [[{"sha": HEAD, "commit": {"message": "A change"}}]],
        "pulls?state=open&base=main&per_page=100": [[]],
    }


@pytest.fixture
def attempt(monkeypatch, tmp_path):
    lock = tmp_path / "lock"
    evidence = tmp_path / "proof.json"
    evidence.write_text(json.dumps(proof()))
    monkeypatch.setattr(guard, "LOCK", lock)
    monkeypatch.setattr(guard, "changed_paths", lambda *_: [PATH])
    monkeypatch.setattr(guard, "present", lambda repo_dir, head, paths: set(paths))
    stamps = tmp_path / "local-green"
    stamps.mkdir()
    (stamps / TREE).write_text(json.dumps(receipt()))
    monkeypatch.setattr(guard, "STAMPS", stamps)
    monkeypatch.setattr(guard, "tree_of", lambda repo_dir, head: TREE if head == HEAD else MERGED)
    monkeypatch.setenv("OI_MERGE_APP_ID", str(APP))
    monkeypatch.setattr(guard, "run", lambda *_, **kw: json.dumps(
        {"default_branch": "main", "allow_merge_commit": True, "allow_auto_merge": False}))

    def invoke(answers=None, *, options=(), sha=BASE):
        answers = fake_github() if answers is None else copy.deepcopy(answers)
        calls = []

        def api(path, *args, **kwargs):
            calls.append((path, args))
            if path == f"pulls/{PR}/merge":
                assert kwargs["env"]["GH_TOKEN"] == "installation-token"
                answers["git/ref/heads/main"]["object"]["sha"] = MERGED
                answers[f"git/commits/{MERGED}"] = {"parents": [{"sha": BASE}, {"sha": HEAD}]}
                return {"merged": True, "sha": MERGED}
            value = answers[path]
            return value() if callable(value) else copy.deepcopy(value)

        monkeypatch.setattr(guard, "api", api)
        monkeypatch.setenv("OI_MERGE_APP_TOKEN", "installation-token")
        result = guard.main([str(PR), "--proof", str(evidence), *options],
                            root=ROOT, repo_dir=ROOT, guard_sha=sha)
        return result, [args for path, args in calls if path == f"pulls/{PR}/merge"]

    return SimpleNamespace(invoke=invoke, lock=lock, evidence=evidence, stamps=stamps)


def test_happy_path_pins_head_and_reads_actual_parents(attempt):
    assert attempt.invoke() == (0, [("--method", "PUT", "-f", f"sha={HEAD}", "-f", "merge_method=merge")])
    assert attempt.lock.read_text() == ""


def test_check_only_has_no_mutation(attempt):
    assert attempt.invoke(options=("--check-only",)) == (0, [])


def test_a_change_of_the_code_merges_on_result_risk_and_proof_alone(attempt, monkeypatch):
    """L4 of the lighter circuit (Vincent, 2026-12-15): a fix of a page's code, its description the three labels only,
    in words no rule polices (« not proven », no reading verb); one of them missing, refused."""
    path = "src/openinterests/app/web.py"
    monkeypatch.setattr(guard, "changed_paths", lambda *_: [path])
    (attempt.stamps / TREE).write_text(json.dumps(receipt(files=["tests/test_web.py"])))
    data = proposal(path)
    data["head"]["ref"] = "fix/key-levels"
    data["body"] = ("**Result.** Key levels for a visitor, not proven on Mainnet yet.\n\n**Risk.** A read route, "
                    "no capital.\n\n**Proof.** tests/test_web.py green on this head.")
    assert attempt.invoke(fake_github(data), options=("--check-only",)) == (0, [])
    data["body"] = data["body"].split("\n\n**Proof.**")[0]
    assert attempt.invoke(fake_github(data), options=("--check-only",)) == (1, [])


@pytest.mark.parametrize("option", ["--root", "--repo-dir", "--guard-sha"])
def test_public_options_cannot_override_the_bootstrap(attempt, option, capsys):
    with pytest.raises(SystemExit) as error:
        attempt.invoke(options=(option, BASE))
    assert error.value.code == 2
    assert f"unrecognized arguments: {option}" in capsys.readouterr().err
    assert not attempt.lock.exists()


@pytest.mark.parametrize("drift", ["head", "base", "main", "guard", "target", "draft", "stop", "checkpoint", "closed",
                                  "legacy", "human_bypass", "wrong_app", "always_bypass", "baseline_bypass",
                                  "target_fence", "target_bypass", "body", "paths"])
def test_refusals_precede_any_merge(attempt, drift):
    answers = fake_github()
    pull = answers[f"pulls/{PR}"]
    guard_sha = BASE
    if drift in {"head", "base"}:
        pull[drift]["sha"] = MERGED
    if drift == "main":
        answers["git/ref/heads/main"]["object"]["sha"] = MERGED
    if drift == "guard":
        guard_sha = MERGED
    if drift == "target":
        pull["base"]["ref"] = "elsewhere"
    if drift == "draft":
        pull["draft"] = True
    if drift in {"stop", "checkpoint"}:
        pull["labels"] = [{"name": drift}]
    if drift == "closed":
        pull["state"] = "closed"
    if drift == "legacy":
        answers["rules/branches/main"].append({"type": "required_status_checks", "ruleset_id": 2})
    actor = answers["rulesets/1"]["bypass_actors"][0]
    if drift == "human_bypass":
        actor["actor_type"] = "RepositoryRole"
    if drift == "wrong_app":
        actor["actor_id"] += 1
    if drift == "always_bypass":
        actor["bypass_mode"] = "always"
    if drift == "baseline_bypass":
        answers["rulesets/2"]["bypass_actors"].append(actor)
    if drift == "target_bypass":
        answers["rulesets/3"]["bypass_actors"].append(actor)
    if drift == "target_fence":
        answers["rulesets/3"]["conditions"]["ref_name"]["include"] = ["refs/heads/a-single-branch"]
    if drift == "body":
        pull["body"] = "A description without proof."
    if drift == "paths":
        pull["changed_files"] = 2
    assert attempt.invoke(answers, sha=guard_sha) == (1, [])


@pytest.mark.parametrize("drift", ["head", "base", "body", "stop"])
def test_refuses_a_later_change_without_updating_or_retrying(attempt, drift):
    answers = fake_github()
    first = answers[f"pulls/{PR}"]
    second = copy.deepcopy(first)
    if drift in {"head", "base"}:
        second[drift]["sha"] = MERGED
    elif drift == "body":
        second["body"] += " Edited."
    else:
        second["labels"] = [{"name": "stop"}]
    changes = iter([first, second])
    answers[f"pulls/{PR}"] = lambda: next(changes)
    assert attempt.invoke(answers) == (1, [])


@pytest.mark.parametrize("field,value", [("base", MERGED), ("verdict", "block"), ("reviewer", "builder-session"),
                                        ("receipt", "log-1")])
def test_review_must_approve_exact_pair_in_a_separate_session(attempt, field, value):
    data = proof()
    data["review"][field] = value
    attempt.evidence.write_text(json.dumps(data))
    assert attempt.invoke() == (1, [])


def test_after_two_passes_the_builder_s_triage_stands_for_the_approval(attempt):
    """Vincent, 2026-12-07: the review budget refuses a third pass; the last findings, each fixed with its test or said
    as a limit, are the receipt — never with fewer than two passes, an unnamed test or an empty triage."""
    fixed = {"finding": "a render test through `_open` not refused", "outcome": "fixed", "test": "tests/test_x.py::t"}
    for review, merged in (({"passes": 2, "triage": [fixed]}, True),
                           ({"passes": 1, "triage": [fixed]}, False),
                           ({"passes": 2, "triage": []}, False),
                           ({"passes": 2, "triage": [dict(fixed, test="")]}, False),
                           ({"passes": 2, "triage": [{"finding": "rare", "outcome": "limit", "line": "Limit: …"}]}, True)):
        data = proof()
        data["review"].update(review, verdict="triaged")
        attempt.evidence.write_text(json.dumps(data))
        assert (attempt.invoke()[0] == 0) is merged, review


FOLDER = "89-livraison-continue"


#: HIS WORDS AS THE FRAMING RECORDS THEM (the reviews' clone, read by the guard)
WORDS = "« ok pour tes recommandations »"
#: A REFERENCE HE VALIDATED: released by his words on a framing
FIXTURE = "tests/fixtures/ux/SURFACES.json"


@pytest.fixture
def reviews(tmp_path, monkeypatch):
    clone = tmp_path / "reviews-repo"
    (clone / FOLDER).mkdir(parents=True)
    (clone / FOLDER / "CADRAGE.md").write_text(f"# 89\n\nValidé par Vincent : {WORDS}\n", encoding="utf-8")
    (clone / "90-another-work").mkdir()
    (clone / "90-another-work" / "CADRAGE.md").write_text("# 90\n", encoding="utf-8")
    monkeypatch.setattr(guard, "REVIEWS", clone)
    return clone


def _fixture_pr(attempt, monkeypatch, cited=True):
    monkeypatch.setattr(guard, "changed_paths", lambda *_: [FIXTURE])
    data = proposal(FIXTURE)
    data["body"] += "\n\n**Journeys.** None visible: the registry's pin moves, no page changes."
    if cited:
        data["body"] += f"\n\n**Framing.** openinterests-reviews/{FOLDER}, validated by Vincent on 2026-12-08."
    return data


def test_a_validated_reference_merges_on_his_words_on_its_framing_without_a_head(attempt, monkeypatch, reviews, capsys):
    """Framing 89-livraison-continue (Vincent, 2026-12-08: « je ne veux pas avoir à ratifier chaque PR. Je veux juste
    qu'on valide le cadrage et les maquettes ensemble »): his words, recorded in the folder they validate and cited by
    the PR's **Framing.**, release a reference he validated; no head is named."""
    data = _fixture_pr(attempt, monkeypatch)
    assert attempt.invoke(fake_github(data), options=("--ratified", WORDS, "--framing", FOLDER))[0] == 0
    assert f"ratified by Vincent on the framing {FOLDER}" in capsys.readouterr().out


@pytest.mark.parametrize("options, cited", [
    ((), True),                                                                         # no words, no folder
    (("--ratified", WORDS), True),                                                      # words without a folder
    (("--framing", FOLDER), True),                                                      # a folder without words
    (("--ratified", WORDS, "--framing", FOLDER), False),                                # the PR does not cite it
    (("--ratified", WORDS, "--framing", "90-another-work"), True),                      # his words are not in that one
    (("--ratified", WORDS, "--framing", "91-absent"), True),                            # no such folder
    (("--ratified", "« ok »", "--framing", FOLDER), True),                              # words he did not write there
    (("--ratified", WORDS, "--framing", "../89-livraison-continue"), True),             # not a folder's name
    (("--ratified", "  ", "--framing", FOLDER), True),                                  # empty words
    (("--ratified", WORDS, "--framing", FOLDER, "--ratified-head", BASE), True),        # another head named
])
def test_a_validated_reference_without_his_recorded_words_or_its_framing_cited_stays_held(attempt, monkeypatch,
                                                                                           reviews, options, cited):
    data = _fixture_pr(attempt, monkeypatch, cited)
    assert attempt.invoke(fake_github(data), options=options) == (1, [])


@pytest.mark.parametrize("text, words, merged", [
    ("Lu dans le book ; ok pour la suite, GO le 8.", "ok", False),          # a bare « ok » found inside the text
    ("Lu dans le book ; ok pour la suite, GO le 8.", "« GO »", False),
    ("Validé par Vincent : « ok pour tes recommandations ».", "ok", False),  # a part of a quotation, not its whole
    ("Validé par Vincent : « ok ».", "ok", True),                            # his whole quotation
    ("Validé par Vincent : « ok ».", "« ok »", True),
    ("Validé par Vincent :«ok».", "ok", True),
    ("Validé par Vincent : « OK ».", "ok", False),                           # compared exactly
])
def test_his_words_count_only_as_a_whole_quotation_of_the_framing(attempt, monkeypatch, reviews, text, words,
                                                                    merged):
    """The second review of a4446d29: a bare « ok » or « go » passed for being a substring of « book » or « GO »."""
    (reviews / FOLDER / "CADRAGE.md").write_text(f"# 89\n\n{text}\n", encoding="utf-8")
    data = _fixture_pr(attempt, monkeypatch)
    got = attempt.invoke(fake_github(data), options=("--ratified", words, "--framing", FOLDER))
    assert (got[0] == 0) is merged, got


@pytest.mark.parametrize("path", ["scripts/merge_guard.py", "docs/CONTRAT-CAPITAL.md", "deploy/capital-paths.txt",
                                  ".claude/settings.json"])
def test_the_guardrails_and_the_capital_need_his_words_on_the_head_never_a_framing(attempt, monkeypatch, reviews,
                                                                                   path):
    """The reviews of 0951b4c4: a framing's words must never relax the gate that judges them nor the capital."""
    monkeypatch.setattr(guard, "changed_paths", lambda *_: [path])
    (attempt.stamps / TREE).write_text(json.dumps(receipt(syntax=[path])))
    data = proposal(path)
    data["body"] += ("\n\n**Review.** An independent reviewer examined the full patch."
                     f"\n\n**Framing.** openinterests-reviews/{FOLDER}, validated by Vincent on 2026-12-08.")
    assert attempt.invoke(fake_github(data), options=("--ratified", WORDS, "--framing", FOLDER)) == (1, [])
    assert attempt.invoke(fake_github(data), options=("--ratified", WORDS, "--ratified-head", BASE)) == (1, [])
    assert attempt.invoke(fake_github(data), options=("--ratified", WORDS, "--ratified-head", HEAD))[0] == 0


def test_his_words_on_an_earlier_head_of_the_pr_hold_until_delivered_never_one_of_main(attempt, monkeypatch, reviews):
    """Vincent, 2026-12-17: « j'ai dit OUI déjà mille fois […] pour que tu gères de bout en bout »: his words on an
    earlier head of the same PR hold once main is merged in or a review is answered; a commit of main never."""
    path = "scripts/merge_guard.py"
    monkeypatch.setattr(guard, "changed_paths", lambda *_: [path])
    (attempt.stamps / TREE).write_text(json.dumps(receipt(syntax=[path])))
    earlier, of_main = "d" * 40, "e" * 40
    chain = {(earlier, HEAD), (of_main, HEAD), (of_main, BASE)}
    monkeypatch.setattr(guard.subprocess, "run", _ancestry(guard.subprocess.run, chain))
    data = proposal(path)
    assert attempt.invoke(fake_github(data), options=("--ratified", WORDS, "--ratified-head", earlier))[0] == 0
    assert attempt.invoke(fake_github(data), options=("--ratified", WORDS, "--ratified-head", of_main)) == (1, [])
    assert attempt.invoke(fake_github(data), options=("--ratified", WORDS, "--ratified-head", "f" * 40)) == (1, [])


def _ancestry(run, chain):
    """`git merge-base --is-ancestor a b` answered from `chain`; every other command as before."""
    def fake(cmd, *a, **kw):
        if list(cmd[:2]) == ["git", "-C"] and cmd[3:5] == ["merge-base", "--is-ancestor"]:
            return type("Done", (), {"returncode": 0 if (cmd[5], cmd[6]) in chain else 1})()
        return run(cmd, *a, **kw)
    return fake


# -- no merge without a green receipt of the head's exact tree on the reviewed base (adversarial review of the plan of
# 2026-12-06, M2: the merge is the one barrier every harness meets; the local proof was text) -------------------------

@pytest.mark.parametrize("case", ["absent", "old empty stamp", "unreadable", "another tree", "another base",
                                  "another format"])
def test_no_merge_without_a_green_receipt_of_the_head_tree_on_the_reviewed_base(attempt, case, capsys):
    stamp = attempt.stamps / TREE
    if case == "absent":
        stamp.unlink()
    elif case == "old empty stamp":
        stamp.write_text("")
    elif case == "unreadable":
        stamp.write_text("{not json")
    elif case == "another tree":
        stamp.write_text(json.dumps(receipt(tree=MERGED)))
    elif case == "another base":
        stamp.write_text(json.dumps(receipt(base=MERGED)))
    else:
        stamp.write_text(json.dumps(receipt(version=2)))
    assert attempt.invoke() == (1, [])
    out = capsys.readouterr().out
    assert "Merge stopped" in out and "local_tests.py" in out
    if case == "another base":
        assert BASE[:12] in out and MERGED[:12] in out
    assert attempt.invoke(options=("--check-only",)) == (1, [])


#: A FILE OF THE MAINNET LIST, never a literal here: this file would aim at it (`local_tests.aimed_at` reads strings);
#: not the delivery chain, a guardrail since the security review of the circuit (2026-12-15) that his words hold
DELIVER = guard.local_tests.RISKY[-2]


@pytest.mark.parametrize("path,present,said,goes", [
    ("src/openinterests/app.py", True, {}, "proves 0 test"),
    ("scripts/x.py", True, {}, "syntax of scripts/x.py"),
    ("scripts/x.py", True, {"syntax": ["scripts/x.py"]}, None),
    (DELIVER, True, {}, f"no test aimed at {DELIVER}"),
    (DELIVER, True, {"targets": {DELIVER: []}}, f"no test aimed at {DELIVER}"),
    (DELIVER, True, {"targets": {DELIVER: ["tests/test_other.py"]}}, f"no test aimed at {DELIVER}"),
    (DELIVER, True, {"targets": {DELIVER: ["tests/test_deliver.py"]}, "files": ["tests/test_deliver.py"]}, None),
    (DELIVER, False, {}, None), ("scripts/x.py", False, {}, None), ("src/openinterests/app.py", False, {}, None),
    (PATH, True, {}, None), ("tmp/fast.log", True, {}, None), ("deploy/.trigger", True, {}, None),
    ("tools/share.png", True, {}, None)])
def test_the_receipt_proves_what_each_change_requires_by_its_class(attempt, monkeypatch, capsys, path, present, said,
                                                                   goes):
    """Vincent, 2026-12-06 (the third way of the adversarial review of M2): one classification
    (`local_tests.classify`) on both sides, deletions included — a file of the Mainnet list requires a test aimed at it
    in the receipt, `src/` a test (as on main), the rest of the code its syntax checked, the rest nothing."""
    (attempt.stamps / TREE).write_text(json.dumps(receipt(**{"files": [], "ran": 0, **said})))
    monkeypatch.setattr(guard, "changed_paths", lambda *_: [path])
    monkeypatch.setattr(guard, "present", lambda repo_dir, head, paths: set(paths) if present else set())
    data = proposal(path)
    data["body"] += "\n\n**Review.** An independent reviewer examined the full patch."
    code, _ = attempt.invoke(fake_github(data), options=("--check-only",))
    out = capsys.readouterr().out
    assert (code == 0) is (goes is None), out
    assert goes is None or goes in out


def test_present_reads_the_head_s_own_tree(tmp_path, capfd):
    """What exists at the head, read from git without graft nor replacement: a deleted path is absent — and git's hint
    on grafts (`GIT_GRAFT_FILE` set) never clutters the guard's output."""
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text("a\n")
    (tmp_path / "b.txt").write_text("b\n")
    commit(tmp_path, "both")
    (tmp_path / "b.txt").unlink()
    head = commit(tmp_path, "b deleted")
    capfd.readouterr()
    assert guard.present(tmp_path, head, ["a.txt", "b.txt"]) == {"a.txt"}
    assert "hint" not in capfd.readouterr().err


def test_a_graft_never_makes_the_head_contain_its_base(tmp_path):
    """R-A at the guard: `.git/info/grafts` giving the head the base for parent made `merge-base --is-ancestor` true."""
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text("a\n")
    first = commit(tmp_path, "first")
    (tmp_path / "a.txt").write_text("base\n")
    base = commit(tmp_path, "base")
    git(tmp_path, "checkout", "-q", "-b", "side", first)
    (tmp_path / "b.txt").write_text("b\n")
    head = commit(tmp_path, "head, not on base")
    git(tmp_path, "remote", "add", "origin", ".")
    (tmp_path / ".git" / "info").mkdir(exist_ok=True)
    (tmp_path / ".git" / "info" / "grafts").write_text(f"{head} {base}\n")
    with pytest.raises(guard.Refused, match="does not contain its reviewed base"):
        guard.changed_paths(tmp_path, head, base)


def test_the_receipt_is_read_for_the_head_tree_never_another_commit_s(attempt):
    """The receipt is named after `tree(head)`: one written for the tree of another commit proves nothing here."""
    (attempt.stamps / TREE).rename(attempt.stamps / MERGED)
    assert attempt.invoke() == (1, [])


def test_the_tree_of_the_head_is_read_from_git(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text("a\n")
    head = commit(tmp_path, "one")
    assert guard.tree_of(tmp_path, head) == git(tmp_path, "rev-parse", f"{head}^{{tree}}")


def test_a_replaced_commit_never_lends_its_tree_to_the_head(tmp_path):
    """Adversarial review of #1640, F1: `git replace <head> <tested>` lives in the clone's common directory, so a
    builder's worktree would make the guard read the tree of a commit that was tested instead of the head's. The guard
    reads the head's own objects, never a replacement."""
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text("a\n")
    base = commit(tmp_path, "base")
    (tmp_path / "a.txt").write_text("harmless\n")
    tested_ = commit(tmp_path, "tested")
    git(tmp_path, "reset", "-q", "--hard", base)
    (tmp_path / "a.txt").write_text("real\n")
    (tmp_path / "b.txt").write_text("b\n")
    head = commit(tmp_path, "head")
    real = git(tmp_path, "rev-parse", f"{head}^{{tree}}")
    git(tmp_path, "replace", head, tested_)
    assert git(tmp_path, "rev-parse", f"{head}^{{tree}}") != real          # what a plain read would believe
    assert guard.tree_of(tmp_path, head) == real
    git(tmp_path, "remote", "add", "origin", ".")
    assert set(guard.changed_paths(tmp_path, head, base)) == {"a.txt", "b.txt"}       # the head's own diff


def test_the_merge_reads_the_receipt_with_main_s_own_reader():
    """One reader of the receipt: `local_tests.receipt_of`, as main has it — the wrapper extracts it beside the guard."""
    import local_tests
    assert guard.local_tests is local_tests and guard.STAMPS == local_tests.STAMPS
    assert "scripts/local_tests.py" in (ROOT / "scripts" / "merge_when_green.sh").read_text()


def test_conflicting_pr_is_held_with_an_explicit_emergency_override(attempt):
    answers = fake_github()
    answers["pulls?state=open&base=main&per_page=100"] = [[{"number": 8, "draft": False, "labels": []}]]
    answers["pulls/8/files?per_page=100"] = [[{"filename": PATH, "status": "modified"}]]
    assert attempt.invoke(answers) == (1, [])
    assert attempt.invoke(answers, options=("--alone", "Urgent repair"))[0] == 0


def test_lock_serializes_worktrees_and_persistent_record_stops_a_retry(attempt):
    with attempt.lock.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert attempt.invoke() == (1, [])
    attempt.lock.write_text("pending")
    assert attempt.invoke() == (1, [])


def test_uncertain_transport_preserves_inflight_record(tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(guard, "api", broken)
    pending = tmp_path / "lock"
    with pending.open("a+") as lock, pytest.raises(subprocess.CalledProcessError):
        guard.checked_merge(PR, HEAD, BASE, "token", lock)
    assert json.loads(pending.read_text()) == {"pr": PR, "head": HEAD, "base": BASE}


def test_unexpected_merge_parents_preserve_inflight_record(tmp_path, monkeypatch):
    results = {f"pulls/{PR}/merge": {"merged": True, "sha": MERGED},
               f"git/commits/{MERGED}": {"parents": [{"sha": MERGED}, {"sha": HEAD}]}}
    monkeypatch.setattr(guard, "api", lambda path, *args, **kwargs: results[path])
    pending = tmp_path / "lock"
    with pending.open("a+") as lock, pytest.raises(guard.Refused, match="differs from the reviewed pair"):
        guard.checked_merge(PR, HEAD, BASE, "token", lock)
    assert json.loads(pending.read_text()) == {"pr": PR, "head": HEAD, "base": BASE}


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def commit(repo, message):
    git(repo, "add", ".")
    git(repo, "-c", "user.name=Test", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
        "commit", "-qm", message)
    return git(repo, "rev-parse", "HEAD")


def test_git_diff_includes_both_rename_paths_and_refuses_a_stale_head(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "remote", "add", "origin", ".")
    old = "contrat-validé.txt"
    new = "renamed.txt"
    (tmp_path / old).write_text("The protected contents.\n")
    base = commit(tmp_path, "base")
    (tmp_path / old).rename(tmp_path / new)
    head = commit(tmp_path, "rename")
    assert set(guard.changed_paths(tmp_path, head, base)) == {old, new}
    with pytest.raises(guard.Refused, match="does not contain its reviewed base"):
        guard.changed_paths(tmp_path, base, head)


def test_wrapper_runs_remote_main_snapshot_and_refuses_unavailable_remote(tmp_path):
    remote = tmp_path / "remote.git"
    repo = tmp_path / "repo"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    git(tmp_path, "clone", "-q", str(remote), str(repo))
    scripts = repo / "scripts"
    scripts.mkdir()
    wrapper = scripts / "merge_when_green.sh"
    wrapper.write_bytes((ROOT / "scripts" / wrapper.name).read_bytes())
    (scripts / "merge_guard.py").write_text(
        'import json, os, sys\n'
        'beside = os.path.join(os.path.dirname(os.path.abspath(__file__)), "local_tests.py")\n'
        'print(json.dumps(sys.argv[1:] + [open(beside).read()]))\n')
    (scripts / "local_tests.py").write_text("MAIN_S_READER = 1\n")
    for name in _extracted(wrapper.read_text()):
        (repo / name).touch()
    base = commit(repo, "base")
    git(repo, "push", "-q", "origin", "main")
    (scripts / "merge_guard.py").write_text('print("candidate guard")\n')
    (scripts / "local_tests.py").write_text("CANDIDATE_READER = 1\n")
    supplied = ["7", "--root", "elsewhere", "--guard-sha", HEAD]
    output = subprocess.check_output(["bash", str(wrapper), *supplied], text=True)
    #: THE RECEIPT'S READER IS MAIN'S, extracted beside main's guard — never the candidate's
    assert json.loads(output) == [str(repo), base, *supplied, "MAIN_S_READER = 1\n"]
    git(repo, "remote", "set-url", "origin", str(tmp_path / "missing"))
    assert subprocess.run(["bash", str(wrapper)], capture_output=True).returncode != 0
    assert git(repo, "for-each-ref", "refs/oi-merge") == ""


def _extracted(wrapper_text):
    """The files the wrapper extracts from main beside main's guard (its `files=(…)` line)."""
    lists = re.findall(r"^files=\(([^)]*)\)$", wrapper_text, re.M)
    assert len(lists) == 1, "the wrapper names the guard's companions on one `files=(…)` line"
    return lists[0].split()


def test_the_wrapper_extracts_every_module_main_s_guard_imports():
    """The merge of #1642 (2026-12-07): a guard that imports a module the wrapper does not extract dies on
    ModuleNotFoundError. Every module of `scripts/` that `merge_guard.py` reaches by an import, at any depth and
    inside a function too, is extracted beside it."""
    import ast
    scripts = ROOT / "scripts"
    seen, todo = set(), ["merge_guard"]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        for node in ast.walk(ast.parse((scripts / f"{name}.py").read_text())):
            if isinstance(node, ast.Import):
                found = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                found = [node.module.split(".")[0]]
            else:
                found = []
            todo += [module for module in found if (scripts / f"{module}.py").is_file()]
    needed = {f"scripts/{name}.py" for name in seen - {"merge_guard"}}
    assert needed <= set(_extracted((scripts / "merge_when_green.sh").read_text()))


def _behind_clone(tmp_path, monkeypatch, same_wrapper=False):
    """A trusted clone left behind main: its wrapper is an older one (it extracts only `pr_says.py`), and main's
    guard imports one more module — the merge of #1642 (2026-12-07), where the guard died on ModuleNotFoundError.
    `same_wrapper`: the clone is behind with main's wrapper already. Main also starts tracking `local.cfg` and a
    file `v5`, paths the trusted clone may hold ignored (`.env`, `data/`, `docs/v5/`, Opus review of #1644, C1).
    Returns `(repo, wrapper, behind, main)`; git's own variables removed, as the wrapper reads git."""
    for name in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_GRAFT_FILE", "/dev/null")
    monkeypatch.setenv("GIT_NO_REPLACE_OBJECTS", "1")
    monkeypatch.setenv("TMPDIR", str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    git(tmp_path, "clone", "-q", str(remote), str(repo))
    scripts = repo / "scripts"
    scripts.mkdir()
    wrapper = scripts / "merge_when_green.sh"
    current = (ROOT / "scripts" / wrapper.name).read_text()
    older = current.replace(f"files=({' '.join(_extracted(current))})", "files=(scripts/pr_says.py)")
    assert older != current
    wrapper.write_text(current if same_wrapper else older)     # the wrapper as the clone last had it
    (scripts / "merge_guard.py").write_text('print("older guard")\n')
    (scripts / "pr_says.py").touch()
    behind = commit(repo, "older")
    wrapper.write_text(current)
    (scripts / "merge_guard.py").write_text('import local_tests\nprint("main guard", local_tests.READER)\n')
    (scripts / "local_tests.py").write_text("READER = 1\n")    # main's guard has one more companion
    for name in _extracted(current):
        (repo / name).touch()                                  # the rest of main's companions, contents kept
    (repo / "local.cfg").write_text("main's local.cfg\n")
    (repo / "v5").write_text("main's v5\n")
    main = commit(repo, "main")
    git(repo, "push", "-q", "origin", "main")
    git(repo, "reset", "-q", "--hard", behind)                 # the trusted clone, not fast-forwarded
    return repo, wrapper, behind, main


def _state(repo):
    """What the wrapper may not touch when it refuses: the commit, the branch, every file of the working tree with
    its contents (ignored ones included), its private refs."""
    files = {str(p.relative_to(repo)): p.read_bytes() for p in sorted(repo.rglob("*"))
             if p.is_file() and ".git" not in p.relative_to(repo).parts[:1]}
    return (git(repo, "rev-parse", "HEAD"), git(repo, "symbolic-ref", "-q", "--short", "HEAD"),
            git(repo, "status", "--porcelain", "--ignored"), files, git(repo, "for-each-ref", "refs/oi-merge"))


def test_a_clean_clone_behind_main_moves_itself_to_main_and_runs_main_s_guard(tmp_path, monkeypatch):
    """Vincent, 2026-12-07: « Tu me feras toi-même automatiquement. » The clone on main, clean, behind: the wrapper
    fast-forwards it to the main it fetched, relaunches itself once as main's wrapper, and main's guard runs."""
    repo, wrapper, _, main = _behind_clone(tmp_path, monkeypatch)
    got = subprocess.run(["bash", str(wrapper), "7"], capture_output=True, text=True, timeout=60)
    assert (got.returncode, got.stdout) == (0, "main guard 1\n"), got.stderr
    assert "Traceback" not in got.stderr and got.stderr.count("fast-forwarded") == 1
    assert git(repo, "rev-parse", "HEAD") == main and git(repo, "symbolic-ref", "--short", "HEAD") == "main"
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "for-each-ref", "refs/oi-merge") == "" and not any((tmp_path / "tmp").iterdir())


def test_a_clean_clone_behind_main_with_main_s_wrapper_moves_to_main_too(tmp_path, monkeypatch):
    """Opus review of #1644, R1: Vincent wants the clone brought to main whenever it is behind, not only when its
    wrapper differs (the hooks read the scripts of the visible clone)."""
    repo, wrapper, _, main = _behind_clone(tmp_path, monkeypatch, same_wrapper=True)
    got = subprocess.run(["bash", str(wrapper), "7"], capture_output=True, text=True, timeout=60)
    assert (got.returncode, got.stdout) == (0, "main guard 1\n"), got.stderr
    assert got.stderr.count("fast-forwarded") == 1
    assert git(repo, "rev-parse", "HEAD") == main and git(repo, "status", "--porcelain") == ""
    assert git(repo, "for-each-ref", "refs/oi-merge") == "" and not any((tmp_path / "tmp").iterdir())


@pytest.mark.parametrize("case", ["changed", "branch", "diverged", "ignored"])
def test_a_clone_with_main_s_wrapper_that_cannot_fast_forward_runs_main_s_guard_untouched(tmp_path, monkeypatch,
                                                                                         case):
    """Its wrapper already main's, a clone the wrapper may not move safely stays where it is, says why, and main's
    guard runs: nothing local is risked, nothing is refused that ran before."""
    repo, wrapper, _, _ = _behind_clone(tmp_path, monkeypatch, same_wrapper=True)
    _unsafe(repo, case)
    before = _state(repo)
    got = subprocess.run(["bash", str(wrapper), "7"], capture_output=True, text=True, timeout=60)
    assert (got.returncode, got.stdout) == (0, "main guard 1\n"), got.stderr
    assert "not fast-forwarded" in got.stderr and "fast-forwarded from" not in got.stderr
    assert _state(repo) == before and not any((tmp_path / "tmp").iterdir())


def _unsafe(repo, case):
    """Make the behind clone one the wrapper may not fast-forward: `case` names why."""
    if case == "changed":
        (repo / "scripts" / "pr_says.py").write_text("# a local edit\n")
    elif case == "branch":
        git(repo, "checkout", "-q", "-b", "side")
    elif case == "diverged":
        (repo / "local.txt").write_text("a local commit\n")
        commit(repo, "local")
    elif case == "ignored":                                    # C1: git merge overwrites ignored files by default
        (repo / ".git" / "info" / "exclude").write_text("local.cfg\n")
        (repo / "local.cfg").write_text("PRECIOUS-LOCAL\n")
    else:                                                      # an ignored folder main turns into a tracked file
        (repo / ".git" / "info" / "exclude").write_text("v5/\n")
        (repo / "v5").mkdir()
        (repo / "v5" / "work.txt").write_text("PRECIOUS-LOCAL\n")


@pytest.mark.parametrize(("case", "reason"), [
    ("changed", "local changes"),
    ("branch", "on side, not main"),
    ("diverged", "commits main lacks"),
    ("ignored", "git could not fast-forward it"),
    ("ignored-folder", "git could not fast-forward it"),
])
def test_a_clone_that_cannot_fast_forward_safely_refuses_untouched(tmp_path, monkeypatch, case, reason):
    """Only a fast-forward of a clean main is the wrapper's to do: local changes, another branch, a divergence, or a
    local file git would overwrite, even ignored, refuse with the exact reason, nothing moved, never a Python
    error."""
    repo, wrapper, behind, main = _behind_clone(tmp_path, monkeypatch)
    _unsafe(repo, case)
    before = _state(repo)
    got = subprocess.run(["bash", str(wrapper), "7"], capture_output=True, text=True, timeout=60)
    assert got.returncode != 0 and got.stdout == ""
    assert "Error" not in got.stderr and "Traceback" not in got.stderr
    assert reason in got.stderr and "not main's" in got.stderr, got.stderr
    assert _state(repo) == before and not any((tmp_path / "tmp").iterdir())


def test_the_wrapper_relaunches_itself_once_never_in_a_loop(tmp_path, monkeypatch):
    """After its one relaunch, a wrapper still not main's (main moved again meanwhile) refuses: no second update,
    no loop."""
    repo, wrapper, behind, _ = _behind_clone(tmp_path, monkeypatch)
    monkeypatch.setenv("OI_MERGE_RELAUNCHED", "1")
    got = subprocess.run(["bash", str(wrapper), "7"], capture_output=True, text=True, timeout=60)
    assert got.returncode != 0 and got.stdout == ""
    assert "still not main's after its fast-forward" in got.stderr, got.stderr
    assert git(repo, "rev-parse", "HEAD") == behind


@pytest.mark.parametrize("swap", ["replace", "graft"])
def test_the_wrapper_never_runs_a_guard_a_replace_or_a_graft_substitutes_for_main_s(tmp_path, swap):
    """R-A (adversarial review of #1640 on 96b45ce7), « partout où git est lu »: a `git replace` or a graft in the
    trusted clone would hand the wrapper another commit's guard for main's."""
    remote = tmp_path / "remote.git"
    repo = tmp_path / "repo"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    git(tmp_path, "clone", "-q", str(remote), str(repo))
    scripts = repo / "scripts"
    scripts.mkdir()
    wrapper = scripts / "merge_when_green.sh"
    wrapper.write_bytes((ROOT / "scripts" / wrapper.name).read_bytes())
    (scripts / "merge_guard.py").write_text('print("main guard")\n')
    for name in _extracted(wrapper.read_text()):
        (repo / name).touch()
    first = commit(repo, "first")
    (scripts / "README").write_text("main\n")
    base = commit(repo, "base")
    git(repo, "push", "-q", "origin", "main")
    git(repo, "checkout", "-q", "-b", "side", first)
    (scripts / "merge_guard.py").write_text('print("candidate guard")\n')
    other = commit(repo, "candidate")
    if swap == "replace":
        git(repo, "replace", base, other)
    else:
        (repo / ".git" / "info").mkdir(exist_ok=True)
        (repo / ".git" / "info" / "grafts").write_text(f"{base} {other}\n")
        (scripts / "merge_guard.py").write_text('print("main guard")\n')
    got = subprocess.run(["bash", str(wrapper), "7"], capture_output=True, text=True, check=True)
    assert got.stdout == "main guard\n"
    assert "hint" not in got.stderr                     # git's hint on grafts never clutters a merge


@pytest.mark.parametrize(("args", "message"), [
    ((), "expected a PR number and a head SHA"),
    (("8", HEAD), "expected PR #7, got #8"),
    (("7", BASE), "head differs from the approved SHA"),
])
def test_transition_transport_refuses_before_github_or_receipt(tmp_path, args, message):
    instructions = (ROOT / "docs" / "ci-pilote.md").read_text()
    transport = instructions.split("## Transport REST de transition", 1)[1].split("```bash\n", 1)[1]
    script = tmp_path / "transport.sh"
    script.write_text(transport.split("```", 1)[0])
    log, receipt = tmp_path / "github-calls", tmp_path / "receipt"
    gh = tmp_path / "gh"
    gh.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$CALLS"\nexit 91\n')
    gh.chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", CALLS=str(log),
               OI_TRANSITION_PR="7", OI_TRANSITION_HEAD=HEAD, OI_TRANSITION_BASE=BASE,
               OI_TRANSITION_REPO=guard.REPO, OI_TRANSITION_REF="main", OI_TRANSITION_RECEIPT=str(receipt))
    result = subprocess.run(["bash", str(script), *args], env=env, capture_output=True, text=True, timeout=10)
    assert result.returncode == 2 and message in result.stderr
    assert not log.exists()
    assert not receipt.exists()
