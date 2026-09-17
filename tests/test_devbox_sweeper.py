"""The independent sweeper of the ephemeral dev machine deletes exactly what
outlived its lease — and nothing else — in the dev project only.

The Scaleway API is a STRICT double: an undeclared call fails the test, it
never answers something plausible."""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
DEVBOX = REPO / "scripts" / "devbox"
_spec = importlib.util.spec_from_file_location("sweeper", DEVBOX / "sweeper.py")
sweeper = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sweeper)

NOW = 1_800_000_000
PROJECT = "11111111-2222-3333-4444-555555555555"
ZONE = "fr-par-1"
OLD = "2020-01-01T00:00:00.000000+00:00"
FRESH = "2027-01-15T08:00:00Z"                      # NOW - 60 s, untagged


class StrictScaleway:
    def __init__(self, servers=(), ips=(), volumes=(), snapshots=(), broken=()):
        inst, blk = f"/instance/v1/zones/{ZONE}", f"/block/v1alpha1/zones/{ZONE}"
        self.reads = {
            f"{inst}/servers?project={PROJECT}&per_page=100": {"servers": list(servers)},
            f"{inst}/ips?project={PROJECT}&per_page=100": {"ips": list(ips)},
            f"{blk}/volumes?project_id={PROJECT}&page_size=100": {"volumes": list(volumes)},
            f"{blk}/snapshots?project_id={PROJECT}&page_size=100": {"snapshots": list(snapshots)},
        }
        self.broken = set(broken)
        self.writes = []

    def __call__(self, method, path, body=None):
        if method == "GET":
            if path not in self.reads:
                raise AssertionError(f"undeclared read {path}")
            return self.reads[path]
        self.writes.append((method, path, body))
        if path in self.broken:
            raise OSError("HTTP 500")
        return {}


def server(ident, tags=(), created=OLD, state="running"):
    return {"id": ident, "tags": list(tags), "creation_date": created, "state": state}


def run(api):
    return sweeper.sweep_zone(ZONE, PROJECT, call=api, now=NOW)


def test_a_server_past_its_lease_is_terminated_with_its_ip_and_volumes():
    api = StrictScaleway(servers=[server("s1", [f"expires={NOW - 1}"])])
    run(api)
    assert api.writes == [("POST", f"/instance/v1/zones/{ZONE}/servers/s1/action",
                           {"action": "terminate"})]


def test_a_server_within_its_lease_is_left_alone_even_when_old():
    api = StrictScaleway(servers=[server("s1", ["oi-dev", f"expires={NOW + 60}"])])
    assert run(api) == ([], [])
    assert api.writes == []


def test_an_untagged_server_is_a_leak_once_past_the_default_lease():
    old = StrictScaleway(servers=[server("s1", ["other"])])
    run(old)
    assert [w[1] for w in old.writes] == [f"/instance/v1/zones/{ZONE}/servers/s1/action"]
    fresh = StrictScaleway(servers=[server("s2", [], created=FRESH)])
    run(fresh)
    assert fresh.writes == []


def test_an_unreadable_lease_falls_back_to_the_default_lease():
    api = StrictScaleway(servers=[server("s1", ["expires=tomorrow"])])
    run(api)
    assert len(api.writes) == 1


def test_a_stopped_server_is_deleted_since_terminate_refuses_it():
    api = StrictScaleway(servers=[server("s1", [f"expires={NOW - 1}"], state="stopped")])
    run(api)
    assert api.writes == [("DELETE", f"/instance/v1/zones/{ZONE}/servers/s1", None)]


def test_orphans_are_deleted_and_attached_objects_are_kept():
    api = StrictScaleway(
        ips=[{"id": "ip-free", "server": None}, {"id": "ip-used", "server": {"id": "s"}}],
        volumes=[{"id": "v-free", "status": "available", "references": []},
                 {"id": "v-used", "status": "in_use", "references": [{"id": "r"}]}],
        snapshots=[{"id": "snap"}])
    run(api)
    assert [(m, p.rsplit("/", 2)[-2:]) for m, p, _ in api.writes] == [
        ("DELETE", ["ips", "ip-free"]),
        ("DELETE", ["volumes", "v-free"]),
        ("DELETE", ["snapshots", "snap"]),
    ]


def test_one_failed_deletion_never_spares_the_others_and_is_reported(monkeypatch):
    inst = f"/instance/v1/zones/{ZONE}"
    api = StrictScaleway(servers=[server("s1", [f"expires={NOW - 1}"])],
                         ips=[{"id": "ip-free"}], broken={f"{inst}/servers/s1/action"})
    actions, failed = run(api)
    assert len(api.writes) == 2 and failed == [("server", "s1")]

    monkeypatch.setenv("SCW_PROJECT_ID", PROJECT)
    monkeypatch.setenv("SCW_SECRET_KEY", "not-a-key")
    monkeypatch.setenv("ZONES", ZONE)
    monkeypatch.setattr(sweeper, "sweep_zone", lambda z, p: (actions, failed))
    assert sweeper.main() == 1


@pytest.mark.parametrize("missing", ["SCW_PROJECT_ID", "SCW_SECRET_KEY"])
def test_the_sweeper_refuses_to_run_without_its_project_or_key(monkeypatch, missing):
    monkeypatch.setenv("SCW_PROJECT_ID", PROJECT)
    monkeypatch.setenv("SCW_SECRET_KEY", "not-a-key")
    monkeypatch.delenv(missing)
    monkeypatch.setattr(sweeper, "sweep_zone",
                        lambda *a: pytest.fail("swept without its project or key"))
    assert sweeper.main() == 2


@pytest.mark.parametrize("script", ["oi-dev.sh", "provision.sh"])
def test_the_devbox_shell_scripts_parse(script):
    assert subprocess.run(["bash", "-n", str(DEVBOX / script)]).returncode == 0
