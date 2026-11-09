# MVP 2 · tranche 3 — sandbox feasibility (2026-09-28)

The first delivery the mandate requires (§11): the sandbox of §6, with its
ceilings, measured on the VPS beside the running services, under one run
and under two sessions asked together.

**Verdict: the ceilings hold beside the services.** No gap to report; the
tranche continues.

## How it was measured

- **An ephemeral measurement, not a deployment.** The module
  (`src/openinterests/specialists/sandbox.py`) and the probe
  (`scripts/machine/sandbox_probe.py`) were copied to `/tmp` on the VPS and
  run as root with the system Python 3.12. No service, unit file, checkout,
  environment file or agent store was touched; the probe removed its root
  directory, its trace files and its transient units (checked after: no
  `oi-sandbox*` unit, no `/var/lib/oi-sandbox*`). The approval, admin and
  dashboard services stayed active throughout.
- **One attack per property, run with the property and then without it.**
  Each must be stopped, then succeed: the property is shown to be what
  stops it. The secret attack reports only whether a file was readable,
  never its content.
- The same attacks run as a test that executes only as root on a host with
  `systemd-run` and `/etc/openinterests` (skipped elsewhere): 18 passed on
  the VPS from a throwaway copy and virtualenv, both removed.

Raw report: [`t3/sandbox-probe-2026-09-28.json`](t3/sandbox-probe-2026-09-28.json).

## The mechanism

One run is one transient systemd service (`systemd-run --wait --pipe`),
started as root and confined by the unit's own settings; the VPS has
systemd 255 and cgroups v2, and AppArmor forbids unprivileged user
namespaces, so no rootless tool is used. The parent writes the inputs into
a fresh workspace, reads at most 256 KiB of JSON on stdout, and destroys
the workspace. A lock file serialises runs: a second session queues, and is
refused after 300 s of waiting.

## Properties, attack, result (pass started 2026-09-28 11:15 UTC)

| property (§6) | attack | with the property | without it |
|---|---|---|---|
| 1 · no secret | read `/etc/openinterests/approval.env`; list the environment; see other processes | unreadable; environment `LC_CTYPE` only; unprivileged dynamic uid; no other process visible | readable as root; systemd variables; 107 processes visible |
| 2 · no product state | read `deploy/update.sh` in the checkout; list the approval, agents and paper stores; write outside the workspace | nothing reachable, nothing written | the checkout is readable |
| 3 · disposable workspace | a run plants files in `/tmp`, `/var/tmp`, `/dev/shm` and its workspace; the next run looks for them | nothing seen by the next run nor by the host | the planted file is seen by the next run |
| 4 · memory 256 MB | allocate 300 MB | killed (`oom-kill`) | completes |
| 4 · CPU 30 s | 35 s of CPU | killed at 30.2 s | completes at 35.1 s |
| 4 · wall 60 s | sleep 70 s | stopped at 60.2 s (`timeout`) | completes at 70.2 s |
| 4 · tasks | start 20 threads | 7 started | 20 started |
| 4 · output | 1 MiB on stdout | refused, run killed | — (carried by the parent) |
| 5 · no network | connect to the Hyperliquid API | refused | connects |
| 6 · not loaded by the services | — | proved with the draft store, later in the tranche | |
| 7 · one boundary | — | every generated computation goes through `sandbox.run`; proved with the tools | |

Property 3's attack is also stopped by properties 1 and 2 (a dynamic user
implies a private `/tmp`; a strict read-only system forbids writes); its
own carrier is the fresh, read-only, destroyed workspace, so "without it"
means one workspace reused and writable, the design it replaces.

## Measurements beside the services

| measurement | value |
|---|---|
| memory available at start | 486 MB |
| one realistic run (5 000 rows of decimal arithmetic): wall, CPU | 0.16 s, 0.07 s |
| memory available while a run holds 230 MB | **286 MB** minimum |
| two sessions asked together: waits | 0 s, then 8.2 s (the first run's 8.2 s) |
| workspaces left after the probe | none |

A run at its memory ceiling leaves about 270 MB and the 511 MB swap to the
services, which use 10 to 16 MB each. Runs carry a low CPU and I/O weight
(20 against the default 100), so on the single core the services keep
precedence while a run spends its 30 s of CPU.

## Found on the way

- `systemd-run --wait` reports a memory peak that does not match the run
  (2 MB for 230 MB held): the module does not use it; memory is measured
  from `MemAvailable` beside the services.
- The probe's first pass showed the disposable-workspace attack stopped
  even without the property (see above); the "without" design was
  corrected before the recorded pass.
