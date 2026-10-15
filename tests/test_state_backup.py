"""THE PRODUCTION STATE IS COPIED OFF THE VPS EVERY DAY, AND COMES BACK IDENTICAL (Vincent, 2026-10-15).

What cannot be rebuilt lives under /var/lib/openinterests only: the strategies and their activations, the
recommendations, the plans and their follow, the Testnet GO files and trades, the approval registries, the
captured asset contexts, the spot trades store. Before: no copy anywhere — a lost disk lost the campaign's
record. Now a daily archive goes to an object store off the VPS; secrets and re-fetchable caches stay out;
the restore rebuilds the same tree, byte for byte, or refuses."""
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import io
import json
import shutil
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"

#: the production tree, in miniature: (path, kept?)
TREE = {
    "momentum-breakout/strategies/activations.jsonl": True,
    "momentum-breakout/strategies/ttttt/v4.json": True,
    "momentum-breakout/recommendations/ttttt--INJ.json": True,
    "momentum-breakout/plans/76.json": True,
    "momentum-breakout/follow/76.jsonl": True,
    "momentum-breakout/testnet/go.json": True,
    "momentum-breakout/testnet/trades.jsonl": True,
    "momentum-breakout/capital.json": True,
    "momentum-breakout/notify-state.json": True,
    "momentum-breakout/asset-ctx-2026-10-15.jsonl.gz": True,
    "momentum-breakout/scans/2026-10-15-us.json": True,
    "approval/decisions.jsonl": True,
    "approval/intentions.jsonl": True,
    "agents/d1/draft.json": True,
    "paper/paper.jsonl": True,
    "spot/coinbase/trades/SOL-USD.cursor.json": True,
    "spot/coinbase/1h/SOL-USD.jsonl": True,
    # secrets: never copied, wherever they sit
    "approval/web-sessions.json": False,
    "agents/.admin-form-token": False,
    "momentum-breakout/testnet/testnet.env": False,
    "momentum-breakout/testnet/agent.key": False,
    "spot/client.pem": False,
    "paper/api-secret.json": False,
    # re-fetchable caches and rendered output: rebuilt by the code that wrote them
    "momentum-breakout/candles-4h/BTC.json": False,
    "momentum-breakout/charts/76.png": False,
    "momentum-breakout/context/daily-2026-10-15.json": False,
    "momentum-breakout/reads/priority.json": False,
    "momentum-breakout/web-fills.json": False,
    "momentum-breakout/web-funding.json": False,
    "momentum-breakout/web-funding-rates.json": False,
    "momentum-breakout/profile-account.json": False,
    "momentum-breakout/positioning.json": False,
    "paper/site/index.html": False,
    "alerts/openinterests-paper.service.said": False,
    "momentum-breakout/plans/77.json.tmp": False,
}


def script():
    spec = importlib.util.spec_from_file_location("state_backup", ROOT / "scripts" / "machine" / "state_backup.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_tree(root: Path) -> None:
    for i, rel in enumerate(sorted(TREE)):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        data = gzip.compress(b'{"n": %d}\n' % i) if rel.endswith(".gz") else (f'{{"path": "{rel}", "n": {i}}}\n' * (i + 1)).encode()
        p.write_bytes(data)


def snapshot(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def kept(root: Path) -> dict:
    return {k: v for k, v in snapshot(root).items() if TREE[k]}


def test_backup_wipe_restore_gives_the_identical_tree_without_secrets_or_caches(tmp_path):
    m, state = script(), tmp_path / "openinterests"
    make_tree(state)
    before = kept(state)
    archive = tmp_path / "out" / "state.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)
    with tarfile.open(archive) as t:
        names = {n for n in t.getnames() if n.startswith("state/")}
    assert names == {f"state/{k}" for k in before}, "the archive holds exactly the kept files"
    shutil.rmtree(state)
    assert not state.exists()
    m.restore_archive(archive, state)
    assert snapshot(state) == before


def test_the_manifest_names_every_file_and_its_digest(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)
    archive = tmp_path / "a.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)
    with tarfile.open(archive) as t:
        manifest = json.loads(t.extractfile("MANIFEST.json").read())
    assert manifest["schema"] == "state-backup/1"
    assert manifest["files"] == kept(state)
    assert manifest["created"] == "2026-10-13T14:00:00Z"


def test_a_restore_never_writes_over_an_existing_tree(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)
    archive = tmp_path / "a.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)
    with pytest.raises(m.BackupRefusal, match="not empty"):
        m.restore_archive(archive, state)


def _rewrite(archive: Path, out: Path, change) -> None:
    with tarfile.open(archive) as src, tarfile.open(out, "w:gz") as dst:
        for member in src.getmembers():
            data = src.extractfile(member).read() if member.isfile() else None
            member, data = change(member, data)
            dst.addfile(member, io.BytesIO(data) if data is not None else None)


def test_a_damaged_archive_restores_nothing(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)
    archive, bad = tmp_path / "a.tar.gz", tmp_path / "bad.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)

    def flip(member, data):
        if member.name == "state/approval/decisions.jsonl":
            data = b"X" + data[1:]
        return member, data
    _rewrite(archive, bad, flip)
    target = tmp_path / "restored"
    with pytest.raises(m.BackupRefusal, match="digest"):
        m.restore_archive(bad, target)
    assert not target.exists() and not list(tmp_path.glob("restored*"))


def test_a_member_outside_the_state_is_refused(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)
    archive, bad = tmp_path / "a.tar.gz", tmp_path / "bad.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)

    def escape(member, data):
        if member.name == "state/approval/decisions.jsonl":
            member.name = "state/../../etc/cron.d/x"
        return member, data
    _rewrite(archive, bad, escape)
    with pytest.raises(m.BackupRefusal):
        m.restore_archive(bad, tmp_path / "restored")
    assert not (tmp_path / "etc").exists()


# -- off the VPS: an S3-compatible object store (Scaleway Object Storage), signed by hand ------------

class FakeStore:
    """An object store in memory: PUT keeps the body and answers its MD5 as ETag, GET returns it. It checks
    that every request is signed for the bucket's region."""

    def __init__(self):
        self.objects = {}

    def __call__(self, method, url, headers, body):
        assert headers["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=AK/")
        assert "/fr-par/s3/aws4_request" in headers["Authorization"]
        assert headers["x-amz-content-sha256"] == hashlib.sha256(body or b"").hexdigest()
        if method == "PUT":
            self.objects[url] = body
            return 200, {"ETag": '"%s"' % hashlib.md5(body).hexdigest()}, b""
        if method == "GET":
            return (200, {}, self.objects[url]) if url in self.objects else (404, {}, b"<NoSuchKey/>")
        raise AssertionError(method)


ENV = {"OI_BACKUP_ENDPOINT": "https://s3.fr-par.scw.cloud", "OI_BACKUP_REGION": "fr-par",
       "OI_BACKUP_BUCKET": "oi-state", "OI_BACKUP_ACCESS_KEY": "AK", "OI_BACKUP_SECRET_KEY": "SK"}


def test_the_daily_backup_goes_off_the_vps_and_a_day_comes_back(tmp_path):
    m, state, store = script(), tmp_path / "openinterests", FakeStore()
    make_tree(state)
    before = kept(state)
    assert m.main(["backup", "--root", str(state), "--work", str(tmp_path / "work")], ENV,
                  http=store, clock=lambda: 1_791_900_000) == 0
    assert list(store.objects) == ["https://s3.fr-par.scw.cloud/oi-state/state/2026-10-13.tar.gz"]
    assert list((tmp_path / "work").iterdir()) == [], "no local copy left behind"
    shutil.rmtree(state)
    assert m.main(["restore", "--day", "2026-10-13", "--into", str(state), "--work", str(tmp_path / "work")],
                  ENV, http=store) == 0
    assert snapshot(state) == before


def test_an_upload_the_store_did_not_keep_whole_fails_the_backup(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)

    def lossy(method, url, headers, body):
        return 200, {"ETag": '"0000"'}, b""
    assert m.main(["backup", "--root", str(state), "--work", str(tmp_path / "w")], ENV, http=lossy,
                  clock=lambda: 1_791_900_000) == 1


def test_without_its_store_the_backup_refuses_rather_than_pretend(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)
    assert m.main(["backup", "--root", str(state)], {}, http=FakeStore()) == 2


def test_the_signature_is_the_one_aws_documents():
    """AWS Signature Version 4, the documented GET Object example (S3 API reference, « Signature Calculations
    for the Authorization Header: Transferring Payload in a Single Chunk »)."""
    m = script()
    auth = m.authorization(
        method="GET", host="examplebucket.s3.amazonaws.com", path="/test.txt",
        headers={"range": "bytes=0-9",
                 "x-amz-content-sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                 "x-amz-date": "20130524T000000Z"},
        region="us-east-1", access="AKIAIOSFODNN7EXAMPLE", secret="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY")
    assert auth == ("AWS4-HMAC-SHA256 Credential=AKIAIOSFODNN7EXAMPLE/20130524/us-east-1/s3/aws4_request,"
                    "SignedHeaders=host;range;x-amz-content-sha256;x-amz-date,"
                    "Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")


def test_the_units_run_daily_light_and_say_their_failure():
    service = (DEPLOY / "openinterests-state-backup.service").read_text()
    assert "EnvironmentFile=/etc/openinterests/backup.env" in service
    assert "OnFailure=openinterests-alert@%n.service" in service
    assert "scripts/machine/state_backup.py backup" in service
    assert "approval.env" not in service and "testnet.env" not in service and "paper.env" not in service
    assert "IOSchedulingClass=idle" in service and "Nice=19" in service
    timer = (DEPLOY / "openinterests-state-backup.timer").read_text()
    assert "OnCalendar=*-*-* 03:17:00 UTC" in timer and "Persistent=true" in timer
    install = (DEPLOY / "install-backup.sh").read_text()
    assert "/etc/openinterests/backup.env" in install and "systemctl enable --now openinterests-state-backup.timer" in install
