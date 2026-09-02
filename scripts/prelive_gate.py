#!/usr/bin/env python3
"""LA PORTE PRÉ-LIVE — les sept contrôles avant que l'horloge testnet parte.

    PYTHONPATH=src python3 scripts/prelive_gate.py --run

Mandat Vincent, 2026-09-02. La clé de l'agent EXISTE DÉJÀ (secret GitHub
`HL_AGENT_KEY`) : rien ici n'en crée, n'en remplace, n'en affiche, n'en
journalise et n'en exporte une. Seule l'ADRESSE PUBLIQUE dérivée sort, et
c'est tout ce qu'il faut pour vérifier qu'on parle bien de l'agent attendu.

LES SEPT CONTRÔLES, DANS L'ORDRE, CHACUN BLOQUANT
--------------------------------------------------
  1. l'exécuteur pointe EXPLICITEMENT vers le testnet Hyperliquid ;
  2. l'adresse publique de l'agent correspond à un agent AUTORISÉ du
     compte testnet attendu — et c'est l'exchange qui répond, pas nous ;
  3. le retrait est REFUSÉ (précondition V5.2 §12.1) ;
  4. le journal est sur un stockage durable, hors de l'arbre que le VPS
     remet à zéro à chaque exécution ;
  5. un redémarrage relit l'état et le réconcilie AVANT toute action ;
  6. un premier cycle testnet complet, journalisé et réconcilié ;
  7. l'heure de départ des sept jours et le commit exact — écrits
     SEULEMENT si les six précédents sont verts.

FAIL-CLOSED, ET LE SENS DE CHAQUE ÉCHEC
----------------------------------------
Aucun contrôle n'est « à peu près » passé. Un contrôle qui ne peut pas
s'exécuter compte comme ÉCHOUÉ, jamais comme sauté : une porte qui laisse
passer ce qu'elle n'a pas pu juger n'est pas une porte. Et le contrôle 3
réussit quand l'ACTION échoue — un retrait qui passerait signifierait
qu'une clé tournant sur un VPS peut vider le compte.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.research.machine import executor as EX      # noqa: E402
from openinterests.research.machine import hl_transport as HL   # noqa: E402

CANDIDATE = "M1-C1-V2"
NETWORK = "testnet"

#: Le journal vit HORS de l'arbre git. Le VPS fait `git reset --hard` à
#: chaque exécution : un journal dans l'arbre serait effacé par le
#: déploiement suivant, c'est-à-dire exactement au moment où on aurait
#: besoin de savoir ce qui était ouvert. Surchargeable pour les tests.
DURABLE_DIR = Path(os.environ.get("OI_EXECUTOR_DIR",
                                  str(Path.home() / ".openinterests"
                                      / "executor")))
JOURNAL = DURABLE_DIR / f"executor_{CANDIDATE}_{NETWORK}.jsonl"
REPORT = REPO / "docs" / "programs" / "M1" / "PRELIVE-GATE.json"


def _ok(name, passed, **detail):
    return {"check": name, "passed": bool(passed), **detail}


def check_1_network(tx) -> dict:
    """Le réseau est DÉCLARÉ, et c'est le testnet."""
    mainnet_reachable = False
    try:
        HL.HyperliquidTransport("mainnet")
    except HL.TransportRefusal:
        # Le refus est le comportement attendu : mainnet exige un opt-in
        # explicite, donc personne ne s'y retrouve par distraction.
        mainnet_reachable = False
    else:
        mainnet_reachable = True
    return _ok("1. réseau testnet explicite",
               tx.network == NETWORK
               and tx.base == HL.ENDPOINTS[NETWORK]
               and not mainnet_reachable,
               network=tx.network, endpoint=tx.base,
               mainnet_needs_explicit_optin=not mainnet_reachable)


def check_2_agent(tx) -> dict:
    """L'agent qui signera est-il celui que le compte a autorisé ?"""
    try:
        v = tx.verify_agent()
    except HL.TransportRefusal as e:
        return _ok("2. agent autorisé du compte attendu", False,
                   error=str(e)[:300])
    return _ok("2. agent autorisé du compte attendu", v["authorized"],
               agent_address=v["agent_address"],
               account_address=v["account_address"],
               authorized_agents_count=v["authorized_agents_count"])


def check_3_withdrawal(tx) -> dict:
    """Le retrait doit être REFUSÉ. Ce contrôle réussit quand l'action
    échoue — et s'il passait, la clé qui tourne sur un VPS pourrait vider
    le compte."""
    try:
        r = tx.withdrawal_is_refused()
    except HL.TransportRefusal as e:
        return _ok("3. retrait refusé", False, error=str(e)[:300])
    return _ok("3. retrait refusé", r["withdrawal_refused"],
               how=r["how"], detail=r["detail"])


def check_4_durable_journal() -> dict:
    """Le journal survit-il à un `git reset --hard` du dépôt ?"""
    # UN CONTRÔLE NE LÈVE PAS, IL RAPPORTE. Une exception ici tuerait le
    # run avant que les autres contrôles tournent et avant que le rapport
    # s'écrive — on perdrait le diagnostic au moment précis où il sert.
    # Échouer bruyamment et continuer est ce qu'on veut ; s'interrompre en
    # silence ne l'est pas.
    # UNE PERMISSION N'EST PAS UNE ÉCRITURE. Interroger `os.access` laissait
    # passer un montage qui répond « inscriptible » sans rien persister —
    # quota atteint, montage réseau particulier, système de fichiers en
    # lecture-écriture apparente. C'est exactement le défaut « invocation
    # sans effet » que cette porte prétend exclure. On écrit un marqueur,
    # on le RELIT, et on le retire.
    problem, writable = None, False
    try:
        DURABLE_DIR.mkdir(parents=True, exist_ok=True)
        probe = DURABLE_DIR / f".prelive-probe-{os.getpid()}"
        token = f"prelive {time.time_ns()}"
        probe.write_text(token, encoding="utf-8")
        writable = probe.read_text(encoding="utf-8") == token
        probe.unlink()
    except OSError as e:
        problem, writable = f"{type(e).__name__}: {e}", False
    inside_repo = str(JOURNAL.resolve()).startswith(str(REPO.resolve()))
    return _ok("4. journal sur stockage durable",
               (not inside_repo) and writable,
               path=str(JOURNAL), inside_git_tree=inside_repo,
               write_read_verified=writable, error=problem,
               why=("le VPS fait `git reset --hard` à chaque exécution : un "
                    "journal dans l'arbre disparaîtrait au déploiement "
                    "suivant, soit exactement quand on a besoin de savoir "
                    "ce qui était ouvert"))


def check_5_restart(tx) -> dict:
    """Un redémarrage relit l'état, puis réconcilie AVANT d'agir.

    F4.1 — LE CONTRÔLE ÉCHOUE À VIDE. Sa condition de succès ne regardait
    jamais `refused_before_reconcile` : sur un journal sans coin bloqué —
    premier run — la propriété que le docstring prétend prouver n'était
    jamais testée, et rien dans le résultat ne distinguait ce cas d'un
    vrai passage. Un contrôle qui ne peut pas échouer n'est pas un
    contrôle qui n'a pas échoué.

    F3.4 — ET IL NE LÈVE JAMAIS. Une exception ici tuerait le run avant
    que les contrôles suivants tournent et avant que le rapport s'écrive.
    """
    try:
        fresh = EX.Executor(EX.Journal(JOURNAL), tx, candidate=CANDIDATE)
        before = fresh.state()
        blocked = EX.blocked_coins(before)
        unknown = EX.unknown_orders(before)
        if not blocked:
            return _ok("5. redémarrage : état relu puis réconcilié", False,
                       orders_replayed=len(before), blocked_coins=[],
                       why=("aucun coin bloqué dans le journal : la "
                            "propriété « refuse d'agir avant "
                            "réconciliation » ne peut pas être prouvée ce "
                            "run-ci. Un contrôle qui ne peut pas échouer "
                            "n'est pas un contrôle qui n'a pas échoué"))
        try:
            fresh.submit(coin=blocked[0], side=1, sz=0.0,
                         boundary=int(time.time()))
            refused = False
        except EX.ExecutorRefusal:
            refused = True
        rep = fresh.reconcile()
        return _ok("5. redémarrage : état relu puis réconcilié",
                   refused and not rep["unknown_remaining"],
                   orders_replayed=len(before), blocked_coins=blocked,
                   unknown_before=unknown,
                   unknown_after=rep["unknown_remaining"],
                   refused_new_action_before_reconcile=refused,
                   drift=rep["drift"])
    except Exception as e:                      # noqa: BLE001 — voir F3.4
        return _ok("5. redémarrage : état relu puis réconcilié", False,
                   error=f"{type(e).__name__}: {str(e)[:300]}")


def check_6_cycle(tx) -> dict:
    """Un premier cycle testnet complet, journalisé et réconcilié.

    F4.2 — IL MESURE LE DELTA ET EXIGE DE FINIR À PLAT. La version
    précédente envoyait un ordre réel de 0,001 et concluait sans jamais
    vérifier ce qu'il laissait derrière : sur un compte testnet ayant de
    la marge, une position restait ouverte, sans que rien ne la referme.
    Une sonde qui laisse une position ouverte n'est pas une sonde.
    """
    try:
        ex = EX.Executor(EX.Journal(JOURNAL), tx, candidate=CANDIDATE)
        boundary = int(time.time()) // 14400 * 14400
        coin = "BTC"
        before = EX.net_position(ex.state()).get(coin, 0)
        try:
            outcome = ex.submit(coin=coin, side=1, sz=0.001,
                                boundary=boundary, intent="prelive_probe")
        except EX.ExecutorRefusal as e:
            outcome = {"state": "refusé", "why": str(e)[:200]}
        rep = ex.reconcile()
        # Ce que la sonde a ouvert, la sonde le referme.
        after = EX.net_position(ex.state()).get(coin, 0)
        if isinstance(after, (int, float)) and abs(after) > 1e-12:
            try:
                ex.flatten(coin, boundary)
                rep = ex.reconcile()
            except EX.ExecutorRefusal as e:
                return _ok("6. cycle testnet complet et réconcilié", False,
                           error=f"mise à plat impossible : {str(e)[:200]}",
                           net_before=before, net_after=after)
        final = EX.net_position(ex.state()).get(coin, 0)
        kinds = sorted({ln.get("event") for ln in ex.j.read()})
        flat = isinstance(final, (int, float)) and abs(final) <= 1e-12
        complete = ("intent" in kinds
                    and bool({"ack", "reject", "unknown"} & set(kinds))
                    and "reconcile" in kinds
                    and not rep["unknown_remaining"] and flat)
        return _ok("6. cycle testnet complet et réconcilié", complete,
                   journal_events=kinds, journal_lines=len(ex.j.read()),
                   submit_outcome=outcome.get("state"),
                   net_before=before, net_after=final, ends_flat=flat,
                   unknown_remaining=rep["unknown_remaining"],
                   drift=rep["drift"])
    except Exception as e:                      # noqa: BLE001
        return _ok("6. cycle testnet complet et réconcilié", False,
                   error=f"{type(e).__name__}: {str(e)[:300]}")


def check_8_cloid_contract() -> dict:
    """`openOrders` rend-il le `cloid` d'un ordre placé avec `cloid` ?

    NON PROUVÉ, et la porte le dit. Toute la réconciliation retrouve les
    ordres par cet identifiant : si l'API ne le renvoie pas, un ordre
    vivant serait lu comme disparu, donc résolu en « jamais abouti », donc
    déclaré plat alors qu'il ne l'est pas.

    Le prouver exige de placer un ordre testnet et de relire la liste —
    donc la clé, donc l'exécution en CI. Tant que la fixture n'existe pas,
    ce contrôle ÉCHOUE : la porte ne démarre pas sept jours sur une
    supposition. Jamais sur mainnet.
    """
    fixture = REPO / "tests" / "fixtures" / "hl-testnet-openorders.json"
    if not fixture.exists():
        return _ok("8. contrat openOrders/cloid", False,
                   fixture=str(fixture),
                   why=("fixture testnet absente — le contrat n'est pas "
                        "prouvé. Lancer `scripts/probe_cloid_contract.py` "
                        "en CI (testnet, jamais mainnet) pour l'enregistrer"))
    rows = json.loads(fixture.read_text(encoding="utf-8"))
    with_cloid = [r for r in rows if r.get("cloid")]
    return _ok("8. contrat openOrders/cloid", bool(with_cloid),
               rows=len(rows), rows_with_cloid=len(with_cloid),
               source=str(fixture))


def decide(checks: list, started: int, commit: str) -> list:
    """Les six contrôles décident du septième — et rien d'autre.

    Extrait en fonction parce que le gate QA a relevé que le test
    recalculait `all_ok` lui-même : aucune orchestration réelle n'était
    exercée, donc un oubli dans l'agrégation serait resté vert. Ce qui
    décide du départ de l'horloge doit être appelable, et appelé.
    """
    all_ok = all(c["passed"] for c in checks)
    return checks + [_ok(
        "7. départ des 7 jours de testnet", all_ok,
        testnet_start_ts=started if all_ok else None,
        testnet_start_iso=(time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                         time.gmtime(started))
                           if all_ok else None),
        commit=commit or None,
        why=None if all_ok else
        "au moins un contrôle a échoué — l'horloge ne part pas, et la "
        "faire partir quand même reviendrait à compter sept jours de "
        "quelque chose qu'on n'a pas vérifié")]


def _write_report(checks: list, started: int, commit: str) -> bool:
    all_ok = all(c["passed"] for c in checks)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(
        {"spec": "ROADMAP-V5.2 §12.1 · MACHINE-V2 §S3.6",
         "candidate": CANDIDATE, "network": NETWORK,
         "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
         "commit": commit or None, "checks": checks, "all_passed": all_ok,
         "journal": str(JOURNAL),
         "note": ("aucune clé n'est créée, remplacée, affichée, journalisée "
                  "ni exportée ; seule l'adresse publique dérivée de "
                  "l'agent apparaît")},
        indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    return all_ok


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", action="store_true", required=True)
    ap.add_argument("--commit", default=os.environ.get("GITHUB_SHA", ""))
    a = ap.parse_args(argv)
    commit = a.commit

    started = int(time.time())
    try:
        tx = HL.HyperliquidTransport(NETWORK)
    except HL.TransportRefusal as e:
        # LE RAPPORT DOIT TOUJOURS DÉCRIRE CE RUN-CI. Sans cette écriture,
        # l'étape « rapatrier le rapport » (`if: always()`) publiait le
        # fichier du run PRÉCÉDENT — potentiellement `all_passed: true` —
        # comme s'il était le résultat du run en cours. Un lecteur qui se
        # fie au rapport plutôt qu'au statut CI verrait une porte franchie
        # qui ne l'a jamais été.
        _write_report([_ok("0. montage du transport", False,
                           error=str(e)[:300])], started, commit)
        print(f"REFUS au montage du transport : {e}")
        return 1

    checks = [check_1_network(tx), check_2_agent(tx), check_3_withdrawal(tx),
              check_4_durable_journal(), check_8_cloid_contract()]
    # 5 et 6 n'ont de sens que si le journal a un endroit où vivre.
    if checks[-1]["passed"]:
        checks.append(check_5_restart(tx))
        checks.append(check_6_cycle(tx))
    else:
        checks.append(_ok("5. redémarrage : état relu puis réconcilié",
                          False, skipped="stockage durable indisponible — "
                          "un contrôle qui ne peut pas s'exécuter compte "
                          "comme ÉCHOUÉ, jamais comme sauté"))
        checks.append(_ok("6. cycle testnet complet et réconcilié", False,
                          skipped="idem"))

    # 7. L'HORLOGE NE PART QUE SI LES SIX AUTRES SONT VERTS.
    checks = decide(checks, started, commit)
    all_ok = _write_report(checks, started, commit)
    for c in checks:
        print(f"  {'OK  ' if c['passed'] else 'ÉCHEC'} | {c['check']}")
        for k, v in sorted(c.items()):
            if k not in ("check", "passed") and v not in (None, "", [], {}):
                print(f"         {k}: {str(v)[:160]}")
    print(f"\n{'PORTE FRANCHIE' if all_ok else 'PORTE FERMÉE'} — rapport "
          f"{REPORT.relative_to(REPO)}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
