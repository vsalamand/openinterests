"""THE PERSON BEHIND HIS ACCOUNTS (coach spine AD-57; technical design 2.2.0, AD-78): `deploy/person.json`,
`{"person": name, "accounts": [addresses]}`, names the accounts whose trades teach one catalogue; the night writes the
person's versions under `<root>/<network>/coach/<person>/catalogue/`, the review reads them. An account the file does
not name is a person of its own, by its address. No file, or one unreadable: every account its own person — never
another's catalogue."""
from __future__ import annotations

import json
import re
from pathlib import Path

FILE = Path(__file__).resolve().parents[3] / "deploy" / "person.json"
COACH = "coach"


def read(path=None) -> dict:
    """`{"person": str, "accounts": [lower-cased addresses]}`, or {} when absent or unreadable."""
    try:
        doc = json.loads(Path(path or FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(doc, dict):
        return {}
    name, accounts = doc.get("person"), doc.get("accounts")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9-]{1,32}", name) or not isinstance(accounts, list):
        return {}
    return {"person": name, "accounts": [str(a).lower() for a in accounts if isinstance(a, str)]}


def of(address: str, path=None) -> str:
    """The person an account belongs to: the file's name when it names the account, else the account's address."""
    doc = read(path)
    address = str(address).lower()
    return doc["person"] if doc and address in doc["accounts"] else address


def accounts(person: str, path=None) -> list:
    """The accounts of a person: the file's when it is the file's person, else the one account its name is."""
    doc = read(path)
    return list(doc["accounts"]) if doc and doc["person"] == person else [person]


def folder(root, net: str, address: str, path=None) -> Path:
    """`<root>/<network>/coach/<person>/`: where the night writes the person's catalogue and week."""
    return Path(root) / net / COACH / of(address, path)
