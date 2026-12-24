#!/usr/bin/env python3
"""SPOTTING'S DAY COUNTERS, ONE RUN — epic-spotting-notifications, S3 (« Quiet at the limits ») — AND THE SCAN'S MESSAGES.

    OI_NETWORK=mainnet OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… \\
        python scripts/machine/spotting_counters.py

Run every 5 minutes by `openinterests-spotting-counters.timer`. Reads the day counters of every checked account (story 7.4, `live.checked`: the followed one while the 1h switch is off)
when a limit is set on its Portfolio › Risk (its positions on every dex it trades, its fills since 00:00 UTC when they
moved, its funding hourly), as the background reader « spotting-counters » within the background readers' one ceiling,
and writes one line per read. On Mainnet it sends the quiet notice, once a day, when a read found a limit reached — the
only sender of it. On Testnet it reads and writes, with no Telegram call. Places no order, writes no draft.

On Mainnet it also sends what the hourly scan wrote for Telegram (`spotting.ring`, framing 109-spotting), to the accounts
that receive the hourly alerts, under the same switch: first to those without a limit, whose message waits for no read;
after the counters to the others, on that read. Neither work's failure costs the other its own.
Exit 0 on a run, 1 when it failed or Mainnet cannot send, 2 when refused."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402

#: THE SERVED PRODUCT'S ADDRESS OF EACH NETWORK (`spotting.py`'s ORIGINS); `OI_PUBLIC_ORIGIN` first
ORIGINS = {"mainnet": "https://app.openinterests.trade", "testnet": "https://testnet.openinterests.trade"}
#: THE SCAN'S MESSAGES TAKE THIS LONG AT MOST, BEFORE THE COUNTERS AND AFTER THEM, one of Telegram's own timeouts and a little:
#: the unit gives both passes their time beside the counters' 240 seconds (TimeoutStartSec=290); what is left goes at the next run
RINGS_S = 25


def main(environ=None, *, clock=time.time, sleep=time.sleep, call=None, reads=None) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
        from openinterests.execution import network
        net = network.current(environ)
    except Exception as exc:                            # noqa: BLE001 — refused: a key, a root or a network missing
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = environ["OI_MOMENTUM_DIR"]
    from openinterests.account import files as account_files
    from openinterests.spotting import limits as lm, live as lv, send as sd
    operator = sd.operator(root, environ, net)
    #: THE S1 CHAT IN USE, WRITTEN FOR THE CARD (story 7.4): never the chat itself
    lm.note_followed(root, operator, s1=sd.uses_s1(root, operator, environ, net))
    #: S4 (SP-REQ-61): EVERY ACCOUNT WITH A LIMIT IN FORCE OR WAITING, the followed one first; each its own read, its
    #: own notice to its own chat (AD-10, AD-14), none while its alerts are off; one runs-log line each
    try:
        others = [p.name for p in account_files.accounts_with_data(root, net)]
    except OSError:
        others = []
    #: THE ACCOUNTS THE HOURLY RUN CHECKS, NO OTHER (`live.checked`, AD-4; adversarial review of 9a11eb6b, 1): while
    #: the 1h serving switch is off, the followed account alone — never a read nor a notice for alerts not received
    addresses = [a for a in dict.fromkeys([operator, *others]) if a and (a == operator or lv.checked(root, a))]

    def rings(limited: bool) -> int:
        return _rings(root, net, environ, addresses, operator, limited=limited, clock=clock, sleep=sleep, call=call)
    code, failed = 0, rings(False)
    try:
        code = _counters(root, net, environ, addresses, operator, clock=clock, sleep=sleep, call=call, reads=reads)
    finally:
        failed = max(failed, rings(True))
    return max(code, failed)


def _rings(root, net: str, environ, addresses: list, operator, *, limited: bool, clock, sleep, call) -> int:
    """THE SCAN'S MESSAGES, to the accounts with a limit or to those without: 1 when one could not be sent for a reason of
    ours. Never raises. Testnet sends nothing."""
    if net != "mainnet":
        return 0
    due = []
    try:
        from openinterests.account import files as account_files
        from openinterests.spotting import limits as lm, link, quiet as qt, ring, ring_send, send as sd, store

        def now():
            return int(clock() * 1000)
        t0, failed = now(), []
        token, base = environ.get(sd.TOKEN_ENV), environ.get("OI_PUBLIC_ORIGIN") or ORIGINS[net]
        if not store.rings_in(root, t0 - ring.DAY, t0 + 1):
            return 0
        due = [ring_send.named(m) for m in store.rings_in(root, t0 - ring.WINDOW_MS, t0 + 1)]
        if not token:
            if not due:
                return 0
            raise RuntimeError(f"{sd.TOKEN_ENV} missing")
        accounts, chats = [], []
        for address in addresses:
            try:
                folder = account_files.account_root(root, address, net)
                chat = sd.chat_of(root, address, environ, net)
                if chat is None:
                    continue
                #: EVERY ACCOUNT'S CHAT, those of the other pass and those whose alerts are now off too: a message goes to a
                #: chat once, however many accounts are linked to it
                chats.append((folder, chat))
                doc = lm.profile_doc(folder)
                if qt.watched(folder, t0) == limited and link.on(doc, followed=address == operator):
                    accounts.append((folder, chat, link.since(doc)))
            except Exception as exc:                    # noqa: BLE001 — one account never costs the others theirs
                if due:
                    failed.append(f"{', '.join(due)}: {type(exc).__name__}: {exc}"[:300])
        out, more = ring_send.run(root, accounts, chats, token=token, base=base, now=now, call=call or sd.call,
                                  sleep=sleep, until_ms=t0 + RINGS_S * 1000)
        for x in out:
            if x["fate"] != sd.SENDING:
                print(f"spotting ring {x['coin']}: {x['fate']}{' ' + str(x['reason']) if x['reason'] else ''}", flush=True)
        failed += more
    except Exception as exc:                            # noqa: BLE001 — the counters keep their run
        failed = [f"{', '.join(due) or 'its file not read'}: {type(exc).__name__}: {exc}"[:300]]
    for words in failed:
        print(f"the scan's message for Telegram not sent, {words}", file=sys.stderr)
    return 1 if failed else 0


def _counters(root, net: str, environ, addresses: list, operator, *, clock, sleep, call, reads) -> int:
    """THE DAY COUNTERS AND THE QUIET NOTICE."""
    from openinterests.account import files as account_files
    from openinterests.spotting import counters as ct, limits as lm, link, quiet as qt, send as sd
    now_ms = int(clock() * 1000)
    info, mark_00, measures = (reads or ct.hyperliquid)(root, net, clock=clock, sleep=sleep)
    token = environ.get(sd.TOKEN_ENV)
    sending = net == "mainnet"
    code = 0
    for address in addresses or [None]:
        line = {"t_ms": now_ms, "net": net}
        folder = account_files.account_root(root, address, net) if address else None
        doc = lm.profile_doc(folder) if folder is not None else {}
        on = link.on(doc, followed=address == operator)
        chat = sd.chat_of(root, address, environ, net) if address and on else None
        try:
            line.update(qt.run(root, address=address, account_dir=folder, now_ms=now_ms,
                               read=lambda d, a: ct.read(d, a, now_ms=int(clock() * 1000), info=info, mark_00=mark_00),
                               chat=chat if sending else None, token=token if sending else None,
                               call=call or sd.call, sleep=sleep, now=lambda: int(clock() * 1000)))
            if sending and not token and not line.get("skipped"):
                line["sending"] = "not configured"
        except BaseException as exc:
            line["failed"] = f"{type(exc).__name__}: {exc}"[:300]
            raise
        finally:
            line.update(measures())
            line["duration_s"] = round(clock() - now_ms / 1000, 1)
            #: AN ACCOUNT WITHOUT A LIMIT LEAVES NO LINE, the followed one excepted (its line as before)
            if line.get("skipped") != "no limit" or address == operator or not addresses:
                qt.note_run(root, line)
        print(f"spotting counters {(address or '-')[:10]}: "
              f"{line.get('skipped') or ('read ok' if line.get('ok') else 'read failed')}"
              f"{' · reached ' + str(line['reached']) if line.get('reached') else ''}"
              f"{' · notice ' + line['notice'] if line.get('notice') else ''}; weight {line.get('weight')}, "
              f"waited {line.get('waited_s')} s", flush=True)
        if line.get("why"):
            print(line["why"], file=sys.stderr)
        if line.get("sending") == "not configured":
            code = 1
    if code:
        print(f"Mainnet cannot send the quiet notice: {sd.TOKEN_ENV} missing", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
