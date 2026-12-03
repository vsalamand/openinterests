"""The pilot's image contract and the Actions boundary for re-runs."""
import os
import struct
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_public_share_image_matches_its_advertised_format():
    assets = ROOT / "web/landing"
    with (assets / "assets/share.png").open("rb") as png:
        magic, size, kind, width, height = struct.unpack(">8sI4sII", png.read(24))
    assert (magic, size, kind, width, height) == (b"\x89PNG\r\n\x1a\n", 13, b"IHDR", 1200, 630)
    landing = (assets / "index.html").read_text()
    assert '/assets/share.png"' in landing
    assert f'property="og:image:width" content="{width}"' in landing
    assert f'property="og:image:height" content="{height}"' in landing


def test_subsequent_attempts_fail_before_setup_even_on_a_failed_job_only_rerun():
    flow = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())
    for job in flow["jobs"].values():
        gate = job["steps"][0]
        assert "if" not in gate and "continue-on-error" not in gate
        env = dict(os.environ, GITHUB_SHA="a" * 40, GITHUB_RUN_ATTEMPT="1")
        command = ["bash", "-ec", gate["run"]]
        assert subprocess.run(command, env=env, capture_output=True).returncode == 0
        for attempt in ("2", "3"):
            result = subprocess.run(command, env=dict(env, GITHUB_RUN_ATTEMPT=attempt), capture_output=True)
            assert result.returncode == 1 and f"Attempt {attempt} refused".encode() in result.stdout
