"""A SCENE'S PERSONAL FILES, WHERE THE CODE READS THEM (plan A2, lot L2): under the account's folder, never at the bare
root — the scene's account (`tests/conftest.py`) unless a request, a render or a process names another."""
from __future__ import annotations

from openinterests.research.momentum_breakout import account_files


def mine(root, net=None):
    """The account's folder, made: a scene writes its files there by hand."""
    folder = account_files.mine(root, net)
    folder.mkdir(parents=True, exist_ok=True)
    return folder
