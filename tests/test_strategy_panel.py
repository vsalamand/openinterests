"""Le panneau Strategy Tester (Vincent, 2026-08-16 : « inspire-toi de
TradingView, ils ont bien étudié le sujet »).

Ce qui est asséré est ce qui rend le panneau digne de confiance : les
métriques sortent des maths qu'un trader attend de ces NOMS, la
population est celle de la north star par construction, une donnée
absente rend « — » et jamais un zéro inventé, et le cap de la liste est
affiché — jamais silencieux.
"""
from __future__ import annotations

import re

from openinterests.cards.report import realised_totals, strategy_stats
from openinterests.dashboard import _equity_svg, render_dashboard

NOW = 1786176000


def _state(cid, r, *, asset="BTC", direction="long", entry=100.0,
           exit_=101.0, mfe=0.5, mae=-0.2,
           filled="2026-08-10T10:00:00Z", resolved="2026-08-10T18:00:00Z",
           status="expired"):
    return {"card": {"card_id": cid, "asset": asset, "direction": direction,
                     "timeframe": "intraday"},
            "status": status, "r": r, "entry_ref": entry, "exit_price": exit_,
            "mfe_r": mfe, "mae_r": mae, "filled_ts": filled,
            "resolved_ts": resolved}


def test_the_metrics_carry_the_math_their_names_promise():
    """profit factor = gains bruts / |pertes brutes| ; payoff = gain
    moyen / |perte moyenne| ; avg trade = net / n. Les noms sont des
    standards — un chiffre qui ne colle pas au nom trahit le lecteur."""
    states = [_state("a", 2.0), _state("b", 1.0),
              _state("c", -1.0), _state("d", -0.5)]
    s = strategy_stats(states)
    assert s["net_r"] == 1.5 and s["n"] == 4
    assert s["pct_profitable"] == 50.0
    assert abs(s["profit_factor"] - 3.0 / 1.5) < 1e-9
    assert abs(s["avg_trade_r"] - 0.375) < 1e-9
    assert abs(s["payoff"] - 1.5 / 0.75) < 1e-9
    assert s["largest_win_r"] == 2.0 and s["largest_loss_r"] == -1.0
    assert s["avg_duration_h"] == 8.0


def test_the_panel_population_is_the_north_star_population():
    """Même fonction source (`realised_totals`), donc mêmes exclusions :
    no_fill et flat n'entrent pas, et le net du panneau EST le R cumulé
    du bandeau — les deux surfaces ne peuvent pas se contredire."""
    states = [_state("a", 1.0),
              {**_state("b", None, status="no_fill"), "r": None},
              _state("c", 0.7, direction="flat")]
    t = realised_totals(states)
    s = strategy_stats(states)
    assert s["net_r"] == t["cum_r"] == 1.0
    assert s["n"] == t["resolved"] == 1


def test_a_missing_excursion_renders_a_dash_never_a_zero():
    """Les cartes d'avant le 2026-07-30 n'ont pas de MFE/MAE. Un zéro
    inventé se lirait comme « aucune excursion », ce qui est faux."""
    states = [_state("old", 1.0, mfe=None, mae=None)]
    html = render_dashboard(states=states, spots={}, report="", now_ts=NOW)
    row = re.search(r"<tr><td class=\"k\">2026-08-10.*?</tr>", html)
    assert row and row.group(0).count("—") >= 2


def test_the_trade_list_caps_visibly_never_silently():
    states = [_state(f"c{i}", 0.1,
                     resolved=f"2026-07-{10 + i % 20:02d}T18:00:00Z")
              for i in range(35)]
    html = render_dashboard(states=states, spots={}, report="", now_ts=NOW)
    assert "+5 trade(s) plus ancien(s), non affichés" in html


def test_the_equity_curve_is_inline_svg_with_the_start_baseline():
    svg = _equity_svg([10_000, 10_100, 9_990, 10_050], 10_000)
    assert svg.startswith("<svg") and "polyline" in svg
    assert "stroke-dasharray" in svg          # la ligne de départ
    assert "http" not in svg                   # auto-contenu, pas de CDN
    assert _equity_svg([10_000], 10_000) == ""


def test_the_panel_appears_with_trades_and_not_without():
    with_trades = render_dashboard(states=[_state("a", 1.0)], spots={},
                                   report="", now_ts=NOW)
    assert "Performance" in with_trades
    assert "profit factor" in with_trades
    without = render_dashboard(states=[], spots={}, report="", now_ts=NOW)
    assert "profit factor" not in without
