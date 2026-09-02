#!/usr/bin/env python3
"""Collecteur de la VALIDATION TECHNIQUE — version ré-instanciée de la
Stratégie Positionnement (candidat `M1-C1-V2`, gelé le 2026-09-02).

    PYTHONPATH=src python3 scripts/shadow_m1c1_v2.py            # un cycle
    PYTHONPATH=src python3 scripts/shadow_m1c1_v2.py --status   # où on en est
    PYTHONPATH=src python3 scripts/shadow_m1c1_v2.py --infra-fix "…"

Tourne 5 minutes après chaque frontière de 4 h. Chaque cycle :

  1. récupère les features des 20 symboles déclarés — klines Binance 1 h
     (prix, volume, taker → CVD), open interest (fenêtre glissante, donc
     ARCHIVÉE en append-only), funding horaire Hyperliquid ;
  2. reconstruit les barres 4 h dans la forme exacte de la recherche et
     évalue les règles GELÉES (`m1candidate` — l'unique implémentation) ;
  3. contrôle la PARITÉ : les barres déjà vues disent-elles encore la même
     chose, et les mêmes règles rejouées depuis l'ARCHIVE émettent-elles le
     même signal que le runner ;
  4. rejoue le livre de positions depuis le journal — un état indéterminé
     reste `UNKNOWN` et BLOQUE toute nouvelle entrée sur ce coin ;
  5. journalise, en séparant strictement ce qui est lisible de ce qui est
     scellé.

CE QUI N'EST PAS ICI, ET NE DOIT PAS Y ÊTRE
--------------------------------------------
Aucun ordre, aucune clé d'exchange, aucun calcul de performance. Les prix
partent CHIFFRÉS dans un second journal que rien de ce dépôt ne relit
(§S3.3) ; le journal lisible refuse mécaniquement tout champ dont un P&L
pourrait se déduire. Le collecteur ne tourne pas sans clé de scellement :
se rabattre sur du clair serait un scellement que tout le monde croit
acquis et qui n'existe pas.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.research.exp1 import data as D                # noqa: E402
from openinterests.research.exp1.m1candidate import (            # noqa: E402
    HOLD_BARS, signal)
from openinterests.research.exp1.m1data import SYMBOLS           # noqa: E402
from openinterests.research.exp1.universe import (               # noqa: E402
    WEEK, membership_table)
from openinterests.research.machine import shadow as SH          # noqa: E402

DATA = REPO / "data"
JOURNAL = DATA / "shadow_m1c1_v2.jsonl"          # lisible — zéro prix
SEALED = DATA / "shadow_m1c1_v2_sealed.jsonl"    # chiffré — jamais relu
BARS = DATA / "shadow_m1c1_v2_bars.jsonl"        # archive des barres closes
H4, DAY = 4 * 3600, 86400
#: Profondeur d'archive au-dela de laquelle on n'ecrit plus que la queue.
#: 200 > 180 (fenetre de la branche B) + la marge des 60 barres que le
#: rejeu exige avant d'evaluer quoi que ce soit.
BOOTSTRAP_BARS = 200
CANDIDATE = "M1-C1-V2"
#: T0 du candidat gelé. La fenêtre de confirmation est strictement
#: postérieure ; la validation technique ne confirme rien, mais son horloge
#: part d'ici et pas du shadow de la stratégie historique (lecture
#: conservatrice inscrite au gel).
T0 = 1788332327   # 2026-09-02T06:58:47Z (vérifié : calendar.timegm)


def code_state() -> dict:
    """Le commit exact du code qui tourne, et si l'arbre est PROPRE.

    Sans ces deux champs, un cycle n'est pas verifiable : personne ne peut
    dire, plus tard, quel code a produit ce verdict. Et un arbre SALE veut
    dire que le code execute n'existe dans aucun commit — le rapport
    pointerait alors vers une version qui n'est pas celle qui a tourne.

    C'est exactement ce qui s'est passe le 2026-09-02 a 08:57:39Z : un
    cycle conforme, produit par du code non committe, dont le rapport ne
    pouvait rien epingler. La lecture fail-closed (Vincent, meme jour) a
    invalide ce depart, et ce champ existe pour que la question ne se
    repose plus.
    """
    import subprocess
    def _run(*args):
        return subprocess.run(args, cwd=REPO, capture_output=True,
                              text=True).stdout.strip()
    dirty = _run("git", "status", "--porcelain")
    return {"commit": _run("git", "rev-parse", "HEAD"),
            "tree_clean": dirty == "",
            "dirty_paths": sorted(
                l[3:] for l in dirty.splitlines())[:20] if dirty else []}


def _get(url, body=None):
    for i in range(4):
        try:
            if body is None:
                return json.load(urllib.request.urlopen(url, timeout=20))
            req = urllib.request.Request(
                url, data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=20))
        except Exception:
            time.sleep(30 if i else 2)
    raise RuntimeError(url)


def _append(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, sort_keys=True, ensure_ascii=False) + "\n")


def journal(obj: dict) -> None:
    """Append to the CLEAR journal, after refusing anything a P&L could be
    rebuilt from. Checked here rather than trusted to each call site: the
    author of the collector is also the researcher (§6.5)."""
    SH.check_clear(obj)
    _append(JOURNAL, obj)


def lines(path: Path = JOURNAL) -> list:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8")
            .splitlines() if x.strip()]


def stored_bars() -> dict:
    """The archive, rebuilt per coin. Last write per (coin, t) wins — the
    file is append-only, so a corrected bar is a new line, never an edit."""
    out: dict = {}
    if not BARS.exists():
        return out
    for x in BARS.read_text(encoding="utf-8").splitlines():
        if not x.strip():
            continue
        r = json.loads(x)
        out.setdefault(r["coin"], {})[r["bar"]["t"]] = r["bar"]
    return {c: [b for _, b in sorted(d.items())] for c, d in out.items()}


def fetch_bars(sym: str, coin: str, funding: dict, now: int) -> list:
    """~35 days of 4h bars ending at the last CLOSED boundary."""
    end = now - now % H4
    kl = _get(f"https://fapi.binance.com/fapi/v1/klines?symbol={sym}"
              f"&interval=1h&limit=900&endTime={end * 1000 - 1}")
    oi = _get(f"https://fapi.binance.com/futures/data/openInterestHist"
              f"?symbol={sym}&period=1h&limit=500")
    buckets: dict = {}
    for r in kl:
        t = int(r[0]) // 1000
        b = t - t % H4
        cur = buckets.setdefault(b, {"t": b, "o": float(r[1]),
                                     "h": float(r[2]), "l": float(r[3]),
                                     "c": float(r[4]), "v": 0.0,
                                     "cvd": 0.0, "_first": t})
        if t < cur["_first"]:
            cur["o"], cur["_first"] = float(r[1]), t
        cur["h"] = max(cur["h"], float(r[2]))
        cur["l"] = min(cur["l"], float(r[3]))
        if t >= cur.get("_last", -1):
            cur["c"], cur["_last"] = float(r[4]), t
        cur["v"] += float(r[5])
        cur["cvd"] += 2 * float(r[9]) - float(r[5])
    for r in oi:
        t = int(r["timestamp"]) // 1000
        b = t - t % H4
        if b in buckets and t >= buckets[b].get("_oit", -1):
            buckets[b]["oi"] = float(r["sumOpenInterest"])
            buckets[b]["_oit"] = t
    fh = funding.get(coin, {})
    out = []
    for b in sorted(buckets):
        if b >= end:                      # barres CLOSES uniquement
            continue
        bar = buckets[b]
        for k in ("_first", "_last", "_oit"):
            bar.pop(k, None)
        # AUCUN ZERO PAR DEFAUT. On compte les taux horaires REELLEMENT
        # presents ; une barre incomplete porte `fund_hours < 4` et sera
        # traitee comme INDETERMINEE, jamais comme une barre a funding nul.
        # Un taux absent n'est pas un taux faible (R-05).
        hours = [fh[b + i * 3600] for i in range(4) if b + i * 3600 in fh]
        bar["fund_hours"] = len(hours)
        if len(hours) == 4:
            bar["fund"] = sum(hours)
        out.append(bar)
    return out


#: L'API `fundingHistory` plafonne sa reponse a 500 lignes. Une fenetre
#: plus large que ca ne rend PAS une erreur : elle rend un debut de serie,
#: silencieusement tronque.
FUNDING_PAGE_HOURS = 480


def hl_funding(coins, now, days: int = 45) -> dict:
    """Le funding horaire, PAGINE — et jamais complete par un zero.

    LE DEFAUT QUE CECI CORRIGE, parce qu'il vaut d'etre ecrit : la version
    precedente demandait 40 jours d'un coup, soit 960 points horaires. Le
    plafond de 500 lignes de l'API rendait la serie tronquee a ~21 jours,
    sans erreur et sans avertissement. Les 19 derniers jours n'avaient donc
    AUCUN funding, et le calcul par barre les remplacait par 0,0 via un
    `.get(..., 0.0)`.

    Ce n'est pas une imprecision. La branche A des regles gelees se
    declenche sur `funding <= 0` : un funding absent lu comme zero satisfait
    cette condition A CHAQUE BARRE RECENTE. Le bug ne degradait pas le
    signal, il en FABRIQUAIT. Le seul signal emis jusqu'ici (PUMP, cycle
    non conforme du 08:20Z) en vient tres probablement.

    Trouve par la parite de donnees : la meme barre, refetchee au cycle
    suivant, ne disait plus la meme chose parce que la fenetre glissante
    avait deplace la troncature. C'est exactement ce que ce controle
    existe pour attraper.
    """
    out = {}
    span = FUNDING_PAGE_HOURS * 3600
    for coin in coins:
        got = {}
        start = now - days * DAY
        try:
            while start < now:
                end = min(start + span, now)
                rows = _get("https://api.hyperliquid.xyz/info",
                            {"type": "fundingHistory", "coin": coin,
                             "startTime": start * 1000,
                             "endTime": end * 1000})
                for r in rows:
                    got[int(r["time"]) // 1000] = float(r["fundingRate"])
                if not rows:
                    # Pas de ligne sur une page entiere : on avance quand
                    # meme, sinon une periode sans funding boucle a l'infini.
                    pass
                start = end
                time.sleep(0.12)
        except Exception:
            # Une page manquante laisse des trous, et les trous se voient
            # plus bas : ils rendent la barre INDETERMINEE au lieu d'etre
            # comblee par un zero.
            pass
        out[coin] = got
        time.sleep(0.1)
    return out


def cycle(now: int, key: bytes, dry: bool = False) -> dict:
    # IDENTIFIANT UNIQUE DE CE CYCLE. Il rattache chaque signal au verdict
    # de conformite du cycle qui l'a emis. La frontiere de barre ne suffit
    # pas : deux cycles peuvent tomber dans la meme fenetre de 4 h (un
    # rattrapage manuel apres un cycle rate), et un signal emis pendant le
    # premier serait alors credite par le second.
    cycle_id = now
    boundary = now - now % H4          # barre qui vient de S'OUVRIR
    closed = boundary - H4             # barre dont on lit la clôture
    started = time.time()
    prior = lines()
    book = SH.replay(prior)
    prev_bars = stored_bars()

    coins = list(SYMBOLS)
    funding = hl_funding(coins, now)
    c1d = D.load_candles("1d")
    members = membership_table(c1d, boundary - 8 * DAY, boundary + WEEK)
    w = boundary - ((boundary - 4 * DAY) % WEEK)
    universe = set(members.get(w, [])) & set(coins)

    live, index = {}, {}
    unknowns, missing, errors, emitted = [], [], [], []
    for coin in coins:
        try:
            cs = fetch_bars(SYMBOLS[coin], coin, funding, now)
        except Exception as e:
            errors.append(coin)
            if not dry:
                journal({"event": "fetch_error", "coin": coin, "t": now,
                         "candidate": CANDIDATE, "err": str(e)[:100]})
            continue
        live[coin] = cs
        idx = {b["t"]: k for k, b in enumerate(cs)}
        if closed not in idx:
            missing.append(coin)
            if not dry:
                journal({"event": "bar_missing", "coin": coin, "t": closed,
                         "candidate": CANDIDATE})
            continue
        i = idx[closed]
        index[coin] = i
        bar = cs[i]
        # UNKNOWN N'EST JAMAIS FLAT, ET CE N'EST PAS QU'UNE PHRASE : une
        # feature du mécanisme absente rend le signal INDÉTERMINÉ, jamais
        # « pas de signal ». Traiter une donnée manquante comme un zéro
        # ferait émettre « aucune entrée » là où la règle n'a rien pu dire.
        if "oi" not in bar or "fund" not in bar:
            unknowns.append(coin)
            if not dry:
                journal({"event": "unknown", "coin": coin, "t": closed,
                         "candidate": CANDIDATE,
                         "why": "feature du mécanisme absente : "
                                + ", ".join(k for k in ("oi", "fund")
                                            if k not in bar)})
            continue
        # LA FENETRE QUE LES REGLES LISENT DOIT ETRE COMPLETE, pas
        # seulement la barre evaluee. La branche B compare le funding
        # courant a un percentile sur 180 barres : un trou n'importe ou
        # dans cette fenetre deplace le percentile. Un coin dont la fenetre
        # est trouee est INDETERMINE — on ne l'evalue pas sur des donnees
        # partielles, et on ne comble surtout pas avec des zeros.
        win = cs[max(0, i - SH.MIN_HISTORY_BARS + 1):i + 1]
        cov = SH.funding_coverage(win, SH.MIN_HISTORY_BARS)
        holes = cov["holes"]
        if not cov["complete"]:
            unknowns.append(coin)
            if not dry:
                journal({"event": "unknown", "coin": coin, "t": closed,
                         "candidate": CANDIDATE,
                         "why": (f"couverture funding incomplete sur la "
                                 f"fenetre des {SH.MIN_HISTORY_BARS} barres "
                                 f"que lisent les regles : {len(holes)} "
                                 f"barre(s) trouee(s), {len(win)} barres "
                                 f"disponibles")})
            continue

    # POSTCONDITION VERIFIEE, PAS SUPPOSEE : aucune barre a ou apres la
    # frontiere qui vient de s'ouvrir. La barre en cours est INCOMPLETE, et
    # l'evaluer reviendrait a lire un futur partiel.
    for coin, cs in live.items():
        late = [b["t"] for b in cs if b["t"] >= boundary]
        if late:
            raise RuntimeError(
                f"{coin} : {len(late)} barre(s) a ou apres la frontiere "
                f"{boundary} — une barre en cours est INCOMPLETE et ne "
                f"s'evalue pas (premiere: {late[0]})")

    par_data = SH.data_parity(prev_bars, live)
    par_sig = SH.signal_parity(signal, live, prev_bars, index)

    for coin, i in sorted(index.items()):
        cs = live[coin]
        state = book.get(coin, SH.FLAT)
        if state == SH.UNKNOWN:
            continue                    # bloqué jusqu'à réconciliation
        if coin not in universe:
            continue
        if not SH.tradable(book, coin):
            continue
        side = signal(cs, i)
        if not side:
            continue
        emitted.append({"coin": coin, "side": side})
        if dry:
            continue
        # `boundary` est ce qui permet au gate de ne compter ce signal que
        # si le cycle de cette meme frontiere s'est declare conforme. Un
        # signal emis pendant un cycle dont la parite n'a rien verifie n'a
        # traverse aucune comparaison de bout en bout.
        journal({"event": "signal", "coin": coin, "t": boundary,
                 "candidate": CANDIDATE, "side": side, "bar": closed,
                 "boundary": boundary, "cycle_id": cycle_id})
        journal({"event": "enter", "coin": coin, "t": boundary,
                 "candidate": CANDIDATE, "side": side,
                 "exit_due": boundary + HOLD_BARS * H4})
        # LA PERFORMANCE PART SCELLÉE, DANS L'AUTRE FICHIER.
        _append(SEALED, {"t": boundary, "coin": coin,
                         "candidate": CANDIDATE,
                         "key": SH.key_fingerprint(key),
                         "sealed": SH.seal(
                             {"entry_open": cs[i]["c"], "bar": closed,
                              "side": side}, key,
                             f"{CANDIDATE}|{coin}|{boundary}")})

    if not dry:
        # AMORCAGE PUIS ENTRETIEN. Les regles gelees regardent jusqu'a 180
        # barres en arriere (branche B). Un archivage qui ne garde que les
        # trois dernieres barres par cycle mettrait des SEMAINES a contenir
        # assez d'histoire pour rejouer un signal — la parite de signal ne
        # verifierait rien pendant tout ce temps, et l'horloge des 14 jours
        # partirait d'autant plus tard. On ecrit donc l'historique COMPLET
        # tant que le coin n'en a pas assez, puis seulement la queue.
        #
        # Le fichier est append-only : la derniere ecriture par (coin, t)
        # gagne, une barre corrigee est une ligne de plus, jamais une
        # edition.
        for coin, cs in sorted(live.items()):
            have = len(prev_bars.get(coin, []))
            tail = cs if have < BOOTSTRAP_BARS else cs[-3:]
            for b in tail:
                _append(BARS, {"coin": coin, "bar": b})

    latency = round(time.time() - started, 1)
    # UN CYCLE EST CONFORME quand la plomberie a répondu de bout en bout :
    # aucune erreur de fetch, aucune barre manquante, les deux parités
    # vertes — ET EFFECTIVEMENT EXERCÉES.
    #
    # La condition `> 0` n'est pas un détail. Au tout premier cycle
    # l'archive est vide : il n'y a rien à comparer, les deux parités
    # rendent « ok » et le cycle passerait pour conforme sans avoir rien
    # vérifié. L'horloge des 14 jours partirait alors d'un cycle qui ne
    # prouve rien. Même règle que la batterie du crash-test : un contrôle
    # qui NE POUVAIT PAS échouer n'est jamais enregistré comme un contrôle
    # qui n'a pas échoué. La validation technique commence donc au
    # deuxième cycle, celui qui a du passé à comparer.
    exercised = par_data["bars_checked"] > 0 and par_sig["signals_checked"] > 0
    code = code_state()
    # UN CYCLE PRODUIT PAR DU CODE NON COMMITTE N'EST PAS CONFORME. Son
    # verdict n'est rattachable a aucune version : il ne peut ni etre
    # reproduit, ni etre audite, ni servir de depart d'horloge.
    conforming = (not errors and not missing and par_data["ok"]
                  and par_sig["ok"] and exercised and code["tree_clean"])
    # BORNES DE L'ARCHIVE, mesurees et publiees : elles disent jusqu'ou
    # remonte ce que la parite de signal a pu rejouer.
    spans = {c: (rows[0]["t"], rows[-1]["t"], len(rows))
             for c, rows in prev_bars.items() if rows}
    archive = {"coins": len(spans),
               "min_ts": min((v[0] for v in spans.values()), default=None),
               "max_ts": max((v[1] for v in spans.values()), default=None),
               "min_bars": min((v[2] for v in spans.values()), default=0),
               "max_bars": max((v[2] for v in spans.values()), default=0)}
    rec = {"event": "cycle", "t": now, "candidate": CANDIDATE,
           "cycle_id": cycle_id,
           "commit": code["commit"], "tree_clean": code["tree_clean"],
           "dirty_paths": code["dirty_paths"],
           "archive": archive,
           "boundary": boundary, "conforming": conforming,
           "universe": sorted(universe), "coins_ok": sorted(index),
           "signals": len(emitted), "unknown": sorted(unknowns),
           "bar_missing": sorted(missing), "fetch_errors": sorted(errors),
           "latency_s": latency,
           "parity_exercised": exercised,
           "archive_completeness": round(len(index) / len(coins), 3)}
    par = {"event": "parity", "t": now, "candidate": CANDIDATE,
           "ok": par_data["ok"] and par_sig["ok"],
           "commit": code["commit"], "tree_clean": code["tree_clean"],
           "data": {"bars_checked": par_data["bars_checked"],
                    "mismatches": par_data["mismatches"][:20]},
           "signal": {"signals_checked": par_sig["signals_checked"],
                      "mismatches": par_sig["mismatches"][:20],
                      "skipped": par_sig["skipped"][:20],
                      "min_history": par_sig["min_history"]}}
    if not dry:
        journal(par)
        journal(rec)
        if not any(x.get("event") == "t_shadow" for x in prior):
            journal({"event": "t_shadow", "t": now, "candidate": CANDIDATE,
                     "T0": T0,
                     "note": "démarrage de la validation technique — "
                             "horloge des 14 jours au T0 du candidat "
                             "ré-instancié, jours de parité de la voie "
                             "historique NON comptés"})
    rec["parity"] = par
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--infra-fix", default=None,
                    help="journalise un correctif d'infrastructure — "
                         "redémarre les 7 jours propres")
    ap.add_argument("--testnet-start", action="store_true")
    a = ap.parse_args(argv)
    now = int(time.time())

    if a.infra_fix:
        journal({"event": "infra_fix", "t": now, "candidate": CANDIDATE,
                 "what": a.infra_fix})
        print(f"correctif journalisé — les 7 jours propres repartent de "
              f"{time.strftime('%FT%TZ', time.gmtime(now))}")
        return 0
    if a.testnet_start:
        journal({"event": "cycle", "t": now, "candidate": CANDIDATE,
                 "conforming": False, "testnet_start": True,
                 "note": "début des essais testnet de l'exécuteur"})
        print(f"testnet démarré {time.strftime('%FT%TZ', time.gmtime(now))}")
        return 0
    if a.status:
        ls = lines()
        tn = next((x["t"] for x in ls if x.get("testnet_start")), None)
        st = SH.gate_status(ls, now_ts=now, testnet_start=tn,
                            prelive_gate_passed=False)
        print(json.dumps(st, indent=2, ensure_ascii=False))
        book = SH.replay(ls)
        print("livre de positions :", json.dumps(book, sort_keys=True))
        print("coins INDÉTERMINÉS :", SH.unknown_coins(book) or "aucun")
        return 0

    key = SH.load_key()
    rec = cycle(now, key, dry=a.dry_run)
    verdict = "CONFORME" if rec["conforming"] else "NON conforme"
    stamp = time.strftime("%FT%TZ", time.gmtime(now))
    print(f"{stamp} validation technique : cycle {verdict}, "
          f"univers={len(rec['universe'])}, signaux={rec['signals']}, "
          f"latence={rec['latency_s']}s, "
          f"parité data {rec['parity']['data']['bars_checked']} barres / "
          f"signal {rec['parity']['signal']['signals_checked']}")
    if rec["unknown"]:
        print("  INDÉTERMINÉS (bloqués, jamais traités comme plats) :",
              ", ".join(rec["unknown"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
