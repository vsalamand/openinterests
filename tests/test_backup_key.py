"""VINCENT'S BACKUP KEY (stabilisation, 2026-11-26): made on his computer, passphrase-protected, never overwritten; a
backup sealed to its public key decrypts byte for byte. PGPy only where it is installed (the gesture's throwaway
environment); the refusals need nothing."""
from __future__ import annotations

import importlib.util
import os
import stat
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("backup_key", ROOT / "scripts" / "backup_key.py")
K = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)


def test_an_existing_key_is_never_overwritten(tmp_path):
    pytest.importorskip("pgpy")
    (tmp_path / "mainnet-backup-private.asc").write_text("kept")
    with pytest.raises(SystemExit):
        K.new(tmp_path, "a long passphrase here")
    assert (tmp_path / "mainnet-backup-private.asc").read_text() == "kept"


def test_a_short_passphrase_is_refused(tmp_path):
    pytest.importorskip("pgpy")
    with pytest.raises(SystemExit):
        K.new(tmp_path / "k", "short")
    assert not (tmp_path / "k").exists()


def test_a_key_made_here_reads_back_what_is_sealed_to_it(tmp_path):
    pgpy = pytest.importorskip("pgpy")
    private, public = K.new(tmp_path / "k", "a long passphrase here")
    assert stat.S_IMODE(os.stat(private).st_mode) == 0o600 and "PRIVATE" not in public.read_text()
    pub, _ = pgpy.PGPKey.from_file(str(public))
    sealed = tmp_path / "state-2026-11-26.tar.gz.gpg"
    sealed.write_bytes(bytes(pub.encrypt(pgpy.PGPMessage.new(b"state bytes", file=True))))
    out = K.decrypt(sealed, tmp_path / "k", "a long passphrase here")
    assert out.name == "state-2026-11-26.tar.gz" and out.read_bytes() == b"state bytes"


@pytest.mark.parametrize("name", ["mainnet-backup-private.asc.gpg", "link"])
def test_a_decryption_never_writes_over_the_key_or_through_a_link(tmp_path, name):
    """Codex adversarial review of cd460f5f (guarantee G5): a backup named after the key, or an output that is a link,
    is refused — the private key that reads every backup is never written over."""
    pgpy = pytest.importorskip("pgpy")
    folder = tmp_path / "k"
    private, public = K.new(folder, "a long passphrase here")
    before = private.read_bytes()
    pub, _ = pgpy.PGPKey.from_file(str(public))
    blob = bytes(pub.encrypt(pgpy.PGPMessage.new(b"state bytes", file=True)))
    if name == "link":
        sealed = tmp_path / "state-2026-11-26.tar.gz.gpg"
        (tmp_path / "state-2026-11-26.tar.gz").symlink_to(private)
    else:
        sealed = folder / name
    sealed.write_bytes(blob)
    with pytest.raises(SystemExit):
        K.decrypt(sealed, folder, "a long passphrase here")
    assert private.read_bytes() == before
