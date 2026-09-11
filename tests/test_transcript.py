"""L'ENREGISTREUR DE TENTATIVE — le témoin, et ce qu'il refuse d'écrire.

`MACHINE-V2.md` §2ter.5 ; contrat de preuve L3 v1.2 + addendum 1.3,
tranche **L3-2** (§9.2), schéma §3, ancrage §4, règle de retrait §6.2.

POURQUOI CE MODULE EXISTE
--------------------------
La tranche précédente a RETIRÉ la moitié « preuve » du runner de sonde
plutôt que de la réparer : un validateur de dictionnaires valide ce que
l'appelant a bien voulu écrire — il vérifie une rédaction, il ne mesure
rien. La seule source qui puisse porter une preuve est un répertoire de
tentative écrit par un enregistreur posé SUR LES VERBES DU TRANSPORT, là où
les faits d'exchange passent réellement.

D'où la forme : l'enregistreur enveloppe les quatre verbes et l'adaptateur
de retrait, et **lui seul** écrit des lignes d'origine `exchange` (§4.4).

CE QUE CES TESTS TIENNENT, ET DANS QUEL ORDRE
----------------------------------------------
  1. le SCHÉMA est FERMÉ (§3.1–3.4) : sept `kind`, une provenance par
     `kind`, aucun champ en trop, aucun booléen hors `reduce_only`, aucun
     nom de prédicat ;
  2. la CHAÎNE tient : `seq` strictement croissant depuis 0, `prev_sha256`
     de la ligne précédente, `genesis` pour la première ;
  3. l'INCARNATION est TIRÉE, jamais fournie ;
  4. la règle de retrait §6.2 : ce qui passe malgré une panne d'écriture,
     ce qui ne part pas, et ce qui arrive après la première panne.

Écrits AVANT le module, comme le jeu doré de la recherche.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import transcript as T           # noqa: E402
from openinterests.research.machine.execution import \
    ExecutionRefusal                                                 # noqa: E402

#: Les sept événements de la table 3.2, et leur PROVENANCE. Deux copies qui
#: divergent se voient : celle-ci est comparée à celle du code.
KINDS = {"genesis": "local", "incarnation": "local", "plan": "local",
         "call": "local", "discard": "local",
         "answer": "exchange", "no_answer": "exchange"}

#: LES ONZE VERBES ADMIS — §3.2, tel que l'addendum 1.4 le fixait et que
#: l'addendum 1.6 l'élargit d'exactement deux entrées. La table est ici
#: pour être comparée à celle du code : deux copies qui divergent se
#: voient. `metaAndAssetCtxs` y est parce que la table de huit rendait la
#: spec inexécutable — aucun des huit ne rend un prix de marque ;
#: `userAbstraction` et `userRole` parce que le mode d'un compte décide de
#: ce que ses lectures de solde veulent dire.
VERBS = ("place", "cancel", "orderStatus", "openOrders",
         "clearinghouseState", "userFills", "userFillsByTime",
         "metaAndAssetCtxs", "withdraw", "userAbstraction", "userRole")

#: Les noms de prédicats et de classes interdits en entrée (§3.4). Écrire
#: un prédicat, c'est le DÉCLARER au lieu de le dériver.
FORBIDDEN = ("partial", "total", "concurrent", "block", "residual_unknown",
             "concluded_before", "ack", "cancel", "status", "latency_s",
             "first_seen_at", "terminal_oids", "oids", "fills")

CODE_SHA = "a" * 40
PLAN_SHA = "b" * 64
POLICY_SHA = "eb56e07f60954032878d984cd7e886f836468fdf2ff73adf7f19ad794ce11cfe"
ACCOUNT = "0x00000000000000000000000000000000000000ff"


def _recorder(tmp_path, **kw):
    """Un enregistreur ouvert sur un répertoire de tentative neuf."""
    kw.setdefault("directory", tmp_path / "tentative")
    kw.setdefault("code_sha256", CODE_SHA)
    kw.setdefault("plan_sha256", PLAN_SHA)
    kw.setdefault("policy_sha256", POLICY_SHA)
    kw.setdefault("network", "testnet")
    kw.setdefault("account", ACCOUNT)
    kw.setdefault("run", "testnet-1")
    kw.setdefault("attempt", "1")
    return T.Recorder(**kw)


def _lines(recorder) -> list:
    return [json.loads(line) for line
            in recorder.path.read_text(encoding="utf-8").splitlines() if line]


# ============================================================================
# LE SCHÉMA EST FERMÉ — un champ en trop refuse l'écriture
# ============================================================================

def test_the_seven_kinds_and_their_provenance_are_the_ones_of_the_table():
    """§3.2 — sept événements, et chacun a UNE provenance. Une ligne
    `answer` d'origine locale serait une mesure fabriquée par le
    processus ; une ligne `plan` d'origine exchange serait une intention
    dictée par l'exchange."""
    assert T.KINDS == KINDS


def test_the_verbs_are_the_eleven_of_the_table():
    """§3.2 — le verbe d'un appel est FERMÉ. Un verbe hors table est un
    appel que personne n'a spécifié, donc un appel qu'on ne sait pas
    lire."""
    assert T.VERBS == VERBS
    assert len(T.VERBS) == 11, "la table n'est plus fermée à onze"


def test_the_two_public_readings_pass_despite_a_broken_witness():
    """ADDENDUM 1.6 §2.1 — classées comme les autres lectures publiques.

    Elles n'ouvrent aucune exposition : elles rejoignent l'ensemble de §6.2
    qui passe malgré la rupture. Les en exclure transformerait une panne de
    témoin en refus de savoir dans quel mode on se trouve. Et elles ne sont
    PAS signées : un `no_answer` sur l'une d'elles n'est pas une rupture.
    """
    from openinterests.research.machine import recovery as REC
    assert "userAbstraction" in T.REDUCING and "userRole" in T.REDUCING
    assert "userAbstraction" not in REC.SIGNED, \
        "une lecture de mode comptée comme verbe signé ferait passer son " \
        "absence de réponse pour une rupture"
    assert "userRole" not in REC.SIGNED


def test_a_line_with_a_field_nobody_declared_is_refused(tmp_path):
    """§3.1 et §3.4 — « aucun champ hors table ». Le refus est
    STRUCTUREL : le schéma des lignes locales est fermé, donc une clé
    inconnue est refusée sans qu'on ait à nommer chaque mot interdit."""
    recorder = _recorder(tmp_path)
    with pytest.raises(ExecutionRefusal):
        recorder.call("orderStatus", {"cloid": "0x01"}, extra=1)


@pytest.mark.parametrize("name", FORBIDDEN)
def test_a_line_carrying_the_name_of_a_predicate_is_refused(tmp_path, name):
    """§3.4 — un prédicat se DÉRIVE de lignes, il ne se déclare pas. Une
    ligne qui porte `partial`, `ack` ou `latency_s` fait dire au transcript
    la conclusion qu'on voulait en tirer."""
    recorder = _recorder(tmp_path)
    with pytest.raises(ExecutionRefusal):
        recorder.call("orderStatus", {"cloid": "0x01"}, **{name: 1})


@pytest.mark.parametrize("name", FORBIDDEN)
def test_a_predicate_buried_inside_the_arguments_is_refused_too(tmp_path,
                                                                name):
    """ET EN PROFONDEUR, ce que le test précédent ne prouvait PAS.

    Trouvé par la campagne de mutation du 2026-09-06 : désarmer la
    vérification des noms interdits laissait le test ci-dessus VERT, parce
    que le schéma fermé refusait déjà ces clés — elles arrivaient à la
    RACINE de la ligne, où toute clé inconnue est refusée. Le test passait
    pour une raison qui n'était pas la sienne.

    Un prédicat glissé dans `arguments`, lui, ne rencontre aucun schéma
    fermé : `arguments` est un champ déclaré, et son contenu est libre. Il
    fait dire au transcript la conclusion qu'on voulait en tirer aussi
    sûrement qu'à la racine, et c'est cette porte-là que §3.4 ferme.
    """
    recorder = _recorder(tmp_path)
    with pytest.raises(ExecutionRefusal):
        recorder.call("orderStatus", {"cloid": "0x01", name: 1})


def test_a_boolean_outside_reduce_only_is_refused(tmp_path):
    """§3.1 — « aucune valeur booléenne hors `reduce_only` d'une
    intention ». Un booléen est une conclusion déguisée en donnée."""
    recorder = _recorder(tmp_path)
    with pytest.raises(ExecutionRefusal):
        recorder.call("place", {"cloid": "0x01", "hurry": True})


def test_the_reduce_only_of_an_intention_is_the_one_boolean_admitted(
        tmp_path):
    """… et c'est le seul. Sans lui, une clôture ne se distingue pas d'une
    ouverture, et l'ensemble relu par le scénario de fills ne contient
    aucun ordre reduce-only."""
    recorder = _recorder(tmp_path)
    recorder.plan_line("C1a", [{"cloid": "0x01", "coin": "ETH", "side": "B",
                                "quantity": 1.0, "price": 100.0,
                                "reduce_only": False, "role": "open"}])
    intention = _lines(recorder)[-1]["intentions"][0]
    assert intention["reduce_only"] is False


# ============================================================================
# LA CHAÎNE — elle se relit, ou le transcript est refusé en bloc
# ============================================================================

def test_the_first_line_is_a_genesis_whose_previous_is_the_word_genesis(
        tmp_path):
    """§3.1 — `prev_sha256` porte l'empreinte de la ligne précédente, et
    `genesis` pour la première. Une chaîne sans origine se rattache à
    n'importe quoi."""
    recorder = _recorder(tmp_path)
    first = _lines(recorder)[0]
    assert first["kind"] == "genesis" and first["origin"] == "local"
    assert first["seq"] == 0
    assert first["prev_sha256"] == "genesis"


def test_every_line_carries_the_digest_of_the_one_before_it(tmp_path):
    """Et la chaîne se vérifie ligne à ligne : c'est ce qui rend une
    troncature ou une insertion détectables sans faire confiance à
    personne."""
    recorder = _recorder(tmp_path)
    recorder.call("openOrders", {})
    recorder.call("clearinghouseState", {})
    lines = _lines(recorder)
    assert [line["seq"] for line in lines] == list(range(len(lines)))
    for before, after in zip(lines, lines[1:]):
        assert after["prev_sha256"] == T.digest_of(before), after["seq"]


def test_the_genesis_binds_the_code_the_plan_and_the_policy(tmp_path):
    """§4.1 — « le genesis lie schéma, SHA du code, empreinte du plan,
    réseau, compte, run, tentative et politique ». Un transcript dont le
    genesis ne correspond pas est refusé EN BLOC : sans cet ancrage, une
    mesure ne dit pas de quel code ni de quelle politique elle parle."""
    recorder = _recorder(tmp_path)
    genesis = _lines(recorder)[0]
    assert genesis["code_sha256"] == CODE_SHA
    assert genesis["plan_sha256"] == PLAN_SHA
    assert genesis["policy_sha256"] == POLICY_SHA
    assert genesis["network"] == "testnet"
    assert genesis["account"] == ACCOUNT
    assert genesis["run"] == "testnet-1"
    assert genesis["attempt"] == "1"
    assert genesis["schema"] == T.SCHEMA


# ============================================================================
# L'INCARNATION EST TIRÉE, JAMAIS FOURNIE
# ============================================================================

def test_the_incarnation_is_drawn_and_never_accepted_from_a_caller(tmp_path):
    """§3.1 — « 128 bits aléatoires tirés à l'ouverture de l'enregistreur,
    JAMAIS fournis par un appelant ».

    L'incarnation est ce qui rend `t_mono` comparable et ce qui distingue
    un redémarrage : un appelant qui la fournirait pourrait faire passer
    deux processus pour un seul, et une horloge monotone d'avant le
    redémarrage pour une mesure d'après.
    """
    import inspect
    taken = set(inspect.signature(T.Recorder.__init__).parameters)
    assert "incarnation" not in taken
    first = _recorder(tmp_path).incarnation
    second = _recorder(tmp_path / "deux").incarnation
    assert first != second
    assert len(first) == 32 and int(first, 16) >= 0


def test_every_line_carries_the_incarnation_of_the_process_that_wrote_it(
        tmp_path):
    """Sans elle, `t_mono` de deux processus se compareraient — et une
    latence se calculerait entre deux horloges sans rapport."""
    recorder = _recorder(tmp_path)
    recorder.call("openOrders", {})
    assert {line["incarnation"] for line in _lines(recorder)} == \
        {recorder.incarnation}


def test_a_restart_opens_a_new_incarnation_on_the_same_transcript(tmp_path):
    """§3.3 — « un redémarrage est une ligne `incarnation` dont la valeur
    diffère de toutes les précédentes ». Il ne se DÉCLARE pas."""
    first = _recorder(tmp_path)
    first.call("openOrders", {})
    second = T.Recorder.reopen(first.path)
    lines = _lines(second)
    assert lines[-1]["kind"] == "incarnation"
    assert lines[-1]["incarnation"] != first.incarnation
    assert lines[-1]["seq"] == lines[-2]["seq"] + 1
    assert lines[-1]["prev_sha256"] == T.digest_of(lines[-2])


# ============================================================================
# LA RÈGLE 6.2 — ce qui passe malgré la panne, ce qui NE PART PAS
# ============================================================================
#
# L'enregistreur est un TÉMOIN, jamais une condition de la neutralisation.
# Refuser de laisser passer une annulation parce que le témoin est cassé
# transformerait une panne de journal en EXPOSITION MAINTENUE. Mais un
# mouvement de fonds, lui, ne part pas sans sa trace.

class Broken:
    """Un disque qui refuse d'écrire, à partir de la n-ième ligne."""

    def __init__(self, after=0):
        self.after, self.written = after, 0

    def __call__(self, path, text, *, append=False):
        self.written += 1
        if self.written > self.after:
            raise OSError("plus de place")
        from openinterests.research.machine.execution import write_durably
        write_durably(path, text, append=append)


PASSES = ("cancel", "orderStatus", "openOrders", "clearinghouseState",
          "userFills", "userFillsByTime")


@pytest.mark.parametrize("verb", PASSES)
def test_a_reading_or_a_cancel_passes_even_when_nothing_can_be_written(
        tmp_path, monkeypatch, verb):
    """§6.2 — « ce qui passe malgré la rupture ».

    Annulations et lectures servent la mise à plat, et la mise à plat n'a
    besoin d'aucune ligne de transcript pour s'exécuter. Les bloquer
    laisserait une position ouverte pour protéger un témoin.
    """
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", Broken(after=0))
    assert recorder.may_call(verb) is True


def test_a_reduce_only_exit_passes_too(tmp_path, monkeypatch):
    """Une sortie reduce-only est une neutralisation, pas une prise de
    risque : elle passe."""
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", Broken(after=0))
    assert recorder.may_call("place", reduce_only=True) is True


def test_an_opening_order_does_not_leave_without_its_call_line(
        tmp_path, monkeypatch):
    """§6.2 — « ce qui ne part pas ». Un `place` NON reduce-only ne part
    pas si sa ligne `call` n'a pas été écrite durablement : la sonde
    n'ouvre pas une exposition qu'elle ne peut pas tracer."""
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", Broken(after=0))
    assert recorder.may_call("place", reduce_only=False) is False


def test_a_withdrawal_never_leaves_without_its_call_line(
        tmp_path, monkeypatch):
    """§6.2 — « `withdraw` est EXCLU EXPLICITEMENT de l'exception » : un
    retrait n'est ni une lecture ni une neutralisation de position, c'est
    un mouvement de fonds."""
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", Broken(after=0))
    assert recorder.may_call("withdraw") is False


def test_a_withdrawal_whose_call_line_cannot_be_written_is_not_run(
        tmp_path, monkeypatch):
    """§6.2, première ligne du tableau — l'issue est `NOT_RUN` avec la
    raison « traçage impossible », JAMAIS `UNKNOWN`, jamais PASS. Et
    l'appel n'a pas lieu du tout."""
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", Broken(after=0))
    calls = []
    outcome = recorder.withdrawal(lambda: calls.append(1) or {"status": "ok"})
    assert calls == []
    assert outcome["outcome"] == "not_run"
    assert "traçage" in outcome["why"]


def test_a_withdrawal_whose_answer_cannot_be_written_is_unknown(
        tmp_path, monkeypatch):
    """§6.2, seconde ligne — la ligne `call` est écrite, l'appel est
    possiblement parti, et la ligne `answer` ne peut pas l'être : issue
    `UNKNOWN`, et **aucun nouvel appel automatique**. Un second retrait est
    une décision de Vincent, dans le plan externe."""
    recorder = _recorder(tmp_path)
    broken = Broken(after=1)          # le `call` passe, l'`answer` non
    monkeypatch.setattr(T, "write_durably", broken)
    calls = []
    outcome = recorder.withdrawal(lambda: calls.append(1) or {"status": "ok"})
    assert calls == [1], "l'appel n'a pas eu lieu alors que sa trace existe"
    assert outcome["outcome"] == "unknown"
    assert outcome["reread_required"] is True


def test_the_call_line_is_written_before_the_withdrawal_is_emitted(
        tmp_path, monkeypatch):
    """§6.2 — « l'appel `withdraw` n'est émis qu'APRÈS ce retour, jamais
    avant ». L'ordre des faits est la garantie : une trace écrite après
    coup ne prouve rien d'un appel déjà parti."""
    order = []
    recorder = _recorder(tmp_path)

    real = T.write_durably

    def watched(path, text, *, append=False):
        if '"withdraw"' in text:
            order.append("call")
        real(path, text, append=append)

    monkeypatch.setattr(T, "write_durably", watched)
    recorder.withdrawal(lambda: order.append("appel") or {"status": "ok"})
    assert order[:2] == ["call", "appel"], order


def test_after_the_first_impossible_write_the_recorder_declares_itself_broken(
        tmp_path, monkeypatch):
    """§6.2 — « après la première écriture impossible, l'enregistreur se
    déclare brisé pour le reste de son incarnation », la sonde cesse
    d'émettre tout nouvel appel de scénario et tout retrait. Les lectures
    et les neutralisations, elles, continuent de passer."""
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", Broken(after=0))
    assert recorder.broken is False
    recorder.may_call("place", reduce_only=False)
    assert recorder.broken is True
    assert recorder.may_call("place", reduce_only=False) is False
    assert recorder.may_call("withdraw") is False
    assert recorder.may_call("cancel") is True


def test_an_answer_line_without_its_call_refuses_the_transcript(tmp_path):
    """§6.2 — « une ligne `answer withdraw` sans ligne `call withdraw` de
    `seq` inférieur dans la même incarnation est un transcript refusé EN
    BLOC ». C'est la forme la plus courte de « une réponse sans question
    n'atteste rien »."""
    recorder = _recorder(tmp_path)
    with pytest.raises(ExecutionRefusal):
        recorder.answer(call_seq=99, capture="sdk_decoded",
                        body={"status": "ok"})


# ============================================================================
# UN REDÉMARRAGE NE LAVE RIEN
# ============================================================================
#
# C'est la tentation la plus naturelle du lot, et la plus dangereuse : un
# processus qui repart avec une incarnation neuve repart avec un
# enregistreur neuf, donc « non brisé », donc autorisé à rouvrir. La panne
# de traçage deviendrait alors un SUCCÈS CERTAIN — il suffirait de
# redémarrer pour effacer le témoin.
#
# La règle tenue ici : une incarnation neuve n'autorise AUCUNE nouvelle
# ouverture ni aucun retrait tant que (a) la chaîne antérieure n'est pas
# valide et (b) tout appel resté sans réponse exploitable n'est pas
# réconcilié. Les actions strictement réductrices de risque — lectures,
# annulation, sortie reduce-only — gardent leur chemin de §6.2 : les
# bloquer laisserait une position ouverte pour protéger un témoin.

def _stopped_after_a_call(tmp_path, verb="place", **kw):
    """Un enregistreur arrêté APRÈS une ligne `call` durable et AVANT toute
    réponse — l'état exact que laisse un plantage au pire moment."""
    recorder = _recorder(tmp_path, **kw)
    recorder.call(verb, {"cloid": "0x01"})
    return recorder.path


def test_a_restart_after_a_call_left_unanswered_opens_nothing(tmp_path):
    """L'arrêt entre `call` et `answer` est le cas qui compte : l'appel est
    peut-être parti. Repartir en ouvrant une exposition de plus, alors
    qu'on ne sait pas ce que la première a produit, ajoute un inconnu à un
    inconnu."""
    path = _stopped_after_a_call(tmp_path)
    repris = T.Recorder.reopen(path)
    assert repris.may_call("place", reduce_only=False) is False
    assert repris.may_call("withdraw") is False


def test_a_restart_after_an_unanswered_call_still_lets_the_flat_happen(
        tmp_path):
    """… et il laisse passer ce qui RÉDUIT le risque. La mise à plat n'a
    besoin d'aucune ligne de transcript, et la bloquer transformerait une
    panne de témoin en exposition maintenue (§6.2)."""
    path = _stopped_after_a_call(tmp_path)
    repris = T.Recorder.reopen(path)
    for verb in PASSES:
        assert repris.may_call(verb) is True, verb
    assert repris.may_call("place", reduce_only=True) is True


def test_a_call_reconciled_by_its_answer_no_longer_blocks_a_restart(
        tmp_path):
    """Et la porte se rouvre quand la question a trouvé sa réponse : c'est
    la réconciliation qui débloque, pas le redémarrage."""
    recorder = _recorder(tmp_path)
    line = recorder.call("place", {"cloid": "0x01"})
    recorder.answer(call_seq=line["seq"], capture="sdk_decoded",
                    body={"status": "ok"})
    repris = T.Recorder.reopen(recorder.path)
    assert repris.may_call("place", reduce_only=False) is True


def test_a_call_closed_by_a_no_answer_is_not_reconciled(tmp_path):
    """§3.2 — `no_answer` est une observation INDÉTERMINÉE. Elle clôt la
    ligne, elle ne dit pas ce que l'exchange a fait : elle ne réconcilie
    donc rien, et elle n'autorise aucune ouverture."""
    recorder = _recorder(tmp_path)
    line = recorder.call("place", {"cloid": "0x01"})
    recorder.no_answer(call_seq=line["seq"], exception="Timeout", text="")
    repris = T.Recorder.reopen(recorder.path)
    assert repris.may_call("place", reduce_only=False) is False
    assert repris.may_call("cancel") is True


def test_a_restart_does_not_wash_a_recorder_that_broke(tmp_path,
                                                       monkeypatch):
    """LE CAS QUE CE BLOC EXISTE POUR FERMER. L'enregistreur se déclare
    brisé, le processus s'arrête, un autre repart : si l'état « brisé »
    mourait avec l'incarnation, il suffirait de redémarrer pour effacer la
    panne — et une panne de traçage deviendrait un succès certain."""
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", Broken(after=0))
    recorder.may_call("place", reduce_only=False)
    assert recorder.broken is True
    monkeypatch.undo()
    repris = T.Recorder.reopen(recorder.path)
    assert repris.may_call("place", reduce_only=False) is False
    assert repris.may_call("withdraw") is False


def test_a_restart_after_a_withdrawal_answer_that_could_not_be_written(
        tmp_path, monkeypatch):
    """§6.2, seconde ligne du tableau, poursuivie APRÈS l'arrêt. La ligne
    `call withdraw` existe, l'appel est possiblement parti, la réponse n'a
    jamais pu s'écrire. Un redémarrage ne transforme pas cet `UNKNOWN` en
    rien : aucun second retrait automatique, et la relecture du solde reste
    due."""
    recorder = _recorder(tmp_path)
    broken = Broken(after=1)
    monkeypatch.setattr(T, "write_durably", broken)
    recorder.withdrawal(lambda: {"status": "ok"})
    monkeypatch.undo()
    repris = T.Recorder.reopen(recorder.path)
    assert repris.may_call("withdraw") is False
    assert repris.owed_reread is True


def test_a_transcript_whose_chain_is_broken_authorises_nothing(tmp_path):
    """Et si la chaîne elle-même ne se relit pas — ligne tronquée,
    `prev_sha256` faux, `seq` incohérent —, le redémarrage n'ouvre rien :
    « je ne peux pas relire ce qui s'est passé » n'est pas « il ne s'est
    rien passé »."""
    recorder = _recorder(tmp_path)
    recorder.call("openOrders", {})
    with open(recorder.path, "a", encoding="utf-8") as handle:
        handle.write('{"seq": 44, "kind": "call", "prev_sha256": "faux"}\n')
    repris = T.Recorder.reopen(recorder.path)
    assert repris.may_call("place", reduce_only=False) is False
    assert repris.may_call("withdraw") is False
    assert repris.may_call("cancel") is True


# ============================================================================
# UNE RÉPONSE N'EST PAS UNE CONCLUSION
# ============================================================================
#
# Le bloc précédent lève le blocage dès qu'un `call` porte un `answer` de
# `seq` supérieur. CE N'EST PAS ASSEZ. Une ligne `answer` atteste qu'une
# réponse est ARRIVÉE ; elle n'atteste pas qu'on sait ce qu'elle dit.
# Rouvrir les ouvertures sur sa seule présence traiterait la FORME d'une
# preuve pour la preuve — exactement ce que ce lot combat.
#
# §6.1 nomme l'ensemble des résultats négatifs ou indéterminés : « réponse
# vide, enveloppe inconnue, `unknownOid` au-delà du budget de sondages,
# dictionnaire d'erreur du SDK ». §3.4 y ajoute « une ligne exchange dont
# le `body` n'est pas la capture déclarée ».
#
# SUR `unknownOid`, LA RÈGLE TENUE ICI EST PLUS STRICTE QUE LE CONTRAT, et
# c'est délibéré. Le contrat le range parmi les indéterminés « au-delà du
# budget de sondages » — un seuil qui gouverne la FIN DE CAMPAGNE (§6.4).
# La porte de redémarrage, elle, ne compte rien : `unknownOid` est
# `STATUS_ABSENT`, donc INDÉTERMINÉ dès le premier, et un indéterminé ne
# réconcilie pas. Compter des sondages pour décider d'ouvrir une exposition
# reviendrait à inventer un budget que le contrat ne chiffre pas, puis à
# s'en servir pour AUTORISER. Fail-closed : on refuse sans compter.

INCONCLUANTS = {
    "corps-vide": {},
    "enveloppe-inconnue": {"resultat": "peut-etre"},
    "corps-illisible": "<html>503 Service Unavailable</html>",
    "unknownOid": {"status": "unknownOid"},
    "erreur-sdk-enveloppe": {"status": "err",
                             "response": "Insufficient margin"},
    "erreur-sdk-nichee": {"status": "ok", "response": {
        "type": "order", "data": {"statuses": [
            {"error": "Insufficient margin to place order."}]}}},
}


def _answered_with(tmp_path, body):
    """Un `call place` clos par une réponse arrivée mais inconcluante."""
    recorder = _recorder(tmp_path)
    line = recorder.call("place", {"cloid": "0x01"})
    recorder.answer(call_seq=line["seq"], capture="sdk_decoded", body=body)
    return T.Recorder.reopen(recorder.path)


@pytest.mark.parametrize("nom", sorted(INCONCLUANTS))
def test_an_answer_that_concludes_nothing_reconciles_nothing(tmp_path, nom):
    """§6.1 — un résultat négatif ou indéterminé ne referme pas la
    question posée par le `call`. L'appel est peut-être parti, et ce qui
    est revenu ne dit pas ce qu'il a produit : ouvrir une exposition de
    plus ajouterait un inconnu à un inconnu."""
    repris = _answered_with(tmp_path, INCONCLUANTS[nom])
    assert repris.may_call("place", reduce_only=False) is False
    assert repris.may_call("withdraw") is False


@pytest.mark.parametrize("nom", sorted(INCONCLUANTS))
def test_an_answer_that_concludes_nothing_still_lets_the_flat_happen(
        tmp_path, nom):
    """… et le jumeau, dans l'autre sens : ce qui RÉDUIT le risque garde
    son chemin de §6.2. Sans ce test, un enregistreur qui bloquerait tout
    passerait la famille précédente sans rien prouver."""
    repris = _answered_with(tmp_path, INCONCLUANTS[nom])
    for verb in PASSES:
        assert repris.may_call(verb) is True, verb
    assert repris.may_call("place", reduce_only=True) is True


def test_an_answer_whose_body_is_not_the_declared_capture_reconciles_nothing(
        tmp_path):
    """§3.4 — « une ligne exchange dont le `body` n'est pas la capture
    déclarée ». L'empreinte du corps est là pour ça : si elle ne
    correspond pas au corps, la ligne ne dit pas ce qu'elle prétend dire,
    et une ligne qu'on ne peut pas croire ne réconcilie rien.

    La falsification porte sur la DERNIÈRE ligne, donc la chaîne se relit
    encore : ce test discrimine bien l'empreinte du corps, pas le
    chaînage — que le test de chaîne rompue couvre déjà.
    """
    recorder = _recorder(tmp_path)
    line = recorder.call("place", {"cloid": "0x01"})
    recorder.answer(call_seq=line["seq"], capture="sdk_decoded",
                    body={"status": "ok"})
    lines = _lines(recorder)
    lines[-1]["body_sha256"] = "0" * 64
    recorder.path.write_text(
        "".join(json.dumps(one, ensure_ascii=False) + "\n" for one in lines),
        encoding="utf-8")
    repris = T.Recorder.reopen(recorder.path)
    assert repris.may_call("place", reduce_only=False) is False
    assert repris.may_call("withdraw") is False
    assert repris.may_call("cancel") is True


def test_a_capture_outside_the_two_declared_ones_refuses_the_line(tmp_path):
    """§3.2 — la capture d'une ligne exchange est `sdk_decoded` ou
    `http_bytes`, et rien d'autre. Le schéma est fermé : une capture qu'on
    ne sait pas nommer est une capture dont on ne sait pas ce qu'elle
    contient, et elle est refusée À L'ÉCRITURE, pas jugée après coup."""
    recorder = _recorder(tmp_path)
    line = recorder.call("place", {"cloid": "0x01"})
    with pytest.raises(ExecutionRefusal):
        recorder.answer(call_seq=line["seq"], capture="copie_ecran",
                        body={"status": "ok"})


def test_a_traced_withdrawal_hands_back_the_body_and_judges_nothing(tmp_path):
    """L'enregistreur atteste l'ALLER ET LE RETOUR écrits durablement ; il
    ne dit rien de ce que l'exchange a répondu.

    L'issue est donc `recorded`, jamais `accepted` : qualifier ce corps est
    le travail de la porte, sur les règles §7 de la politique gelée. Et le
    corps rendu ici est un refus documenté — que `conclusive` ne tient PAS
    pour concluant, parce qu'elle répond à l'autre question (« un
    redémarrage peut-il rouvrir ? »). Deux questions, deux fonctions : une
    seule pour les deux serait la même vérité tenue sur deux surfaces.
    """
    refus = {"status": "err", "response": "User or API Wallet does not exist."}
    recorder = _recorder(tmp_path)
    outcome = recorder.withdrawal(lambda: refus)
    assert outcome["outcome"] == "recorded"
    assert outcome["body"] == refus
    assert outcome["reread_required"] is False
    assert recorder.owed_reread is False
    assert T.conclusive(_lines(recorder)[-1]) is False


def test_every_issue_of_a_traced_withdrawal_carries_the_body_key(tmp_path,
                                                                 monkeypatch):
    """La clé `body` est TOUJOURS là, à `None` quand il n'y a pas de corps.
    Un appelant qui doit deviner si une clé existe finit par la lire quand
    elle n'est pas là, ou par ne pas la lire quand elle l'est."""
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", Broken(after=0))
    assert recorder.withdrawal(lambda: {"status": "ok"})["body"] is None
    monkeypatch.undo()
    deux = _recorder(tmp_path / "deux")
    monkeypatch.setattr(T, "write_durably", Broken(after=1))
    assert deux.withdrawal(lambda: {"status": "ok"})["body"] is None
