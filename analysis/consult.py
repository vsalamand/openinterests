#!/usr/bin/env python3
"""Ad-hoc panel consultation — every voice answers one question document.

The product panels hunt defects against fixed lenses; this runner asks
the SAME voices an open strategy/design question when the reader wants
the panel's opinion on a decision (first use 2026-08-09, Vincent: "je
pense que swing et intraday sont trop similaires mais j'aimerais l'avis
des experts du trading"). Read-only: answers go to stdout (the probe job
log) — a consultation is an input to a decision, never an artefact of
record. The question document ships in analysis/consultations/ so what
was asked is versioned alongside what was decided.

Runs on the VPS where the vendor keys live:

    set -a; . ./.env; set +a
    PYTHONPATH=src ./.venv/bin/python analysis/consult.py \
        --context analysis/consultations/<date>-<topic>.md
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

CONSULT_PROMPT = (
    "Tu es consulté comme EXPERT DU TRADING par une équipe qui construit "
    "un système de briefs de marché mesuré par cartes falsifiables. Le "
    "document utilisateur contient tout le contexte puis des questions "
    "numérotées. Réponds en FRANÇAIS, en trader d'expérience : position "
    "tranchée d'abord, arguments ensuite, une recommandation actionnable "
    "par question, 400 mots max. Ne récite pas le contexte. Pas de langue "
    "de bois, pas de 'ça dépend' sans dire de quoi. Si une conclusion "
    "dérange (tuer un produit, changer sa nature), écris-la quand même."
)


def run_consult(context_path: Path, env: dict, reviewers_fn=None,
                out=print) -> int:
    from panel import reviewers as default_reviewers
    voices = (reviewers_fn or default_reviewers)(env)
    doc = context_path.read_text(encoding="utf-8")
    out(f"# Consultation — {context_path.name}\n")
    ok = 0
    for label, call in voices:
        out(f"\n## {label}\n")
        try:
            out(call(CONSULT_PROMPT, doc).strip())
            ok += 1
        except Exception as e:  # noqa: BLE001 — one dead voice never blocks the rest
            out(f"(voice failed: {type(e).__name__}: {e})")
    out(f"\n---\n{ok}/{len(voices)} voices answered.")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--context", required=True,
                    help="markdown file: context + numbered questions")
    args = ap.parse_args(argv)
    return run_consult(Path(args.context), dict(os.environ))


if __name__ == "__main__":
    raise SystemExit(main())
