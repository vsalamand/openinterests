#!/usr/bin/env python3
"""FREEZE the §5bis re-instantiation of M1-C1 under Machine V2 — T0.

    PYTHONPATH=src python3 scripts/freeze_m1c1_v2.py --check     # no write
    PYTHONPATH=src python3 scripts/freeze_m1c1_v2.py --write     # freeze

WHAT A FREEZE IS HERE, AND WHY IT IS A SCRIPT
---------------------------------------------
§1.1: a candidate IS the sha256 of its bundle. §5bis.6: the migration
needs a NEW T0, which is the commit that freezes the V2 bundle. §S2.6: the
S2 thresholds are "instanciés et hashés à T0, AVANT exécution".

So the bundle has to be a FILE, its hash has to be COMPUTED from that file
rather than typed next to it, and the prereg and registry lines have to
carry that computed value. A hash typed by hand beside the thing it is
supposed to identify identifies nothing. `--check` recomputes and compares;
`tests/test_m1c1_v2_freeze.py` runs it, so a bundle edited after the freeze
turns the suite red instead of quietly redefining the candidate.

WHAT §5bis LETS THIS SCRIPT WRITE, AND WHAT IT MUST NOT
-------------------------------------------------------
Written: `docs/programs/M1/M1-C1-V2-BUNDLE.json` (the bundle), one prereg
line (`kind=candidate_rule`, carrying `derived_from`), one registry line
(FROZEN, carrying the same `derived_from`).

NOT written, and refused if attempted: any change to the rules, the
parameters, the features, the expected signs, the witnesses or the sizing
(§5bis.1-3 — they are IMPORTED from the frozen module, never restated
here); any exploration or optimisation (§5bis.4 — S1 is declared consumed
by reference to `docs/v5/M1-TRIALS.jsonl`, never replayed); any reading of
an outcome (§5bis.5 — the script checks that `docs/v5/LOOKS.jsonl` holds
ZERO look for the legacy, and refuses otherwise: the legacy's first look
closes eligibility).

The legacy candidate is left EXACTLY as it is (§5bis.11: "le legacy
continue intact"). Nothing here touches its prereg line, its registry line,
its shadow, or its protocol.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.research import prereg                       # noqa: E402
from openinterests.research.exp1 import m1candidate as M1C      # noqa: E402
from openinterests.research.machine import m1_adapter as A      # noqa: E402
from openinterests.research.machine import registry as R        # noqa: E402
from openinterests.research.machine import stress               # noqa: E402

BUNDLE = REPO / "docs" / "programs" / "M1" / "M1-C1-V2-BUNDLE.json"
PREREG = REPO / "docs" / "PREREGISTRATIONS.jsonl"
LOOKS = REPO / "docs" / "v5" / "LOOKS.jsonl"
RULE_SRC = REPO / "src" / "openinterests" / "research" / "exp1" / \
    "m1candidate.py"

NAME = "M1-C1-V2"
PROGRAM = "M1"
LEGACY_NAME = "M1-C1"
LEGACY_PREREG = "experiment-3-candidate-M1C1"
LEGACY_SHA_BUNDLE = "3d029f3e7bdb1fcc"
#: The commit that fixed the rule CODE, pinned per §5bis.8. Not the current
#: HEAD: the filiation names the commit the rule was frozen at, so an
#: auditor can check out that exact source.
RULE_COMMIT = "910d302da3476c8cd6097428ad07581c8146b531"


class FreezeRefusal(Exception):
    """A freeze that would not be a §5bis migration is refused."""


def sha_rule() -> str:
    """The rule hash COMMON to both candidates (§5bis.8).

    It is the sha256 of `m1candidate.py` — THE one implementation both
    the legacy and the migrated candidate import (invariant 2). That is
    what makes "règles strictement identiques" (§5bis.1) checkable rather
    than asserted: the two candidates do not have equivalent rules, they
    have the SAME BYTES, and this number is the evidence.
    """
    return hashlib.sha256(RULE_SRC.read_bytes()).hexdigest()[:16]


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


def build_bundle() -> dict:
    """The frozen bundle — rules, parameters, witnesses, expected signs,
    sizing, and the instantiated gates. Everything mechanical is IMPORTED
    from the frozen modules; nothing about the rule is retyped here, so
    this file cannot drift from what runs."""
    th = dict(stress.DEFAULT_THRESHOLDS)
    return {
        "name": NAME,
        "program": PROGRAM,
        "protocol": "docs/MACHINE-V2.md R3 (sha256 803924b7…), §5bis",
        # §5bis.8. `candidate` names the legacy's PREREG ENTRY, because
        # that is the append-only record a filiation can be resolved
        # against — `prereg._check_filiation` looks it up in the file and
        # refuses a name that points at nothing. The registry knows the
        # same candidate as "M1-C1"; both names are recorded below so an
        # auditor never has to guess which domain a name belongs to.
        "derived_from": {
            "candidate": LEGACY_PREREG,
            "sha_bundle_legacy": LEGACY_SHA_BUNDLE,
            "sha_rule": sha_rule(),
            "commit": RULE_COMMIT,
        },
        "legacy_names": {"prereg_entry": LEGACY_PREREG,
                         "registry_candidate": LEGACY_NAME},
        # §5bis.1-3 — IMPORTED, never restated. A bundle that retyped the
        # parameters could differ from the code by a digit and still hash
        # to something plausible.
        "rules": {
            "source": "src/openinterests/research/exp1/m1candidate.py",
            "sha256_full": hashlib.sha256(RULE_SRC.read_bytes()).hexdigest(),
            "entry": "signal(cs, i) — branche A évaluée avant B, une "
                     "position par coin",
            "exit": f"hold fixe {M1C.HOLD_BARS} barres 4h, AUCUN ordre stop",
            "sizing": f"1R = {M1C.ATR_MULT_SIZING} x ATR14, dénominateur de "
                      "sizing UNIQUEMENT",
        },
        "parameters": {
            "A_OI_WIN": M1C.A_OI_WIN, "A_OI_DD": M1C.A_OI_DD,
            "A_PX_DD": M1C.A_PX_DD, "A_FUND_MAX": M1C.A_FUND_MAX,
            "B_OI_WIN": M1C.B_OI_WIN, "B_OI_FRAC": M1C.B_OI_FRAC,
            "B_FUND_PCTILE": M1C.B_FUND_PCTILE, "B_PX_UP": M1C.B_PX_UP,
            "B_PX_WIN": M1C.B_PX_WIN, "HOLD_BARS": M1C.HOLD_BARS,
            "ATR_MULT_SIZING": M1C.ATR_MULT_SIZING,
        },
        # §5bis.3 — "signes attendus IDENTIQUES". These two are copied
        # VERBATIM from the legacy prereg line's `axes`, and this dict is
        # what goes into the migration's own `axes`: adding a key would
        # make the migrated candidate declare something the legacy did
        # not, which is a different candidate.
        "expected_signs": {
            "branchA_long_after_purge": "+",
            "branchB_short_into_crowding": "+",
        },
        "portfolio_sign": "R_an > 0 en forward strictement post-T0",
        "witnesses": {
            "twin_price_only": "même déclencheur SANS features OI/funding "
                               "(union drawdown -10% -> long, rally +10% -> "
                               "short) — `m1_adapter.twin_signal`",
            "t_bh": "panier long quasi-continu sur l'univers PIT, hold 60 "
                    "barres roulant — `m1_adapter._tbh_signal`",
            "parity_published": A.PARITY_TARGET,
            "parity_note": "les deux témoins n'ont jamais existé en code ; "
                           "leur ré-expression est vérifiée contre les "
                           "Calmar_robuste publiés de l'exploration legacy "
                           "AVANT tout usage (m1_adapter.assert_parity)",
        },
        # §S1.5 / §3: the gate TEMPLATES, instantiated at T0. None is
        # loosened; §3 would require a written justification in the prereg
        # for that, and there is none because there is none.
        "gates": {
            "S2": {
                "thresholds": th,
                "thresholds_sha": stress.thresholds_sha(th),
                "placebo_spec": A.PLACEBO_SPEC,
                "non_perturbable": A.NON_PERTURBABLE,
                "perturbable": sorted(A.FROZEN_PARAMS),
                "window": list(A.WINDOW),
                "forbidden_windows": {
                    "holdout2": list(A.HOLDOUT2),
                    "legacy_forward_from": A.T0_LEGACY,
                },
            },
            "S3": {
                "parity_days": 14, "min_signals": 5,
                "clean_days_after_last_infra_fix": 7,
                "extension_step_days": 7, "cap_weeks": 6,
                "v52_preconditions": "7 j testnet sans intervention "
                                     "(concurrent) ; pre-live gate haché : "
                                     "retrait refusé par l'agent wallet, "
                                     "UNKNOWN reconstruit, redémarrage VPS "
                                     "avec position ouverte",
                "paper_performance": "SCELLÉE — jamais lue, jamais "
                                     "rapportée",
                "clock_starts": "au T0 du candidat migré ; les jours de "
                                "parité accumulés par la voie legacy ne "
                                "sont PAS comptés (lecture conservatrice, "
                                "aucun assouplissement demandé)",
            },
            "S4": {
                "C_micro": "re-dérivé au GO (§S4.8), non fixé ici",
                "max_loss_pct_of_C_micro": 25,
                "kills": {
                    "dd": "> 25 % de C_micro = hard stop",
                    "tracking": "|R_modélisé − R_réalisé| > 0.10R médian "
                                "sur >= 30 fills sans cause d'infra "
                                "corrigée",
                    "ops": "incident non résolu en 72 h -> flat + BLOCK",
                },
                "intermediate_looks": "k=1,2 à N >= 20k ET T >= 3k semaines "
                                      "— KILL (hi90(SR) < 0) ou CONTINUE, "
                                      "JAMAIS promouvoir",
                "exit_look": "N >= 60 ET T >= 9 semaines",
                "terminal": "T = 26 semaines, calendaire pur ; N seul ne "
                            "le déclenche jamais",
                "promotion": "LB_{1−0.05/M}(R_an) > 0, M = candidats entrés "
                             "en S4 depuis l'origine à la date du regard, "
                             "ET les deux témoins battus (SR, marge 0.10), "
                             "ET tracking vert, ET données strictement "
                             "post-T0 live",
                "promotion_points": 1,
            },
        },
        # §5bis.9 and §5bis.11-12, recorded in the bundle so no future
        # reader has to reconstruct them from the clause.
        "migration_terms": {
            "counts_in_throttle": False,
            "counts_in_selection_denominator": True,
            "counts_in_M_at_S4_entry": True,
            "counts_as_programme_attempt": "2e et DERNIER gel du budget S1 "
                                           "(§S2.10 : un KILL au crash-test "
                                           "tue le PROGRAMME M1)",
            "s1_consumed_by_reference": "docs/v5/M1-TRIALS.jsonl — jamais "
                                        "rejoué",
            "no_simultaneous_live": "tant que le migré est en S4/S5, le "
                                    "gate GO du legacy n'ouvre aucun "
                                    "capital (§5bis.11)",
            "no_decision_crosses": "un KILL du migré n'arrête pas le "
                                   "legacy, une réfutation du legacy "
                                   "n'arrête pas le migré ; seule circule "
                                   "de l'information (§5bis.12)",
            "correlated_evidence": "les lectures legacy et migré sont des "
                                   "preuves CORRÉLÉES (§6.7), jamais deux "
                                   "preuves indépendantes",
        },
    }


def sha_bundle(bundle: dict) -> str:
    """§1.1 — the candidate IS this number.

    Computed over the bundle WITHOUT its own hash field, canonical JSON,
    sorted keys: the same bytes always give the same identity, and the
    file can be re-hashed by anyone from the committed content.
    """
    return hashlib.sha256(
        _canonical({k: v for k, v in bundle.items()
                    if k != "sha_bundle"})).hexdigest()[:16]


def refuse_unless_eligible() -> None:
    """§5bis eligibility, checked against the sources — never assumed."""
    if not LOOKS.exists():
        raise FreezeRefusal(f"{LOOKS} absent — l'éligibilité §5bis.5 se "
                            "vérifie sur ce fichier, pas sur une croyance")
    looks = [json.loads(x) for x in LOOKS.read_text().splitlines() if x.strip()]
    # ALLOWLIST, NOT A KEYWORD SEARCH. "Does this look mention M1?" is the
    # wrong question: a look kind nobody anticipated would answer "no" and
    # let the freeze through. So the kinds KNOWN to belong to Exp1/Exp2 are
    # named, and anything else stops the freeze — including a future M1
    # look under a name this script has never seen. §5bis.5 is the
    # condition whose failure mode is a candidate chosen on outcomes; it
    # gets the conservative reading.
    known_non_m1 = {"issue_eval", "issue_eval_exp2"}
    unknown = [x for x in looks if x.get("kind") not in known_non_m1]
    if unknown:
        raise FreezeRefusal(
            f"{len(unknown)} regard(s) de kind non reconnu dans "
            f"{LOOKS.name} : {sorted({str(x.get('kind')) for x in unknown})}. "
            "§5bis.5 exige ZÉRO regard journalisé pour le legacy à la date "
            "du nouveau T0, et son PREMIER regard clôt l'éligibilité. Un "
            "kind inconnu ne peut pas être déclaré non-M1 par défaut : "
            "vérifier à la main, ou l'éligibilité est close")
    entries = prereg.load(PREREG)
    if any(e.get("tampered") for e in entries):
        raise FreezeRefusal(
            "le registre de pré-enregistrement porte une entrée ALTÉRÉE — "
            "geler par-dessus reviendrait à dater une règle sur un "
            "registre dont l'horodatage ne vaut plus rien")
    legacy = next((e for e in entries if e.get("name") == LEGACY_PREREG),
                  None)
    if legacy is None:
        raise FreezeRefusal(
            f"« {LEGACY_PREREG} » introuvable au registre — il n'y a rien à "
            "migrer")
    if LEGACY_PREREG not in {e.get("name")
                             for e in prereg.open_candidates(entries)}:
        raise FreezeRefusal(
            f"« {LEGACY_PREREG} » est CLOS — §5bis ne migre qu'un candidat "
            "VIVANT sous son protocole propre")
    if prereg.migrations_of(entries, LEGACY_PREREG):
        raise FreezeRefusal(
            "une ré-instanciation existe déjà — §5bis n'en autorise QU'UNE")


def head_commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO,
                          capture_output=True, text=True,
                          check=True).stdout.strip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true",
                   help="recompute and compare; never writes")
    g.add_argument("--bundle", action="store_true",
                   help="write the bundle file ONLY — step 1 of the freeze")
    g.add_argument("--write", action="store_true",
                   help="append the prereg and registry lines — step 2")
    ap.add_argument("--ts", default=None,
                    help="T0 timestamp (ISO 8601 Z); required with --write")
    a = ap.parse_args(argv)

    bundle = build_bundle()
    sha = sha_bundle(bundle)
    bundle["sha_bundle"] = sha

    if a.check:
        if not BUNDLE.exists():
            print(f"ABSENT — {BUNDLE.relative_to(REPO)} n'existe pas ; le "
                  "gel n'a pas eu lieu")
            return 1
        have = json.loads(BUNDLE.read_text(encoding="utf-8"))
        recomputed = sha_bundle(have)
        ok = have.get("sha_bundle") == recomputed == sha
        print(f"bundle committé : {have.get('sha_bundle')}\n"
              f"recalculé       : {recomputed}\n"
              f"depuis le code  : {sha}")
        if not ok:
            print("\nÉCART — le bundle ne hashe plus à son identité. §1.1 : "
                  "toute modification est un candidat NEUF, avec son propre "
                  "T0 et sa preuve antérieure annulée. Ne pas réécrire le "
                  "hash : ouvrir un nouveau candidat, ou annuler la "
                  "modification.")
            return 1
        print("\nOK — le candidat gelé est exactement ce que le code décrit")
        return 0

    if a.bundle:
        BUNDLE.parent.mkdir(parents=True, exist_ok=True)
        BUNDLE.write_text(
            json.dumps(bundle, indent=2, sort_keys=True, ensure_ascii=False)
            + "\n", encoding="utf-8")
        print(f"BUNDLE écrit — {BUNDLE.relative_to(REPO)}, sha_bundle {sha}")
        print("Étape 1/2. COMMITTER ce fichier, puis --write : le T0 est le "
              "commit qui CONTIENT le bundle (§5bis.6), jamais son parent.")
        return 0

    if not a.ts:
        raise SystemExit("--write exige --ts (l'horodatage T0, ISO 8601 Z)")
    if not BUNDLE.exists():
        raise SystemExit("le bundle n'existe pas — lancer --bundle, le "
                         "committer, puis --write")
    committed = json.loads(BUNDLE.read_text(encoding="utf-8"))
    if committed.get("sha_bundle") != sha or sha_bundle(committed) != sha:
        raise SystemExit(
            f"le bundle committé ({committed.get('sha_bundle')}) ne "
            f"correspond pas au code ({sha}) — refuser plutôt qu'inscrire "
            "une identité qui ne désigne pas ce qui tournera")
    dirty = subprocess.run(["git", "status", "--porcelain", "--",
                            str(BUNDLE.relative_to(REPO))], cwd=REPO,
                           capture_output=True, text=True,
                           check=True).stdout.strip()
    if dirty:
        # THE T0 IS THE COMMIT THAT CONTAINS THE BUNDLE (§5bis.6). Writing
        # the prereg line while the bundle is still uncommitted would pin
        # T0 to a commit in which the frozen candidate does not exist —
        # an auditor checking out that commit would find nothing to check.
        raise SystemExit(
            "le bundle n'est pas committé — le T0 doit être le commit qui "
            "le CONTIENT (§5bis.6). Committer d'abord, relancer ensuite")
    refuse_unless_eligible()
    commit = head_commit()

    filiation = dict(bundle["derived_from"])
    prereg.register(
        PREREG, name="machine-v2-M1C1-migration", kind=prereg.CANDIDATE,
        ts=a.ts, fixed_by=commit, derived_from=filiation,
        axes=bundle["expected_signs"],
        hypothesis=(
            f"Ré-instanciation §5bis de {LEGACY_NAME} sous Machine V2 R3, "
            f"candidat {NAME} (sha_bundle {sha}). Règles, paramètres, "
            "features, signes attendus, témoins et sizing STRICTEMENT "
            f"IDENTIQUES au legacy — même implémentation importée "
            f"(m1candidate.py, sha_rule {filiation['sha_rule']}, commit "
            f"{RULE_COMMIT[:7]}), aucune exploration, aucune optimisation. "
            "Seuls sont nouveaux : le T0, l'instanciation des gates "
            "S2/S3/S4, C_micro (re-dérivé au GO) et la version de "
            "protocole. S1 déclaré CONSOMMÉ par référence à "
            "docs/v5/M1-TRIALS.jsonl, jamais rejoué. Crash-test S2 "
            "KILL-ONLY sur les seules fenêtres brûlées par l'exploration "
            "legacy ; survivre n'y est jamais un argument de promotion. "
            "Signe attendu : R_an > 0 en forward strictement post-T0. "
            "Ne consomme PAS le quota mensuel de gels (§5bis) ; compte "
            "dans le dénominateur de sélection, dans M à l'entrée en S4, "
            "et comme 2e et DERNIER gel du budget S1 de M1 — un KILL au "
            "crash-test tue le PROGRAMME (§S2.10)."),
        threshold=bundle["gates"],
        population=(
            "Univers point-in-time top-25 intersecté aux 20 symboles "
            "Binance déclarés ; crash-test S2 sur la fenêtre d'exploration "
            f"legacy {list(A.WINDOW)} UNIQUEMENT. Confirmation strictement "
            "> T0 du migré, sur l'archive forward HL."),
        exclusions=(
            "Holdout-2 (scellé) ; la fenêtre [T0 legacy, T0 migré) — "
            "forward SCELLÉ du legacy, INTERDITE au migré (§5bis.7) ; tout "
            "forward antérieur au nouveau T0 pour promouvoir ; toute "
            "retouche post-T0 (= candidat neuf, retour S2) ; toute "
            "promotion sur historique ; toute exploration ou optimisation "
            "supplémentaire ; deux expositions live simultanées du "
            "programme M1 (§5bis.11)"),
        metric=(
            "série journalière de portefeuille, bootstrap stationnaire "
            f"L={A.L_BLOCK}, fill pessimiste ; Calmar_robuste (déf. M1 "
            "§4.3) pour S2 ; SR marge 0.10 pour les témoins en forward ; "
            "quantile 1−0.05/M du bootstrap de R_an au point unique de "
            "promotion"))

    R.append({
        "ts": a.ts, "program": PROGRAM, "candidate": NAME,
        "stage": "S_FROZEN", "event": "stage_enter", "commit": commit,
        "sha_bundle": sha, "capital_engaged_usd": 0,
        "capital_max_loss_usd": 0, "outcomes": "visible",
        "derived_from": filiation,
        "next_gate": ("S2 crash-test KILL-ONLY (K-S2a..e), seuils hashés "
                      f"{bundle['gates']['S2']['thresholds_sha'][:16]} ; "
                      "fenêtre d'exploration legacy uniquement ; PASS = "
                      "aucun kill déclenché, et n'est JAMAIS un argument "
                      "de promotion"),
        "next_gate_earliest": a.ts[:10],
        "status": "FROZEN", "owner_action": None,
        "note": ("ré-instanciation §5bis de M1-C1 (legacy VIVANT, intact, "
                 "zéro regard forward au T0) — hors throttle §5, comptée "
                 "partout ailleurs ; 2e et dernier gel du budget S1 de M1")})
    print(f"GELÉ — {NAME}, sha_bundle {sha}, T0 {a.ts}, commit {commit[:7]}")
    print(f"       seuils S2 hashés {bundle['gates']['S2']['thresholds_sha']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
