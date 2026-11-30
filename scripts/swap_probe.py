#!/usr/bin/env python3
"""THE PROBE OF A MAINNET SWAP (dossier 80, §6 and §11): what a visitor gets, each second, while the release changes.

    python3 scripts/swap_probe.py --out <file.tsv> [--until-file <path>]   # until Ctrl-C, or until <path> exists
    python3 scripts/swap_probe.py --summary <file.tsv>

Each second, each address is asked once (its own thread: a slow answer never delays the next second), no redirect
followed, 10 s at most; one line per answer, `iso_time<TAB>url<TAB>code<TAB>seconds` — the time is when the request left,
the code 000 when no answer came (refused, reset, timed out).

The summary, per address: requests, each code but 200 counted, the longest run of answers other than 200 (seconds, from
its first to the first 200 after it), the response time's p50, p95 and max. And trading's closure as the signer's
address tells it (`sign.`: 200 trading open, 502 closed): each interval other than 200 — start, end, seconds. Read
against the swap's own log on the machine."""
from __future__ import annotations

import argparse
import datetime as dt
import os
import signal
import sys
import threading
import time
import urllib.error
import urllib.request

URLS = ("https://app.openinterests.trade/markets/", "https://app.openinterests.trade/asset/btc/",
        "https://openinterests.trade/", "https://sign.openinterests.trade/")
SIGN = "://sign."
TIMEOUT_S = 10.0


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):          # a 3xx is an answer, written as it is
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def ask(url: str, timeout: float = TIMEOUT_S) -> "tuple[str, float]":
    """The code of one GET (000: no answer) and the seconds it took."""
    began = time.monotonic()
    try:
        with _OPENER.open(urllib.request.Request(url, headers={"User-Agent": "swap-probe"}), timeout=timeout) as r:
            r.read()
            code = "%03d" % r.status
    except urllib.error.HTTPError as exc:
        code = "%03d" % exc.code
    except Exception:                                      # refused, reset, timed out, a name unresolved: no answer
        code = "000"
    return code, time.monotonic() - began


def probe(out: str, urls, interval: float, until_file: "str | None", timeout: float = TIMEOUT_S) -> int:
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    lock, threads = threading.Lock(), []
    with open(out, "a", buffering=1) as f:
        def one(url: str) -> None:
            at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            code, seconds = ask(url, timeout)
            with lock:
                f.write("%s\t%s\t%s\t%.3f\n" % (at, url, code, seconds))
        nxt = time.monotonic()
        while not stop.is_set() and not (until_file and os.path.exists(until_file)):
            for url in urls:
                t = threading.Thread(target=one, args=(url,), daemon=True)
                t.start()
                threads.append(t)
            threads = [t for t in threads if t.is_alive()]
            nxt += interval
            stop.wait(max(0.0, nxt - time.monotonic()))
        for t in threads:                                  # the answers still awaited are written before the end
            t.join(timeout + 1)
    return 0


def read(path: str):
    """The lines of a probe's file, by address, in the order the requests left: (time, code, seconds)."""
    rows: "dict[str, list]" = {}
    with open(path) as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 4:
                continue
            at = dt.datetime.strptime(parts[0], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=dt.timezone.utc)
            rows.setdefault(parts[1], []).append((at, parts[2], float(parts[3])))
    for url in rows:
        rows[url].sort(key=lambda r: r[0])
    return rows


def runs(samples):
    """Each run of answers other than 200: (start, end, seconds) — from its first request to the first 200 after it;
    a run the file ends in ends when its last answer came."""
    out, start = [], None
    for i, (at, code, seconds) in enumerate(samples):
        if code != "200":
            if start is None:
                start = at
            if i == len(samples) - 1:
                end = at + dt.timedelta(seconds=seconds)
                out.append((start, end, (end - start).total_seconds()))
        elif start is not None:
            out.append((start, at, (at - start).total_seconds()))
            start = None
    return out


def _quantile(values, q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))]


def summary(path: str, sign: str = SIGN) -> str:
    rows, lines = read(path), []
    stamp = lambda t: t.strftime("%H:%M:%S.%f")[:-3]
    for url, samples in rows.items():
        codes: "dict[str, int]" = {}
        for _, code, _s in samples:
            if code != "200":
                codes[code] = codes.get(code, 0) + 1
        longest = max((r[2] for r in runs(samples)), default=0.0)
        times = [s for _, _c, s in samples]
        lines.append("%s\n  requests %d; not 200: %s; longest run not 200: %.1f s; seconds p50 %.3f, p95 %.3f, max %.3f" % (
            url, len(samples), ", ".join("%s x%d" % kv for kv in sorted(codes.items())) or "none", longest,
            _quantile(times, 0.5), _quantile(times, 0.95), max(times)))
    for url, samples in rows.items():
        if sign not in url:
            continue
        closed = runs(samples)
        lines.append("trading closed, as %s tells it:%s" % (url, "" if closed else " never"))
        for start, end, seconds in closed:
            lines.append("  %s -> %s  %.1f s" % (stamp(start), stamp(end), seconds))
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", help="the file the answers are appended to")
    p.add_argument("--until-file", help="stop once this path exists")
    p.add_argument("--summary", metavar="FILE", help="read a probe's file and print its summary")
    p.add_argument("--url", action="append", help="an address to ask instead of the four of Mainnet (repeatable)")
    p.add_argument("--interval", type=float, default=1.0)
    p.add_argument("--timeout", type=float, default=TIMEOUT_S)
    p.add_argument("--sign", default=SIGN, help="what the signer's address contains")
    a = p.parse_args(argv)
    if a.summary:
        print(summary(a.summary, a.sign))
        return 0
    if not a.out:
        p.error("--out <file.tsv> or --summary <file.tsv>")
    return probe(a.out, a.url or URLS, a.interval, a.until_file, a.timeout)


if __name__ == "__main__":
    sys.exit(main())
