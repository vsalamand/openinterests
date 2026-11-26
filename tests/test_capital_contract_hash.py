"""THE CAPITAL CONTRACT, PROTECTED BY ITS HASH (CLAUDE.md §1; docs/LIVRAISON.md, « Ce qui reste protégé par empreinte »:
« Toute modification du contrat de capital […] est une révision hashée décidée par Vincent »). The hash in force was
written in docs/LIVRAISON.md and checked by nothing (docs/machine/RULES-ENFORCED.md, 2026-11-26): a contract changed
without its hashed revision now turns the CI red. Both files are merge exclusions, so a revision waits for Vincent."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_capital_contract_is_the_revision_whose_hash_livraison_holds():
    said = re.search(r"\bsha256 ([0-9a-f]{64})\b", (ROOT / "docs" / "LIVRAISON.md").read_text(encoding="utf-8"))
    assert said, "docs/LIVRAISON.md no longer names the capital contract's hash"
    assert hashlib.sha256((ROOT / "docs" / "CONTRAT-CAPITAL.md").read_bytes()).hexdigest() == said.group(1)
