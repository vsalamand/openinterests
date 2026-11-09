"""LE LECTEUR DE POSITION NULLE PROUVÉE — §6.4, sur des octets réels.

Contrat de preuve L3 v1.2 consolidé §6.4 et §5.6, **addendum 1.5**
(`a7849983e4eeae658e2ff4cdab3f92d6eec748733cc4886d12723b5e067f60d0`) ;
brief `docs/history/tranches/2026-09-09-lecteur-position-nulle-prouvee.md`.

L'INCERTITUDE QUE CETTE UNITÉ RÉDUIT
--------------------------------------
**Ce que la reprise a écrit permet-il de conclure ?** C1 rend `ARMED` en
toutes circonstances ; seul ce lecteur peut en sortir. Sans lui, aucune
tentative rompue ne redevient sûre et le rejeu de C2 n'a pas d'entrée.

LA FIXTURE DE C1 EST NON-ORACLE POUR CE LECTEUR
------------------------------------------------
Elle pilote `Executor.open_position` directement : son transcript brisé ne
porte **aucune ligne `plan`** — mesuré. Or la ligne `plan` est la moitié de
la définition d'identité engagée. Une fixture qui ne peut pas produire le
fait que le lecteur doit lire ne peut pas l'attester.

Les tentatives rompues d'ici viennent donc du **vrai `Pilot.run`**, monté
comme `tests/test_probe_pilot.py` le monte — autorisation sur disque,
doublure stricte, arbre git planté — et interrompu par `crash_harness`. Le
budget de panne se **cherche** : un nombre écrit en dur deviendrait faux à
la première écriture qui s'ajoute.

CE QUI EST PROUVÉ, ET CE QUI NE L'EST PAS
-------------------------------------------
**H** — ce que le lecteur conclut d'octets donnés. **Jamais T**. Le lecteur
n'appelle rien : aucune clé, aucun réseau, aucun transport.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_probe_pilot as PP                                     # noqa: E402
from crash_harness import crash_after                             # noqa: E402
from openinterests.research.machine import flat_proven as FP      # noqa: E402
from openinterests.research.machine import probe as R             # noqa: E402
from openinterests.research.machine import recovery as REC        # noqa: E402
from openinterests.research.machine import transcript as T        # noqa: E402
from openinterests.research.machine.wiring import Wiring          # noqa: E402


# ============================================================================
# LA FIXTURE — une campagne réelle, interrompue, puis reprise
# ============================================================================

@pytest.fixture(autouse=True)
def _an_arbitrary_clean_tree(tmp_path_factory, monkeypatch):
    """La sonde refuse de publier un commit quand l'arbre s'écarte de HEAD.
    Les tests tournent donc sur un arbre à eux — sinon leur verdict
    dépendrait de l'état du poste au lieu du code. Même garde, même
    plantation que `test_probe_pilot.py` : une seconde façon de planter un
    arbre divergerait le jour où l'une bouge."""
    monkeypatch.setattr(R, "_TREE",
                        PP._plant(tmp_path_factory.mktemp("arbre")))

def _crashed_campaign(tmp_root, *, landed=True):
    """Une campagne RÉELLE tuée en vol, transcript portant `plan` ET
    `call place`. Le budget se cherche : un nombre en dur deviendrait faux
    à la première écriture qui s'ajoute.

    `landed` choisit LE MOMENT DE LA MORT, et c'est une distinction
    normative, pas un détail de montage. La ligne `call` s'écrit AVANT
    l'appel : mourir entre les deux laisse une identité **engagée dont
    l'ordre n'est jamais parti**, que l'exchange rend `unknownOid` — §6.4
    la bloque, et c'est voulu. Mourir après laisse un ordre réellement au
    carnet, que la mise à plat annule et dont le statut devient terminal.
    Seul le second cas peut prouver ; le premier doit refuser.
    """
    for budget in range(4, 160):
        tmp = Path(tempfile.mkdtemp(dir=str(tmp_root)))
        piece = PP._campagne(tmp)
        try:
            with crash_after(budget, tmp):
                piece["pilot"].run()
        except BaseException:                             # noqa: BLE001
            pass                                          # le processus meurt
        directory = piece["attempts"] / "tentative-1"
        chemin = directory / "transcript.jsonl"
        if not chemin.is_file():
            continue
        etat = T.read(chemin)
        plans = [l for l in etat["lines"] if l.get("kind") == "plan"]
        places = [l for l in etat["lines"]
                  if l.get("kind") == "call" and l.get("verb") == "place"]
        if not (plans and places
                and REC.broken_measures(directory)["broken"]):
            continue
        if bool(piece["double"].resting) is not landed:
            continue
        piece["directory"] = directory
        return piece
    raise AssertionError(
        f"aucun budget ne produit une tentative rompue portant `plan` ET "
        f"`call place` avec landed={landed} — le harnais ne vise plus "
        f"l'instant qu'il annonce viser")


def _recover(piece):
    piece["recovered"] = REC.recover(
        directory=piece["directory"], journal_path=piece["journal"],
        transport=Wiring(network=piece["probe"].network,
                         account_address=piece["probe"].account,
                         signer=piece["double"],
                         http=piece["double"]).transport,
        plan=piece["probe"].plan, candidate=piece["probe"].label)
    return piece


#: LA CONSTRUCTION EST COÛTEUSE — une campagne complète par budget essayé,
#: et le budget se cherche. On la fait UNE fois par forme, et chaque test
#: reçoit une COPIE FRAÎCHE : les tests mutent les octets qu'ils lisent, et
#: deux tests qui partageraient le même répertoire se pollueraient.
_CONSTRUITES: dict = {}


def _source(tmp_path_factory, landed):
    if landed not in _CONSTRUITES:
        racine = tmp_path_factory.mktemp(f"source-{int(landed)}")
        _CONSTRUITES[landed] = _recover(
            _crashed_campaign(racine, landed=landed))
    return _CONSTRUITES[landed]


def _fresh(source, tmp_path):
    """Une copie du répertoire de tentative et de son journal."""
    directory = tmp_path / "tentative"
    shutil.copytree(source["directory"], directory)
    journal = tmp_path / "journal.jsonl"
    shutil.copy2(source["journal"], journal)
    return {**source, "directory": directory, "journal": journal}


@pytest.fixture
def repris(tmp_path_factory, tmp_path):
    """La campagne rompue APRÈS que l'ordre a atteint le carnet, PUIS la
    reprise de C1. C'est l'entrée nominale du lecteur."""
    return _fresh(_source(tmp_path_factory, True), tmp_path)


def _verdict(piece, **kw):
    kw.setdefault("probes_left", 1)
    return FP.verdict(directory=piece["directory"],
                      journal_path=piece["journal"],
                      plan=piece["probe"].plan, **kw)


def _recovery_lines(piece):
    return T.read(Path(piece["directory"]) / REC.RECOVERY_TRANSCRIPT)["lines"]


def _rewrite(path, lignes):
    """Réécrit un fichier de lignes JSON, chaîne NON recalculée."""
    Path(path).write_text("".join(json.dumps(l, ensure_ascii=False) + "\n"
                                  for l in lignes), encoding="utf-8")


def _rechain(lignes):
    """Recalcule `seq` et `prev_sha256` pour que la chaîne se relise.

    Sert aux cas d'INCOHÉRENCE SÉMANTIQUE : sans ce recalcul, le lecteur
    s'arrêterait sur « la chaîne ne se relit pas » et le test n'exercerait
    pas la branche qu'il annonce viser.
    """
    # LES RÉFÉRENCES SUIVENT LA RENUMÉROTATION. Une `answer` pointe sa
    # question par `call_seq` : insérer une ligne sans remapper casserait
    # toutes les correspondances suivantes, et le lecteur refuserait pour
    # une raison qui n'est pas celle que le test vise.
    mapping = {ligne.get("seq"): index for index, ligne in enumerate(lignes)}
    out = []
    for index, ligne in enumerate(lignes):
        neuf = dict(ligne)
        neuf["seq"] = index
        if neuf.get("call_seq") is not None:
            neuf["call_seq"] = mapping.get(neuf["call_seq"], neuf["call_seq"])
        if neuf.get("kind") == "answer":
            # L'EMPREINTE DU CORPS SUIT LE CORPS. Sans ce recalcul, une
            # ligne modifiée serait rejetée pour empreinte fausse — une
            # raison légitime, mais pas celle que le test annonce viser.
            neuf["body_sha256"] = T.digest_of(neuf.get("body"))
        neuf["prev_sha256"] = ("genesis" if index == 0
                               else T.digest_of(out[index - 1]))
        out.append(neuf)
    return out


# ============================================================================
# LA FIXTURE EST CE QUE LE BRIEF EXIGE — huit éléments de preuve
# ============================================================================

def test_the_fixture_carries_the_eight_required_facts(repris):
    """La preuve que la fixture peut attester ce que le lecteur doit lire.
    Sans ce test, un montage appauvri rendrait tous les autres verts sans
    qu'aucun n'ait exercé la définition de l'addendum 1.5."""
    brise = T.read(Path(repris["directory"]) / "transcript.jsonl")["lines"]
    plans = [l for l in brise if l.get("kind") == "plan"]
    places = [l for l in brise
              if l.get("kind") == "call" and l.get("verb") == "place"]

    assert plans, "1. aucune ligne `plan` réelle"
    assert places, "2. aucune ligne `call place` durable"
    assert Path(repris["journal"]).is_file(), "3. aucun journal L1"
    assert not T.read(Path(repris["directory"])
                      / "transcript.jsonl")["settled"], \
        "4. le point d'interruption n'a rien rompu"
    engagees = FP.engaged_identities(Path(repris["directory"]))
    assert len(engagees) >= 1, "5. aucune identité engagée"
    du_plan = {i["cloid"] for p in repris["probe"].plan
               for i in p["intentions"]}
    assert du_plan - engagees, "6. aucune identité du plan jamais engagée"
    assert repris["recovered"]["state"] == REC.ARMED


def test_the_c1_fixture_is_not_an_oracle_for_this_reader(tmp_path):
    """LE FAIT QUI JUSTIFIE TOUT LE MONTAGE. La fixture de C1 pilote
    l'exécuteur directement : son transcript ne porte aucune ligne `plan`,
    donc aucune identité ne peut y être engagée, donc elle ne peut ni
    prouver ni infirmer quoi que ce soit du §6.4."""
    import test_machine_recovery as C1
    _double, _plan, directory, _journal = C1._broken_attempt(tmp_path)

    brise = T.read(directory / "transcript.jsonl")["lines"]

    assert not [l for l in brise if l.get("kind") == "plan"]
    assert FP.engaged_identities(directory) == set(), \
        "la fixture de C1 produirait une identité engagée — le montage " \
        "réel de C1b ne serait alors plus nécessaire, et ce test doit le dire"


# ============================================================================
# §6.4 — LE CHEMIN NOMINAL, ET LE VERDICT VIENT DES FICHIERS
# ============================================================================

def test_a_complete_recovery_reads_as_flat_proven(repris):
    """LE CHEMIN NOMINAL, de bout en bout : campagne réelle interrompue,
    reprise, puis lecture. Le verdict est celui d'un lecteur relancé sur le
    répertoire, jamais celui que la reprise a rendu."""
    assert _verdict(repris)["state"] == FP.FLAT_PROVEN, \
        _verdict(repris).get("why")


def test_the_verdict_falls_with_the_file_it_reads(repris):
    """LA PREUVE QUE LE VERDICT VIENT DU DISQUE. Un verdict qui survivrait
    à la disparition du transcript venait de la mémoire, et disparaîtrait
    au redémarrage suivant sans que personne le sache."""
    assert _verdict(repris)["state"] == FP.FLAT_PROVEN

    (Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT).unlink()

    assert _verdict(repris)["state"] != FP.FLAT_PROVEN


def test_two_readings_of_the_same_bytes_agree(repris):
    """Le lecteur n'a aucune mémoire entre deux appels : c'est ce qui rend
    le verdict rejouable par un tiers sans rejouer la campagne."""
    assert _verdict(repris) == _verdict(repris)


def test_the_reader_never_calls_anything(repris):
    """Il est PUR. La doublure est l'oracle : son compteur d'appels ne
    bouge pas d'un cran pendant une lecture."""
    avant = len(repris["double"].bodies), len(repris["double"].orders)

    _verdict(repris)

    assert (len(repris["double"].bodies),
            len(repris["double"].orders)) == avant


# ============================================================================
# ADDENDUM 1.5 — L'IDENTITÉ ENGAGÉE, ET SES DEUX CONDITIONS CUMULATIVES
# ============================================================================

def test_a_never_engaged_identity_does_not_block(repris):
    """§6.4 borné par l'addendum 1.5 : un `unknownOid` sur une identité du
    plan JAMAIS ENGAGÉE est attendu, enregistré, NON BLOQUANT.

    C'est la clause qui rend `FLAT_PROVEN` atteignable : la plupart des
    identités du plan n'ont jamais été envoyées et répondent `unknownOid`.
    """
    lignes = _recovery_lines(repris)
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    inconnus = [l for l in lignes if l.get("kind") == "answer"
                and (appels.get(l.get("call_seq")) or {}).get("verb")
                == "orderStatus"
                and isinstance(l.get("body"), dict)
                and l["body"].get("status") == "unknownOid"]

    assert inconnus, "aucune identité jamais engagée n'a été interrogée"
    assert _verdict(repris)["state"] == FP.FLAT_PROVEN, \
        "les `unknownOid` attendus bloquent — l'addendum 1.5 n'est pas tenu"


def test_an_identity_needs_both_a_plan_line_and_a_place_call(repris):
    """Les deux conditions sont CUMULATIVES, et aucune ne se déduit de
    l'autre. On retire la ligne `plan` du transcript brisé, en rechaînant :
    l'identité cesse d'être engagée."""
    chemin = Path(repris["directory"]) / "transcript.jsonl"
    lignes = T.read(chemin)["lines"]
    assert FP.engaged_identities(Path(repris["directory"]))

    sans_plan = _rechain([l for l in lignes if l.get("kind") != "plan"])
    _rewrite(chemin, sans_plan)

    assert FP.engaged_identities(Path(repris["directory"])) == set(), \
        "une identité reste engagée sans sa ligne `plan`"


def test_a_place_call_without_its_plan_line_leaves_armed(repris):
    """§ addendum 1.5 — une ligne `call place` sans ligne `plan` antérieure
    correspondante rend le transcript INCOHÉRENT.

    Une trace pareille ne peut pas naître d'un système sain : le pilote
    écrit son `plan` avant d'appeler. On la fabrique donc, chaîne
    recalculée, pour exercer le refus lui-même — un lecteur qui l'accepte
    conclurait sur une trace corrompue ou falsifiée.
    """
    chemin = Path(repris["directory"]) / "transcript.jsonl"
    lignes = T.read(chemin)["lines"]
    _rewrite(chemin, _rechain([l for l in lignes if l.get("kind") != "plan"]))

    rendu = _verdict(repris)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert "incohérent" in (rendu.get("why") or "").lower()


# ============================================================================
# §6.4 — CHAQUE CONDITION, RETIRÉE, FAIT TOMBER LE VERDICT
# ============================================================================

def test_a_block_line_missing_from_the_journal_proves_nothing(repris):
    """Sans `block`, le coupe-circuit n'a jamais été armé, et la mise à
    plat qui suit n'a pas eu lieu sous protection."""
    lignes = [json.loads(l) for l
              in Path(repris["journal"]).read_text(encoding="utf-8")
              .splitlines() if l]
    _rewrite(repris["journal"], [l for l in lignes if l["event"] != "block"])

    assert _verdict(repris)["state"] != FP.FLAT_PROVEN


def test_a_missing_neutralise_for_an_inventoried_cloid_proves_nothing(
        repris):
    """L'inventaire L2 reste l'AUTORITÉ pour la neutralisation, et
    l'addendum 1.5 ne le borne pas."""
    lignes = [json.loads(l) for l
              in Path(repris["journal"]).read_text(encoding="utf-8")
              .splitlines() if l]
    assert [l for l in lignes if l["event"] == "neutralise"], \
        "le montage ne neutralise rien — le test ne prouve rien"
    _rewrite(repris["journal"],
             [l for l in lignes if l["event"] != "neutralise"])

    assert _verdict(repris)["state"] != FP.FLAT_PROVEN


def test_a_broken_anchor_proves_nothing(repris):
    """Le préfixe du journal doit retrouver `journal_sha_at_open`. Sans
    cela le verdict porterait sur un journal qu'il ne peut pas rattacher —
    peut-être celui qu'a écrit la reprise elle-même."""
    brut = Path(repris["journal"]).read_bytes()
    Path(repris["journal"]).write_bytes(b'{"event": "bruit"}\n' + brut)

    rendu = _verdict(repris)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert "ancr" in (rendu.get("why") or "").lower()


def test_a_closing_read_before_the_last_neutralisation_proves_nothing(
        repris):
    """« Ces trois lectures POSTÉRIEURES, en `seq`, à la dernière
    neutralisation enregistrée » : une lecture antérieure décrit l'exchange
    d'AVANT l'annulation."""
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    dernier = max(l["seq"] for l in lignes
                  if (appels.get(l.get("call_seq")) or l).get("verb")
                  == "cancel")
    _rewrite(chemin, [l for l in lignes if l["seq"] <= dernier])

    assert _verdict(repris)["state"] != FP.FLAT_PROVEN


def test_a_missing_closing_read_category_proves_nothing(repris):
    """Les cinq catégories, PRÉSENTES. La troncature se fait en fin de
    fichier : retirer une ligne au milieu casserait la chaîne et
    exercerait la mauvaise branche."""
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    premier = min(l["seq"] for l in lignes if l.get("kind") == "call"
                  and l["verb"] == "userFillsByTime")
    _rewrite(chemin, [l for l in lignes if l["seq"] < premier])

    rendu = _verdict(repris)
    assert rendu["state"] != FP.FLAT_PROVEN
    assert "userFillsByTime" in (rendu.get("why") or "")
    assert appels


def test_a_non_conclusive_closing_read_proves_nothing(repris):
    """Une lecture PRÉSENTE mais qui n'établit rien ne vaut pas une
    lecture. On remplace le corps de la lecture d'état par une enveloppe
    inconnue, en rechaînant."""
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    cible = max(l["seq"] for l in lignes if l.get("kind") == "answer"
                and (appels.get(l.get("call_seq")) or {}).get("verb")
                == "clearinghouseState")
    modifiees = []
    for ligne in lignes:
        if ligne["seq"] == cible:
            ligne = dict(ligne, body={"outcome": "unknown", "why": "brouillé"})
        modifiees.append(ligne)
    _rewrite(chemin, _rechain(modifiees))

    assert _verdict(repris)["state"] != FP.FLAT_PROVEN


def test_a_residual_position_on_a_plan_coin_proves_nothing(repris):
    """La couverture globale du §6.4 : la position se lit de l'exchange,
    pas des identités déclarées."""
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    coin = repris["probe"].plan[0]["intentions"][0]["coin"]
    cible = max(l["seq"] for l in lignes if l.get("kind") == "answer"
                and (appels.get(l.get("call_seq")) or {}).get("verb")
                == "clearinghouseState")
    modifiees = [dict(l, body=dict(l["body"],
                                   positions=[{"coin": coin, "net": 1.0}]))
                 if l["seq"] == cible else l for l in lignes]
    _rewrite(chemin, _rechain(modifiees))

    assert _verdict(repris)["state"] != FP.FLAT_PROVEN


def test_a_plan_order_still_open_proves_nothing(repris):
    """`openOrders` sans aucune identité du plan. Un ordre encore au
    carnet est une exposition que rien n'a fermée."""
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    oids = [l["body"]["oid"] for l in lignes if l.get("kind") == "answer"
            and (appels.get(l.get("call_seq")) or {}).get("verb")
            == "orderStatus" and isinstance(l.get("body"), dict)
            and l["body"].get("oid") is not None]
    assert oids, "aucune identité engagée n'a d'`oid` — rien à rouvrir"
    cible = max(l["seq"] for l in lignes if l.get("kind") == "answer"
                and (appels.get(l.get("call_seq")) or {}).get("verb")
                == "openOrders")
    modifiees = [dict(l, body=[{"oid": oids[0], "coin": "ETH", "sz": "1.0"}])
                 if l["seq"] == cible else l for l in lignes]
    _rewrite(chemin, _rechain(modifiees))

    assert _verdict(repris)["state"] != FP.FLAT_PROVEN


def test_an_orphan_fill_in_the_window_proves_nothing(repris):
    """§5.6 — attribution appliquée aux `userFills` du transcript de
    récupération. Un fill dans la fenêtre dont l'`oid` n'est attribué à
    aucune identité interdit PASS à la campagne entière."""
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    cible = max(l["seq"] for l in lignes if l.get("kind") == "answer"
                and (appels.get(l.get("call_seq")) or {}).get("verb")
                == "userFills")
    orphelin = {"oid": 999999, "tid": 7, "coin": "ETH", "sz": "1.0",
                "time": int(lignes[0]["t_wall"] * 1000)}
    modifiees = [dict(l, body=[orphelin]) if l["seq"] == cible else l
                 for l in lignes]
    _rewrite(chemin, _rechain(modifiees))

    rendu = _verdict(repris)
    assert rendu["state"] != FP.FLAT_PROVEN
    assert "orphelin" in (rendu.get("why") or "").lower()


def _with_a_foreign_fill(piece, fill) -> None:
    """Remplace la DERNIÈRE réponse `userFills` de la reprise par un seul
    fill d'`oid` étranger au plan, chaîne recalculée."""
    chemin = Path(piece["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    cible = max(l["seq"] for l in lignes if l.get("kind") == "answer"
                and (appels.get(l.get("call_seq")) or {}).get("verb")
                == "userFills")
    _rewrite(chemin, _rechain([dict(l, body=[fill]) if l["seq"] == cible
                               else l for l in lignes]))


def _window_start(piece) -> int:
    """`T0 − Δ` du NOYAU : la première ligne du journal du run (R9)."""
    lignes = [json.loads(l) for l in Path(piece["journal"]).read_text(
        encoding="utf-8").splitlines() if l]
    return lignes[0]["t"] * 1000 - 24 * 3600 * 1000


def test_the_final_reader_has_no_window_of_its_own():
    """R9 — une seule définition de la fenêtre : le lecteur final lit
    celle du noyau, il n'en garde aucune copie."""
    from openinterests.research.machine import execution as X
    assert not hasattr(FP, "DELTA_MS")
    assert FP.fill_window_start is X.fill_window_start
    assert FP.historical_fill is X.historical_fill


def test_a_foreign_fill_before_the_window_is_historical_and_counted(repris):
    """R9 / §5.6 — hors fenêtre : historique, COMPTÉ, jamais bloquant."""
    _with_a_foreign_fill(repris, {"oid": 999999, "tid": 7, "coin": "ETH",
                                  "sz": "1.0",
                                  "time": _window_start(repris) - 1})
    rendu = _verdict(repris)
    assert rendu["state"] == FP.FLAT_PROVEN, rendu.get("why")
    assert rendu["historical_fills"] == 1


def test_the_window_starts_at_the_first_line_of_the_journal(repris):
    """R9 — la borne `T0 − Δ` est celle du noyau, lue sur la première ligne
    du journal, et elle est INCLUSE : un fill daté exactement là bloque."""
    _with_a_foreign_fill(repris, {"oid": 999999, "tid": 7, "coin": "ETH",
                                  "sz": "1.0",
                                  "time": _window_start(repris)})
    rendu = _verdict(repris)
    assert rendu["state"] != FP.FLAT_PROVEN
    assert "orphelin" in (rendu.get("why") or "").lower()


@pytest.mark.parametrize("when", [None, "1789197718524", 1.5, -1],
                         ids=["nulle", "chaîne", "flottant", "négative"])
def test_a_foreign_fill_without_a_readable_date_proves_nothing(repris, when):
    """R9 point 2 — le lecteur tenait une date illisible pour de
    l'historique : c'était vert par défaut. Elle bloque désormais."""
    fill = {"oid": 999999, "tid": 7, "coin": "ETH", "sz": "1.0"}
    if when is not None:
        fill["time"] = when
    _with_a_foreign_fill(repris, fill)
    rendu = _verdict(repris)
    assert rendu["state"] != FP.FLAT_PROVEN
    assert "orphelin" in (rendu.get("why") or "").lower()


def test_a_reduction_without_a_null_re_read_proves_nothing(repris):
    """Une position relue non nulle puis disparue SANS qu'aucune sortie
    reduce-only ne soit enregistrée n'a pas été soldée : elle a été perdue
    de vue. C'est le cas d'une réduction partie sans ligne `call` durable,
    témoin brisé."""
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    coin = repris["probe"].plan[0]["intentions"][0]["coin"]
    etats = sorted(l["seq"] for l in lignes if l.get("kind") == "answer"
                   and (appels.get(l.get("call_seq")) or {}).get("verb")
                   == "clearinghouseState")
    assert len(etats) >= 2, "une seule lecture d'état — rien à comparer"
    modifiees = [dict(l, body=dict(l["body"],
                                   positions=[{"coin": coin, "net": 1.0}]))
                 if l["seq"] == etats[0] else l for l in lignes]
    _rewrite(chemin, _rechain(modifiees))

    rendu = _verdict(repris)
    assert rendu["state"] != FP.FLAT_PROVEN
    assert "reduce-only" in (rendu.get("why") or "").lower()


# ============================================================================
# LA BORNE — ARMED tant qu'il reste des sondages, BLOCK_TERMINAL après
# ============================================================================

def test_the_budget_separates_armed_from_block_terminal(repris):
    """§6.4 — « au terme du budget de sondages, c'est `BLOCK_TERMINAL`, et
    Vincent décide ». Le même défaut, deux verdicts selon la borne."""
    (Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT).unlink()

    assert _verdict(repris, probes_left=1)["state"] == FP.ARMED
    assert _verdict(repris, probes_left=0)["state"] == FP.BLOCK_TERMINAL


def test_no_recovery_transcript_reads_as_armed(tmp_path):
    """Rien à lire n'est pas une preuve d'absence de risque."""
    rendu = FP.verdict(directory=tmp_path / "vide",
                       journal_path=tmp_path / "j.jsonl", plan=[],
                       probes_left=1)
    assert rendu["state"] == FP.ARMED
    assert rendu["state"] != FP.FLAT_PROVEN


def test_every_refusal_names_what_is_missing(repris):
    """Un verdict qui ne dit pas ce qui manque oblige à relire tout le
    répertoire à la main."""
    (Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT).unlink()
    rendu = _verdict(repris)
    assert rendu["why"] and len(rendu["why"]) > 10
    assert hashlib and R                       # imports tenus par l'usage


def test_an_engaged_identity_that_never_left_still_blocks(
        tmp_path_factory, tmp_path):
    """LA DISTINCTION QUE L'ADDENDUM 1.5 NE RELÂCHE PAS.

    La ligne `call` s'écrit AVANT l'appel. Mourir entre les deux laisse une
    identité **engagée** — elle a sa ligne `plan` et sa ligne `call place`
    — dont l'ordre n'a peut-être jamais atteint l'exchange : `unknownOid`,
    donc INDÉTERMINÉ. §6.4 la bloque, et l'addendum 1.5 ne l'exempte pas :
    il n'exempte que les identités **jamais engagées**. Confondre les deux
    ferait prouver la platitude sur un ordre dont personne ne sait le sort.
    """
    piece = _fresh(_source(tmp_path_factory, False), tmp_path)
    engagees = FP.engaged_identities(piece["directory"])
    assert engagees, "aucune identité engagée — le test ne prouve rien"
    assert not piece["double"].resting, "un ordre a atteint le carnet"

    rendu = _verdict(piece)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert "engagée" in (rendu.get("why") or "")


def test_closing_reads_older_than_the_last_neutralisation_prove_nothing(
        repris):
    """LA BORNE DE POSTÉRIORITÉ, tenue directement.

    Le test qui tronque après le dernier `cancel` ne la tient pas : il
    tombe d'abord sur « catégorie absente ». Ici les cinq catégories sont
    TOUTES présentes et établissantes — on ajoute simplement une
    neutralisation APRÈS elles. Toutes deviennent antérieures à la borne,
    donc aucune ne prouve : elles décrivent l'exchange d'avant la dernière
    annulation, et prouver la platitude avec une vue périmée est
    exactement ce que §6.4 interdit.
    """
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    cloid = sorted(FP.engaged_identities(Path(repris["directory"])))[0]
    modele = next(l for l in lignes if l.get("kind") == "call"
                  and l["verb"] == "cancel")
    reponse = next(l for l in lignes if l.get("kind") == "answer"
                   and l.get("call_seq") == modele["seq"])
    tardif = dict(modele, arguments={"cloid": cloid, "coin": "ETH"})
    _rewrite(chemin, _rechain(lignes + [tardif, dict(reponse)]))

    rendu = _verdict(repris)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert "neutralisation" in (rendu.get("why") or "")


def test_a_body_rewritten_after_the_fact_proves_nothing(repris):
    """§3.4 — LE CORPS EST CELUI DONT L'EMPREINTE EST ÉCRITE.

    On réécrit une lecture d'état SANS recalculer `body_sha256` : c'est la
    forme exacte d'un transcript falsifié après coup, ou corrompu. Sans ce
    garde, n'importe qui pourrait transformer une position résiduelle en
    position nulle et faire prouver la campagne.
    """
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    cible = max(l["seq"] for l in lignes if l.get("kind") == "answer"
                and (appels.get(l.get("call_seq")) or {}).get("verb")
                == "clearinghouseState")
    coin = repris["probe"].plan[0]["intentions"][0]["coin"]
    falsifiees = []
    for ligne in lignes:
        if ligne["seq"] == cible:
            # L'EMPREINTE EST CELLE D'UN CORPS QUI PORTAIT UNE POSITION ;
            # le corps écrit, lui, n'en porte plus. Sans le garde §3.4, la
            # position résiduelle disparaît et la campagne prouve.
            porte = dict(ligne["body"], positions=[{"coin": coin, "net": 1.0}])
            ligne = dict(ligne, body=dict(ligne["body"], positions=[]),
                         body_sha256=T.digest_of(porte))
        falsifiees.append(ligne)
    chaine = []
    for index, ligne in enumerate(falsifiees):
        neuf = dict(ligne, seq=index,
                    prev_sha256=("genesis" if index == 0
                                 else T.digest_of(chaine[index - 1])))
        chaine.append(neuf)
    _rewrite(chemin, chaine)

    assert _verdict(repris)["state"] != FP.FLAT_PROVEN


def _with_reduction(repris, *, accepted, reduce_only=True):
    """Une position relue non nulle qui DISPARAÎT, avec une sortie
    reduce-only entre les deux lectures — acceptée ou rejetée.

    C'est le seul montage qui sépare l'EFFET de l'INVOCATION : les deux
    variantes portent le même `call place` reduce-only, et ne diffèrent que
    par ce que l'exchange a répondu.
    """
    chemin = Path(repris["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    coin = repris["probe"].plan[0]["intentions"][0]["coin"]
    etats = [l for l in lignes if l.get("kind") == "answer"
             and (appels.get(l.get("call_seq")) or {}).get("verb")
             == "clearinghouseState"]
    modele = next(l for l in lignes if l.get("kind") == "call")
    premier = etats[0]["seq"]
    # CE QUE LE PORT ÉCRIT, et rien d'autre : un rôle et une règle de prix,
    # jamais un booléen (§3.4). Une ligne fabriquée avec `reduce_only: True`
    # exerçait un prédicat qu'aucun transcript réel ne satisfait.
    arguments = {"cloid": "0x" + "e" * 32, "coin": coin,
                 "role": "close" if reduce_only else "open",
                 "rule": (R.PRICE_RULE_CLOSE if reduce_only
                          else R.PRICE_RULE_OPEN)}
    sortie = dict(modele, seq=-1, kind="call", verb="place",
                  arguments=arguments)
    accuse = dict(etats[0], seq=-2, kind="answer", call_seq=-1,
                  body=({"outcome": "accepted", "oid": 4242} if accepted
                        else {"outcome": "rejected", "why": "marge"}))
    # LE SORT DE LA SORTIE EST RELU, comme celui de toute identité engagée
    # (addendum 1.8 §2) : une lecture terminale, après la borne, portant
    # l'`oid` — sinon le verdict s'arrête sur l'identité sans dire ce que
    # la sortie a fait à la position, qui est ce que ces scènes exercent.
    question = dict(modele, seq=-3, kind="call", verb="orderStatus",
                    arguments={"cloid": arguments["cloid"]})
    statut = dict(etats[0], seq=-4, kind="answer", call_seq=-3,
                  body={"outcome": "accepted", "oid": 4242,
                        "status": "filled" if accepted else "rejected"})
    out = []
    for ligne in lignes:
        if ligne["seq"] == premier:
            out.append(dict(ligne, body=dict(
                ligne["body"], positions=[{"coin": coin, "net": 1.0}])))
            out.extend([sortie, accuse])
        else:
            out.append(ligne)
    out.extend([question, statut])
    _rewrite(chemin, _rechain(out))


def test_a_rejected_reduce_only_exit_proves_nothing(repris):
    """EFFET, PAS INVOCATION — le défaut que le gate a nommé.

    Une sortie reduce-only REJETÉE par l'exchange satisfait une recherche
    d'appel, mais le sort de la position reste inconnu. Conclure dessus
    rouvrirait le trading sur une exposition résiduelle non détectée —
    silencieusement vert, ce que ce lecteur existe précisément pour
    empêcher. Partout ailleurs ici, une conclusion exige une `answer`
    établissante ; cette condition ne fait pas exception.
    """
    _with_reduction(repris, accepted=False)

    rendu = _verdict(repris)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert "reduce-only" in (rendu.get("why") or "").lower()


def test_an_accepted_reduce_only_exit_closes_the_position(repris):
    """LA CONTREPARTIE, sans quoi la condition serait inatteignable.

    Mêmes lignes, même `call place` reduce-only : seule la réponse de
    l'exchange change. Acceptée, la position relue non nulle est soldée, et
    la relecture nulle qui suit établit la platitude. Un test qui ne
    montrerait que le refus laisserait passer un garde qui refuse TOUJOURS.
    """
    _with_reduction(repris, accepted=True)

    assert _verdict(repris)["state"] == FP.FLAT_PROVEN, \
        _verdict(repris).get("why")


def test_an_accepted_ordinary_order_does_not_close_a_position(repris):
    """SEULE UNE SORTIE REDUCE-ONLY SOLDE.

    Un `place` ordinaire accepté entre les deux lectures est un ordre
    d'OUVERTURE : il n'a pas soldé la position relue non nulle, il en a
    peut-être créé une autre. Le confondre avec une sortie ferait disparaître
    une exposition d'un trait de plume — et ce test est ce qui empêche le
    garde de se relâcher en « un ordre quelconque est parti ».
    """
    _with_reduction(repris, accepted=True, reduce_only=False)

    rendu = _verdict(repris)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert "reduce-only" in (rendu.get("why") or "").lower()


# ============================================================================
# LA SORTIE QUE L2 MINTE — addendum 1.8 §2 : engagée hors plan, jamais
# « incohérente », et ses fills attribués
# ============================================================================

def _crashed_when(tmp_root, montage, predicate):
    """Une campagne RÉELLE tuée au premier budget où `predicate(piece,
    lignes)` tient sur ce que la mort a laissé. Le budget se cherche, comme
    dans `_crashed_campaign` : un nombre en dur vieillirait à la première
    écriture qui s'ajoute."""
    for budget in range(4, 700):
        tmp = Path(tempfile.mkdtemp(dir=str(tmp_root)))
        piece = montage(tmp)
        mort = False
        try:
            with crash_after(budget, tmp):
                piece["pilot"].run()
        except BaseException:                             # noqa: BLE001
            mort = True                                   # le processus meurt
        if not mort:
            # LA CAMPAGNE S'EST TERMINÉE SANS PANNE : aucun budget plus
            # grand ne tuera plus tôt. Chercher au-delà coûtait des
            # centaines de campagnes pour rien — et faisait dépasser le
            # délai du harnais à chaque mutation qui rend l'instant visé
            # inatteignable.
            break
        directory = piece["attempts"] / "tentative-1"
        chemin = directory / "transcript.jsonl"
        if not chemin.is_file():
            continue
        lignes = T.read(chemin)["lines"]
        if not REC.broken_measures(directory)["broken"]:
            continue
        if not predicate(piece, lignes):
            continue
        piece["directory"] = directory
        return piece
    raise AssertionError("aucun budget ne produit la rupture visée — le "
                         "harnais ne vise plus l'instant qu'il annonce")


class _ClotureDeclareeRefusee(PP.ExchangeDouble):
    """La clôture DÉCLARÉE d'un scénario est rejetée par l'exchange ; toute
    autre sortie — celle que L2 minte — s'exécute."""

    def __init__(self, *a, refusee, **kw):
        super().__init__(*a, **kw)
        self._refusee = refusee

    def market_open(self, coin, buys, qty, px, slippage, cloid=None,
                    reduce_only=False):
        if cloid == self._refusee:
            self.markets.append({"coin": coin, "cloid": cloid, "qty": qty,
                                 "buys": buys, "reduce_only": reduce_only})
            self.calls.append(("market", cloid))
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Insufficient margin to place "
                                       "order."}]}}}
        return super().market_open(coin, buys, qty, px, slippage,
                                   cloid=cloid, reduce_only=reduce_only)


def _close_refused(tmp):
    """La clôture DÉCLARÉE de `remplissage-clos` est rejetée : le pilote
    arrête, et la mise à plat finale de L2 minte sa propre sortie sur la
    position restée ouverte."""
    sonde = PP._probe()
    cloture = PP._identites(sonde, "remplissage-clos")["close"]
    return PP._campagne(tmp, probe=sonde, double=_ClotureDeclareeRefusee(
        refusee=cloture, **PP._scene(script=PP._trace(sonde))))


def _last_is_an_unanswered_l2_exit(piece, lignes):
    dernier = lignes[-1]
    return (dernier.get("kind") == "call" and REC.is_an_exit(dernier)
            and (dernier["arguments"].get("cloid")
                 not in {i["cloid"] for pas in piece["probe"].plan
                         for i in pas["intentions"]})
            and abs(piece["double"].position) <= 1e-12)


def _position_still_open(piece, lignes):
    return abs(piece["double"].position) > 1e-12


_ROMPUES: dict = {}


def _fills_in_the_window(piece) -> None:
    """LES FILLS DATENT D'AUJOURD'HUI. La doublure horodate ses exécutions
    d'un compteur fixe de 2023, hors de toute fenêtre `[T0 − Δ, T1 + Δ]` :
    §5.6 n'était jamais exercé, et un `oid` non attribué passait pour de
    l'historique. Ceux d'avant la rupture et ceux que la reprise causera
    tombent désormais dans la fenêtre du run."""
    import time
    maintenant = int(time.time() * 1000)
    for fill in piece["double"].fills:
        fill["time"] = maintenant
    piece["double"]._time = maintenant


def _rompue(tmp_path_factory, tmp_path, nom, montage, predicate,
            prepare=None):
    if nom not in _ROMPUES:
        piece = _crashed_when(tmp_path_factory.mktemp(nom), montage,
                              predicate)
        _fills_in_the_window(piece)
        if prepare is not None:
            prepare(piece)
        _ROMPUES[nom] = _recover(piece)
    return _fresh(_ROMPUES[nom], tmp_path)


def _journal_forgets_the_exit(piece) -> None:
    """LA QUEUE DU JOURNAL EST PERDUE : la ligne `target` de la sortie que
    L2 a mintée — la dernière écrite avant la mort — est isolée comme une
    fin illisible le serait. L1 ne connaît plus cette sortie ; seul le
    transcript rompu la porte encore."""
    lignes = piece["journal"].read_text(encoding="utf-8").splitlines()
    derniere = json.loads(lignes[-1])
    assert derniere["event"] == "target" and derniere.get("reduce_only"), \
        derniere
    piece["journal"].write_text("".join(l + "\n" for l in lignes[:-1]),
                                encoding="utf-8")


def _exit_cloids(lignes) -> set:
    return REC.exit_identities(lignes)


def test_a_crash_during_the_l2_exit_is_proven_flat_not_incoherent(
        tmp_path_factory, tmp_path):
    """LE CONSTAT 3 DE LA REVUE, REPRODUIT. Le processus meurt juste après
    la ligne `call place` reduce-only que L2 a mintée à la mise à plat
    finale — une sortie que le plan ne peut pas déclarer (contrat 1.2
    §6.2, addendum 1.7 §3). Le lecteur la tenait pour un transcript
    « corrompu ou falsifié » ; elle est une identité engagée hors plan,
    son sort est relu, et la position nulle se prouve."""
    piece = _rompue(tmp_path_factory, tmp_path, "sortie-l2",
                    _close_refused, _last_is_an_unanswered_l2_exit)
    brises = T.read(Path(piece["directory"]) / "transcript.jsonl")["lines"]
    sortie = brises[-1]["arguments"]["cloid"]
    assert sortie in _exit_cloids(brises)
    assert sortie in FP.engaged_identities(Path(piece["directory"]))

    rendu = _verdict(piece)

    assert rendu["state"] == FP.FLAT_PROVEN, rendu.get("why")
    lignes = _recovery_lines(piece)
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    assert any((appels.get(l.get("call_seq")) or {}).get("verb")
               == "orderStatus"
               and appels[l["call_seq"]]["arguments"].get("cloid") == sortie
               for l in lignes if l.get("kind") == "answer"), \
        "le sort de la sortie rompue n'a pas été relu"


def test_an_exit_the_journal_lost_is_still_read_at_closing(
        tmp_path_factory, tmp_path):
    """LE JOURNAL A PERDU LA SORTIE, LE TRANSCRIPT L'A GARDÉE. La
    réconciliation de L1 ne relit que ce que le journal connaît ; les
    lectures de clôture relisent chaque sortie du transcript rompu, et
    c'est ce qui rend son sort lisible quand la queue du journal est
    partie avec le processus."""
    piece = _rompue(tmp_path_factory, tmp_path, "sortie-oubliee",
                    _close_refused, _last_is_an_unanswered_l2_exit,
                    prepare=_journal_forgets_the_exit)
    brises = T.read(Path(piece["directory"]) / "transcript.jsonl")["lines"]
    sortie = brises[-1]["arguments"]["cloid"]
    lignes = _recovery_lines(piece)
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    lectures = [l for l in lignes if l.get("kind") == "answer"
                and (appels.get(l.get("call_seq")) or {}).get("verb")
                == "orderStatus"
                and appels[l["call_seq"]]["arguments"].get("cloid") == sortie]
    assert lectures, "la sortie oubliée du journal n'a pas été relue"

    assert _verdict(piece)["state"] == FP.FLAT_PROVEN, _verdict(piece)


def test_a_positively_rejected_identity_is_settled_by_its_rejection(
        tmp_path_factory, tmp_path):
    """LA CLÔTURE DÉCLARÉE REJETÉE avant la rupture est engagée — plan et
    `call place` — et l'exchange ne la retrouvera jamais (`unknownOid`).
    Son rejet, relu dans la chaîne rompue, la règle (§2ter.4.2) ; le rejet
    retiré de la chaîne, elle redevient un sort inconnu, et bloque."""
    piece = _rompue(tmp_path_factory, tmp_path, "sortie-l2",
                    _close_refused, _last_is_an_unanswered_l2_exit)
    chemin = Path(piece["directory"]) / "transcript.jsonl"
    lignes = T.read(chemin)["lines"]
    refusee = PP._identites(piece["probe"], "remplissage-clos")["close"]
    assert refusee in FP._positively_rejected(lignes)
    assert _verdict(piece)["state"] == FP.FLAT_PROVEN

    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    sans_rejet = [l for l in lignes
                  if not (l.get("kind") == "answer"
                          and (appels.get(l.get("call_seq")) or {})
                          .get("arguments", {}).get("cloid") == refusee)]
    _rewrite(chemin, _rechain(sans_rejet))
    # LA CHAÎNE RECHAÎNÉE NE ROMPT PLUS AU MÊME ENDROIT : la ligne `call`
    # de la clôture reste sans réponse, et c'est encore une rupture.
    assert REC.broken_measures(piece["directory"])["broken"]

    rendu = _verdict(piece)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert refusee in (rendu.get("why") or "")


def test_a_recovery_that_exits_a_real_position_is_proven_flat(
        tmp_path_factory, tmp_path):
    """LA MÊME FAMILLE, DE L'AUTRE CÔTÉ DE LA RUPTURE : le processus meurt
    après un fill, position ouverte, et c'est la reprise qui minte la
    sortie. Son fill porte l'`oid` de cette sortie ; le tenir pour un
    orphelin de §5.6 rendait `FLAT_PROVEN` inatteignable dès qu'une
    position existait — le cas que la reprise existe pour couvrir."""
    piece = _rompue(tmp_path_factory, tmp_path, "position-ouverte",
                    PP._campagne, _position_still_open)
    lignes = _recovery_lines(piece)
    assert _exit_cloids(lignes), "la reprise n'a minté aucune sortie"
    assert abs(piece["double"].position) <= 1e-12

    rendu = _verdict(piece)

    assert rendu["state"] == FP.FLAT_PROVEN, rendu.get("why")


def test_an_l2_exit_without_a_terminal_status_proves_nothing(
        tmp_path_factory, tmp_path):
    """UNE SORTIE EST UNE IDENTITÉ ENGAGÉE : son sort se lit, il ne se
    suppose pas. Les lectures de statut de la sortie retirées du
    transcript de récupération, le verdict la nomme et ne conclut pas."""
    piece = _rompue(tmp_path_factory, tmp_path, "position-ouverte",
                    PP._campagne, _position_still_open)
    chemin = Path(piece["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    sorties = _exit_cloids(lignes)
    questions = {l["seq"] for l in lignes if l.get("kind") == "call"
                 and l.get("verb") == "orderStatus"
                 and (l.get("arguments") or {}).get("cloid") in sorties}
    assert questions, "aucune lecture de statut de la sortie à retirer"
    _rewrite(chemin, _rechain([l for l in lignes
                               if l.get("seq") not in questions
                               and l.get("call_seq") not in questions]))

    rendu = _verdict(piece)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert any(s in (rendu.get("why") or "") for s in sorties), rendu
