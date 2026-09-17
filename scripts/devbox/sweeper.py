#!/usr/bin/env python3
"""THE INDEPENDENT SWEEPER OF THE EPHEMERAL DEV MACHINE.

Scaleway has alerts, not a spending cap, and a powered-off instance is
still billed. The only stop that costs nothing is a DELETION, and it must
not depend on the Mac that created the machine being awake. This program
runs as a Scaleway Serverless Job every ten minutes, inside the dev
project, and deletes what has outlived its lease:

- a server whose ``expires=<epoch>`` tag is past;
- a server WITHOUT that tag once it is older than ``UNTAGGED_LEASE`` —
  the project is dedicated, so an untagged server is a leak, not an
  exception;
- a flexible IP attached to nothing, a block volume attached to nothing,
  and every snapshot, block or classic instance one: the dev machine never
  creates one, and `oi-dev.sh inventory` counts both kinds.

Standard library only, so the job runs on a stock Python image with no
build and no registry. Environment: ``SCW_SECRET_KEY`` (an application
key limited to the dev project), ``SCW_PROJECT_ID``, ``ZONES``.
"""
from __future__ import annotations

import datetime
import json
import os
import sys
import time
import urllib.request

API = "https://api.scaleway.com"
UNTAGGED_LEASE = 90 * 60


def expired(server: dict, now: float) -> bool:
    for tag in server.get("tags", []):
        if tag.startswith("expires="):
            try:
                return int(tag.split("=", 1)[1]) < now
            except ValueError:
                break          # an unreadable lease is no lease
    created = datetime.datetime.fromisoformat(
        server["creation_date"].replace("Z", "+00:00"))
    return now - created.timestamp() > UNTAGGED_LEASE


def plan(servers, ips, volumes, snapshots, now, instance_snapshots=()):
    """What to delete, as (kind, id) pairs. Pure: the tests drive it."""
    actions = [("server" if s.get("state") != "stopped" else "stopped-server",
                s["id"]) for s in servers if expired(s, now)]
    actions += [("ip", i["id"]) for i in ips if not i.get("server")]
    actions += [("volume", v["id"]) for v in volumes
                if v.get("status") == "available" and not v.get("references")]
    actions += [("snapshot", s["id"]) for s in snapshots]
    actions += [("instance-snapshot", s["id"]) for s in instance_snapshots]
    return actions


def _call(method, path, body=None):
    request = urllib.request.Request(
        API + path, method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"X-Auth-Token": os.environ["SCW_SECRET_KEY"],
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read()
    return json.loads(raw) if raw else {}


def sweep_zone(zone, project, call=_call, now=None):
    inst = f"/instance/v1/zones/{zone}"
    blk = f"/block/v1alpha1/zones/{zone}"
    actions = plan(
        call("GET", f"{inst}/servers?project={project}&per_page=100")["servers"],
        call("GET", f"{inst}/ips?project={project}&per_page=100")["ips"],
        call("GET", f"{blk}/volumes?project_id={project}&page_size=100")["volumes"],
        call("GET", f"{blk}/snapshots?project_id={project}&page_size=100")["snapshots"],
        time.time() if now is None else now,
        call("GET", f"{inst}/snapshots?project={project}&per_page=100")["snapshots"])
    failed = []
    for kind, ident in actions:
        print(f"{zone}: delete {kind} {ident}", flush=True)
        try:
            if kind == "server":
                # terminate = the server, its block volumes and its flexible IP
                call("POST", f"{inst}/servers/{ident}/action",
                     {"action": "terminate"})
            elif kind == "stopped-server":
                # terminate refuses a stopped server; its volume and IP,
                # detached by this deletion, go on the next pass
                call("DELETE", f"{inst}/servers/{ident}")
            elif kind == "ip":
                call("DELETE", f"{inst}/ips/{ident}")
            elif kind == "instance-snapshot":
                call("DELETE", f"{inst}/snapshots/{ident}")
            else:
                call("DELETE", f"{blk}/{kind}s/{ident}")
        except Exception as exc:        # one failure never spares the rest
            print(f"{zone}: FAILED {kind} {ident}: {exc}", file=sys.stderr)
            failed.append((kind, ident))
    return actions, failed


def main() -> int:
    project = os.environ.get("SCW_PROJECT_ID", "")
    if not project or not os.environ.get("SCW_SECRET_KEY"):
        print("REFUSED: SCW_PROJECT_ID and SCW_SECRET_KEY are required",
              file=sys.stderr)
        return 2
    done, failed = 0, 0
    for zone in os.environ.get("ZONES", "fr-par-1").split(","):
        actions, errors = sweep_zone(zone.strip(), project)
        done, failed = done + len(actions) - len(errors), failed + len(errors)
    print(f"sweep done: {done} deletion(s), {failed} failure(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
