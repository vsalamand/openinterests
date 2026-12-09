"""THE WATCHLIST (framing 90, lot 2; Vincent, 2026-12-09: « quand j'arrive sur une page asset, je vais pouvoir avoir un
petit bouton étoile […] ce qui permet de la retrouver facilement, directement dans la page home »; mock-ups validated:
« OK, pour moi, c'est bon, je valide les maquettes »).

The assets an account starred, in the order it starred them, kept in its own `profile.json` (`watchlist`, beside
Markets' setting) — so the same list on a phone and a computer, one list per network as every account file. Nothing
else reads it than the Home and the star: no order, card or strategy.

- One writer at a time (`profile.locked`); a change built on a version that is no longer the one kept is refused
  (`columns.Stale`), the list kept returned — never a list overwritten by another page or device.
- A visitor has no list: the routes are an account's own (`request.OWN`, 401 for nobody), its folder the one the request
  names (`files.mine`) — never another account's.
- A list that no longer reads is set aside (`watchlist_unreadable`), never overwritten silently."""
from __future__ import annotations

from openinterests.app.columns import Stale

KEY = "watchlist"
#: AT MOST THIS MANY STARRED ASSETS: a list, not a second Markets
MAX = 100


def _clean(x) -> list:
    """The list as kept: names of markets, each once, `MAX` at most; anything else refused (ValueError)."""
    if not isinstance(x, list) or len(x) > MAX:
        raise ValueError("a list of markets")
    out = []
    for c in x:
        if not isinstance(c, str) or not c or len(c) > 40:
            raise ValueError("a market's name")
        if c not in out:
            out.append(c)
    return out


def _read(doc: dict) -> tuple:
    """`(coins, version)` of the list kept in a profile; `([], None)` when there is none."""
    w = doc.get(KEY)
    if not isinstance(w, dict):
        return [], None
    return _clean(w.get("coins") or []), w.get("set_at_ms")


def load(root) -> dict:
    """THE ACCOUNT'S LIST: `{"coins": [...], "v": <version or None>}`; one that no longer reads, empty."""
    from openinterests.account import profile
    try:
        coins, v = _read(profile._doc(root) or {})
    except (ValueError, TypeError, AttributeError):
        coins, v = [], None
    return {"coins": coins, "v": v}


def period(root) -> str:
    """THE WATCHLIST'S PERIOD AS KEPT (`set_tf`), 24h until chosen or when it no longer reads."""
    from openinterests.account import profile
    try:
        return _tf(profile._doc(root) or {})
    except (ValueError, TypeError, AttributeError, OSError):
        return DEFAULT_TF


#: THE WATCHLIST'S OWN PERIOD (framing 90, lot 4; Vincent, 2026-12-09: « je pense qu'il en faut un pour chacun. Pour
#: Watchlist et un pour Market »): one of Markets' four, kept with the list — 24h until chosen
TIMEFRAMES = ("1h", "4h", "24h", "7d")
DEFAULT_TF = "24h"


def _tf(doc) -> str:
    w = doc.get(KEY) if isinstance(doc, dict) else None
    tf = w.get("tf") if isinstance(w, dict) else None
    return tf if tf in TIMEFRAMES else DEFAULT_TF


def set_tf(root, tf: str) -> dict:
    """THE WATCHLIST'S PERIOD CHOSEN (the Home's menu): written beside the list under the profile's lock, the list and its
    version untouched — a period is no change of the list, a star built on it is never refused for it; a profile that is
    not read, refused (OSError), nothing written."""
    from openinterests.account import profile
    if tf not in TIMEFRAMES:
        raise ValueError("a period: " + ", ".join(TIMEFRAMES))
    with profile.locked(root):
        whole = _whole(root)
        kept = whole.get(KEY) if isinstance(whole.get(KEY), dict) else {"coins": []}
        if kept.get("tf") != tf:
            profile._atomic(profile.profile_path(root), {**whole, KEY: {**kept, "tf": tf}})
    return {**load(root), "tf": period(root)}


def _whole(root) -> dict:
    """THE PROFILE AS WRITTEN, TO WRITE OVER IT (adversarial review of 7c1d3e70, finding A): none is `{}`; one that exists
    and is not read (a read that failed, a file that is not JSON) is refused (OSError), never written over — the star
    alone written over the capital, the risk, the drawdown and Markets. Only the star's path: `profile.update` and
    Markets' `_write_locked` still write over a file that does not read (their callers know no refusal, and a broken file
    would then block the capital for good)."""
    import json
    from openinterests.account import profile
    try:
        text = profile.profile_path(root).read_text()
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise OSError("the Profile is not read") from exc
    try:
        doc = json.loads(text)
    except ValueError as exc:
        raise OSError("the Profile is not read") from exc
    if not isinstance(doc, dict):
        raise OSError("the Profile is not read")
    return doc


def star(root, coin: str, on: bool, *, base, at_ms: int) -> dict:
    """`coin` starred (`on`) or not, the rest of the list as kept: refused (`Stale`) when built on a version (`base`) that
    is not the one kept; a star already as asked changes nothing; a profile that is not read, refused (OSError), nothing
    written. The list as written."""
    from openinterests.account import profile
    if not isinstance(coin, str) or not coin or len(coin) > 40:
        raise ValueError("a market's name")
    with profile.locked(root):
        whole = _whole(root)
        try:
            coins, kept = _read(whole)
        except (ValueError, TypeError, AttributeError):
            coins, kept = [], None
            whole = {**whole, f"{KEY}_unreadable": whole.get(KEY)}
        if kept is not None and base != kept:
            raise Stale("changed elsewhere")
        if (coin in coins) == bool(on):
            return {"coins": coins, "v": kept}
        coins = [c for c in coins if c != coin] + ([coin] if on else [])
        if len(coins) > MAX:
            raise ValueError(f"{MAX} assets at most")
        #: A VERSION ALWAYS NEWER than the one kept, two saves in the same millisecond included
        v = max(int(at_ms), int(kept or 0) + 1)
        #: ITS PERIOD KEPT (the Home's menu, `set_tf`): a star never resets it
        tf = _tf(whole)
        profile._atomic(profile.profile_path(root), {**whole, KEY: {"coins": coins, "set_at_ms": v,
                                                                     **({"tf": tf} if tf != DEFAULT_TF else {})}})
    return {"coins": coins, "v": v}
