"""A FAILED MOMENTUM DETECTION IS SAID IN TELEGRAM (Vincent, 2026-10-02).

The 16:00 UTC detection of 2026-10-02 failed at its start and no one knew:
that close issued no plan. systemd now starts `momentum_unit_alert.py` on the
detection's failure (`OnFailure=`); it reads the unit's result and its last
error line and sends one message, without any key."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from tests.l4_telegram_double import TelegramDouble

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
JETON, CHAT = "jeton-alert", 424242
#: The real journal lines of the 2026-10-02 16:00:05 UTC failure.
JOURNAL_1600 = [
    "Starting openinterests-momentum-detect.service - OpenInterests - Momentum Breakout "
    "Swing rules v3, detection after a 4h close...",
    "Traceback (most recent call last):",
    '  File "/root/openinterests/src/openinterests/research/momentum_breakout/candles.py", '
    "line 114, in _mark",
    "    os.replace(tmp, self.flag)",
    "FileNotFoundError: [Errno 2] No such file or directory: "
    "'/var/lib/openinterests/momentum-breakout/reads/priority.json.tmp' -> "
    "'/var/lib/openinterests/momentum-breakout/reads/priority.json'",
    "openinterests-momentum-detect.service: Main process exited, code=exited, "
    "status=1/FAILURE",
    "openinterests-momentum-detect.service: Failed with result 'exit-code'.",
    "Failed to start openinterests-momentum-detect.service - OpenInterests - Momentum "
    "Breakout Swing rules v3, detection after a 4h close."]
SHOW_1600 = {"Result": "exit-code", "ExecMainStartTimestamp": "@1790956805",
             "Description": "OpenInterests - Momentum Breakout Swing rules v3, detection "
                            "after a 4h close"}


def script():
    spec = importlib.util.spec_from_file_location(
        "momentum_unit_alert", ROOT / "scripts" / "machine" / "momentum_unit_alert.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def env(**more):
    return {"OI_TG_TOKEN_AGENT": JETON, "OI_TG_CHAT_AGENT": str(CHAT), **more}


def test_the_failed_detection_names_its_close_and_its_last_error():
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    m = script()
    assert m.main(["openinterests-momentum-detect.service"], env(),
                  show=lambda u: SHOW_1600, journal=lambda u: JOURNAL_1600,
                  transport=double) == 0
    [sent] = [x["text"] for x in double.envoyes.values()]
    assert sent.startswith("⚠️ <b>Momentum detection failed</b> · 4h close of 18:00 Paris")
    assert "No plan comes from this close until the detection is run again." in sent
    assert "Result: exit-code · FileNotFoundError: [Errno 2]" in sent


def test_another_unit_is_named_by_its_description():
    m = script()
    sent = m.text("openinterests-momentum-follow.service",
                  {"Result": "signal", "Description": "OpenInterests - Momentum follow"},
                  None)
    assert sent == "⚠️ <b>OpenInterests - Momentum follow failed</b>\nResult: signal"


def test_the_alert_holds_no_key_and_refuses_one():
    m = script()
    assert m.main(["openinterests-momentum-detect.service"], env(HL_AGENT_KEY="x")) == 2
    assert m.main([], env()) == 2
    unit = (DEPLOY / "openinterests-momentum-alert@.service").read_text()
    assert "EnvironmentFile=/etc/openinterests/approval.env" in unit
    assert "momentum_unit_alert.py %i" in unit
    assert "testnet.env" not in unit and "HL_" not in unit


def test_the_detection_says_its_failure_and_the_installer_installs_the_alert():
    detect = (DEPLOY / "openinterests-momentum-detect.service").read_text()
    assert "OnFailure=openinterests-momentum-alert@%n.service" in detect
    assert "openinterests-momentum-alert@.service" in (DEPLOY / "install-momentum.sh").read_text()


def test_a_dry_run_sends_nothing(capsys):
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    assert script().main(["--dry-run", "openinterests-momentum-detect.service"], env(),
                         show=lambda u: SHOW_1600, journal=lambda u: JOURNAL_1600,
                         transport=double) == 0
    assert double.envoyes == {}
    assert "Momentum detection failed" in capsys.readouterr().out
