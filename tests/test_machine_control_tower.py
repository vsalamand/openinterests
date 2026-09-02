"""Le générateur de Control Tower — la vue régénérée depuis les sources.

`docs/MACHINE-V2.md` §4 : « le JSONL est la vérité, le MD est une vue ».
Une vue qui ne se régénère pas est un document que quelqu'un met à jour de
mémoire, c'est-à-dire un document faux à retardement.

OBJECTION 3 : plus AUCUN fait n'est injecté à la main. `render` prend les
deux sources append-only et rien d'autre — il n'existe pas de paramètre
par lequel un appelant pourrait taper un chiffre sur la page.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from openinterests.research.machine import control_tower as CT  # noqa: E402
from openinterests.research.machine import facts as F           # noqa: E402
from openinterests.research.machine import registry as R        # noqa: E402

TOWER = ROOT / "docs" / "machine" / "CONTROL-TOWER.md"


def _line(**kw):
    base = {"ts": "2026-09-01T07:00:00Z", "program": "M2",
            "candidate": "M2-C1", "event": "stage_enter",
            "commit": "abc1234", "sha_bundle": "abcdef0123456789",
            "capital_engaged_usd": 0, "capital_max_loss_usd": 0,
            "outcomes": "visible", "next_gate": "S1 gate",
            "next_gate_earliest": "2026-09-03", "status": "EXPLORING",
            "owner_action": None}
    base.update(kw)
    base.setdefault("stage", "S_" + str(base.get("status")))
    return base


REG = R.load(R.DEFAULT_PATH)
FACTS = F.load(F.DEFAULT_PATH)

#: THE REGISTRY AS IT STOOD BEFORE THE FIRST V2 FREEZE — the grandfathered
#: M1-C1 seed line, and nothing else.
#:
#: The counter tests below are UNIT tests of `counters`, not assertions
#: about today's state of the machine. Written against the live file, they
#: broke the day the first candidate was frozen — and a test that has to be
#: re-fixed every time the machine advances teaches the reader to re-fix it
#: rather than to read it. Derived from the live file rather than typed, so
#: it cannot drift from the real seed's shape.
#:
#: The handful of tests that DO assert today's state say so in their name
#: and read `REG` directly.
SEED = [e for e in REG if e.get("candidate") == "M1-C1"]


def _asof(when="2026-09-01T00:00:00Z"):
    """L'horloge de la page, DÉCLARÉE — comme dans la vraie source."""
    return {"kind": "as_of", "ts": "2026-09-01T07:30:00Z", "as_of": when,
            "source": "fixture"}


# --------------------------------------- plus rien n'est injecté à la main

def test_render_takes_only_append_only_sources():
    """Il ne doit exister AUCUN paramètre par lequel taper un chiffre sur
    la page — c'est l'objection 3 dans sa forme la plus courte.

    Trois sources depuis §1.0bis : `PREREGISTRATIONS.jsonl` s'ajoute parce
    que les métriques 2 et 3 démarrent à `programme_open`, qui n'existe
    que là. La propriété n'a pas changé — le nombre de sources n'a jamais
    été la garantie, leur NATURE l'est : append-only, committée, hachée.
    Un quatrième paramètre libre serait la régression."""
    import inspect
    params = list(inspect.signature(CT.render).parameters)
    assert params == ["reg_entries", "fact_entries", "prereg_entries"], params


def test_the_selection_denominator_is_computed_not_typed():
    """§4.2 appelle ce compteur « l'anti-multiple-testing rendu visible ».
    Un nombre tapé sur une page n'est pas visible, il est affirmé. Il vaut
    4 = H1, H2, H-R1 (gels sans transition FROZEN) + M1-C1."""
    c = CT.counters(SEED, FACTS)
    assert c["frozen_since_origin"] == 4
    assert {r["candidate"] for r in c["denominator_rows"]} == {
        "H1", "H2", "H-R1", "M1-C1"}


def test_removing_a_freeze_fact_moves_the_denominator():
    """La preuve que le 4 est calculé : il suit sa source."""
    fewer = [e for e in FACTS
             if not (e.get("kind") == "freeze"
                     and e.get("candidate") == "H2")]
    assert CT.counters(SEED, fewer)["frozen_since_origin"] == 3


def test_a_candidate_that_only_EXPLORES_is_not_counted_as_frozen():
    """OBJECTION 2. Le compteur s'intitule « candidats GELÉS depuis
    l'origine ». Un candidat qui n'a fait qu'entrer en EXPLORING n'a ni T0,
    ni bundle hashé, ni rien avec quoi exercer une pression de sélection.
    La version précédente le comptait — et un test le CONSACRAIT."""
    reg = SEED + [_line(candidate="M2-C1", status="EXPLORING")]
    assert CT.counters(reg, FACTS)["frozen_since_origin"] == 4


def test_the_first_freeze_raises_the_denominator_exactly_once():
    facts = FACTS + [_asof("2026-09-02T00:00:00Z")]
    reg = SEED + [_line(candidate="M2-C1", status="EXPLORING"),
                  _line(candidate="M2-C1", status="FROZEN")]
    assert CT.counters(reg, facts)["frozen_since_origin"] == 5
    # ...et aucune transition ULTÉRIEURE ne le recompte.
    reg += [_line(candidate="M2-C1", status="STRESSED"),
            _line(candidate="M2-C1", status="SHADOW"),
            _line(candidate="M2-C1", status="SHADOW", event="look")]
    assert CT.counters(reg, facts)["frozen_since_origin"] == 5


def test_m1c1_stays_counted_through_its_grandfathered_exception():
    """Il n'a AUCUNE ligne FROZEN au registre — il est compté parce que le
    fichier de faits porte son gel."""
    assert not any(e.get("status") == "FROZEN" for e in SEED)
    assert "M1-C1" in {r["candidate"] for r in
                       CT.counters(SEED, FACTS)["denominator_rows"]}


# ------------------------------------------------------------ compteurs

def test_m_is_derived_from_the_registry_because_it_is_a_gate_input():
    """§4.2 : « M n'est plus documentaire : c'est un input de gate
    (S4.10) ». Un M tenu à la main est un seuil de gate qui dérive."""
    entries = [_line(candidate="A", status="MICRO_LIVE"),
               _line(candidate="B", status="MICRO_LIVE"),
               _line(candidate="A", status="CHAMPION"),
               _line(candidate="C", status="SHADOW")]
    assert CT.counters(entries, [])["m_s4"] == 2


def test_dead_candidates_stop_consuming_the_envelope():
    entries = [_line(candidate="A", status="MICRO_LIVE",
                     capital_engaged_usd=1000, capital_max_loss_usd=250),
               _line(candidate="B", status="MICRO_LIVE",
                     capital_engaged_usd=1000, capital_max_loss_usd=250),
               _line(candidate="A", status="KILLED", event="kill",
                     capital_engaged_usd=0, capital_max_loss_usd=0)]
    c = CT.counters(entries, [])
    assert c["capital_engaged_usd"] == 1000
    assert c["capital_max_loss_usd"] == 250


def test_the_kill_rate_carries_its_denominator():
    """OBJECTION 3 : un compte de kills sans dénominateur ne dit rien.
    §4.2 demande si un stage tue trop ou pas assez, et ni l'une ni l'autre
    question n'a de réponse sans combien de candidats y sont entrés."""
    entries = [_line(candidate="A", status="STRESSED"),
               _line(candidate="B", status="STRESSED"),
               _line(candidate="A", status="KILLED", event="kill",
                     stage="S_STRESSED", verdict_kind="battery_kill")]
    rate = CT.counters(entries, [])["kill_rate"]
    assert rate["S_STRESSED"] == {"killed": 1, "entered": 2}
    # `verdict_kind` n'est pas décoratif : sans lui le terminal est
    # NON DÉCLARÉ, et un motif non déclaré ne compte ni comme verdict de
    # batterie ni comme invalidation — fail-closed, il se voit au lieu de
    # se ranger du côté qui arrange.
    undeclared = entries[:2] + [_line(candidate="A", status="KILLED",
                                      event="kill", stage="S_STRESSED")]
    assert CT.counters(undeclared, [])["kill_rate"]["S_STRESSED"][
        "killed"] == 0


def test_m1c1_does_not_contaminate_the_V2_kill_rate():
    """OBJECTION 3. M1-C1 tourne sous son protocole propre, avec ses
    propres gates : le compter diluerait le taux des vrais challengers
    avec un candidat que ces stages n'ont jamais jugé."""
    assert CT.counters(SEED, FACTS)["kill_rate"] == {}
    # prose enveloppée à 76 colonnes : on compare le texte normalisé
    assert "aucun candidat V2 n'a encore traversé de stage" in \
        " ".join(CT.render(SEED, FACTS).split())


def test_a_real_V2_candidate_creates_the_first_denominator():
    reg = SEED + [_line(candidate="M2-C1", status="EXPLORING"),
                  _line(candidate="M2-C1", status="FROZEN"),
                  _line(candidate="M2-C1", status="STRESSED")]
    facts = FACTS + [_asof("2026-09-02T00:00:00Z")]
    rate = CT.counters(reg, facts)["kill_rate"]
    assert rate["S_STRESSED"] == {"killed": 0, "entered": 1}
    assert "S_SHADOW" not in rate, "M1-C1 s'est réinvité dans la santé V2"


def test_the_two_counter_families_disagree_and_that_is_the_point():
    """LE PRINCIPE, ÉPINGLÉ. Pression de sélection = machine-wide et
    agnostique au protocole (M1-C1 dedans) ; santé du pipeline = strictement
    V2 (M1-C1 dehors). Le jour où les deux s'accordent par construction,
    l'une des deux a cessé de mesurer quoi que ce soit."""
    c = CT.counters(SEED, FACTS)
    assert "M1-C1" in {r["candidate"] for r in c["denominator_rows"]}
    assert "M1-C1" in c["throttle_candidates"]   # il consomme un slot
    assert c["kill_rate"] == {}                  # pas en santé V2


# ------------------------------------------------- fenêtre glissante

def test_every_historical_freeze_is_anchored_to_a_rule_fixing_event():
    """OBJECTION 1, condition (1). Chaque `frozen_at` historique est relié à
    un événement IMMUABLE qui fige effectivement les règles du candidat, et
    la source le cite. Les fins de fenêtres de données (Research-1/2) ne
    sont PAS des événements de gel : elles sont ANTÉRIEURES aux commits qui
    ont figé ces règles, donc n'en sont même pas des bornes supérieures.
    Une borne qui sous-estime n'est pas une borne."""
    anchors = {"H1": "4e5c1f5", "H2": "4e5c1f5", "H-R1": "8b8cffa",
               "M1-C1": "719407c"}
    for f in F.freezes(FACTS):
        src = f["source"]
        assert anchors[f["candidate"]] in src, (f["candidate"], src)
        assert F.parse_iso(f["frozen_at"]) is not None
        assert f["frozen_at_is_upper_bound"] is False


def test_no_data_window_end_is_used_as_a_freeze_date():
    """OBJECTION 1, condition (2). Les dates de fin de Research-1
    (2025-08-31) et Research-2 (2026-05-31) ne doivent plus apparaître
    nulle part comme date ou borne de gel."""
    banned = ("2025-08-31", "2026-05-31")
    for f in F.freezes(FACTS):
        assert not any(str(f["frozen_at"]).startswith(b) for b in banned), f


def test_the_throttle_is_exceeded_and_the_page_says_so_loudly():
    """OBJECTION 1, conditions (3) et (4). Les QUATRE gels sont datés du
    2026-08-31 par leurs ancres sourcées, donc tous dans la fenêtre de 30
    jours au 2026-09-01 : le frein vaut 4/2, DÉPASSÉ. Un frein franchi qui
    s'affiche comme respecté est le pire état de cette page."""
    c = CT.counters(REG, FACTS)
    assert c["throttle_used"] == 4 and c["throttle_max"] == 2
    assert c["throttle_exceeded"] is True
    assert sorted(c["throttle_candidates"]) == ["H-R1", "H1", "H2", "M1-C1"]
    page = " ".join(CT.render(REG, FACTS).split())
    assert "PLAFOND §5 DÉPASSÉ" in page
    assert "4/2" in page


def test_an_unexceeded_throttle_reads_plainly():
    """La ligne bruyante ne doit pas devenir le décor permanent : sous le
    plafond, la page redevient sobre."""
    reg = [_line(candidate="A", status="FROZEN", ts="2026-08-28T00:00:00Z")]
    page = CT.render(reg, [_asof()])
    assert "DÉPASSÉ" not in page and "**Throttle gels** : 1/2" in page


def test_the_throttle_is_a_real_rolling_window_not_the_whole_history():
    """Le throttle §5 est « ≤ 2 / mois GLISSANT ». Compter toute
    l'histoire bloquerait la machine pour toujours après deux candidats."""
    reg = [_line(candidate="OLD", status="FROZEN", ts="2026-01-05T00:00:00Z"),
           _line(candidate="NEW", status="FROZEN", ts="2026-08-28T00:00:00Z"),
           _line(candidate="REF", status="EXPLORING",
                 ts="2026-09-01T00:00:00Z")]
    c = CT.counters(reg, [_asof()])
    assert c["throttle_used"] == 1, c
    assert c["frozen_since_origin"] == 2       # REF n'est pas gelé


def test_an_unparseable_freeze_date_RAISES_and_is_never_skipped():
    """OBJECTION 2, condition (3). Le calcul faisait `continue` : un gel à
    date illisible disparaissait du frein, soustrayant en silence un slot
    à la protection anti-multiple-testing."""
    facts = [{"kind": "freeze", "ts": "2026-09-01", "candidate": "X",
              "program": "P", "frozen_at": "2026-13-45",
              "frozen_at_is_upper_bound": False, "source": "s"}, _asof()]
    reg = [_line(candidate="REF", status="EXPLORING",
                 ts="2026-09-01T00:00:00Z")]
    with pytest.raises(CT.TowerError) as e:
        CT.counters(reg, facts)
    assert "inanalysable" in str(e.value)


def test_an_upper_bound_inside_the_window_REFUSES_instead_of_guessing():
    """UNE BORNE NE PEUT PAS TRANCHER UN FREIN. Plus aucun fait committé
    n'en porte — mais `frozen_at_is_upper_bound` reste un champ REQUIS dont
    `true` est une valeur légale, et cette garde est ce qui rend `true`
    sûr. La retirer en gardant le champ laisserait une borne décider du
    frein en silence : la garde protège un état atteignable, elle n'est pas
    morte."""
    facts = [{"kind": "freeze", "ts": "2026-09-01", "candidate": "X",
              "program": "P", "frozen_at": "2026-08-28",
              "frozen_at_is_upper_bound": True, "source": "s"}, _asof()]
    reg = [_line(candidate="REF", status="EXPLORING",
                 ts="2026-09-01T00:00:00Z")]
    with pytest.raises(CT.TowerError) as e:
        CT.counters(reg, facts)
    assert "indécidable" in str(e.value)


def test_an_upper_bound_outside_the_window_is_decidable():
    facts = [{"kind": "freeze", "ts": "2026-09-01", "candidate": "X",
              "program": "P", "frozen_at": "2025-01-01",
              "frozen_at_is_upper_bound": True, "source": "s"}, _asof()]
    reg = [_line(candidate="REF", status="EXPLORING",
                 ts="2026-09-01T00:00:00Z")]
    assert CT.counters(reg, facts)["throttle_used"] == 0


def test_an_unrelated_note_dated_later_MOVES_NOTHING():
    """LA REPRODUCTION EXACTE DU DÉFAUT, telle que le coordinateur l'a
    trouvée. `as_of` était le max des horodatages de TOUS les faits, donc
    ajouter cette note — l'action la plus anodine qu'offre la source —
    faisait glisser la fenêtre au-delà des quatre gels et retournait le
    frein §5 de 4/2 DÉPASSÉ à 0/2 respecté. Aucun gel n'avait expiré.

    Une grandeur décisionnelle se DÉCLARE ; elle ne se déduit pas d'un
    maximum sur des faits sans rapport.

    Corrigé une deuxième fois : ne pas déplacer l'horloge ne suffisait
    pas. La note était encore INTÉGRÉE à une page se déclarant arrêtée au
    1er septembre — arrêtée à une date, rapportant le 5 octobre. C'est
    maintenant un refus : l'horloge et les faits doivent être cohérents,
    pas seulement distincts."""
    note = {"kind": "machine_note", "slot": "kpi", "text": "note anodine",
            "ts": "2026-10-05T00:00:00Z"}
    # Pas de date en dur : l'horloge avance légitimement à chaque mandat,
    # et ce qui est épinglé est l'INVARIANCE, pas la valeur du jour.
    assert CT.as_of(FACTS) == CT.as_of(FACTS + [note])
    assert CT.as_of(FACTS) != "2026-10-05"
    with pytest.raises(CT.TowerError) as e:
        CT.counters(REG, FACTS + [note])
    assert "POSTÉRIEURES" in str(e.value)
    assert CT.counters(REG, FACTS)["throttle_used"] == 4


def test_as_of_is_declared_and_only_an_as_of_fact_can_answer_for_it():
    """Condition (2) : explicite, jamais déduit. Seul le kind `as_of`
    répond — ni le registre, ni un budget, ni une note."""
    import inspect
    assert list(inspect.signature(CT.as_of).parameters) == ["fact_entries"]
    assert CT.as_of([_asof("2026-11-20T00:00:00Z")]) == "2026-11-20"
    noise = [{"kind": "machine_note", "slot": "kpi", "text": "x",
              "ts": "2027-01-01T00:00:00Z"},
             {"kind": "program_budget", "ts": "2027-01-01T00:00:00Z",
              "program": "M1", "label": "M1", "trials_used": 1,
              "trials_budget": 20, "days_used": 1, "days_budget": 2,
              "note": "n"}]
    assert CT.as_of(noise) == ""
    assert CT.as_of(noise + [_asof()]) == "2026-09-01"


def test_the_last_declared_as_of_wins_like_every_other_correction():
    assert CT.as_of([_asof(), _asof("2026-12-01T00:00:00Z")]) == "2026-12-01"


def test_a_missing_as_of_refuses_rather_than_inventing_a_clock():
    reg = [_line(candidate="A", status="FROZEN", ts="2026-08-28T00:00:00Z")]
    with pytest.raises(CT.TowerError) as e:
        CT.counters(reg, [])
    assert "`as_of` déclaré" in str(e.value)


def test_an_as_of_BEFORE_the_most_recent_freeze_is_refused():
    """Condition (3). Une page ne peut pas avoir été calculée avant
    l'événement qu'elle rapporte — et un `as_of` antidaté sortirait les
    gels récents de la fenêtre : le même sous-comptage par l'autre bout.

    Deux gardes distinctes protègent ce bout, et elles comparent des
    grandeurs différentes : l'une l'horloge contre les `ts` ENREGISTRÉS,
    l'autre l'horloge contre les `frozen_at` RÉELS. Sur les vraies
    sources, la première parle en premier ; la seconde est donc exercée
    isolément ci-dessous, sinon elle cesserait d'être testée."""
    with pytest.raises(CT.TowerError):
        CT.counters(REG, FACTS + [_asof("2026-08-01T00:00:00Z")])

    # Aucune entrée n'est postérieure à l'horloge ici : seule la garde des
    # gels peut parler, et elle doit parler.
    freeze = {"kind": "freeze", "ts": "2026-08-01T00:00:00Z",
              "candidate": "X", "program": "P",
              "frozen_at": "2026-08-31T00:00:00Z",
              "frozen_at_is_upper_bound": False, "source": "fixture"}
    facts = [freeze, {"kind": "as_of", "ts": "2026-08-15T00:00:00Z",
                      "as_of": "2026-08-15T00:00:00Z", "source": "fixture"}]
    with pytest.raises(CT.TowerError) as e:
        CT.counters([], facts)
    assert "ANTÉRIEUR" in str(e.value)


def test_the_real_source_declares_its_clock():
    """L'horloge de la vraie source est DÉCLARÉE, et c'est la DERNIÈRE
    déclaration qui fait foi — comme toute correction append-only ici.

    Épinglé sans date en dur : l'horloge avance à chaque mandat, et un
    littéral ferait de chaque avance une réparation de test plutôt qu'une
    décision. Ce qui doit tenir est la chaîne : dernier fait `as_of` →
    valeur rendue → aucune entrée postérieure."""
    declared = [e for e in FACTS if e.get("kind") == "as_of"]
    assert declared, "la source réelle ne déclare aucune horloge"
    assert F.as_of_declared(FACTS) == F.parse_iso(declared[-1]["as_of"])
    assert CT.as_of(FACTS) == F.parse_iso(
        declared[-1]["as_of"]).date().isoformat()
    CT.counters(REG, FACTS)          # cohérence horloge / entrées


def test_check_stays_deterministic_because_the_clock_is_committed():
    """Condition (4). L'horloge est un fait committé, pas celle de qui
    lance le générateur : deux rendus successifs sont identiques, et
    `--check` reste reproductible."""
    assert CT.build() == CT.build()
    assert TOWER.read_text(encoding="utf-8") == CT.build()


# ------------------------------------------------------- rendu, détails

def test_the_grandfathering_suffix_is_derived_from_the_line_itself():
    with_note = CT.render([_line(candidate="M1-C1", status="SHADOW",
                                 note="grandfathered: protocole propre")], [])
    without = CT.render([_line(candidate="M1-C1", status="SHADOW")], [])
    assert "S-SHADOW *(protocole propre, grandfathered)*" in with_note
    assert "grandfathered" not in without


def test_the_kpi_row_is_UNKNOWN_not_zeros():
    """Un 0 en time-to-first-real-risk se lirait comme « immédiat ».
    `UNKNOWN` n'est jamais `FLAT` (CLAUDE.md §5).

    Les cinq colonnes de tirets de R2 sont devenues cinq lignes nommées et
    CALCULÉES (§1.0bis, R3) — le détail vit dans
    `tests/test_machine_primary_metrics.py`. Ce qui est épinglé ici est
    l'invariant qui n'a pas bougé : jamais de 0 à la place d'un inconnu."""
    page = CT.render([], [])
    assert f"`{CT.UNKNOWN}`" in page
    assert "| 0 |" not in page


def test_the_programme_status_is_derived_from_the_registry():
    """Le statut d'un programme est ce que font ses candidats — pas une
    colonne qu'on remplit à côté."""
    page = CT.render(REG, FACTS)
    assert "| candidat en shadow |" in page


def test_the_render_is_deterministic():
    assert CT.render(REG, FACTS) == CT.render(REG, FACTS)


def test_prose_is_wrapped_but_table_rows_are_left_intact():
    for ln in CT.render(REG, FACTS).splitlines():
        if not ln.startswith("|"):
            assert len(ln) <= CT.WRAP, ln


def test_the_generated_page_carries_the_registrys_own_gate_text_verbatim():
    """Le générateur n'abrège JAMAIS le gate : une vue qui le résume laisse
    le lecteur discuter un gate qu'il n'a pas sous les yeux."""
    assert REG[-1]["next_gate"] in CT.render(REG, FACTS)


# --------------------------------------------- le générateur face au réel

def test_the_generator_refuses_to_draw_an_invalid_registry(tmp_path):
    bad = tmp_path / "REGISTRY.jsonl"
    bad.write_text(
        json.dumps(_line(candidate="A", status="SHADOW")) + "\n",
        encoding="utf-8")
    with pytest.raises(CT.TowerError) as e:
        CT.build(bad, F.DEFAULT_PATH)
    assert "INVALIDE" in str(e.value)


def test_the_generator_refuses_to_draw_invalid_facts(tmp_path):
    bad = tmp_path / "MACHINE-FACTS.jsonl"
    bad.write_text(json.dumps({"kind": "freeze", "ts": "2026-09-01"})
                   + "\n", encoding="utf-8")
    with pytest.raises(CT.TowerError) as e:
        CT.build(R.DEFAULT_PATH, bad)
    assert "MACHINE-FACTS" in str(e.value)


def test_the_committed_page_IS_the_generated_view():
    """L'OBJECTIF DE SORTIE DE L'OBJECTION 3. La page committée est
    exactement la sortie du générateur, sans qu'aucun fait ne soit injecté
    à la main. Ce test remplace celui qui épinglait un écart : il n'y en a
    plus."""
    assert TOWER.read_text(encoding="utf-8") == CT.build()


def test_the_real_page_carries_the_denominator_its_sources_compute():
    """Le reviewer l'exige explicitement : le compteur vient de la SOURCE,
    pas de la page.

    Épinglé comme une ÉGALITÉ entre le calcul et l'affichage, plus comme
    le littéral « 4 » : le dénominateur monte à chaque gel — il est monté à
    5 avec la ré-instanciation §5bis M1-C1-V2 — et un littéral aurait fait
    de chaque avance de la machine une réparation de test. Ce qui doit
    tenir n'a pas changé : la page ne peut pas afficher un nombre que ses
    sources ne produisent pas."""
    computed = CT.counters(REG, FACTS)["frozen_since_origin"]
    assert f"Candidats gelés depuis l'origine : {computed}" in \
        TOWER.read_text(encoding="utf-8")
    # Et il ne descend jamais : les quatre gels historiques sont toujours
    # là, quoi qu'il arrive après eux.
    assert computed >= 4


# ------------------------------------------------- la source des faits

def test_a_duplicate_freeze_is_refused():
    """Le dénominateur compte des candidats, pas des lignes. Un doublon
    gonflerait la pénalité de sélection — la seule direction qui n'est pas
    conservatrice, parce qu'elle fait paraître la machine plus prudente
    qu'elle ne l'est."""
    dup = FACTS + [dict(F.freezes(FACTS)[0])]
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl",
                                     delete=False) as fh:
        for e in dup:
            fh.write(json.dumps(e, sort_keys=True) + "\n")
        path = fh.name
    assert any("déjà déclaré gelé" in p for p in F.validate(path))


def test_a_note_slot_the_renderer_ignores_is_refused():
    """Une note dont le renderer ignore le slot disparaîtrait de la page :
    un fait perdu en silence, ce que ce fichier existe pour empêcher."""
    problems = F.validate_entry({"kind": "machine_note", "ts": "2026-09-01",
                                 "slot": "inventé", "text": "x"})
    assert any("slot inconnu" in p for p in problems)


def test_the_last_note_wins_because_a_correction_is_an_append():
    entries = [{"kind": "machine_note", "ts": "2026-09-01", "slot": "kpi",
                "text": "ancienne"},
               {"kind": "machine_note", "ts": "2026-09-02", "slot": "kpi",
                "text": "nouvelle"}]
    assert F.notes(entries)["kpi"] == "nouvelle"


def test_the_committed_facts_file_validates():
    assert F.validate(F.DEFAULT_PATH) == []


def test_append_of_a_duplicate_freeze_raises_BEFORE_writing_a_byte(tmp_path):
    """OBJECTION 4, et la récurrence exacte du défaut 2(d) du tour
    précédent : `append` validait la ligne seule ET le fichier existant,
    puis écrivait — sans jamais valider `existant + nouvelle`. Un doublon
    passait et rendait la source invalide APRÈS coup."""
    p = tmp_path / "MACHINE-FACTS.jsonl"
    for e in FACTS:
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(e, sort_keys=True, ensure_ascii=False) + "\n")
    before = p.read_bytes()
    dup = dict(F.freezes(FACTS)[0])
    with pytest.raises(F.FactsError) as e:
        F.append(dup, path=p)
    assert "déjà déclaré gelé" in str(e.value)
    assert p.read_bytes() == before, "refusé, mais la ligne a été écrite"
    assert F.validate(p) == []


def test_both_sources_share_ONE_append_only_guarantee():
    """Ré-implémenter une propriété de sûreté par module revient à la
    re-dériver, et la moitié des dérivations seront fausses — celle-ci
    l'a été deux fois. Elle vit désormais à un seul endroit."""
    from openinterests.research.machine import appendonly
    import inspect
    assert "append_validated" in inspect.getsource(R.append)
    assert "append_validated" in inspect.getsource(F.append)
    src = inspect.getsource(appendonly.append_validated)
    assert "existing" in src and "after" in src


def test_a_valid_append_still_goes_through(tmp_path):
    p = tmp_path / "MACHINE-FACTS.jsonl"
    F.append({"kind": "machine_note", "ts": "2026-09-02", "slot": "kpi",
              "text": "x"}, path=p)
    assert len(F.load(p)) == 1 and F.validate(p) == []


# ------------------- OBJECTION 2 : le schéma temporel de `freeze`

def test_a_freeze_without_an_explicit_bound_qualification_is_refused():
    """Condition (1). L'absence valait implicitement False : un enregistreur
    qui ne connaissait qu'une borne et omettait le champ affirmait
    silencieusement une date exacte, et le frein le croyait."""
    e = {"kind": "freeze", "ts": "2026-09-01", "candidate": "X",
         "program": "P", "frozen_at": "2026-08-31", "source": "s"}
    assert any("frozen_at_is_upper_bound" in p
               for p in F.validate_entry(e)), F.validate_entry(e)


def test_a_non_boolean_bound_qualification_is_refused():
    """Condition (4). « oui », 1, "false" : la nature d'une date de gel se
    déclare, elle ne se devine pas."""
    for bad in ("oui", 1, "false", None):
        e = {"kind": "freeze", "ts": "2026-09-01", "candidate": "X",
             "program": "P", "frozen_at": "2026-08-31",
             "frozen_at_is_upper_bound": bad, "source": "s"}
        assert F.validate_entry(e), bad


def test_false_is_accepted_because_it_is_a_real_answer():
    e = {"kind": "freeze", "ts": "2026-09-01", "candidate": "X",
         "program": "P", "frozen_at": "2026-08-31",
         "frozen_at_is_upper_bound": False, "source": "s"}
    assert F.validate_entry(e) == []


def test_a_date_starting_with_20_but_unparseable_is_refused():
    """Condition (2). « commence par 20 » n'est pas un contrôle de date :
    2026-13-45 commence par 20."""
    for bad in ("2026-13-45", "2026-99-99", "20 août", "2026-08-31T99:00"):
        e = {"kind": "freeze", "ts": "2026-09-01", "candidate": "X",
             "program": "P", "frozen_at": bad,
             "frozen_at_is_upper_bound": False, "source": "s"}
        assert any("instant ISO analysable" in p
                   for p in F.validate_entry(e)), bad


def test_one_parser_is_shared_by_both_modules():
    """Deux parseurs finiraient par diverger, et une date passerait la
    validation avant d'échouer au point d'usage.

    Le registre a été le contre-exemple : il gardait son propre « commence
    par 20 » pendant que les faits avaient un vrai parseur. Le parseur vit
    donc désormais dans `appendonly`, à côté de la garantie d'append, et
    les trois modules pointent sur le MÊME objet."""
    assert CT._dt is F.parse_iso is R.parse_iso


# ---------------------------------------------------------------- clock
# The §5 brake has now been attacked four times, always in the same
# direction: under-counting, the direction that grants permission. These
# tests stop enumerating routes and pin the PROPERTY instead.

def _as_of(declared, asserted):
    return {"kind": "as_of", "ts": asserted, "as_of": declared,
            "source": "test"}


def test_an_as_of_declared_AFTER_its_own_assertion_is_refused():
    """Écrire aujourd'hui « état au mois prochain » avancerait la fenêtre
    d'un mois sans qu'une seconde ne passe. Une horloge ne devance pas la
    main qui la règle."""
    bad = _as_of("2026-10-05T00:00:00Z", "2026-09-01T08:00:00Z")
    problems = F.validate_entry(bad)
    assert any("POSTÉRIEUR à son propre ts" in p for p in problems), problems
    assert F.validate_entry(_as_of("2026-09-01T00:00:00Z",
                                   "2026-09-01T08:00:00Z")) == []


def test_a_ts_that_merely_starts_with_20_is_refused():
    """`2026-13-45` commence par 20. Un horodatage qui ne s'analyse pas ne
    peut pas garder une fenêtre."""
    bad = {"kind": "machine_note", "slot": "kpi", "text": "x",
           "ts": "2026-13-45"}
    assert any("instant ISO analysable" in p for p in F.validate_entry(bad))


def test_the_four_temporal_scenarios():
    """Les quatre scénarios exigés par la revue, dans l'ordre."""
    # (a) source réelle -> 4/2 dépassé
    real = CT.counters(REG, FACTS)
    assert (real["throttle_used"], real["throttle_exceeded"]) == (4, True)

    # (b) note future SANS avancement cohérent de l'horloge -> refus
    note = {"kind": "machine_note", "slot": "kpi", "text": "n",
            "ts": "2026-10-05T00:00:00Z"}
    with pytest.raises(CT.TowerError):
        CT.counters(REG, FACTS + [note])

    # (c) as_of futur déclaré par un ts antérieur -> refus à la source
    assert F.validate_entry(_as_of("2026-10-05T00:00:00Z",
                                   "2026-09-01T08:00:00Z")) != []

    # (d) avancement COHÉRENT au-delà de la fenêtre -> la baisse est permise
    honest = _as_of("2026-10-05T00:00:00Z", "2026-10-05T00:00:00Z")
    assert F.validate_entry(honest) == []
    later = CT.counters(REG, FACTS + [honest])
    assert later["throttle_used"] == 0, "un avancement honnête doit compter"
    assert later["throttle_exceeded"] is False


def test_THE_PROPERTY_no_licit_append_can_lower_the_brake():
    """LA PROPRIÉTÉ, pas ses violations connues.

    Seul un avancement explicite ET temporellement cohérent de l'état
    déclaré peut faire sortir un gel de la fenêtre. On tente ici toutes
    les formes d'append licites qui ne sont PAS un tel avancement : aucune
    ne doit faire baisser le compteur — soit elle le laisse intact, soit
    elle fait refuser la vue. Les deux sont des issues sûres ; rendre un
    compteur plus bas ne l'est pas.
    """
    base = CT.counters(REG, FACTS)["throttle_used"]
    candidates = [
        {"kind": "machine_note", "slot": "kpi", "text": "n",
         "ts": "2026-10-05T00:00:00Z"},
        {"kind": "machine_note", "slot": "kill_rate", "text": "n",
         "ts": "2026-09-01T09:00:00Z"},
        {"kind": "program_budget", "ts": "2026-09-01T09:00:00Z",
         "program": "M2", "label": "M2", "trials_used": 1,
         "trials_budget": 20, "days_used": 0.1, "days_budget": 2,
         "note": "n"},
        _as_of("2026-09-01T00:00:00Z", "2026-09-01T09:00:00Z"),
        _as_of("2026-08-20T00:00:00Z", "2026-09-01T09:00:00Z"),
    ]
    for extra in candidates:
        if F.validate_entry(extra):
            continue          # refusé à la source : issue sûre
        try:
            got = CT.counters(REG, FACTS + [extra])["throttle_used"]
        except CT.TowerError:
            continue          # refusé au rendu : issue sûre
        assert got >= base, (
            f"cet append licite a FAIT BAISSER le frein §5 : {extra}")


# ------------------------------------------- la deuxième source du temps
# La propriété avait été portée aux faits seulement. Le registre gardait
# son « commence par 20 », et la garde de la Tower ne jugeait que ce qui
# s'analysait : une transition datée n'importe comment passait sans être
# comparée à `as_of`.

def test_a_registry_ts_that_merely_starts_with_20_is_refused():
    """Condition (1). `2026-13-45` commence par 20."""
    bad = _line(ts="2026-13-45")
    problems = R.validate_schema(bad)
    assert any("instant ISO analysable" in p for p in problems), problems


def test_an_unparseable_registry_ts_cannot_be_SKIPPED_by_the_guard():
    """Condition (2). Défense en profondeur : même si une ligne illisible
    atteignait la Tower (fichier édité à la main), la garde refuse au lieu
    de la laisser passer sans comparaison."""
    with pytest.raises(CT.TowerError) as e:
        CT.counters(REG + [_line(ts="2026-13-45")], FACTS)
    assert "inanalysable" in str(e.value)


def test_a_registry_transition_dated_after_the_clock_refuses_the_view():
    """Condition (3). Une page arrêtée au 1er septembre ne peut pas
    rapporter une transition du 5 octobre, quelle que soit la source."""
    with pytest.raises(CT.TowerError) as e:
        CT.counters(REG + [_line(ts="2026-10-05T00:00:00Z")], FACTS)
    assert "POSTÉRIEURES" in str(e.value)


def test_a_registry_transition_on_the_SAME_DAY_stays_accepted():
    """Condition (4). La granularité est celle que la page affiche : la
    ligne seedée du registre est horodatée quelques heures après minuit du
    jour déclaré, et la refuser serait de la pédanterie, pas une
    protection."""
    c = CT.counters(REG + [_line(ts="2026-09-01T23:59:00Z")], FACTS)
    assert c["throttle_used"] == 4


def test_THE_PROPERTY_holds_on_BOTH_sources():
    """LA PROPRIÉTÉ, sur les deux sources qu'elle prétend couvrir.

    Le test précédent n'essayait que des appends de faits — il ne prouvait
    donc rien sur le registre, qui est l'autre moitié de la vue. On tente
    ici les formes licites des DEUX sources : aucune ne doit faire baisser
    le frein. Refus à la source ou refus au rendu sont deux issues sûres ;
    rendre un compteur plus bas ne l'est pas.
    """
    base = CT.counters(REG, FACTS)["throttle_used"]
    reg_appends = [
        _line(candidate="M2-C1", status="EXPLORING"),
        _line(candidate="M2-C1", status="EXPLORING",
              ts="2026-10-05T00:00:00Z"),
        _line(candidate="M2-C1", status="EXPLORING", ts="2026-13-45"),
        _line(candidate="M2-C1", status="FROZEN"),
        _line(candidate="M1-C1", status="SHADOW", event="look"),
    ]
    for extra in reg_appends:
        if R.validate_entries(REG + [extra]):
            continue                      # refusé à la source : issue sûre
        try:
            got = CT.counters(REG + [extra], FACTS)["throttle_used"]
        except CT.TowerError:
            continue                      # refusé au rendu : issue sûre
        assert got >= base, (
            f"cet append de REGISTRE a fait baisser le frein §5 : {extra}")
