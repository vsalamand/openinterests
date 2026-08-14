"""LE POSITIONING HYPERLIQUID — open interest et funding, archivés.

Hyperliquid sert `openInterest` et `funding` par book, mais UNIQUEMENT
en instantané : aucune série temporelle, exactement comme pour les
trades — la contrainte qui avait imposé le daemon. Or `t6_cvd_oi`,
`t7_crowded` et `t8_liq_compression` lisent une VARIATION d'OI. Sans
archive, ces trois familles restent éteintes pour toujours sur les six
books Hyperliquid, soit 18 couples famille/instrument sur 104.

Et la collecte n'est pas rattrapable : un jour non archivé est perdu.

CE QUI CASSE EN SILENCE, ET CE QUI L'EN EMPÊCHE ICI
---------------------------------------------------
Les cinq modes de défaillance soumis au siège CTO, et leur garde :

1. **La dérive d'univers** — la plus vicieuse. `metaAndAssetCtxs` rend
   `[meta, ctxs]` où `ctxs[i]` correspond à `meta.universe[i]` : un
   appariement PAR INDEX. Un book ajouté ou retiré par le dex décale
   tout, et on écrirait l'open interest de l'or sous le nom du pétrole
   — sans erreur, sans bruit, et les détecteurs tourneraient dessus.
   `pair_by_name` apparie par NOM et refuse tout nom inconnu.
2. **Le trou de série.** Un `--once` qui échoue laisse un trou de 5
   minutes dans une série lue comme une variation ; deux points
   distants de 10 minutes produiraient une variation FABRIQUÉE.
   `usable_window` refuse un écart supérieur à `MAX_GAP_STEPS` au lieu
   d'interpoler.
3. **Le dex muet.** Si l'appel échoue, les cinq books RWA n'ont plus de
   lignes — et une série vide se lit comme « pas de crowding », donc
   comme une preuve CONTRE le setup. C'est l'inversion faux-négatif
   R-05. Le scan compte le saut (`axis_gate`), il ne le devine pas.
4. **Le disque.** Six books × 288 lignes/jour ≈ 200 Ko/mois. Borné par
   `prune`, comme les buckets de flux.
5. **Le verrou partagé — corrigé PAR LE SIÈGE.** Ma première version
   faisait l'appel DANS l'agrégateur du WAL. Les deux voix ont convergé
   contre : le danger n'est pas que l'appel ÉCHOUE, c'est qu'il soit
   LENT. Un dex qui répond en 90 secondes ne lève rien, il retarde le
   repli du WAL, et le WAL est la seule donnée qu'on ne peut pas
   reprendre. L'instantané vit donc dans `deploy/hlpos_cron.py`, un
   second script sur le même tour d'horloge et son propre verrou.

Et une sixième, que le siège a nommée et que je n'avais pas vue :
6. **La fenêtre TRONQUÉE, pas vide.** `usable_window` coupe proprement
   sur un trou, mais une série ramenée à trois points laisse `_flow_fn`
   ne RIEN calculer — et un axe non calculé se lit exactement comme un
   axe calculé à zéro. L'inversion R-05 revenue par la porte du
   correctif censé la fermer. `is_usable` en fait un DRAPEAU que le scan
   lit et compte.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

#: Pas de la série, aligné sur la cadence de l'agrégateur et sur la
#: granularité que `oi_series` attend déjà.
SPAN = 300

#: Au-delà, deux points ne décrivent plus une variation continue et la
#: lecture est refusée. Deux pas = dix minutes : un instantané manqué
#: est du bruit, trois de suite est une panne.
MAX_GAP_STEPS = 2

#: Rétention. Les familles ne lisent jamais plus d'une journée en
#: arrière ; une quinzaine est généreuse et BORNÉE.
TTL_S = 14 * 86400


class UnknownBook(ValueError):
    """Un nom que la table déclarée ne connaît pas. On refuse la ligne
    plutôt que de deviner à quel instrument elle appartient."""


def pair_by_name(payload: list, known: "set | tuple", dex: str = "") -> list:
    """[meta, ctxs] -> [{"book","oi","funding"}], apparié PAR NOM.

    L'API apparie par INDEX, et c'est le piège : `meta.universe[i]` va
    avec `ctxs[i]`, donc un book inséré au milieu décale silencieusement
    tout ce qui suit. On relit le nom à chaque ligne et on ignore ce
    qu'on ne connaît pas — un instrument inconnu n'est pas une erreur
    (le dex peut en lister d'autres), un instrument connu porté par la
    mauvaise ligne en serait une.
    """
    if not isinstance(payload, list) or len(payload) < 2:
        return []
    meta, ctxs = payload[0] or {}, payload[1] or []
    universe = (meta or {}).get("universe") or []
    out = []
    for i, entry in enumerate(universe):
        if i >= len(ctxs):
            break                       # tableaux désaccordés : on s'arrête
        name = (entry or {}).get("name")
        if not name:
            continue
        # LE DEX RENVOIE DÉJÀ SES NOMS PRÉFIXÉS. Mesuré en production le
        # 2026-08-14 : `{"type": "metaAndAssetCtxs", "dex": "xyz"}` sert
        # 114 books nommés `xyz:GOLD`, `xyz:SP500`… Préfixer une seconde
        # fois donnait `xyz:xyz:GOLD`, absent de `known`, donc les CINQ
        # RWA étaient écartés — et l'archive ne couvrait qu'un book sur
        # six. L'alerte « book renommé ou retiré ? » a levé ça dès le
        # premier tir, ce qui est exactement ce pour quoi elle existe.
        book = name if ":" in name else (f"{dex}:{name}" if dex else name)
        if book not in known:
            continue
        ctx = ctxs[i] or {}
        oi, fund = ctx.get("openInterest"), ctx.get("funding")
        if oi is None:
            continue                    # sans OI la ligne n'a pas d'objet
        try:
            row = {"book": book, "oi": float(oi),
                   "funding": None if fund is None else float(fund)}
        except (TypeError, ValueError):
            continue
        out.append(row)
    return out


def path_for(book: str, data_dir: Path) -> Path:
    return data_dir / f"hlpos_{book.replace(':', '-')}.jsonl"


def append(book: str, row: dict, ts: int, data_dir: Path) -> bool:
    """Une ligne, horodatée sur le pas de 5 minutes. False si ce pas est
    déjà écrit — un `--once` rejoué ne doit pas dupliquer un instant."""
    bucket = (ts // SPAN) * SPAN
    p = path_for(book, data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        # LE LECTEUR ET L'ÉCRIVAIN DOIVENT TOLÉRER LA MÊME CORRUPTION.
        # `load` ignore explicitement une ligne tronquée — le cas qu'une
        # panne en plein write produit. Ici, `json.loads` était nu : UNE
        # ligne déchirée faisait planter tous les appends suivants, et la
        # collecte, que ce module déclare lui-même irrattrapable, se
        # serait arrêtée jusqu'à une chirurgie manuelle du fichier
        # (constat [Q1] du gate).
        for line in reversed(p.read_text(encoding="utf-8").splitlines()[-4:]):
            if not line.strip():
                continue
            try:
                seen = json.loads(line)
            except ValueError:
                continue
            if seen.get("t") == bucket:
                return False
    with p.open("a", encoding="utf-8") as fh:
        # ET LA LIGNE DÉCHIRÉE N'EMPORTE PAS LA SUIVANTE. Une panne en
        # plein write laisse un fragment SANS retour à la ligne : y
        # ajouter à la suite fabrique une ligne unique et illisible, donc
        # DEUX enregistrements perdus au lieu d'un. Tolérer la corruption
        # à la lecture ne suffit pas — il faut cesser de la propager.
        if p.stat().st_size and not p.read_bytes().endswith(b"\n"):
            fh.write("\n")
        fh.write(json.dumps({"t": bucket, "oi_btc": row["oi"],
                             "funding": row.get("funding")},
                            sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    return True


def load(book: str, data_dir: Path) -> list:
    p = path_for(book, data_dir)
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue                # une ligne tronquée n'invalide pas le reste
    return sorted(rows, key=lambda r: r["t"])


def usable_window(rows: list, now_ts: int, span_s: int) -> list:
    """La fenêtre la plus récente SANS trou, ou [].

    REFUSER PLUTÔT QU'INTERPOLER. `_flow_fn` lit `past_oi[-1]` contre
    `past_oi[-13]` : si le 13e point en arrière est en réalité à une
    heure et non à une heure moins cinq, la variation calculée est
    fabriquée — et rien dans la donnée ne le dirait.
    """
    recent = [r for r in rows if r["t"] >= now_ts - span_s]
    if len(recent) < 2:
        return recent
    keep = [recent[-1]]
    for prev, cur in zip(reversed(recent[:-1]), reversed(recent[1:])):
        if cur["t"] - prev["t"] > MAX_GAP_STEPS * SPAN:
            break
        keep.append(prev)
    return list(reversed(keep))


def prune(book: str, before_ts: int, data_dir: Path) -> int:
    """Coupe les lignes trop vieilles. Écriture ATOMIQUE : un journal
    tronqué par une panne au milieu d'une réécriture serait pire que
    pas de rétention du tout."""
    rows = [r for r in load(book, data_dir) if r["t"] >= before_ts]
    p = path_for(book, data_dir)
    if not p.exists():
        return 0
    tmp = tempfile.NamedTemporaryFile(mode="wt", delete=False,
                                      dir=str(p.parent), encoding="utf-8")
    with tmp as out:
        for r in rows:
            out.write(json.dumps(r, sort_keys=True) + "\n")
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp.name, p)
    return len(rows)


#: Points contigus dont `_flow_fn` a besoin pour calculer une variation
#: d'OI (il lit `past_oi[-1]` contre `past_oi[-13]`). En dessous, l'axe
#: n'existe pas — et il ne doit surtout pas se lire comme « pas de
#: crowding ».
NEED_STEPS = 13


def is_usable(rows: list, now_ts: int, need: int = NEED_STEPS) -> bool:
    """La série porte-t-elle assez de points CONTIGUS pour qu'un
    détecteur en tire une variation ?

    LE DRAPEAU QUE LE SIÈGE A DEMANDÉ. `usable_window` tronque une
    fenêtre trouée — correct, mais SILENCIEUX : une série ramenée à
    trois points laisse `_flow_fn` ne rien calculer, et un axe non
    calculé se lit exactement comme un axe calculé à zéro. C'est
    l'inversion faux-négatif R-05, revenue par la petite porte du
    correctif censé la fermer.

    Le scan lit ce booléen et SAUTE la famille, en la comptant.
    """
    return len(usable_window(rows, now_ts, need * SPAN * 2)) >= need
