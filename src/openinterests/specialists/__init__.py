"""SPECIALISTS — the families a specialist can follow, and their declarations.

A FAMILY is a small pure module: it DECLARES its parameters, its data needs,
the facts it can state and how its exits behave, and it CALCULATES, from
closed candles, either a setup with its plan in levels and dates, or the
reason it stays silent. Nothing else in the product knows how a family
thinks: the admin tool reads the declaration, the pilot calls `evaluate`,
and the card, the journal and the engine only see facts and a plan.

Contract: `docs/machine/MVP2-SPECIALIST-CONTRACT.md` §2, §6, §10.
"""
