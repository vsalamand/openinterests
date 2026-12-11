"""THE KEY OF MAINNET'S BACKUPS (Vincent, 2026-11-26: made and used by Claude, no command for him, never in GitHub
Actions): never overwritten; a backup sealed to its public half decrypts byte for byte; a decryption never writes over
an existing file or through a link.

PGPy is a test dependency of the project (`pyproject.toml`, group `dev`), so every `uv run` of the suite —
`scripts/local_tests.py`, the full proof — has it. It is imported here, never skipped (audit of 2026-12-11: four of
these five tests skipped everywhere, the key's decryption ran nowhere): an environment without it fails, and says so."""
from __future__ import annotations

import importlib.util
import os
import stat
from pathlib import Path

import pgpy
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("backup_key", ROOT / "scripts" / "backup_key.py")
K = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)


def _sealed(pgpy, public: Path, where: Path, data=b"state bytes") -> Path:
    pub, _ = pgpy.PGPKey.from_file(str(public))
    where.write_bytes(bytes(pub.encrypt(pgpy.PGPMessage.new(data, file=True))))
    return where


def test_an_existing_key_is_never_overwritten(tmp_path):
    (tmp_path / K.PRIVATE).write_text("kept")
    with pytest.raises(SystemExit):
        K.new(tmp_path)
    assert (tmp_path / K.PRIVATE).read_text() == "kept"


def test_a_key_made_here_reads_back_what_is_sealed_to_it(tmp_path):
    private, public = K.new(tmp_path / "k")
    assert stat.S_IMODE(os.stat(private).st_mode) == 0o600 and "PRIVATE" not in public.read_text()
    out = K.decrypt(_sealed(pgpy, public, tmp_path / "state-2026-11-26.tar.gz.gpg"), private)
    assert out.name == "state-2026-11-26.tar.gz" and out.read_bytes() == b"state bytes"


@pytest.mark.parametrize("name", ["mainnet-backup-gpg-private.asc.gpg", "link"])
def test_a_decryption_never_writes_over_the_key_or_through_a_link(tmp_path, name):
    """Codex adversarial review of cd460f5f: a backup named after the key, or an output that is a link, is refused —
    the private key that reads every backup is never written over."""
    folder = tmp_path / "k"
    private, public = K.new(folder)
    before = private.read_bytes()
    if name == "link":
        sealed = tmp_path / "state-2026-11-26.tar.gz.gpg"
        (tmp_path / "state-2026-11-26.tar.gz").symlink_to(private)
    else:
        sealed = folder / name
    _sealed(pgpy, public, sealed)
    with pytest.raises(SystemExit):
        K.decrypt(sealed, private)
    assert private.read_bytes() == before


def test_the_key_is_never_kept_in_github():
    """Vincent, 2026-11-26: « Garde la clé privée hors de GitHub Actions » — no workflow names a decryption key."""
    for flow in (ROOT / ".github" / "workflows").glob("*.yml"):
        import re
        text = flow.read_text()
        assert not re.search(r"secrets\.\w*(DECRYPT|PRIVATE|GPG)", text) and "backup-gpg-private" not in text, flow.name
