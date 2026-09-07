"""LE PILOTE DE SONDE — la séquence, les arrêts, la mise à plat, la
publication.

`MACHINE-V2.md` §2ter.5 ; contrat L3 §6.1, §6.2, §6.5 ; plan d'exécution
externe §4.

CE QU'IL FAIT, ET CE QU'IL NE FAIT PAS
---------------------------------------
Il ORCHESTRE : l'ordre des contrôles, ce qui arrête tout, ce qui déclenche
la mise à plat, ce qui est publié. Il ne mesure AUCUN résultat de classe C
— ceux-là exigent l'exchange, et le mécanisme de chaque scénario est un
seam injecté (`scenario`) que le lot suivant écrira.

Tout ce qui touche l'extérieur est injecté : le transport, la dérivation,
le contrôle des dépendances, le mécanisme de scénario. C'est ce qui permet
de prouver la séquence entière SANS clé, SANS réseau et SANS argent — et
c'est aussi ce qui rend vérifiable la seule question qui compte pour un
mode sec : *le transport a-t-il été touché ?*
"""
from __future__ import annotations

import time

from . import identity_check as I
from . import probe as R
from . import transcript as T
from .execution import ExecutionRefusal

#: Les deux verdicts du pilote. `RUN` ne dit pas « les scénarios passent » —
#: il dit que la campagne s'est déroulée sans rupture. Aucun scénario ne
#: vaut `pass` dans ce lot, et §6.5 interdit d'en sauver un d'une tentative
#: rompue.
RUN, BLOCK = "RUN", "BLOCK"

#: Les états de campagne de §6.1, réduits à ce que ce lot peut atteindre.
RUNNING, ARMED = "RUNNING", "ARMED"

#: LE SEUL RÉSEAU QUE CE PILOTE ACCEPTE. Le mainnet n'est pas « refusé
#: ailleurs » : il est refusé ICI, avant qu'un objet capable de signer
#: existe. Un signataire qui existe est un signataire qui peut partir.
ALLOWED_NETWORK = "testnet"

SCENARIOS = R.SCENARIOS


def _bare_probe(candidate, network, account, commit="0" * 40, run=None):
    """Une sonde SANS lecture de commit, pour ce qui n'en a pas besoin.

    `Probe.__init__` lit HEAD et refuse si l'arbre s'en écarte — c'est
    juste, et c'est ce qui garantit qu'un rapport publié nomme le code qui
    a tourné. Mais établir le PLAN n'a pas besoin de cette garantie, et la
    payer obligerait à un arbre propre pour lister dix identités.

    Le plan reste celui de `Probe.plan()`, la seule implémentation : on
    n'en écrit pas une seconde qui divergerait.
    """
    sonde = object.__new__(R.Probe)
    sonde.candidate, sonde.network, sonde.account = candidate, network, account
    sonde.commit = commit
    sonde._now = time.time
    sonde.run = run or f"{network}-{int(time.time())}"
    return sonde


def plan_of(candidate, network) -> list:
    """La séquence des dix scénarios, avec leurs identités."""
    return _bare_probe(candidate, network, "0x0").plan()


def _refuse_the_network(network) -> str:
    """Le réseau est IMPOSÉ, jamais déduit — et refusé avant tout le reste.

    Une valeur absente ne bascule sur rien : elle refuse. Le mot `mainnet`
    refuse aussi, et il refuse ici plutôt qu'au moment de signer, parce
    qu'entre les deux un signataire aurait été construit.
    """
    nom = str(network or "").strip().lower()
    if not nom:
        raise ExecutionRefusal(
            "aucun réseau déclaré — une valeur absente ne choisit pas un "
            "réseau, elle refuse")
    if nom != ALLOWED_NETWORK:
        raise ExecutionRefusal(
            f"réseau {nom!r} refusé : ce pilote ne s'exécute que sur "
            f"{ALLOWED_NETWORK!r}, et le refus tombe AVANT qu'un signataire "
            f"existe")
    return nom


def run(*, network, candidate, env, derive, dependencies, directory,
        transport=None, scenario=None, probe=None, dry_run=False,
        out=print) -> dict:
    """Une campagne, du contrôle préalable à la publication."""
    reseau = _refuse_the_network(network)

    # 1 · LES PRÉCONDITIONS, AVANT TOUT CONTACT. Aucun appel de transport
    #     n'a lieu tant qu'elles ne sont pas tenues : un premier contact
    #     non voulu ne se rattrape pas.
    identity = I.check(env=env, derive=derive)
    deps = dependencies() if callable(dependencies) else dependencies
    refus = list(identity["why"]) + list(deps["why"])
    sonde = probe or _bare_probe(candidate, reseau,
                                 identity["account_address"] or "0x0")
    squelette = {"verdict": BLOCK, "state": RUNNING, "dry_run": dry_run,
                 "network": reseau, "identity": identity,
                 "dependencies": deps,
                 "scenarios": [{**pas, "status": R.NOT_MEASURED}
                               for pas in sonde.plan()],
                 "flat": {"ran": False, "proven": False},
                 "published": None, "why": refus}
    if refus:
        for raison in refus:
            out(f"BLOCK : {raison}")
        return squelette

    # 2 · LE MODE SEC NE TOUCHE RIEN. Il rend le plan et l'état des
    #     préconditions — un mode sec muet se lance pour ne rien apprendre.
    if dry_run:
        out("mode sec : aucun transport n'est appelé")
        return {**squelette, "verdict": RUN}

    if transport is None:
        raise ExecutionRefusal("aucun transport injecté — ce pilote n'en "
                               "construit pas, c'est la frontière")

    recorder = T.Recorder(
        directory=directory, code_sha256=sonde.commit,
        plan_sha256=T.digest_of(sonde.plan()),
        policy_sha256=T.digest_of("politique gelée, vide"),
        network=reseau, account=identity["account_address"],
        run=sonde.run, attempt="1")

    def lire(verbe):
        """Une lecture, ENREGISTRÉE. §6.2 les laisse passer même quand
        l'enregistreur ne peut plus écrire : les bloquer transformerait une
        panne de témoin en position inconnue."""
        demande = recorder.call(verbe, {})
        corps = transport(verbe)
        if demande is not None:
            recorder.answer(call_seq=demande["seq"], capture="sdk_decoded",
                            body=corps)
        return corps

    # 3 · LA BORNE D'OUVERTURE, puis les dix scénarios dans l'ordre.
    lire("clearinghouseState")
    state, joues = RUNNING, []
    for pas in sonde.plan():
        nom = pas["scenario"]
        joues.append(nom)
        try:
            if scenario is not None:
                scenario(nom, recorder=recorder, transport=transport)
        except Exception as exc:                # noqa: BLE001
            # §6.1 — toute rupture fait passer en ARMED, et la campagne
            # CESSE d'émettre. Continuer ajouterait des scénarios non
            # probants à une tentative déjà non probante.
            out(f"rupture sur {nom} ({type(exc).__name__}) — campagne ARMED")
            state = ARMED
            break

    # 4 · LA MISE À PLAT, si et seulement si la campagne est armée.
    flat = {"ran": False, "proven": False}
    if state == ARMED:
        flat = _flatten(lire, transport, recorder, out)

    # 5 · LES BORNES DE CLÔTURE. Elles sont POSTÉRIEURES aux scénarios, et
    #     c'est ce qui les rend probantes — donc aussi ce qui empêche une
    #     tentative rompue de sauver quoi que ce soit (§6.5).
    lire("clearinghouseState")
    lire("openOrders")

    publie = sonde.report(attempt=directory)
    verdict = RUN if state == RUNNING else BLOCK
    return {"verdict": verdict, "state": state, "dry_run": False,
            "network": reseau, "identity": identity, "dependencies": deps,
            # AUCUN SCÉNARIO NE VAUT `pass`. Le pilote a joué la séquence ;
            # les prédicats de §5 se dérivent de bornes et de lectures qui
            # ne sont pas dans ce lot.
            "scenarios": [{**pas, "status": R.NOT_MEASURED}
                          for pas in sonde.plan()],
            "attempted": joues, "flat": flat, "published": publie, "why": []}


def _flatten(lire, transport, recorder, out) -> dict:
    """§6.2 — inventaire, neutralisation, relecture.

    « Prouvée » ne se déclare pas : elle se lit sur une position relue
    NULLE. Une position non nulle après sortie laisse la tentative en
    `ARMED`, et surtout pas en « mise à plat prouvée ».
    """
    out("mise à plat : inventaire, neutralisation, relecture")
    ouverts = lire("openOrders") or {}
    for ordre in (ouverts.get("orders") or []):
        demande = recorder.call("cancel", {"oid": ordre.get("oid")})
        corps = transport("cancel", oid=ordre.get("oid"))
        if demande is not None:
            recorder.answer(call_seq=demande["seq"], capture="sdk_decoded",
                            body=corps)
    apres = lire("clearinghouseState") or {}
    position = apres.get("position")
    return {"ran": True, "proven": position == 0 or position == 0.0,
            "position": position}


def report_lines(report) -> list:
    """Ce qui se lit d'un coup d'œil. Aucune valeur secrète n'y transite
    parce qu'aucune n'est dans le rapport — pas parce qu'on la filtre."""
    lignes = [f"verdict     : {report['verdict']}",
              f"état        : {report['state']}",
              f"réseau      : {report['network']}",
              f"mode sec    : {report['dry_run']}",
              f"mise à plat : {report['flat']}"]
    lignes += I.report_lines(report["identity"])
    return lignes + [f"  refus : {raison}" for raison in report["why"]]
