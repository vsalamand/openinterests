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

#: Le commit que `_bare_probe` porte quand personne ne lui en donne. Il ne
#: doit JAMAIS atteindre un transcript : un rapport qui nomme `0000…0`
#: nomme un commit qui n'a pas existé.
ZERO_COMMIT = "0" * 40

#: L'IDENTIFIANT DE TENTATIVE, ET LE MOT `attempt` EN PORTE DEUX SENS.
#:
#: `Recorder(attempt=…)` attend l'IDENTIFIANT de la tentative (§4.2 :
#: `data/probe/<réseau>/<run>/<tentative>/`). `Probe.report(attempt=…)`
#: attend le CHEMIN du répertoire à relire. Les deux sont corrects chez eux
#: et le mot est le même : le nommer ici évite de lire l'un en croyant
#: l'autre, ce qu'un relecteur du gate a fait — et il a eu raison de le
#: signaler, parce qu'une collision de vocabulaire sur un champ de
#: traçabilité finit par produire une trace fausse.
ATTEMPT_ID = "1"

#: Le compte que rien ne désigne. Symétrique de `ZERO_COMMIT` : un rapport
#: qui nomme `0x0` ne nomme aucun compte, et l'écrire dans un transcript
#: ferait circuler une tentative rattachée à personne.
ZERO_ACCOUNT = "0x0"


def _bare_probe(candidate, network, account, commit=None, run=None):
    """Une sonde SANS lecture de commit — POUR LE PLAN, ET RIEN D'AUTRE.

    `Probe.__init__` lit HEAD et refuse si l'arbre s'en écarte : c'est ce
    qui garantit qu'un rapport publié nomme le code qui a tourné. Établir
    le PLAN n'a pas besoin de cette garantie, et la payer obligerait à un
    arbre propre pour lister dix identités.

    ELLE N'EST PLUS LE REPLI DE `run()`, et c'est un correctif du gate.
    Le chemin le plus simple à appeler était celui qui SAUTAIT la
    vérification : une campagne réelle pouvait publier un rapport nommant
    `0000…0`. Rien n'était faux à l'affichage, et tout était muet sur ce
    qui compte.

    Le plan reste celui de `Probe.plan()`, la seule implémentation : on
    n'en écrit pas une seconde qui divergerait.
    """
    commit = ZERO_COMMIT if commit is None else commit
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
    # LE PLAN N'A PAS BESOIN DE HEAD, et les refus tombent AVANT la vraie
    # sonde. Construire `Probe` ici ferait remonter l'exception d'un arbre
    # qui s'écarte de sa tête À LA PLACE de la liste des refus : un
    # opérateur perdrait le message actionnable — celui qui nomme la
    # variable absente ou la dépendance non épinglée — au profit d'une
    # exception qui ne nomme que le premier problème rencontré.
    squelette = {"verdict": BLOCK, "state": RUNNING, "dry_run": dry_run,
                 "network": reseau, "identity": identity,
                 "dependencies": deps,
                 "scenarios": [{**pas, "status": R.NOT_MEASURED}
                               for pas in plan_of(candidate, reseau)],
                 "flat": {"ran": False, "proven": False},
                 "attempted": [], "results": {}, "armed_on": None,
                 "attempt_id": ATTEMPT_ID, "attempt_directory": str(directory),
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

    # UNE CAMPAGNE QUI N'EXERCE RIEN NE REND PAS `RUN`.
    #
    # Sans mécanisme de scénario, la boucle ne touchait aucun transport, ne
    # pouvait jamais lever, et la campagne se terminait sur `RUN` avec dix
    # noms « tentés » — indiscernable d'une campagne où les dix scénarios
    # ont réellement tourné. Vert parce que rien n'a été mesuré, et rien
    # dans le rapport ne distinguait « le seam n'existe pas encore » de
    # « tout est passé ». C'est le motif des sept défauts du 13 août.
    if scenario is None:
        raise ExecutionRefusal(
            "aucun mécanisme de scénario injecté : une campagne qui "
            "n'exerce rien rendrait un vert indiscernable d'une campagne "
            "complète — utiliser `dry_run=True` pour n'obtenir que le plan")

    # ET LE COMPTE EST CONTRÔLÉ COMME LE COMMIT. Le refus posé sur
    # `ZERO_COMMIT` n'avait pas son symétrique : `account_address or "0x0"`
    # laissait construire la sonde sur un compte placeholder, puis ouvrir
    # et publier un transcript rattaché à personne.
    compte = identity["account_address"]
    if not compte or compte in (ZERO_ACCOUNT, f"0x{'0' * 40}"):
        raise ExecutionRefusal(
            f"compte non exploitable pour une tentative : {compte!r} — une "
            f"mesure qui ne nomme pas le compte qui l'a produite ne se "
            f"revérifie pas")

    # LA VRAIE SONDE, avec sa lecture de HEAD — et seulement maintenant,
    # une fois les refus rendus lisibles. Un repli qui saute la
    # vérification ferait du chemin le plus simple à appeler le seul qui ne
    # garantit rien.
    sonde = probe if probe is not None else R.Probe(
        candidate=candidate, network=reseau, account=compte)

    # AUCUN COMMIT FICTIF N'ATTEINT LE TRANSCRIPT. Le placeholder sert au
    # plan, où rien n'est publié ; l'écrire dans une tentative ferait dire
    # à un rapport qu'une campagne a tourné sur un commit inexistant, et
    # c'est exactement la traçabilité que ce lot prétend tenir.
    if not R._is_a_sha(sonde.commit) or sonde.commit == ZERO_COMMIT:
        raise ExecutionRefusal(
            f"commit non exploitable pour une tentative : "
            f"{sonde.commit!r} — un rapport qui ne nomme pas le code qui a "
            f"tourné ne se revérifie pas")

    recorder = T.Recorder(
        directory=directory, code_sha256=sonde.commit,
        plan_sha256=T.digest_of(sonde.plan()),
        policy_sha256=T.digest_of("politique gelée, vide"),
        network=reseau, account=identity["account_address"],
        # `attempt` ICI est l'IDENTIFIANT de la tentative ; celui de
        # `sonde.report(attempt=…)`, plus bas, est le CHEMIN à relire.
        run=sonde.run, attempt=ATTEMPT_ID)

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
    #
    # ET LA CAMPAGNE DIT CE QU'ELLE FAIT. Le chemin nominal ne disait rien
    # du tout : un opérateur regardait passer une campagne muette, et le
    # test censé prouver qu'aucun secret ne sort sur la sortie ne jugeait
    # AUCUNE sortie — vrai par absence, la faute que ce lot combat.
    out(f"campagne {sonde.run} sur {reseau}, commit {sonde.commit}")
    out(f"compte {identity['account_address']} · agent "
        f"{identity['agent_address']} · {identity['testnet_authorization']}")
    out("borne d'ouverture : lecture de position")
    lire("clearinghouseState")
    state, joues, arme_sur, resultats = RUNNING, [], None, {}
    for pas in sonde.plan():
        nom = pas["scenario"]
        joues.append(nom)
        out(f"scénario {nom}")
        try:
            resultat = scenario(nom, recorder=recorder, transport=transport)
            # UN `RUN` EXIGE DES RÉSULTATS INTERPRÉTABLES, pas seulement
            # des appels qui ne lèvent pas. Un mécanisme qui rend `None`
            # — parce qu'il n'est pas écrit, parce qu'il a avalé son
            # erreur — laissait la campagne finir sur `RUN` avec dix noms
            # « tentés ». Ne rien lever n'est pas avoir mesuré.
            if not isinstance(resultat, dict):
                raise ExecutionRefusal(
                    f"le scénario {nom} n'a rendu aucun résultat "
                    f"interprétable ({type(resultat).__name__}) : ne rien "
                    f"lever n'est pas avoir mesuré")
            resultats[nom] = resultat
        except Exception as exc:                # noqa: BLE001
            # §6.1 — toute rupture fait passer en ARMED, et la campagne
            # CESSE d'émettre. Continuer ajouterait des scénarios non
            # probants à une tentative déjà non probante.
            out(f"rupture sur {nom} ({type(exc).__name__}) — campagne ARMED")
            state, arme_sur = ARMED, nom
            break

    # 4 · LA MISE À PLAT, si et seulement si la campagne est armée.
    flat = {"ran": False, "proven": False}
    if state == ARMED:
        flat = _flatten(lire, transport, recorder, out)

    # 5 · LES BORNES DE CLÔTURE. Elles sont POSTÉRIEURES aux scénarios, et
    #     c'est ce qui les rend probantes — donc aussi ce qui empêche une
    #     tentative rompue de sauver quoi que ce soit (§6.5).
    out("bornes de clôture : position et ordres ouverts")
    lire("clearinghouseState")
    lire("openOrders")

    publie = sonde.report(attempt=directory)   # `attempt` = le CHEMIN
    verdict = RUN if state == RUNNING else BLOCK
    out(f"verdict {verdict} · état {state} · aucun scénario ne vaut `pass` "
        f"dans ce lot")
    return {"verdict": verdict, "state": state, "dry_run": False,
            "network": reseau, "identity": identity, "dependencies": deps,
            # AUCUN SCÉNARIO NE VAUT `pass`. Le pilote a joué la séquence ;
            # les prédicats de §5 se dérivent de bornes et de lectures qui
            # ne sont pas dans ce lot.
            "scenarios": [{**pas, "status": R.NOT_MEASURED}
                          for pas in sonde.plan()],
            "attempted": joues, "results": resultats,
            "armed_on": arme_sur, "flat": flat,
            "attempt_id": ATTEMPT_ID, "attempt_directory": str(directory),
            "published": publie, "why": []}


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
    # `attempted` ET `armed_on` SONT DANS LE RAPPORT, PAS SEULEMENT SUR LA
    # SORTIE. Le message de rupture partait sur `print` : un opérateur qui
    # lit l'artefact publié ne savait pas SUR QUEL scénario la campagne
    # s'était armée. Une sortie qui défile n'est pas une trace.
    lignes = [f"verdict      : {report['verdict']}",
              f"état         : {report['state']}",
              f"réseau       : {report['network']}",
              f"mode sec     : {report['dry_run']}",
              f"scénarios    : {', '.join(report['attempted']) or '—'}",
              f"armé sur     : {report['armed_on'] or '—'}",
              f"mise à plat  : {report['flat']}"]
    lignes += I.report_lines(report["identity"])
    return lignes + [f"  refus : {raison}" for raison in report["why"]]
