#!/usr/bin/env python3
"""THE MAINNET ENVIRONMENT'S UNITS, RENDERED FROM THE TESTNET ONES (beta Mainnet mandate §9.2: « les deux environnements ne
partagent rien qui s'écrive »). Run by `deploy/mainnet-env.sh prepare` from the frozen release's own `deploy/`, never
edited by hand: a unit changed on `main` reaches Mainnet only with the release that carries it.

    python3 deploy/mainnet/units.py --deploy RELEASE/deploy --out DIR

Each rendered unit is its Testnet unit with: the name `openinterests-mainnet-…`; the code of the frozen release
(`/srv/openinterests-mainnet/current`), its data root, its settings folder; `OI_NETWORK=mainnet`; the ports plus 1000
(the second environment's, as the load bench's `scripts/load/units.py`); its own system user, `oi-mainnet`, in its own
slice, the Testnet paths inaccessible and nothing writable outside its root — the bench's sandbox, with which the code
ran its units without one Testnet path (A8 L1, 2026-11-17). The hourly Markets pass moves to :50 — the bench's
recommendation, the two passes otherwise sharing the machine's Hyperliquid read budget (1 200 a minute per address).

NO TRADING: the switch is `/etc/openinterests-mainnet/trading.env`, read if present — written by Vincent, or put back
from its own copy by `deploy/mainnet-swap.sh` under his GO in force (`orders.relay.network` refuses `mainnet` without it).
The signer's page starts only once it exists. Pure: the standard library, no network, no write outside `--out`."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ENV = "mainnet"
CODE, DATA, ETC = "/srv/openinterests-mainnet/current", "/var/lib/openinterests-mainnet", "/etc/openinterests-mainnet"
USER = "oi-mainnet"
SLICE = "openinterests-mainnet.slice"
#: THE TESTNET PATHS, mapped (the first that matches wins: the venv's Python before the code)
PATHS = (("/root/openinterests", CODE), ("/var/lib/openinterests", DATA), ("/etc/openinterests", ETC))
#: AND MADE INACCESSIBLE to every Mainnet unit: a default the code still writes in falls closed, never on Testnet's data
TESTNET_PATHS = ("/var/lib/openinterests", "/etc/openinterests", "/root/openinterests", "/run/openinterests-momentum")
#: THE PERMANENT SERVICES' PORTS (dashboard, decisions, editor, signer): Testnet's plus 1000
PORTS, OFFSET = (8787, 8789, 8790, 8791), 1000
SETTINGS, TRADING = f"{ETC}/mainnet.env", f"{ETC}/trading.env"

#: WHAT MAINNET RUNS — the product a visitor and an account use, by its session (parity with the Testnet copy, §2)
RENDERED = {
    "openinterests-approval.service": "the decisions service: the pages' API, the sign-in, the relay (no trading yet)",
    "openinterests-strategy-editor.service": "the Builder's API",
    "openinterests-dashboard.service": "the pages, and /api/ forwarded: the one door Caddy reaches",
    "openinterests-signer.service": "the signer's page: starts only once trading.env exists (trading open under Vincent's GO)",
    "openinterests-paper.service": "the minute's render of the pages",
    "openinterests-paper.timer": "",
    "openinterests-markets-facts.service": "the hourly pass that judges the strategies (Markets, Ideas)",
    "openinterests-markets-facts.timer": "moved to :50",
    "openinterests-momentum-capture.service": "the market captures, every five minutes",
    "openinterests-momentum-capture.timer": "",
    "openinterests-spot-trades.service": "the spot trades collector",
    "openinterests-spot-trades.timer": "",
    #: MAINNET'S OWN FAILURE ALERT (the new host, 2026-11-25: its nine services named Testnet's template, whose bot and
    #: venv are not on a Mainnet-only machine — a failure alerted nobody): Mainnet's bot settings (approval.env, read by
    #: systemd as root, never printed), the release's Python, OI_NETWORK=mainnet so it sends (`momentum_unit_alert`)
    "openinterests-alert@.service": "the alert when a Mainnet unit fails, through Mainnet's own bot",
    #: THE MACHINE'S EXTERNAL SIGNAL (stabilisation, 2026-11-26): Mainnet alone on its machine since 2026-11-25, and no
    #: alert sent from it can say it is off or cut from the network — its own ping, to the URL of its own settings
    #: (`/etc/openinterests-mainnet/heartbeat.env`, Vincent's check); absent, it pings nothing (heartbeat.py)
    "openinterests-heartbeat.service": "the machine's external signal: says it when Mainnet's machine is off or cut off",
    "openinterests-heartbeat.timer": "every five minutes",
    #: THE DISK SAID BEFORE IT IS FULL (incident of 2026-12-21: the root filesystem full at 15:29 UTC, said by nothing;
    #: adversarial review of #1805): from 80 % said once through Mainnet's own bot, back under 75 % once, never while a
    #: deployment holds its lock; the alert's sandbox (root, its state folder only, Mainnet's data out of reach)
    "openinterests-disk-watch.service": "the disk said once from 80 % used, once back under 75 %",
    "openinterests-disk-watch.timer": "every five minutes",
    #: SPOTTING (epic-spotting-notifications, S1, Vincent 2026-12-16: « ok »): the universal events on the operator's
    #: watchlist, one message per close to the operator's chat through Mainnet's own bot (approval.env, read by systemd);
    #: Hyperliquid's public reads within the background's one ceiling; no key, no order, no draft
    "openinterests-spotting.service": "spotting: the universal events on the operator's watchlist, to the operator's "
                                      "chat, after each 1h close",
    "openinterests-spotting.timer": "four and a half minutes after each 1h close",
    #: SPOTTING'S DAY COUNTERS (epic-spotting-notifications, S3, « Quiet at the limits »): the followed account's day
    #: loss and trades, read when a limit is set, and the quiet notice once a day — the same reads, folder and bot; and
    #: the messages the scan below wrote (framing 109-spotting), to the accounts that receive the hourly alerts
    "openinterests-spotting-counters.service": "spotting's day counters: the followed account's day loss and trades "
                                               "when a limit is set, the quiet notice once a day; the scan's messages",
    "openinterests-spotting-counters.timer": "every five minutes",
    #: RAISE THE STOP (framing 111-raise-stop, Vincent, 2026-12-23: « Ok »): one message at +1R of an open intraday trade,
    #: to the account's own chat. A long service in spotting's sandbox, started best effort with the collectors
    #: (deploy/mainnet-env.sh, COLLECTORS): no state of it stops a switch, its failure alerted
    "openinterests-stop-watch.service": "the stop to raise: one message when an open intraday trade touches +1R",
    #: THE HOME'S « TRENDING » (framing 109-spotting): each hour closed judged against the same hours before, one record
    #: written; Hyperliquid's and Binance's public reads, no message; the night's sandbox (SCAN): settings out of
    #: its reach, the accounts' folders not (no account read, by its code alone)
    "openinterests-spotting-scan.service": "the scan behind the Home's « Trending », after each 1h close",
    "openinterests-spotting-scan.timer": "five minutes after each 1h close",
    #: THE PRE-ORDER REVIEW'S NIGHT (epic-pre-order-review, technical design 2.3.0, AD-81, AD-83): per account a
    #: complete insights pass and the review sessions' outcomes, per person (deploy/person.json) the replays, the
    #: outcomes register, the effects, the next catalogue version, the week's and month's files; Hyperliquid's public
    #: reads within the background's one ceiling; no key, no order
    "openinterests-night.service": "the pre-order review's night: the outcomes register, the catalogue's next version, "
                                   "the week's and the month's files",
    "openinterests-night.timer": "at 00:20 UTC",
    #: HYPERLIQUID'S OWN FLOW (epic-pre-order-review, design 2.8.0, AD-117; on Mainnet since 2026-12-21, Vincent:
    #: everything the product needs on Mainnet): the review's D10, and D1 on the stock perps, read from it. A long
    #: collector the switch stops with every job and starts again with the release, best effort, never among the units
    #: `check` reads (deploy/mainnet-env.sh, COLLECTORS): no state of it stops a switch nor ends a swap with trading
    #: closed, its failure alerted; its next start resumes the hour it was in (`market.hl_flow`, RESUME_MS). Public
    #: reads only, no key; the night's sandbox (HL_FLOW)
    "openinterests-hl-flow.service": "Hyperliquid's own taker flow per hour, for the pre-order review's D10 and D1",
    #: THE OI LEVELS' AGGREGATES (study 102-oi-levels, slice 1): pulled over HTTPS from the collecting machine (the
    #: Testnet machine's `openinterests-positions`), per-market aggregates only, none of Hyperliquid's weight; the
    #: engine's folder its only writable one, as the flow's (OI_LEVELS_PULL)
    "openinterests-oi-levels-pull.service": "the OI levels' aggregates pulled from the collecting machine",
    "openinterests-oi-levels-pull.timer": "every five minutes",
}
#: WHAT IT DOES NOT, AND WHY — every Testnet unit is in one list or the other (tests/test_mainnet_env.py)
LEFT_OUT = {
    "openinterests-momentum-trader.service": "no trader on Mainnet: no automatism (capital contract, R7 in preparation)",
    "openinterests-momentum-follow.service": "the trader's feed",
    "openinterests-momentum-watch.service": "the trader's watch",
    "openinterests-markets-ws.service": "Markets' candle collector, a shadow on Testnet until its comparison holds "
                                        "(Vincent, 2026-11-24)",
    "openinterests-momentum-watch.timer": "the trader's watch",
    "openinterests-admin.service": "the specialists' admin, Testnet's internal tool, never public",
    "openinterests-momentum-charts.service": "Telegram cards' pictures (Chromium, 600M): Telegram per account comes after "
                                             "Mainnet (Vincent, 2026-11-18)",
    "openinterests-recommendations-notify.service": "Telegram notifications: per account, after Mainnet",
    "openinterests-recommendations-notify.timer": "Telegram notifications: per account, after Mainnet",
    "openinterests-strategies-engine.service": "the strategies' engine, in pause in the journey (2026-11-03)",
    "openinterests-strategies-engine.timer": "the strategies' engine, in pause in the journey",
    #: THE BUILDER'S « SCAN NOW », WITH NO USER ON MAINNET (framing 91, lot 4, 2026-12-11): the Builder left the interface
    #: on 2026-11-30 (its pages answer 301 to the Home), so nothing served writes a scan request; the switch to a release
    #: without them disables, stops and removes both (deploy/mainnet-env.sh, `install_release`)
    "openinterests-strategies-scan.service": "the Builder's « Scan now »: the Builder is out of the interface",
    "openinterests-strategies-scan.path": "the Builder's « Scan now »: the Builder is out of the interface",
    #: THE BREAK / BOUNCE ENGINE, OFF ON MAINNET (Vincent, 2026-12-18: « Ok go » to stopping it, « il calcule pour
    #: personne »): the deterministic systems' ideas are on standby since 2026-12-11 and nothing served reads its views;
    #: its code stays a library (`ideas/`, `scripts/machine/hypotheses_*.py`), its data kept. The switch to a release
    #: without them disables, stops and removes the three (deploy/mainnet-env.sh, `install_release`); the way back to
    #: one that still carries them installs them, never started, disabled (`RETIRED`)
    "openinterests-hypotheses.service": "the Break / Bounce engine's pass: the deterministic ideas are on standby",
    "openinterests-hypotheses.timer": "the Break / Bounce engine's pass: the deterministic ideas are on standby",
    "openinterests-hypotheses-admin.service": "the Break / Bounce engine's admin: no engine runs on Mainnet",
    "openinterests-outside-watch.service": "Mainnet seen from outside: it runs on the Testnet machine, never on the "
                                           "machine it watches (framing 91-reprise-en-main, lot 5)",
    "openinterests-outside-watch.timer": "Mainnet seen from outside, every five minutes, from the Testnet machine",
    #: THE POSITIONS' COLLECTOR, ON THE TESTNET MACHINE'S IP (study 102-oi-levels): Mainnet's background minute is spoken
    #: for (192 a minute); Mainnet receives its aggregates only (openinterests-oi-levels-pull), never an address
    "openinterests-positions.service": "exact positions read on the Testnet machine's IP: Mainnet's minute is spoken "
                                       "for, Mainnet pulls the aggregates",
}
#: MAINNET'S ALERT, RUN BY ROOT IN ITS OWN SANDBOX (security review of a9fe8972: given to `oi-mainnet` with the
#: systemd-journal group, the app's user would have read the whole journal, Testnet's included): root reads the failed
#: unit's journal (`journalctl -u`, the unit systemd names) and holds the bot's token in a process only root can read;
#: no capability, no file writable but its own state folder — root's, apart from Mainnet's data, which it never reads
ALERT = "openinterests-alert@.service"
ALERT_STATE = "/var/lib/openinterests-mainnet-alerts"
#: THE DISK'S WATCH, IN THE ALERT'S SANDBOX: the same bot, the same state folder, nothing else written
DISK_WATCH = "openinterests-disk-watch.service"
#: THE SERVICES THAT READ THE SETTINGS (the switch's four on Testnet), and those the OOM killer spares before Testnet's
SESSION_UNITS = ("approval", "strategy-editor", "dashboard", "signer")
PERMANENT = ("approval", "strategy-editor", "dashboard", "signer")


def name(filename: str) -> str:
    return filename.replace("openinterests-", f"openinterests-{ENV}-", 1)


def short(filename: str) -> str:
    return re.sub(r"^openinterests-|\.(service|timer|path)$", "", filename)


def classify(deploy: Path) -> dict:
    """{unit file: rendered?} for every unit of `deploy/`; one in neither list stops the rendering."""
    out = {}
    for p in sorted(deploy.glob("openinterests-*.*")):
        if p.name not in RENDERED and p.name not in LEFT_OUT:
            raise ValueError(f"{p.name}: neither rendered for Mainnet nor left out — decide, with its reason")
        out[p.name] = p.name in RENDERED
    return out


def _alert_sandbox() -> list:
    return [f"Slice={SLICE}", "ProtectSystem=strict", "ProtectHome=yes", "PrivateTmp=yes", "NoNewPrivileges=yes",
            "CapabilityBoundingSet=", "AmbientCapabilities=", "RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6",
            f"StateDirectory={ALERT_STATE.rsplit('/', 1)[1]}", "StateDirectoryMode=0700",
            "InaccessiblePaths=" + " ".join(f"-{p}" for p in (*TESTNET_PATHS, DATA)),
            #: ITS NETWORK SAID: read from the trader's unit otherwise — Testnet's on a shared machine, which never sends
            f"Environment=OI_NETWORK={ENV}"]


#: THE HEARTBEAT'S OWN SANDBOX (Codex adversarial review of af80ec15): it reads systemd and pings a URL — never the
#: app's identity (signals to its processes), never Mainnet's data (writable to the app's user): a transient user of its
#: own, nothing writable, no capability, Testnet's paths and Mainnet's data out of reach
HEARTBEAT = "openinterests-heartbeat.service"


def _heartbeat_sandbox() -> list:
    return [f"Slice={SLICE}", "DynamicUser=yes", "ProtectSystem=strict", "ProtectHome=yes", "PrivateTmp=yes",
            "NoNewPrivileges=yes", "CapabilityBoundingSet=", "AmbientCapabilities=",
            "RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6",
            "InaccessiblePaths=" + " ".join(f"-{p}" for p in (*TESTNET_PATHS, DATA))]


#: THE SSH KEYS MAINNET ACCEPTS, COMPARED TO THEIR PIN (the 2026-11-26 incident: root's authorized_keys changed underneath
#: us and nothing said it). A unit of Mainnet's own, not the heartbeat: the heartbeat's transient user can read neither
#: /root nor oi-rescue's 0600 file, and opening its sandbox would undo its review. Root, reading only — every path
#: read-only, homes included —, one capability (CAP_DAC_READ_SEARCH: oi-rescue's file is not root's), no network,
#: Testnet's paths and Mainnet's data out of reach. Failed, it alerts through Mainnet's own alert, and the heartbeat —
#: which pings `<url>/fail` for any failed `openinterests-*` unit — says it outside, two minutes later at most
SSH_KEYS, SSH_KEYS_PIN = "openinterests-mainnet-ssh-keys", f"{ETC}/ssh-keys.pin"
SSH_KEYS_SERVICE = f"""[Unit]
# THE SSH KEYS MAINNET ACCEPTS, COMPARED TO THEIR PIN (deploy/mainnet/units.py; written by deploy/mainnet-env.sh)
Description=OpenInterests Mainnet - the SSH keys it accepts, compared to their pin
OnFailure=openinterests-mainnet-alert@%n.service

[Service]
Type=oneshot
Slice={SLICE}
ExecStart={CODE}/.venv/bin/python {CODE}/scripts/machine/ssh_keys.py check {SSH_KEYS_PIN}
ProtectSystem=strict
ProtectHome=read-only
PrivateTmp=yes
PrivateNetwork=yes
NoNewPrivileges=yes
CapabilityBoundingSet=CAP_DAC_READ_SEARCH
AmbientCapabilities=
RestrictAddressFamilies=AF_UNIX
InaccessiblePaths={" ".join(f"-{p}" for p in (*TESTNET_PATHS, DATA))}
Environment=PYTHONDONTWRITEBYTECODE=1
TimeoutStartSec=30
# STOPPED BY A SWAP (`systemctl stop`, SIGTERM): a clean end, never an alert; a timeout stays one
SuccessExitStatus=SIGTERM
MemoryMax=60M
Nice=10
"""
SSH_KEYS_TIMER = """[Unit]
# Every 5 minutes at two past the grid (:02, :07, …): before the heartbeat of the same five minutes (:04, :09, …)
Description=OpenInterests Mainnet - the SSH keys it accepts, every 5 minutes

[Timer]
OnCalendar=*-*-* *:02/5:00 UTC
AccuracySec=1s
Persistent=false

[Install]
WantedBy=timers.target
"""


#: THE NARROW SANDBOX, FIRST THE BREAK / BOUNCE ENGINE'S (adversarial review of the Trade Signals on Mainnet,
#: 2026-12-01: « no key, no secret, no write outside its folder » held by the code alone), spotting's since the engine
#: left Mainnet (2026-12-18): the engine's folder it writes, and Mainnet's settings (the GO, the switch, the bot's) and
#: the accounts' folders out of its reach, so that a future import reading one fails instead of reading it
ENGINE_WRITES = f"{DATA}/momentum-breakout"
ENGINE_HIDDEN = (ETC, f"{DATA}/approval", f"{DATA}/agents", f"{DATA}/paper")
#: SPOTTING, AS NARROW (adversarial review of its Mainnet rendering, 2026-12-17): it writes the engine's folder (its
#: events, its run lines, the closed hours) and the spot folder (the markets it wants the Coinbase collector to read),
#: nothing else; Mainnet's settings and the accounts' registers out of its reach. Its bot's settings reach it by
#: systemd's `EnvironmentFile=`, read before the sandbox applies.
SPOTTING = "spotting"
#: ITS DAY COUNTERS (S3), AS NARROW: the accounts' folders under the engine's (their counters, their log), nothing else;
#: the stop watch (framing 111-raise-stop), the same: the fates of its messages, the background's read ledger
SPOTTING_UNITS = (SPOTTING, "spotting-counters", "stop-watch")
SPOTTING_WRITES = f"{ENGINE_WRITES} {DATA}/spot"
#: THE NIGHT, AS NARROW (AD-81): it writes the engine's folder only (the accounts' history records and review lines,
#: the persons' coach folders, the background's read ledger); Mainnet's settings, the approval's and the agents'
#: folders out of its reach; no operator given (its persons are deploy/person.json's)
NIGHT = "night"
#: HYPERLIQUID'S FLOW COLLECTOR, THE NIGHT'S SANDBOX (AD-117): its code reads the newest capture and writes markets-ws/
#: only, but the sandbox lets it write the whole engine's folder, as the night — spotting's events, the accounts'
#: history records and review lines included; Mainnet's settings and the approval's, agents' and paper's folders out of
#: its reach (adversarial review of b4bb2335: the folder it can write said as it is)
HL_FLOW = "hl-flow"
#: THE OI LEVELS' PULL, AS NARROW: it writes oi-levels/ under the engine's folder
OI_LEVELS_PULL = "oi-levels-pull"
#: THE SCAN BEHIND THE HOME'S « TRENDING », AS NARROW: it writes spotting/ and the kept candles under the engine's folder
SCAN = "spotting-scan"
#: THE ACCOUNT IT FOLLOWS, ITS OWN SETTING (Vincent, 2026-12-17: Mainnet's operator for spotting is « celui de
#: Testnet »): the address deploy/session/operator.json names, given to spotting alone — never an `operator.json` on
#: Mainnet, which would install the starting strategies under it and give it the operator's pages
OPERATOR_FILE = Path(__file__).resolve().parents[1] / "session" / "operator.json"


def _spotting_operator() -> str:
    address = str(json.loads(OPERATOR_FILE.read_text())["address"])
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", address):
        raise ValueError(f"{OPERATOR_FILE} names no address")
    return address.lower()


def _sandbox(unit: str) -> list:
    if unit in (ALERT, DISK_WATCH):
        return _alert_sandbox()
    if unit == HEARTBEAT:
        return _heartbeat_sandbox()
    s = short(unit)
    writable, hidden = DATA, TESTNET_PATHS
    if s in SPOTTING_UNITS:
        writable, hidden = SPOTTING_WRITES, (*TESTNET_PATHS, *ENGINE_HIDDEN)
    if s in (NIGHT, HL_FLOW, OI_LEVELS_PULL, SCAN):
        writable, hidden = ENGINE_WRITES, (*TESTNET_PATHS, *ENGINE_HIDDEN)
    lines =[f"User={USER}", f"Group={USER}", f"Slice={SLICE}", "ProtectSystem=strict", "ProtectHome=yes",
             f"ReadWritePaths={writable}", "InaccessiblePaths=" + " ".join(f"-{p}" for p in hidden),
             "PrivateTmp=yes", "NoNewPrivileges=yes",
             f"Environment=HOME={DATA} OI_MOMENTUM_DIR={DATA}/momentum-breakout OI_APPROVAL_DIR={DATA}/approval "
             f"OI_ALERT_STATE={DATA}/alerts OI_SPOT_DIR={DATA}/spot"]
    if s in SESSION_UNITS:
        lines += [f"EnvironmentFile={SETTINGS}", f"EnvironmentFile=-{TRADING}"]
    if s in SPOTTING_UNITS:
        lines.append(f"Environment=OI_SPOTTING_OPERATOR={_spotting_operator()}")
    if s in PERMANENT:
        lines.append("OOMScoreAdjust=-200")
    return lines


def render(filename: str, text: str) -> str:
    """One Testnet unit, as Mainnet runs it — or ValueError if a Testnet path or network is left in it."""
    left = {name(f) for f in LEFT_OUT}
    out = []
    for line in text.splitlines():
        if line.startswith("ExecStartPost=") and any(short(f) in line for f in LEFT_OUT):
            continue                                       # a unit Mainnet does not run, never started by one it does
        #: A UNIT'S NAME (never a path's), an instance's or a template's included — `OnFailure=` names Mainnet's own alert
        #: (`openinterests-mainnet-alert@%n.service`), then the paths
        line = re.sub(r"(?<![/\w-])openinterests-(?=[a-z-]+(?:@%?\w*)?\.(?:service|timer|path)\b)",
                      f"openinterests-{ENV}-", line)
        for testnet, mainnet in PATHS:
            line = re.sub(rf"{re.escape(testnet)}(?![\w-])", mainnet, line)
        line = line.replace(f"{ETC}/session.env", SETTINGS)
        if line.startswith("EnvironmentFile=") and line in out:
            continue                                       # the settings, already read from the sandbox's lines
        line = re.sub(r"^Environment=OI_NETWORK=testnet$", f"Environment=OI_NETWORK={ENV}", line)
        if filename in (ALERT, DISK_WATCH) and line.startswith("Environment=OI_ALERT_STATE="):
            line = f"Environment=OI_ALERT_STATE={ALERT_STATE}"
        line = re.sub(r"^Description=OpenInterests - ", "Description=OpenInterests Mainnet - ", line)
        for port in PORTS:
            line = re.sub(rf"\b{port}\b", str(port + OFFSET), line)
        if short(filename) == "signer" and line.startswith("ConditionPathExists="):
            line = f"ConditionPathExists={TRADING}"
        if short(filename) == "markets-facts" and line.startswith("OnCalendar="):
            line = line.replace("*:20:00", "*:50:00")
        out.append(line)
        if line.strip() == "[Service]":
            out += _sandbox(filename)
    text = "\n".join(out) + "\n"
    code = "\n".join(x for x in out if not x.startswith(("#", "InaccessiblePaths=")))
    stray = [p for p in TESTNET_PATHS if re.search(rf"{re.escape(p)}(?![\w-])", code)]
    if stray or re.search(r"OI_NETWORK=testnet|OI_TRADING=", code) or any(u in code for u in left):
        raise ValueError(f"{filename}: rendered for Mainnet, still names Testnet's {stray or 'network or units'}")
    return text


SLICE_TEXT = f"""[Unit]
Description=OpenInterests Mainnet - its services' slice (deploy/mainnet-env.sh)

[Slice]
# THE MEMORY THE KERNEL RECLAIMS LAST: Mainnet's permanent services and a render measured at ~200 MiB together
# (A8 L1 and the VPS, 2026-11-17); Testnet's pages are reclaimed first
MemoryLow=200M
"""


def units(deploy: Path) -> dict:
    """{installed name: text} of every Mainnet unit and its slice."""
    out = {SLICE: SLICE_TEXT}
    for f, rendered in classify(deploy).items():
        if rendered:
            out[name(f)] = render(f, (deploy / f).read_text())
    #: MAINNET'S OWN, WITH NO TESTNET TWIN: the SSH keys it accepts
    out[f"{SSH_KEYS}.service"], out[f"{SSH_KEYS}.timer"] = SSH_KEYS_SERVICE, SSH_KEYS_TIMER
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--deploy", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    o = a.parse_args(argv)
    try:
        got = units(o.deploy)
    except ValueError as exc:
        print(f"units: REFUSED — {exc}", file=sys.stderr)
        return 1
    o.out.mkdir(parents=True, exist_ok=True)
    for n, text in got.items():
        (o.out / n).write_text(text)
        print(f"units: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
