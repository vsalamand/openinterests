"""LA VALIDATION TECHNIQUE — le scellement, la parité, et l'indéterminé.

Étape S3 de `docs/MACHINE-V2.md`. Trois propriétés valent tous les autres
tests de ce fichier :

  1. la performance paper part CHIFFRÉE et le journal lisible refuse
     mécaniquement tout champ dont un P&L se déduirait (§S3.3, §6.5) ;
  2. une position dont l'état ne peut pas être déterminé est `UNKNOWN`,
     jamais « pas de position » — et `UNKNOWN` bloque ;
  3. les horloges du gate sont mesurées séparément, et celle qui retient
     est NOMMÉE : « pas prêt » n'est pas une information exploitable.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import shadow as SH   # noqa: E402

KEY = b"cle-de-test-jamais-celle-de-production"
DAY = 86400


# ------------------------------------------------------------ scellement

def test_the_seal_round_trips():
    """Un scellé que personne ne peut ouvrir n'est pas un scellement,
    c'est une destruction de données : un regard pré-enregistré doit
    pouvoir exister un jour."""
    payload = {"entry_open": 63421.5, "side": 1, "bar": 1788321600}
    c = SH.seal(payload, KEY, "n1")
    assert SH.unseal(c, KEY, "n1") == payload


def test_the_sealed_text_contains_no_readable_number():
    """Le mode de défaillance réel n'est pas l'attaque, c'est le coup
    d'œil : lire « juste une fois » le P&L paper transformerait la
    validation technique en regard non compté (§6.5)."""
    c = SH.seal({"entry_open": 63421.5}, KEY, "n1")
    assert "63421" not in c and "entry_open" not in c


def test_a_different_nonce_gives_a_different_ciphertext():
    """Sinon deux entrées au même prix se reconnaîtraient à l'œil."""
    p = {"entry_open": 100.0}
    assert SH.seal(p, KEY, "a") != SH.seal(p, KEY, "b")


def test_the_key_never_appears_beside_what_it_seals():
    """L'empreinte identifie la clé pour un regard futur sans jamais la
    révéler."""
    fp = SH.key_fingerprint(KEY)
    assert len(fp) == 16 and KEY.hex() not in fp and "cle-de-test" not in fp


def test_a_missing_key_REFUSES_instead_of_writing_in_clear(monkeypatch,
                                                           tmp_path):
    """Un collecteur qui se rabat sur du clair quand la clé manque n'a pas
    de scellement — il en a l'apparence, ce qui est pire, parce que
    personne ne va vérifier une garantie qu'il croit déjà acquise."""
    monkeypatch.delenv(SH.KEY_ENV, raising=False)
    monkeypatch.setattr(SH, "KEY_FILE", tmp_path / "absente.key")
    with pytest.raises(SH.ShadowRefusal, match="aucune clé"):
        SH.load_key()


@pytest.mark.parametrize("field", ["px", "entry_px", "pnl", "r_net",
                                   "marks", "equity", "notional"])
def test_the_clear_journal_refuses_anything_a_pnl_could_come_from(field):
    """Un seul prix suffit à reconstruire une performance."""
    with pytest.raises(SH.ShadowRefusal, match="interdits"):
        SH.check_clear({"event": "enter", "coin": "BTC", field: 1.0})


def test_the_clear_journal_refuses_an_event_the_replayer_ignores():
    """Un événement que le rejeu ne connaît pas disparaît du livre de
    positions, et le livre décide si un coin est libre."""
    with pytest.raises(SH.ShadowRefusal, match="event inconnu"):
        SH.check_clear({"event": "profit", "coin": "BTC"})


# ------------------------------------------- UNKNOWN n'est jamais FLAT

def test_a_coin_never_seen_is_flat_but_a_coin_lost_is_UNKNOWN():
    """La distinction qui compte : « rien ne s'est jamais passé » contre
    « quelque chose s'est passé et on ne sait pas quoi »."""
    book = SH.replay([{"event": "unknown", "coin": "ETH", "t": 1}])
    assert book["ETH"] == SH.UNKNOWN
    assert SH.tradable(book, "BTC") is True      # jamais vu = plat
    assert SH.tradable(book, "ETH") is False     # perdu = bloqué


def test_an_entry_without_a_side_is_UNKNOWN_not_flat():
    """Une entrée qui ne dit pas dans quel sens elle est partie est
    exactement le cas pour lequel l'état indéterminé existe."""
    assert SH.replay([{"event": "enter", "coin": "BTC", "t": 1}])["BTC"] \
        == SH.UNKNOWN


def test_a_reconciliation_to_an_unknown_state_RAISES():
    """Une réconciliation qui ne sait pas dans quel état elle remet le
    livre ne réconcilie rien."""
    with pytest.raises(SH.ShadowRefusal, match="état inconnu"):
        SH.replay([{"event": "reconcile", "coin": "BTC", "state": "PEUT-"
                    "ÊTRE", "t": 1}])


def test_the_book_is_rebuilt_from_the_journal_alone():
    """C'EST LE REDÉMARRAGE. Le livre n'est jamais gardé en mémoire entre
    deux exécutions : un plantage laisse un état recalculable, pas un état
    perdu."""
    lines = [{"event": "enter", "coin": "BTC", "side": 1, "t": 1},
             {"event": "enter", "coin": "ETH", "side": -1, "t": 2},
             {"event": "exit", "coin": "BTC", "t": 3},
             {"event": "unknown", "coin": "SOL", "t": 4}]
    assert SH.replay(lines) == {"BTC": SH.FLAT, "ETH": SH.SHORT,
                                "SOL": SH.UNKNOWN}
    assert SH.unknown_coins(SH.replay(lines)) == ["SOL"]


def test_a_reconciliation_can_clear_an_unknown():
    """La seule sortie de l'indéterminé, et elle vient d'un constat, pas
    d'une supposition."""
    lines = [{"event": "unknown", "coin": "SOL", "t": 1},
             {"event": "reconcile", "coin": "SOL", "state": SH.FLAT,
              "t": 2}]
    assert SH.tradable(SH.replay(lines), "SOL") is True


# ---------------------------------------------------------- la parité

def test_data_parity_names_the_field_that_moved():
    """« La parité a échoué » n'est pas quelque chose sur quoi on peut
    agir ; « l'open interest de BTC à telle barre a changé » l'est."""
    prev = {"BTC": [{"t": 100, "o": 1.0, "c": 2.0, "oi": 50.0}]}
    cur = {"BTC": [{"t": 100, "o": 1.0, "c": 2.0, "oi": 51.0}]}
    r = SH.data_parity(prev, cur)
    assert not r["ok"]
    assert r["mismatches"][0]["field"] == "oi"
    assert r["mismatches"][0]["was"] == 50.0


def test_data_parity_only_compares_bars_it_has_seen_before():
    """Une barre nouvelle n'est pas une divergence — mais un contrôle qui
    n'a comparé AUCUNE barre n'est pas vert pour autant.

    La version précédente asseyait `ok` à `True` avec zéro barre comparée,
    et c'était le défaut : « aucune divergence » et « rien de vérifié » se
    ressemblent dans un booléen, et seule la seconde lecture est vraie ici
    (constat du gate QA, 2026-09-02)."""
    r = SH.data_parity({}, {"BTC": [{"t": 100, "c": 1.0}]})
    assert r["bars_checked"] == 0
    assert r["ok"] is False and r["why"]
    # Et une barre nouvelle À CÔTÉ d'une barre connue ne crée pas d'écart.
    prev = {"BTC": [{"t": 100, "c": 1.0}]}
    cur = {"BTC": [{"t": 100, "c": 1.0}, {"t": 200, "c": 2.0}]}
    r2 = SH.data_parity(prev, cur)
    assert r2["ok"] is True and r2["bars_checked"] == 1


def test_signal_parity_catches_a_round_trip_through_storage():
    """Les deux côtés appellent la MÊME fonction gelée (invariant 2), donc
    ce qui est réellement testé est l'aller-retour par le stockage :
    sérialisation, archivage, ordre des champs. C'est la plomberie que
    cette étape existe pour valider, et la seule partie qui puisse
    réellement être fausse."""
    # 300 barres, et le point comparé est au-delà des 180 exigées : sinon
    # c'est le garde d'historique qui répondrait, pas la comparaison.
    live = {"BTC": [{"t": i, "c": 1.0} for i in range(300)]}
    stored = {"BTC": [{"t": i, "c": 1.0} for i in range(300)]}
    stored["BTC"][200] = {"t": 200, "c": 999.0}     # l'archive a dérivé

    def sig(cs, i):
        return 1 if cs[i]["c"] > 500 else 0

    r = SH.signal_parity(sig, live, stored, {"BTC": 200})
    assert not r["ok"] and r["mismatches"][0]["rebuilt"] == 1
    assert r["skipped"] == []


# ------------------------------------------------------------ le gate

def _cycle(t, conforming=True, boundary=None, cycle_id=None,
           evidence=True):
    """Un cycle de test. `evidence` porte ce que le collecteur joint
    réellement : la parité a été exercée, et au moins un coin évalué. Un
    cycle qui se déclare conforme sans ces champs ne crédite rien —
    c'est le garde de non-vacuité de `gate_status`."""
    return {"event": "cycle", "t": t, "conforming": conforming,
            "cycle_id": cycle_id if cycle_id is not None else t,
            "boundary": boundary if boundary is not None else t,
            "parity_exercised": bool(evidence),
            "coins_ok": ["BTC", "ETH"] if evidence else []}


def _signal(t, cycle_id):
    return {"event": "signal", "t": t, "cycle_id": cycle_id}


def test_the_binding_clock_is_NAMED_not_just_a_boolean():
    """« Pas prêt » ne dit pas quoi faire. « C'est l'horloge testnet qui
    te retient » le dit."""
    now = 100 * DAY
    st = SH.gate_status(
        [_cycle(now - 20 * DAY)], now_ts=now,
        testnet_start=now - 1 * DAY, prelive_gate_passed=False)
    assert st["binding_clock"] == "testnet"
    assert st["clocks"]["parity"]["ok"] is True
    assert st["clocks"]["testnet"]["ok"] is False


def test_the_earliest_date_is_the_LATEST_of_the_three_clocks():
    """La première date possible n'est pas la fin du shadow : c'est la
    plus tardive des trois horloges."""
    now = 100 * DAY
    st = SH.gate_status([_cycle(now - 20 * DAY)], now_ts=now,
                        testnet_start=now, prelive_gate_passed=False)
    assert st["earliest_first_real_risk_ts"] == now + SH.TESTNET_DAYS * DAY


def test_an_unexplained_parity_break_RESTARTS_the_fourteen_days():
    """§S3.6 demande 14 jours CONSÉCUTIFS « sans écart inexpliqué » : un
    écart non expliqué n'est pas un jour qui compte."""
    now = 100 * DAY
    lines = [_cycle(now - 20 * DAY),
             {"event": "parity", "t": now - 2 * DAY, "ok": False}]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["clocks"]["parity"]["ok"] is False
    assert st["unexplained_parity_breaks"] == 1


def test_an_EXPLAINED_parity_break_does_not_restart_the_clock():
    """Sinon aucune anomalie ne pourrait jamais être close, et l'étape ne
    finirait pas."""
    now = 100 * DAY
    lines = [_cycle(now - 20 * DAY),
             {"event": "parity", "t": now - 2 * DAY, "ok": False,
              "explained": "révision amont d'une barre close, documentée"}]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["clocks"]["parity"]["ok"] is True


def test_an_infra_fix_restarts_the_seven_clean_days():
    now = 100 * DAY
    lines = [_cycle(now - 30 * DAY),
             {"event": "infra_fix", "t": now - 2 * DAY, "what": "x"}]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["clocks"]["clean_after_last_fix"]["ok"] is False
    assert st["ready"] is False


def test_five_end_to_end_signals_are_required():
    now = 100 * DAY
    lines = [_cycle(now - 30 * DAY, cycle_id=1)] + [
        _signal(now - 10 * DAY, 1) for _ in range(4)]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["signals_end_to_end"] == 4
    assert st["ready"] is False
    assert any("signaux" in b for b in st["blocking"])


def test_a_signal_from_a_NON_conforming_cycle_does_not_count():
    """CORRECTION VINCENT, 2026-09-02. Le gate demande « >= 5 signaux émis
    BOUT-EN-BOUT ». Le tout premier cycle est non conforme par
    construction — archive vide, donc les deux contrôles de parité
    répondent « d'accord » sans avoir comparé une seule barre. Un signal
    émis là n'a traversé aucune comparaison, et le compter créditerait le
    compteur d'un travail que personne n'a fait.

    La première version comptait tout événement `signal` et affichait donc
    1/5 là où la vérité est 0/5."""
    now = 100 * DAY
    lines = [_cycle(now - 30 * DAY, conforming=False, cycle_id=1),
             _signal(now - 30 * DAY, 1),
             _cycle(now - 29 * DAY, conforming=True, cycle_id=2),
             _signal(now - 29 * DAY, 2)]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["signals_end_to_end"] == 1
    # L'écart est PUBLIÉ, pas caché : le cacher ferait disparaître un
    # signal du dossier, le compter le créditerait d'une comparaison qui
    # n'a pas eu lieu.
    assert st["signals_emitted_total"] == 2
    assert st["signals_not_counted"] == 1


def test_a_signal_with_no_cycle_of_its_own_never_counts():
    """Fail-closed : un signal qu'aucun cycle ne revendique n'a pas de
    verdict de conformité, donc pas de comparaison prouvée."""
    now = 100 * DAY
    lines = [_cycle(now - 30 * DAY, cycle_id=1),
             _signal(now - 20 * DAY, 999)]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["signals_end_to_end"] == 0
    assert st["signals_not_counted"] == 1


def test_the_prelive_gate_is_required_even_when_every_clock_is_green():
    now = 100 * DAY
    lines = [_cycle(now - 30 * DAY, cycle_id=1)] + [
        _signal(now - 10 * DAY, 1) for _ in range(5)]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=False)
    assert st["ready"] is False
    assert "contrôle pré-live gelé" in st["blocking"]
    st2 = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                         prelive_gate_passed=True)
    assert st2["ready"] is True and st2["blocking"] == []


def test_nothing_in_the_gate_reads_performance():
    """L'étape valide la plomberie. Le compteur compte des SIGNAUX ÉMIS —
    un événement, pas un résultat.

    La garantie est COMPOSITIONNELLE, et c'est plus fort qu'une inspection
    du source : le gate ne lit que le journal LISIBLE, et aucune ligne
    portant un champ de performance ne peut y entrer (`check_clear` la
    refuse). La performance ne peut donc pas atteindre le gate, quoi que
    fasse son code. Une première version de ce test cherchait des mots
    dans le source et trébuchait sur le mot-clé `return` — elle vérifiait
    l'orthographe, pas la propriété."""
    now = 100 * DAY
    st = SH.gate_status([_cycle(now - 20 * DAY)], now_ts=now,
                        testnet_start=now, prelive_gate_passed=False)
    # Rien de ce que le gate rend ne parle de résultat.
    assert not (set(st) & set(SH.FORBIDDEN_IN_CLEAR))
    # Et une ligne qui en parlerait n'aurait pas pu être journalisée.
    for field in SH.FORBIDDEN_IN_CLEAR:
        with pytest.raises(SH.ShadowRefusal):
            SH.check_clear({"event": "cycle", field: 1.0})


def test_two_cycles_in_the_SAME_bar_window_do_not_launder_a_signal():
    """LE PIÈGE QUE LA JOINTURE PAR FRONTIÈRE AURAIT LAISSÉ PASSER.

    Un rattrapage manuel après un cycle raté tombe dans la même fenêtre de
    4 h. Le second cycle, ayant enfin une archive à comparer, est conforme.
    Si la jointure se faisait sur la frontière de barre, le signal émis
    pendant le PREMIER cycle — celui qui n'a rien vérifié — serait crédité
    par le second. C'est exactement le signal que la correction devait
    écarter, revenu par la porte de derrière.
    """
    now = 100 * DAY
    lines = [_cycle(now - 30 * DAY, conforming=False, boundary=7, cycle_id=1),
             {"event": "signal", "t": now - 30 * DAY, "boundary": 7,
              "cycle_id": 1},
             _cycle(now - 30 * DAY + 600, conforming=True, boundary=7,
                    cycle_id=2)]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["signals_end_to_end"] == 0
    assert st["signals_not_counted"] == 1


def test_a_signal_with_no_cycle_id_never_counts():
    """Fail-closed pour les lignes écrites par une version antérieure du
    collecteur : un signal qu'aucun verdict ne revendique n'a pas de
    comparaison prouvée."""
    now = 100 * DAY
    lines = [_cycle(now - 30 * DAY, cycle_id=1),
             {"event": "signal", "t": now - 20 * DAY}]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["signals_end_to_end"] == 0


# ------------------- l'historique insuffisant FAIT ÉCHOUER le contrôle

def _bars(n, c=1.0):
    return [{"t": i, "c": c} for i in range(n)]


def _sig(cs, i):
    return 1 if cs[i]["c"] > 500 else 0


def test_a_history_shorter_than_180_bars_FAILS_the_check():
    """LE DÉFAUT QUI A RENDU CE CONTRÔLE INOPÉRANT, épinglé.

    La branche B des règles gelées regarde 180 barres en arrière. Rejouer
    un signal sur moins que ça ne reproduit pas la règle : ça mesure la
    règle sur une fenêtre tronquée, c'est-à-dire une autre règle. La
    première version passait simplement au coin suivant — avec trois
    barres archivées, TOUS les coins étaient sautés, `signals_checked`
    valait zéro, et rien ne le disait."""
    live = {"BTC": _bars(300)}
    r = SH.signal_parity(_sig, live, {"BTC": _bars(50)}, {"BTC": 40})
    assert r["ok"] is False
    assert r["signals_checked"] == 0
    assert r["skipped"][0]["need"] == 180
    assert "trop court" in r["skipped"][0]["why"] \
        or "absente" in r["skipped"][0]["why"]


def test_a_PARTIAL_skip_also_fails_the_check():
    """Un saut partiel est le même défaut, en moins visible : quelques
    coins profonds suffiraient à faire passer le contrôle pendant que les
    autres ne vérifient rien."""
    live = {"BTC": _bars(300), "ETH": _bars(300)}
    stored = {"BTC": _bars(300), "ETH": _bars(50)}
    r = SH.signal_parity(_sig, live, stored, {"BTC": 200, "ETH": 40})
    assert r["signals_checked"] == 1          # BTC a bien été vérifié
    assert r["ok"] is False                   # mais ETH n'a rien vérifié
    assert [s["coin"] for s in r["skipped"]] == ["ETH"]


def test_a_deep_enough_history_passes():
    live = {"BTC": _bars(300)}
    r = SH.signal_parity(_sig, live, {"BTC": _bars(300)}, {"BTC": 200})
    assert r["ok"] is True and r["signals_checked"] == 1
    assert r["skipped"] == []


def test_a_coin_absent_from_the_archive_is_reported_not_ignored():
    r = SH.signal_parity(_sig, {"BTC": _bars(300)}, {}, {"BTC": 200})
    assert r["ok"] is False
    assert r["skipped"][0]["why"] == "aucune barre archivée"


def test_the_minimum_history_is_the_frozen_lookback_of_the_rules():
    """180 n'est pas un chiffre choisi : c'est `B_OI_WIN`, la fenêtre que
    la branche B des règles gelées regarde."""
    from openinterests.research.exp1 import m1candidate as M1C
    assert SH.MIN_HISTORY_BARS == M1C.B_OI_WIN == 180


# ---------------- une feature absente n'est jamais une feature nulle

def _bar(t, hours=4):
    return {"t": t, "fund_hours": hours}


def test_a_missing_funding_rate_is_never_read_as_zero():
    """LE DÉFAUT LE PLUS GRAVE TROUVÉ PAR CETTE ÉTAPE, épinglé.

    Le collecteur demandait 40 jours de funding d'un coup ; l'API plafonne
    à 500 lignes et rendait ~21 jours, sans erreur. Les 19 derniers jours
    n'avaient donc AUCUN funding, et le calcul par barre les remplaçait par
    0,0. Ce n'est pas une imprécision : la branche A des règles gelées se
    déclenche sur `funding <= 0`, donc un funding absent lu comme zéro
    SATISFAIT la condition à chaque barre récente. Le bug ne dégradait pas
    le signal — il en FABRIQUAIT."""
    win = [_bar(i) for i in range(180)]
    win[90] = _bar(90, hours=2)          # une barre à moitié couverte
    cov = SH.funding_coverage(win, 180)
    assert cov["complete"] is False
    assert cov["holes"] == [90]


def test_the_whole_rule_window_is_checked_not_just_the_evaluated_bar():
    """La branche B compare le funding courant à un percentile sur 180
    barres : un trou n'importe où dans la fenêtre déplace le percentile."""
    win = [_bar(i) for i in range(180)]
    win[0] = _bar(0, hours=0)            # le trou est au bout le plus loin
    assert SH.funding_coverage(win, 180)["complete"] is False


def test_a_window_shorter_than_the_rules_need_is_incomplete():
    assert SH.funding_coverage([_bar(i) for i in range(179)],
                               180)["complete"] is False


def test_a_fully_covered_window_passes():
    cov = SH.funding_coverage([_bar(i) for i in range(180)], 180)
    assert cov["complete"] is True and cov["holes"] == []


def test_the_coverage_names_WHICH_bars_are_holed():
    """« Couverture incomplète » ne se corrige pas ; « il manque ces
    trois barres-là » si."""
    win = [_bar(i) for i in range(180)]
    for k in (10, 20, 30):
        win[k] = _bar(k, hours=1)
    assert SH.funding_coverage(win, 180)["holes"] == [10, 20, 30]


# ------------------- une invalidation retire tout crédit décisionnel

def test_an_invalidation_strips_every_clock_and_every_signal():
    """Décision Vincent, 2026-09-02. Un candidat invalidé ne progresse pas
    lentement vers le micro-live : il n'y va pas. Les horloges n'ont pas de
    départ — pas « en retard », SANS départ — et aucun signal ne compte."""
    now = 100 * DAY
    lines = [_cycle(now - 30 * DAY, cycle_id=1),
             _signal(now - 30 * DAY, 1), _signal(now - 29 * DAY, 1),
             {"event": "invalidate", "t": now - 1 * DAY,
              "why": "crash-test invalide"}]
    st = SH.gate_status(lines, now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["invalidated"] is True
    assert st["signals_end_to_end"] == 0
    assert all(c["start"] is None and c["ok"] is False
               for c in st["clocks"].values())
    assert st["earliest_first_real_risk_ts"] is None
    assert st["ready"] is False
    assert st["blocking"] and "INVALIDÉ" in st["blocking"][0]


def test_an_invalidation_deletes_nothing_from_the_journal():
    """Effacer serait pire que bloquer : un journal qui supprime ses
    propres lignes ne prouve plus qu'elles ont existé, et c'est exactement
    ce qu'un audit doit pouvoir voir."""
    now = 100 * DAY
    lines = [_cycle(now - 30 * DAY, cycle_id=1), _signal(now - 30 * DAY, 1),
             {"event": "invalidate", "t": now, "why": "x"}]
    st = SH.gate_status(lines, now_ts=now, testnet_start=None,
                        prelive_gate_passed=False)
    assert st["cycles_total"] == 1               # le cycle est toujours là
    assert st["signals_emitted_total"] == 1      # le signal aussi
    assert st["signals_not_counted"] == 1        # mais il ne compte plus


def test_the_real_journal_is_invalidated_and_credits_nothing():
    """L'état de fait, épinglé sur le vrai fichier."""
    import json
    from pathlib import Path as P
    import time as _t
    j = P(__file__).resolve().parents[1] / "data" / "shadow_m1c1_v2.jsonl"
    if not j.exists():
        pytest.skip("journal absent sur cette machine")
    lines = [json.loads(x) for x in j.read_text(encoding="utf-8").splitlines()
             if x.strip()]
    st = SH.gate_status(lines, now_ts=int(_t.time()), testnet_start=None,
                        prelive_gate_passed=False)
    assert st["invalidated"] is True
    assert st["signals_end_to_end"] == 0
    assert st["earliest_first_real_risk_ts"] is None


# ===== inventaire « zéro travail vérifiable » — le dernier chemin ouvert ===

def test_a_cycle_claiming_conformity_WITHOUT_evidence_credits_no_day():
    """LE CHEMIN QUI RESTAIT. `data_parity` et `signal_parity` refusent
    désormais de rendre vert sans avoir comparé — mais `gate_status`, lui,
    croyait le champ `conforming` sur parole.

    Une ligne de cycle portant `conforming: true` sans preuve de travail
    créditait donc une journée d'horloge. Zéro barre, zéro coin, zéro
    signal : rien de vérifiable, donc rien de crédité."""
    now = 100 * DAY
    hollow = {"event": "cycle", "t": now - 30 * DAY, "cycle_id": 1,
              "conforming": True}          # aucune preuve jointe
    st = SH.gate_status([hollow], now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["cycles_conforming"] == 0
    assert st["clocks"]["parity"]["start"] is None
    assert st["ready"] is False


@pytest.mark.parametrize("evidence", [
    {"parity_exercised": False, "coins_ok": ["BTC"], "signals": 0},
    {"parity_exercised": True, "coins_ok": [], "signals": 0},
])
def test_zero_bars_or_zero_coins_never_counts(evidence):
    """Les deux formes de vacuité, séparément : la parité n'a rien
    exercé, ou aucun coin n'a été évalué."""
    now = 100 * DAY
    ln = {"event": "cycle", "t": now - 30 * DAY, "cycle_id": 1,
          "conforming": True, **evidence}
    st = SH.gate_status([ln], now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["cycles_conforming"] == 0


def test_a_cycle_WITH_evidence_does_count():
    """La contrepartie, sans laquelle le garde bloquerait tout."""
    now = 100 * DAY
    ln = {"event": "cycle", "t": now - 30 * DAY, "cycle_id": 1,
          "conforming": True, "parity_exercised": True,
          "coins_ok": ["BTC", "ETH"], "signals": 0}
    st = SH.gate_status([ln], now_ts=now, testnet_start=now - 30 * DAY,
                        prelive_gate_passed=True)
    assert st["cycles_conforming"] == 1
    assert st["clocks"]["parity"]["start"] == now - 30 * DAY
