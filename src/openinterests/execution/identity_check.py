"""LE CONTRÔLE D'IDENTITÉ — ce qui se prouve hors ligne, et ce qui ne s'y
prouve pas.

`MACHINE-V2.md` §2ter.5 ; plan d'exécution externe §3.2, §3.3, §3.4.

LA LIGNE QUI NE SE FRANCHIT PAS
--------------------------------
Une dérivation locale établit **quelle adresse porte cette clé**. Elle
n'établit PAS que cette adresse est un agent AUTORISÉ sur le réseau
d'essai : cette autorisation vit chez l'exchange, et rien de ce qui se
calcule ici ne la remplace.

Le rapport porte donc DEUX verdicts séparés, et **aucune combinaison de
preuves locales ne produit « agent autorisé »**. Ce n'est pas une
politesse de rédaction : il n'existe dans ce module aucune valeur qui
puisse le dire. Un module qui ne PEUT pas l'écrire est plus sûr qu'un
module qui choisit de ne pas l'écrire.

ET AUCUN SECRET NE SORT
------------------------
Ni dans le rapport, ni sur la sortie, ni dans un message de refus, ni dans
une trace d'exception. La dernière est celle qu'on oublie : une trace
voyage dans les journaux, les rapports d'erreur et les tickets, et une clé
qui y figure est une clé publiée — aucune rotation ne rattrape ce qui est
déjà écrit.
"""
from __future__ import annotations

from pathlib import Path

from .execution import ExecutionRefusal

#: TROIS verdicts LOCAUX, et le troisième est celui qui manquait.
#:
#: `LOCAL_IDENTITY_PASS` dit que les cinq preuves locales tiennent — et il
#: exige que la VRAIE dérivation ait pu tourner. Sans dépendances résolues,
#: elle n'a pas pu : la bibliothèque n'est pas là, et ce qui a dérivé
#: l'adresse était une doublure. Conclure « identité locale validée » sur
#: une adresse produite par une doublure serait affirmer une mesure qu'on
#: n'a pas faite.
#:
#: `LOCAL_IDENTITY_NOT_RUN` porte ce cas, et il se DÉRIVE d'un fait — les
#: épingles ne sont pas résolues — jamais d'une déclaration d'appelant.
LOCAL_PASS = "LOCAL_IDENTITY_PASS"
LOCAL_BLOCK = "LOCAL_IDENTITY_BLOCK"
LOCAL_NOT_RUN = "LOCAL_IDENTITY_NOT_RUN"

#: LE SECOND VERDICT — CELUI DE L'AUTORISATION — ET IL N'A QU'UNE VALEUR.
#:
#: Il ne se confond pas avec `LOCAL_IDENTITY_NOT_RUN` : celui-là dit « le
#: contrôle local n'a pas pu être fait », celui-ci dit « la question de
#: l'autorisation n'a pas été posée à l'exchange, et rien d'ici ne peut y
#: répondre ». Deux ignorances différentes ; les fondre en une seule ferait
#: croire qu'une seule action les lève. Il n'existe pas de constante
#: qui dise « autorisé » : la seule preuve d'autorisation est une action
#: externe, chez l'exchange, sous une autorisation distincte de Vincent.
TESTNET_NOT_RUN = "TESTNET_AUTHORIZATION_NOT_RUN"

#: L'ordre du groupe secp256k1. Une clé est un scalaire de [1, n−1] : hors
#: de là, ce n'est pas une clé, quelle que soit sa forme.
CURVE_ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

#: Les variables sans lesquelles il n'y a rien à contrôler.
REQUIRED = ("HL_AGENT_KEY", "HL_ACCOUNT_ADDRESS")

#: Le fichier d'épingles, seule source d'installation autorisée.
PINS = Path(__file__).resolve().parents[3] / "deploy/probe-requirements.txt"


def _address(value) -> str:
    """Une adresse sous sa forme comparable : minuscules, sans `0x`.

    Deux écritures de la même adresse SONT la même adresse. Comparer des
    chaînes brutes ferait passer `0xAB…` et `ab…` pour distinctes, et la
    séparation des identités serait déclarée sur une différence de casse.
    """
    text = str(value or "").strip().lower()
    return text[2:] if text.startswith("0x") else text


def _key_is_usable(raw) -> "str | None":
    """La raison pour laquelle cette chaîne n'est pas une clé, ou `None`.

    La raison ne cite JAMAIS la valeur — elle décrit sa forme. « 63
    caractères au lieu de 64 » dit tout ce qu'un opérateur doit savoir sans
    rien publier.
    """
    text = str(raw or "").strip()
    text = text[2:] if text.lower().startswith("0x") else text
    if not text:
        return "HL_AGENT_KEY est vide"
    if len(text) != 64:
        return (f"HL_AGENT_KEY fait {len(text)} caractères hexadécimaux au "
                f"lieu de 64")
    try:
        scalar = int(text, 16)
    except ValueError:
        return "HL_AGENT_KEY n'est pas hexadécimal"
    if scalar == 0:
        return "HL_AGENT_KEY vaut zéro, qui n'est pas un scalaire de courbe"
    if scalar >= CURVE_ORDER:
        return ("HL_AGENT_KEY dépasse l'ordre du groupe secp256k1 : hors de "
                "[1, n−1], ce n'est pas une clé")
    return None


def _account_is_usable(raw) -> "str | None":
    """La raison pour laquelle cette chaîne n'est pas une adresse, ou `None`.

    Le contrôle portait sur la CLÉ seulement : `HL_ACCOUNT_ADDRESS` pouvait
    valoir n'importe quoi — un mot, une adresse tronquée, un zéro — et rien
    ne l'arrêtait avant qu'un transcript le publie. Une mesure qui nomme un
    compte qui n'existe pas ne se revérifie pas, et « la variable est
    remplie » n'est pas « la variable est exploitable ».
    """
    text = str(raw or "").strip()
    text = text[2:] if text.lower().startswith("0x") else text
    if not text:
        return "HL_ACCOUNT_ADDRESS est vide"
    if len(text) != 40:
        return (f"HL_ACCOUNT_ADDRESS fait {len(text)} caractères "
                f"hexadécimaux au lieu de 40")
    try:
        valeur = int(text, 16)
    except ValueError:
        return "HL_ACCOUNT_ADDRESS n'est pas hexadécimal"
    if valeur == 0:
        return "HL_ACCOUNT_ADDRESS vaut zéro, qui ne désigne aucun compte"
    return None


def check(*, env, derive=None, dependencies=None) -> dict:
    """Les preuves LOCALES, et rien d'autre.

    `derive` est injectée — c'est la frontière. Les tests ne touchent donc
    jamais la vraie dérivation, et la vraie dérivation n'est jamais appelée
    sur une valeur qui n'a pas été validée d'abord : `check` refuse AVANT
    de dériver, sinon une chaîne quelconque atteindrait une bibliothèque de
    cryptographie et son message d'erreur porterait la valeur.
    """
    # LE SEAM EST EXIGÉ, ET SON ABSENCE SE DIT. Un paramètre obligatoire
    # aurait rendu une `TypeError` nue ; pire, un défaut valant la VRAIE
    # dérivation aurait chargé une bibliothèque de cryptographie sur un
    # chemin où personne ne l'a demandée. Ni l'un ni l'autre : un refus
    # nommé, avant tout import.
    if derive is None:
        raise ExecutionRefusal(
            "aucun seam de dérivation injecté — ce contrôle ne charge pas de "
            "bibliothèque de son propre chef ; passer `derive=default_derive` "
            "pour la vraie dérivation")

    why, agent = [], None
    for name in REQUIRED:
        if not str(env.get(name, "") or "").strip():
            why.append(f"{name} est absente ou vide de l'environnement")
    compte = _address(env.get("HL_ACCOUNT_ADDRESS"))
    if str(env.get("HL_ACCOUNT_ADDRESS", "") or "").strip():
        mauvaise_adresse = _account_is_usable(env.get("HL_ACCOUNT_ADDRESS"))
        if mauvaise_adresse:
            why.append(mauvaise_adresse)
            compte = ""

    if "HL_AGENT_KEY" not in [n for n in REQUIRED
                              if not str(env.get(n, "") or "").strip()]:
        mauvaise = _key_is_usable(env.get("HL_AGENT_KEY"))
        if mauvaise:
            why.append(mauvaise)
        else:
            try:
                agent = _address(derive(env["HL_AGENT_KEY"]))
            except Exception as exc:            # noqa: BLE001
                # LE MESSAGE EST JETÉ, PAS RECOPIÉ. Une bibliothèque qui
                # échoue met volontiers la valeur fautive dans son texte ;
                # la relayer publierait la clé dans un rapport de refus.
                why.append(f"la dérivation a échoué "
                           f"({type(exc).__name__}) — message masqué")

    # LES DÉPENDANCES DÉCIDENT SI LE CONTRÔLE A PU AVOIR LIEU. Non
    # résolues, la vraie dérivation n'a pas pu tourner : l'adresse vient
    # d'une doublure, et rien de ce qui en découle ne vaut « validé ».
    deps = check_dependencies() if dependencies is None else dependencies
    pas_fait = [] if deps["ok"] else [
        f"dépendances non résolues, la vraie dérivation n'a pas pu "
        f"tourner : {raison}" for raison in deps["why"]]

    distinct = bool(agent) and bool(compte) and agent != compte
    if agent and compte and not distinct:
        why.append("l'adresse de l'agent est IDENTIQUE à celle du compte : "
                   "la séparation des identités n'existe pas, et la clé "
                   "d'exécution n'est jamais la clé maître")

    # L'ORDRE COMPTE. Un refus local est un fait établi, même sans
    # dépendances : une clé de 63 caractères est trop courte quelle que
    # soit la bibliothèque installée. `NOT_RUN` ne couvre donc pas un
    # `BLOCK` — il couvre l'absence de conclusion POSITIVE.
    if why:
        verdict = LOCAL_BLOCK
    elif pas_fait:
        verdict = LOCAL_NOT_RUN
    else:
        verdict = LOCAL_PASS

    return {"local": verdict,
            "why": why, "not_run_because": pas_fait,
            "agent_address": f"0x{agent}" if agent else None,
            "account_address": f"0x{compte}" if compte else None,
            "distinct": distinct,
            # TOUJOURS, et par aucun chemin autre chose.
            "testnet_authorization": TESTNET_NOT_RUN}


def report_lines(report) -> list:
    """Ce qui se publie : des faits publics, et le rappel de ce qui n'est
    pas prouvé. Les valeurs secrètes ne transitent pas par ici parce
    qu'elles ne sont pas dans le rapport — pas parce qu'on les filtre."""
    lignes = [f"identité locale : {report['local']}",
              f"adresse agent   : {report['agent_address'] or '—'}",
              f"adresse compte  : {report['account_address'] or '—'}",
              f"distinctes      : {report['distinct']}",
              f"autorisation    : {report['testnet_authorization']} "
              f"— aucune preuve locale ne peut l'établir"]
    lignes += [f"  refus : {raison}" for raison in report["why"]]
    return lignes + [f"  non fait : {raison}"
                     for raison in report.get("not_run_because", ())]


def check_dependencies(path=PINS, installed=None) -> dict:
    """Les dépendances sont ÉPINGLÉES, ou c'est un refus.

    Le plan disait `uv pip install hyperliquid-python-sdk eth-account` :
    trois mots, et une version « latest » téléchargée AU MOMENT de la
    sonde. Deux exécutions du même commit pourraient alors tourner sur deux
    bibliothèques différentes, et le rapport ne saurait pas dire laquelle.

    Deux refus, et le second est celui qui compte : aucune épingle écrite,
    ou une version INSTALLÉE qui diverge de l'épingle. Deux surfaces qui se
    contredisent valent moins qu'une seule qui refuse.
    """
    if installed is None:
        from importlib import metadata

        def installed(nom):                     # noqa: E306
            try:
                return metadata.version(nom)
            except Exception:                   # noqa: BLE001
                return None

    why, pins = [], {}
    # UN FICHIER D'ÉPINGLES ABSENT EST UN REFUS, PAS UNE EXCEPTION. « Je
    # n'ai pas pu lire » n'est pas « il n'y a rien à installer », et une
    # `FileNotFoundError` nue ferait tomber un contrôle préalable là où il
    # doit rendre un verdict lisible.
    fichier = Path(path)
    if not fichier.is_file():
        return {"ok": False, "pins": {},
                "why": [f"fichier d'épingles introuvable : {fichier} — les "
                        f"dépendances de la sonde ne sont pas déclarées"]}
    lignes = fichier.read_text(encoding="utf-8").splitlines()
    for ligne in lignes:
        texte = ligne.split("#", 1)[0].strip()
        if not texte:
            continue
        if "==" not in texte:
            why.append(f"dépendance non épinglée : {texte!r}")
            continue
        nom, version = texte.split("==", 1)
        pins[nom.strip()] = version.strip()

    if not pins:
        why.append("aucune épingle `nom==version` : les dépendances de la "
                   "sonde ne sont pas résolues, et une dépendance non "
                   "épinglée ne devient pas acceptable parce qu'on est "
                   "pressé")
    for nom, attendue in pins.items():
        presente = installed(nom)
        if presente != attendue:
            why.append(f"{nom} : épinglé {attendue}, installé "
                       f"{presente or 'rien'} — le verrou et l'installation "
                       f"divergent")
    return {"ok": not why, "why": why, "pins": pins}


def default_derive(secret):                     # pragma: no cover — réseau nul
    """LA VRAIE DÉRIVATION, isolée et jamais appelée par les tests.

    Import tardif : sans la bibliothèque épinglée, le refus nomme le
    fichier d'épingles au lieu de laisser une `ImportError` nue remonter.
    Aucun réseau, aucune signature — une dérivation est un calcul local.
    """
    try:
        from eth_account import Account
    except ImportError as exc:
        raise RuntimeError(
            f"`eth-account` absent — installer les dépendances épinglées de "
            f"{PINS}, jamais une version « latest »") from exc
    return Account.from_key(secret).address
