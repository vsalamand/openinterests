"""THE MARKET VIEW — the frozen UX of 2026-10-05 (reviews `09-screener-home`, boards 07,
08, 09, 10, 12, 13, 14): one page per market, with its plan or its trade running when
there is one (one position at most per market), the standard view otherwise.

Top to bottom: back; the market as Hyperliquid names it and its price; the position's
state when a trade runs; Hyperliquid's market bar; the chart and its timeframes; the
strategy (a selector, read only on a trade) just above the trade block; the trade
block — its bases written (risk and reward in % of the $500 capital, the leverage on
the Testnet account) and, before the order, its worst case at the buy limit; the
orders; the reasons; the market's order history. A plan ends: the view goes back to
its standard state, the ended plan stays in the history.
"""
from __future__ import annotations

import json
import os
import urllib.request
import re
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import ROUND_HALF_UP, Decimal

from openinterests.market import capture as cap
from openinterests.market import chart
from openinterests.app import ui
from openinterests.app.trade_view import CSS as _V6_CSS, cvd_param as _cvd_param
from openinterests.orders.record import ms

D = Decimal
h, price_text, volume_text, paris = ui.h, ui.price_text, ui.volume_text, ui.paris
TESTNET_INFO = "https://api.hyperliquid-testnet.xyz/info"


def net_tag() -> str:
    """THE PAGE'S LIVE STREAM OF THE CIRCUIT'S PRICES (`ui.py`): « test » on Testnet, « main » on Mainnet (M1)."""
    from openinterests.execution import network
    return "test" if network.current() == network.TESTNET else "main"


def circuit_info() -> str:
    """THE CIRCUIT'S NETWORK'S PUBLIC `info` (Mainnet readiness plan, M1): the account, its book and its marks are
    read there — Testnet's or Mainnet's, as the units declare."""
    from openinterests.execution import network
    return network.info_url(network.current())
BACK = '<svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"></path></svg>'
CHEV = '<svg class="chev" viewBox="0 0 8 14"><path d="M1 1l6 6-6 6"></path></svg>'

CSS = """
.chev{height:14px;fill:none;flex:none}
.hrow{display:flex;align-items:center;gap:12px;padding:12px 16px 0}
.hrow .mid{flex:1;min-width:0}.hrow .end{text-align:right}
.chartbox{height:300px;margin-top:12px}
.tfbar{display:flex;gap:6px;padding:8px 16px 0}
/* THE CHART ON ITS OWN SURFACE, ITS TIMEFRAMES ABOVE IT (Vincent, 2026-10-16): the blocks' surface and margins */
.chartcard{margin:12px 16px 0;padding:10px 0 4px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-chip);overflow:hidden}
.chartcard .tfbar{padding:0 10px 10px}.chartcard .chartbox{margin-top:0}
.tfbar button{min-width:48px;min-height:36px;border-radius:8px;border:1px solid var(--oi-line2);background:transparent;
 color:var(--oi-soft);font:500 var(--oi-fs-sm) 'IBM Plex Sans',system-ui,sans-serif}
.tfbar button.on{background:var(--oi-text);color:var(--oi-bg);border-color:var(--oi-text)}.tfbar button.off{opacity:.4}
.dock .decide{margin:0;padding:0;border:0;background:none}
.dock .decide h3{margin:0 0 4px;font-size:var(--oi-fs-md);font-weight:600;text-align:center}
.dock .decide p{margin:0 0 8px;font-size:var(--oi-fs-sm);color:var(--oi-sub);text-align:center}
.dock .decide .ok{color:var(--oi-up)}
.dock .decide .row2{display:flex;gap:8px}
.dock .decide button{flex:1;min-height:48px;border-radius:12px;font:600 var(--oi-fs-lg) 'IBM Plex Sans',system-ui,sans-serif}
.dock .decide .go{background:var(--oi-up);border:1px solid var(--oi-up);color:#06210F}
.dock .decide .no{background:transparent;border:1px solid var(--oi-line2);color:var(--oi-text)}
.dock .decide .cl{background:transparent;border:1px solid var(--oi-line2);color:var(--oi-down);font-weight:500}
.dock .decide button:disabled{opacity:.35}.dock .decide.busy{pointer-events:none}
.dock .decide button.doing:disabled{opacity:1}
.dock .decide .lines{font-size:var(--oi-fs-sm);color:var(--oi-soft);margin-bottom:8px}
@media(min-width:900px){.page .dock{max-width:976px;margin-left:auto;margin-right:auto}}
"""
#: AFTER the mock's rules: the decision panel's warning is a line, not the « why » card.
#: THE POSITION FIRST AND ONE MARKET FIGURE AT A TIME (Vincent, 2026-10-06).
POSITION_CSS = """
.mkt{margin:14px 16px 0;padding:14px 16px;border-radius:16px;background:#121214;border:1px solid #26262B;display:block}
.mkt h3{margin:0 0 10px;font-size:var(--oi-fs-xs);font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--oi-sub)}
.mkt .mg{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px 8px}
.mkt .mg{text-align:left}.mkt .mg div{font-size:var(--oi-fs-sm);color:var(--oi-sub);white-space:nowrap;min-width:0;text-align:left}
.mkt .mg i{display:block;font-style:normal}.mkt .mg b{display:block;font-size:var(--oi-fs-md);font-weight:500;color:var(--oi-text);margin-top:2px;font-variant-numeric:tabular-nums}
.mkt .mg div:nth-child(3n+2){text-align:center}.mkt .mg div:nth-child(3n){text-align:right}
.mkt .mg b.pos{color:var(--oi-up)}.mkt .mg b.neg{color:var(--oi-down)}
.held{margin:10px 16px 0;padding:16px;border-radius:16px;background:#121214;border:1px solid #26262B}
.held .ph{display:flex;justify-content:space-between;align-items:center;gap:8px}
.held .tag{font-size:var(--oi-fs-sm);font-weight:600;color:var(--oi-up);background:#12301D;border-radius:6px;padding:3px 8px}
.held .tag.short{color:var(--oi-down);background:#2A1418}
.held .ph b{font-size:var(--oi-fs-xxl);font-weight:600;color:var(--oi-up);font-variant-numeric:tabular-nums}
.held.loss .ph b{color:var(--oi-down)}
.held .hrs{margin-top:12px;border-top:1px solid #26262B}
.held .hr{display:flex;justify-content:space-between;gap:12px;padding:9px 0;border-bottom:1px solid #1C1C20;font-size:var(--oi-fs-md)}
.held .hr:last-child{border-bottom:0;padding-bottom:0}
.held .hr span{color:var(--oi-sub)}.held .hr b{font-weight:500;color:var(--oi-text);font-variant-numeric:tabular-nums;text-align:right}
.held .hr b.pos{color:var(--oi-up)}.held .hr b.neg{color:var(--oi-down)}.held .hr b .ok{color:var(--oi-up)}
.olink{display:flex;justify-content:space-between;align-items:center;margin:10px 16px 0;padding:14px 16px;min-height:44px;
 box-sizing:border-box;border-radius:14px;background:#121214;border:1px solid #26262B;color:var(--oi-text);text-decoration:none;font-size:var(--oi-fs-md)}
.olink .sec{display:flex;align-items:center;gap:8px;font-size:var(--oi-fs-sm)}

.held .ph .pr{text-align:right}.held .ph .pr em{display:block;font-style:normal;font-size:var(--oi-fs-sm);color:var(--oi-sub);margin-top:2px}
.held .hr b span{font:inherit;color:inherit}
.held details.more{margin-top:4px}.held details.more summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;
 align-items:center;min-height:40px;font-size:var(--oi-fs-sm);color:var(--oi-sub)}.held details.more summary::-webkit-details-marker{display:none}
.held details.more .hrs{margin-top:0}
details.fold summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;min-height:44px}
details.fold summary::-webkit-details-marker{display:none}details.fold summary h3{margin:0;flex:1;padding-bottom:12px}details.fold summary .chev{margin-right:14px}details.fold[open] summary h3{padding-bottom:4px}
.wl{display:flex;justify-content:space-between;gap:10px;margin-top:12px;padding-top:10px;border-top:1px dashed var(--oi-line2);font-size:var(--oi-fs-sm)}
.wl span{color:var(--oi-sub)}.wl b{font-weight:500;color:var(--oi-text);text-align:right;font-variant-numeric:tabular-nums}
@media(min-width:900px){.tgrid{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);gap:16px;align-items:start;margin:0 16px}
 .tgrid .tchart .chartbox{margin-top:12px}.tgrid .tchart .chartcard .chartbox{margin-top:0}.tgrid .held,.tgrid .olink,.tgrid .chartcard{margin-left:0;margin-right:0}
 .tgrid .tside{padding-top:2px}}
.mstrip{display:flex;gap:18px;overflow-x:auto;scrollbar-width:none;margin:8px 16px 0;padding:2px 0 4px;-webkit-overflow-scrolling:touch}
.mstrip::-webkit-scrollbar{display:none}.mstrip div{flex:none;font-size:var(--oi-fs-xs);color:var(--oi-sub);white-space:nowrap}
.mstrip i{display:block;font-style:normal}.mstrip b{display:block;font-size:var(--oi-fs-sm);font-weight:500;color:var(--oi-text);font-variant-numeric:tabular-nums;margin-top:1px}
.mstrip b.pos{color:var(--oi-up)}.mstrip b.neg{color:var(--oi-down)}
@media(min-width:900px){.mstrip{justify-content:space-between}}
.held details.more summary .chev{transform:rotate(90deg);transition:transform .15s}.held details.more[open] summary .chev{transform:rotate(-90deg)}
details.fold summary .chev{transform:rotate(90deg);transition:transform .15s}details.fold[open] summary .chev{transform:rotate(-90deg)}
@media(min-width:900px){.tgrid .tchart .chartbox{height:430px}}
.held .until{font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.held.plan .hrs{margin-top:12px}.held.off .tag{color:var(--oi-sub);background:#1C1C20}
.bact{margin-top:14px}.bact .decide{margin:0;padding:0;border:0;background:none}
.held.plan .bact{min-height:124px}
.bact .steps{margin:0;border:0}.bact .steps .hr{border:0;padding:6px 0}.bact .steps b.ok{color:var(--oi-up)}
.bact .steps b.wait{color:var(--oi-sub)}.bact .steps b.no{color:#55555A}
.bact .decide h3{margin:0 0 6px;font-size:var(--oi-fs-md);font-weight:600}.bact .decide p{margin:0 0 8px;font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.bact .decide .why{margin:0 0 8px;padding:0;border:0;background:none;color:var(--oi-amber);font-size:var(--oi-fs-sm)}
.bact .decide .ok{color:var(--oi-up)}.bact .decide .row2{display:flex;gap:8px}
.bact .decide button{flex:1;min-height:48px;border-radius:12px;font:600 var(--oi-fs-lg) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.bact .decide .go{background:var(--oi-up);border:1px solid var(--oi-up);color:#06210F}
.bact .decide .no{background:transparent;border:1px solid var(--oi-line2);color:var(--oi-text)}
.bact .decide .cl{background:transparent;border:1px solid #3A2228;color:var(--oi-down);font-weight:500}
.bact .decide .row3{display:flex;gap:8px;margin-bottom:8px}.bact .decide .mv{min-height:44px;font-size:var(--oi-fs-md);font-weight:500;background:transparent;border:1px solid var(--oi-line2);color:var(--oi-text)}
.bact .decide .mvin{display:flex;gap:8px;margin-bottom:8px}.bact .decide .mvin input{flex:1;min-width:0;min-height:44px;padding:0 12px;border-radius:12px;border:1px solid var(--oi-line2);background:#0B0B0D;color:var(--oi-text);font:500 var(--oi-fs-lg) 'IBM Plex Sans',system-ui,sans-serif}
.bact .decide .mvs{margin:0 0 10px}.bact .decide .mvs .hr{border:0;padding:5px 0}.bact .decide .mvs b.amb{color:var(--oi-amber)}
.bact .decide button:disabled{opacity:.35;cursor:default}.bact .decide button.doing:disabled{opacity:1}
.bact .decide.busy{pointer-events:none}
.crit2{grid-template-columns:18px minmax(0,1fr) auto auto;column-gap:12px}
.crit2 .ch{font-size:var(--oi-fs-xs);letter-spacing:.06em;text-transform:uppercase;color:var(--oi-dim)}.crit2 .ch.r{text-align:right}
.crit2 .now{color:var(--oi-soft)}.crit2 .rule{grid-column:2/5}
/* HOVER AND FOCUS on everything one can press (Vincent, 2026-10-06) */
a.row,.ord,.olink,.backbtn,.tfbar button,.fchip,.iconbtn,.mstat,details summary,.bact button{transition:background .12s,border-color .12s,opacity .12s}
@media(hover:hover){a.row:hover,a.ord:hover,.olink:hover{background:#17171A}.backbtn:hover,.iconbtn:hover{background:#26262B}
 .tfbar button:not(.on):hover{border-color:#4A4A52;color:var(--oi-text)}.fchip:hover{border-color:#4A4A52}
 .bact .decide .go:not(:disabled):hover{background:#5EE896}.bact .decide .cl:not(:disabled):hover{border-color:var(--oi-down)}
 .bact .decide .no:hover{border-color:#4A4A52}details summary:hover h3{color:var(--oi-soft)}.tabs a:hover,.desk a:hover{color:var(--oi-text)}}
a:focus-visible,button:focus-visible,summary:focus-visible{outline:2px solid var(--oi-blue);outline-offset:2px;border-radius:8px}
.crit2{grid-template-columns:16px minmax(96px,1fr) auto auto;column-gap:10px}
@media(max-width:480px){.crit2{font-size:var(--oi-fs-sm)}.crit2 .val{font-size:var(--oi-fs-sm)}}
.crit2 .now small{display:block;font-size:var(--oi-fs-xs);color:var(--oi-dim)}
"""
#: AN ORDER THAT CANNOT LEAVE: Approve unmistakably off, neutral grey, never green-tinted (Vincent, 2026-10-13)
OFF_CSS = ".bact .decide .go:disabled,.dock .decide .go:disabled{background:#1F1F23;border-color:var(--oi-line2);color:var(--oi-dim);opacity:1}"
DOCK_LAST = ".dock .decide .why{margin:0 0 8px;padding:0;border:0;background:none;color:var(--oi-amber);font-size:var(--oi-fs-sm);text-align:center}"


MOCK_CSS = '''
.btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:44px;padding:0 14px; border-radius:10px;border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-text);font:inherit;font-weight:500;font-size:var(--oi-fs-md)}
.btn svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.btn.wide{flex:1 1 0}
.btn.go{background:var(--oi-up);border-color:var(--oi-up);color:#06210F;font-weight:600}
.btn.no{background:transparent}
.btn.ghost{background:transparent;border-color:var(--oi-line2);color:var(--oi-soft)}
.btn[disabled]{opacity:.45}
.backbtn{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;margin:12px 0 0 12px; border-radius:22px;background:#1B1B1F;border:1px solid var(--oi-line2);color:var(--oi-text)}
.backbtn svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
.hrow{border-top:0;padding-top:12px}
.hrow .logo,.hrow .mono{width:52px;height:52px;border-radius:26px}
.hrow .name{font-size:var(--oi-fs-xl)}
.hrow .px{font-size:var(--oi-fs-xl);font-weight:600}
.fchip{display:inline-flex;align-self:flex-start;align-items:center;gap:6px;min-height:36px;margin:12px 16px 0;padding:0 12px;border-radius:18px; border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-text);font-family:inherit;font-size:var(--oi-fs-md);font-weight:500}
.fchip svg{width:14px;height:14px;stroke:var(--oi-sub);fill:none;stroke-width:2}
.ihead{display:flex;align-items:center;gap:12px;padding:6px 16px 0}
.ihead .logo,.ihead .mono{width:48px;height:48px;border-radius:24px}
.chart{display:block;width:100%;margin-top:10px}
.tf{display:flex;gap:6px;padding:8px 16px 0}
.tf button{min-width:48px;min-height:36px;border-radius:8px;border:1px solid var(--oi-line2);background:transparent; color:var(--oi-sub);font:inherit;font-size:var(--oi-fs-sm);font-weight:500}
.tf button.on{background:var(--oi-text);color:var(--oi-bg);border-color:var(--oi-text)}
.card{margin:14px 16px 0;border:1px solid var(--oi-chip);border-radius:12px;background:var(--oi-panel);overflow:hidden}
.card h3{margin:0;padding:12px 14px 4px;font-size:var(--oi-fs-sm);font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--oi-sub)}
.dock{position:sticky;bottom:0;margin-top:16px;padding:10px 16px 18px;background:var(--oi-bg); border-top:1px solid rgba(255,255,255,.09);display:flex;flex-direction:column;gap:8px}
.dock p{margin:0;font-size:var(--oi-fs-sm);color:var(--oi-sub);text-align:center}
.dock .btns{display:flex;gap:8px}
.tc{margin:14px 16px 0;border:1px solid #26262B;border-radius:16px;background:#121214;padding:16px 16px 14px}
.tc .rk{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));align-items:start;margin-top:14px;gap:8px}
.tc .rk i{display:block;font-style:normal;font-size:var(--oi-fs-xs);letter-spacing:.06em;text-transform:uppercase;color:var(--oi-sub)}
.tc .rk b{display:block;font-size:var(--oi-fs-xxl);font-weight:600;line-height:1.1;margin-top:3px;font-variant-numeric:tabular-nums}
.tc .rk span{display:block;font-size:var(--oi-fs-sm);color:var(--oi-sub);margin-top:3px;font-variant-numeric:tabular-nums}
.tc .rk .m{text-align:center}
.tc .rk .e{text-align:right}
.tc .rk .tcrr{color:var(--oi-up)}
.tc.off .rk b{color:var(--oi-sub)}
.tc .tchead{display:flex;justify-content:space-between;align-items:center;gap:10px}
.tc .size{font-size:var(--oi-fs-sm);color:var(--oi-soft);font-variant-numeric:tabular-nums}
.tc .big .tcrr{color:var(--oi-up)}
.tc.off .big .tcrr{color:var(--oi-sub)}
.tc .bases{font-size:var(--oi-fs-sm);color:var(--oi-sub);margin-top:10px;line-height:1.4}
.tc .tag{display:inline-block;font-size:var(--oi-fs-sm);font-weight:600;padding:3px 8px;border-radius:6px;background:#13241A;color:var(--oi-up)}
.tc .big{display:flex;justify-content:space-between;align-items:flex-end;margin-top:12px;gap:12px}
.tc .big b{display:block;font-size:var(--oi-fs-xxl);font-weight:600;letter-spacing:-.01em;font-variant-numeric:tabular-nums;line-height:1.1}
.tc .big span{display:block;font-size:var(--oi-fs-sm);color:var(--oi-sub);margin-top:4px}
.tc .big .r{text-align:right}
.tc .lv{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px dashed #2E2E34;margin-top:14px;padding-top:12px;gap:8px}
.tc .lv div{font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.tc .lv b{display:block;font-size:var(--oi-fs-lg);font-weight:500;color:var(--oi-text);margin-top:2px;font-variant-numeric:tabular-nums}
.tc .lv .m{text-align:center}
.tc .lv .e{text-align:right}
.tc.off .tag{background:#1B1B1F;color:var(--oi-sub)}
.timer{padding:10px 16px 0;font-size:var(--oi-fs-md);color:var(--oi-soft)}
.trail{margin:14px 16px 0;padding:14px;border-radius:12px;border:1px solid var(--oi-chip);background:var(--oi-panel)}
.trail .th{display:flex;align-items:center;justify-content:space-between;gap:10px}
.trail h4{margin:0;font-size:var(--oi-fs-lg)}
.trail .st{font-size:var(--oi-fs-xs);font-weight:600;letter-spacing:.06em;text-transform:uppercase;padding:3px 8px;border-radius:5px;background:#1B1B1F;color:var(--oi-soft)}
.trail p{margin:8px 0 0;font-size:var(--oi-fs-md);color:#B8B8B2;line-height:1.45}
.trail .fig{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:12px}
.trail .fig div{font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.trail .fig b{display:block;font-size:var(--oi-fs-lg);font-weight:500;color:var(--oi-text);margin-top:2px;font-variant-numeric:tabular-nums}
.btn.close{background:transparent;border-color:var(--oi-down);color:var(--oi-down);font-weight:600}
.cmp3{display:grid;grid-template-columns:minmax(0,1fr) auto auto;font-size:var(--oi-fs-md)}
.cmp3>div{padding:8px 14px;border-top:1px solid rgba(255,255,255,.05);font-variant-numeric:tabular-nums}
.cmp3 .hd{border-top:0;font-size:var(--oi-fs-xs);letter-spacing:.07em;text-transform:uppercase;color:#7A7A76}
.cmp3 .r{text-align:right;white-space:nowrap}
.cmp3 .was{color:var(--oi-sub)}
.cmp3 .ok::before{content:"✓ ";color:var(--oi-up);font-weight:600}
.cmp3 .ko::before{content:"✗ ";color:var(--oi-down);font-weight:600}
.cmp3 .na::before{content:"· ";color:var(--oi-dim)}
.note2{padding:2px 14px 12px;font-size:var(--oi-fs-sm);color:#7A7A76}
.mkt{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px 8px;margin:14px 16px 0;padding:16px; border-radius:16px;background:#121214;border:1px solid #26262B}
.mkt div{font-size:var(--oi-fs-sm);color:var(--oi-sub);white-space:nowrap}
.mkt b{display:block;font-size:var(--oi-fs-lg);font-weight:500;color:var(--oi-text);margin-top:2px;font-variant-numeric:tabular-nums}
.mkt div:nth-child(3n+2){text-align:center}
.mkt div:nth-child(3n){text-align:right}
.mkt.wide{grid-template-columns:repeat(6,minmax(0,1fr))}
.mkt.wide div{text-align:center}
.mkt.wide div:first-child{text-align:left}
.mkt.wide div:last-child{text-align:right}
.mkt b.pos{color:var(--oi-up)}
.mkt b.neg{color:var(--oi-down)}
.posblk{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:12px 16px 0;padding:14px 16px; border-radius:14px;background:#0F1A13;border:1px solid #1E3A28}
.posblk i{display:block;font-style:normal;font-size:var(--oi-fs-xs);font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--oi-up)}
.posblk span{display:block;font-size:var(--oi-fs-sm);color:var(--oi-sub);margin-top:3px}
.posblk b{display:block;font-size:var(--oi-fs-xl);font-weight:600;color:var(--oi-up);text-align:right;font-variant-numeric:tabular-nums;line-height:1.1}
.posblk em{display:block;font-style:normal;font-size:var(--oi-fs-md);color:var(--oi-up);text-align:right;margin-top:2px;font-variant-numeric:tabular-nums}
.posblk.loss{background:#1A1012;border-color:#3A1E24}
.posblk.loss i,.posblk.loss b,.posblk.loss em{color:var(--oi-down)}
.ord{padding:11px 14px;border-top:1px solid rgba(255,255,255,.05);display:flex;justify-content:space-between;gap:10px}
.ord b{font-size:var(--oi-fs-md);font-weight:600}
.ord .k{font-size:var(--oi-fs-sm);color:var(--oi-sub);margin-top:3px}
.ord .st{text-align:right;font-size:var(--oi-fs-md);font-variant-numeric:tabular-nums}
.ord .ok{color:var(--oi-up)}
.ord .x{color:var(--oi-sub)}
.posblk.idle{background:#121214;border-color:#26262B}
.posblk.idle i{color:var(--oi-sub)}
.posblk.idle b{color:var(--oi-sub);font-size:var(--oi-fs-xl)}
.posblk.gain{background:#0F1A13;border-color:#1E3A28}
a.ord{color:inherit}
.ord .go{display:flex;align-items:center;gap:10px}
.why{margin:14px 16px 0;padding:14px;border-radius:12px;border:1px solid var(--oi-chip);background:var(--oi-panel)}
.why h4{margin:0 0 4px;font-size:var(--oi-fs-lg)}
.why p{margin:0;font-size:var(--oi-fs-sm);color:#B8B8B2}
.crit{display:grid;grid-template-columns:18px minmax(0,1fr) auto;gap:8px 8px;padding:10px 14px 12px;font-size:var(--oi-fs-md);align-items:baseline}
.crit .ok{color:var(--oi-up);font-weight:600}
.crit .ko{color:var(--oi-down);font-weight:600}
.crit .val{font-variant-numeric:tabular-nums;text-align:right}
.crit .rule{grid-column:2/4;font-size:var(--oi-fs-xs);color:var(--oi-dim);margin-top:-6px}
'''
#: A CONFIRMATION SHOWS THE GESTURE ALONE (review, 2026-10-18): the card's rows step aside, its alerts stay
FOCUS_CSS = ".tb.focus>.hr:not(:has(.amb,span.neg)){display:none}\n"
CSS = CSS + MOCK_CSS + POSITION_CSS + DOCK_LAST + OFF_CSS + _V6_CSS + FOCUS_CSS


def _q(x, places="0.01") -> Decimal:
    return D(str(x)).quantize(D(places), rounding=ROUND_HALF_UP)


def money(x) -> str:
    x = _q(x)
    return f'{"+" if x > 0 else "−" if x < 0 else ""}${abs(x):,.2f}'


def r_text(x) -> str:
    x = _q(x, "0.1")
    return f'{"+" if x > 0 else "−" if x < 0 else ""}{abs(x)}R'


def pct_text(x, places="0.1") -> str:
    x = _q(x, places)
    return f'{"+" if x > 0 else "−" if x < 0 else ""}{abs(x)}%'


def market_name(coin: str) -> str:
    """The market as Hyperliquid names it: quoted in USD (USDC collateral)."""
    return f"{ui.short(coin)}-USD"


def parse_account(doc: dict) -> dict:
    """`clearinghouseState` as the pages read it: `{"value", "positions": {coin:
    {size, entry, value, pnl, roe, liq, margin, leverage, cross, funding}}}`."""
    positions = {}
    for row in doc.get("assetPositions") or ():
        p = row["position"]
        lev = p.get("leverage") or {}
        positions[p["coin"]] = {
            "size": D(p["szi"]), "entry": D(p["entryPx"]), "value": D(p["positionValue"]),
            "pnl": D(p["unrealizedPnl"]), "roe": D(p["returnOnEquity"]),
            "liq": D(p["liquidationPx"]) if p.get("liquidationPx") else None,
            "margin": D(p["marginUsed"]), "leverage": lev.get("value"),
            "cross": lev.get("type") == "cross",
            "funding": -D(str((p.get("cumFunding") or {}).get("sinceOpen", "0"))),
            #: WHAT HYPERLIQUID SAYS THE POSITION PAID SINCE IT OPENED, as read — None unread, never zero (lot 4)
            "since_open": (p.get("cumFunding") or {}).get("sinceOpen")}
    #: THE USABLE MARGIN on the main DEX (`withdrawable`, the trader's free margin), None unread (lot 4)
    return {"value": D(doc["marginSummary"]["accountValue"]), "positions": positions,
            "usable": D(doc["withdrawable"]) if doc.get("withdrawable") is not None else None}


def account_state(address: "str | None", *, timeout=5) -> "dict | None":
    """The Testnet account as Hyperliquid states it (`clearinghouseState`, weight 2,
    `parse_account`); None when unread — nothing is then guessed."""
    if not address:
        return None
    try:
        req = urllib.request.Request(circuit_info(), data=json.dumps(
            {"type": "clearinghouseState", "user": address}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return parse_account(json.loads(r.read()))
    except Exception:                                   # noqa: BLE001
        return None


def account_value(address: "str | None", *, timeout=5) -> "Decimal | None":
    """The Testnet account's value; None when unread."""
    state = account_state(address, timeout=timeout)
    return None if state is None else state["value"]


# -- the blocks --------------------------------------------------------------------------

def head(coin: str, price, *, back: str, chip: str = "", strategy: str = "") -> str:
    """The page's head; a plan's or a trade's names its strategy under the market (Vincent, 2026-10-12)."""
    dex = f'<span class="dex">{h(coin.split(":")[0])}</span>' if ":" in coin else ""
    sub = f"{h(strategy)} · Hyperliquid perp" if strategy else "Hyperliquid perp"
    return (f'<a class="backbtn" href="{h(back)}" aria-label="Back">{BACK}</a>'
            f'<div class="hrow">{ui.logo(coin)}<div class="mid"><div class="name">{h(market_name(coin))}{dex}</div>'
            f'<div class="sub">{sub}</div></div><div class="end">'
            #: A PRICE THE SERVER LACKS waits as a skeleton for the first tick (2026-10-14)
            + (f'<div class="px" data-px>{h(price_text(price))}</div>' if price is not None
               else ui.skeleton("div", cls="px", attrs=" data-px"))
            + f'{chip}</div></div>')


def stats(coin: str, capture: "dict | None", *, now_ms: int) -> str:
    """Hyperliquid's market bar, from the latest capture (5 minutes): oracle, 24h
    change, 24h volume, open interest in dollars, funding per hour, time to the
    next funding. Nothing captured: no bar."""
    values = (capture or {}).get("ctx", {}).get(coin)
    if values is None:
        return ""
    oi, mark, oracle, funding, ntl = (D(v) for v in values)
    change = cap.day_change(capture, coin)
    fund = (funding * 100).quantize(D("0.0001"))
    left = 3_600_000 - now_ms % 3_600_000
    cells = (("Oracle", price_text(oracle)[1:], ""),
             ("24h change", pct_text(change * 100, "0.01") if change is not None else "—",
              "" if change is None else "pos" if change > 0 else "neg" if change < 0 else ""),
             ("24h volume", volume_text(ntl).replace(" Vol", ""), ""),
             ("Open interest", volume_text(oi * mark).replace(" Vol", ""), ""),
             ("Funding", f"{fund}%", "pos" if fund >= 0 else "neg"),
             ("Countdown", f"{left // 3_600_000:02d}:{left // 60_000 % 60:02d}:{left // 1000 % 60:02d}", ""))
    #: THE MARKET IN ONE STRIP UNDER ITS NAME (Vincent, 2026-10-06: « le bloc marché n'est
    #: pas au niveau ou mal placé »), as Hyperliquid's bar: one line, scrolled sideways
    #: on a phone. The countdown runs in the browser.
    return ('<div class="mstrip">' + "".join(
        f'<div><i>{k}</i><b class="{c}"{" data-funding" if k == "Countdown" else ""}>{h(v)}</b></div>'
        for k, v, c in cells) + "</div>")


CRITERIA = {"24 h volume": ("24h volume", "over $5M"), "trend": ("Trend", "Daily close above the 50 EMA"),
            "RSI": ("RSI", "Daily, 55 to 75"), "ADX": ("ADX", "Daily, over 22"),
            "relative strength": ("Strength", "outperforms BTC or ETH over 7 days"),
            "structure": ("4h structure", ""), "24 h change": ("24h change", "at most +30%"),
            "7-day change": ("7-day change", "at most +60%"),
            "open interest": ("Open interest", "higher than 72 h before"),
            "funding": ("Funding", "under 0.01%/h")}


def _detected(n: str, v: str) -> str:
    """A criterion's value as the detection read it — frozen in the fiche."""
    if n == "24 h volume":
        return volume_text(v).replace(" Vol", "")
    if n == "trend":
        a, b = v.replace("close ", "").split(" > EMA 50 ")
        return f"{price_text(a)[1:]} > {price_text(D(b))[1:]}"
    if n in ("RSI", "ADX"):
        return f"{float(v):.1f}"
    if n == "relative strength":
        who, x = v.split("beats ")[1].split(" by ")
        return f"{float(x.split()[0]) * 100:+.1f}% vs {who}"
    if n == "structure":
        return "confirmed"
    if n in ("24 h change", "7-day change"):
        return f"{float(v) * 100:+.1f}%"
    if n == "open interest":
        a, b = v.split(" vs ")
        return f"{float(a) / float(b.split()[0]) * 100 - 100:+.1f}%"
    if n == "funding":
        return f"{float(v) * 100:.4f}%/h"
    return v


def criteria_now(f, *, capture, scan, root=None, now_ms=None) -> dict:
    """`{criterion: (value, read_at_ms)}` read since the detection: the capture's (every
    five minutes) and the latest scan's (each 4h close) — none invented: a criterion
    neither reads is absent, and the page says « — »."""
    coin, out = f["instrument"], {}
    values = (capture or {}).get("ctx", {}).get(coin)
    at = (capture or {}).get("t_ms")
    if values is not None and at:
        oi, mark, _, funding, ntl = (D(v) for v in values)
        out["24 h volume"] = (volume_text(ntl).replace(" Vol", ""), at)
        change = cap.day_change(capture, coin)
        if change is not None:
            out["24 h change"] = (f"{float(change) * 100:+.1f}%", at)
        out["funding"] = (f"{float(funding) * 100:.4f}%/h", at)
        if root is not None:
            then = cap.open_interest_at(root, coin, at - cap.D_MINUS_3_MS)
            if then and D(str(then[0])) > 0:
                out["open interest"] = (f"{float(oi) / float(then[0]) * 100 - 100:+.1f}%", at)
    cand = next((c for c in (scan or {}).get("candidates") or () if c.get("coin") == coin), None)
    if cand:
        sat, ctx, facts = scan["decision_ms"], cand.get("context") or {}, cand.get("facts") or {}
        if ctx.get("close") and ctx.get("ema_50"):
            out["trend"] = (f"{price_text(ctx['close'])[1:]} {'>' if D(ctx['close']) > D(ctx['ema_50']) else '≤'} "
                            f"{price_text(D(ctx['ema_50']))[1:]}", sat)
        for k, key in (("RSI", "rsi_14"), ("ADX", "adx_14")):
            if ctx.get(key):
                out[k] = (f"{float(ctx[key]):.1f}", sat)
        if cand.get("outperformance_7d") is not None:
            out["relative strength"] = (f"{float(cand['outperformance_7d']) * 100:+.1f}% vs "
                                        f"{cand.get('comparator', '')}".strip(), sat)
        if facts.get("change_7d") is not None:
            out["7-day change"] = (f"{float(facts['change_7d']) * 100:+.1f}%", sat)
        out["structure"] = ("confirmed" if facts.get("structure") else "—", sat)
    return out


def criteria(f, *, now=None) -> str:
    """WHY THIS PLAN, NEVER FOLDED (Vincent, 2026-10-06: « pendant un trade, on doit pouvoir
    suivre l'évolution des critères »): each criterion as the detection read it — frozen,
    the reason of the trade — beside its value now, dated; « — » where none is read."""
    from datetime import datetime, timezone
    hhmm = lambda t: datetime.fromtimestamp(t / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%H:%M")
    now = now or {}
    rows = []
    for c in f["filters"]:
        n, v = c["name"], str(c["value"])
        try:
            then = _detected(n, v)
        except (ValueError, IndexError):
            then = v
        label, rule = CRITERIA.get(n, (n, c.get("rule", "")))
        if n == "structure":
            rule = v.replace(" then ", " → ").replace(" between", "")
        got = now.get(n)
        rows.append((label, rule, then, "—" if got is None else got[0], None if got is None else hhmm(got[1])))
    detected = ms(f["filters"][0]["read_at"]) if f["filters"] and f["filters"][0].get("read_at") else None
    head = '<span></span><span></span><span class="ch r">Detection</span><span class="ch r">Now</span>'
    inner = '<div class="crit crit2">' + head + "".join(
        f'<span class="ok">✓</span><span>{h(k)}</span><span class="val">{h(a)}</span>'
        f'<span class="val now">{h(b)}' + (f"<small>{h(t)}</small>" if t else "") + "</span>"
        f'<span class="rule">{h(rule)}</span>' for k, rule, a, b, t in rows) + "</div>"
    title = f"Why this plan · {len(rows)} of {len(rows)}" + (f" · detected {_day(detected)}" if detected else "")
    return f'<div class="card"><h3>{h(title)}</h3>{inner}</div>'


def dock_decision(f) -> str:
    from . import web
    return (f'<div class="grow"></div><div class="dock">{web.decision_panel(f)}</div>')


#: THE ASSET PAGE'S CHART BAR AS TRADINGVIEW'S (framing 88, lot 2; Vincent, 2026-12-07 16:38: « barre du graphique
#: compacte comme celle de TradingView »): the favourite intervals, then the list of every interval Hyperliquid serves
#: grouped as TradingView's (3D and 1M left out until the opening of their candle is proven, §9 ter, C4); the chart's
#: types Candles and Line, then the list of the four; then Indicators. (label, Hyperliquid's interval, seconds, the
#: chart's word)
INTERVALS = (("Minutes", (("1m", "1m", 60, "1m"), ("3m", "3m", 180, "3m"), ("5m", "5m", 300, "5m"),
                          ("15m", "15m", 900, "15M"), ("30m", "30m", 1800, "30m"))),
             ("Hours", (("1h", "1h", 3600, "1H"), ("2h", "2h", 7200, "2H"), ("4h", "4h", 14400, "4H"),
                        ("8h", "8h", 28800, "8H"), ("12h", "12h", 43200, "12H"))),
             ("Days", (("D", "1d", 86400, "1D"), ("W", "1w", 604800, "1W"))))
FAVOURITES = ("15m", "1h", "4h", "1d", "1w")
TF_WORDS = {"1m": "1 minute", "3m": "3 minutes", "5m": "5 minutes", "15m": "15 minutes", "30m": "30 minutes",
            "1h": "1 hour", "2h": "2 hours", "4h": "4 hours", "8h": "8 hours", "12h": "12 hours", "1d": "1 day",
            "1w": "1 week"}
#: THE TYPES IN TRADINGVIEW'S ORDER AND GROUPS (framing 106, lot 2, the shot `charttype-1280`): Bars, Candles, Hollow
#: candles, Volume candles · Line, Area · Heikin Ashi — TPO and Session volume profile are indicators (« Indicators »),
#: the mock-up's icons
CHART_TYPES = (("bars", "Bars", '<path d="M8 4v16M5 8h3M8 16h3M16 4v16M13 7h3M16 14h3"></path>'),
               ("candles", "Candles", '<path d="M8 4v3M8 17v3M16 3v4M16 15v5"></path><rect x="5.5" y="7" width="5" '
                'height="10" rx="1"></rect><rect x="13.5" y="7" width="5" height="8" rx="1"></rect>'),
               ("hollow", "Hollow candles", '<path d="M8 4v3M8 17v3M16 3v4M16 15v5"></path><rect x="5.5" y="7" width="5" '
                'height="10" rx="1"></rect><rect x="13.5" y="7" width="5" height="8" rx="1" fill="currentColor"></rect>'),
               ("vcandles", "Volume candles", '<path d="M7 5v3M7 16v3M16 3v3M16 17v4"></path><rect x="5" y="8" '
                'width="4" height="8" rx="1"></rect><rect x="12.5" y="6" width="7" height="11" rx="1"></rect>'),
               ("line", "Line", '<path d="M3.5 17l5-6 4 3.5 8-9"></path>'),
               ("area", "Area", '<path d="M3.5 16l5-6 4 3.5 8-8"></path><path d="M3.5 20.5V16l5-6 4 3.5 8-8v15z" '
                'fill="currentColor" opacity=".25" stroke="none"></path>'),
               ("heikin", "Heikin Ashi", '<path d="M8 3v4M8 17v4M16 5v3M16 16v3"></path><rect x="5.5" y="7" width="5" '
                'height="10" rx="1"></rect><rect x="13.5" y="8" width="5" height="8" rx="1"></rect><path d="M5.5 12h5"></path>'))
#: A LINE BEFORE EACH GROUP BUT THE FIRST
CHART_GROUPS = ("line", "heikin")
#: THE BAR'S OTHER ICONS (the mock-up's, TradingView's shapes): Indicators' ƒx, the star, the camera, fullscreen, the
#: calendar
FX = ('<path d="M10.5 4.5c-2 0-2.6 1.3-2.9 3l-1.7 10c-.3 1.7-.9 2.5-2.4 2.5M5 9.5h6"></path>'
      '<path d="M13 10.5l6 7M19 10.5l-6 7"></path>')
STAR = '<path d="M12 3.8l2.5 5.1 5.6.8-4.05 3.95.96 5.6L12 16.6l-5.01 2.65.96-5.6L3.9 9.7l5.6-.8z"></path>'
CAMERA = '<path d="M4 8.5h3.2l1.6-2.5h6.4l1.6 2.5H20v10H4z"></path><circle cx="12" cy="13" r="3.2"></circle>'
FULL = '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"></path>'
CALENDAR = ('<rect x="4" y="5.5" width="16" height="14" rx="1.5"></rect><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4M9 '
            '14.5h6M12 12v5"></path>')
CHEV = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"></path></svg>'
#: TRADINGVIEW'S LONG AND SHORT POSITION ICONS (framing 88, C1, mock-up v8c): a box split at the entry, the profit part
#: above (Long) or below (Short)
POSITION_TOOLS = (
    ("long", "Long", '<rect x="4" y="4" width="16" height="16" rx="1.5"></rect><path d="M4 12.5h16"></path>'
     '<path d="M4 4h16v8.5H4z" fill="#089981" fill-opacity=".55" stroke="none"></path>'
     '<path d="M4 12.5h16v7.5H4z" fill="#F23645" fill-opacity=".35" stroke="none"></path>'),
    ("short", "Short", '<rect x="4" y="4" width="16" height="16" rx="1.5"></rect><path d="M4 11.5h16"></path>'
     '<path d="M4 4h16v7.5H4z" fill="#F23645" fill-opacity=".35" stroke="none"></path>'
     '<path d="M4 11.5h16V20H4z" fill="#089981" fill-opacity=".55" stroke="none"></path>'))


def _icon(path: str) -> str:
    return f'<svg class="cti" viewBox="0 0 24 24" aria-hidden="true">{path}</svg>'


def tv_bar() -> str:
    """The asset page's chart bar (`INTERVALS`, `CHART_TYPES`) and its two lists (framing 106, lot 2, the shots
    `timeframes-1280` and `charttype-1280`): the favourites (the served ones until he stars his own, `chart_bar.BAR_JS`),
    the menu of every interval as TradingView's chips with their stars, the chart type's one button and its menu,
    Indicators, then the camera and fullscreen at the bar's end."""
    favs = "".join(f'<button type="button" data-tf="{tf}" data-s="{s}" data-w="{w}"{" class=\"on\"" if tf == "4h" else ""}>'
                   f"{label}</button>" for _g, xs in INTERVALS for label, tf, s, w in xs if tf in FAVOURITES)
    star = f'<svg viewBox="0 0 24 24" aria-hidden="true">{STAR}</svg>'
    rows = '<div class="tfm">' + "".join(f'<div class="tvg">{g}</div><div class="tfgr">' + "".join(
        f'<button type="button" class="tfc{" fav" if tf in FAVOURITES else ""}{" on" if tf == "4h" else ""}" data-tfl="{tf}" '
        f'data-s="{s}" data-w="{w}" data-l="{label}" aria-label="{TF_WORDS[tf]}">{label}'
        f'<span class="tfst" title="Favourite">{star}</span></button>'
        for label, tf, s, w in xs) + "</div>" for g, xs in INTERVALS) + "</div>"
    types = "".join(('<hr class="ctsep">' if k in CHART_GROUPS else "") + f'<button type="button" class="srow mrow" data-ct="{k}" aria-pressed="{"true" if k == "candles" else "false"}">'
                    f'<span>{_icon(i)}{n}</span><b>✓</b></button>' for k, n, i in CHART_TYPES)
    candles = _icon(dict((k, i) for k, _n, i in CHART_TYPES)["candles"])
    return (f'<div class="tfrow tvb">{chart.switch_bar_of("oitf", favs)}'
            '<button type="button" class="tvc tfdd" data-sheet="oitfl" data-anchor="left" aria-haspopup="dialog" '
            f'aria-label="Intervals"><span class="tvcur">4h</span>{CHEV}</button><span class="tvs"></span>'
            '<button type="button" class="ctb ctbtn" data-sheet="oictl" data-anchor="left" aria-haspopup="dialog" '
            f'aria-label="Chart type">{candles}</button><span class="tvs"></span>'
            '<button type="button" class="indb" data-sheet="oiind" data-anchor aria-haspopup="dialog">'
            f'<svg viewBox="0 0 24 24" aria-hidden="true">{FX}</svg>Indicators</button>'
            #: THE LONG / SHORT POSITION TOOLS IN THE BAR (framing 88, C1, Vincent 2026-12-08: « en raccourci dans la barre,
            #: au niveau des timeframes, du menu indicateur »), TradingView's icons; pressed while drawn — until the drawing
            #: bar of lot 5 holds them
            '<span class="tvs"></span>' + "".join(
                f'<button type="button" class="ctb ptb" data-tool="{k}" aria-pressed="false" aria-label="{n} position" '
                f'title="{n} position">{_icon(i)}</button>' for k, n, i in POSITION_TOOLS)
            + '<i class="tvgrow"></i>'
            f'<button type="button" class="ctb" data-shot aria-label="Take a snapshot" title="Take a snapshot">{_icon(CAMERA)}</button>'
            f'<button type="button" class="ctb" data-full aria-pressed="false" aria-label="Fullscreen" title="Fullscreen">{_icon(FULL)}</button>'
            '</div>' + ui.sheet("oitfl", "", rows) + ui.sheet("oictl", "", types))


def bottom_bar() -> str:
    """UNDER THE CHART, TRADINGVIEW'S BOTTOM BAR (framing 106, lot 2, the shots): the ranges, each its interval
    (`chart_bar.RANGES`), the date range, the UTC clock, the percent and log scales, autoscale; on a phone A and L over
    the chart (`chart_html`)."""
    from openinterests.market.chart_bar import RANGES
    return ('<div class="cbb" id="oicbb">' + "".join(f'<button type="button" data-rng="{k}">{k}</button>' for k, _t, _s in RANGES)
            + '<span class="tvs"></span><button type="button" class="ctb" data-sheet="oirng" data-anchor="left" '
            f'aria-haspopup="dialog" aria-label="Date range" title="Date range">{_icon(CALENDAR)}</button>'
            '<i class="tvgrow"></i><span class="cbclk" id="oiclk"></span><span class="tvs"></span>'
            '<button type="button" data-scale="pct" aria-pressed="false" title="Percent scale">%</button>'
            '<button type="button" data-scale="log" aria-pressed="false" title="Log scale">log</button>'
            '<button type="button" data-auto aria-pressed="true" title="Autoscale">auto</button></div>'
            + ui.sheet("oirng", "", '<div class="rgf"><label>From<input type="date" data-rg="from"></label>'
                                    '<label>To<input type="date" data-rg="to"></label>'
                                    '<button type="button" class="rgok">Go to</button></div>'))


def chart_html(p) -> str:
    #: THE SPOT CVD PANE under the chart, only with a Binance spot pair (2026-10-14): hidden until the browser reads it
    #: A BLOCK OF ITS HEIGHT UNTIL THEY ARRIVE, never an empty pane (2026-10-14); hidden when they cannot be read
    cvd = '<div class="cvdbox oi-sk blk" id="oicvd" aria-busy="true"></div>' if (p or {}).get("cvd") else ""
    #: THE TIMEFRAMES ABOVE THE CHART, for its price and CVD panes, on the blocks' surface (Vincent, 2026-10-16)
    #: AN ASSET'S PAGE OFFERS ITS INDICATORS (framing 74, lot 2): « Indicators » beside the units, its menu EMA 20 · 50 ·
    #: 200, the ones drawn named with their value (`chart.SWITCH_JS`, `oiIndOn`)
    bar = chart.switch_bar("oitf")
    if (p or {}).get("indicators"):
        from openinterests.market import chart_indicators
        #: AND THOSE OF FRAMING 88, LOT 3 under TradingView's names, after a rule, each off until chosen
        bar = tv_bar() + ui.sheet("oiind", "", "".join(f'<button type="button" class="srow mrow" data-ema="{n}" '
                                                       f'aria-pressed="false"><span style="color:{c}">EMA {n}</span><b>✓</b>'
                                                       '</button>' for n, c in chart.EMA_COLOURS.items())
                                  + '<i class="msep"></i>' + "".join(
                                      f'<button type="button" class="srow mrow" data-i3="menu" data-k="{k}" '
                                      f'aria-pressed="false"><span>{name}</span><b>✓</b></button>'
                                      for k, name, *_ in chart_indicators.MENU)
                                  #: AND LOT 5'S PANES, MARKET DATA'S TILES, under the column's own name (mock-ups v9b)
                                  + '<i class="msep"></i><div class="mgl">Market data</div>' + "".join(
                                      f'<button type="button" class="srow mrow" data-i3="menu" data-k="{k}" '
                                      f'aria-pressed="false"><span>{name}</span><b>✓</b></button>'
                                      for k, name, *_ in chart_indicators.PANES if chart_indicators.has_pane(p, k))
                                  #: AND LOT 4'S LONG / SHORT POSITION TOOL, TradingView's group (Vincent, 2026-12-07, 14:37:
                                  #: « le point d'entrée, il est dans les indicateurs »)
                                  + '<i class="msep"></i><div class="mgl">Forecasting and measurement</div>' + "".join(
                                      f'<button type="button" class="srow mrow" data-tool="{k}"><span>{n} Position</span>'
                                      '</button>' for k, n in (("long", "Long"), ("short", "Short"))))
    #: THE ASSET PAGE'S BOTTOM BAR UNDER THE CHART, ITS A AND L OVER THE CHART ON A PHONE (framing 106, lot 2)
    tools = (p or {}).get("indicators")
    box = ('<div class="chartbox" id="oichart">' + ('<div class="cab" data-noshot><button type="button" data-auto '
           'aria-pressed="true" aria-label="Autoscale">A</button><button type="button" data-scale="log" '
           'aria-pressed="false" aria-label="Log scale">L</button></div>' if tools else "") + '</div>')
    return ('<div class="chartcard">' + bar + box + cvd + (bottom_bar() if tools else "")
            + chart.web_script("oichart", "oitf", p, library_src="lwc.js") + "</div>")


# -- what the trader's journals say ---------------------------------------------------------

def _clock(ms_: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%a %H:%M:%S")


def _day(ms_: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%a %-d %b %H:%M")


#: A DISPLAY PARSES EACH JOURNAL ONCE (2026-11-17, Testnet: BTC's view with an open Long parsed the trader's two journals
#: 11 times, the largest part of its ~100 ms; the ticket waits for it): within a display's scope (`shared_lines`, entered
#: by `Service.display_reads`), a journal unchanged since it was parsed — same size, same date — serves again; a line
#: appended parses it afresh. Outside that scope, a press, every read is a full one. A context variable, each request
#: its own, as the registries' (`registry.shared_reads`).
_SHARED_LINES: "ContextVar[dict | None]" = ContextVar("openinterests_journal_reads", default=None)


@contextmanager
def shared_lines():
    """A display's scope: each journal parsed once while it does not change; a scope inside another keeps the outer."""
    if _SHARED_LINES.get() is not None:
        yield
        return
    token = _SHARED_LINES.set({})
    try:
        yield
    finally:
        _SHARED_LINES.reset(token)


def read_lines(path) -> list:
    """A journal's lines as written; [] when absent or unreadable — within a display, its parse of the unchanged file."""
    shared = _SHARED_LINES.get()
    if shared is None:
        return _read_lines(path)
    try:
        st = os.stat(path)
    except OSError:
        return _read_lines(path)
    key = (str(path), st.st_mtime_ns, st.st_size)
    if key not in shared:
        shared[key] = _read_lines(path)
    return list(shared[key])


def _read_lines(path) -> list:
    try:
        with open(path, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]
    except (OSError, ValueError):
        return []


def orders_of(journal: list, f, *, entry_avg=None) -> list:
    """The trade's orders from the executor's journal — by the plan's number: the
    entry (n), the stop (n·1000+…), the Target sale (n·1000+500…) — each with what
    the exchange said: sent, open, filled, cancelled at the exit. A price the
    journal does not hold is not shown."""
    n = (f.get("approval") or {}).get("number")
    if n is None:
        return []
    by_cloid, order = {}, []
    for e in journal:
        if e.get("coin") != f["instrument"]:
            continue
        c = e.get("cloid")
        if e.get("event") == "target" and (e.get("boundary") == n or e.get("boundary", 0) // 1000 == n):
            by_cloid[c] = {"intent": e.get("intent"), "qty": D(str(e["qty"])), "t": e["t"], "ack": False, "oid": None,
                           "filled": D(0), "fill_t": None, "done": False, "trigger": None}
            order.append(c)
        elif c in by_cloid:
            o = by_cloid[c]
            if e["event"] == "ack":
                o["ack"], o["oid"] = True, e.get("oid")
            elif e["event"] == "fill":
                o["filled"], o["fill_t"] = D(str(e.get("total", e.get("qty")))), e["t"]
            elif e["event"] == "stop":
                o["trigger"] = D(str(e["trigger_px"]))
            elif e["event"] == "reconciled" and o["intent"] != "open":
                o["done"] = True
    out = []
    for c in order:
        o = by_cloid[c]
        q = f"{o['qty'].normalize():f}"
        if o["filled"] >= o["qty"] > 0:
            status, cls, when = "Filled", "ok", _clock(o["fill_t"] * 1000)
        elif o["done"]:
            status, cls, when = "Cancelled", "x", ""
        elif o["ack"]:
            status, cls, when = "Open", "", f"since {_clock(o['t'] * 1000)}"
        else:
            status, cls, when = "Sent", "", _clock(o["t"] * 1000)
        if o["intent"] == "open":
            title, kind = f"Buy {q}", "Limit IOC"
            if status == "Filled" and entry_avg is not None:
                status = f"Filled {price_text(entry_avg)}"
        elif o["intent"] == "protect":
            title = f"Stop · sell {q}"
            kind = "Stop market" + (f" · trigger {price_text(o['trigger'])}" if o["trigger"] else "")
        elif o["intent"] == "take_profit":
            title, kind = f"Take profit · sell {q}", f"Limit · {price_text(f['target']['price'])}"
        else:
            title, kind = f"{o['intent'].capitalize()} · {q}", "Reduce only"
        out.append({"title": title, "kind": kind, "status": status, "cls": cls, "when": when,
                    "oid": o["oid"], "intent": o["intent"], "qty": o["qty"], "sent_t": o["t"],
                    "trigger": o["trigger"], "open": status == "Open"})
    return out


def closed_at(trades: list) -> dict:
    """{intention: close instant} from the trader's log."""
    return {l["intention_id"]: l["at_ms"] for l in trades if l.get("event") == "closed"}


def close_word(f) -> str:
    """A closed trade's line: « Close long », « Close short » (2026-10-13: a short said « Close long »)."""
    return "Close short" if ui.is_short(f) else "Close long"


def reference_outcome(f) -> "tuple | None":
    """(P&L in dollars, R, incomplete) of a plan not taken, from its reference
    follow: its size at the reference entry, out at the follow's exit — gross,
    marked incomplete when the follow says so; a short gains as the price falls.
    None without an exit."""
    res, w = f.get("result") or {}, f.get("entry_window") or {}
    exit_ = (res.get("exit") or {}).get("price")
    entry = w.get("triggered_price")
    if exit_ is None or entry is None:
        return None
    entry, exit_, stop = D(str(entry)), D(str(exit_)), D(f["initial_stop"])
    side = -1 if ui.is_short(f) else 1
    pnl = D(f["size_ref"]) * (exit_ - entry) * side
    r = _q((exit_ - entry) / (entry - stop), "0.1") if (entry - stop) * side > 0 else None
    return pnl, r, res.get("state") == "incomplete"


def trade_views(f) -> list:
    """EACH TRADE OF THE PLAN as a fiche of its own (2026-10-05: one plan may be
    traded again after a trade closed by hand): those moved to its history,
    then the one in `execution` once declared — each with its own number and
    intention in `approval`, and its page (`file`). A fiche written before has
    one trade at most: its execution."""
    out = []
    for t in f.get("trades") or []:
        out.append(dict(f, approval=dict(f["approval"] or {}, number=t["number"],
                                         intention_id=t["intention_id"]),
                        execution=t["execution"], trade_result=t["trade_result"], trades=[],
                        href=ui.trade_href(f["instrument"], t["number"])))
    if f["execution"]["state"] == "declared" and f.get("approval"):
        #: ITS OWN ADDRESS when given (`pages.rec_href`), else its number's
        out.append(dict(f, href=f.get("href") or ui.trade_href(f["instrument"], f["approval"]["number"])))
    return out


def history_rows(fiches, coin, *, summary, closes, now_ms) -> list:
    """`summary`: the trader's log by intention (`testnet.by_intention`)."""
    rows = []
    for f in fiches:
        if f["instrument"] != coin:
            continue
        for v in trade_views(f):
            intention = v["approval"]["intention_id"]
            t = summary.get(intention) or {}
            if t.get("closed"):
                pnl, r = D(t["closed"]["pnl_usd"]), t["closed"].get("r")
                at = closes.get(intention)
                rows.append({"t": at or 0, "title": f"#{v['approval']['number']} · {close_word(v)}",
                             "when": _day(at) if at else "", "result": money(pnl),
                             "r": r_text(r) if r is not None else "",
                             "cls": "neg" if pnl < 0 else "ok", "href": v["href"]})
        number = (f.get("approval") or {}).get("number") or f["rank"]
        if f["status"] == "closed" and f["execution"]["state"] == "not entered" \
                and not f.get("trades"):
            ref = reference_outcome(f)
            end = ((f.get("result") or {}).get("exit") or {}).get("at") or f["signal_expires_at"]
            rows.append({"t": ms(end), "title": f"#{number} · Not taken", "when": _day(ms(end)),
                         "result": money(ref[0]) if ref else "—",
                         "r": (r_text(ref[1]) if ref and ref[1] is not None else "")
                              + (" · incomplete" if ref and ref[2] else ""),
                         "cls": "x"})
    return sorted(rows, key=lambda x: -x["t"])


# -- the pages ---------------------------------------------------------------------------

def _price_now(coin, capture, marks):
    """(price, network) shown: the circuit's when it lists the contract (« test » on Testnet, « main » on Mainnet —
    the page's live stream), else Mainnet's."""
    from openinterests.execution import network
    if ":" not in coin and coin in marks:
        return D(str(marks[coin])), "test" if network.current() == network.TESTNET else "main"
    values = (capture or {}).get("ctx", {}).get(coin)
    return (D(values[1]), "main") if values else (None, "main")


def _live(body: str, coin: str, net: str) -> str:
    """The page's price follows the live stream of its network."""
    return f'<div data-net="{net}" data-coin="{h(coin)}" data-kind="market">{body}</div>'


def again_block(f, n, summary) -> str:
    """BOARD 13 — A PLAN TRADED AGAIN: its validity and its trades closed, then
    what a stop on the new trade would make with them, before Approve."""
    past = f.get("trades") or []
    if not past:
        return ""
    from datetime import datetime, timezone
    first = past[0]["number"]
    until = datetime.fromtimestamp(ms(f["signal_expires_at"]) / 1000, timezone.utc) \
        .astimezone(ui.PARIS).strftime("%a %H:%M")
    k = len(past)
    title = f"Plan #{first} is valid until {until} · {k} trade{'s' if k != 1 else ''} closed"
    said = "A new trade is a new risk."
    known = [((summary or {}).get(t["intention_id"]) or {}).get("closed") for t in past]
    capital = _base(f)
    if all(c is not None for c in known) and n["qty"] is not None and capital:
        done = sum((D(c["pnl_usd"]) for c in known), D(0))
        total = done - n["qty"] * (n["basis"] - n["stop"])
        said += (f" With the {'closed trade' if k == 1 else f'{k} closed trades'} ({money(done)}), a stop "
                 f"on this one would make {money(total)} on plan #{first}, "
                 f"{_q(abs(total) / capital * 100, '0.1')}% of the ${capital.normalize():f} capital.")
    #: A SUM IS NEVER CUT after its sign: the word joiner keeps « −$1.96 » whole.
    return (f'<div class="why again"><h4>{h(title)}</h4>'
            f'<p>{h(said).replace("−$", "−&#8288;$")}</p></div>')


def _row(k, v, attr="") -> str:
    return f'<div class="hr"><span>{h(k)}</span><b{attr}>{v}</b></div>'


def _base(f, q=None):
    """THE CAPITAL A TP OR A SL IS A SHARE OF: the allocated capital the risk is taken on, once the profile is
    read with the figures (2026-10-12); the reference capital otherwise (a position before the switch); None for a
    manual trade sized without a trading capital (R6 §2.2) — no share said."""
    got = (q or {}).get("risk_allocated_usd") or (f.get("risk_budget") or {}).get("allocated_usd")
    got = got or f.get("reference_capital_usd")
    return None if got is None else D(str(got))


def _tp_sl(f, *, entry, size, stop, sale_qty, rested=(False, False), q=None) -> str:
    """TP and SL on the reference capital (Vincent, 2026-10-06): the TP's gain is what is
    really planned for sale there — the whole position since 2026-10-07 —; the SL's loss,
    the whole size at the stop. One line each, « TP » and « SL » only. Both sides (a short
    gains below its entry)."""
    capital = _base(f, q)
    target = D(f["target"]["price"])
    gain = abs(D(str(sale_qty))) * abs(target - D(str(entry)))
    loss = abs(D(str(size))) * abs(D(str(entry)) - D(str(stop)))
    #: « ✓ » ON A PROTECTION RESTING ON TESTNET (Vincent, 2026-10-12: Stop ✓ · Target ✓ kept in the position)
    ok = lambda on: ' <span class="ok">✓</span>' if on else ""
    share = lambda x, s: f" · {s}{_q(x / capital * 100, '0.1')}%" if capital else ""  # noqa: E731
    return (_row("TP", f"{h(price_text(target))} · +${_q(gain):,}{share(gain, '+')}{ok(rested[0])}")
            + _row("SL", f"{h(price_text(stop))} · −${_q(loss):,}{share(loss, '−')}{ok(rested[1])}"))


def _side(lev, f=None) -> str:
    """« Long » or « Short » — the plan's own side —, and the leverage when it is true: a position's as
    Hyperliquid states it (never the exposure)."""
    side = "Short" if ui.is_short(f or {}) else "Long"
    if lev and lev.get("value"):
        return f'{side} · {lev["value"]}× {"cross" if lev.get("cross", lev.get("type") == "cross") else "isolated"}'
    return side


def side_text(f, q=None) -> str:
    """THE LEVERAGE ONLY WHEN TRUE (Vincent, 2026-10-13): before Approve, the side alone; from Approve on, the
    isolated leverage the QUOTE carries — the one the trader sends, or refuses (Confirm again)."""
    lev = (q or {}).get("leverage")
    return _side({"value": lev, "cross": False} if lev else None, f)


def _tag(f, text) -> str:
    """The trade block's side tag: green for a long, red for a short."""
    return f'<span class="tag{" short" if ui.is_short(f) else ""}">{h(text)}</span>'


def quote_entry(f, q) -> str:
    """THE ENTRY OF A QUOTE: « ≤ » its limit for a long, « ≥ » for a short — the block's row and the trade card's."""
    return f"{'≥' if q.get('side') == 'short' else '≤'} {price_text(D(q['limit_px']))}"


def quote_rows(f, q) -> str:
    """THE BLOCK'S ROWS FROM A QUOTE (shown = sent, 2026-10-12): the limit the order is sent at, named so
    (never « Entry » before a fill), its size and value, the TP and the SL at that size — the figures
    Confirm sends."""
    coin, short = f["instrument"], q.get("side") == "short"
    lim, qty = D(q["limit_px"]), D(q["qty"])
    return (_row("Entry", h(quote_entry(f, q)))
            + _row("Size", f"{h(format(qty.normalize(), 'f'))} {h(ui.short(coin))} · ${_q(qty * lim, '1'):,}")
            + _tp_sl(f, entry=lim, size=qty, stop=D(str(f["initial_stop"])), sale_qty=qty, q=q))


def decision_in_block(f) -> str:
    """The plan's actions — Approve then Confirm, or Close position — at the bottom of the
    trade block (Vincent, 2026-10-06), not held at the bottom of the screen."""
    from . import web
    return f'<div class="bact">{web.decision_panel(f)}</div>'


def plan_block(f, *, n, grey) -> str:
    """THE TRADE BLOCK BEFORE THE ORDER — the template of a position (Vincent, 2026-10-06):
    the side alone — the leverage comes with the quote, at Approve (2026-10-13) —, its validity; the entry, the size, the TP on the
    third sold there and the SL, both on the reference capital; Approve then Confirm."""
    from datetime import datetime, timezone
    until = datetime.fromtimestamp(ms(f["signal_expires_at"]) / 1000, timezone.utc).astimezone(ui.PARIS)
    coin = f["instrument"]
    #: EACH PRICE BY ITS ROLE (Vincent, 2026-10-12): before a fill, « Entry ≤ » (≥ for a short) — the limit the
    #: order would be sent at; after it, the fill
    entry = _row("Entry", f"{'≥' if f.get('direction') == 'short' else '≤'} {h(price_text(n['basis']))}")
    if n["qty"] is None:
        #: NO SIZE, NO FIGURE (Vincent, 2026-10-12): what is missing, never a zero
        rows = (entry + _row("Size", f"— · {h(f.get('risk_unset') or 'unavailable')}")
                + _row("TP", h(price_text(D(f["target"]["price"])))) + _row("SL", h(price_text(n["stop"]))))
    else:
        rows = (entry
                + _row("Size", f"{h(format(n['qty'].normalize(), 'f'))} {h(ui.short(coin))} · ${_q(n['qty'] * n['basis'], '1'):,}")
                #: NO RISK LINE (Vincent, 2026-10-13): the SL states the loss at the stop
                + _tp_sl(f, entry=n["basis"], size=n["qty"], stop=n["stop"], sale_qty=n["qty"]))
    return (f'<div class="held plan{" off" if grey else ""}"><div class="ph">{_tag(f, side_text(f))}'
            f'<span class="until">valid until {h(until.strftime("%a %H:%M"))}</span></div>'
            f'<div class="hrs" data-rows>{rows}</div>{decision_in_block(f)}</div>')


# -- the top of a recommendation's trade page (Vincent, 2026-10-13, reviews 17-designer-review v3) -------------

HOURS_A_YEAR = 24 * 365


def paris_day(ms_: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%-d %b %H:%M")


def perps(values, *, before) -> "dict | None":
    """From a captured context `[oi, mark, oracle, funding, 24h notional]` and the open interest 24 h before:
    `{oi_usd, oi_24h_pct (base units) | None, funding_h_pct, funding_yr_pct}`; None without a context."""
    if not values:
        return None
    oi, mark, funding = D(str(values[0])), D(str(values[1])), D(str(values[3]))
    change = None
    if before is not None and D(str(before)) > 0:
        change = ((oi / D(str(before)) - 1) * 100).quantize(D("0.001"), rounding=ROUND_HALF_UP)
    return {"oi_usd": oi * mark, "oi_24h_pct": change, "funding_h_pct": (funding * 100).normalize(),
            "funding_yr_pct": (funding * 100 * HOURS_A_YEAR).normalize()}


def money_signed(x) -> str:
    """« −$2.4M », « +$349.7K », « +$812 »."""
    x = D(str(x))
    sign, a = ("−" if x < 0 else "+" if x > 0 else ""), abs(x)
    #: THE UNIT CHOSEN ON THE ROUNDED VALUE (framing 61, Vincent's small items): never « $1000.0K »
    units = (("B", D(10) ** 9), ("M", D(10) ** 6), ("K", D(10) ** 3))
    for i, (unit, size) in enumerate(units):
        if a >= size:
            q = (a / size).quantize(D("0.1"), rounding=ROUND_HALF_UP)
            if q >= 1000 and i:
                unit, size = units[i - 1]
                q = (a / size).quantize(D("0.1"), rounding=ROUND_HALF_UP)
            return f"{sign}${q}{unit}"
    q = a.quantize(D(1), rounding=ROUND_HALF_UP)
    return f"{sign}${(a / 1000).quantize(D('0.1'), rounding=ROUND_HALF_UP)}K" if q >= 1000 else f"{sign}${q}"


def pct_signed(share) -> str:
    """A share (0.3712) as a whole signed percentage: « +37 % »; « 0 % » when it rounds to none."""
    x = (D(str(share)) * 100).quantize(D(1), rounding=ROUND_HALF_UP)
    return f"{'+' if x > 0 else '−' if x < 0 else ''}{abs(x)}%"


def money_short(x) -> str:
    return volume_text(x).replace(" Vol", "")


def plan_view(f, *, candles, capture, marks, account, now_ms, history=None, summary=None,
              now=None, top=None, oi_24h=None, funding_rates=None) -> str:
    """A PLAN TO DECIDE, in the template of a trade (Vincent, 2026-10-06): its chart with
    the entry, stop and Target and the key levels that matter, the strategy, the trade
    block with Approve then Confirm, the plan's reasons at detection and now."""
    from openinterests.notify import momentum_texts as tg
    coin = f["instrument"]
    price, net = _price_now(coin, capture, marks)
    n = tg.numbers(f, price=None if price is None else (price, now_ms))
    if f.get("wait") or f.get("limit_order"):
        #: A WAIT'S FIGURES (M3, lot P4): B's at its cap, C's and A's at their exact limit — never at the price now
        o = (f.get("wait") or {}).get("order") or f.get("limit_order")
        n = tg.numbers(f, price=None if o is None else (Decimal(str(o["price"])), now_ms))
    grey = not ui.executable(f, marks)
    p = chart.payload(f, candles, mode="pre", until_ms=now_ms) if candles else None
    if p:
        #: ONE PRICE PER PAGE (the chart reads the network its header reads), and the
        #: trade's own lines (2026-10-06)
        if top is not None and f.get("rec_signal") is not None:
            #: THE SIGNAL'S TIMEFRAME FIRST AND ITS TRIGGER DRAWN (Vincent, 2026-10-13)
            trig = chart.trigger_payload(f["rec_signal"].get("trigger"), short=ui.is_short(f))
            p = dict(p, open_tf=(top.get("sig") or {}).get("chart_tf") or "4h", trigger=trig,
                     abc=(trig or {}).get("abc") or p["abc"],
                     **({"abc_tf_s": trig["abc_tf_s"]} if (trig or {}).get("abc_tf_s") else {}),
                     cvd=_cvd_param(top))
        p = dict(p, net=net, keys=chart.key_levels(f, float(n["basis"])),
                 held=[dict({"price": float(n["basis"]), "title": "Entry", "color": "#58a6ff"}, **entry_role(f)),
                                   {"price": float(n["stop"]), "title": "Stop", "color": "#FB7185"},
                                   {"price": float(f["target"]["price"]), "title": "Target", "color": "#4ADE80"}])
        if f.get("wait") or f.get("limit_order"):
            #: A PREPARED ENTRY'S PLAN DRAWN AT ITS OWN PRICE (independent review of 29cfa67c): its box where its line is
            p = dict(p, entry=float(n["basis"]))
            from openinterests.app import trade_view
            w = f.get("wait") or {}
            if w.get("sealed"):
                #: AN IDENTIFIABLE LEVEL, NAMED IN THE CHART AT ITS VALUE (M3, revision 4; review of cf158885): on its
                #: unit's chart, as the configuration's B and C — never a second price label beside the limit's
                name = re.split(r" [<>] ", w.get("words") or "", maxsplit=1)[-1] or "Trigger"
                order = (w.get("order") or {}).get("price")
                crossed = bool(w.get("triggered_ms"))
                #: CROSSED, NO LONGER AWAITED (the four journeys' review, 2026-10-29): « Triggered · B » on its unit —
                #: none at all when its limit rests at that very price, the Limit line says it
                if not (crossed and order is not None and float(order) == float(w["level"])):
                    trig = dict(p.get("trigger") or {})
                    trig["named"] = list(trig.get("named") or []) + [
                        {"price": float(w["level"]), "title": f"Triggered · {name}" if crossed else name,
                         "tf_s": chart.TF_S.get(w.get("timeframe"), 3600), "kind": "trigger",
                         **({} if crossed else {"awaited": True})}]
                    p = dict(p, trigger=trig)
            if trade_view.target_words(f):
                #: B'S TARGET IS ITS RULE UNTIL THE FILL (user review of 747ab456): drawn as certain as the card says it
                p = dict(p, held=[l for l in p["held"] if l["title"] != "Target"], target_rule=True)
    if top is not None and f.get("rec_signal") is not None:
        #: A RECOMMENDATION'S PAGE, v6 (Vincent, 2026-10-13): the answer first, the proofs after
        from openinterests.orders import funding as order_funding
        from openinterests.app import trade_view
        values = (capture or {}).get("ctx", {}).get(coin)
        body = trade_view.decide_page(f, n, top=top, p=p, capture=capture, now_ms=now_ms,
                                      perps=perps(values, before=(oi_24h or {}).get(coin)), base=_base(f),
                                      price=price, funding=order_funding.view(funding_rates, f, n), net=net)
        return ui.shell(f"{ui.short(coin)} plan", "Markets", _live(body, coin, net), tabs=False)
    body = (head(coin, price, back=ui.MARKETS, strategy=ui.strategy_name(f)) + stats(coin, capture, now_ms=now_ms)
            + '<div class="tgrid"><div class="tchart">' + (chart_html(p) if p else "") + "</div>"
            + '<div class="tside">' + again_block(f, n, summary)
            + plan_block(f, n=n, grey=grey) + "</div></div>" + criteria(f, now=now))
    return ui.shell(f"{ui.short(coin)} plan", "Markets", _live(body, coin, net), tabs=False)


def entry_role(f) -> dict:
    """THE ENTRY LINE'S ROLE AND NAME ON THE CHART (the four journeys' review, 2026-10-29): a limit — A from Confirm, C
    at its trigger — « Limit », placed once its order is on the book; an immediate entry's worst price, or B's cap, a
    bound, « Max buy » / « Min sell » — never drawn as an order resting."""
    if f.get("limit_order") or (f.get("wait") or {}).get("order"):
        #: A LIMIT CHOSEN AT THE TRADE NAMES ITS CONDITION (Builder cadrage 42): « Limit · Fib 50 % »
        o = f.get("limit_order") or {}
        name = f"Limit · {o['level']['words']}" if o.get("chosen") else "Limit"
        return {"role": "placed" if f.get("prepared_state") in ("resting", "partly") else "limit", "name": name}
    return {"role": "bound", "name": "Min sell" if ui.is_short(f) else "Max buy"}


#: THE LIQUIDATION'S LINE, the app's amber (`ui.CSS` `--oi-amber`): apart from the stop's red, the Target's green and the
#: entry's blue
LIQ_COLOUR = "#F0A93B"


def held_lines(pos, orders, f, liq=None) -> list:
    """The lines of a position held, from what rests on Testnet: the filled entry,
    the stop now resting, the Target sale — and its liquidation, `liq`, as Hyperliquid states it."""
    stops = [o for o in orders if o.get("intent") == "protect" and o.get("open") and o.get("trigger")]
    sale = [o for o in orders if o.get("intent") == "take_profit" and o.get("open")]
    #: THE FILL, NAMED IN THE CHART beside its mark (the four journeys' review, 2026-10-29)
    out = [{"price": float(pos["entry"]), "title": "Entry", "color": "#58a6ff", "name": "Filled"}]
    if f.get("partial") and not f["partial"].get("cancelling"):
        #: A PART FILLED, ITS REST STILL ON THE BOOK (the four journeys' review, 2026-10-29): the order resting, solid and
        #: named, apart from the fill — one price label when both share their price
        same = float(f["partial"]["px"]) == float(pos["entry"])
        out.append(dict({"price": float(f["partial"]["px"]), "title": "Limit", "color": "#58a6ff", "role": "placed",
                         "name": "Limit"}, **({"axis": False} if same else {})))
    if stops:
        out.append({"price": float(stops[-1]["trigger"]), "title": "Stop", "color": "#FB7185"})
    if sale:
        out.append({"price": float(f["target"]["price"]), "title": "Target", "color": "#4ADE80"})
    #: ITS LIQUIDATION ON THE CHART (Vincent, 2026-11-25 15:46, an open BTC short on Mainnet: « le niveau de liquidation
    #: n'est pas affiché sur le chart ? »): Hyperliquid's `liquidationPx` as the position is read — a reduce or a leverage
    #: change moves it at the next read —, dashed as the planned prices, named; none when Hyperliquid states none. Not an
    #: order: never dragged (only the ticket's Entry, Stop and Target are)
    if liq is not None:
        out.append({"price": float(liq), "title": "Liquidation", "color": LIQ_COLOUR, "name": "Liquidation"})
    return out


def position_block(f, pos, hl, orders, *, coin) -> str:
    """THE TRADE BLOCK WITH A POSITION (Vincent, 2026-10-06): the side and Hyperliquid's
    leverage, the PnL and its R; the size, the entry and the mark, the TP on the third
    planned for sale and the SL on the reference capital, the liquidation and the margin,
    the funding paid; Close position at its bottom."""
    size = hl["size"] if hl else pos["size"]
    entry = hl["entry"] if hl else pos["entry"]
    pnl = hl["pnl"] if hl else pos["pnl"]
    stops = [o for o in orders if o.get("intent") == "protect" and o.get("open") and o.get("trigger")]
    stop = D(str(stops[-1]["trigger"])) if stops else pos["stop"]
    sale = [o for o in orders if o.get("intent") == "take_profit" and o.get("open")]
    r = None if pnl is None or pos["risk"] <= 0 else _q(pnl / pos["risk"], "0.1")
    value = hl["value"] if hl else size * entry
    rows = (_row("Size", f"{h(format(abs(size).normalize(), 'f'))} {h(ui.short(coin))} · ${_q(value, '1'):,}")
            + _row("Entry → Mark", f'{h(price_text(entry))} → <span data-px>'
                   f'{h(price_text(pos["mark"])) if pos["mark"] is not None else "—"}</span>')
            + _tp_sl(f, entry=entry, size=size, stop=stop,
                     sale_qty=sale[0]["qty"] if sale else size, rested=(bool(sale), bool(stops)))
            + _row("Liq. · Margin", (f"{h(price_text(hl['liq']))} · ${_q(hl['margin']):,}"
                                     + (" cross" if hl["cross"] else "")) if hl and hl["liq"] is not None else "—")
            + _row("Funding", h(money(hl["funding"])) if hl else "—"))
    loss = pnl is not None and pnl < 0
    lev = {"value": hl["leverage"], "cross": hl["cross"]} if hl else None
    return (f'<div class="held{" loss" if loss else ""}" data-net="{net_tag()}" data-coin="{h(coin)}" data-kind="held" '
            f'data-entry="{entry}" data-size="{abs(size) * pos.get("sign", 1)}" data-risk="{pos["risk"]}">'
            f'<div class="ph">{_tag(f, _side(lev, f))}'
            f'<div class="pr"><b data-pnl>{h(money(pnl)) if pnl is not None else "—"}</b>'
            f'<em data-r>{h(r_text(r)) if r is not None else ""}</em></div></div>'
            f'<div class="hrs">{rows}</div>{decision_in_block(f)}</div>')


def closed_block(f, *, coin, size, entry, exit_, stop, sale_qty, fees, outcome, pnl, r,
                 opened_ms, closed_ms) -> str:
    """THE TRADE BLOCK ONCE CLOSED (Vincent, 2026-10-07, « vas-y »): the outcome and the
    P&L with its R at the top; the size, the entry and the exit as Testnet filled them, the
    TP on the third planned for sale and the SL on the reference capital, the fees, the
    period — the template of the plan and of the position, nothing more."""
    day = lambda t: _day(t).split(" ", 1)[1]             # « 6 Oct 10:00 »: one line on a phone
    when = day(closed_ms) if closed_ms else "—"
    if opened_ms and closed_ms and day(opened_ms)[:-6] == when[:-6]:
        when = when[-5:]                                # the same day: its time only
    rows = (_row("Size", f"{h(format(size.normalize(), 'f'))} {h(ui.short(coin))} · ${_q(size * entry, '1'):,}")
            + _row("Entry → Exit", f"{h(price_text(entry))} → {h(price_text(exit_)) if exit_ is not None else '—'}")
            + _tp_sl(f, entry=entry, size=size, stop=stop, sale_qty=sale_qty)
            + _row("Fees", f"−${_q(fees):,}" if fees is not None else "—")
            + _row("Period", (f"{h(day(opened_ms))} → {h(when)}" if opened_ms else "—")))
    said = "Closed · " + (outcome[len("closed "):] if outcome.startswith("closed ") else outcome)
    #: A CLOSED TRADE'S TAG IS GREY, whatever its result: the P&L says it
    return (f'<div class="held off{" loss" if pnl < 0 else ""}" data-kind="closed">'
            f'<div class="ph"><span class="tag">{h(said)}</span>'
            f'<div class="pr"><b>{h(money(pnl))}</b><em>{h(r_text(r)) if r is not None else ""}</em></div></div>'
            f'<div class="hrs">{rows}</div></div>')


#: HOW A PLAN NOT TAKEN ENDED, in the tag's words: before any entry, its window's state;
#: after its reference entry, its reference exit.
ENDED_BEFORE = {"invalidated": "stop before entry", "target reached": "Target before entry",
                "expired": "expired", "withdrawn": "withdrawn"}
ENDED_AFTER = {"initial stop": "stop", "stop crossed during interruption": "stop",
               "target": "Target", "trailing stop": "trailing stop"}


def ended_at(f) -> "int | None":
    """When a plan not taken ended: its reference exit, else its window's close, else
    its expiry — never a date to come."""
    w = f.get("entry_window") or {}
    at = ((f.get("result") or {}).get("exit") or {}).get("at") or w.get("closed_at")
    return ms(at or f["signal_expires_at"])


def ended_block(f) -> str:
    """A PLAN NOT TAKEN, ENDED (Vincent, 2026-10-07: « fais les 3 »), in the template of a
    closed trade: how it ended and its reference P&L with its R at the top; the buy limit,
    the reference entry and exit, the TP and the SL at the reference size, the period."""
    w, res = f.get("entry_window") or {}, f.get("result") or {}
    exit_ = res.get("exit") or {}
    entered = w.get("triggered_price") is not None
    how = ((ENDED_AFTER.get(exit_.get("reason"), exit_.get("reason")) if entered and exit_
            else ENDED_BEFORE.get(w.get("state"))) or "ended")
    ref = reference_outcome(f)
    limit, stop, size = D(w["max_price"]), D(f["initial_stop"]), D(f["size_ref"])
    day = lambda t: _day(t).split(" ", 1)[1]
    start, end = ms(f["entry"]["at"]), ended_at(f)
    when = day(end)
    if day(start)[:-6] == when[:-6]:
        when = when[-5:]
    rows = (_row("Buy limit", h(price_text(limit)))
            + (_row("Reference entry → exit", f"{h(price_text(w['triggered_price']))} → "
                    f"{h(price_text(exit_['price'])) if exit_ else '—'}") if entered else "")
            + _tp_sl(f, entry=limit, size=size, stop=stop, sale_qty=size)
            + _row("Period", f"{h(day(start))} → {h(when)}"))
    pnl = (f'<b>{h(money(ref[0]))}</b><em>{h(r_text(ref[1])) if ref[1] is not None else ""}'
           f'{" · incomplete" if ref[2] else ""}</em>') if ref else ""    # never entered: no result
    return (f'<div class="held off{" loss" if ref and ref[0] < 0 else ""}" data-kind="ended">'
            f'<div class="ph"><span class="tag">{h("Not taken · " + how)}</span>'
            f'<div class="pr">{pnl}</div></div><div class="hrs">{rows}</div></div>')


def trade_facts_of(lines, intention) -> dict:
    """WHAT THE TRADER WROTE OF A TRADE, for its card (swing trader experience mandate, lot 3): the margin as last read
    after the fill — True, None (« not read »), False (at fault), or absent before its first read — and the quantity
    the order was sent for."""
    out = {}
    for l in lines:
        if l.get("intention_id") != intention:
            continue
        if l.get("event") == "margin_checked":
            out["margin"] = l.get("holds")
        elif l.get("event") == "sent" and l.get("quantity") is not None:
            out["planned"] = l["quantity"]
    return out


def running_view(f, *, candles, capture, marks, account, now_ms, orders, history=None, hl=None,
                 now=None, top=None, oi_24h=None, known=None, facts=None) -> str:
    """A TRADE RUNNING, in the same template: the chart with its entry, stop and Target and
    the key levels that matter — Testnet's candles, as the position —, the strategy, the
    trade block with Close position, the plan's reasons at detection and now."""
    from . import web
    coin = f["instrument"]
    mark = marks.get(coin)
    pos = web.position(f, mark)
    p = chart.payload(f, candles, mode="post") if candles else None
    if p:
        p = dict(p, held=held_lines(pos, orders, f), net=net_tag())
    if top is not None and f.get("rec_signal") is not None:
        #: A POSITION'S PAGE, v6 (Vincent, 2026-10-13): its status, its card with Close position, then WHY — the
        #: conditions read again for information, never an exit — and CONTEXT
        from openinterests.app import trade_view
        if p:
            trig = chart.trigger_payload(f["rec_signal"].get("trigger"), short=ui.is_short(f))
            p = dict(p, open_tf=(top.get("sig") or {}).get("chart_tf") or "4h", trigger=trig,
                     abc=(trig or {}).get("abc") or p["abc"],
                     **({"abc_tf_s": trig["abc_tf_s"]} if (trig or {}).get("abc_tf_s") else {}),
                     cvd=_cvd_param(top))
        values = (capture or {}).get("ctx", {}).get(coin)
        body = trade_view.position_page(f, pos, hl, orders, top=top, p=p, capture=capture, now_ms=now_ms,
                                        perps=perps(values, before=(oi_24h or {}).get(coin)),
                                        net=provisional_net(pos, hl, orders, known), facts=facts)
        return ui.shell(f"{ui.short(coin)} position", "Portfolio", _live(body, coin, net_tag()), tabs=False)
    body = (head(coin, mark, back=ui.MARKETS, strategy=ui.strategy_name(f)) + stats(coin, capture, now_ms=now_ms)
            + '<div class="tgrid"><div class="tchart">' + (chart_html(p) if p else "") + "</div>"
            + '<div class="tside">' + position_block(f, pos, hl, orders, coin=coin)
            + "</div></div>" + criteria(f, now=now))
    return ui.shell(f"{ui.short(coin)} position", "Portfolio", _live(body, coin, net_tag()), tabs=False)


def provisional_net(pos, hl, orders, known) -> "dict | None":
    """AN OPEN POSITION'S NET SO FAR (swing product mandate, lot 4): `testnet.provisional` on Hyperliquid's
    unrealized P&L and `cumFunding.sinceOpen`, less the entry's fees from its fills; `fees_usd` beside. Nothing
    read: None."""
    from openinterests.execution import testnet
    if not hl or known is None:
        return None
    xs = [x for o in orders if o.get("intent") == "open" for x in known.get(o.get("oid") or -1, [])]
    fees = sum((D(x["fee"]) for x in xs), D(0)) if xs else None
    got = testnet.provisional(unrealized=hl.get("pnl"), since_open=hl.get("since_open"), entry_fees=fees,
                              risk=pos["risk"])
    return dict(got, fees_usd=None if fees is None else _q(fees))


def pages(fiches, *, root, capture, marks, scan, now_ms, account=None, numbers=None, held=None,
          tops=None, funding_rates=None) -> dict:
    """Every trade's page, at its address (`ui.trade_href`): a plan to decide or a trade running — NO MARKET
    PAGE (Vincent, 2026-10-16: every link to one opens the concerned trade's). `numbers`: `{card number: plan_id}`
    of every proposal — a number re-proposed since leads to its plan's page now. The former address
    (`plan-<id>.html`) leads to the trade's."""
    from openinterests.execution import testnet, trader
    files = {chart.LIBRARY_FILE: chart.library()}
    journal = read_lines(trader.paths(root)["journal"]) if root else []
    trades = read_lines(trader.paths(root)["trades"]) if root else []
    summary, closes = testnet.by_intention(trades), closed_at(trades)
    #: THE ENTRY'S FILLS AS KEPT (no read here): an open position's fees (lot 4)
    from . import trades as tr
    known = tr.fills(root, None, journal) if root else None
    candles_of = (lambda c: chart.load_candles(root, c)) if root else (lambda c: [])
    hist = lambda c: history_rows(fiches, c, summary=summary, closes=closes, now_ms=now_ms)
    by_id = {f["plan_id"]: f for f in fiches}
    #: A RECOMMENDATION'S TOP, computed outside the order path (`pages.render_live(top=…)`)
    oi_24h = cap.open_interests_at(root, now_ms - cap.D_MINUS_1_MS) if root and tops else {}
    for f in fiches:
        coin = f["instrument"]
        if ui.is_open(f):
            entry = (summary.get(f["approval"]["intention_id"]) or {}).get("entry") or {}
            page = running_view(f, candles=candles_of(coin), capture=capture, marks=marks, account=account,
                                now_ms=now_ms, orders=orders_of(journal, f, entry_avg=entry.get("avg")),
                                history=hist(coin), hl=(held or {}).get(coin),
                                now=criteria_now(f, capture=capture, scan=scan, root=root, now_ms=now_ms),
                                top=(tops or {}).get(f["plan_id"]), oi_24h=oi_24h, known=known,
                                facts=trade_facts_of(trades, f["approval"]["intention_id"]))
        elif f.get("status") == "active" and f.get("entry_window") and f.get("target") \
                and f["execution"]["state"] == "not entered" and now_ms < ms(f["signal_expires_at"]):
            page = plan_view(f, candles=candles_of(coin), capture=capture, marks=marks, account=account,
                             now_ms=now_ms, history=hist(coin), summary=summary,
                             now=criteria_now(f, capture=capture, scan=scan, root=root, now_ms=now_ms),
                             top=(tops or {}).get(f["plan_id"]), oi_24h=oi_24h, funding_rates=funding_rates)
        else:
            continue
        if (f.get("approval") or {}).get("number") or f.get("href"):
            files[ui.file_of(ui.page_href(f))] = page
    #: A NUMBER WITHOUT ITS OWN PAGE — re-proposed since, or a plan not taken —
    #: leads to its plan's page now (a closed trade's page is `trades.pages`').
    known = {(f["instrument"], (f.get("approval") or {}).get("number")) for f in fiches}
    for n, pid in sorted((numbers or {}).items()):
        f = by_id.get(pid)
        if f is not None and (f["instrument"], n) not in known:
            files.setdefault(ui.file_of(ui.trade_href(f["instrument"], n)), ui.redirect(ui.page_href(f)))
    #: A TRADE'S ADDRESS WITHOUT A PAGE HERE — its plan past, not taken — leads to Markets; a closed trade's page
    #: (`trades.pages`) is written over it
    for f in fiches:
        href = ui.page_href(f)
        if href:
            files[f"plan-{f['plan_id']}.html"] = ui.redirect(href)
            files.setdefault(ui.file_of(href), ui.redirect("/" + ui.MARKETS))
    return files
