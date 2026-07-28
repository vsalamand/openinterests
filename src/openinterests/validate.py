from __future__ import annotations

from openinterests.read import Read, Level
from openinterests.pointers import (
    resolve_pointer, matches, num_key, prose_number_tokens, display_value,
)


def _all_atoms(read: Read) -> list:
    return list(_iter_atoms(read))


def _level_atoms(level: Level) -> list:
    extra = [a for a in (level.first_target, level.invalidation) if a is not None]
    return [level.trigger, level.distance_pct, level.spot_ref] + extra + list(level.atoms)


def _iter_atoms(read: Read):
    for a in read.verdict.atoms:
        yield a
    for b in read.bias_check:
        for a in b.atoms:
            yield a
    for b in read.story:
        for a in b.atoms:
            yield a
    for l in read.levels:
        for a in _level_atoms(l):
            yield a


def _iter_blocks(read: Read):
    yield "verdict", read.verdict.prose, read.verdict.atoms
    for i, b in enumerate(read.bias_check):
        yield f"bias_check[{i}]", b.prose, b.atoms
    for i, b in enumerate(read.story):
        yield f"story[{i}]", b.prose, b.atoms
    for i, l in enumerate(read.levels):
        yield f"level[{i}]", l.prose_chain, _level_atoms(l)


def validate_structure(read: Read, profile: str = "full") -> list:
    v = []
    if len(read.story) < 2:
        v.append(f"[structure] story has {len(read.story)} block(s), need >= 2")
    if profile == "full" and len(read.bias_check) < 2:
        v.append(f"[structure] bias_check has {len(read.bias_check)} block(s), need >= 2")
    dirs = [l.direction for l in read.levels]
    if "up" not in dirs:
        v.append("[structure] no 'up' level")
    if "down" not in dirs:
        v.append("[structure] no 'down' level")
    for i, l in enumerate(read.levels):
        if not l.prose_chain.strip():
            v.append(f"[structure] level[{i}] missing prose_chain")
        if not l.guardrail.strip():
            v.append(f"[structure] level[{i}] missing guardrail")
    if not read.meta.change_note.strip():
        v.append("[structure] meta.change_note is empty")
    return v


def validate_provenance(read: Read, state: dict) -> list:
    v = []
    for atom in _iter_atoms(read):
        try:
            sv = resolve_pointer(state, atom.pointer)
        except (KeyError, IndexError, ValueError):
            v.append(f"[provenance] pointer «{atom.pointer}» does not resolve in state")
            continue
        dv = display_value(atom.display)
        if not matches(atom.display, dv, sv):
            v.append(
                f"[provenance] display «{atom.display}» does not trace to state at «{atom.pointer}» "
                f"(state holds {sv})"
            )
        if not matches(atom.display, atom.value, dv):
            v.append(
                f"[provenance] atom value {atom.value} inconsistent with display «{atom.display}»"
            )
    return v


def validate_reconciliation(read: Read) -> list:
    v = []
    for label, prose, atoms in _iter_blocks(read):
        declared = {num_key(a.display) for a in atoms}
        for tok in prose_number_tokens(prose):
            if num_key(tok) not in declared:
                v.append(f"[reconcile] number «{tok}» in {label} prose is not a declared atom")
    # change_note summarizes existing facts: reconcile against the UNION of all
    # declared atoms in the read, not a single block's atom list.
    declared_all = {num_key(a.display) for a in _all_atoms(read)}
    for tok in prose_number_tokens(read.meta.change_note):
        if num_key(tok) not in declared_all:
            v.append(f"[reconcile] number «{tok}» in change_note prose is not a declared atom")
    return v


def validate_read(read: Read, state: dict, profile: str = "full") -> list:
    return (
        validate_structure(read, profile)
        + validate_provenance(read, state)
        + validate_reconciliation(read)
    )
