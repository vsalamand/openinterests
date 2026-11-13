"""ONE PUSH FOR A VALIDATION (Vincent, 2026-11-13: « regroupe réépinglage et nommage des références en un seul push, en
conservant les contrôles et la CI sur la tête finale »): `scripts/name_validation.py` names Vincent's words in every
manifest whose pinned pages changed — their hashes and one entry —, after `OI_UX_GOLDENS=write`, in the same commit."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import name_validation as nv  # noqa: E402


def _fixtures(tmp_path):
    a = tmp_path / "fixtures" / "a" / "web"
    a.mkdir(parents=True)
    (a / "page.html").write_text("old")
    (a / "other.html").write_text("same")
    (a / "VALIDATED.json").write_text(json.dumps({"rule": "r", "states": {
        "page": hashlib.sha256(b"old").hexdigest(), "other": hashlib.sha256(b"same").hexdigest()},
        "validated": {"by": "Vincent"}}))
    b = tmp_path / "fixtures" / "b" / "web"
    b.mkdir(parents=True)
    (b / "x.html").write_text("x")
    (b / "VALIDATED.json").write_text(json.dumps({"states": {"x": hashlib.sha256(b"x").hexdigest()}}))
    return a, b


def test_only_the_manifests_whose_pages_changed_are_named_with_vincent_s_words(tmp_path, capsys):
    a, b = _fixtures(tmp_path)
    (a / "page.html").write_text("new")
    assert nv.main(["--fixtures", str(tmp_path / "fixtures"), "--entry", "e1", "--words", "« ok »", "--head", "abc",
                    "--from", "PR #1"]) == 0
    got = json.loads((a / "VALIDATED.json").read_text())
    assert got["states"]["page"] == hashlib.sha256(b"new").hexdigest()
    assert got["e1"] == {"at": got["e1"]["at"], "by": "Vincent", "words": "« ok »", "pages": ["page"], "from": "PR #1",
                         "head": "abc", "status": f"validated by Vincent, {got['e1']['at']}"}
    assert "e1" not in json.loads((b / "VALIDATED.json").read_text())
    assert "a/web" in capsys.readouterr().out


def test_nothing_changed_names_nothing_and_says_so(tmp_path, capsys):
    _fixtures(tmp_path)
    assert nv.main(["--fixtures", str(tmp_path / "fixtures"), "--entry", "e1", "--words", "« ok »", "--head", "abc",
                    "--from", "PR #1"]) == 1
    assert "no pinned page changed" in capsys.readouterr().out


def test_a_page_added_or_removed_is_never_named_silently(tmp_path, capsys):
    a, _ = _fixtures(tmp_path)
    (a / "new.html").write_text("n")
    assert nv.main(["--fixtures", str(tmp_path / "fixtures"), "--entry", "e1", "--words", "« ok »", "--head", "abc",
                    "--from", "PR #1"]) == 2
    assert "pages added or removed" in capsys.readouterr().out
