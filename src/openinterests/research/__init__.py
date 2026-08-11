"""Research-integrity primitives (docs/RESEARCH-INTEGRITY.md, chantier A).

Nothing here reads a market, publishes anything, or costs an API call: the
modules are pure functions over rows an instrument already produced. They
exist so the failure that killed T1 sweep-reclaim — a real population split
present in the data and absent from the aggregate — becomes a build failure
instead of a paragraph nobody executes.
"""
