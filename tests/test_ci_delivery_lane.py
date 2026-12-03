"""The pilot's presentation contracts and Actions verdict boundaries."""
import json
import os
import struct
import subprocess
import zlib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _decode_share_png(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    offset, compressed = 8, bytearray()
    width = height = channels = 0
    previous = None
    while True:
        assert offset + 12 <= len(data), "truncated PNG chunk"
        size, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + size
        assert end + 4 <= len(data), "truncated PNG data"
        body = data[offset + 8:end]
        assert zlib.crc32(kind + body) == struct.unpack_from(">I", data, end)[0], kind
        if offset == 8:
            assert kind == b"IHDR" and size == 13
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", body)
            assert (width, height, depth, compression, filtering, interlace) == (1200, 630, 8, 0, 0, 0)
            channels = {2: 3, 6: 4}[color]
        elif kind == b"IDAT":
            assert not compressed or previous == b"IDAT", "nonconsecutive PNG data"
            compressed.extend(body)
        elif kind == b"IEND":
            assert size == 0 and end + 4 == len(data), "invalid PNG end"
            break
        else:
            assert kind[:1].islower(), f"unexpected critical PNG chunk {kind!r}"
        previous = kind
        offset = end + 4
    # Inflate the complete image and check each scanline's filter, bounded by the advertised size.
    stride = 1 + width * channels
    stream = zlib.decompressobj()
    scanlines = stream.decompress(compressed, height * stride + 1)
    assert stream.eof and not stream.unused_data and len(scanlines) == height * stride
    assert all(kind <= 4 for kind in scanlines[::stride]), "invalid PNG scanline filter"
    return width, height


def test_public_share_image_matches_its_advertised_format():
    assets = ROOT / "web/landing"
    width, height = _decode_share_png((assets / "assets/share.png").read_bytes())
    landing = (assets / "index.html").read_text()
    assert '/assets/share.png"' in landing
    assert f'property="og:image:width" content="{width}"' in landing
    assert f'property="og:image:height" content="{height}"' in landing


def test_a_png_with_a_valid_header_and_missing_pixels_fails():
    png = (ROOT / "web/landing/assets/share.png").read_bytes()
    with pytest.raises(AssertionError, match="truncated"):
        _decode_share_png(png[:len(png) // 2])


def test_the_landing_navigation_has_two_matching_labels_and_a_target():
    from scripts.ci_delivery_lane import LANDING, presentation

    page = (ROOT / LANDING.decode()).read_bytes()
    assert presentation(LANDING, page) is not None
    assert page.count(b'id="how"') == 1


def test_presentation_masks_only_the_named_tokens():
    from scripts.ci_delivery_lane import ASSET_DESCRIPTION, ASSET_PAGE, LANDING, LANDING_NAV, presentation

    pane = (ROOT / ASSET_PAGE.decode()).read_bytes()
    rule = ASSET_DESCRIPTION.search(pane)[0]
    wrap = b"break-word" if b"anywhere" in rule else b"anywhere"
    change = pane.replace(rule, b" .lp .cdsc{white-space:normal;overflow-wrap:" + wrap + b"}\n")
    assert pane != change and presentation(ASSET_PAGE, pane) == presentation(ASSET_PAGE, change)
    assert presentation(ASSET_PAGE, pane) != presentation(ASSET_PAGE, change + b"\nraise RuntimeError\n")
    assert presentation(ASSET_PAGE, change.replace(b"overflow-wrap:" + wrap, b"display:none")) is None

    landing = (ROOT / LANDING.decode()).read_bytes()
    link = LANDING_NAV.search(landing)[0]
    new_label = b"About the process" if b"How it works" in link else b"How it works"
    change = LANDING_NAV.sub(lambda match: match[1] + new_label + match[3], landing)
    assert landing != change and presentation(LANDING, landing) == presentation(LANDING, change)
    assert presentation(LANDING, landing) != presentation(LANDING, change.replace(b'href="#how"', b'href="/account"'))
    assert presentation(LANDING, landing.replace(link, b'<a href="#how">' + new_label + b'</a>', 1)) is None


def _tests_step(title):
    flow = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())
    return next(step["run"] for step in flow["jobs"]["tests"]["steps"] if step.get("name") == title)


@pytest.mark.parametrize("skipped", [None, "select", "inventory", "fast", "sdk"])
def test_required_aggregation_does_not_accept_a_skipped_pilot_job(skipped):
    results = {job: {"result": "success"} for job in ("select", "inventory", "fast", "sdk")}
    results["heavy"] = {"result": "skipped"}
    if skipped:
        results[skipped] = {"result": "skipped"}
    env = dict(os.environ, LANE="targeted", RESULTS=json.dumps(results))
    run = subprocess.run(["bash", "-ec", _tests_step("Every part green")], env=env, capture_output=True)
    assert run.returncode == bool(skipped), run


@pytest.mark.parametrize("outcome", ["passed", "skipped", "xfailed", ""])
def test_required_aggregation_demands_a_passing_pilot_test(tmp_path, outcome):
    (tmp_path / "scripts").symlink_to(ROOT / "scripts", target_is_directory=True)
    inventory = tmp_path / "verdict"
    inventory.mkdir()
    target, sdk = "tests/test_pilot.py::test_visual", "tests/test_sdk.py::test_contract"
    (inventory / "expected-tests.txt").write_text(f"{target}\n")
    (inventory / "expected-sdk.txt").write_text(f"{sdk}\n")
    (inventory / "outcomes-sdk.tsv").write_text(f"{sdk}\tpassed\n")
    (inventory / "outcomes-fast-1.tsv").write_text(f"{target}\t{outcome}\n" if outcome else "")
    command = _tests_step("Every test of the selection played, the SDK contract in its part")
    env = dict(os.environ, LANE="targeted", FILES="tests/test_pilot.py", HEAVY="", K="1", KH="1")
    run = subprocess.run(["bash", "-ec", command], cwd=tmp_path, env=env, capture_output=True)
    assert run.returncode == (outcome != "passed"), run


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
