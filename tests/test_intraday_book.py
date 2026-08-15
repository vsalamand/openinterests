

def test_the_live_policy_is_the_one_vincent_arbitrated():
    """Vincent, 2026-08-15 : « Décision arbitrage = sans limite ».

    Le niveau auquel une règle mord est sa décision (clause du
    2026-08-12) ; l'agent chiffre, il ne choisit pas. Ce test est ce qui
    empêche qu'un futur passage « optimise » la politique vive sans
    passer par lui.
    """
    from openinterests.intraday import book
    assert book.LIVE_POLICY == "cap5"
    assert book.LIVE_POLICY in book.POLICIES
    # `unlimited` reste dans la table quoi qu'il arrive : sans le bras
    # de référence, « ce que le plafond a coûté » redevient une histoire
    assert "unlimited" in book.POLICIES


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
    assert "VIVE" in text and "CINQ positions" in text
    assert "`cap5`" in text


def test_five_R_carried_at_once_is_five_open_positions():
    """PROPOSITION DE VINCENT, 2026-08-15 : « max 5R toutes positions
    confondues ».

    Une carte vaut 1R de risque par construction de son stop (unité du
    projet depuis le 2026-08-07). « 5R portés en même temps » et « 5
    positions ouvertes » sont donc la MÊME règle — ce test le prouve
    plutôt que de le supposer, parce que si un jour une carte cessait de
    valoir exactement 1R, la règle changerait de sens en silence.
    """
    from openinterests.intraday import book
    cards = [{"card_id": f"c{i}", "asset": f"A{i}", "direction": "long",
              "ts": 100 + i} for i in range(7)]
    res = {c["card_id"]: {"r": 1.0, "ts": 9000} for c in cards}
    out = book.replay(cards, res)
    assert out["cap5"]["taken"] == 5 and out["cap5"]["refused"] == 2
    # et l'exposition portée n'a jamais dépassé 5R
    b = book.Book(book.POLICIES["cap5"])
    for c in cards:
        b.offer(c)
    assert b.exposure_r() == 5.0


def test_a_slot_frees_when_a_position_closes():
    """« Toutes positions confondues » est une contrainte de SIMULTANÉITÉ,
    pas un budget quotidien : une position fermée rend sa place. C'est ce
    qui distingue la proposition de `risk3r`, qui lui ne rend jamais rien
    avant la fin de la journée."""
    from openinterests.intraday import book
    cards = [{"card_id": f"c{i}", "asset": f"A{i}", "direction": "long",
              "ts": 100 + i * 100} for i in range(7)]
    # les cinq premières se résolvent avant que la sixième soit offerte
    res = {c["card_id"]: {"r": 1.0, "ts": 450} for c in cards[:5]}
    res.update({c["card_id"]: {"r": 1.0, "ts": 9000} for c in cards[5:]})
    out = book.replay(cards, res)
    assert out["cap5"]["taken"] == 7, "une place libérée n'a pas été rendue"
    assert out["risk3r"]["taken"] == 3, "le budget du jour ne se recharge pas"
