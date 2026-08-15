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

import importlib.util
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

# `analysis/` n'est pas un paquet importable : on charge le module par son
# chemin, comme le font `optimise.py` et les autres lectures.
_spec = importlib.util.spec_from_file_location(
    "r_attribution", REPO / "analysis" / "r_attribution.py")
ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ra)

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


def test_the_selection_rule_is_imported_not_rebuilt(monkeypatch):
    """LE DÉFAUT PRÉCIS DU 2026-08-15, verrouillé PAR L'EFFET.

    La règle de production a trois conditions ; un seuil seul n'en
    reproduit qu'une, et le chiffre publié ce jour-là a dû être retiré
    dans l'heure.

    Première version de ce test : `"select_verdict(" in src`. Le gate
    l'a bloqué — un commentaire ou du code mort mentionnant le nom
    suffisait à le satisfaire. On remplace donc la fonction de
    PRODUCTION et on regarde si la lecture change : si elle décide
    encore toute seule, elle ne rejoue pas la règle.
    """
    from openinterests.intraday import detect22

    scored = {"arm": "raw", "sel_score": 0, "sel_axes": {"a": 1}}
    monkeypatch.setattr(detect22, "select_verdict",
                        lambda score, axes: (True, "forcé", 6))
    assert ra.derived_arm(dict(scored)) == "selected", (
        "la lecture ignore select_verdict : elle rejuge elle-même")

    monkeypatch.setattr(detect22, "select_verdict",
                        lambda score, axes: (False, "forcé", 6))
    assert ra.derived_arm(dict(scored)) == "raw", (
        "la lecture ignore select_verdict : elle rejuge elle-même")


def test_the_north_star_has_one_implementation(tmp_path, monkeypatch):
    """Le R cumulé s'affiche sur deux surfaces. UN seul calcul.

    Première version : `"realised_totals" in src` sur les deux fichiers.
    Le gate l'a bloquée, et il avait raison — deux calculs divergents
    portant le même NOM passaient au vert, c'est-à-dire le défaut de
    surface en double que ce test prétend garder.

    On remplace donc la fonction PARTAGÉE par une valeur reconnaissable
    et on regarde si les deux surfaces la rendent. Une surface qui
    recalculerait de son côté afficherait autre chose.
    """
    from openinterests import dashboard as _dash
    from openinterests import weekly_report as _weekly
    from openinterests.cards import report as _report
    from openinterests.cards import journal as _j
    from openinterests.cards.schema import (
        SetupCard, CardSource, EntryZone, new_card_id)

    jp = tmp_path / "cards.jsonl"
    src = CardSource(brief_id="b", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="m")
    card = SetupCard(
        card_id=new_card_id(), created_at="2026-08-06T06:30:00Z",
        source=src, asset="BTC", timeframe="swing", direction="long",
        entry_zone=EntryZone(min=64000.0, max=64000.0),
        invalidation=63400.0, targets=[65900.0],
        horizon_expiry="2026-08-11T06:30:00Z", confidence="mod")
    _j.emit_event(card, "2026-08-06T06:30Z", jp)
    _j.append_event({"event": "filled", "card_id": card.card_id,
                     "ts": "2026-08-06T08:00:00Z",
                     "entry_ref": 64000.0}, jp)
    _j.append_event({"event": "resolved", "card_id": card.card_id,
                     "ts": "2026-08-07T08:00:00Z", "status": "target_hit",
                     "r": 2.0, "exit_price": 65900.0}, jp)

    # Une valeur qu'aucun recalcul honnête ne peut produire sur ce
    # journal : si elle apparaît des deux côtés, les deux surfaces
    # passent bien par la même fonction.
    SENTINEL = 77.77
    monkeypatch.setattr(_report, "realised_totals", lambda states: {
        "cum_r": SENTINEL, "resolved": 1, "w": 1, "l": 0, "scored": []})

    states = list(_j.cards_state(_j.load_events(jp)).values())
    pooled = _dash.pooled_realised([], states=states)
    assert pooled["cum_r"] == SENTINEL, (
        "le dashboard recalcule la north star au lieu de l'importer")

    line = [l for l in _weekly._agent_lines(jp, None)
            if l.startswith("R cumulé")]
    assert line, "le rapport hebdo n'affiche plus la north star"
    assert "77.77" in line[0].replace(",", "."), (
        f"le rapport hebdo recalcule la north star : {line[0]}")
