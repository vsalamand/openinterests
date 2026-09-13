"""Les gardes de la CI, épinglés sur de VRAIS échantillons de sortie.

CONSTAT [Q5] DU GATE QA (2026-08-23) : le garde anti-V-57 de `tests.yml`
venait d'être corrigé — il matchait la ligne du DÉCORATEUR au lieu du
rapport de skip — mais rien ne rejouait un échantillon réel. Si pytest
change le format de son résumé, le garde redevient muet et aucun test du
dépôt ne le voit.

Un garde de CI est du code qui décide, écrit dans un YAML que personne ne
teste. Celui-ci a déjà accusé la mauvaise cause une fois ce soir, et le
temps perdu à le croire est le vrai coût.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WORKFLOW = (REPO / ".github" / "workflows" / "tests.yml").read_text(
    encoding="utf-8")

#: Ce que pytest -rs imprime pour un skip RÉEL faute de chromium.
REAL_SKIP = (
    "=========================== short test summary info ============================\n"
    "SKIPPED [1] tests/test_plan_chart.py:64: no headless chromium\n"
    "SKIPPED [1] tests/data/test_fetch_live.py:13: live network fetch, opt-in\n"
)

#: Ce que pytest imprime quand un test de rendu ÉCHOUE : il recopie la
#: ligne du décorateur, phrase comprise. C'est CE texte qui a fait
#: accuser « chromium manquant » sur une vraie erreur d'assertion.
FAILURE_ECHOING_THE_DECORATOR = (
    "=================================== FAILURES ===================================\n"
    "________________ test_a_two_card_book_keeps_the_full_entry_pill ________________\n"
    "\n"
    '    @pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")\n'
    "    def test_a_two_card_book_keeps_the_full_entry_pill(tmp_path):\n"
    ">       assert len(pills) == 2, [lb[\"t\"] for lb in labels]\n"
    "E       AssertionError: []\n"
)


def _guard_pattern() -> str:
    """Le motif RÉELLEMENT utilisé par le workflow — lu, jamais recopié :
    un test qui réécrit la regex qu'il prétend garder ne garde rien."""
    m = re.search(r'grep -qE "([^"]+)" /tmp/pytest-out', WORKFLOW)
    assert m, "le garde anti-V-57 a disparu de tests.yml"
    return m.group(1)


def _fires(pattern: str, text: str) -> bool:
    """`grep -qE` tel que la CI l'exécute — le vrai binaire, pas `re`.
    Les classes de caractères et l'ancrage ne se comportent pas
    identiquement entre POSIX ERE et Python."""
    out = subprocess.run(["grep", "-qE", pattern], input=text,
                         text=True, capture_output=True)
    return out.returncode == 0


#: Ce que pytest -rs imprime quand un test de rendu réclame un Playwright
#: ABSENT — le chemin moteur de CI-D2 tourne sans lui (`importorskip`).
PLAYWRIGHT_SKIP = (
    "SKIPPED [2] tests/test_plan_chart.py:145: could not import "
    "'playwright': No module named 'playwright'\n"
)

#: Un skip sans rapport avec le navigateur, qui doit rester permis.
UNRELATED_SKIP = (
    "SKIPPED [1] tests/data/test_fetch_live.py:13: live network fetch, opt-in\n"
)


def test_the_guard_fires_when_playwright_itself_is_missing():
    """CI-D2. Le chemin moteur ne porte pas Playwright : un test qui le
    réclame sans marqueur `render` sauterait par `importorskip`, sous une
    autre phrase que « no headless chromium ». Même classe V-57."""
    assert _fires(_guard_pattern(), PLAYWRIGHT_SKIP)


def test_the_guard_stays_silent_on_a_skip_that_has_nothing_to_do_with_rendering():
    """Élargir le motif ne doit pas faire rougir un skip légitime."""
    assert not _fires(_guard_pattern(), UNRELATED_SKIP)


def test_the_guard_fires_on_a_real_chromium_skip():
    """Le cas qu'il DOIT attraper : des tests de rendu sautés faute de
    chromium en CI, c'est la classe V-57 — 37 tests verts par absence."""
    assert _fires(_guard_pattern(), REAL_SKIP)


def test_the_guard_stays_silent_on_a_failure_quoting_its_own_decorator():
    """LE DÉFAUT DU 2026-08-23, épinglé. `grep "no headless chromium"`
    matchait la ligne du décorateur recopiée dans la trace d'un test qui
    ÉCHOUE : une vraie erreur d'assertion était rapportée comme
    « chromium manquant », et le `exit 1` du garde masquait le code de
    sortie de pytest. Un garde qui accuse la mauvaise cause coûte tout le
    temps qu'on met à le croire."""
    assert not _fires(_guard_pattern(), FAILURE_ECHOING_THE_DECORATOR)


def test_the_naive_pattern_would_have_failed_this_very_test():
    """La preuve que le test ci-dessus mord : l'ancienne regex, elle,
    tire sur la trace d'échec. Sans cette assertion, rien ne dirait que
    le nouveau motif fait quelque chose de différent."""
    assert _fires("no headless chromium", FAILURE_ECHOING_THE_DECORATOR)


def test_the_guard_still_runs_after_pytest_and_preserves_its_exit_code():
    """Le garde ne doit pas avaler le verdict de pytest : c'est ce qui
    avait masqué le vrai échec. `PYTEST_RC` est capturé puis rendu."""
    assert "PYTEST_RC=0" in WORKFLOW
    assert 'exit "$PYTEST_RC"' in WORKFLOW
    assert "set -o pipefail" in WORKFLOW
