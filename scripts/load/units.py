"""THE UNITS OF `deploy/`, REPLAYED ON THE BENCH (plan A8 rev. 2, §4): read, never modified, and written rewritten under
their production names — the second environment's prefixed `openinterests-<env>-` — so that the `systemctl start` of
the units and of the code reach the replayed ones. Rhythms, `MemoryMax`, `Nice`, `CPUWeight`, `TimeoutStartSec` are
kept; the production paths are sent under the bench's root, and a unit that still names one is refused. Each runs in
the environment's slice, inside the one loopback-only network namespace, with the four production prefixes
inaccessible and nothing writable outside the bench."""
from __future__ import annotations

import re
from pathlib import Path

PREFIXES = ("/var/lib/openinterests", "/etc/openinterests", "/root/openinterests", "/run/openinterests-momentum")
NETNS = "oi-bench"
#: THE PORTS OF THE PERMANENT SERVICES (the dashboard, the decisions' service, the editor): the second environment's
#: are these plus the offset, as two environments on one machine would need
PORTS, OFFSET = (8787, 8789, 8790), 1000
REPLAYED = {
    "paper": "the minute's render: the accounts' and the common load",
    "markets-facts": "the hourly pass that judges the strategies",
    "strategies-engine": "in pause in the journey, it runs on the VPS and reads",
    "recommendations-notify": "the notifier, Telegram answered by the fake",
    "approval": "the decisions' service, permanent",
    "strategy-editor": "the editor, permanent",
    "dashboard": "the local door, permanent",
    "momentum-capture": "the market captures",
    "spot-trades": "the spot collector",
    "momentum-charts": "the cards' pictures, Chromium: started by the engine, real time only",
    "strategies-scan": "on request only, never started by L1 (once in L2)",
    "hypotheses": "the Break / Bounce engine's hourly pass, its 4h close every four hours",
    "spotting": "spotting's hourly run, a background reader; Testnet's sends nothing",
    "spotting-counters": "spotting's day counters every 5 minutes, a background reader; no limit, no read",
}
EXCLUDED = {
    "momentum-trader": "a key and orders; its footprint is counted in the memory not replayed",
    "momentum-follow": "the trader's WebSocket feed; counted in the memory not replayed",
    "momentum-watch": "the trader's watch; counted in the memory not replayed",
    "markets-ws": "Markets' candle collector: a WebSocket to Hyperliquid, no network on the bench",
    "hl-flow": "Hyperliquid's own taker flow collector: a WebSocket to Hyperliquid, no network on the bench",
    "stop-watch": "the stop to raise at +1R: a WebSocket to Hyperliquid, no network on the bench",
    "alert@": "sends to Telegram (§9.3: no outside signal)",
    "heartbeat": "sends to an outside service",
    "outside-watch": "reads Mainnet's public sites and sends to Telegram (§9.3: no outside signal)",
    "disk-watch": "reads the machine's disk and sends to Telegram (§9.3: no outside signal)",
    "positions": "the OI levels' collector, on the Annex only: a WebSocket and reads to Hyperliquid, no network on the "
                 "bench",
    "oi-levels-pull": "Mainnet's pull of the OI levels from the Annex over HTTPS, no network on the bench",
    "admin": "a manual command",
    "hypotheses-admin": "the operators' read-only pages, read through the tunnel on request only; nothing replays it",
    "signer": "two committed files served from memory, no read nor write; installed by the Testnet switch only",
    "night": "the pre-order review's night, once a day at 00:20 UTC, a background reader within the one ceiling; "
             "played on a fixture tree by tests/test_coach_night.py",
    "spotting-scan": "the scan behind the Home's « Trending », hourly, a background reader within the one ceiling, never "
                     "beside spotting's run; played on a fixture tree by tests/test_spotting_scan.py",
}
#: WHAT L1 STARTS: the timers and the permanent services; the others are started by them, or never
STARTED = ("approval.service", "strategy-editor.service", "dashboard.service", "paper.timer", "markets-facts.timer",
           "strategies-engine.timer", "recommendations-notify.timer", "momentum-capture.timer", "spot-trades.timer",
           "hypotheses.timer", "spotting.timer", "spotting-counters.timer")


def short(filename: str) -> str:
    return re.sub(r"^openinterests-|\.(service|timer|path)$", "", filename)


def name(filename: str, env: str) -> str:
    return filename if env == "a" else filename.replace("openinterests-", f"openinterests-{env}-", 1)


def sandbox(env: str, bench: str) -> list:
    home = f"{bench}/{env}"
    return [f"Slice=oibench-{env}.slice", f"NetworkNamespacePath=/run/netns/{NETNS}",
            "InaccessiblePaths=" + " ".join(f"-{p}" for p in PREFIXES),
            "ProtectSystem=strict", f"ReadWritePaths={bench}", "PrivateTmp=yes",
            f"Environment=PYTHONPATH={bench}/guard OI_BENCH_ROOT={bench} OI_BENCH_ENV={env} OI_BENCH_UNIT=%N",
            f"Environment=OI_MOMENTUM_DIR={home}/var/momentum-breakout OI_APPROVAL_DIR={home}/var/approval "
            f"OI_ALERT_STATE={home}/var/alerts OI_SPOT_DIR={home}/var/spot"]


def rewrite(text: str, *, env: str, bench: str) -> str:
    home, out = f"{bench}/{env}", []
    for line in text.splitlines():
        if line.startswith("OnFailure="):                    # the alert unit is excluded: it sends to Telegram
            continue
        line = line.replace("/root/openinterests/.venv/bin/python", f"{bench}/venv/bin/python")
        for prod, there in (("/root/openinterests", f"{home}/code"), ("/var/lib/openinterests", f"{home}/var"),
                            ("/etc/openinterests", f"{home}/etc")):
            line = line.replace(prod, there)
        if env != "a":
            line = re.sub(r"\bopeninterests-", f"openinterests-{env}-", line)
            for port in PORTS:
                line = re.sub(rf"\b{port}\b", str(port + OFFSET), line)
        out.append(line)
        if line.strip() == "[Service]":
            out += sandbox(env, bench)
    refuse(out)
    return "\n".join(out) + "\n"


def refuse(lines) -> None:
    """A production path anywhere but in the line that makes it inaccessible refuses the launch."""
    left = [x for x in lines if not x.startswith("InaccessiblePaths=") and any(p in x for p in PREFIXES)]
    if left:
        raise ValueError(f"a replayed unit still names a production path: {left[0]!r}")


def classify(deploy: Path) -> dict:
    """{unit file: (replayed?, why)} for every unit of `deploy/`; one in neither list stops the bench."""
    out = {}
    for p in sorted(deploy.glob("openinterests-*.*")):
        s = short(p.name)
        if s in REPLAYED or s in EXCLUDED:
            out[p.name] = (s in REPLAYED, REPLAYED.get(s) or EXCLUDED[s])
        else:
            raise ValueError(f"{p.name}: neither replayed nor excluded — decide before the bench runs")
    return out


#: AN HOURLY PASS: a fixed minute of every hour — not every minute (`*:*:10`), nor every five (`*:02/5:00`)
HOURLY = re.compile(r"^(OnCalendar=(?:\*-\*-\* )?\*:)(\d{2})(:\d{2}(?: UTC)?)$")


def offset(line: str, minutes: int) -> str:
    """An hourly pass's `OnCalendar=` moved `minutes` later in the hour; any other line as it is."""
    m = HOURLY.match(line)
    return f"{m[1]}{(int(m[2]) + minutes) % 60:02d}{m[3]}" if m else line


def units(deploy: Path, *, envs, bench: str, slice_bytes: int, offset_b: int = 0) -> dict:
    """{name: text} of every file the bench writes under /run/systemd/system: the replayed units of each environment
    and the slices — one core, the memory left by what is not replayed, no swap. `offset_b` moves the second
    environment's hourly passes that many minutes later, on these copies only (the reads' stagger, measured)."""
    if offset_b and "b" not in envs:
        raise ValueError("an offset of the second environment's passes needs the second environment")
    out = {"oibench.slice": f"[Slice]\nMemoryMax={slice_bytes}\nMemorySwapMax=0\nAllowedCPUs=0\nCPUQuota=100%\n"}
    for env in envs:
        out[f"oibench-{env}.slice"] = "[Slice]\n"
        for f, (replayed, _why) in classify(deploy).items():
            if replayed:
                text = rewrite((deploy / f).read_text(), env=env, bench=bench)
                if env == "b" and offset_b:
                    text = "".join(offset(x, offset_b) + "\n" for x in text.splitlines())
                out[name(f, env)] = text
    return out
