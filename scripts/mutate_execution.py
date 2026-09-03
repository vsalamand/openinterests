#!/usr/bin/env python3
"""LA CAMPAGNE DE MUTATIONS DU NOYAU D'EXÉCUTION — rejouable, pas figée.

Elle répond à une question que les tests verts ne posent jamais : *si le
code redevenait faux, un test tomberait-il ?* On remet un défaut connu, on
relance la suite, et on exige qu'elle passe au rouge.

POURQUOI CE FICHIER EXISTE PLUTÔT QU'UN RÉSULTAT COLLÉ
-------------------------------------------------------
La livraison précédente publiait un artefact de mutation : treize lignes de
résultats, aucun harnais. Un chiffre qu'on ne peut pas refaire ne vaut que
pour le code sur lequel il a été mesuré, et il vieillit sans le dire. Ici
le harnais EST l'artefact ; le JSON n'en est que la dernière exécution.

CHAQUE MUTATION EST UN DÉFAUT QUI A DÉJÀ EXISTÉ
------------------------------------------------
Aucune n'est inventée pour faire du volume : elles rejouent les défauts
reproduits sur la livraison rejetée, plus ceux que les décisions du
2026-09-02 ferment explicitement.

CE QUE LA CAMPAGNE NE PROUVE PAS
---------------------------------
Qu'il n'existe aucun autre défaut. Elle prouve que ces défauts-là ne
peuvent plus revenir en silence, et rien de plus.

    python scripts/mutate_execution.py            # rejoue et réécrit le JSON
    python scripts/mutate_execution.py --check    # vérifie seulement les ancres
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MODULE = "src/openinterests/research/machine"
ARTEFACT = REPO / "docs/machine/MUTATION-EXECUTION.json"

#: Les fichiers copiés dans l'arbre temporaire. La campagne ne touche
#: JAMAIS l'arbre de travail : elle mute une copie.
CARRIED = [
    "src/openinterests/__init__.py",
    "src/openinterests/research/__init__.py",
    f"{MODULE}/__init__.py",
    f"{MODULE}/execution.py",
    f"{MODULE}/hl_transport.py",
    f"{MODULE}/safety.py",
    f"{MODULE}/prelive.py",
    "tests/__init__.py",
    "tests/crash_harness.py",
    "tests/test_execution_journal.py",
    "tests/test_execution_core.py",
    "tests/test_hl_transport.py",
    "tests/test_safety.py",
    "tests/test_prelive.py",
]

E = f"{MODULE}/execution.py"
T = f"{MODULE}/hl_transport.py"
S = f"{MODULE}/safety.py"
G = f"{MODULE}/prelive.py"

#: `old` doit apparaître EXACTEMENT UNE FOIS dans le fichier. Une ancre qui
#: ne s'applique plus est une campagne qui a vieilli sans le dire — c'est
#: ce que `--check` refuse, et un test de la suite l'appelle.
MUTATIONS = [
    {"property": "P1", "file": E,
     "what": "la reprise réécrit le journal EN PLACE",
     "old": """        tmp = self.path.with_name(f"{self.path.name}.rewrite-{stamp}")
        write_durably(tmp, prefix)            # 2
        os.replace(tmp, self.path)            # 3 — atomique""",
     "new": """        write_durably(self.path, prefix)"""},

    {"property": "P1", "file": E,
     "what": "la fin torse n'est plus mise de côté",
     "old": "        write_durably(kept, tail)             # 1",
     "new": "        pass                                  # 1"},

    {"property": "P1", "file": E,
     "what": "l'écriture n'est plus mise sur disque",
     "old": """        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())""",
     "new": """        fh.write(text)
        fh.flush()"""},

    {"property": "P1", "file": E,
     "what": "l'entrée de répertoire d'un fichier neuf n'est plus durable",
     "old": """    if not existed:
        sync_directory(path.parent)""",
     "new": """    if False:
        sync_directory(path.parent)"""},

    {"property": "P2", "file": E,
     "what": "une ligne illisible est sautée au lieu d'être refusée",
     "old": """            except ValueError as exc:
                raise ExecutionRefusal(
                    f"{self.path}:{n} illisible ({exc})""",
     "new": """            except ValueError as exc:
                continue
                raise ExecutionRefusal(
                    f"{self.path}:{n} illisible ({exc})"""},

    {"property": "P2", "file": E,
     "what": "un événement inconnu est ignoré à la relecture",
     "old": """        if event not in EVENTS:
            raise ExecutionRefusal(
                f"journal ligne {n} : événement inconnu""",
     "new": """        if event not in EVENTS:
            continue
            raise ExecutionRefusal(
                f"journal ligne {n} : événement inconnu"""},

    {"property": "P2", "file": E,
     "what": "un ordre sans intention journalisée est accepté",
     "old": """        order = orders.get(cloid)
        if order is None:""",
     "new": """        order = orders.get(cloid)
        if order is None:
            continue
        if False:"""},

    {"property": "P3", "file": E,
     "what": "une réponse illisible devient un REFUS",
     "old": "    return outcome if outcome in (ACCEPTED, REJECTED, UNKNOWN) else UNKNOWN",
     "new": "    return outcome if outcome in (ACCEPTED, REJECTED, UNKNOWN) else REJECTED"},

    {"property": "P3", "file": E,
     "what": "une annulation REFUSÉE devient une incertitude",
     "old": """        if outcome == REJECTED:
            return {"outcome": REJECTED, "cloid": cloid}
        self.journal.append({"event": "undetermined", "cloid": cloid,""",
     "new": """        self.journal.append({"event": "undetermined", "cloid": cloid,"""},

    {"property": "P4", "file": E,
     "what": "un coin indéterminé disparaît du livre",
     "old": """    for coin in murky_coins:
        book[coin] = UNDETERMINED""",
     "new": """    for coin in murky_coins:
        book.pop(coin, None)"""},

    {"property": "P4", "file": E,
     "what": "une ligne vivante sans identifiant est écartée",
     "old": "            murky.add(coin)",
     "new": "            continue"},

    {"property": "P4", "file": T,
     "what": "seul le statut de surface est lu",
     "old": """        if status.get("error"):
            return {"outcome": REJECTED,""",
     "new": """        if False:
            return {"outcome": REJECTED,"""},

    {"property": "P4", "file": T,
     "what": "une taille de position illisible redevient une absence",
     "old": """        net = _size(position.get("szi"))
        if not net:""",
     "new": """        try:
            net = _size(position.get("szi"))
        except _Unreadable:
            net = 0.0
        if not net:"""},

    {"property": "P4", "file": T,
     "what": "une ligne d'ordre non conforme est filtrée en silence",
     "old": """        if not isinstance(row, dict):
            raise _Unreadable(f"ligne d'ordre illisible : {type(row).__name__}")""",
     "new": """        if not isinstance(row, dict):
            continue"""},

    {"property": "P4", "file": T,
     "what": "un historique plafonné est rendu comme s'il prouvait l'absence",
     "old": """    if len(history) >= FILLS_CAP:
        return None""",
     "new": """    if False:
        return None"""},

    {"property": "P5", "file": E,
     "what": "le garde du coin indéterminé saute",
     "old": """        if coin in state["undetermined_coins"]:
            raise ExecutionRefusal(""",
     "new": """        if False:
            raise ExecutionRefusal("""},

    {"property": "P5", "file": E,
     "what": "la sortie se dimensionne sur NOTRE livre, pas sur l'exchange",
     "old": """        reading = self._read_exchange()
        net = None
        for row in reading["positions"]:""",
     "new": """        reading = {"positions": [{"coin": coin,
                                  "net": self.exposure().get(coin, 0.0)}]}
        net = None
        for row in reading["positions"]:"""},

    {"property": "P6", "file": E,
     "what": "le signe est repris une seconde fois sur reduce_only",
     "old": '            _move(order, order["coin"], got * order["side"])',
     "new": '            _move(order, order["coin"], got * order["side"]\n'
            '                  * (-1 if order["reduce_only"] else 1))'},

    {"property": "P6", "file": E,
     "what": "le stop repart dans le SENS de la position",
     "old": """        return self._send(cloid=cloid, coin=coin,
                          side=-1 if net > 0 else 1, qty=abs(net),
                          boundary=boundary, intent="protect",""",
     "new": """        return self._send(cloid=cloid, coin=coin,
                          side=1 if net > 0 else -1, qty=abs(net),
                          boundary=boundary, intent="protect","""},

    {"property": "P6", "file": T,
     "what": "reduce_only n'atteint plus le SDK",
     "old": '                    reduce_only=bool(order.get("reduce_only")))',
     "new": '                    reduce_only=False)'},

    {"property": "P7", "file": E,
     "what": "un ordre clos perd la quantité qu'il a exécutée",
     "old": """        elif event == "closed":
            order["closed"] = line.get("reason") or "closed\"""",
     "new": """        elif event == "closed":
            order["closed"] = line.get("reason") or "closed"
            net[order["coin"]] = (net.get(order["coin"], 0.0)
                                  - order["filled"] * order["side"])
            order["filled"] = 0.0"""},

    {"property": "P8", "file": E,
     "what": "le renvoi d'un identifiant déjà connu redevient permis",
     "old": """        if cloid in state["orders"]:
            raise ExecutionRefusal(""",
     "new": """        if False:
            raise ExecutionRefusal("""},

    {"property": "P8", "file": E,
     "what": "l'identifiant client est tiré au sort à chaque tentative",
     "old": '    raw = f"{candidate}|{coin}|{boundary}|{intent}".encode("utf-8")',
     "new": '    raw = f"{candidate}|{coin}|{boundary}|{intent}|{time.time()}"'
            '.encode("utf-8")'},

    # ------ livraison 2 : coupe-circuit, surveillance, porte pré-live ------

    {"property": "P1", "file": S,
     "what": "le sens de l'ordre n'est plus comparé à la position",
     "old": """    if side * net >= 0:
        return False""",
     "new": """    if False:
        return False"""},

    {"property": "P1", "file": S,
     "what": "la quantité n'est plus bornée par la position",
     "old": '    return float(order.get("qty") or 0.0) <= abs(net) + _EPS',
     "new": "    return True"},

    {"property": "P1", "file": S,
     "what": "le drapeau reduce_only suffit à autoriser",
     "old": """    if not order.get("reduce_only"):
        return False""",
     "new": """    if False:
        return False"""},

    {"property": "P1", "file": S,
     "what": "l'armement ne bloque plus rien",
     "old": """        verdict = self.switch.state(now=self._now())
        if verdict["state"] == DISARMED:
            return self.inner.place(order)""",
     "new": """        verdict = self.switch.state(now=self._now())
        if True:
            return self.inner.place(order)"""},

    {"property": "P1", "file": S,
     "what": "un stop protecteur redevient annulable n'importe quand",
     "old": """        if not self._is_protective(cloid):
            return self.inner.cancel(cloid, coin)""",
     "new": """        if True:
            return self.inner.cancel(cloid, coin)"""},

    {"property": "P1", "file": S,
     "what": "l'ancien stop est annulé même quand le remplaçant est refusé",
     "old": """    if new.get("outcome") != ACCEPTED:
        return {"replaced": False, "still_protected_by": old_cloid,""",
     "new": """    if False:
        return {"replaced": False, "still_protected_by": old_cloid,"""},

    {"property": "P2", "file": S,
     "what": "une lecture inexploitable n'empêche plus l'envoi",
     "old": """        answer = self.inner.snapshot()
        if not isinstance(answer, dict) or answer.get("outcome") != ACCEPTED:""",
     "new": """        answer = self.inner.snapshot()
        if False:"""},

    {"property": "P3", "file": S,
     "what": "un état absent signifie DÉSARMÉ",
     "old": """        if not records:
            return {"state": ARMED, "needs_recovery": False, "silence_s": None,""",
     "new": """        if not records:
            return {"state": DISARMED, "needs_recovery": False,
                    "silence_s": None,"""},

    {"property": "P3", "file": S,
     "what": "un état illisible signifie DÉSARMÉ",
     "old": """            return {"state": ARMED, "needs_recovery": True,""",
     "new": """            return {"state": DISARMED, "needs_recovery": True,"""},

    {"property": "P3", "file": S,
     "what": "le silence de la surveillance n'arme plus",
     "old": "        if silence is None or silence > self.max_silence_s:",
     "new": "        if False:"},

    {"property": "P3", "file": S,
     "what": "le désarmement ne se relit plus",
     "old": """        for record in reversed(self.records()):     # la RELECTURE, obligatoire
            if record["event"] in ("arm", "disarm"):
                if record["event"] == "disarm":
                    return self.state(now)
                break""",
     "new": """        return self.state(now)
        for record in []:
            break"""},

    {"property": "P3", "file": S,
     "what": "un désarmement anonyme redevient permis",
     "old": """        if not str(authorisation or "").strip():
            raise ExecutionRefusal(""",
     "new": """        if False:
            raise ExecutionRefusal("""},

    {"property": "P5", "file": G,
     "what": "une panne pendant le retrait redevient un refus valide",
     "old": """        return {"refused": False, "conclusive": False, "withdrew": False,
                "why": f"appel exécuté, sans réponse exploitable \"""",
     "new": """        return {"refused": True, "conclusive": True, "withdrew": False,
                "why": f"appel exécuté, sans réponse exploitable \""""},

    {"property": "P5", "file": G,
     "what": "une réponse inexploitable redevient un refus valide",
     "old": """    return {"refused": False, "conclusive": False, "withdrew": False,
            "why": f"réponse inexploitable ({verdict.get('why')})"}""",
     "new": """    return {"refused": True, "conclusive": True, "withdrew": False,
            "why": f"réponse inexploitable ({verdict.get('why')})"}"""},

    {"property": "P5", "file": G,
     "what": "un signataire absent redevient un refus de l'exchange",
     "old": """    if signer is None:
        raise TransportUnavailable(""",
     "new": """    if signer is None:
        return {"refused": True, "conclusive": True, "withdrew": False}
    if False:
        raise TransportUnavailable("""},

    {"property": "P6", "file": G,
     "what": "la publication du rapport n'est plus atomique",
     "old": """    tmp = path.with_name(path.name + ".partiel")
    write_durably(tmp, body + "\\n")
    import os
    os.replace(tmp, path)
    sync_directory(path.parent)""",
     "new": """    write_durably(path, body + "\\n")"""},

    {"property": "P6", "file": G,
     "what": "un rapport sans la marque COMPLETE est accepté",
     "old": '    if not isinstance(report, dict) or report.get("status") != COMPLETE:',
     "new": "    if False:"},

    {"property": "P6", "file": G,
     "what": "un rapport d'un autre run ou d'un autre commit est accepté",
     "old": '    if report.get("run") != run or report.get("commit") != commit:',
     "new": "    if False:"},

    {"property": "P7", "file": G,
     "what": "la porte accepte de travailler dans l'arbre des crons",
     "old": "    if gate == crons or crons in gate.parents:",
     "new": "    if False:"},

    {"property": "P7", "file": G,
     "what": "un déplacement de l'arbre des crons n'est plus constaté",
     "old": "    if before != after:",
     "new": "    if False:"},

    {"property": "P8", "file": G,
     "what": "une version divergente ne bloque plus le démarrage",
     "old": "        if got != want:",
     "new": "        if False:"},

    {"property": "P8", "file": G,
     "what": "le plancher de version de Python ne bloque plus",
     "old": "    if tuple(python_version[:2]) < MIN_PYTHON:",
     "new": "    if False:"},

    {"property": "P8", "file": G,
     "what": "un environnement non identifié ne bloque plus",
     "old": '    if not str(environment or "").strip():',
     "new": "    if False:"},

    {"property": "P8", "file": G,
     "what": "un verrou qui n'épingle pas les deux paquets est accepté",
     "old": """    if missing:
        raise TransportUnavailable(""",
     "new": """    if False:
        raise TransportUnavailable("""},

    {"property": "P9", "file": G,
     "what": "une lecture ratée redevient un compte propre",
     "old": '        return {"clean": False, "why": "lecture de l\'exchange inexploitable — "',
     "new": '        return {"clean": True, "why": "lecture de l\'exchange inexploitable — "'},

    {"property": "P9", "file": G,
     "what": "ce qui reste chez l'exchange est ignoré",
     "old": "    if orders or positions:",
     "new": "    if False:"},

    {"property": "P10", "file": G,
     "what": "les cinq liens de la preuve ne sont plus comparés",
     "old": '        if str(got or "").lower() != str(want or "").lower():',
     "new": "        if False:"},

    {"property": "P10", "file": G,
     "what": "une preuve qui n'a pas conclu démarre quand même l'horloge",
     "old": '        if proof.get(field) is not True:',
     "new": "        if False:"},
]



def check_anchors(repo: Path = REPO) -> list:
    """Les ancres qui ne s'appliquent plus. Vide = la campagne est encore
    branchée sur ce code."""
    problems = []
    cache: dict = {}
    for n, mutation in enumerate(MUTATIONS, 1):
        path = mutation["file"]
        if path not in cache:
            cache[path] = (repo / path).read_text(encoding="utf-8")
        found = cache[path].count(mutation["old"])
        if found != 1:
            problems.append(
                f"mutation {n} ({mutation['property']} — "
                f"{mutation['what']}) : ancre trouvée {found} fois dans "
                f"{path}, il en faut exactement une")
    return problems


def _tree(work: Path) -> Path:
    root = work / "arbre"
    for relative in CARRIED:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / relative, target)
    return root


#: Les deux tests qui jugent la CAMPAGNE elle-même sont écartés des runs de
#: campagne. Dans l'arbre muté, l'un vérifierait des ancres qui viennent
#: d'être remplacées et l'autre une empreinte qui vient de changer : tous
#: deux tomberaient à chaque mutation, et la feraient paraître détectée
#: sans que la propriété mesurée soit en cause. Leur place est la suite
#: ordinaire, où ils jugent le code du dépôt.
_NOT_IN_CAMPAIGN = (
    "tests/test_execution_core.py::"
    "test_the_mutation_campaign_still_applies_to_this_code",
    "tests/test_execution_core.py::"
    "test_the_mutation_artefact_was_measured_on_this_exact_code",
)


def _node_id(line: str) -> str:
    """Le node-id d'une ligne `-rf`, ENTIER.

    Couper au premier espace tronque les identifiants paramétrés qui en
    contiennent : `…undetermined[une ligne]` devenait `…undetermined[une`,
    et le dossier de preuve nommait alors un test qui n'existe pas. Le
    séparateur de pytest est ` - `, jamais l'espace.
    """
    return re.sub(r"^(?:FAILED|ERROR) ", "", line).split(" - ", 1)[0].strip()


def _suite(root: Path) -> dict:
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--tb=no", "-rf",
         "-p", "no:cacheprovider",
         *[arg for name in _NOT_IN_CAMPAIGN for arg in ("--deselect", name)]],
        cwd=root, capture_output=True, text=True)
    fallen = sorted({_node_id(line) for line in done.stdout.splitlines()
                     if line.startswith(("FAILED ", "ERROR "))})
    tail = [ln for ln in done.stdout.splitlines()
            if " passed" in ln or " failed" in ln or " error" in ln]
    return {"fallen": fallen, "summary": (tail[-1].strip() if tail
                                          else done.stdout[-200:].strip())}


def run() -> dict:
    problems = check_anchors()
    if problems:
        raise SystemExit("ANCRES PÉRIMÉES :\n  " + "\n  ".join(problems))

    with tempfile.TemporaryDirectory() as tmp:
        root = _tree(Path(tmp))
        clean = _suite(root)
        if clean["fallen"]:
            raise SystemExit(
                "la suite n'est pas verte AVANT mutation — une campagne sur "
                f"un rouge ne mesure rien : {clean['fallen']}")

        results = []
        for mutation in MUTATIONS:
            path = root / mutation["file"]
            original = path.read_text(encoding="utf-8")
            path.write_text(original.replace(mutation["old"],
                                             mutation["new"], 1),
                            encoding="utf-8")
            out = _suite(root)
            path.write_text(original, encoding="utf-8")
            results.append({
                "property": mutation["property"],
                "mutation": mutation["what"],
                "file": Path(mutation["file"]).name,
                "detected": bool(out["fallen"]),
                # LA LISTE ENTIÈRE. La tronquer faisait annoncer « 13
                # failed » à côté de six tests nommés : un dossier de preuve
                # qui ne nomme pas ce qui a détecté la mutation.
                "tests_that_fell": out["fallen"],
                "result": out["summary"]})
            flag = "vue" if out["fallen"] else "SURVÉCUE"
            print(f"  {mutation['property']}  {flag:9} {mutation['what']}")

    survivors = [r for r in results if not r["detected"]]
    return {"generated": datetime.datetime.now(datetime.timezone.utc)
            .strftime("%Y-%m-%dT%H:%M:%SZ"),
            # Le contenu EXACT de ce qui a été muté. Un numéro de commit ne
            # dirait rien : l'artefact est produit avant que la livraison
            # soit committée. Ces empreintes se revérifient à tout moment.
            #
            # SHA-256 COMPLET, PAS UN PRÉFIXE. Le stocker tronqué obligeait
            # à écrire « sha256 » en parlant de 64 bits — une affirmation
            # fausse d'un mot, dans le fichier même qui sert de preuve.
            "measured_on": {
                Path(f).name: hashlib.sha256(
                    (REPO / f).read_bytes()).hexdigest()
                for f in (E, T, S, G)},
            "base_commit": subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=REPO,
                capture_output=True, text=True).stdout.strip(),
            "suites": [c for c in CARRIED if c.startswith("tests/test_")],
            "clean_run": clean["summary"],
            "mutations": len(results),
            "survivors": len(survivors),
            "results": results}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="vérifie seulement que les ancres s'appliquent")
    args = parser.parse_args()

    if args.check:
        problems = check_anchors()
        for line in problems:
            print(line)
        return 1 if problems else 0

    report = run()
    ARTEFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTEFACT.write_text(json.dumps(report, ensure_ascii=False, indent=1)
                        + "\n", encoding="utf-8")
    print(f"\n{report['mutations']} mutations, "
          f"{report['survivors']} survécue(s) — {ARTEFACT}")
    return 1 if report["survivors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
