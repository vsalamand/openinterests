#!/usr/bin/env python3
"""SPOTTING'S DAY COUNTERS, ONE RUN — epic-spotting-notifications, S3 (« Quiet at the limits »).

    OI_NETWORK=mainnet OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… \\
        python scripts/machine/spotting_counters.py

Run every 5 minutes by `openinterests-spotting-counters.timer`. Reads the day counters of every checked account (story 7.4, `live.checked`: the followed one while the 1h switch is off)
when a limit is set on its Portfolio › Risk (its positions on every dex it trades, its fills since 00:00 UTC when they
moved, its funding hourly), as the background reader « spotting-counters » within the background readers' one ceiling,
and writes one line per read. On Mainnet it sends the quiet notice, once a day, when a read found a limit reached — the
only sender of it. On Testnet it reads and writes, with no Telegram call. Places no order, writes no draft.
Exit 0 on a run, 1 when it failed or Mainnet cannot send, 2 when refused."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402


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
    from openinterests.spotting import counters as ct, limits as lm, link, live as lv, quiet as qt, send as sd
    now_ms = int(clock() * 1000)
    operator = sd.operator(root, environ, net)
    #: THE S1 CHAT IN USE, WRITTEN FOR THE CARD (story 7.4): never the chat itself
    lm.note_followed(root, operator, s1=sd.uses_s1(root, operator, environ, net))
    info, mark_00, measures = (reads or ct.hyperliquid)(root, net, clock=clock, sleep=sleep)
    token = environ.get(sd.TOKEN_ENV)
    sending = net == "mainnet"
    #: S4 (SP-REQ-61): EVERY ACCOUNT WITH A LIMIT IN FORCE OR WAITING, the followed one first; each its own read, its
    #: own notice to its own chat (AD-10, AD-14), none while its alerts are off; one runs-log line each
    try:
        others = [p.name for p in account_files.accounts_with_data(root, net)]
    except OSError:
        others = []
    #: THE ACCOUNTS THE HOURLY RUN CHECKS, NO OTHER (`live.checked`, AD-4; adversarial review of 9a11eb6b, 1): while
    #: the 1h serving switch is off, the followed account alone — never a read nor a notice for alerts not received
    addresses = [a for a in dict.fromkeys([operator, *others]) if a and (a == operator or lv.checked(root, a))]
    code, lines = 0, []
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
        lines.append(line)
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
