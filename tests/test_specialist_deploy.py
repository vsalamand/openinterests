"""The admin's deployment: loopback only, no bot token, no key; the store
reaches the pilot through paper.env; the tunnel carries the second port."""
from __future__ import annotations

import inspect
from pathlib import Path

from openinterests.specialists import admin

DEPLOY = Path(__file__).resolve().parents[1] / "deploy"


def test_the_admin_serves_the_loopback_only_and_reads_no_token_nor_key():
    unite = (DEPLOY / "openinterests-admin.service").read_text()
    assert "EnvironmentFile=/etc/openinterests/paper.env" in unite
    assert "EnvironmentFile=/etc/openinterests/approval.env" not in unite
    assert '("127.0.0.1", port)' in inspect.getsource(admin.serve)


def test_the_installer_gives_the_pilot_its_store_and_the_tunnel_both_ports():
    installeur = (DEPLOY / "install-paper.sh").read_text()
    assert "printf 'OI_AGENTS_DIR=%s\\n'" in installeur
    assert 'install -d -m 700 "$AGENTS_DIR"' in installeur
    assert "openinterests-admin.service" in installeur
    #: the approval service is restarted: it renders the specialist's cards
    assert "systemctl restart openinterests-approval.service" in installeur
    tunnel = (DEPLOY / "dashboard-tunnel.sh").read_text()
    assert "-L 8787:127.0.0.1:8787 -L 8788:127.0.0.1:8788" in tunnel


def test_the_admin_reads_the_assistant_key_file_only_and_optionally():
    """Mandate T3 §3.9: one more environment file, optional, holding the
    assistant's API key and nothing else the admin would accept."""
    unite = (DEPLOY / "openinterests-admin.service").read_text()
    lignes = [l for l in unite.splitlines() if l.startswith("EnvironmentFile=")]
    assert lignes == ["EnvironmentFile=/etc/openinterests/paper.env",
                      "EnvironmentFile=-/etc/openinterests/assistant.env"]
    assert "User=" not in unite, "the sandbox's transient units are started as root"
