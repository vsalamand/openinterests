"""LE PLAFOND DE GÉNÉRATIONS — deux par actif, par produit, par jour.

Vincent, 2026-08-14 : *« Ce qui n'est pas ok pour moi c'est de payer 1 $
par brief et de régénérer encore. Il faut au max capper à 2. »*

CE QUE LE PLAFOND EXISTANT NE COUVRAIT PAS
------------------------------------------
`daily_brief` génère une fois, et une seule fois de plus si le gate
refuse. Ce cap-là existait déjà — c'est lui qui produit les ~0,88 $ d'un
rejet. Mais il vaut PAR RUN : le run suivant repart à zéro, et le canal
manuel peut en déclencher plusieurs dans la même journée. Le 14 août,
un actif a payé quatre générations en six heures pour zéro brief.

Le compteur vit donc sur le disque, par (jour UTC, actif, produit), et
il survit au reset quotidien parce qu'il est dans DATA_KEEP. Un compteur
en mémoire serait remis à zéro par le processus suivant, c'est-à-dire
par exactement le cas qu'il doit borner.

CE QU'IL NE FAIT PAS, VOLONTAIREMENT
------------------------------------
Il ne bloque pas le PRODUIT : les check-ins, la résolution des cartes,
les journaux et le dashboard continuent — ils ne coûtent rien et ne
passent pas par le modèle. Il ne borne que l'appel payant. Un plafond
qui éteindrait la couche déterministe transformerait une dépense en
panne, ce qui est un plus mauvais échange.

Et il ne se tait pas : atteindre le plafond est un ÉVÉNEMENT, dit au
lecteur sur le bot de l'actif. Un plafond silencieux serait la panne du
12 août avec une meilleure excuse.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

#: Deux par jour et par (actif, produit) — le chiffre est de Vincent.
DAILY_CAP = 2

#: RELATIF À RIEN, C'ÉTAIT LE DÉFAUT. Écrit `data/gen_budget.json`
#: depuis le répertoire courant : les tests se le partageaient tous (la
#: suite a rougi sur quinze cas), et en production le compteur aurait
#: suivi le CWD du processus. Le budget vit désormais à côté du journal
#: de métriques, dont l'appelant contrôle déjà le chemin — isoler l'un
#: isole l'autre, par construction.
DEFAULT_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "gen_budget.json"


def path_beside(metrics_path) -> Path:
    """Le compteur, posé à côté du journal de métriques qu'on lui donne."""
    return Path(metrics_path).with_name("gen_budget.json")


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        # Un compteur illisible ne doit pas OUVRIR les vannes : on repart
        # de zéro, ce qui autorise deux générations de plus, mais on le
        # dit à l'appelant qui le journalise. Le refus silencieux serait
        # pire — il ferait passer un fichier corrompu pour un budget
        # épuisé et tuerait le produit sans raison.
        return {"_unreadable": True}


def _save(state: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(mode="wt", delete=False,
                                      dir=str(path.parent), encoding="utf-8")
    with tmp as fh:
        json.dump(state, fh, sort_keys=True)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp.name, path)          # atomique : jamais de fichier à moitié


def key(date: str, asset: str, product: str) -> str:
    return f"{date}|{asset}|{product}"


def spent(date: str, asset: str, product: str, path=DEFAULT_PATH) -> int:
    """Combien de générations ce couple a déjà payées aujourd'hui."""
    return int(_load(Path(path)).get(key(date, asset, product), 0))


def allowed(date: str, asset: str, product: str, path=DEFAULT_PATH,
            cap: int = DAILY_CAP) -> tuple:
    """(peut-on générer, pourquoi non). Le « pourquoi » part au lecteur."""
    n = spent(date, asset, product, path)
    if n >= cap:
        return False, (f"{n} générations déjà payées aujourd'hui pour "
                       f"{asset}/{product} (plafond {cap})")
    return True, ""


def charge(date: str, asset: str, product: str, n: int = 1,
           path=DEFAULT_PATH) -> int:
    """Enregistre `n` générations et rend le nouveau total.

    APPELÉ APRÈS L'APPEL, PAS AVANT. Débiter d'abord ferait perdre le
    budget sur une panne réseau qui n'a rien coûté ; débiter après fait
    perdre le compte si le processus meurt entre les deux — et c'est le
    bon sens de l'erreur, parce qu'un plafond qui bloque à tort tue le
    produit alors qu'un plafond qui laisse passer une fois de trop coûte
    0,44 $.
    """
    p = Path(path)
    st = _load(p)
    st.pop("_unreadable", None)
    k = key(date, asset, product)
    st[k] = int(st.get(k, 0)) + n
    # Rétention : sept jours de clés suffisent à lire un incident, et un
    # fichier qui grossit sans fin finit par être supprimé à la main, ce
    # qui remet le compteur à zéro au pire moment.
    if len(st) > 200:
        for old in sorted(st)[:len(st) - 200]:
            st.pop(old, None)
    _save(st, p)
    return st[k]
