"""LA VALIDATION TECHNIQUE — la plomberie, jamais la performance.

Étape S3 de `docs/MACHINE-V2.md` pour la version ré-instanciée de la
Stratégie Positionnement (candidat `M1-C1-V2`, gelé le 2026-09-02).

CE QUE CETTE ÉTAPE VALIDE, ET CE QU'ELLE NE REGARDE JAMAIS
-----------------------------------------------------------
§S3.1 : « valider la PLOMBERIE, pas la performance » — parité des données
(source live ≡ source recherche), parité du signal (le runner émet ce que
le backtest reconstruit), `UNKNOWN` reconstruit, redémarrage avec position,
latence, complétude d'archive.

§S3.3 : « la performance paper est SCELLÉE — écrite chiffrée/inaccessible,
jamais lue, jamais rapportée. C'est ce qui rend la durée courte légitime :
un shadow dont on ne lit pas la performance ne consomme aucun regard et
n'invite aucune décision. »

D'où DEUX journaux, et c'est la décision structurante de ce module :

  - le journal de PARITÉ, en clair : signaux émis, contrôles de parité,
    latence, reconstructions `UNKNOWN`, correctifs d'infrastructure,
    cycles. Aucun prix, aucun rendement, rien dont on puisse tirer un P&L ;
  - le journal SCELLÉ : les prix d'entrée et de sortie, chiffrés. Il
    existe pour qu'un regard futur puisse exister ; rien dans ce dépôt ne
    le déchiffre, et le seul code qui sait le faire est appelé par un test
    sur des données de test.

Séparer les deux fichiers plutôt que chiffrer un champ dans un seul : un
journal mixte se lit d'un `grep` distrait, et le mode de défaillance réel
n'est pas l'attaque, c'est le coup d'œil.

LA LIMITE DU SCELLEMENT, DÉCLARÉE PLUTÔT QUE MASQUÉE
-----------------------------------------------------
§6.5 le dit lui-même : « le scellement est PROCÉDURAL, pas adversarial —
le constructeur du collecteur est aussi le chercheur ; la garantie réelle
est le journal append-only, le hash, et la revue externe, pas la
cryptographie. » Le chiffrement ici est un flux HMAC-SHA256 en mode
compteur : suffisant pour qu'on ne lise pas par accident, et il ne prétend
à rien de plus. La clé vit HORS du dépôt ; sans elle le collecteur REFUSE
de tourner, parce qu'un collecteur qui se rabat sur du clair quand la clé
manque n'a pas de scellement du tout — il en a l'apparence.

`UNKNOWN` N'EST JAMAIS `FLAT`
-----------------------------
C'est l'invariant du projet (CLAUDE.md §5) et il a ici un sens très
concret : au redémarrage, l'état des positions est REJOUÉ depuis le
journal. Une position dont l'état ne peut pas être déterminé — journal
tronqué, cycle interrompu entre l'intention et la confirmation — est
`UNKNOWN`. Elle n'est pas « pas de position ». Un `UNKNOWN` bloque toute
nouvelle entrée sur ce coin et exige une réconciliation, parce que la
seule erreur qui coûte du capital réel est de croire plat ce qui ne l'est
pas.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path

#: The three states a coin can be in for this strategy. `UNKNOWN` is a
#: first-class state, not an error code: it is what the book holds when the
#: journal cannot answer, and it is the ONLY state that forbids acting.
FLAT, LONG, SHORT, UNKNOWN = "FLAT", "LONG", "SHORT", "UNKNOWN"

#: Journal event vocabulary. Closed on purpose: an event the replayer does
#: not know would be an event silently dropped from the position book, and
#: the book is what decides whether a coin is free to trade.
EVENTS = ("cycle", "signal", "enter", "exit", "unknown", "parity",
          "infra_fix", "t_shadow", "fetch_error", "bar_missing",
          "reconcile", "invalidate")

#: Events that MOVE the position book. Everything else is observation.
POSITION_EVENTS = ("enter", "exit", "unknown", "reconcile")

#: Where the sealing key is looked for, in order. Never the repo — a key
#: committed beside the ciphertext seals nothing.
KEY_ENV = "OI_SHADOW_SEAL_KEY"
KEY_FILE = Path.home() / ".openinterests" / "shadow_seal.key"


class ShadowRefusal(Exception):
    """The collector refuses rather than run without a guarantee it
    claims. Every raise site is a way the sealed performance could leak,
    or a way an unknown position could be mistaken for a flat one."""


# ------------------------------------------------------------- scellement

def load_key() -> bytes:
    """The sealing key, from the environment or a file OUTSIDE the repo.

    Absent = refusal, never a fallback to clear text. A collector that
    quietly writes performance in the open when the key is missing has no
    seal at all — it has the appearance of one, which is worse, because
    nobody goes looking for a guarantee they believe they already have.
    """
    raw = os.environ.get(KEY_ENV)
    if raw:
        return raw.encode("utf-8")
    if KEY_FILE.exists():
        data = KEY_FILE.read_bytes().strip()
        if data:
            return data
    raise ShadowRefusal(
        f"aucune clé de scellement — ni ${KEY_ENV}, ni {KEY_FILE}. §S3.3 "
        "exige que la performance paper soit écrite CHIFFRÉE ; sans clé, "
        "le collecteur ne tourne pas. Il n'écrit jamais en clair « faute "
        "de mieux » : ce serait un scellement qui n'existe pas mais que "
        "tout le monde croit acquis")


def key_fingerprint(key: bytes) -> str:
    """A public name for the key, so a future look can prove it used the
    right one without the key ever appearing in the journal."""
    return hashlib.sha256(b"oi-shadow-seal-v1|" + key).hexdigest()[:16]


def _keystream(key: bytes, nonce: str, n: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < n:
        out += hmac.new(key, f"{nonce}|{counter}".encode("utf-8"),
                        hashlib.sha256).digest()
        counter += 1
    return bytes(out[:n])


def seal(payload: dict, key: bytes, nonce: str) -> str:
    """Encrypt one execution record. HMAC-SHA256 counter-mode keystream.

    Deliberately modest, and it says so: this stops an accidental read,
    which is the failure mode §6.5 names ("lire « juste une fois » le
    paper P&L transforme un test technique en regard non compté"). It is
    not a defence against the person holding the key, who is also the
    researcher — the real guarantee is the append-only journal, the hash
    and the external review.
    """
    clear = json.dumps(payload, sort_keys=True,
                       ensure_ascii=False).encode("utf-8")
    ks = _keystream(key, nonce, len(clear))
    return bytes(a ^ b for a, b in zip(clear, ks)).hex()


def unseal(cipher: str, key: bytes, nonce: str) -> dict:
    """The inverse. CALLED BY NOTHING IN THIS REPOSITORY except its own
    test, on test data. It exists so that a pre-registered look can one
    day exist — a seal nobody can open is data destruction, not sealing."""
    raw = bytes.fromhex(cipher)
    ks = _keystream(key, nonce, len(raw))
    return json.loads(bytes(a ^ b for a, b in zip(raw, ks)).decode("utf-8"))


#: Fields that may NEVER appear in the clear journal. Checked on every
#: append rather than trusted to the caller: the collector's author and
#: the researcher are the same person, and §6.5 is explicit that the
#: guarantee has to be mechanical.
FORBIDDEN_IN_CLEAR = ("px", "price", "entry_px", "exit_px", "pnl", "r",
                      "r_net", "marks", "ret", "equity", "notional")


def check_clear(record: dict) -> None:
    """Refuse a clear-journal record that carries anything performance can
    be computed from. A single price is enough to rebuild a P&L."""
    bad = sorted(k for k in record if k in FORBIDDEN_IN_CLEAR)
    if bad:
        raise ShadowRefusal(
            f"champs interdits au journal EN CLAIR : {bad}. §S3.3 scelle "
            "la performance paper ; un seul prix suffit à la reconstruire, "
            "et la lire « une fois » transformerait la validation technique "
            "en regard non compté (§6.5)")
    ev = record.get("event")
    if ev not in EVENTS:
        raise ShadowRefusal(
            f"event inconnu {ev!r} — le rejoueur ignorerait cette ligne, "
            f"donc le livre de positions serait faux ({EVENTS})")


# --------------------------------------------------- le livre de positions

def replay(lines: list) -> dict:
    """{coin: state} — the position book, rebuilt from the journal ALONE.

    THIS IS THE RESTART. §S3.1 lists "redémarrage avec position" among the
    things the technical validation must prove, and §12.1 of V5.2 makes it
    a pre-live gate condition. The book is never held in memory across
    runs: it is derived, every time, from the append-only file, so a crash
    at any point leaves a state that can be recomputed rather than a state
    that was lost.

    The rule that costs real money if it is wrong: a coin whose last
    position-moving event is `enter` is IN a position; a coin whose entry
    was written but whose confirmation never arrived is `UNKNOWN`; and
    `UNKNOWN` is never `FLAT`. A coin absent from the journal has no
    history, which IS flat — the distinction is between "nothing ever
    happened" and "something happened and we cannot tell what".
    """
    book: dict = {}
    for ln in lines:
        ev = ln.get("event")
        if ev not in POSITION_EVENTS:
            continue
        coin = ln.get("coin")
        if not coin:
            continue
        if ev == "enter":
            side = ln.get("side")
            if side not in (1, -1):
                # An entry that does not say which way it went is exactly
                # the case UNKNOWN exists for.
                book[coin] = UNKNOWN
            else:
                book[coin] = LONG if side == 1 else SHORT
        elif ev == "exit":
            book[coin] = FLAT
        elif ev == "unknown":
            book[coin] = UNKNOWN
        elif ev == "reconcile":
            st = ln.get("state")
            if st not in (FLAT, LONG, SHORT, UNKNOWN):
                raise ShadowRefusal(
                    f"réconciliation vers un état inconnu {st!r} pour "
                    f"{coin} — une réconciliation qui ne sait pas dans quel "
                    "état elle remet le livre ne réconcilie rien")
            book[coin] = st
    return book


def tradable(book: dict, coin: str) -> bool:
    """May a new position be opened on this coin?

    Only from a known-flat state. `UNKNOWN` blocks — and that is the whole
    point: the one mistake that costs real capital is believing flat what
    is not. A coin the journal has never mentioned is flat by absence,
    which is a fact, not an assumption.
    """
    return book.get(coin, FLAT) == FLAT


def unknown_coins(book: dict) -> list:
    return sorted(c for c, s in book.items() if s == UNKNOWN)


# ------------------------------------------------------------- la parité

def data_parity(previous: dict, current: dict) -> dict:
    """Do the bars we fetched before still say the same thing now?

    §S3.1's "parité data". The research source stops at 2026-05-31, so
    there is nothing to diff the live feed against except ITSELF over
    time — and that turns out to be the check that matters: an upstream
    revision of a closed bar is precisely the silent divergence that would
    make the live runner and the backtest disagree about a signal nobody
    re-examines.

    Compared on CLOSED bars only, field by field, and a mismatch is
    reported with its field rather than as a boolean: "parity failed" is
    not something anyone can act on.
    """
    checked, diffs = 0, []
    for coin, rows in sorted(current.items()):
        prev = {b["t"]: b for b in previous.get(coin, [])}
        for b in rows:
            old = prev.get(b["t"])
            if old is None:
                continue
            checked += 1
            for f in ("o", "h", "l", "c", "v", "oi", "fund"):
                if f in old and f in b and old[f] != b[f]:
                    diffs.append({"coin": coin, "t": b["t"], "field": f,
                                  "was": old[f], "now": b[f]})
    # UN CONTRÔLE QUI N'A RIEN COMPARÉ N'EST PAS UN CONTRÔLE VERT.
    # Sans barre commune — archive vide, redémarrage — `diffs` restait vide
    # et la parité se déclarait conforme sans avoir regardé une seule
    # barre. C'est le défaut corrigé deux fonctions plus loin, laissé
    # ouvert ici : un candidat aurait pu accumuler des jours de « parité
    # propre » et avancer vers le capital réel pendant des cycles qui ne
    # vérifiaient rien. Constat du gate QA, 2026-09-02.
    return {"bars_checked": checked, "mismatches": diffs,
            "ok": checked > 0 and not diffs,
            "why": (None if checked else
                    "aucune barre commune à comparer — rien n'a été "
                    "vérifié, donc rien n'est validé")}


#: L'INVARIANT, énoncé une fois et appliqué partout (Vincent, 2026-09-02).
#:
#:     Une donnée REQUISE absente rend le cycle INVALIDE et interdit toute
#:     nouvelle exposition. Elle n'est jamais remplacée par une valeur par
#:     défaut, et surtout pas par zéro.
#:
#: Il n'est pas abstrait : le funding manquant, lu comme zéro, satisfaisait
#: `funding <= 0` — la condition d'entrée de la branche A des règles
#: gelées. Le défaut ne dégradait pas le signal, il en FABRIQUAIT. Un zéro
#: par défaut sur une feature de mécanisme est une position ouverte sur
#: rien.
#:
#: Les trois chemins qui lisent du funding, et ce que chacun en fait :
#:
#:   - CRASH-TEST HISTORIQUE : `m1data.build_coin` — zéro par défaut,
#:     mesuré CONTAMINÉ (18,1 % des barres évaluées ont une fenêtre de
#:     règle touchant du zéro fabriqué). Verdict et suite : voir le
#:     rapport de contamination ;
#:   - VALIDATION TECHNIQUE : ce module et `scripts/shadow_m1c1_v2.py` —
#:     corrigé, `funding_coverage` ci-dessous en est le gardien ;
#:   - EXÉCUTEUR : ne lit AUCUN funding. Il place des ordres et réconcilie ;
#:     la feature ne l'atteint jamais.
REQUIRED_DATA_INVARIANT = (
    "une donnée requise absente rend le cycle INVALIDE et interdit toute "
    "nouvelle exposition ; jamais de valeur par défaut, jamais zéro")


def bar_funding(bucket_ts: int, hourly: dict, hours: int = 4):
    """Le funding d'une barre 4 h — ou RIEN, jamais un zéro de remplacement.

    Rend `(somme, heures_présentes)`. La somme vaut `None` dès qu'un seul
    des taux horaires manque : une somme partielle n'est pas une somme
    approximative, c'est un autre nombre. Et pour la branche A des règles
    gelées, qui teste `funding <= 0`, ce nombre-là penche systématiquement
    vers le déclenchement.

    Extrait ici, hors du collecteur, pour être testable SANS réseau et
    SANS archive — la validation d'une règle de qualité de donnée ne doit
    pas dépendre de la machine qui la lance.
    """
    got = [hourly[bucket_ts + i * 3600] for i in range(hours)
           if bucket_ts + i * 3600 in hourly]
    return (sum(got) if len(got) == hours else None), len(got)


def funding_gaps(hourly: dict, start: int, end: int) -> list:
    """Les heures manquantes sur `[start, end)` — la détection d'une
    réponse TRONQUÉE.

    L'API plafonne sa réponse et rend une série coupée SANS erreur : une
    fenêtre plus large que le plafond ne lève pas, elle ment. Compter ce
    qu'on a reçu contre ce qu'on a demandé est la seule façon de le voir.
    """
    return [t for t in range(start, end, 3600) if t not in hourly]


def funding_coverage(window: list, need: int) -> dict:
    """La fenêtre que lisent les règles est-elle COMPLÈTEMENT couverte ?

    UNE FEATURE ABSENTE N'EST PAS UNE FEATURE NULLE. Le collecteur
    complétait un taux de funding manquant par 0,0, et ce n'était pas une
    imprécision : la branche A des règles gelées se déclenche sur
    `funding <= 0`, donc un funding absent lu comme zéro SATISFAIT la
    condition. Le défaut ne dégradait pas le signal, il en fabriquait.

    Vérifié sur toute la fenêtre, pas seulement sur la barre évaluée : la
    branche B compare le funding courant à un percentile sur 180 barres,
    donc un trou n'importe où dans cette fenêtre déplace le percentile.

    Rend un constat, jamais un booléen seul : quelles barres sont trouées,
    et combien il en manque — « couverture incomplète » ne se corrige pas,
    « il manque ces trois barres-là » si.
    """
    holes = [b["t"] for b in window if b.get("fund_hours", 0) != 4]
    return {"bars": len(window), "need": need, "holes": holes,
            "complete": len(window) >= need and not holes}


#: L'HISTORIQUE MINIMAL POUR REJOUER UN SIGNAL. La branche B des règles
#: gelées regarde 180 barres en arrière (`m1candidate.B_OI_WIN`). Rejouer
#: un signal sur moins que ça ne reproduit pas la règle : ça mesure la
#: règle sur une fenêtre tronquée, c'est-à-dire une autre règle.
MIN_HISTORY_BARS = 180


def signal_parity(signal_fn, live_bars: dict, stored_bars: dict,
                  index: dict, min_history: int = MIN_HISTORY_BARS) -> dict:
    """Does the runner emit what the same rules rebuild from the ARCHIVE?

    §S3.1's "parité signal : le runner VPS émet ce que le backtest
    reconstruit". Both sides call the SAME frozen function — that is
    invariant 2 and it is not negotiable — so what this actually tests is
    the round trip through storage: serialisation, archival, bucketing,
    the order fields come back in. Which is the plumbing S3 exists to
    validate, and the only part of it that can realistically be wrong.

    UN HISTORIQUE INSUFFISANT FAIT ÉCHOUER, IL NE FAIT PLUS SAUTER.
    La première version passait au coin suivant quand l'archive était trop
    courte, et c'est exactement le défaut qui a rendu ce contrôle
    inopérant : avec trois barres archivées par coin, TOUS les coins
    étaient sautés, `signals_checked` valait zéro, et rien ne le disait.
    Un saut partiel est le même défaut en moins visible — quelques coins
    profonds suffiraient à faire passer le contrôle pendant que les autres
    ne vérifient rien. Les coins sans historique suffisant sont donc
    RAPPORTÉS et rendent le contrôle NON valide.
    """
    checked, diffs, skipped = 0, [], []
    for coin, i in sorted(index.items()):
        live, stored = live_bars.get(coin), stored_bars.get(coin)
        if not live or not stored:
            skipped.append({"coin": coin, "why": "aucune barre archivée",
                            "have": 0, "need": min_history})
            continue
        ts = live[i]["t"]
        j = next((k for k, b in enumerate(stored) if b["t"] == ts), None)
        if j is None:
            skipped.append({"coin": coin, "why": "barre close absente de "
                                                 "l'archive", "bar": ts,
                            "have": len(stored), "need": min_history})
            continue
        if j < min_history:
            skipped.append({"coin": coin, "why": "historique trop court "
                                                 "pour rejouer la règle",
                            "bar": ts, "have": j, "need": min_history})
            continue
        checked += 1
        a, b = signal_fn(live, i), signal_fn(stored, j)
        if a != b:
            diffs.append({"coin": coin, "t": ts, "live": a, "rebuilt": b})
    # Même porte, autre entrée : un `index` vide ne faisait jamais tourner
    # la boucle, et le contrôle rendait vert sans une seule comparaison.
    # La correction sur l'historique insuffisant couvrait le cas « ce coin
    # n'a pas assez de passé », pas le cas « aucun coin à tester ».
    return {"signals_checked": checked, "mismatches": diffs,
            "skipped": skipped, "min_history": min_history,
            "ok": checked > 0 and not diffs and not skipped,
            "why": (None if checked else
                    "aucun signal reconstruit — rien n'a été vérifié, "
                    "donc rien n'est validé")}


# --------------------------------------------------------------- le gate

#: §S3.6, the four clocks, instantiated at T0 in the candidate's bundle.
PARITY_DAYS = 14
MIN_SIGNALS = 5
CLEAN_DAYS_AFTER_FIX = 7
TESTNET_DAYS = 7


def gate_status(lines: list, *, now_ts: int, testnet_start: "int | None",
                prelive_gate_passed: bool) -> dict:
    """Where the technical validation stands — every clock, measured.

    Returns numbers and reasons, never a bare boolean: the earliest date
    real capital can move is the LATEST of these clocks, and a caller who
    only gets `ready: False` cannot tell which one is binding, which is
    the only thing worth knowing on any given day.

    Nothing here reads performance. The signal counter counts SIGNALS
    EMITTED end to end — an event, not an outcome.
    """
    day = 86400
    # UNE INVALIDATION RETIRE TOUT CRÉDIT DÉCISIONNEL, et ne retire rien
    # du journal. Le candidat invalidé garde ses cycles, ses parités et ses
    # signaux : c'est ce qui permet de relire plus tard ce qu'on croyait.
    # Mais aucune de ces lignes ne fait plus avancer une horloge, ni ne
    # compte un signal, ni ne rapproche du capital réel.
    #
    # Effacer serait pire que bloquer : un journal qui supprime ses propres
    # lignes ne prouve plus qu'elles ont existé, et c'est justement ce
    # qu'un audit doit pouvoir voir.
    invalidations = [ln for ln in lines if ln.get("event") == "invalidate"]
    cycles = [ln for ln in lines if ln.get("event") == "cycle"]
    # UN CYCLE NE SE DÉCLARE PAS CONFORME : IL LE PROUVE.
    #
    # `data_parity` et `signal_parity` refusent maintenant de rendre vert
    # sans avoir comparé quoi que ce soit — mais ce gate-ci croyait le
    # champ `conforming` sur parole. Une ligne portant `conforming: true`
    # sans preuve de travail créditait donc une journée d'horloge vers le
    # capital réel. Dernier chemin de la famille « zéro travail
    # vérifiable », recensé sur demande de Vincent le 2026-09-02.
    #
    # La preuve exigée est celle que le collecteur joint déjà : la parité
    # a été EXERCÉE, et au moins un coin a été évalué. Fail-closed — une
    # ligne écrite par une version antérieure, sans ces champs, ne compte
    # pas : on ne crédite pas un travail qu'on ne peut pas constater.
    conforming = [ln for ln in cycles
                  if ln.get("conforming")
                  and ln.get("parity_exercised") is True
                  and ln.get("coins_ok")]
    fixes = [ln for ln in lines if ln.get("event") == "infra_fix"]
    # UN SIGNAL NE COMPTE QUE S'IL A ÉTÉ COMPARÉ DE BOUT EN BOUT.
    #
    # La première version comptait tout événement `signal`, et comptait
    # donc celui du tout premier cycle — celui qui est NON conforme par
    # construction, parce qu'avec une archive vide les deux contrôles de
    # parité répondent « d'accord » sans avoir comparé une seule barre. Le
    # gate demande « >= 5 signaux émis BOUT-EN-BOUT » : un signal émis
    # pendant un cycle dont la parité n'a rien vérifié n'a traversé aucune
    # comparaison, et le compter reviendrait à créditer le compteur d'un
    # travail que personne n'a fait. Correction Vincent, 2026-09-02.
    #
    # LA JOINTURE SE FAIT SUR L'IDENTIFIANT DU CYCLE, PAS SUR LA FRONTIÈRE
    # DE BARRE. La frontière semblait suffire et ne l'est pas : deux cycles
    # peuvent tomber dans la même fenêtre de 4 h — un rattrapage manuel
    # après un cycle raté, par exemple. Le second, ayant enfin une archive
    # à comparer, serait conforme, et un signal émis pendant le PREMIER se
    # retrouverait crédité par le second. C'est exactement le signal que la
    # correction devait écarter, revenu par la porte de derrière.
    #
    # `cycle_id` est unique par exécution. Un signal qui n'en porte pas ne
    # compte pas : il vient d'une version du collecteur qui ne savait pas
    # rattacher ses signaux à un verdict, et un signal sans verdict n'a pas
    # de comparaison prouvée.
    ok_cycles = {ln.get("cycle_id") for ln in conforming
                 if ln.get("cycle_id") is not None}
    signals = [ln for ln in lines if ln.get("event") == "signal"
               and ln.get("cycle_id") is not None
               and ln.get("cycle_id") in ok_cycles]
    signals_all = [ln for ln in lines if ln.get("event") == "signal"]
    parities = [ln for ln in lines if ln.get("event") == "parity"]
    breaks = [ln for ln in parities if not ln.get("ok")]

    first = conforming[0]["t"] if conforming else None
    last_fix = max((ln["t"] for ln in fixes), default=None)
    # An unexplained parity break restarts the consecutive run: §S3.6 asks
    # for 14 CONSECUTIVE days "sans écart inexpliqué", so a break that is
    # not explained is not a day that counts.
    last_break = max((ln["t"] for ln in breaks
                      if not ln.get("explained")), default=None)
    clock_start = max(x for x in (first, last_break) if x is not None) \
        if first is not None else None

    def _days(since):
        return None if since is None else (now_ts - since) / day

    parity_days = _days(clock_start)
    clean_days = _days(last_fix) if last_fix is not None else parity_days
    testnet_days = _days(testnet_start)

    clocks = {
        "parity": {"days": parity_days, "need": PARITY_DAYS,
                   "start": clock_start,
                   "ok": parity_days is not None
                   and parity_days >= PARITY_DAYS},
        "clean_after_last_fix": {"days": clean_days,
                                 "need": CLEAN_DAYS_AFTER_FIX,
                                 "start": last_fix if last_fix else
                                 clock_start,
                                 "ok": clean_days is not None
                                 and clean_days >= CLEAN_DAYS_AFTER_FIX},
        "testnet": {"days": testnet_days, "need": TESTNET_DAYS,
                    "start": testnet_start,
                    "ok": testnet_days is not None
                    and testnet_days >= TESTNET_DAYS},
    }
    earliest = None
    for c in clocks.values():
        if c["start"] is None:
            earliest = None
            break
        end = c["start"] + c["need"] * day
        earliest = end if earliest is None or end > earliest else earliest

    if invalidations:
        why = invalidations[-1].get("why", "candidat invalidé")
        return {
            "first_conforming_cycle": first,
            "cycles_total": len(cycles),
            "cycles_conforming": len(conforming),
            "signals_end_to_end": 0,
            "signals_needed": MIN_SIGNALS,
            "signals_emitted_total": len(signals_all),
            "signals_not_counted": len(signals_all),
            "last_infra_fix": last_fix,
            "unexplained_parity_breaks": len(breaks),
            "invalidated": True,
            "invalidated_why": why,
            "invalidated_at": invalidations[-1].get("t"),
            # AUCUNE HORLOGE N'A DE DÉPART. Pas « en retard » : sans
            # départ. Un candidat invalidé ne progresse pas lentement vers
            # le micro-live, il n'y va pas.
            "clocks": {k: {"days": None, "need": v, "start": None,
                           "ok": False}
                       for k, v in (("parity", PARITY_DAYS),
                                    ("clean_after_last_fix",
                                     CLEAN_DAYS_AFTER_FIX),
                                    ("testnet", TESTNET_DAYS))},
            "binding_clock": None,
            "earliest_first_real_risk_ts": None,
            "prelive_gate_passed": False,
            "ready": False,
            "blocking": [f"candidat INVALIDÉ — {why}"],
        }
    return {
        "first_conforming_cycle": first,
        "cycles_total": len(cycles),
        "cycles_conforming": len(conforming),
        "signals_end_to_end": len(signals),
        "signals_needed": MIN_SIGNALS,
        # Publié à côté, jamais à la place : l'écart entre les deux dit
        # combien de signaux ont été émis pendant des cycles qui n'ont rien
        # prouvé. Le cacher ferait disparaître un signal du dossier ; le
        # compter le créditerait d'une comparaison qui n'a pas eu lieu.
        "signals_emitted_total": len(signals_all),
        "signals_not_counted": len(signals_all) - len(signals),
        "last_infra_fix": last_fix,
        "unexplained_parity_breaks": len(breaks),
        "clocks": clocks,
        # The binding clock, named. "Not ready" is not actionable; "the
        # testnet clock is the one holding you" is.
        "binding_clock": max(
            clocks, key=lambda k: (clocks[k]["start"] or 0)
            + clocks[k]["need"] * day) if all(
                c["start"] is not None for c in clocks.values()) else None,
        "earliest_first_real_risk_ts": earliest,
        "prelive_gate_passed": bool(prelive_gate_passed),
        "ready": bool(
            all(c["ok"] for c in clocks.values())
            and len(signals) >= MIN_SIGNALS
            and prelive_gate_passed),
        "blocking": sorted(
            [f"horloge {k}" for k, c in clocks.items() if not c["ok"]]
            + ([f"signaux bout-en-bout {len(signals)}/{MIN_SIGNALS}"]
               if len(signals) < MIN_SIGNALS else [])
            + ([] if prelive_gate_passed else ["contrôle pré-live gelé"])),
    }
