"""`scripts/swap_probe.py`, the probe of a Mainnet swap (dossier 80, §6 and §11): each second, each address, its code
and its response time; the summary a swap is judged by. Run on a local server — no network."""
import datetime as dt
import http.server
import subprocess
import sys
import threading
import time
from pathlib import Path

from tests.ports import free_port

ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "scripts" / "swap_probe.py"
sys.path.insert(0, str(ROOT / "scripts"))
import swap_probe  # noqa: E402


def _file(tmp_path, rows):
    """A probe's file: (second, url, code, seconds) from 12:00:00."""
    f = tmp_path / "probe.tsv"
    t0 = dt.datetime(2026, 11, 30, 12, 0, 0, tzinfo=dt.timezone.utc)
    f.write_text("".join("%s\t%s\t%s\t%.3f\n" % ((t0 + dt.timedelta(seconds=s)).strftime("%Y-%m-%dT%H:%M:%S.%fZ"), u, c, d)
                         for s, u, c, d in rows))
    return f


def test_the_summary_counts_each_address_its_longest_run_of_errors_and_trading_s_closure(tmp_path):
    app, sign = "https://app.x/markets/", "https://sign.x/"
    rows = [(s, app, "200", 0.1) for s in range(10)]
    rows[3] = (3, app, "502", 0.2)
    rows[4] = (4, app, "000", 10.0)
    rows[8] = (8, app, "502", 0.3)
    rows += [(s, sign, "200" if s < 2 or s >= 7 else "502", 0.05) for s in range(9)] + [(9, sign, "302", 0.05)]
    f = _file(tmp_path, list(reversed(rows)))                                  # the answers come back in any order
    got = swap_probe.read(str(f))
    assert [c for _, c, _ in got[app]] == ["200", "200", "200", "502", "000", "200", "200", "200", "502", "200"]
    assert [(a.second, b.second, s) for a, b, s in swap_probe.runs(got[app])] == [(3, 5, 2.0), (8, 9, 1.0)]
    closed = swap_probe.runs(got[sign])
    assert [(a.second, s) for a, _, s in closed] == [(2, 5.0), (9, 0.05)]      # the last run ends with its own answer
    text = swap_probe.summary(str(f))
    assert f"{app}\n  requests 10; not 200: 000 x1, 502 x2; longest run not 200: 2.0 s; seconds p50 0.100, p95 10.000, max 10.000" in text
    assert f"{sign}\n  requests 10; not 200: 302 x1, 502 x5; longest run not 200: 5.0 s" in text
    assert f"trading closed, as {sign} tells it:" in text and "12:00:02.000 -> 12:00:07.000  5.0 s" in text
    assert text.count("trading closed") == 1


def test_an_address_that_never_fails_reads_no_error_and_trading_never_closed(tmp_path):
    f = _file(tmp_path, [(s, "https://sign.x/", "200", 0.02) for s in range(3)])
    text = swap_probe.summary(str(f))
    assert "not 200: none; longest run not 200: 0.0 s" in text and "tells it: never" in text


def test_the_probe_asks_each_address_until_its_stop_file_and_writes_code_and_time_a_redirect_not_followed(tmp_path):
    """On a local server: /app/ answers 200, /sign/ 502 three times from its fourth request then 200 again, /moved/ a
    redirect (written 302, its target never asked), a closed port no answer (000)."""
    seen, lock = {}, threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            with lock:
                n = seen[self.path] = seen.get(self.path, 0) + 1
            code = {"/app/": 200, "/moved/": 302, "/target/": 200}.get(self.path, 502 if 4 <= n <= 6 else 200)
            self.send_response(code)
            if code == 302:
                self.send_header("Location", "/target/")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    port, closed = free_port(), free_port()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    out, until = tmp_path / "out.tsv", tmp_path / "stop"
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen([sys.executable, str(PROBE), "--out", str(out), "--until-file", str(until), "--interval", "0.2",
                             "--timeout", "5", "--url", f"{base}/app/", "--url", f"{base}/sign/", "--url", f"{base}/moved/",
                             "--url", f"http://127.0.0.1:{closed}/"])
    try:
        deadline = time.monotonic() + 60
        while seen.get("/sign/", 0) < 8:                                       # the stop is the server's count, not a delay
            assert time.monotonic() < deadline and proc.poll() is None, seen
            time.sleep(0.05)
        until.write_text("")
        assert proc.wait(timeout=30) == 0
    finally:
        proc.kill()
        server.shutdown()
    rows = swap_probe.read(str(out))
    assert set(rows) == {f"{base}/app/", f"{base}/sign/", f"{base}/moved/", f"http://127.0.0.1:{closed}/"}
    assert {c for _, c, _ in rows[f"{base}/app/"]} == {"200"}
    assert [c for _, c, _ in rows[f"{base}/sign/"]].count("502") == 3 and len(rows[f"{base}/sign/"]) >= 8
    assert {c for _, c, _ in rows[f"{base}/moved/"]} == {"302"} and "/target/" not in seen
    assert {c for _, c, _ in rows[f"http://127.0.0.1:{closed}/"]} == {"000"}
    assert all(0 <= s < 5 for samples in rows.values() for _, _, s in samples)
    done = subprocess.run([sys.executable, str(PROBE), "--summary", str(out), "--sign", "/sign/"],
                          capture_output=True, text=True)
    assert done.returncode == 0 and "502 x3" in done.stdout and f"trading closed, as {base}/sign/ tells it:" in done.stdout


def test_an_answer_other_than_200_says_which_page_gave_it(tmp_path):
    """Swap of ff84a4a1 (2026-11-30): the asset page answered 503 nine seconds; a local reproduction read the desk's
    « Reconnecting… » (scripts/machine/dashboard_server.py `_restarting`, Retry-After 3) while the app restarts, never the
    app's « Busy ». The probe writes which page answered, so the next authorised swap proves it on Mainnet."""
    pages = {"/reconnecting/": (503, "<!doctype html><title>OpenInterests</title><p>Reconnecting…</p>", {"Retry-After": "3"}),
             "/busy/": (503, "<!doctype html><title>Busy</title><p>Busy.</p>", {}),
             "/proxy/": (502, "", {}), "/ok/": (200, "<title>x</title>", {})}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            code, body, headers = pages[self.path]
            data = body.encode()
            self.send_response(code)
            for k, v in headers.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    port = free_port()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{port}"
        kinds = {p: swap_probe.ask(base + p, 5)[2] for p in pages}
        assert kinds == {"/reconnecting/": "reconnecting", "/busy/": "busy", "/proxy/": "proxy", "/ok/": "-"}
        assert swap_probe.ask(f"http://127.0.0.1:{free_port()}/", 2)[2] == "none"
    finally:
        server.shutdown()
    f = tmp_path / "p.tsv"
    f.write_text("2026-11-30T12:00:00.000000Z\thttps://app.x/asset/btc/\t503\t0.070\treconnecting\n"
                 "2026-11-30T12:00:01.000000Z\thttps://app.x/asset/btc/\t503\t0.001\tbusy\n"
                 "2026-11-30T12:00:02.000000Z\thttps://app.x/asset/btc/\t200\t1.000\t-\n"
                 "2026-11-30T12:00:03.000000Z\thttps://app.x/asset/btc/\t502\t0.500\n")   # a file of the first version
    text = swap_probe.summary(str(f))
    assert "not 200: 502 x1, 503 busy x1, 503 reconnecting x1" in text
