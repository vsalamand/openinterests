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
#: LA BORNE D'ORPHELIN. Une session survit entre deux campagnes : le verrou
#: (`campagne=`) et le battement (`heartbeat=`) posés sur le serveur disent
#: si quelqu'un travaille encore. Un battement figé — Mac endormi, session
#: tuée — est un propriétaire disparu : la session ne survit pas jusqu'à son
#: bail. Même valeur dans `session.py` ; `test_les_bornes_sont_ecrites_une_seule_fois`.
ORPHELIN = 20 * 60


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


def abandonnee(server: dict, now: float) -> bool:
    """Un verrou dont le battement s'est figé : personne ne travaille plus.

    Sans verrou, rien à conclure — une session entre deux campagnes attend
    son bail. Un battement illisible ou ABSENT compte comme figé : le shell
    pose les deux étiquettes dans le même appel — prouvé par
    `test_une_campagne_pose_le_verrou_et_le_battement_sur_le_serveur`."""
    tags = server.get("tags", [])
    if not any(t.startswith("campagne=") for t in tags):
        return False
    for tag in tags:
        if tag.startswith("heartbeat="):
            try:
                return now - int(tag.split("=", 1)[1]) > ORPHELIN
            except ValueError:
                return True
    return True


def plan(servers, ips, volumes, snapshots, now, instance_snapshots=(),
         images=()):
    """What to delete, as (kind, id) pairs. Pure: the tests drive it."""
    actions = [("server" if s.get("state") != "stopped" else "stopped-server",
                s["id"]) for s in servers
               if expired(s, now) or abandonnee(s, now)]
    actions += [("ip", i["id"]) for i in ips if not i.get("server")]
    actions += [("volume", v["id"]) for v in volumes
                if v.get("status") == "available" and not v.get("references")]
    actions += [("snapshot", s["id"]) for s in snapshots]
    actions += [("instance-snapshot", s["id"]) for s in instance_snapshots]
    actions += [("image", i["id"]) for i in images]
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


# UN PASSAGE « failed » N'EST PAS UN RAPPORT, C'EST UN VERROU : le garde de
# `up` refuse toute machine tant que le dernier passage n'a pas réussi. Or la
# course la plus banale du balayeur — une ressource supprimée entre
# l'inventaire et la suppression — atteint précisément son but : plus rien
# n'est facturé. Un 404 le dit ; tout autre refus se tranche par une
# RELECTURE, jamais par optimisme.
def _disparue(exc, call, ou) -> bool:
    if getattr(exc, "code", None) == 404:
        return True
    try:
        call("GET", ou)
    except Exception as relu:
        return getattr(relu, "code", None) == 404
    return False


def sweep_zone(zone, project, call=_call, now=None):
    inst = f"/instance/v1/zones/{zone}"
    blk = f"/block/v1alpha1/zones/{zone}"
    actions = plan(
        call("GET", f"{inst}/servers?project={project}&per_page=100")["servers"],
        call("GET", f"{inst}/ips?project={project}&per_page=100")["ips"],
        call("GET", f"{blk}/volumes?project_id={project}&page_size=100")["volumes"],
        call("GET", f"{blk}/snapshots?project_id={project}&page_size=100")["snapshots"],
        time.time() if now is None else now,
        call("GET", f"{inst}/snapshots?project={project}&per_page=100")["snapshots"],
        call("GET", f"{inst}/images?project={project}&per_page=100")["images"])
    failed = []
    for kind, ident in actions:
        print(f"{zone}: delete {kind} {ident}", flush=True)
        # Le chemin de la ressource s'écrit UNE fois : il sert à la supprimer,
        # puis à vérifier qu'elle a bien disparu.
        if kind in ("server", "stopped-server"):
            ou = f"{inst}/servers/{ident}"
        elif kind == "ip":
            ou = f"{inst}/ips/{ident}"
        elif kind == "instance-snapshot":
            ou = f"{inst}/snapshots/{ident}"
        elif kind == "image":
            # une image reste facturée comme un instantané, et la machine
            # réutilisée en produit si quelqu'un en fige une
            ou = f"{inst}/images/{ident}"
        else:
            ou = f"{blk}/{kind}s/{ident}"
        try:
            if kind == "server":
                # terminate = the server, its block volumes and its flexible IP
                call("POST", f"{ou}/action", {"action": "terminate"})
            else:
                # terminate refuses a stopped server; its volume and IP,
                # detached by this deletion, go on the next pass
                call("DELETE", ou)
        except Exception as exc:        # one failure never spares the rest
            if _disparue(exc, call, ou):
                print(f"{zone}: {kind} {ident} already gone", flush=True)
                continue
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
