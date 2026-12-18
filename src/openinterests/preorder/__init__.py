"""THE PRE-ORDER REVIEW (epic-pre-order-review, technical design 2.0.0): the market map per coin and closed hour, the
facts, the selection into rows and the record. It reads market data and the account's own files; it never reaches an
order path, never refuses and never confirms. It may import `ideas.strategies` (the strategies guard covers the order
path's modules only)."""
