"""THE SSH KEYS MAINNET ACCEPTS, PINNED AND COMPARED (the 2026-11-26 incident: root's authorized_keys changed underneath
us and nothing said it). `scripts/machine/ssh_keys.py pin` writes the fingerprints at install; `check` fails — naming
the files, never their content — when they differ, so that the unit fails, its alert speaks and the heartbeat pings
`/fail`."""
from __future__ import annotations

import importlib.util
import json
import os
import stat
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIKeyMaterialNeverPrinted vincent@mac"
OTHER = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAnotherKeyNeverPrinted someone@else"


def _module():
    spec = importlib.util.spec_from_file_location("ssh_keys", ROOT / "scripts" / "machine" / "ssh_keys.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


K = _module()


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A machine's SSH files under a root of its own: root's key, oi-rescue's, sshd's settings and one drop-in."""
    root = tmp_path / "machine"
    for d in ("root/.ssh", "home/oi-rescue/.ssh", "etc/ssh/sshd_config.d"):
        (root / d).mkdir(parents=True)
    (root / "root/.ssh/authorized_keys").write_text(KEY + "\n")
    (root / "home/oi-rescue/.ssh/authorized_keys").write_text(OTHER + "\n")
    (root / "etc/ssh/sshd_config").write_text("Include /etc/ssh/sshd_config.d/*.conf\n")
    (root / "etc/ssh/sshd_config.d/50-keys-only.conf").write_text("PasswordAuthentication no\n")
    monkeypatch.setenv("OI_SSH_ROOT", str(root))
    pin = tmp_path / "etc" / "ssh-keys.pin"
    pin.parent.mkdir()
    return root, pin


def _run(capsys, *argv):
    code = K.main(list(argv))
    out = capsys.readouterr()
    return code, out.out + out.err


def test_pinned_then_unchanged_reads_as_unchanged(machine, capsys):
    root, pin = machine
    code, out = _run(capsys, "pin", str(pin))
    assert code == 0, out
    assert stat.S_IMODE(pin.stat().st_mode) == 0o600
    got = json.loads(pin.read_text())
    for p in ("/root/.ssh/authorized_keys", "/home/oi-rescue/.ssh/authorized_keys", "/etc/ssh/sshd_config",
              "/etc/ssh/sshd_config.d/50-keys-only.conf", "/root/.ssh/authorized_keys2"):
        assert p in got, p
    assert got["/root/.ssh/authorized_keys2"] == "absent"
    code, out = _run(capsys, "check", str(pin))
    assert code == 0 and "keys unchanged" in out, out


@pytest.mark.parametrize("change, named", [
    (lambda r: (r / "root/.ssh/authorized_keys").write_text(KEY + "\n" + OTHER + "\n"), "/root/.ssh/authorized_keys"),
    (lambda r: (r / "root/.ssh/authorized_keys").unlink(), "/root/.ssh/authorized_keys"),
    (lambda r: (r / "root/.ssh/authorized_keys2").write_text(OTHER + "\n"), "/root/.ssh/authorized_keys2"),
    (lambda r: (r / "home/oi-rescue/.ssh/authorized_keys").write_text(KEY + "\n"),
     "/home/oi-rescue/.ssh/authorized_keys"),
    (lambda r: (r / "etc/ssh/sshd_config.d/99-admin-access.conf").write_text("PermitRootLogin yes\n"),
     "/etc/ssh/sshd_config.d/99-admin-access.conf"),
    (lambda r: (r / "etc/ssh/sshd_config.d/50-keys-only.conf").unlink(), "/etc/ssh/sshd_config.d/50-keys-only.conf"),
    (lambda r: (r / "etc/ssh/sshd_config").write_text("PasswordAuthentication yes\n"), "/etc/ssh/sshd_config"),
    #: A NEW ACCOUNT'S KEY: every home's authorized_keys is watched, not only the two known
    (lambda r: ((r / "home/intruder/.ssh").mkdir(parents=True),
                (r / "home/intruder/.ssh/authorized_keys").write_text(OTHER + "\n")),
     "/home/intruder/.ssh/authorized_keys"),
])
def test_a_changed_file_says_keys_changed_by_its_path_never_its_content(machine, capsys, change, named):
    root, pin = machine
    assert _run(capsys, "pin", str(pin))[0] == 0
    change(root)
    code, out = _run(capsys, "check", str(pin))
    assert code == 1, out
    assert f"keys changed: {named}" in out
    assert "AAAA" not in out and "vincent@mac" not in out and "someone@else" not in out
    assert "PermitRootLogin" not in out and "PasswordAuthentication" not in out


def test_the_same_keys_rewritten_without_their_final_newline_are_unchanged(machine, capsys):
    """Dedibox rewrites authorized_keys without a final newline (2026-11-26): the same keys, never an alert."""
    root, pin = machine
    assert _run(capsys, "pin", str(pin))[0] == 0
    (root / "root/.ssh/authorized_keys").write_text(KEY)
    code, out = _run(capsys, "check", str(pin))
    assert code == 0, out


def test_no_pin_or_an_unreadable_pin_fails_never_reads_as_unchanged(machine, capsys):
    root, pin = machine
    code, out = _run(capsys, "check", str(pin))
    assert code == 1 and "keys unread" in out, out
    pin.write_text("not json")
    code, out = _run(capsys, "check", str(pin))
    assert code == 1 and "keys unread" in out, out


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every file")
def test_a_file_unread_fails_the_check_and_refuses_the_pin(machine, capsys):
    root, pin = machine
    assert _run(capsys, "pin", str(pin))[0] == 0
    f = root / "home/oi-rescue/.ssh/authorized_keys"
    f.chmod(0)
    try:
        code, out = _run(capsys, "check", str(pin))
        assert code == 1 and "keys changed: /home/oi-rescue/.ssh/authorized_keys" in out, out
        code, out = _run(capsys, "pin", str(pin))
        assert code == 1 and "unread" in out, out
        assert json.loads(pin.read_text())["/home/oi-rescue/.ssh/authorized_keys"].startswith("sha256:")
    finally:
        f.chmod(0o600)
