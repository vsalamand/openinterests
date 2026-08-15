"""LES SETUPS TUÉS FAUTE DE DONNÉE — journalisés, jamais scorés.

PHASE 1.1 du plan (docs/PLAN-FINIR.md), demandée par le siège CTO dans
les quatre voix du comex du 2026-08-15.

LE DÉFAUT QUE ÇA FERME
----------------------
`axis_gate` tue un setup quand la donnée qui permettrait de le juger
manque — flux taker absent, série OI ou funding vide. Jusqu'ici il ne
laissait qu'un compteur dans un dict imprimé en JSON dans `cron.log`.
Conséquence, formulée par le CTO : **« pas d'alpha » et « pas de
données » sont indiscernables**. Un compteur dans un log n'est pas un
journal — il ne se corrèle ni par actif, ni par famille, ni par régime,
et il disparaît à la rotation.

ChatGPT, sur la forme exacte : *« il faut un type SÉPARÉ,
`dropped_axis_gate`, avec `missing_axes`, `reason`, timestamp, et
exclusion explicite des métriques R. Une simple ligne de comptage est
trop pauvre (pas d'audit, pas de corrélation par symbole/régime). »*

CE QUE CE N'EST PAS, ET POURQUOI C'EST LA MOITIÉ DE LA DÉCISION
---------------------------------------------------------------
Ce n'est **pas une carte**. Trois voix sur quatre ont refusé la carte
`raw` à axes `None` que la quatrième proposait, pour la même raison :
elle contaminerait les dénominateurs et le résolveur. Un setup qu'on ne
peut PAS juger n'a ni score, ni R, ni résolution — lui donner la forme
d'une carte le ferait entrer dans des populations où il n'a rien à
faire, silencieusement.

D'où la garantie structurelle : ces lignes vivent dans **leur propre
fichier**, ne portent **aucun champ `r`**, et ne sont lues par aucun
calcul de R. Le seul lien avec la mesure est celui qui manquait — savoir
combien de candidats n'ont jamais atteint l'étape de jugement, et
pourquoi.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

#: Le journal, à côté des autres. Son propre fichier : un enregistrement
#: qui ne peut pas porter de R ne doit pas partager un fichier avec ceux
#: qui en portent, sinon un `load_rows` distrait les mélange un jour.
FILENAME = "dropped_axis_gate.jsonl"

#: Les clés qu'une ligne porte TOUJOURS. Une raison sans son actif ni sa
#: famille répond « combien » et jamais « où » — et « où » est la seule
#: question qui rende la perte réparable.
REQUIRED = ("ts", "asset", "family", "reason")

#: Le champ interdit, asserté plutôt que commenté. Un jour quelqu'un
#: voudra « juste ajouter le R pour voir » ; ce jour-là, le test tombe.
FORBIDDEN = ("r", "mfe_r", "mae_r", "status", "arm")


def path_for(data_dir) -> Path:
    return Path(data_dir) / FILENAME


def record(data_dir, *, ts: int, asset: str, family: str, reason: str,
           direction: "str | None" = None,
           missing_axes: "list | None" = None) -> "dict | None":
    """Écrit une ligne et la rend — ou **None si l'écriture a échoué**.

    Best-effort au sens strict : un journal qui ne peut pas s'écrire ne
    doit jamais tuer un scan — la donnée manquait déjà, perdre en plus le
    scan serait la double peine. L'échec ne se propage donc pas.

    MAIS IL SE REMONTE. La première version imprimait une ligne et
    rendait la `row` quand même : l'appelant ne pouvait pas savoir si
    l'écriture avait eu lieu, et le seul témoin était un `print` que
    rien n'agrège — *« le journal qui existe précisément pour ne plus
    confondre pas d'alpha et pas de données peut lui-même échouer en
    silence »* (constat [Q1/Q3] du gate QA). Le retour `None` est ce que
    le scan compte, et ce compte part dans le résumé.
    """
    row = {"ts": int(ts), "asset": asset, "family": family,
           "reason": reason}
    if direction is not None:
        row["direction"] = direction
    if missing_axes:
        row["missing_axes"] = sorted(missing_axes)
    line = json.dumps(row, sort_keys=True) + "\n"
    p = path_for(data_dir)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())
    except OSError as e:      # noqa: BLE001 — jamais bloquant
        print(f"dropped_axis_gate non journalisé ({type(e).__name__}: {e})")
        return None
    return row


def load(data_dir) -> list:
    """Les lignes, tolérantes à une dernière ligne tronquée (un scan tué
    en plein `write` ne doit pas rendre tout le journal illisible)."""
    p = path_for(data_dir)
    if not p.exists():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not ln.strip():
            continue
        try:
            out.append(json.loads(ln))
        except ValueError:
            continue
    return out


def census(data_dir, *, since_ts: "int | None" = None) -> dict:
    """{(asset, family, reason): n} — ce qui n'a jamais été jugé.

    Le dénominateur manquant : à côté des cartes émises, il dit combien
    de candidats sont morts avant l'étape de jugement, et où. Sans lui,
    un détecteur qui ne trouve rien et un détecteur dont la donnée est
    tombée rendent le même silence.
    """
    out: dict = {}
    for row in load(data_dir):
        if since_ts is not None and (row.get("ts") or 0) < since_ts:
            continue
        key = (row.get("asset"), row.get("family"), row.get("reason"))
        out[key] = out.get(key, 0) + 1
    return out
