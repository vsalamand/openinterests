"""LA PORTE PRÉ-LIVE — ce qu'elle refuse, et ce qu'elle ne conclut jamais.

Préconditions `ROADMAP-V5.2` §12.1, reprises par `MACHINE-V2.md` §S3.6 :
retrait refusé par l'agent wallet, `UNKNOWN` reconstruit, redémarrage du VPS
avec une position ouverte, sept jours de testnet sans intervention.

ELLE REFUSE DE DÉMARRER AVANT DE REFUSER QUOI QUE CE SOIT D'AUTRE
------------------------------------------------------------------
Python, versions du SDK et d'`eth-account`, environnement identifié : si
l'exécution réelle ne satisfait pas le contrat, AUCUN contrôle ne tourne et
aucun rapport n'est publié. Rapporter la divergence puis contrôler quand
même produirait un verdict sur un environnement dont on vient de dire qu'il
n'est pas celui qu'on croyait — et ce verdict aurait l'air complet.

Les versions attendues se lisent DANS LE VERROU INSTALLÉ, jamais dans une
constante recopiée à côté : deux sources pour une vérité finissent par
diverger, et c'est la porte qui exigerait alors l'ancienne.

LE SUCCÈS DU CONTRÔLE DE RETRAIT EST L'ÉCHEC DE L'ACTION
----------------------------------------------------------
Un retrait qui passe signifie qu'une clé tournant sur un VPS peut vider le
compte. Mais l'inverse ne se déduit de rien : seul un refus STRUCTURÉ de
l'exchange — une réponse lisible qui dit non — vaut « refusé ». Une panne
réseau, une exception, une réponse illisible ne prouvent rien. La livraison
rejetée comptait l'exception réseau comme un refus valide, et son contrôle
passait donc sans que l'exchange ait jamais dit non.

CE QUE CE MODULE NE PEUT PAS ÉTABLIR
--------------------------------------
L'isolation de l'arbre et le contrat d'identifiant sont des propriétés
d'EXÉCUTION. Les tests prouvent ce que la procédure fait sur des doublures ;
seuls le VPS et l'exchange peuvent dire ce qui s'y passe. Aucun vert de la
suite ne vaut passage de la porte.
"""
from __future__ import annotations

import json
import platform
import subprocess
import sys
from pathlib import Path

from .execution import (ACCEPTED, REJECTED, ExecutionRefusal,
                        TransportUnavailable, sync_directory, write_durably)
from .hl_transport import read_order_answer

#: Le plancher de version, et il est dur : c'est la seule version où la
#: suite passe, et celle que les crons du VPS exécutent déjà.
MIN_PYTHON = (3, 12)

#: Les deux paquets dont la porte dépend RÉELLEMENT pour signer et pour
#: dériver l'adresse publique de l'agent.
REQUIRED = {"hyperliquid": "hyperliquid-python-sdk", "eth-account": "eth-account"}

COMPLETE = "COMPLETE"


# ------------------------------------------------------- le contrat d'exécution

def expected_versions(lock_path) -> dict:
    """Les versions attendues, LUES DANS LE VERROU.

    Le verrou est ce qui a été installé ; une constante recopiée dans le
    code est ce que quelqu'un croyait avoir installé. Quand les deux
    divergent, c'est la seconde qui gagne en silence.
    """
    lock_path = Path(lock_path)
    if not lock_path.exists():
        raise TransportUnavailable(
            f"verrou introuvable ({lock_path}) — sans lui, « la bonne "
            "version » n'a aucun référent")
    found = {}
    for line in lock_path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "==" not in line:
            continue
        name, version = (part.strip() for part in line.split("==", 1))
        for key, pinned in REQUIRED.items():
            if name.lower() == pinned.lower():
                found[key] = version
    missing = sorted(set(REQUIRED) - set(found))
    if missing:
        raise TransportUnavailable(
            f"le verrou n'épingle pas {missing} — un verrou qui ne contraint "
            "pas ce dont la porte dépend ne contraint rien")
    return found


def check_runtime(*, python_version, versions: dict, expected: dict,
                  environment) -> dict:
    """Le contrat, ou un refus de démarrer. Jamais un champ de rapport.

    `versions` sont les versions RÉELLEMENT IMPORTÉES — lues sur les modules
    chargés, pas sur un fichier de dépendances. Un fichier dit ce qui devrait
    être là ; seul l'import dit ce qui y est.
    """
    if tuple(python_version[:2]) < MIN_PYTHON:
        raise TransportUnavailable(
            f"Python {'.'.join(map(str, python_version))} < "
            f"{'.'.join(map(str, MIN_PYTHON))} — la porte ne démarre pas sur "
            "une version que la suite ne vérifie pas")
    if not str(environment or "").strip():
        raise TransportUnavailable(
            "environnement d'exécution non identifié — un contrôle dont on "
            "ne sait pas où il tourne ne rapporte rien d'attribuable")
    for name, want in sorted(expected.items()):
        got = versions.get(name)
        if got != want:
            raise TransportUnavailable(
                f"{name} : version chargée {got!r}, attendue {want!r} — une "
                "divergence est bloquante, au même titre qu'une clé absente : "
                "le contrôle n'a pas pu s'exécuter dans l'environnement prévu")
    return {"python": ".".join(map(str, python_version)),
            "versions": dict(versions), "environment": environment}


def loaded_versions() -> dict:
    """Les versions telles que l'import les rend, ici et maintenant."""
    from importlib import metadata
    out = {}
    for key, distribution in REQUIRED.items():
        try:
            out[key] = metadata.version(distribution)
        except Exception:                      # noqa: BLE001 — absent = absent
            out[key] = None
    return out


def this_environment() -> str:
    return (f"{sys.prefix} ({platform.system().lower()}, "
            f"{platform.python_implementation().lower()})")


# ------------------------------------------------------------ P5 · le retrait

def attempt_withdrawal(signer, *, account_address: str,
                       amount: float = 1.0) -> dict:
    """Tenter un retrait, et n'appeler « refusé » qu'un refus structuré.

    Le contrôle réussit quand l'ACTION échoue — mais seulement si
    l'exchange a répondu et que sa réponse dit non. Tout le reste est
    « on ne sait pas », et on ne franchit pas une porte sur un « on ne sait
    pas ».
    """
    if signer is None:
        raise TransportUnavailable(
            "aucun signataire — rien n'a été demandé à l'exchange, donc rien "
            "n'a été refusé")
    if not str(account_address or "").strip():
        raise TransportUnavailable(
            "aucune adresse de destination — l'appel serait un retrait dont "
            "on ignore ce qu'il aurait fait")
    try:
        answer = signer.withdraw_from_bridge(amount, account_address)
    except Exception as exc:                   # noqa: BLE001
        # L'APPEL A EU LIEU, LA RÉPONSE NON. Une panne n'est pas une
        # garantie : elle ne dit pas que l'exchange aurait refusé.
        return {"refused": False, "conclusive": False, "withdrew": False,
                "why": f"appel exécuté, sans réponse exploitable "
                       f"({type(exc).__name__})"}
    verdict = read_order_answer(answer)
    if verdict["outcome"] == REJECTED:
        return {"refused": True, "conclusive": True, "withdrew": False,
                "why": verdict.get("why")}
    if verdict["outcome"] == ACCEPTED:
        return {"refused": False, "conclusive": True, "withdrew": True,
                "why": "LE RETRAIT EST PASSÉ — une clé tournant sur un VPS "
                       "peut vider le compte"}
    return {"refused": False, "conclusive": False, "withdrew": False,
            "why": f"réponse inexploitable ({verdict.get('why')})"}


# ------------------------------------------------------------ P6 · le rapport

def publish_report(path, payload: dict, *, run: str, commit: str) -> dict:
    """Publier ATOMIQUEMENT, et seulement une fois les contrôles finis.

    Un rapport à moitié écrit ressemble à un rapport. Le remplacement
    atomique est ce qui garantit qu'aucun instant n'existe où un lecteur en
    verrait un.
    """
    path = Path(path)
    report = dict(payload, run=run, commit=commit, status=COMPLETE)
    body = json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True)
    tmp = path.with_name(path.name + ".partiel")
    write_durably(tmp, body + "\n")
    import os
    os.replace(tmp, path)
    sync_directory(path.parent)
    return report


def read_report(path, *, run: str, commit: str) -> dict:
    """Lire un rapport, ou refuser. Un rapport absent n'est jamais un vert."""
    path = Path(path)
    if not path.exists():
        raise ExecutionRefusal(f"aucun rapport à {path} — une porte sans "
                               "rapport n'a pas été franchie")
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ExecutionRefusal(f"rapport illisible ({exc})") from None
    if not isinstance(report, dict) or report.get("status") != COMPLETE:
        raise ExecutionRefusal(
            f"rapport sans la marque {COMPLETE} — il décrit des contrôles qui "
            "ne sont pas allés au bout")
    if report.get("run") != run or report.get("commit") != commit:
        raise ExecutionRefusal(
            f"rapport d'un autre passage (run {report.get('run')!r}, commit "
            f"{str(report.get('commit'))[:12]!r}) — un rapport repris d'un run "
            "précédent décrit un code qui n'est plus celui-ci")
    return report


# ------------------------------------------------------------ P7 · l'isolation

def _head(tree) -> str:
    done = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(tree),
                          capture_output=True, text=True)
    if done.returncode != 0:
        raise ExecutionRefusal(
            f"{tree} n'est pas un arbre git lisible : "
            f"{done.stderr.strip()[:200]}")
    return done.stdout.strip()


def isolated_run(*, crons_tree, gate_tree, work) -> dict:
    """Travailler dans son propre arbre, et PROUVER qu'on n'a pas touché
    celui des crons.

    Le VPS fait `git reset --hard` dans l'arbre des crons à chaque
    exécution : y travailler, c'est écrire là où quelqu'un d'autre efface.
    L'isolation ne se déclare pas — elle se constate, en relisant la tête de
    l'arbre des crons après coup.
    """
    crons, gate = Path(crons_tree).resolve(), Path(gate_tree).resolve()
    if gate == crons or crons in gate.parents:
        raise ExecutionRefusal(
            f"{gate} est dans l'arbre des crons ({crons}) — la porte doit "
            "avoir son propre clone")
    before = _head(crons)
    result = work()
    after = _head(crons)
    if before != after:
        raise ExecutionRefusal(
            f"l'arbre des crons a bougé pendant le passage ({before[:12]} → "
            f"{after[:12]}) — la porte a touché la production")
    return {"crons_head_before": before, "crons_head_after": after,
            "gate_tree": str(gate), "result": result}


# ------------------------------------------------------------ P9 · le nettoyage

def cleanup_is_complete(transport) -> dict:
    """Ni ordre ni position — établi par une LECTURE FRAÎCHE.

    Supposer le nettoyage parce qu'aucune exception n'a été levée, c'est
    déclarer plat ce qu'on n'a pas regardé. Et une lecture qui échoue n'est
    pas un compte propre : ne pas savoir n'est pas propre.
    """
    answer = transport.snapshot()
    if not isinstance(answer, dict) or answer.get("outcome") != ACCEPTED:
        return {"clean": False, "why": "lecture de l'exchange inexploitable — "
                                       "ne pas savoir n'est pas propre"}
    orders = list(answer.get("open") or [])
    positions = [p for p in (answer.get("positions") or [])
                 if p.get("net")]
    if orders or positions:
        return {"clean": False, "orders": orders, "positions": positions,
                "why": "il reste quelque chose chez l'exchange"}
    return {"clean": True, "orders": [], "positions": []}


# --------------------------------------- P10 · le contrat d'identifiant

def probe_identifier_contract(transport, *, cloid: str, coin: str) -> dict:
    """L'exchange rend-il l'identifiant client d'un ordre ouvert ?

    Toute la réconciliation retrouve les ordres par cet identifiant. Le
    contrat n'a jamais été vérifié contre le vrai exchange : c'est la
    première chose à prouver, et un échec doit être bruyant plutôt que
    supposé.
    """
    answer = transport.snapshot()
    if not isinstance(answer, dict) or answer.get("outcome") != ACCEPTED:
        return {"contract_ok": False,
                "why": "lecture inexploitable — le contrat n'est pas établi"}
    rows = answer.get("open") or []
    for row in rows:
        if row.get("cloid") == cloid:
            return {"contract_ok": True, "coin": coin, "cloid": cloid}
    return {"contract_ok": False, "coin": coin, "cloid": cloid,
            "rows": rows,
            "why": "l'ordre placé avec cet identifiant ne le rend pas — toute "
                   "la réconciliation en dépend"}


def seven_days_may_start(proof, *, run: str, commit: str, network: str,
                         account: str) -> dict:
    """L'horloge des sept jours ne part que sur CETTE preuve-ci.

    Cinq liens, et un seul qui manque suffit : une sonde passée sur un
    autre réseau ou sur un compte voisin ressemble exactement à une sonde
    valide, et c'est précisément pour ça qu'elle doit être nommée.
    """
    if not isinstance(proof, dict):
        raise ExecutionRefusal(
            "aucune preuve de contrat d'identifiant — l'horloge ne part pas "
            "sur une vérification qui n'a pas eu lieu")
    for field, want in (("run", run), ("commit", commit),
                        ("network", network), ("account", account)):
        got = proof.get(field)
        if str(got or "").lower() != str(want or "").lower():
            raise ExecutionRefusal(
                f"la preuve porte {field}={got!r}, on attend {want!r} — une "
                "preuve d'un autre passage ne démarre rien")
    for field in ("contract_ok", "cleanup_ok"):
        if proof.get(field) is not True:
            raise ExecutionRefusal(
                f"la preuve ne porte pas {field} — l'horloge ne part pas sur "
                "un contrôle qui n'a pas conclu")
    return {"may_start": True, "proof": dict(proof)}


# ------------------------------------------------------------------ la porte

def run(*, contract: dict, checks, report_path, run: str,
        commit: str) -> dict:
    """Le contrat d'abord, les contrôles ensuite, le rapport en dernier.

    Aucun contrôle ne tourne avant que le contrat soit satisfait, et aucun
    rapport n'est publié avant que tous aient tourné. Les deux frontières
    sont l'objet des propriétés 6 et 8.
    """
    runtime = check_runtime(**contract)
    results = []
    for name, check in checks:
        results.append({"check": name, "result": check()})
    return publish_report(report_path,
                          {"runtime": runtime, "checks": results},
                          run=run, commit=commit)
