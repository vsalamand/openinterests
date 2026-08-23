

def test_a_high_budget_call_streams_because_the_sdk_demands_it():
    """TROUVÉ EN PRODUCTION LE 2026-08-23, et c'est mon correctif qui l'a
    causé. Monter `QA_MAX_TOKENS` de 16 000 à 24 000 pour que le gate
    puisse enfin RENDRE un avis a fait lever au SDK Anthropic :

        ValueError: Streaming is required for operations that may take
        longer than 10 minutes

    Le SDK estime la durée depuis `max_tokens` et refuse la requête
    non-streamée AVANT de l'envoyer. Résultat : 0 morceau sur 3 jugé,
    contre 1 morceau vide sur 2 auparavant — un correctif destiné à
    rendre l'instrument capable de juger l'a rendu incapable d'appeler.

    Le chemin non-streamé reste celui du panel (8 000 jetons) : on ne
    change pas ce qui marche pour ce qui n'en a pas besoin.
    """
    import importlib.util as ilu
    from pathlib import Path as _P
    spec = ilu.spec_from_file_location(
        "panel", _P(__file__).resolve().parent.parent / "analysis" / "panel.py")
    panel = ilu.module_from_spec(spec)
    spec.loader.exec_module(panel)

    calls = {"create": 0, "stream": 0}

    class _Msg:
        content = [type("B", (), {"type": "text", "text": "ok"})()]
        usage = type("U", (), {"input_tokens": 1, "output_tokens": 1,
                               "cache_read_input_tokens": 0,
                               "cache_creation_input_tokens": 0})()

    class _Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return _Msg()

    class _Messages:
        def create(self, **kw):
            calls["create"] += 1
            return _Msg()

        def stream(self, **kw):
            calls["stream"] += 1
            return _Stream()

    client = type("C", (), {"messages": _Messages()})()

    # Le budget du panel : chemin direct, inchangé.
    panel._anthropic_call("p", "b", client=client, models=("m",),
                          max_tokens=8000)
    assert (calls["create"], calls["stream"]) == (1, 0)

    # Le budget du gate : streaming, sinon le SDK refuse l'appel.
    panel._anthropic_call("p", "b", client=client, models=("m",),
                          max_tokens=24_000)
    assert (calls["create"], calls["stream"]) == (1, 1)

    # Et le seuil est bien celui qui a mordu en production : le budget
    # du gate DOIT le dépasser, sinon le correctif ne sert à rien.
    assert panel.STREAM_ABOVE_TOKENS == 16_000
    qspec = ilu.spec_from_file_location(
        "qa_mod", _P(__file__).resolve().parent.parent / "analysis" / "qa.py")
    qa_mod = ilu.module_from_spec(qspec)
    qspec.loader.exec_module(qa_mod)
    assert qa_mod.QA_MAX_TOKENS > panel.STREAM_ABOVE_TOKENS
