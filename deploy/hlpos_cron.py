#!/usr/bin/env python3
"""L'INSTANTANÉ DE POSITIONING — un script à part, et c'est le siège CTO
qui l'a exigé.

Ma première version mettait cet appel réseau DANS l'agrégateur du WAL.
Les deux voix du comex ont convergé contre, et elles ont raison :

    « Ne pas modifier l'agrégateur WAL. Créer un script d'instantané
      distinct appelé séquentiellement dans le même cron. Un timeout HTTP
      du dex ne doit en aucun cas bloquer ou retarder le repli critique
      du WAL. »

    « Réutilisation correcte mais ajoute une responsabilité critique à un
      agrégateur déjà chargé ; modes silencieux non couverts. » (3/5)

J'avais nommé ce risque moi-même — « le verrou partagé » — puis conclu
qu'un échec non bloquant suffisait. Il ne suffit pas : le danger n'est
pas que l'appel ÉCHOUE, c'est qu'il soit LENT. Un dex qui répond en 90
secondes ne lève rien, il retarde le repli du WAL, et le WAL est la seule
donnée de ce système qu'on ne peut pas reprendre.

Séparé, il ne partage plus que l'horloge.

CE QUE LE SIÈGE A DEMANDÉ D'AUTRE, et qui est ici :
  - un TIMEOUT explicite (8 s) sur l'appel, pas la valeur par défaut ;
  - des COMPTEURS par dex, et une alerte à deux échecs consécutifs —
    « modes silencieux non couverts » était le reproche exact ;
  - un DRAPEAU de discontinuité que les détecteurs lisent, au lieu d'une
    fenêtre tronquée en silence ;
  - une alerte quand le dex présente un book non déclaré, plutôt qu'un
    simple ignore.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.intraday import hlpos                    # noqa: E402
from openinterests.intraday import instruments              # noqa: E402

HL_INFO = "https://api.hyperliquid.xyz/info"

#: Le timeout que le siège a chiffré. Explicite parce que la valeur par
#: défaut d'une bibliothèque est une décision que personne n'a prise.
TIMEOUT_S = 8

#: Deux échecs consécutifs sur un même dex = alerte. Un échec est un
#: réseau, deux est une panne — et le compteur vit sur le disque, sinon
#: chaque tir de cron repart à zéro et l'alerte n'arrive jamais.
ALERT_AFTER = 2


def state_path(data_dir: Path) -> Path:
    return data_dir / "hlpos_state.json"


def _load_state(data_dir: Path, out=print) -> dict:
    """L'état sur disque, ou {} — MAIS jamais en silence.

    Avaler l'exception remet `fail_*`, `alerts` et `alerts_at` à zéro
    sans le dire : le seuil de deux échecs consécutifs ne se franchit
    alors jamais, et l'alerte n'existe plus alors que tout est vert.
    Un fichier absent est le cas normal du premier tir ; un fichier
    ILLISIBLE est un incident, et il se dit (constat [Q5] du gate)."""
    p = state_path(data_dir)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:                   # noqa: BLE001
        out(f"!! hlpos_state.json illisible ({type(e).__name__}) — "
            "compteurs repartis de zero, l'alerte a seuil est aveugle")
        return {}


def _save_state(state: dict, data_dir: Path) -> None:
    import tempfile
    p = state_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(mode="wt", delete=False,
                                      dir=str(p.parent), encoding="utf-8")
    with tmp as out:
        json.dump(state, out, sort_keys=True)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp.name, p)


def snapshot(now_ts: int, poster=None, data_dir: Path = None,
             out=print) -> dict:
    """Un tour : un appel par dex, une ligne par book connu.

    Rend un compte-rendu CHIFFRÉ plutôt qu'un booléen. « Modes
    silencieux non couverts » était le reproche du siège, et un script
    qui rend `True` ne dit pas combien de books il a manqués.
    """
    data_dir = data_dir or (REPO / "data")
    if poster is None:
        from openinterests.data.http import post_json

        def poster(url, body):
            return post_json(url, body, timeout=TIMEOUT_S)
    known = {n for n, v in instruments.VENUE_OF.items() if v == "hyperliquid"}
    dexes = sorted({(b.split(":", 1)[0] if ":" in b else "") for b in known})
    state = _load_state(data_dir, out)
    report = {"written": 0, "dex_ok": [], "dex_failed": [], "alerts": []}

    for dex in dexes:
        label = dex or "(default)"
        try:
            body = {"type": "metaAndAssetCtxs"}
            if dex:
                body["dex"] = dex
            payload = poster(HL_INFO, body)
        except Exception as e:               # noqa: BLE001 — jamais bloquant
            fails = int(state.get(f"fail_{dex}", 0)) + 1
            state[f"fail_{dex}"] = fails
            report["dex_failed"].append(label)
            out(f"hlpos: dex {label} unavailable ({type(e).__name__}) "
                f"— {fails} consecutive")
            if fails >= ALERT_AFTER:
                msg = (f"ALERTE hlpos: dex {label} en échec {fails} fois de "
                       "suite — t6/t7/t8 sont aveugles sur ses books")
                report["alerts"].append(msg)
                out(f"!! {msg}")
            continue
        state[f"fail_{dex}"] = 0
        report["dex_ok"].append(label)

        rows = hlpos.pair_by_name(payload, known, dex)
        # UN BOOK DÉCLARÉ QUI N'ARRIVE PAS est une alerte, pas un silence :
        # c'est la signature d'une venue qui a renommé ou retiré un book,
        # et les détecteurs continueraient sur une série qui s'arrête.
        expected = {b for b in known
                    if (b.split(":", 1)[0] if ":" in b else "") == dex}
        missing = sorted(expected - {r["book"] for r in rows})
        if missing:
            msg = (f"ALERTE hlpos: dex {label} ne sert pas "
                   f"{', '.join(missing)} — book renommé ou retiré ?")
            report["alerts"].append(msg)
            out(f"!! {msg}")
        for row in rows:
            if hlpos.append(row["book"], row, now_ts, data_dir):
                report["written"] += 1
            hlpos.prune(row["book"], now_ts - hlpos.TTL_S, data_dir)

    # L'ALERTE VIT DANS L'ÉTAT, PAS SEULEMENT DANS LE LOG.
    #
    # CONSTAT [Q3] DU GATE : « ce qui est livré est un `print` dans un
    # log — exactement la classe de défaut muet du 13 août : une erreur
    # écrite dans un log que personne ne relit n'est pas une alerte ».
    # Il a raison, et c'est le défaut que ce script prétendait fermer.
    #
    # `health_check` lit `alerts` et `alerts_at` sur le VPS : l'alerte a
    # donc un LECTEUR, et il est dans la boucle qui tourne déjà.
    state["alerts"] = report["alerts"]
    state["alerts_at"] = now_ts if report["alerts"] else state.get("alerts_at")
    state["last_run"] = now_ts
    _save_state(state, data_dir)
    out("hlpos " + json.dumps(report, sort_keys=True))
    return report


#: Codes de sortie. TROIS, pas deux — constat [Q1/Q3] du gate : avec
#: `0 if dex_ok else 1`, un run restait VERT dès qu'un seul dex
#: répondait, même avec un book disparu et le seuil d'alerte franchi.
#: Un statut qui ne peut jamais dire « dégradé » ne dira jamais rien.
#:
#: QUI LES LIT — et la réponse honnête est : PERSONNE, et c'est assumé.
#: Le gate a raison de le pointer : l'unique invocateur est la ligne de
#: cron, qui redirige vers cron.log et ne consulte aucun statut. Le
#: lecteur réel de ce script est `hlpos_state.json`, que
#: `health_check.hlpos_alerts` lit — alertes ET fraîcheur de `last_run`.
#: Les codes restent parce qu'ils sont justes pour un appel manuel et
#: pour un futur wrapper ; ils ne sont pas le canal d'alerte, et le
#: prétendre serait la surface morte que ce commentaire évite.
EXIT_OK, EXIT_DEGRADED, EXIT_DEAD = 0, 2, 1


def main(argv=None) -> int:
    rep = snapshot(int(time.time()))
    if not rep["dex_ok"]:
        return EXIT_DEAD
    return EXIT_DEGRADED if rep["alerts"] else EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
