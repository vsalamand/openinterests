"""NO FULL PROOF DISPATCHED BY HAND (`scripts/proof_dispatch_guard.py`; framing 89-livraison-continue, Vincent
2026-12-08: « Elles doivent etre appliquées automatiquement. Par un hook si nécessaire »): the Bash hook refuses a
dispatch of browser-nightly.yml typed by hand; `scripts/deliver.py` and the daily schedule run it."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import proof_dispatch_guard as G  # noqa: E402

SHA = "6df47774" + "0" * 32

REFUSED = [
    f"gh workflow run browser-nightly.yml --repo vsalamand/openinterests --ref main -f sha={SHA}",
    "gh workflow run browser-nightly.yml",
    "gh workflow run browser-nightly --ref main",
    f"cd /tmp && GH_TOKEN=x nice -n 19 /opt/homebrew/bin/gh workflow run browser-nightly.yml -f sha={SHA}",
    f"python3 scripts/actions_minutes.py budget && gh workflow run browser-nightly.yml -f sha={SHA}",
    "gh api repos/vsalamand/openinterests/actions/workflows/browser-nightly.yml/dispatches -f ref=main",
    "gh api -X POST repos/vsalamand/openinterests/actions/workflows/browser-nightly.yml/dispatches -f ref=main",
    #: THE FORMS THE REVIEWS OF 0951b4c4 FOUND OPEN: a continuation, a shell's `-c`, `eval`, a heredoc fed to a shell,
    #: a line shlex cannot read, a substitution
    "gh workflow run \\\n  browser-nightly.yml \\\n  -f sha=x",
    "gh \\\nworkflow run browser-nightly.yml",
    'bash -c "gh workflow run browser-nightly.yml -f sha=x"',
    "sh -c 'cd /tmp && gh workflow run browser-nightly.yml'",
    'eval "gh workflow run browser-nightly.yml"',
    "bash <<'EOF'\ngh workflow run browser-nightly.yml -f sha=x\nEOF",
    "gh workflow run browser-nightly.yml -f sha='x",
    'echo "$(gh workflow run browser-nightly.yml)"',
    #: THE GROUPED OPTIONS THE SECOND ADVERSE REVIEW OF a4446d29 FOUND OPEN
    'bash -lc "gh workflow run browser-nightly.yml -f sha=x"',
    "zsh -ic 'gh workflow run browser-nightly.yml'",
    'sh -xc "gh workflow run browser-nightly.yml"',
    'bash -e -lc "gh workflow run browser-nightly.yml"',
    #: AN OPTION WHERE THE COMMAND STRING WAS READ (the security review of the third pass)
    'bash -c -x "gh workflow run browser-nightly.yml"',
    'bash -lc -- "gh workflow run browser-nightly.yml"',
]

LET_GO = [
    "python3 scripts/deliver.py 1660 --proof /tmp/p.json",
    f"python3 scripts/deliver.py --sha {SHA}",
    "gh run list --workflow browser-nightly.yml --limit 5",
    "gh run watch 123 --exit-status",
    "gh workflow run tests.yml --ref main",
    'git commit -qm "deliver.py dispatches gh workflow run browser-nightly.yml alone"',
    "cat > /tmp/b.md <<'EOF'\ngh workflow run browser-nightly.yml -f sha=x\nEOF\ngh pr edit 1 --body-file /tmp/b.md",
    "grep -n 'gh workflow run browser-nightly' scripts/deliver.py",
    "gh api repos/vsalamand/openinterests/actions/workflows/browser-nightly.yml/runs",
]


def _hook(command):
    return G.hook(io.StringIO(json.dumps({"tool_input": {"command": command}})))


@pytest.mark.parametrize("command", REFUSED)
def test_a_full_proof_dispatched_by_hand_is_refused_with_the_path_that_runs_it(command, capsys):
    assert _hook(command) == 2
    said = capsys.readouterr().err
    assert "scripts/deliver.py" in said and "capital" in said and "every day at 03:00 UTC" in said


@pytest.mark.parametrize("command", LET_GO)
def test_deliver_reads_and_texts_that_cite_the_dispatch_go(command):
    assert _hook(command) == 0


def test_an_unreadable_event_goes():
    assert G.hook(io.StringIO("not json")) == 0
