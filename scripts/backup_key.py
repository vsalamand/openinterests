#!/usr/bin/env python3
"""THE KEY OF MAINNET'S BACKUPS — made and used by Claude, never by a command Vincent runs (Vincent, 2026-11-26: « Génère
et configure toi-même la clé de sauvegarde, sans commande à me faire lancer. Garde la clé privée hors de GitHub
Actions »). Mainnet's state leaves its machine sealed with gpg to the public half (`state_backup.py sealed`); the
private half decrypts it for a restore. Nothing to install: PGPy runs in a throwaway environment.

    uv run --python 3.12 --with pgpy python scripts/backup_key.py new DIR
    uv run --python 3.12 --with pgpy python scripts/backup_key.py decrypt state-<date>.tar.gz.gpg PRIVATE_KEY

`new` writes DIR/mainnet-backup-gpg-private.asc (0600, never over an existing key) and DIR/mainnet-backup-gpg-public.asc
(what goes to Mainnet's /etc/openinterests-mainnet/backup-recipient.asc). `decrypt` writes state-<date>.tar.gz beside
the sealed file — never over an existing file nor through a link —, then `state_backup.py restore` rebuilds the tree.

THE KEY'S CUSTODY (made 2026-11-26, fingerprint 9DB461AD33D0BD20D0A59F120E3B6A6E3F268FE1), no passphrase: its
protection is where it lives —
- the working copy, on Vincent's Mac: ~/.cache/openinterests/mainnet-gestes/backup/ (0700, the file 0600);
- the durable copy, in Vincent's Google Drive, private, his account the only one with access: folder « OpenInterests —
  sauvegarde Mainnet (clé privée, ne pas partager) », file mainnet-backup-gpg-private.asc.
Never in GitHub (neither the repository nor Actions): the archives live there, the key never with them."""
from __future__ import annotations

import os
import sys
from pathlib import Path

PRIVATE, PUBLIC = "mainnet-backup-gpg-private.asc", "mainnet-backup-gpg-public.asc"


def new(folder: Path) -> tuple:
    import pgpy
    from pgpy.constants import (CompressionAlgorithm, HashAlgorithm, KeyFlags, PubKeyAlgorithm,
                                SymmetricKeyAlgorithm)
    private, public = folder / PRIVATE, folder / PUBLIC
    if private.exists() or public.exists():
        raise SystemExit(f"refused: a key already exists in {folder} — never overwritten")
    key = pgpy.PGPKey.new(PubKeyAlgorithm.RSAEncryptOrSign, 4096)
    key.add_uid(pgpy.PGPUID.new("OpenInterests Mainnet backup"),
                usage={KeyFlags.Sign, KeyFlags.EncryptCommunications, KeyFlags.EncryptStorage},
                hashes=[HashAlgorithm.SHA256], ciphers=[SymmetricKeyAlgorithm.AES256],
                compression=[CompressionAlgorithm.Uncompressed])
    folder.mkdir(parents=True, exist_ok=True)
    os.chmod(folder, 0o700)
    fd = os.open(private, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(str(key))
    public.write_text(str(key.pubkey))
    return private, public


def decrypt(sealed: Path, private: Path) -> Path:
    import pgpy
    key, _ = pgpy.PGPKey.from_file(str(private))
    data = key.decrypt(pgpy.PGPMessage.from_blob(sealed.read_bytes())).message
    out = sealed.with_suffix("") if sealed.suffix == ".gpg" else sealed.with_name(sealed.name + ".tar.gz")
    #: NEVER OVER AN EXISTING FILE OR A LINK (Codex adversarial review of cd460f5f): a backup named after the key would
    #: otherwise write over the very key that reads every backup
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
    if argv[:1] == ["new"] and len(argv) == 2:
        private, public = new(Path(argv[1]))
        print(f"private key: {private} (0600)\npublic key:  {public} (this one goes to Mainnet)")
        return 0
    if argv[:1] == ["decrypt"] and len(argv) == 3:
        out = decrypt(Path(argv[1]), Path(argv[2]))
        print(f"decrypted: {out} — then: python3 scripts/machine/state_backup.py restore --archive {out} --into <empty dir>")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
