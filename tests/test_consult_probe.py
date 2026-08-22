"""Le canal de consultation v3 — testé par EXÉCUTION, pas par motifs.

Le gate a bloqué la v2 (2026-08-16) : sortie brute jetée, « substance »
vérifiée par des motifs de texte qu'une sortie fabriquée de deux titres
vides satisfaisait. Ces tests exécutent le script réel avec un consult
factice injecté (seam `CONSULT_CMD`) et vérifient l'EFFET : la trace
conservée et hashée sur le cas plein, l'exit 1 sur le cas creux, la
propagation d'un échec du siège.
"""
from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "deploy" / "consult_probe.sh"


def _run(tmp_path, fake_body: str, fake_rc: int = 0):
    doc = tmp_path / "question.md"
    doc.write_text("# Question\nle marqueur unique du round\n",
                   encoding="utf-8")
    fake = tmp_path / "fake_consult.py"
    fake.write_text(
        "import sys\n"
        f"sys.stdout.write({fake_body!r})\n"
        f"sys.exit({fake_rc})\n", encoding="utf-8")
    env = dict(os.environ)
    env.update({"OI_CONSULT_NOSYNC": "1",
                "CONSULT_CMD": f"python3 {fake}",
                "OI_CONSULT_TIMEOUT": "30"})
    return subprocess.run(
        ["bash", str(SCRIPT), str(doc), "marqueur unique"],
        cwd=tmp_path, env=env, capture_output=True, text=True)


def test_the_script_is_executable_and_keeps_the_raw_trace(tmp_path):
    voice = "une analyse substantielle de plus de trois cents caracteres " * 8
    body = (f"## claude\n{voice}\n## grok\n{voice}\n---\n"
            "2/2 voices answered.\n")
    r = _run(tmp_path, body)
    assert r.returncode == 0, r.stdout + r.stderr
    outs = list((tmp_path / "data" / "consult").glob("question-*.out"))
    assert len(outs) == 1, "la trace brute n'a pas été conservée"
    assert body in outs[0].read_text(encoding="utf-8")
    assert "sha256" in r.stdout and "trace conservee" in r.stdout
    # et le script du dépôt est exécutable
    assert SCRIPT.stat().st_mode & stat.S_IXUSR


def test_a_hollow_output_is_not_an_answer(tmp_path):
    """Le contournement exact que le gate a décrit : deux titres vides
    et la phrase littérale. La v2 le laissait passer ; la v3 exige un
    contenu minimal PAR voix."""
    r = _run(tmp_path, "## a\n## b\nvoices answered\n")
    assert r.returncode == 1
    assert "SANS SUBSTANCE" in r.stdout


def test_a_failed_seat_propagates_its_exit_code(tmp_path):
    r = _run(tmp_path, "peu importe", fake_rc=3)
    assert r.returncode == 3
    assert "N'A PAS REPONDU" in r.stdout


def test_a_wrong_document_version_aborts_before_spending(tmp_path):
    doc = tmp_path / "question.md"
    doc.write_text("# Question\nsans le bon marqueur\n", encoding="utf-8")
    env = dict(os.environ)
    env.update({"OI_CONSULT_NOSYNC": "1",
                "CONSULT_CMD": "false"})
    r = subprocess.run(
        ["bash", str(SCRIPT), str(doc), "marqueur attendu absent"],
        cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode == 1
    assert "mauvaise version" in r.stdout


def test_a_voice_structuring_its_answer_with_headers_is_one_voice(tmp_path):
    """La régression du 2026-08-21 : un round COMPLET (4/4 voix) est
    sorti en erreur parce que ChatGPT avait structuré sa réponse en
    sous-sections `## CEO`, `## CPO`... malgré la consigne de forme —
    chaque sous-section comptait comme une « voix » de moins de 300
    caractères. Une tête de voix est `## <vendeur>`, un jeton minuscule
    seul sur sa ligne (la forme exacte que consult.py émet) ; les
    titres internes d'une voix ne découpent plus rien."""
    voice = "une analyse substantielle de plus de trois cents caracteres " * 8
    chatgpt = ("## CEO — cadrage / périmètre\ncourt.\n"
               "## CPO — valeur lecteur & coût du temps\ncourt aussi.\n"
               "## Risk — intégrité mesure\ncourt encore.\n"
               f"## CTO — réponse\n{voice}\n")
    body = (f"## claude\n{voice}\n## chatgpt\n{chatgpt}\n"
            f"## grok\n{voice}\n---\n3/3 voices answered.\n")
    r = _run(tmp_path, body)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "3 voix" in r.stdout
