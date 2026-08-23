"""Ad-hoc consultation runner: every voice asked, one failure never blocks."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

from consult import CONSULT_PROMPT, run_consult  # noqa: E402


def _doc(tmp_path):
    p = tmp_path / "2026-08-09-topic.md"
    p.write_text("# Question\nLe contexte. 1. La question ?\n")
    return p


def test_every_voice_is_asked_and_a_dead_one_never_blocks(tmp_path):
    seen, lines = [], []

    def voices(env):
        def ok(prompt, doc):
            seen.append((prompt, doc))
            return "Position: oui."

        def dead(prompt, doc):
            raise RuntimeError("429 quota")

        return [("claude", ok), ("gemini", dead), ("grok", ok)]

    rc = run_consult(_doc(tmp_path), {}, reviewers_fn=voices,
                     out=lines.append)
    text = "\n".join(lines)
    assert rc == 0
    assert len(seen) == 2 and seen[0][0] == CONSULT_PROMPT
    assert "La question ?" in seen[0][1]
    assert "## claude" in text and "## gemini" in text and "## grok" in text
    assert "voice failed: RuntimeError: 429 quota" in text
    assert "2/3 voices answered." in text


def test_all_voices_dead_returns_nonzero(tmp_path):
    def voices(env):
        return [("claude", lambda p, b: (_ for _ in ()).throw(RuntimeError("x")))]

    rc = run_consult(_doc(tmp_path), {}, reviewers_fn=voices, out=lambda s: None)
    assert rc == 1


def test_the_comex_lens_swaps_the_prompt_and_title(tmp_path):
    from consult import COMEX_PROMPT, run_consult
    seen, lines = [], []

    def voices(env):
        return [("claude", lambda p, b: seen.append(p) or "NOTE: 4/5")]

    run_consult(_doc(tmp_path), {}, reviewers_fn=voices, out=lines.append,
                prompt=COMEX_PROMPT, title="Comex multi-IA")
    assert seen == [COMEX_PROMPT]
    assert "NOTE: x/5" in COMEX_PROMPT      # the parseable score contract
    assert lines[0].startswith("# Comex multi-IA — ")


def test_vendors_filter_restricts_the_voices(tmp_path):
    from consult import run_consult
    doc = tmp_path / "q.md"
    doc.write_text("contexte + questions", encoding="utf-8")
    calls = []
    voices = [("Fable", lambda p, d: "a"), ("Grok (grok-4)", lambda p, d: "b"),
              ("Gemini", lambda p, d: "c")]
    lines = []
    rc = run_consult(doc, {}, reviewers_fn=lambda env: voices,
                     out=lines.append, vendors="grok,gemini")
    text = "\n".join(lines)
    assert rc == 0
    assert "## Grok (grok-4)" in text and "## Gemini" in text
    assert "## Fable" not in text
    assert "2/2 voices answered" in text
    # An unmatched filter fails loudly, never silently consults everyone.
    assert run_consult(doc, {}, reviewers_fn=lambda env: voices,
                       out=lines.append, vendors="claude-9") == 1


def test_research_lens_demands_falsifiable_form():
    from consult import RESEARCH_PROMPT
    assert "DÉTERMINISTE" in RESEARCH_PROMPT
    assert "setups/semaine" in RESEARCH_PROMPT
    assert "SURVENDU" in RESEARCH_PROMPT


def test_a_verdict_is_persisted_beside_its_question(tmp_path):
    """UN AVIS QU'ON NE PEUT PAS RETROUVER N'A PAS ÉTÉ RENDU.

    Constat du 2026-08-15, remonté par Vincent lui-même : répondre à
    « que dit le CTO » a demandé de l'archéologie sur des identifiants
    de run GitHub, parce que tout avis de siège vivait uniquement dans
    un log de job éphémère — et deux rounds CTO avaient ÉCHOUÉ sans que
    personne le remarque.
    """
    doc = _doc(tmp_path)

    def voices(env):
        return [("claude", lambda p, b: "CTO : le calcul du §2 tient."),
                ("grok", lambda p, b: "NOTE: 4/5")]

    run_consult(doc, {}, reviewers_fn=voices, out=lambda s: None)
    trace = tmp_path / "2026-08-09-topic-answers.md"
    assert trace.exists(), "aucune trace écrite à côté de la question"
    text = trace.read_text(encoding="utf-8")
    assert "## claude" in text and "le calcul du §2 tient" in text
    assert "## grok" in text and "NOTE: 4/5" in text
    assert "2/2 voix ont répondu" in text


def test_a_dead_seat_is_written_down_rather_than_absent(tmp_path):
    """Un siège absent du fichier se lit comme un siège d'accord. Une
    voix morte laisse donc une ligne, et le compte final le dit."""
    doc = _doc(tmp_path)

    def voices(env):
        def dead(p, b):
            raise RuntimeError("429 quota")
        return [("claude", lambda p, b: "avis"), ("gemini", dead)]

    run_consult(doc, {}, reviewers_fn=voices, out=lambda s: None)
    text = (tmp_path / "2026-08-09-topic-answers.md").read_text(
        encoding="utf-8")
    assert "## gemini" in text and "429 quota" in text
    assert "1/2 voix ont répondu" in text


def test_the_trace_survives_a_voice_that_kills_the_process(tmp_path):
    """Écrite au fil de l'eau, pas à la fin : un timeout sur la
    troisième voix ne doit pas emporter les deux qui ont répondu."""
    doc = _doc(tmp_path)
    trace = tmp_path / "2026-08-09-topic-answers.md"

    def voices(env):
        def boom(p, b):
            assert trace.exists(), "rien n'était écrit avant la 2e voix"
            assert "premier avis" in trace.read_text(encoding="utf-8")
            raise KeyboardInterrupt("le process meurt ici")
        return [("claude", lambda p, b: "premier avis"), ("grok", boom)]

    try:
        run_consult(doc, {}, reviewers_fn=voices, out=lambda s: None)
    except KeyboardInterrupt:
        pass
    assert "premier avis" in trace.read_text(encoding="utf-8")


def test_the_comex_prompt_hands_the_cpo_the_cost_of_waiting():
    """Vincent, 2026-08-15 : « le cpo doit garder en tête que le temps
    est notre asset le plus précieux ».

    Écrit dans le PROMPT, pas seulement dans CLAUDE.md : un siège ne lit
    que ce qu'on lui donne, et le round du même jour a vu quatre voix
    converger sur un gel de 7 à 14 jours sans qu'une seule chiffre ce
    que l'attente coûte.
    """
    from consult import COMEX_PROMPT
    assert "temps est l'actif le plus précieux" in COMEX_PROMPT
    # DURCIE LE 2026-08-23 (Vincent : « Je ne veux plus de solution qui
    # nécessite d'attendre. Le CPO doit bien l'intégrer. Il faut être en
    # mode startup ») : la forme par défaut est celle qui apprend
    # AUJOURD'HUI ; l'attente n'est plus un coût à chiffrer d'abord,
    # c'est un défaut de conception à reformuler. Le chiffrage reste
    # exigé pour l'attente incompressible résiduelle.
    assert "ne propose JAMAIS une solution qui nécessite d'attendre" \
        in COMEX_PROMPT
    assert "MODE STARTUP" in COMEX_PROMPT
    assert "AUJOURD'HUI" in COMEX_PROMPT
    assert "chiffre ce qu'elle coûte" in COMEX_PROMPT


def test_the_comex_prompt_forbids_the_reflex_to_subtract():
    """LE BUT EST DE FAIRE MARCHER, PAS DE FERMER (2026-08-23, Vincent,
    rejetant les trois règles de décision du round stages-2-3 : « Le but
    est d'optimiser le produit et les setups, pas de les fermer dès que
    ça marche pas »).

    Ce que les quatre voix avaient proposé : couper une famille sous
    -0,3R, fusionner les maigres en « Autres/rare », « fusion ou
    abandon », ou au mieux trouver la SEULE famille qui survit. 4 voix
    sur 4, et chaque proposition était SOUSTRACTIVE — aucune n'a demandé
    ce qui ferait gagner une famille perdante.

    C'est la régularité du 2026-08-12 qui se reproduit : une IA à qui
    l'on demande de rendre un système plus rigoureux propose de voir
    moins. Elle est donc CÂBLÉE ICI et pas laissée dans un fichier
    mémoire — un siège ne lit que ce qu'on lui donne, exactement le
    raisonnement qui a mis la clause du temps dans ce même prompt.
    """
    from consult import COMEX_PROMPT
    assert "faire MARCHER" in COMEX_PROMPT.replace("FAIRE MARCHER",
                                                   "faire MARCHER")
    assert "SOUSTRACTIVES" in COMEX_PROMPT
    assert "faux négatif" in COMEX_PROMPT
    # La sortie n'est pas interdite — elle exige une démonstration.
    assert "coût DÉMONTRÉ de garder" in COMEX_PROMPT
    assert "jamais un chiffre négatif" in COMEX_PROMPT
