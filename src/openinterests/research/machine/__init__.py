"""MACHINE V2 HARNESS — the plumbing built once, never per experiment.

Spec: `docs/MACHINE-V2.md` (FROZEN, sha256 49e884e2…, freeze commit
1fe00b3). This package implements the pieces §7 points 4 and 5 deferred to
the execution mandate, and nothing else:

  - `stress`        the S2 battery (K-S2a..e + non-killing diagnostics);
  - `registry`      `docs/machine/REGISTRY.jsonl` append-only tooling,
                    schema validation, legal state-machine transitions;
  - `control_tower` the Control Tower view, regenerated from the JSONL.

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
