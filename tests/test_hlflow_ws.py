"""The Hyperliquid flow daemon — driven with a fake socket.

The tests that matter assert it cannot die quietly: a bounded buffer
drops the oldest and COUNTS it, a disconnect flushes rather than losing
the buffer, a missing library exits non-zero, and the unit file keeps
the arbitrated restart policy.
"""
import asyncio
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

spec = importlib.util.spec_from_file_location(
    "hlflow_ws", REPO / "deploy" / "hlflow_ws.py")
ws = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ws)

T0 = 1_786_641_300


def _trade(tid, coin="xyz:GOLD", side="B", sz="1.0", offset=0):
    return {"tid": tid, "coin": coin, "side": side, "sz": sz,
            "time": (T0 + offset) * 1000}


class _Socket:
    """A fake WebSocket: yields frames, then optionally raises."""

    def __init__(self, frames, boom=None):
        self.frames, self.boom, self.sent = frames, boom, []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_a):
        return False

    async def send(self, frame):
        self.sent.append(frame)

    def __aiter__(self):
        async def gen():
            for f in self.frames:
                yield f
            if self.boom:
                raise self.boom
        return gen()


def test_a_frame_that_is_not_a_trade_is_not_an_error():
    """Subscription acks and pongs arrive constantly. Logging them as
    errors fills the journal with noise nobody reads, and a real error
    hides inside it."""
    assert ws.parse_frame(json.dumps({"channel": "subscriptionResponse"})) == []
    assert ws.parse_frame("not json at all") == []
    assert ws.parse_frame(json.dumps(
        {"channel": "trades", "data": [_trade(1)]})) == [_trade(1)]


def test_the_buffer_is_bounded_and_the_loss_is_counted():
    """The OOM killer is a silent death (Gemini's CTO seat). A dropped
    trade we KNOW about is a measurement; a reaped process is not."""
    col = ws.Collector("BTC")
    for i in range(ws.MAX_BUFFERED_TRADES + 50):
        col.add(_trade(i, coin="BTC"))
    assert len(col.trades) == ws.MAX_BUFFERED_TRADES
    assert col.dropped == 50
    # And the dropped ids leave the dedupe set, or it grows unbounded
    # too — the same failure one container over.
    assert len(col.seen_tids) == ws.MAX_BUFFERED_TRADES


def test_a_trade_seen_twice_is_kept_once():
    col = ws.Collector("BTC")
    assert col.add(_trade(1, coin="BTC")) is True
    assert col.add(_trade(1, coin="BTC")) is False
    assert len(col.trades) == 1


def test_a_disconnect_flushes_the_buffer_to_the_wal(tmp_path, monkeypatch):
    """Collection cannot be backfilled, so a buffer lost on a dropped
    socket is lost for good."""
    monkeypatch.setattr(ws, "REPO", tmp_path)
    col = ws.Collector("xyz:GOLD")
    col.add(_trade(1))
    col.add(_trade(2))
    assert ws.flush_wal(col) == 2
    assert col.trades == []
    lines = ws.wal_path("xyz:GOLD").read_text().strip().splitlines()
    assert len(lines) == 2
    # And a colon never reaches a filename.
    assert ":" not in ws.wal_path("xyz:GOLD").name


def test_the_loop_subscribes_to_every_coin_and_survives_a_drop(tmp_path,
                                                               monkeypatch):
    monkeypatch.setattr(ws, "REPO", tmp_path)
    monkeypatch.setattr(ws, "BACKOFF_S", (0,))
    frames = [json.dumps({"channel": "trades", "data": [_trade(1)]}),
              json.dumps({"channel": "trades", "data": [_trade(2)]})]
    sockets = [_Socket(frames, boom=RuntimeError("dropped")),
               _Socket([json.dumps({"channel": "trades",
                                    "data": [_trade(3)]})])]
    made = []

    def connect(_url):
        s = sockets[min(len(made), len(sockets) - 1)]
        made.append(s)
        return s

    said = []
    result = asyncio.run(ws.run(["xyz:GOLD"], connect, stop_after=3,
                                out=said.append))
    assert result["disconnects"] == 1
    assert any("disconnected" in s for s in said)      # loud, not silent
    assert "trades" in made[0].sent[0]                  # it subscribed
    # The pre-drop buffer reached the WAL rather than vanishing.
    assert len(ws.wal_path("xyz:GOLD").read_text().strip().splitlines()) == 3


def test_aggregation_reads_the_wal_so_a_bucket_is_reproducible(tmp_path,
                                                               monkeypatch):
    """Fable's condition for a 5/5: no received trade is lost and every
    bucket stays RECOMPUTABLE from the raw record rather than being an
    assertion nobody can check."""
    monkeypatch.setattr(ws, "REPO", tmp_path)
    col = ws.Collector("xyz:GOLD")
    for i in range(9):
        col.add(_trade(i, side="B" if i % 3 else "A"))
    ws.flush_wal(col)
    ws.write_flushed("xyz:GOLD", T0 + 600)      # le contrat de durabilité
    written = ws.aggregate("xyz:GOLD", T0 + 600, {T0: 10})
    assert written == 1
    row = json.loads(ws.bucket_path("xyz:GOLD").read_text().strip())
    assert row["seen"] == 9 and row["coverage"] == 0.9
    assert row["tb"] == 6.0            # 6 buy-side of 9


def test_an_open_bucket_is_not_aggregated(tmp_path, monkeypatch):
    monkeypatch.setattr(ws, "REPO", tmp_path)
    col = ws.Collector("xyz:GOLD")
    col.add(_trade(1))
    ws.flush_wal(col)
    assert ws.aggregate("xyz:GOLD", T0 + 100, {T0: 1}) == 0


def test_a_healthy_socket_still_reaches_the_wal(tmp_path, monkeypatch):
    """THE PRODUCTION DEFECT, 2026-08-13. The first version flushed ONLY
    on a disconnect, so the good case — a connection that never drops —
    wrote nothing at all: trades piled up in memory until
    MAX_BUFFERED_TRADES and the oldest were then dropped silently, while
    `systemctl status` said `active (running)` the whole time.

    An error path that is the ONLY path to durability makes correct
    operation the losing case.
    """
    monkeypatch.setattr(ws, "REPO", tmp_path)
    seen_mid_stream = []

    def _wal_lines():
        p = ws.wal_path("xyz:GOLD")
        return len(p.read_text().splitlines()) if p.exists() else 0

    class _Watching(_Socket):
        """Records what was DURABLE at each step. Asserting only on the
        final WAL would pass without the fix — run() flushes once on the
        way out — so the observation has to happen mid-stream."""

        def __aiter__(self):
            async def gen():
                for f in self.frames:
                    yield f
                    seen_mid_stream.append(_wal_lines())
            return gen()

    frames = [json.dumps({"channel": "trades", "data": [_trade(i)]})
              for i in range(4)]
    # No `boom`: the socket behaves PERFECTLY. That is the point.
    # started, la signature de démarrage, puis la 1re frame lisent T0 ;
    # tout le reste a dépassé la fenêtre. La dernière valeur se répète —
    # un `StopIteration` ferait échouer ce test pour une raison qui n'a
    # rien à voir avec ce qu'il mesure.
    stamps = [T0, T0, T0] + [T0 + ws.FLUSH_EVERY_S] * 6
    clock = iter(stamps)
    result = asyncio.run(ws.run(["xyz:GOLD"], lambda _u: _Watching(frames),
                                now_fn=lambda: next(clock, stamps[-1]),
                                stop_after=3, out=lambda _s: None))
    assert result["disconnects"] == 0
    # Nothing durable after the first frame (the window has not elapsed),
    # then the second frame's tick journals BOTH. Without the periodic
    # flush this list is [0, 0, 0].
    assert seen_mid_stream[:2] == [0, 2], seen_mid_stream
    # And the vitals exist WHILE IT LIVES — a health file written only at
    # death is a health file nobody can act on.
    vitals = json.loads(ws.health_path().read_text())
    assert vitals["disconnects"] == 0 and "buffered" in vitals


def test_sigterm_flushes_instead_of_dropping_the_buffer(tmp_path,
                                                        monkeypatch):
    """The daily restart sends SIGTERM. The first version set a flag
    nothing read — dead code wearing the shape of a guarantee — so a
    restart silently cost whatever sat in the buffer."""
    import signal as sig
    monkeypatch.setattr(ws, "REPO", tmp_path)
    col = ws.Collector("xyz:GOLD")
    col.add(_trade(1))
    col.add(_trade(2))
    ws._LIVE.clear()
    ws._LIVE["xyz:GOLD"] = col

    # `websockets` is not a test dependency, and main() returns early
    # without it — which would make this test green while asserting
    # nothing. Stub the module so main() reaches the wiring.
    import types
    monkeypatch.setitem(sys.modules, "websockets",
                        types.SimpleNamespace(connect=lambda _u: None))
    handlers = {}
    monkeypatch.setattr(ws.signal, "signal",
                        lambda s, h: handlers.__setitem__(s, h))
    monkeypatch.setattr(ws, "run", lambda *a, **k: (_ for _ in ()).throw(
        SystemExit(0)))                      # main() never reaches the loop
    try:
        ws.main([])
    except SystemExit:
        pass
    handler = handlers.get(sig.SIGTERM)
    assert handler is not None, "SIGTERM was never wired"

    # os._exit, not sys.exit: SystemExit would have to unwind a running
    # asyncio loop and an open socket, which is how the first deploy
    # watched `systemctl restart` time out with the unit stuck
    # `deactivating`. Stub it so the test survives its own subject.
    exited = []
    monkeypatch.setattr(ws.os, "_exit", lambda code: exited.append(code))
    handler(sig.SIGTERM, None)
    # 143 = terminated by SIGTERM: the exit systemd asked for, and the
    # one `Restart=on-failure` must NOT count against StartLimitBurst.
    assert exited == [143]
    assert len(ws.wal_path("xyz:GOLD").read_text().strip().splitlines()) == 2
    ws._LIVE.clear()


def test_the_aggregator_cron_line_does_not_hand_flock_an_assignment():
    """`flock` EXECS its command — no shell — so an inline `VAR=x` right
    after the lock path becomes the program NAME. The shipped line did
    that and every fire printed `flock: failed to execute PYTHONPATH=src`
    into cron.log for hours while looking installed."""
    # The block lives in the SHARED installer now — sourced by both
    # run-daily and the on-demand channel, so the two cannot drift.
    installer = (REPO / "deploy"
                 / "hlflow-install.sh").read_text(encoding="utf-8")
    line = [ln for ln in installer.splitlines() if "HLAGG_LINE=" in ln][0]
    assert "oi-hlagg.lock env PYTHONPATH=" in line, line
    assert "oi-hlagg.lock PYTHONPATH=" not in line, line


def test_the_unit_file_keeps_the_arbitrated_restart_policy():
    """The comex arbitrated AGAINST Restart=always: restart on a
    transient failure, die and stay dead on a persistent one, so a
    crash-loop is visible rather than green."""
    unit = (REPO / "deploy" / "hlflow.service").read_text(encoding="utf-8")
    # DIRECTIVES ONLY. The comment explains why Restart=always was
    # rejected and names it, so scanning the whole file would fail on
    # its own rationale — which is the kind of test that teaches people
    # to delete the explanation.
    directives = [ln.strip() for ln in unit.splitlines()
                  if ln.strip() and not ln.strip().startswith("#")]
    assert "Restart=on-failure" in directives
    assert not any(d.startswith("Restart=always") for d in directives)
    assert "StartLimitBurst=3" in directives
    # A stop that hangs is a deploy that hangs — the default 90s bound
    # was reached on the first deploy.
    assert any(d.startswith("TimeoutStopSec") for d in directives)
    assert any(d.startswith("MemoryMax") for d in directives)


def test_a_missing_library_exits_non_zero(monkeypatch, capsys):
    """A daemon that exits 0 without collecting anything is the silent
    death this whole design exists to prevent."""
    import builtins
    real = builtins.__import__

    def no_ws(name, *a, **k):
        if name == "websockets":
            raise ImportError("nope")
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_ws)
    assert ws.main([]) == 1
    assert "websockets" in capsys.readouterr().err


# ------------------ LE CONTRAT DE DURABILITÉ (siège comex, 2026-08-15)
#
# Mesuré en production : couverture médiane 0,601 sur 708 buckets, avec
# des valeurs jusqu'à 0,003 et un maximum à 1,000. Le dénominateur était
# bon — c'était de la PERTE. `aggregate` déclarait un bucket clos à
# l'instant où sa fenêtre se terminait, alors que le WAL n'est vidé que
# toutes les 30 s et que l'agrégateur est un PROCESSUS SÉPARÉ qui ne
# voit que le fichier. Chaque bucket était figé sur ce que le fichier
# contenait au passage, et jamais recalculé.
#
# Le siège a refusé ma marge de 30 s : « remplacer la marge temporelle
# par un marqueur explicite écrit par le daemon après chaque flush ».
# Une marge ment dès qu'un fsync traîne ; un marqueur ne ment pas.

def test_without_a_marker_nothing_is_declared_complete(tmp_path, monkeypatch):
    """SANS CONTRAT, LA PORTE EST FERMÉE. L'ancien code aurait agrégé ce
    bucket sur la seule foi de l'horloge."""
    monkeypatch.setattr(ws, "REPO", tmp_path)
    col = ws.Collector("xyz:GOLD")
    for i in range(9):
        col.add(_trade(i))
    ws.flush_wal(col)                      # écrit, mais AUCUN marqueur
    assert ws.aggregate("xyz:GOLD", T0 + 600, {T0: 9}) == 0
    assert ws.read_flushed("xyz:GOLD") == 0


def test_a_bucket_waits_for_its_own_end_to_be_durable(tmp_path, monkeypatch):
    """LE CŒUR DU DÉFAUT. Le marqueur est à T0+100, donc le bucket qui
    finit à T0+300 n'est PAS complet — même si l'horloge dit T0+600.
    C'est exactement le cas que l'ancien code agrégeait à moitié."""
    monkeypatch.setattr(ws, "REPO", tmp_path)
    col = ws.Collector("xyz:GOLD")
    for i in range(9):
        col.add(_trade(i))
    ws.flush_wal(col)
    ws.write_flushed("xyz:GOLD", T0 + 100)
    assert ws.aggregate("xyz:GOLD", T0 + 600, {T0: 9}) == 0
    # le marqueur avance : le bucket devient agrégeable, ENTIER
    ws.write_flushed("xyz:GOLD", T0 + 400)
    assert ws.aggregate("xyz:GOLD", T0 + 600, {T0: 9}) == 1
    row = json.loads(ws.bucket_path("xyz:GOLD").read_text().strip())
    assert row["seen"] == 9 and row["coverage"] == 1.0


def test_a_slow_fsync_cannot_truncate_a_bucket(tmp_path, monkeypatch):
    """LA LATENCE fsync, que le siège a demandé de simuler. Le daemon a
    reçu les neuf trades mais le vidage traîne : cinq sont sur le disque
    quand l'agrégateur passe. L'ancien code aurait écrit un bucket à
    5/9 = 0,556 — la médiane observée en production — et ne l'aurait
    JAMAIS recalculé."""
    monkeypatch.setattr(ws, "REPO", tmp_path)
    col = ws.Collector("xyz:GOLD")
    for i in range(5):
        col.add(_trade(i))
    ws.flush_wal(col)                      # cinq sur le disque
    for i in range(5, 9):
        col.add(_trade(i))                 # quatre encore en mémoire
    ws.write_flushed("xyz:GOLD", T0 + 100)  # durable seulement jusqu'à +100
    assert ws.aggregate("xyz:GOLD", T0 + 600, {T0: 9}) == 0, (
        "un bucket tronqué ne doit pas être écrit")
    ws.flush_wal(col)                      # le vidage finit par arriver
    ws.write_flushed("xyz:GOLD", T0 + 400)
    assert ws.aggregate("xyz:GOLD", T0 + 600, {T0: 9}) == 1
    row = json.loads(ws.bucket_path("xyz:GOLD").read_text().strip())
    assert row["coverage"] == 1.0, "et il est écrit ENTIER, pas à 0,556"


def test_the_daily_restart_does_not_leave_a_permanent_hole(tmp_path,
                                                           monkeypatch):
    """LE REDÉMARRAGE, l'autre moitié de ce que le siège a demandé.
    `run-daily` arrête le daemon tous les matins. Si le SIGTERM vidait
    le WAL sans avancer le marqueur, le bucket en cours resterait sous
    l'ancien marqueur — jamais agrégé, trou permanent créé par le
    déploiement lui-même."""
    src = (REPO / "deploy" / "hlflow_ws.py").read_text(encoding="utf-8")
    stop = src.split("def _stop(", 1)[1].split("os._exit", 1)[0]
    assert "flush_wal(col)" in stop and "write_flushed(col.coin" in stop
    assert stop.index("flush_wal(col)") < stop.index("write_flushed(col.coin"), (
        "le marqueur s'écrit APRÈS le fsync — l'ordre EST le contrat")
