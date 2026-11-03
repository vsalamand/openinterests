"""CONTROLLING TIME IN A PAGE UPDATED IN PLACE (revue-produit-ux §4 bis): hold a request, release it later, or answer
it with a state captured before — so that a test reproduces a delayed, inverted or overlapping answer instead of
waiting for one."""
from __future__ import annotations


class Held:
    """The requests of `pattern` held from the `first`-th on (1-based), all of them when `count` is None; the others go
    through. `release(i)` lets the i-th held go as the desk answers now; `answer(i, body)` answers it with `body`."""

    def __init__(self, page, pattern: str, *, first: int = 1, count: "int | None" = 1):
        self.routes, self.seen = [], 0
        self.first, self.count = first, count

        def handler(route):
            self.seen += 1
            held = self.seen >= self.first and (self.count is None or len(self.routes) < self.count)
            if held:
                self.routes.append(route)
            else:
                route.continue_()
        page.route(pattern, handler)

    def wait(self, page, n: int = 1) -> None:
        while len(self.routes) < n:
            page.wait_for_timeout(50)

    def release(self, i: int = 0) -> None:
        self.routes[i].continue_()

    def answer(self, i: int, body: str) -> None:
        self.routes[i].fulfill(status=200, content_type="application/json", body=body)
