"""LA COUCHE D'ANALYSE REJOUE, ELLE NE RECOPIE PAS.

Vincent, 2026-08-15 : *« et si tu recalcules des choses qui sont déjà
faites ? »* La règle est dans CLAUDE.md depuis le même jour — donc
encore une règle à se rappeler, et l'expérience de la journée dit que
ça ne suffit pas.

Ce test tourne dans la suite, que la revue de code exige. Il passe donc
le seul critère qui compte : **il s'exécute sans l'agent.**

Le défaut qu'il garde : `r_attribution` avait réécrit la règle de
sélection en un seuil (`sel_score >= 4`) alors que la production en
applique trois. Le chiffre publié mesurait une règle qui ne tourne pas,
et le lift annoncé à Vincent a dû être retiré dans l'heure.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

#: (constante de production, module qui la définit). Une couche
#: d'analyse qui écrit la même VALEUR en dur a recopié une décision au
#: lieu de l'importer, et les deux divergeront au premier changement.
PRODUCTION_CONSTANTS = (
    ("SELECT_MIN", "src/openinterests/intraday/detect22.py"),
    ("MIN_JUDGEABLE", "src/openinterests/intraday/detect22.py"),
    ("LIVE_POLICY", "src/openinterests/intraday/book.py"),
    ("VERSION_STOP_R", "src/openinterests/cards/ruleset.py"),
)


def _value_of(name: str, path: str):
    src = (REPO / path).read_text(encoding="utf-8")
    m = re.search(rf"^{name}\s*=\s*(.+)$", src, re.MULTILINE)
    return m.group(1).strip() if m else None


def test_the_analysis_layer_never_hardcodes_a_production_constant():
    """Une valeur recopiée est une décision dupliquée. Elle survit au
    changement de l'original, en silence, et le calcul se met à mesurer
    une règle que la production ne fait plus tourner.
    """
    offenders = []
    for name, path in PRODUCTION_CONSTANTS:
        value = _value_of(name, path)
        if value is None or not re.fullmatch(r'[-\d."\'\w]+', value):
            continue          # une expression, pas une valeur littérale
        for py in sorted((REPO / "analysis").glob("*.py")):
            src = py.read_text(encoding="utf-8")
            # la valeur en dur À CÔTÉ du nom de la constante : c'est la
            # signature d'une recopie, pas d'une coïncidence numérique
            for m in re.finditer(rf"^(?!#)\s*\w*{name}\w*\s*=\s*{re.escape(value)}\s*$",
                                 src, re.MULTILINE):
                offenders.append(f"{py.name}: {m.group(0).strip()} "
                                 f"(recopie de {name} depuis {path})")
    assert not offenders, (
        "la couche d'analyse recopie une constante de production au lieu "
        "de l'importer :\n  " + "\n  ".join(offenders))


def test_the_selection_rule_is_imported_not_rebuilt():
    """LE DÉFAUT PRÉCIS DU 2026-08-15, verrouillé. La règle a trois
    conditions ; un seuil seul n'en reproduit qu'une."""
    src = (REPO / "analysis" / "r_attribution.py").read_text(encoding="utf-8")
    assert "from openinterests.intraday.detect22 import select_verdict" in src
    # et la fonction est APPELÉE, pas seulement importée
    assert "select_verdict(" in src.split("import select_verdict")[1]


def test_the_north_star_has_one_implementation():
    """Le R cumulé s'affiche sur deux surfaces. Deux calculs
    divergeraient le jour où un statut s'ajoute — la revue de code a
    bloqué exactement ça."""
    for surface in ("src/openinterests/dashboard.py",
                    "src/openinterests/weekly_report.py"):
        src = (REPO / surface).read_text(encoding="utf-8")
        assert "realised_totals" in src, surface
