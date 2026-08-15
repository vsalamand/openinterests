

def test_the_live_policy_is_the_one_vincent_arbitrated():
    """Vincent, 2026-08-15 : « Décision arbitrage = sans limite ».

    Le niveau auquel une règle mord est sa décision (clause du
    2026-08-12) ; l'agent chiffre, il ne choisit pas. Ce test est ce qui
    empêche qu'un futur passage « optimise » la politique vive sans
    passer par lui.
    """
    from openinterests.intraday import book
    assert book.LIVE_POLICY == "unlimited"
    assert book.LIVE_POLICY in book.POLICIES


def test_every_other_policy_keeps_running_beside_the_live_one():
    """La décision est réversible sans rien perdre : les quatre autres
    politiques rejouent le MÊME flux, donc le jour où l'une bat la vive,
    le chiffre existe déjà. Une politique vive qui ferait taire les
    autres transformerait un arbitrage réversible en pari."""
    from openinterests.intraday import book
    cards = [{"card_id": "a", "asset": "BTC", "direction": "long", "ts": 100},
             {"card_id": "b", "asset": "ETH", "direction": "long", "ts": 200},
             {"card_id": "c", "asset": "SOL", "direction": "long", "ts": 300}]
    res = {"a": {"r": -1.0, "ts": 9000}, "b": {"r": -1.0, "ts": 9000},
           "c": {"r": 2.0, "ts": 9000}}
    out = book.replay(cards, res)
    assert set(out) == set(book.POLICIES), "une politique a cessé de tourner"
    # la vive prend tout, cap2 refuse la troisième — et la différence est
    # une soustraction, pas une histoire
    assert out["unlimited"]["taken"] == 3 and out["unlimited"]["refused"] == 0
    assert out["cap2"]["refused"] == 1
    assert out["cap2"]["refused_r"] == 2.0    # ce que le plafond a coûté


def test_the_rendered_book_names_the_live_policy():
    """Un lecteur doit voir laquelle tourne. Une page qui liste cinq
    politiques sans dire laquelle est vive laisse croire qu'aucune ne
    l'est — ce qui était vrai hier et ne l'est plus."""
    from openinterests.intraday import book
    cards = [{"card_id": "a", "asset": "BTC", "direction": "long", "ts": 100}]
    text = book.render(book.replay(cards, {"a": {"r": 1.0, "ts": 900}}))
    assert "VIVE" in text and "sans limite" in text
