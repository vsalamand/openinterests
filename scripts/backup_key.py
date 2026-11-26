#!/usr/bin/env python3
"""VINCENT'S KEY FOR MAINNET'S BACKUPS, ON HIS OWN COMPUTER (stabilisation, 2026-11-26). Mainnet's state leaves its
machine sealed with gpg to a public key (`state_backup.py sealed`); the private half stays here, protected by a
passphrase only he types. Nothing to install: PGPy runs in a throwaway environment.

    uv run --python 3.12 --with pgpy python scripts/backup_key.py new [--dir DIR]
    uv run --python 3.12 --with pgpy python scripts/backup_key.py decrypt state-<date>.tar.gz.gpg [--dir DIR]

`new` writes DIR/mainnet-backup-private.asc (0600, the passphrase asked twice, never echoed) and
DIR/mainnet-backup-public.asc (what goes to /etc/openinterests-mainnet/backup-recipient.asc); it refuses to overwrite a
key. `decrypt` writes state-<date>.tar.gz beside the sealed file, then `state_backup.py restore` rebuilds the tree.
Rehearsed on 2026-11-26: a key made here, 200 000 bytes sealed by gpg 2.4.4 with the backup's options, decrypted here
byte for byte. Keep a copy of the private key and its passphrase in your password manager: without them no backup of
Mainnet can be read."""
from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

DEFAULT = Path.home() / "Documents" / "openinterests-backup-key"


def _dir(argv: list) -> Path:
    return Path(argv[argv.index("--dir") + 1]) if "--dir" in argv else DEFAULT


def new(folder: Path, passphrase: str) -> tuple:
    import pgpy
    from pgpy.constants import (CompressionAlgorithm, HashAlgorithm, KeyFlags, PubKeyAlgorithm,
                                SymmetricKeyAlgorithm)
    private, public = folder / "mainnet-backup-private.asc", folder / "mainnet-backup-public.asc"
    if private.exists() or public.exists():
        raise SystemExit(f"refused: a key already exists in {folder} — never overwritten")
    if len(passphrase) < 12:
        raise SystemExit("refused: a passphrase of 12 characters at least")
    key = pgpy.PGPKey.new(PubKeyAlgorithm.RSAEncryptOrSign, 4096)
    key.add_uid(pgpy.PGPUID.new("OpenInterests Mainnet backup"),
                usage={KeyFlags.Sign, KeyFlags.EncryptCommunications, KeyFlags.EncryptStorage},
                hashes=[HashAlgorithm.SHA256], ciphers=[SymmetricKeyAlgorithm.AES256],
                compression=[CompressionAlgorithm.Uncompressed])
    key.protect(passphrase, SymmetricKeyAlgorithm.AES256, HashAlgorithm.SHA256)
    folder.mkdir(parents=True, exist_ok=True)
    os.chmod(folder, 0o700)
    fd = os.open(private, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(str(key))
    public.write_text(str(key.pubkey))
    return private, public


def decrypt(sealed: Path, folder: Path, passphrase: str) -> Path:
    import pgpy
    key, _ = pgpy.PGPKey.from_file(str(folder / "mainnet-backup-private.asc"))
    msg = pgpy.PGPMessage.from_blob(sealed.read_bytes())
    with key.unlock(passphrase):
        data = key.decrypt(msg).message
    out = sealed.with_suffix("") if sealed.suffix == ".gpg" else sealed.with_name(sealed.name + ".tar.gz")
    #: NEVER OVER AN EXISTING FILE OR A LINK (Codex adversarial review of cd460f5f, guarantee G5): a backup named
    #: `mainnet-backup-private.asc.gpg` would otherwise write over the very key that reads every backup
    try:
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except FileExistsError:
        raise SystemExit(f"refused: {out} exists — never written over") from None
    #: a binary literal comes back as bytes (gpg's, rehearsed); PGPy hands a text-flagged literal back as str
    with os.fdopen(fd, "wb") as f:
        f.write(data.encode() if isinstance(data, str) else bytes(data))
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["new"]:
        first = getpass.getpass("Passphrase (12 characters at least, kept in your password manager): ")
        if first != getpass.getpass("Same passphrase again: "):
            print("refused: the two passphrases differ", file=sys.stderr)
            return 2
        private, public = new(_dir(argv), first)
        print(f"private key: {private} (0600 — copy it with its passphrase into your password manager)")
        print(f"public key:  {public} (this one goes to Mainnet)")
        return 0
    if argv[:1] == ["decrypt"] and len(argv) > 1:
        out = decrypt(Path(argv[1]), _dir(argv), getpass.getpass("Passphrase of the backup key: "))
        print(f"decrypted: {out} — then: python3 scripts/machine/state_backup.py restore --archive {out} --into <empty dir>")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
