"""What every call costs — all of them, and the ones we cannot price said out loud.

Vincent, 2026-08-13: *« Oui calcule le coût de tous les appels »*, after
the 30-day census reported 28.21 $ with **16 of 110 metric rows carrying
no cost at all**. A budget line that silently omits what it cannot price
is not a budget line; it is a floor presented as a total.

TWO DEFECTS THIS FILE HAD
-------------------------
1. **Only two models had rates.** Everything else fell back to Opus
   pricing, silently — so every `claude-fable-5` call (frontier consults,
   chart vision) was accounted at $5/$25 when Fable bills $10/$50. Our
   own books understated the most expensive model by half.
2. **The fallback was invisible.** `_RATES_BY_MODEL.get(model, default)`
   cannot be distinguished from a hit. An unpriced call now returns
   `None` and the caller MUST report it — the same discipline the fill
   census uses for a missing candle, and for the same reason: a
   defaulted number reads as a measurement.

RATES ARE DATED, BECAUSE THEY GO STALE
--------------------------------------
Every entry carries the date it was checked. A rate table with no date
is a table nobody can audit, and vendor prices moved twice this month
(Sonnet's intro pricing, Gemini's output cut from $9 to $7.50). The
readout prints `AS_OF` so a stale table announces itself instead of
quietly mispricing a quarter.
"""
from __future__ import annotations

#: The day every rate below was last checked against the vendor.
AS_OF = "2026-08-13"

#: ($/1M tokens): input, cache-write, cache-read, output.
#:
#: Anthropic cache multipliers are 1.25x input (write) and 0.1x input
#: (read). Other vendors bill a flat cached-input rate, carried in the
#: cache-read slot with the write slot equal to input — they do not
#: charge to write.
_RATES_BY_MODEL = {
    # Anthropic — the reference recorded in CLAUDE.md.
    "claude-fable-5": (10.0, 12.5, 1.0, 50.0),
    "claude-opus-5": (5.0, 6.25, 0.5, 25.0),
    "claude-opus-4-8": (5.0, 6.25, 0.5, 25.0),
    "claude-sonnet-5": (3.0, 3.75, 0.3, 15.0),
    "claude-haiku-4-5-20251001": (1.0, 1.25, 0.1, 5.0),
    # xAI. grok-4 is the panel voice; grok-4.5 serves the X harvest,
    # which also returns its OWN billed cost — preferred when present,
    # because a vendor's invoice beats our arithmetic.
    "grok-4": (3.0, 3.0, 3.0, 15.0),
    "grok-4.5": (2.0, 2.0, 0.5, 6.0),
    # Google. Output fell from $9.00 to $7.50 in 2026.
    "gemini-3.6-flash": (1.5, 1.5, 0.15, 7.5),
    # OpenAI.
    "gpt-5.2": (0.88, 0.88, 0.88, 7.0),
}

#: No default model. There WAS one, and it is why Fable was billed at
#: Opus rates for a month: a fallback that looks like a hit cannot be
#: audited. An unknown model is an honest hole, and a hole gets reported.
UNPRICED = None


def rate(model: str) -> "tuple | None":
    """The four rates for `model`, or None when we cannot price it."""
    return _RATES_BY_MODEL.get(model)


def price_tokens(model: str, tokens_in: int, tokens_out: int,
                 cache_write: int = 0, cache_read: int = 0) -> "float | None":
    """Cost in $ from RAW COUNTS, or None when the model has no rate.

    The panel path has counts rather than usage objects, and it is the
    path that was going unpriced — 42 calls in the last 30 days, the
    single biggest bucket in the census.
    """
    rates = rate(model)
    if rates is None:
        return UNPRICED
    return ((tokens_in or 0) * rates[0] + (cache_write or 0) * rates[1]
            + (cache_read or 0) * rates[2] + (tokens_out or 0) * rates[3]) / 1e6


def price_usages(usages, model: str) -> "float | None":
    """Cost of a list of `response.usage` objects, or None if unpriceable."""
    if rate(model) is None:
        return UNPRICED
    total = 0.0
    for u in usages:
        total += price_tokens(
            model, getattr(u, "input_tokens", 0) or 0,
            getattr(u, "output_tokens", 0) or 0,
            getattr(u, "cache_creation_input_tokens", 0) or 0,
            getattr(u, "cache_read_input_tokens", 0) or 0) or 0.0
    return total


def cost(usages, model: str = "claude-sonnet-5") -> float:
    """Back-compatible: the generation path's float-returning entry.

    Keeps returning a float because a brief must never fail to journal a
    metrics row over accounting. An unpriceable model yields 0.0 HERE and
    the caller's row carries the model, so the census can still name it —
    the reporting layer is where the hole has to be visible, not the
    hot path of a product run.
    """
    return price_usages(usages, model) or 0.0


def summarise(rows: list, product_of=None) -> dict:
    """Price a list of metric rows. Returns priced total AND the hole.

    `{"total_usd", "priced", "unpriced", "unpriced_models", "by_product"}`.
    `unpriced` is the count of rows carrying tokens we could not price;
    reporting it alongside the total is the whole point of this function.

    `product_of` resolves a row's product label. Injected rather than
    assumed: the weekly report derives it from more than the `product`
    field (older rows predate it), and two different answers to "which
    product is this row" is the twin-drift defect in a budget line.
    """
    total, priced, unpriced = 0.0, 0, 0
    models: dict = {}
    by_product: dict = {}
    for row in rows:
        product = (product_of(row) if product_of
                   else (row.get("product") or "?"))
        if isinstance(row.get("cost_usd"), (int, float)):
            total += float(row["cost_usd"])
            by_product[product] = by_product.get(product, 0.0) \
                + float(row["cost_usd"])
            priced += 1
            continue
        names = row.get("models") or ([row["model"]] if row.get("model")
                                      else [])
        t_in = row.get("tokens_in") or 0
        t_out = row.get("tokens_out") or 0
        if not names or not (t_in or t_out):
            continue                     # nothing billable recorded at all
        # Several models can serve one round. Without per-model counts the
        # honest split is even — and it is declared here rather than
        # hidden, because an invented split IS an invented number.
        share_in, share_out = t_in / len(names), t_out / len(names)
        row_cost, missed = 0.0, False
        for name in names:
            value = price_tokens(name, share_in, share_out)
            if value is None:
                missed = True
                models[name] = models.get(name, 0) + 1
            else:
                row_cost += value
        total += row_cost
        by_product[product] = by_product.get(product, 0.0) + row_cost
        if missed:
            unpriced += 1
        else:
            priced += 1
    return {"total_usd": round(total, 4), "priced": priced,
            "unpriced": unpriced,
            "unpriced_models": dict(sorted(models.items())),
            "by_product": {k: round(v, 4) for k, v in sorted(by_product.items())}}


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
