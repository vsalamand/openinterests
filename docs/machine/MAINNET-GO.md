# Mainnet trading — the GO and how it is checked (2026-11-22)

Capital contract, R7, point 2: « Le Mainnet n'est servi qu'après le GO d'ouverture de Vincent, nommant le commit et le
nom. » Vincent, 2026-11-22: « Un seul mécanisme, mais deux portées distinctes : mon essai privé, limité au compte et aux
bornes de mon futur GO, puis l'ouverture sur un GO distinct. Le mot de passe ne doit pas être la seule restriction de
l'essai privé. Le code doit vérifier la version réellement installée et ne pas pouvoir modifier sa propre
autorisation. » This document says how the code does it. It authorises nothing: writing the files below is a gesture
done only after Vincent's own words, each time.

## What the code checks (`src/openinterests/orders/mainnet_go.py`, `orders/relay.py`)

**At start** (`OI_TRADING=mainnet`, the decisions service and the signer's page):
- **the release installed**: `/srv/openinterests-mainnet/releases/<commit>/.release.json`, written by root at the
  release's build (`deploy/mainnet-env.sh prepare`), names the commit and every file of `src/` and `scripts/` by its git
  blob id. Every listed file must have its id, no file of those trees may be unlisted, and the tree and its manifest
  must be root's and not writable by the service — else no start;
- **the GO in force**: below — else no start.

**At every request that enables trading or enters** (« Enable trading », its registration and approval, « Place
order »): the GO read again. Removed, past its window or not naming the account: refused, said (« Trading is not
open. », « Trading is not open for this account. »). Exits, reads and « Disable trading » are never refused by it — a
position is always closed. The trial's bound applies to every entry's value (« Above $N an order »).

## The GO file

`/etc/openinterests-mainnet/go.json`, **root's, mode 0644 or stricter, its folder root's** — the service checks that
neither the file nor its folder is writable by it, and refuses one that is not root's. Nothing in this repository
writes it (`tests/test_mainnet_go.py`).

**Vincent's private trial** (`scope: trial`):

```json
{"scope": "trial", "network": "mainnet", "commit": "<the qualified commit, 40 hex>",
 "origin": "https://openinterests.trade",
 "not_before": "2026-11-27T08:00:00Z", "not_after": "2026-11-27T12:00:00Z",
 "accounts": ["0x<Vincent's account>"], "max_order_usd": "<his bound per order>"}
```

**The opening** (`scope: opening`, a GO of its own; no account named; a bound per order optional):

```json
{"scope": "opening", "network": "mainnet", "commit": "<the same commit>", "origin": "https://openinterests.trade",
 "not_before": "…Z", "not_after": "…Z"}
```

Any field missing, another value, another commit or name, a window not holding now: no trading.

## Turning it on and off — Vincent's gestures, after his words

1. The GO file above, written by root, its fields copied from Vincent's GO.
2. `/etc/openinterests-mainnet/trading.env` (`OI_TRADING=mainnet`), which starts the signer's unit
   (`deploy/mainnet/units.py`) — written by nothing in this repository either.
3. To stop new entries at once: remove the GO file (or let its window end). Exits keep working.

The gate's password stays in front of the site until the opening's own change of `deploy/`.
