"""Les axes que Binance seul sert — et le crash qu'ils causaient.

TROUVÉ EN PRODUCTION LE 2026-08-13, en tirant toutes les 5 minutes
depuis la mise en service des RWA :

    xyz:SP500: scan failed (HttpError); continuing
    xyz:XYZ100: scan failed (HttpError); continuing
    xyz:GOLD: scan failed (HttpError); continuing
    xyz:SILVER: scan failed (HttpError); continuing
    xyz:BRENTOIL: scan failed (HttpError); continuing

`refresh_perp` / `refresh_oi` / `refresh_funding` demandent tous
`{ASSET}USDT` à Binance. Pour `xyz:GOLD` cela donne `xyz:GOLDUSDT`, qui
n'existe pas — l'HttpError remontait jusqu'au `except` de l'asset et le
scan de l'instrument s'arrêtait AVANT toute détection.

Ce n'était donc pas « peu de setups sur les RWA » : c'était ZÉRO
détection sur cinq instruments sur treize, par exception, en silence.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

spec = importlib.util.spec_from_file_location(
    "intraday_scan", REPO / "scripts" / "intraday_scan.py")
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

NOW = 1_786_650_000


def _explodes(*_a, **_k):
    raise AssertionError("Binance must not be called for an off-venue book")


def test_binance_is_never_asked_for_a_book_it_does_not_list():
    """LE CRASH, en trois assertions. Sans le garde, chacune lève."""
    for asset in ("xyz:GOLD", "xyz:SP500", "HYPE"):
        assert scan.refresh_perp(asset, NOW, fetcher=_explodes) == []
        assert scan.refresh_oi(asset, NOW, fetcher=_explodes) == []
        assert scan.refresh_funding(asset, NOW, fetcher=_explodes) == []


def test_the_guard_agrees_with_the_declared_venue_table():
    """Un garde qui a sa propre idée de qui est sur quelle place est un
    jumeau qui dérivera : la table déclarée est la seule source."""
    # CONSTAT [Q6] DU GATE : `expected` se calculait avec le MÊME repli
    # `.get(..., "binance")` que le code testé. Pour un asset absent de
    # la table, les deux côtés retombaient sur « binance » et
    # s'accordaient PAR CONSTRUCTION, sans jamais exercer le risque. On
    # part de la source déclarée.
    from openinterests.intraday import instruments
    for asset in scan.ASSETS:
        expected = instruments.VENUE_OF.get(asset) != "hyperliquid"
        assert scan.serves_positioning(asset) is expected, asset
    # Et la table est bien celle d'instruments.py, pas une copie locale.
    assert scan.VENUES.get("xyz:GOLD") == "hyperliquid"
    assert scan.serves_positioning("BTC") is True


def test_binance_books_still_reach_binance():
    """Le garde ne doit pas couper la main qui nourrit : les huit books
    crypto gardent leurs trois axes."""
    called = []

    def spy(*_a, **kw):
        called.append(kw.get("symbol"))
        return []

    scan.refresh_perp("BTC", NOW, fetcher=spy)
    assert called == ["BTCUSDT"]


def test_the_positioning_families_are_declared_and_disjoint_from_flow():
    """t6 lit LES DEUX (split pour son CVD, OI pour sa jambe positioning)
    donc il apparaît dans les deux ensembles ; t7 et t8 ne lisent que le
    positioning, et le commentaire de FLOW_FAMILIES le dit déjà."""
    assert "t7_crowded" in scan.POSITIONING_FAMILIES
    assert "t8_liq_compression" in scan.POSITIONING_FAMILIES
    assert "t6_cvd_oi" in scan.POSITIONING_FAMILIES
    assert "t7_crowded" not in scan.FLOW_FAMILIES
    assert "t8_liq_compression" not in scan.FLOW_FAMILIES


def test_the_gate_names_the_counter_it_will_increment():
    """CONSTAT DU GATE QA (2026-08-13) : la version précédente de ce test
    assérait la PRÉSENCE TEXTUELLE de `summary["no_positioning"]` dans le
    source. Il aurait donc survécu à un compteur incrémenté au mauvais
    endroit — « exactement la forme du défaut du 13 août », dit le gate,
    et il a raison. On teste la décision elle-même."""
    # Un book Hyperliquid sans positioning : la famille est sautée, et le
    # compteur est NOMMÉ.
    assert scan.axis_gate("t7_crowded", "xyz:GOLD", [], {}) == "no_positioning"
    assert scan.axis_gate("t8_liq_compression", "xyz:GOLD", [], {}) \
        == "no_positioning"
    # LES DEUX SÉRIES, PAS L'UNE OU L'AUTRE (constat [Q2] du gate, round
    # 2). Ces familles lisent l'OI *et* le funding : n'exiger que l'un
    # laissait `_flow_fn` ne rien calculer sur l'autre, et un axe non
    # calculé se lit comme un axe calculé à zéro — R-05 par la porte de
    # derrière.
    oi_only = {"oi_series": [{"t": 1, "c": 10.0}]}
    assert scan.axis_gate("t7_crowded", "xyz:GOLD", [], oi_only) \
        == "no_positioning"
    both = {"oi_series": [{"t": 1, "c": 10.0}], "funding_series": [{"t": 1}]}
    assert scan.axis_gate("t7_crowded", "xyz:GOLD", [], both) is None


def test_a_binance_book_is_gated_on_the_series_it_reads():
    """Un book Binance n'a pas de drapeau de discontinuité — il est faux
    par construction. Rien ne rattrapait donc le cas où l'API OI ou
    funding tombe : la série arrivait vide et l'axe se lisait comme
    calculé à zéro. Les deux séries sont exigées ici aussi."""
    both = {"oi_series": [{"t": 1}], "funding_series": [{"t": 1}]}
    assert scan.axis_gate("t7_crowded", "BTC", [], both) is None
    assert scan.axis_gate("t7_crowded", "BTC", [],
                          {"oi_series": [{"t": 1}]}) == "no_positioning"


def test_a_flow_family_without_a_taker_split_is_gated_and_named():
    """Sans split, le delta se calcule `2*tb - v` avec tb absent : le
    signal ne serait pas faible, il serait FABRIQUÉ (-volume à chaque
    bougie)."""
    no_split = [{"t": 1, "v": 100.0, "c": 1.0}]
    assert scan.axis_gate("t3_capitulation", "xyz:GOLD", no_split, {}) \
        == "no_flow"
    with_split = [{"t": 1, "v": 100.0, "tb": 60.0, "c": 1.0}]
    assert scan.axis_gate("t3_capitulation", "xyz:GOLD", with_split, {}) \
        is None


def test_no_declared_instrument_can_be_missing_from_the_venue_table():
    """CONSTAT [Q2] DU GATE : `VENUES.get(asset, "binance")` retombe sur
    Binance pour tout asset absent de la table. Un book Hyperliquid
    oublié là reproduirait EXACTEMENT le défaut que ce diff ferme —
    requête fapi sur un symbole inexistant, exception avalée, zéro
    détection — et contredirait la doctrine appliquée juste à côté dans
    `pair_by_name`, qui refuse l'inconnu au lieu de le deviner.

    Le défaut par nom est sûr à UNE condition : que tout instrument
    scanné soit déclaré. C'est ce que ce test verrouille.
    """
    from openinterests.intraday import instruments
    for asset in scan.ASSETS:
        assert asset in instruments.ASSET_CLASS, (
            f"{asset} est scanné mais absent d'ASSET_CLASS")
        if ":" in asset:
            assert asset in instruments.VENUE_OF, (
                f"{asset} porte un dex mais n'est pas dans VENUE_OF — "
                "il retomberait silencieusement sur Binance")


# ---------------------------------------------------------------- bout en bout
# CONSTAT [Q6] DU GATE, et il visait juste même en se trompant : rien ne
# prouvait que l'IDENTIFIANT écrit par l'archive soit celui que la lecture
# demande. `hlpos_cron` écrit `row["book"]` — un nom préfixé par le dex
# (`xyz:GOLD`) — et `refresh_oi` lit `hlpos.load(asset, ...)`. Si l'`asset`
# du scan avait été le nom nu, la lecture n'aurait JAMAIS trouvé ce que
# l'archive écrit : `[]` pour toujours, `oi_holed` systématiquement vrai,
# la famille proprement comptée en `no_positioning` — verte, silencieuse,
# et le lot n'aurait jamais produit l'effet qu'il annonce.
#
# Des tests unitaires sur `hlpos.py` isolé ne pouvaient pas répondre :
# ils choisissent eux-mêmes la clé des deux côtés. Celui-ci écrit par le
# chemin du CRON et relit par le chemin du SCAN.

def _hl_books():
    from openinterests.intraday import instruments
    return sorted(n for n, v in instruments.VENUE_OF.items()
                  if v == "hyperliquid")


@pytest.mark.parametrize("shape", ["bare", "prefixed"])
def test_what_the_cron_writes_is_what_the_scan_reads(tmp_path, monkeypatch,
                                                     shape):
    from openinterests.intraday import hlpos
    books = _hl_books()
    # LES DEUX FORMES EXISTENT, et c'est ce qui rendait la question
    # légitime : le coeur Hyperliquid est nommé nu (`HYPE`), les books
    # déployés portent leur dex (`xyz:GOLD`). `pair_by_name` produit
    # `f"{dex}:{name}"` quand le dex est non vide et le nom nu sinon —
    # donc les deux doivent traverser.
    book = next(b for b in books if (":" in b) == (shape == "prefixed"))

    now = 1_786_700_000 // hlpos.SPAN * hlpos.SPAN
    # écrit EXACTEMENT comme hlpos_cron : append(row["book"], row, ...)
    for k in range(hlpos.NEED_STEPS + 2):
        ts = now - (hlpos.NEED_STEPS + 1 - k) * hlpos.SPAN
        hlpos.append(book, {"book": book, "oi": 1000.0 + k,
                            "funding": 0.0001 * k}, ts, tmp_path)

    monkeypatch.setattr(scan, "CACHE_DIR", tmp_path)
    oi = scan.refresh_oi(book, now)
    fr = scan.refresh_funding(book, now)
    assert oi, "refresh_oi n'a rien trouvé de ce que le cron a écrit"
    assert fr, "refresh_funding n'a rien trouvé de ce que le cron a écrit"
    # les clés que `_flow_fn` consomme, pas d'autres
    assert set(oi[0]) == {"t", "oi_btc"} and set(fr[0]) == {"t", "fr"}
    assert oi[-1]["oi_btc"] == 1000.0 + hlpos.NEED_STEPS + 1


def test_a_funding_hole_is_a_hole_even_when_the_oi_is_continuous(tmp_path):
    """CONSTAT [Q2] : `oi_holed` ne jugeait que la continuité des lignes
    BRUTES, qui portent toujours `oi_btc`. `refresh_funding` filtre
    ensuite sur la présence de `funding`, donc la série réellement
    transmise pouvait retomber sous NEED_STEPS pendant que le drapeau
    répondait « pas troué » — l'inversion R-05 rouverte pour le seul axe
    funding."""
    from openinterests.intraday import hlpos
    now = 1_786_700_000 // hlpos.SPAN * hlpos.SPAN
    rows = []
    for k in range(hlpos.NEED_STEPS + 2):
        ts = now - (hlpos.NEED_STEPS + 1 - k) * hlpos.SPAN
        # OI continu ; funding absent sur DEUX pas consécutifs — un seul
        # trou est toléré par MAX_GAP_STEPS, deux ne le sont pas, et
        # c'est la frontière que le drapeau doit voir.
        rows.append({"t": ts, "oi_btc": 1000.0 + k,
                     "funding": None if k in (3, 4) else 0.0001 * k})
    assert hlpos.is_usable(rows, now) is True, "l'OI, lui, est continu"
    fr_only = [r for r in rows if r.get("funding") is not None]
    assert hlpos.is_usable(fr_only, now) is False, (
        "la série funding, elle, est trouée — et c'est celle qu'on lit")


def test_a_torn_line_does_not_stop_the_collection_for_good(tmp_path):
    """CONSTAT [Q5] : la correction annoncée comme « celle qui bloque »
    n'était prouvée nulle part. `load` tolère explicitement une ligne
    tronquée — le cas qu'une panne en plein write produit — mais la
    boucle de dédup d'`append` faisait `json.loads` à nu : UNE ligne
    déchirée et tous les appends suivants levaient, arrêtant pour de bon
    une collecte que le module déclare lui-même irrattrapable."""
    from openinterests.intraday import hlpos
    book = "xyz:GOLD"
    now = 1_786_700_000 // hlpos.SPAN * hlpos.SPAN
    hlpos.append(book, {"oi": 1.0, "funding": 0.0}, now - hlpos.SPAN, tmp_path)
    # une panne au milieu du write suivant
    with hlpos.path_for(book, tmp_path).open("a", encoding="utf-8") as fh:
        fh.write('{"t": 178670, "oi_b')
    assert hlpos.append(book, {"oi": 2.0, "funding": 0.1}, now, tmp_path) is True
    rows = hlpos.load(book, tmp_path)
    assert [r["oi_btc"] for r in rows] == [1.0, 2.0], (
        "la ligne saine d'avant ET celle d'après doivent être là")


def test_the_holed_flag_judges_the_series_the_scan_actually_serves(tmp_path,
                                                                  monkeypatch):
    """CONSTAT [Q6] : les tests fabriquaient `oi_holed` à la main dans le
    dict d'état, donc rien ne prouvait que le code de production le
    DÉRIVE des lignes déjà servies plutôt que d'une relecture
    indépendante. On écrit par le chemin du cron, on lit par celui du
    scan, et on fait calculer le drapeau par la fonction de production."""
    from openinterests.intraday import hlpos
    book = "xyz:GOLD"
    now = 1_786_700_000 // hlpos.SPAN * hlpos.SPAN
    monkeypatch.setattr(scan, "CACHE_DIR", tmp_path)

    # 1. série pleine : servie, contiguë, non trouée
    for k in range(hlpos.NEED_STEPS + 2):
        ts = now - (hlpos.NEED_STEPS + 1 - k) * hlpos.SPAN
        hlpos.append(book, {"oi": 1000.0 + k, "funding": 0.0001 * k}, ts,
                     tmp_path)
    oi, fr = scan.refresh_oi(book, now), scan.refresh_funding(book, now)
    assert scan.positioning_holed(book, oi, fr, now) is False

    # 2. le funding manque sur deux pas : l'OI reste continu, la série
    #    funding ne l'est plus — et c'est celle-là que _flow_fn lit.
    hlpos.path_for(book, tmp_path).unlink()
    for k in range(hlpos.NEED_STEPS + 2):
        ts = now - (hlpos.NEED_STEPS + 1 - k) * hlpos.SPAN
        hlpos.append(book, {"oi": 1000.0 + k,
                            "funding": None if k in (3, 4) else 0.0001 * k},
                     ts, tmp_path)
    oi, fr = scan.refresh_oi(book, now), scan.refresh_funding(book, now)
    assert oi, "l'OI, lui, est bien servi"
    assert scan.positioning_holed(book, oi, fr, now) is True

    # 3. un book Binance n'est pas concerné : son historique est continu
    assert scan.positioning_holed("BTC", [], [], now) is False
