"""A BROWSER TEST READS A COMMON PAGE WITH ITS ACCOUNT'S PART IN PLACE (plan A3, lot 2): each navigation of a page waits
until `<html data-oi-part="wait">` is gone — at most 5 s: a page whose part never comes shows the product's setting, and
the test reads that. Installed for every test by `tests/conftest.py` (kept apart: the conftest tells a browser test by
the word its fixtures' source holds)."""
from __future__ import annotations

from contextlib import contextmanager

PART_WAITING = "document.documentElement.getAttribute('data-oi-part')!=='wait'"
NAVIGATIONS = ("goto", "reload", "go_back", "go_forward", "wait_for_url")


@contextmanager
def patched():
    try:
        from playwright.sync_api._generated import Page
    except ImportError:
        yield
        return
    kept = {n: getattr(Page, n) for n in NAVIGATIONS}

    def waiting(original):
        def go(self, *a, **k):
            got = original(self, *a, **k)
            try:
                self.wait_for_function(PART_WAITING, timeout=5000)
            except Exception:                            # noqa: BLE001 — a closed page, a page never filled: as is
                pass
            return got
        return go
    for n, f in kept.items():
        setattr(Page, n, waiting(f))
    try:
        yield
    finally:
        for n, f in kept.items():
            setattr(Page, n, f)


def part_desk(root):
    """A DESK THAT ANSWERS ONLY THE ACCOUNT'S PART (`/api/account/part`, read now from `root`'s scene account), for a
    test serving the common pages beside the editor — started, its server returned (`.shutdown()` it)."""
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Part(BaseHTTPRequestHandler):
        def do_GET(self):
            from openinterests.account import files as account_files
            from openinterests.research.momentum_breakout import pages as mpages
            from tests.conftest import SCENE_ACCOUNT
            if not self.path.startswith("/api/account/part"):
                self.send_response(404)
                self.end_headers()
                return
            with account_files.account(account_files.configured(root) or SCENE_ACCOUNT):
                data = json.dumps(mpages.account_part(root, None)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            return
    server = ThreadingHTTPServer(("127.0.0.1", 0), Part)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
