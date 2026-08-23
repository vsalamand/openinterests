"""Le bras témoin x-setups-1.0 (2026-08-23, « Ok go » de Vincent).

Le but, dans ses mots : « découvrir des setups qui marchent et des
traders qui performent ». Les tests qui comptent assertent ce que le
bras REFUSE : un niveau halluciné, un plan incohérent, un post sans URL
— parce qu'un prix inventé dans une carte témoin fabrique un R qui a
l'air mesuré, et c'est la seule façon dont ce bras peut mentir.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "analysis"))
sys.path.insert(0, str(REPO / "src"))

import x_setups as xs  # noqa: E402

# Mardi 2026-08-11, 10:00 UTC — un jour de semaine ordinaire.
DAY = 1786406400
NOW = DAY + 10 * 3600


def _seed_cache(tmp_path, asset="BTC", px=70000.0, wiggle=20.0):
    """Une matinée plate autour de `px` : spot local lisible, et tout
    niveau dans [px-wiggle, px+wiggle] compte comme déjà touché."""
    rows = [{"t": DAY + m * 60, "o": px, "h": px + wiggle,
             "l": px - wiggle, "c": px, "v": 10.0}
            for m in range(0, 9 * 60, 5)]
    (tmp_path / f"scan_5m_{asset}.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return tmp_path


def _row(asset="BTC", direction="long", entry=71000.0, inval=69500.0,
         target=73000.0, url="https://x.com/alice/status/1", **kw):
    row = {"instrument": asset, "direction": direction, "entry": entry,
           "invalidation": inval, "target": target,
           "setup_type": "breakout retest",
           "accounts": [{"handle": "@alice", "post_url": url}],
           "quote": "long above 71000, stop 69500, target 73000",
           "strength": "moderate"}
    row.update(kw)
    return row


def _qualify(rows, tmp_path, assets=("BTC", "ETH", "SOL")):
    return xs.qualify(rows, NOW, assets, tmp_path)


def test_a_clean_setup_is_kept(tmp_path):
    _seed_cache(tmp_path)
    kept, rejected = _qualify([_row()], tmp_path)
    assert len(kept) == 1 and rejected == {}


def test_every_guard_rejects_with_its_own_counted_reason(tmp_path):
    """Chaque motif est compté : sans les agrégats, la dérive de Grok
    est invisible (siège ChatGPT, round daily-x-setups-v1)."""
    _seed_cache(tmp_path)
    cases = [
        (_row(asset="PEPE"), "unresolvable_instrument"),
        (_row(direction="neutral"), "no_direction"),
        (_row(url=None), "no_url"),
        (_row(entry=None), "no_levels"),
        # long avec stop AU-DESSUS de l'entrée : plan incohérent.
        (_row(inval=72000.0), "incoherent_plan"),
        # short avec cible au-dessus de l'entrée : incohérent aussi.
        (_row(direction="short", entry=71000.0, inval=72000.0,
              target=71500.0), "incoherent_plan"),
    ]
    for row, reason in cases:
        kept, rejected = _qualify([row], tmp_path)
        assert kept == [] and rejected == {reason: 1}, (reason, rejected)


def test_a_level_too_far_from_spot_is_a_hallucination_guard(tmp_path):
    """LA garde (4/4). 5 % majors / 10 % alts — le chiffre délégué par
    Vincent (« prends le chiffre qui a le plus de sens »), milieu
    argumenté des trois propositions des sièges (0,8 / 5-10 / 15)."""
    _seed_cache(tmp_path, "BTC", 70000.0)
    _seed_cache(tmp_path, "SOL", 200.0, wiggle=0.5)
    # BTC à 5 % : 73 400 (+4,9 %) passe, 73 600 (+5,1 %) est rejeté.
    kept, _ = _qualify([_row(entry=73400.0, inval=72000.0,
                             target=76000.0)], tmp_path)
    assert len(kept) == 1
    kept, rejected = _qualify([_row(entry=73600.0, inval=72000.0,
                                    target=76000.0)], tmp_path)
    assert kept == [] and rejected == {"level_too_far_from_spot": 1}
    # SOL (alt) à 10 % : 219 (+9,5 %) passe, 221 (+10,5 %) non.
    ok = _row(asset="SOL", entry=219.0, inval=210.0, target=240.0)
    far = _row(asset="SOL", entry=221.0, inval=210.0, target=240.0)
    kept, _ = _qualify([ok], tmp_path)
    assert len(kept) == 1
    kept, rejected = _qualify([far], tmp_path)
    assert rejected == {"level_too_far_from_spot": 1}


def test_an_already_touched_level_is_rejected(tmp_path):
    """Siège Claude : un niveau déjà pris avant la capture rend le
    « toucher » ambigu — le fill mesuré ne serait pas celui du plan."""
    _seed_cache(tmp_path)                      # la matinée couvre ±20
    kept, rejected = _qualify([_row(entry=70010.0, inval=69300.0,
                                    target=70800.0)], tmp_path)
    assert kept == [] and rejected == {"already_touched": 1}


def test_no_local_tape_refuses_rather_than_guesses(tmp_path):
    """R-05 : l'absence de donnée n'est pas une donnée. Sans cache
    local, le spot est invérifiable — on refuse, on ne devine pas."""
    kept, rejected = _qualify([_row()], tmp_path)
    assert kept == [] and rejected == {"no_local_tape": 1}


def test_a_missing_target_gets_a_marked_2r_default(tmp_path):
    _seed_cache(tmp_path)
    kept, _ = _qualify([_row(target=None)], tmp_path)
    assert len(kept) == 1
    assert kept[0]["target"] == 71000.0 + 2 * (71000.0 - 69500.0)
    assert kept[0]["default_target"] is True


def test_expiry_defaults_to_end_of_day_and_caps_at_24h():
    """Vincent : « périmé le lendemain ». Horizon déclaré respecté,
    sinon fin de journée UTC, jamais plus de 24 h."""
    assert xs._expiry_ts({}, NOW) == DAY + xs.S.DAY_S
    assert xs._expiry_ts({"horizon_h": 4}, NOW) == NOW + 4 * 3600
    assert xs._expiry_ts({"horizon_h": 72}, NOW) == NOW + 24 * 3600
    assert xs._expiry_ts({"horizon_h": "n/a"}, NOW) == DAY + xs.S.DAY_S


def test_the_card_id_dedupes_the_1300_recapture_of_the_morning_post():
    """Le tir de 13:00 qui re-voit le post du matin retombe sur le MÊME
    id : le dédoublonnage est une propriété, pas une discipline."""
    row = {"accounts": [{"handle": "@Alice"}], "asset": "BTC",
           "direction": "long", "entry": 71000.0}
    assert xs.card_id_for(row, NOW) == xs.card_id_for(row, NOW + 7 * 3600)
    other_day = xs.card_id_for(row, NOW + 24 * 3600)
    assert other_day != xs.card_id_for(row, NOW)


def test_the_card_carries_the_goal_fields_author_and_setup_type(tmp_path):
    """Le but de Vincent — « des setups qui marchent et des traders qui
    performent » — dicte le schéma : la carte porte l'AUTEUR et le TYPE
    DE SETUP, pour que la lecture classe les deux. Plus le marquage
    d'honnêteté : ruleset dédié, source llm-extracted, fenêtre."""
    _seed_cache(tmp_path)
    kept, _ = _qualify([_row()], tmp_path)
    card = xs.to_card(kept[0], NOW, "0633")
    assert card["ruleset"] == "x-setups-1.0"
    assert card["management"] is None            # sémantique TOUCH
    ctx = card["context"]
    assert ctx["author"] == "@alice"
    assert ctx["family"] == "breakout-retest"
    assert ctx["source"] == "llm-extracted"
    assert ctx["fenetre_capture"] == "0633"
    assert ctx["post_url"].startswith("https://x.com/")
    assert card["entry_zone"] == {"min": 71000.0, "max": 71000.0}


def test_capture_end_to_end_journals_and_counts(tmp_path):
    _seed_cache(tmp_path)
    journal = tmp_path / "filtered.jsonl"
    answer = json.dumps([_row(),                       # gardé
                         _row(url=None),               # rejeté no_url
                         _row(entry=70010.0)])         # rejeté touché
    result = xs.capture("0633", NOW, journal, tmp_path,
                        caller=lambda q, f: answer, write=True)
    assert result["seen"] == 3 and result["emitted"] == 1
    assert result["rejected"] == {"no_url": 1, "already_touched": 1}
    from openinterests.cards import journal as journal_mod
    events = journal_mod.load_events(journal)
    assert len(events) == 1
    card = events[0]["card"] if "card" in events[0] else events[0]
    assert card["card_id"].startswith("xs-")
    # le second tir re-voyant le même post ne double rien
    result2 = xs.capture("1300", NOW + 7 * 3600, journal, tmp_path,
                         caller=lambda q, f: json.dumps([_row()]),
                         write=True)
    assert result2["emitted"] == 0
    assert result2["rejected"] == {"duplicate": 1}


def test_the_question_is_fixed_and_reports_rather_than_judges():
    for w in ("0633", "1300"):
        q = xs.question(w)
        assert "TROIS appels" in q
        assert "Ne filtre pas sur la qualité" in q
        assert "n'invente jamais" in q
        assert "TRADERS QUI PERFORMENT" in q


def test_the_venue_clause_is_one_predicate_that_actually_sorts_cards():
    """La carte se résout sur NOS bougies 5m (le scan), jamais sur le
    fetcher HL du pipeline — et les deux résolveurs appliquent LE MÊME
    prédicat, l'un étant la négation exacte de l'autre.

    CONSTAT [Q5] DU GATE QA : la version précédente cherchait un
    SYMBOLE dans le texte des deux fichiers, jamais n'appelait le
    filtre. Un test textuel épingle une orthographe, pas un
    comportement — et le défaut visé (deux surfaces qui divergent) se
    manifeste précisément à l'exécution.
    """
    import importlib.util as ilu

    from openinterests.cards.ruleset import X_SETUPS_RULESET, is_scan_card

    # Le prédicat trie vraiment, sur des cartes construites ici.
    x_card = {"ruleset": X_SETUPS_RULESET, "management": {"entry": "touch"}}
    scan_card = {"ruleset": "intraday-2.8", "management": {"entry": "at_signal"}}
    brief_card = {"ruleset": "swing-2.3", "management": {"entry": "touch"}}
    assert is_scan_card(x_card) is True
    assert is_scan_card(scan_card) is True
    assert is_scan_card(brief_card) is False
    # Une carte sans bloc `management` (les cartes x-setups en portent
    # None) ne doit pas exploser le filtre.
    assert is_scan_card({"ruleset": X_SETUPS_RULESET,
                         "management": None}) is True

    # Et les DEUX résolveurs tiennent le MÊME objet fonction, pas une
    # copie qui lui ressemble — l'assertion d'identité est ce qui ferme
    # la surface jumelle (même discipline que test_ruleset_stamps.py).
    for script in ("daily_brief.py", "intraday_scan.py"):
        spec = ilu.spec_from_file_location(f"_{script}", REPO / "scripts" / script)
        mod = ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert mod.is_scan_card is is_scan_card, script


def test_the_runners_fire_both_windows():
    """Câblage ET exécutabilité ([Q5] du gate : un grep de texte source
    passerait même si le script n'existait pas ou plantait à l'import).
    Le smoke `--prompt` exécute réellement analysis/x_setups.py dans un
    sous-processus — zéro réseau, zéro écriture."""
    import subprocess
    r = subprocess.run(
        [sys.executable, str(REPO / "analysis" / "x_setups.py"),
         "--window", "0633", "--prompt"],
        capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert "TROIS appels" in r.stdout
    daily = (REPO / "deploy" / "run-daily.sh").read_text(encoding="utf-8")
    i = daily.index("x_setups.py")
    assert "--window 0633" in daily[i:i + 120]
    assert "|| true" in daily[i:i + 160]
    intraday = (REPO / "deploy" / "run-intraday.sh").read_text(
        encoding="utf-8")
    j = intraday.index("x_setups.py")
    assert "--window 1300" in intraday[j:j + 120]
    assert "|| true" in intraday[j:j + 160]
