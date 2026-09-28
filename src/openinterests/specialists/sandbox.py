"""THE SANDBOX — the one boundary for all generated code (mandate MVP 2 T3 §6).

Draft families and `examine` computations run here, and nowhere else. One
run is one transient systemd service, started by `systemd-run` as root and
confined by the unit's own properties; the parent writes the inputs into a
fresh workspace, reads a size-capped result on stdout, and destroys the
workspace. The seven required properties, each carried by named settings:

1. NO SECRET — a dynamic unprivileged user; the environment emptied by
   `env -i` and Python in isolated mode; `/etc/openinterests` inaccessible;
   the services' processes invisible in `/proc`.
2. NO PRODUCT STATE — `/var/lib/openinterests` (journals, approval registry,
   agent store) and `/root` (the checkout, `deploy/`) inaccessible; the
   system read-only; data arrives by copy into the workspace.
3. DISPOSABLE WORKSPACE — a fresh directory per run, read-only to the run,
   destroyed after, with a private `/tmp`; the only return is stdout,
   capped. Nothing a run leaves is seen by the next one. (The dynamic user
   of property 1 implies a private `/tmp` too, and property 2 a read-only
   system; the fresh, read-only, destroyed workspace is what this property
   adds.)
4. BOUNDED RESOURCES — memory 256 MB without swap, 30 s of CPU, 60 s of
   wall time, a handful of tasks, a capped output, a low CPU and I/O weight
   so the services keep precedence; one sandbox at a time.
5. NO NETWORK — a private, empty network namespace, and only local sockets.
6. NOT LOADED BY THE SERVICES — drafts live outside the import path; this
   module never imports them (proved elsewhere, with the registry).
7. ONE BOUNDARY — every generated computation goes through `run`.

The VPS runs systemd 255 with cgroups v2 as root (checked read-only on
2026-09-28); AppArmor forbids unprivileged user namespaces, so the
confinement is the service manager's, not a rootless tool's.
"""
from __future__ import annotations

import fcntl
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path("/var/lib/oi-sandbox")
LOCK = ROOT / ".lock"
PYTHON = "/usr/bin/python3"

#: THE CEILINGS FOR THIS VPS (mandate §6.4): one core, 961 MB, ~490 MB free
#: beside the services on 2026-09-28.
MEMORY = "256M"
CPU_S = 30
WALL_S = 60
TASKS = 8
OUTPUT_BYTES = 256 * 1024
QUEUE_S = 300
#: Tests only: the one directory reused, writable and kept, when the
#: disposable workspace is removed to prove it is what stops persistence.
KEPT = "kept"

#: The settings that carry each property. A test removes one property at a
#: time and proves the attack it stops then succeeds.
PROPERTIES = {
    "no_secret": ["DynamicUser=yes", "InaccessiblePaths=/etc/openinterests",
                  "NoNewPrivileges=yes", "ProtectProc=invisible"],
    "no_product_state": ["InaccessiblePaths=/var/lib/openinterests",
                         "InaccessiblePaths=/root", "ProtectHome=yes",
                         "ProtectSystem=strict"],
    "disposable_workspace": ["PrivateTmp=yes", "RemoveIPC=yes", "LimitFSIZE=16M"],
    "bounded_resources": [f"MemoryMax={MEMORY}", "MemorySwapMax=0",
                          f"LimitCPU={CPU_S}", f"RuntimeMaxSec={WALL_S}",
                          f"TasksMax={TASKS}", "CPUWeight=20", "IOWeight=20"],
    "no_network": ["PrivateNetwork=yes", "RestrictAddressFamilies=AF_UNIX",
                   "IPAddressDeny=any"],
}


class SandboxRefused(Exception):
    """A run that did not complete within the boundary; the reason is named."""


@dataclass
class Result:
    ok: bool
    output: object = None
    reason: str = ""
    cpu_s: float = None
    wall_s: float = 0.0
    waited_s: float = 0.0
    unit: str = ""
    raw: dict = field(default_factory=dict)


def command(workspace: Path, unit: str, entry: str = "main.py", *, drop=()) -> list:
    """The `systemd-run` argv of one run. `drop` removes properties: tests
    only, to prove each one is what stops its attack."""
    reglages = []
    for nom, valeurs in PROPERTIES.items():
        if nom not in drop:
            reglages += valeurs
    argv = ["systemd-run", "--wait", "--pipe", "--collect",
            f"--unit={unit}", "--service-type=exec",
            f"--working-directory={workspace}"]
    if "disposable_workspace" in drop:
        #: The naive design this property replaces: one workspace, writable.
        reglages.append(f"ReadWritePaths={workspace}")
    for r in reglages:
        argv += ["-p", r]
    #: THE ENVIRONMENT IS EMPTIED: nothing of the parent's reaches the run.
    vide = [] if "no_secret" in drop else ["/usr/bin/env", "-i"]
    return argv + vide + [PYTHON, "-I", "-B", str(workspace / entry)]


def _workspace(files: dict, root: Path, disposable: bool = True) -> Path:
    root.mkdir(mode=0o711, exist_ok=True)
    os.chmod(root, 0o711)
    if disposable:
        ws = Path(tempfile.mkdtemp(prefix="run-", dir=root))
        os.chmod(ws, 0o755)
    else:
        ws = root / KEPT
        ws.mkdir(exist_ok=True)
        os.chmod(ws, 0o777)
    for nom, contenu in files.items():
        chemin = ws / nom
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_bytes(contenu if isinstance(contenu, bytes) else contenu.encode())
        os.chmod(chemin, 0o644)
    return ws


def _bilan(stderr: str) -> tuple:
    """`(summary, rest)`: the lines `systemd-run --wait` prints once the unit
    ended (result, CPU time consumed, memory peak), and everything else."""
    bilan, reste = {}, []
    for ligne in stderr.splitlines():
        cle, _, valeur = ligne.partition(": ")
        if cle in ("Finished with result", "Main processes terminated with",
                   "Service runtime", "CPU time consumed", "Memory peak",
                   "Memory swap peak", "Running as unit"):
            bilan[cle] = valeur.strip()
        else:
            reste.append(ligne)
    return bilan, "\n".join(reste)


def _secondes(texte):
    total = 0.0
    for morceau in (texte or "").split():
        for suffixe, facteur in (("min", 60), ("ms", 0.001), ("us", 1e-6), ("s", 1)):
            if morceau.endswith(suffixe):
                try:
                    total += float(morceau[: -len(suffixe)]) * facteur
                except ValueError:
                    return None
                break
    return total if texte else None


def _vider(flux, queue: list, garde: int = 64 * 1024) -> None:
    for morceau in iter(lambda: flux.read(4096), b""):
        queue.append(morceau)
        while sum(map(len, queue)) > garde and len(queue) > 1:
            queue.pop(0)


def _tuer(unit: str, proc) -> None:
    """Stop a run at once: the unit through the service manager, and the
    client process that waits on it."""
    try:
        subprocess.run(["systemctl", "kill", "--signal=SIGKILL", unit],
                       capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass
    proc.kill()


def run(files: dict, entry: str = "main.py", *, drop=(), root: Path = ROOT,
        queue_s: float = QUEUE_S, output_bytes: int = OUTPUT_BYTES) -> Result:
    """Run `entry` among `files` inside the boundary; one run at a time.

    Returns a `Result`; its `output` is the JSON the run printed on stdout.
    A run that exceeds a ceiling, prints too much, or prints no JSON is a
    refusal with its reason, never a partial result."""
    debut_attente = time.monotonic()
    jetable = "disposable_workspace" not in drop
    root.mkdir(mode=0o711, exist_ok=True)
    with open(root / LOCK.name, "a") as verrou:
        #: ONE SANDBOX AT A TIME: a second session queues here.
        while True:
            try:
                fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() - debut_attente > queue_s:
                    return Result(False, reason="the sandbox stayed busy too long")
                time.sleep(0.2)
        attente = time.monotonic() - debut_attente
        ws = _workspace(files, root, jetable)
        unit = f"oi-sandbox-{uuid.uuid4().hex[:12]}"
        debut = time.monotonic()
        try:
            proc = subprocess.Popen(command(ws, unit, entry, drop=drop),
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    stdin=subprocess.DEVNULL)
            #: STDERR IS DRAINED ALONGSIDE, so a chatty run never blocks the
            #: parent; only its tail is kept.
            queue = []
            lecteur = threading.Thread(target=_vider, args=(proc.stderr, queue))
            lecteur.start()
            lu = proc.stdout.read(output_bytes + 1)
            trop = len(lu) > output_bytes
            if trop:
                _tuer(unit, proc)
            proc.stdout.close()
            try:
                proc.wait(timeout=WALL_S + 30)
            except subprocess.TimeoutExpired:
                _tuer(unit, proc)
                proc.wait(timeout=30)
            lecteur.join(timeout=30)
            mesure, erreur = _bilan(b"".join(queue).decode(errors="replace"))
            erreur = erreur[-400:]
        finally:
            #: THE WORKSPACE IS DESTROYED, whatever happened.
            if jetable:
                shutil.rmtree(ws, ignore_errors=True)
        duree = time.monotonic() - debut
    commun = dict(cpu_s=_secondes(mesure.get("CPU time consumed")),
                  wall_s=round(duree, 2),
                  waited_s=round(attente, 2), unit=unit, raw=mesure)
    if trop:
        return Result(False, reason=f"output larger than {output_bytes} bytes", **commun)
    if proc.returncode != 0:
        return Result(False, reason=f"the run stopped (exit {proc.returncode}): "
                                    f"{erreur.strip() or mesure.get('Finished with result', '')}",
                          **commun)
    try:
        return Result(True, output=json.loads(lu.decode()), **commun)
    except (ValueError, UnicodeDecodeError):
        return Result(False, reason="the run printed no JSON result", **commun)
