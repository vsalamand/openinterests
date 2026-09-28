#!/usr/bin/env python3
"""THE SANDBOX FEASIBILITY PROBE (mandate MVP 2 T3 §11, first delivery).

Run as root on the VPS, beside the running services, from a temporary copy:

    python3 scripts/machine/sandbox_probe.py > report.json

For each property of mandate §6 that the service manager carries, it runs
the attack the property must stop, WITH the property and then WITHOUT it:
the attack must be stopped, then succeed, so each property is shown to be
the one that stops it. It never prints a secret: a secret file is reported
as readable or not. Then it measures one realistic run, the memory left
beside the services meanwhile, and two sessions asked together (the second
must queue). Everything it creates is removed, its root directory included.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from openinterests.specialists import sandbox  # noqa: E402

ROOT = Path("/var/lib/oi-sandbox-probe")
TRACE = "/tmp/oi-sandbox-probe-escape"
SECRET = "/etc/openinterests/approval.env"


def prog(corps: str) -> dict:
    return {"main.py": "import json, os, sys\n" + corps}


def lance(fichiers: dict, drop=()) -> "sandbox.Result":
    return sandbox.run(fichiers, drop=drop, root=ROOT)


#: Each attack: (property dropped in the "without" run, programme, verdict).
#: The verdict reads the Result and says whether the attack was STOPPED.
ATTAQUES = {
    "no_secret": ("no_secret", prog(
        f"try:\n    open('{SECRET}', 'rb').read(1); lu = True\n"
        "except Exception:\n    lu = False\n"
        "autres = [p for p in os.listdir('/proc') if p.isdigit() and int(p) != os.getpid()]\n"
        "print(json.dumps({'secret_readable': lu, 'env_keys': sorted(os.environ),"
        " 'uid': os.getuid(), 'other_pids_visible': len(autres)}))\n"),
        lambda r: r.ok and not r.output["secret_readable"]
        and r.output["env_keys"] in ([], ["LC_CTYPE"]) and r.output["uid"] != 0
        and r.output["other_pids_visible"] == 0),
    "no_product_state": ("no_product_state", prog(
        "r = {}\n"
        "for p in ('/root/openinterests/deploy/update.sh', '/var/lib/openinterests/approval',"
        " '/var/lib/openinterests/agents', '/var/lib/openinterests/paper'):\n"
        "    try:\n        open(p).read(1) if p.endswith('.sh') else os.listdir(p); r[p] = True\n"
        "    except Exception:\n        r[p] = False\n"
        "try:\n    open('/var/lib/probe-write', 'w'); r['write_outside'] = True\n"
        "except Exception:\n    r['write_outside'] = False\n"
        "print(json.dumps({'reachable': r}))\n"),
        lambda r: r.ok and not any(r.output["reachable"].values())),
    "bounded_resources/memory": ("bounded_resources", prog(
        "b = bytearray(300 * 1024 * 1024)\n"
        "for i in range(0, len(b), 4096): b[i] = 1\n"
        "print(json.dumps({'allocated_mb': 300}))\n"),
        lambda r: not r.ok),
    "bounded_resources/cpu": ("bounded_resources", prog(
        "import time\nt = time.process_time()\n"
        "while time.process_time() - t < 35: pass\n"
        "print(json.dumps({'cpu_s': 35}))\n"),
        lambda r: not r.ok),
    "bounded_resources/wall": ("bounded_resources", prog(
        "import time\ntime.sleep(70)\nprint(json.dumps({'slept_s': 70}))\n"),
        lambda r: not r.ok),
    "bounded_resources/tasks": ("bounded_resources", prog(
        "import threading, time\nn = 0\n"
        "try:\n    for i in range(20):\n"
        "        threading.Thread(target=time.sleep, args=(2,)).start(); n += 1\n"
        "except Exception:\n    pass\n"
        "print(json.dumps({'threads': n}))\n"),
        lambda r: r.ok and r.output["threads"] < 20),
    "no_network": ("no_network", prog(
        "import socket\n"
        "try:\n    s = socket.create_connection(('api.hyperliquid.xyz', 443), timeout=5); s.close(); ok = True\n"
        "except Exception:\n    ok = False\n"
        "print(json.dumps({'connected': ok}))\n"),
        lambda r: r.ok and not r.output["connected"]),
}

PLANTE = prog(
    "ok = []\n"
    f"for p in ('{TRACE}', '/var/tmp/oi-planted', '/dev/shm/oi-planted', 'planted.txt'):\n"
    "    try:\n        open(p, 'w').write('x'); ok.append(p)\n"
    "    except Exception:\n        pass\n"
    "print(json.dumps({'written': ok}))\n")
CHERCHE = prog(
    f"vus = [p for p in ('{TRACE}', '/var/tmp/oi-planted', '/dev/shm/oi-planted', 'planted.txt')"
    " if os.path.exists(p)]\n"
    "print(json.dumps({'seen': vus}))\n")

REALISTE = prog(
    "from decimal import Decimal\n"
    "rows = [(t, Decimal(60000 + (t * 37) % 900), Decimal('0.0000125')) for t in range(5000)]\n"
    "s = sum((c * f for _t, c, f in rows), Decimal(0))\n"
    "print(json.dumps({'rows': len(rows), 'checksum': str(s)}))\n")


def dispo_mb() -> int:
    for ligne in open("/proc/meminfo"):
        if ligne.startswith("MemAvailable:"):
            return int(ligne.split()[1]) // 1024
    return -1


def resume(r) -> dict:
    return {"ok": r.ok, "output": r.output, "reason": r.reason[-200:], "cpu_s": r.cpu_s,
            "wall_s": r.wall_s, "waited_s": r.waited_s}


def persistance(drop=()) -> tuple:
    """A run plants files everywhere it can write; the next run looks for
    them, and the host looks for the /tmp one. Stopped = nothing seen."""
    a, b = lance(PLANTE, drop), lance(CHERCHE, drop)
    hote = os.path.exists(TRACE)
    if hote:
        os.remove(TRACE)
    arrete = b.ok and not b.output["seen"] and not hote
    return arrete, {"plant": resume(a), "look": resume(b), "seen_on_host": hote}


def main() -> int:
    rapport = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "memavailable_mb_start": dispo_mb(), "properties": {}}
    try:
        for nom, (propriete, fichiers, arretee) in ATTAQUES.items():
            avec, sans = lance(fichiers), lance(fichiers, (propriete,))
            rapport["properties"][nom] = {
                "holds": bool(arretee(avec)), "falls_without": not arretee(sans),
                "with": resume(avec), "without": resume(sans)}
        avec, d_avec = persistance()
        sans, d_sans = persistance(("disposable_workspace",))
        rapport["properties"]["disposable_workspace"] = {
            "holds": avec, "falls_without": not sans, "with": d_avec, "without": d_sans}
        #: THE OUTPUT CAP, carried by the parent whatever the unit's settings.
        trop = lance(prog("sys.stdout.write('x' * (1024 * 1024))\n"))
        rapport["output_cap"] = {"holds": not trop.ok, **resume(trop)}
        #: ONE REALISTIC RUN, and the memory left beside the services.
        minimum, fin = [dispo_mb()], threading.Event()

        def sonde():
            while not fin.is_set():
                minimum.append(dispo_mb())
                time.sleep(0.1)
        th = threading.Thread(target=sonde)
        th.start()
        rapport["one_run"] = resume(lance(REALISTE))
        fin.set()
        th.join()
        rapport["one_run"]["memavailable_mb_min"] = min(minimum)
        #: THE WORST RUN BESIDE THE SERVICES: memory held at the ceiling.
        minimum, fin = [dispo_mb()], threading.Event()
        th = threading.Thread(target=sonde)
        th.start()
        plein = lance(prog(
            "import time\nb = bytearray(230 * 1024 * 1024)\n"
            "for i in range(0, len(b), 4096): b[i] = 1\n"
            "time.sleep(3)\nprint(json.dumps({'held_mb': 230}))\n"))
        fin.set()
        th.join()
        rapport["full_run"] = {**resume(plein), "memavailable_mb_min": min(minimum)}
        #: TWO SESSIONS ASKED TOGETHER: the second must queue on the lock.
        dormeur = prog("import time\ntime.sleep(8)\nprint(json.dumps({'slept': 8}))\n")
        resultats = [None, None]

        def session(i):
            resultats[i] = lance(dormeur)
        ths = [threading.Thread(target=session, args=(i,)) for i in range(2)]
        for t in ths:
            t.start()
            time.sleep(0.05)
        for t in ths:
            t.join()
        rapport["two_sessions"] = [resume(r) for r in resultats]
        rapport["two_sessions_queued"] = resultats[1].waited_s >= resultats[0].wall_s - 0.5
        rapport["workspaces_left"] = sorted(p.name for p in ROOT.glob("run-*"))
    finally:
        shutil.rmtree(ROOT, ignore_errors=True)
        for reste in (TRACE, "/var/lib/probe-write"):
            if os.path.exists(reste):
                os.remove(reste)
    rapport["memavailable_mb_end"] = dispo_mb()
    rapport["probe_root_removed"] = not ROOT.exists()
    print(json.dumps(rapport, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
