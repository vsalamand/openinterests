from __future__ import annotations

# ($/1M tokens): input, cache-write (1.25x input), cache-read (0.1x input), output.
_RATES_BY_MODEL = {
    "claude-opus-4-8": (5.0, 6.25, 0.5, 25.0),
    "claude-sonnet-5": (3.0, 3.75, 0.3, 15.0),
}
_DEFAULT_MODEL = "claude-opus-4-8"


def cost(usages, model: str = _DEFAULT_MODEL) -> float:
    """Sum the $ cost of a list of `response.usage` objects for the given model."""
    rates = _RATES_BY_MODEL.get(model, _RATES_BY_MODEL[_DEFAULT_MODEL])
    total = 0.0
    for u in usages:
        ci = getattr(u, "cache_creation_input_tokens", 0) or 0
        cr = getattr(u, "cache_read_input_tokens", 0) or 0
        total += (u.input_tokens * rates[0] + ci * rates[1]
                  + cr * rates[2] + u.output_tokens * rates[3]) / 1e6
    return total


class CostTracker:
    """Wraps an Anthropic client, recording each call's usage for cost accounting."""

    def __init__(self, real):
        self._real, self.usages = real, []

    def __getattr__(self, name):
        return getattr(self._real, name)

    @property
    def messages(self):
        outer = self

        class _M:
            def parse(self, **kw):
                r = outer._real.messages.parse(**kw)
                outer.usages.append(r.usage)
                return r

            def create(self, **kw):
                r = outer._real.messages.create(**kw)
                outer.usages.append(r.usage)
                return r
        return _M()
