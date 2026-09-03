"""MACHINE V2 HARNESS — the plumbing built once, never per experiment.

Spec: `docs/MACHINE-V2.md` (FROZEN at R3, sha256 803924b7…, freeze commit
857e4cb). This package implements the pieces §7 points 4, 5 and 7 deferred
to the execution mandate, and nothing else:

  - `stress`        the S2 battery (K-S2a..e + non-killing diagnostics);
  - `registry`      `docs/machine/REGISTRY.jsonl` append-only tooling,
                    schema validation, legal state-machine transitions,
                    and the §5bis filiation that gates both;
  - `control_tower` the Control Tower view, regenerated from the JSONL,
                    plus the five §1.0bis primary metrics.

Plus the V5.2 stage F execution core, added under the 2026-09-02
reconstruction mandate — a verified core, NOT a finished executor:

  - `execution`     the durable replayable journal, the five normative
                    phases, net exposure per coin, and fail-closed
                    reconciliation. No network, no key, no dependency;
  - `hl_transport`  the Hyperliquid port: three exchange outcomes that are
                    never confused, and a fourth thing that is none of them
                    ("the check could not run").

And the safety layer that #407 declared absent, added on 2026-09-03 WITHOUT
reopening the verified core — it composes above it, it does not insert into
it:

  - `safety`        the kill switch and the monitoring. The guard sits at
                    the TRANSPORT boundary, so no caller can route around
                    it; it tells risk-increasing from risk-decreasing by
                    comparing the order to the position the exchange really
                    holds, read in the same operation. Absent, unreadable or
                    torn state means ARMED;
  - `prelive`       the pre-live gate. It refuses to START when the running
                    environment does not meet the declared contract, and it
                    never calls a withdrawal "refused" without an executed
                    call and a structured refusal.

Still absent, and still required before any testnet: the deployment of an
isolated Python 3.12 tree for the gate, and the identifier-contract probe
against the real exchange. No order has ever been sent.

R2 → R3, AND WHAT IT DID NOT INVALIDATE
---------------------------------------
This package was built against R2 (sha256 49e884e2…, commit 1fe00b3). R3
changed no stage, gate, kill, threshold or budget (§2–§6 "repris à
l'identique"), so every behaviour the tests pin stayed true across the
replacement — which is why the tests never pinned the spec hash and why
nothing here was invalidated. R3 added two normative sections, and both
land in this package: §1.0bis (the five primary metrics, measured on the
append-only sources) and §5bis (legacy re-instantiation, which the
throttle must stop counting and the state machine must let in at FROZEN).
That alignment is §7.7, executed under the 2026-09-02 mandate.

WHY A PACKAGE AND NOT MORE exp1 MODULES
---------------------------------------
`research/exp1/` is a frozen, golden-pinned ENGINE for one experiment
family; the harness sits ABOVE it and must outlive it (§1.1: "versionné,
golden-pinné — jamais spécifique à une expérience"). Putting the battery
inside exp1 would make every future harness amendment a change to a
golden-pinned experiment module — exactly the coupling the spec forbids.
Nothing here imports exp1: the engine is injected by the caller
(see `stress.run_battery`).
"""
