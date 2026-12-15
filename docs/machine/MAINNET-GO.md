# Mainnet trading — the GO and how it is checked (2026-11-22)

Capital contract, R8, point 2: « Le Mainnet n'est servi qu'après le GO d'ouverture de Vincent, nommant le commit et le
nom. » Vincent, 2026-11-22: « Un seul mécanisme, mais deux portées distinctes : mon essai privé, limité au compte et aux
bornes de mon futur GO, puis l'ouverture sur un GO distinct. Le mot de passe ne doit pas être la seule restriction de
l'essai privé. Le code doit vérifier la version réellement installée et ne pas pouvoir modifier sa propre
autorisation. » This document says how the code does it. It authorises nothing: writing a GO is a gesture done only
after Vincent's own words; since 2026-11-29 the GO's `commit` field alone follows the release the agent installs
(below, « Replacing the release served »).

## What the code checks (`src/openinterests/orders/mainnet_go.py`, `orders/relay.py`)

**At start** (`OI_TRADING=mainnet`, the decisions service and the signer's page):
- **the release installed**: `/srv/openinterests-mainnet/releases/<commit>/.release.json`, written by root at the
  release's build (`deploy/mainnet-env.sh prepare`), names the commit and every file of `src/`, `scripts/` and the
  release's own `.venv/` (its libraries, installed without bytecode) by its git blob id. Every listed file must have its
  id; no file of those trees may be unlisted; none may be a link out of the release (but the venv's interpreter, a link
  to the system's Python, itself root's and read-only); no bytecode cache may be there; and every file and folder of
  them, the manifest, the release and every folder above it up to `/` must be root's and not writable by the service —
  else no start. Root stays trusted: what root writes is Vincent's word or nothing;
- **no GO is asked to start** (Vincent's objection to #1490): a GO ended or removed must not keep a restarted service
  from closing a position. Without a GO in force, nothing enables trading and nothing enters (below).

**At every request that enables trading or adds exposure** (« Enable trading », its registration and approval, « Place
order », « Modify order » of a resting limit — at the press, again when the signer fetches the step, again at its
relay): the GO read again, and the step's own value held to the GO's bound. Removed, past its window or not naming the account: refused, said (« Trading is not
open. », « Trading is not open for this account. »). Exits, reads and « Disable trading » are never refused by it — a
position is always closed. A bound, when the GO names one, applies to every entry's value (« Above $N an order »);
in either scope it is optional (Vincent, 2026-12-11: « j'ai pas besoin de limite, de borne de valeur [...] Tout ce
que je veux, c'est juste qu'il y ait un gatekeeping sur l'enable trading »).

## The GO file

`/etc/openinterests-mainnet/go.json`, **root's, mode 0644 or stricter, its folder root's** — the service checks that
neither the file nor its folder is writable by it, and refuses one that is not root's. Nothing in this repository
writes it but `deploy/mainnet-swap.sh`, which rewrites its `commit` field alone (below; `tests/test_mainnet_go.py`).

**Vincent's private trial** (`scope: trial`; the accounts allowed to enable trading and enter; a bound per order
optional):

```json
{"scope": "trial", "network": "mainnet", "commit": "<the qualified commit, 40 hex>",
 "origin": "https://app.openinterests.trade",
 "not_before": "2026-11-27T08:00:00Z", "not_after": "2026-11-27T12:00:00Z",
 "accounts": ["0x<Vincent's account>"], "max_order_usd": "<his bound per order>"}
```

**The opening** (`scope: opening`, a GO of its own; no account named; a bound per order optional):

```json
{"scope": "opening", "network": "mainnet", "commit": "<the same commit>", "origin": "https://app.openinterests.trade",
 "not_before": "…Z", "not_after": "…Z"}
```

Any field missing, another value, another commit or name, a window not holding now: no trading.

## Turning it on and off — Vincent's gestures, after his words

1. The GO file above, written by root, its fields copied from Vincent's GO.
2. `/etc/openinterests-mainnet/trading.env` (`OI_TRADING=mainnet`), which starts the signer's unit
   (`deploy/mainnet/units.py`) — written by nothing in this repository but the swap below, from its own copy.
3. To stop new entries at once: remove the GO file (or let its window end). Exits keep working, a restart included.
4. To stop the service itself (no exit by our pages either, the app of Hyperliquid remaining): remove `trading.env`.

**Replacing the release served under a GO in force — the agent's gesture** (Vincent, 2026-11-28: « Avance en autonomie
jusqu'à la livraison du chantier. Nous avions revu les process pour que je ne sois pas sollicité à chaque go »; asked on
2026-11-29 « le champ commit du GO suit-il la version prouvée que j'installe ? », he answered « Oui »).
`deploy/mainnet-swap.sh <sha>`, for a commit of `main` whose proof is recorded on the machine: the full proof green
(which refuses a commit that is not on `main`), or, when no path of the diff from the release served is a capital
path (`deploy/capital-paths.txt`), the local record of its tree that `scripts/deliver.py` writes for a merge commit
of `main`, its full proof run after (the lighter circuit, 2026-12-15; `scripts/mainnet_guard.py` asks Vincent before a swap to a
commit outside `main`). Since then the GO's `commit` names the release served, carried by the
agent — no longer a commit Vincent named. The last written in the GO on his word is 041e683f (the opening); the last he
named in a GO of his is 195d20ea (« Go », 2026-11-28), never served, 1184537c replacing it after its fix. What stays his: writing a
GO, its scope, window and origin, and opening or closing trading as a decision. The capital contract (R8, point 2)
describes the opening GO; this reading of it is Vincent's of 2026-11-29.

The swap starts only if the GO holds now for the release served (network mainnet, that commit, a scope and an origin,
inside its window) and `trading.env` is there; one swap at a time, never for the release already served. It copies both
files, closes trading, replaces, then — only if the GO is still byte for byte the copy, so a GO Vincent removed or
changed meanwhile is never restored — rewrites its `commit` field alone to the release served, puts `trading.env` back
from its copy, reopens, checks each unit. A replace refused reopens on the previous release; Mainnet no longer served, a
replace ended otherwise, or a release not answering: trading stays closed. A limit: for the 4 to 5 minutes of a swap,
positions are not closed or changed from our pages (Hyperliquid's app remains); accepted by Vincent on 2026-11-29.
A swap that ends with trading left closed (exits 3 and 4) keeps it so until Vincent reopens: told to him at once. To
stop trading while a swap runs, remove the GO file: the swap sees it and does not reopen (removing `trading.env`
then is not seen — the swap has already removed it).

**No password in front of the Mainnet app, at any moment** (beta mandate, amendment 3.7, Vincent 2026-11-24: « il ne
doit jamais y avoir de mot de passe pour accéder à l'app mainnet »). The app at `https://app.openinterests.trade` reads
without one as soon as its name points at the machine; what keeps trading closed is the GO above, read at every entry,
never a door — and making the app readable widens neither the trial's GO nor the opening's. Exits are never refused.
