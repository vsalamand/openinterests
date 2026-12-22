"""THE STRATEGY BUILDER (Strategy Builder v2 mandate §1, §5; the mock-up v5): one strategy's
draft as a catalogue the admin checks — a sticky top bar (its states, Preview, Save, ⋯),
four sections (Criteria, Key levels, Risk, What it would produce) as a rail on a desktop
and tabs on a phone. Criteria by family, each window with what the product computes today;
key levels as sentences; risk typed freely, a value beyond what the trader executes marked
in amber; the output it would produce, activating nothing. A static page: its script reads
the draft from the editor's API, sends it small operations behind the press header, and
words nothing itself — the words, the builder twins and the catalogue come from the server.
"""
from __future__ import annotations

import json

from openinterests.market import chart
from openinterests.app import market_page as market, ui

from openinterests.ideas.strategies import catalogue
from openinterests.app import edit_page, strategy_pages as pages

h = ui.h
#: THE PAGE OVER THE PLAYBOOK LIST (lot A): only the sheet and its status, the list seen behind
EMBED_CSS = ("<style>html.oiembed,html.oiembed body{background:transparent!important}html.oiembed body *{visibility:hidden}"
             "html.oiembed #blayer,html.oiembed #blayer *{visibility:visible}#bembedsay{margin:14px 0 0}</style>")
CSS = ("<style>html{scroll-padding-top:calc(var(--bh,96px) + 8px)}@media(max-width:800px){html{scroll-padding-bottom:64px}}.btop{position:sticky;top:var(--st,0px);z-index:5;background:var(--oi-bg);border-bottom:1px solid var(--oi-line);"
       "padding:10px 16px}.brow{display:flex;align-items:center;gap:8px;flex-wrap:nowrap}.brow h1{flex:1;margin:0;font-size:19px;"
       "font-weight:600;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
       "@media(max-width:520px){.brow h1{font-size:16px}.brow .bbtn{padding:7px 10px}}"
       ".bhead{padding:10px 16px 12px;border-bottom:1px solid var(--oi-line)}.bsum{margin:10px 0 0;display:grid;gap:6px;font-size:13px}"
       ".bsum div{display:grid;grid-template-columns:72px minmax(0,1fr);gap:8px}.bsum dt{color:var(--oi-sub)}.bsum dd{margin:0;color:#E4E4E0;line-height:1.45}"
       ".bsum summary{cursor:pointer;color:#58A6FF}.bsum ul{margin:6px 0 0;padding-left:18px;color:var(--oi-soft)}"
       ".bbtn{border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-text);border-radius:10px;"
       "padding:8px 14px;font:inherit;font-weight:500;cursor:pointer;text-decoration:none}.bbtn.pri{background:var(--oi-text);color:var(--oi-bg)}"
       ".bbtn:disabled{opacity:.45;cursor:not-allowed}.bst{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}.chipst{font-size:12px;"
       "border-radius:999px;padding:2px 10px;border:1px solid var(--oi-line2);color:var(--oi-sub)}.chipst.draft{color:var(--oi-amber);border-color:transparent;"
       "background:rgba(233,180,76,.12)}.chipst.on{color:var(--oi-up);border-color:transparent;background:rgba(61,214,140,.12)}"
       ".d-obs{background:#0F1D33;color:#58A6FF}.kcard.obsr{cursor:default;border-left-color:var(--oi-line2)}.kcard.obsr .ksub{color:var(--oi-dim);font-size:12.5px;margin-top:2px}"
       ".obsl{display:flex;gap:10px;align-items:flex-start;margin-top:8px;padding-top:8px;border-top:1px solid var(--oi-line)}"
       ".knm+.obsl{border-top:0;padding-top:0;margin-top:6px}.obsl .kmid{display:flex;flex-direction:column;gap:2px}"
       ".bmenu{position:absolute;right:16px;top:56px;background:var(--oi-raise);border:1px solid var(--oi-line2);border-radius:12px;padding:6px;z-index:9}"
       ".bmenu a,.bmenu button{display:block;width:100%;text-align:left;border:0;background:none;color:var(--oi-text);padding:9px 12px;"
       "border-radius:8px;font:inherit;text-decoration:none;cursor:pointer}.bmenu .off{color:var(--oi-dim);cursor:default}"
       ".bbody{display:grid;grid-template-columns:180px minmax(0,1fr) 300px}.brail,.bpv{position:sticky;top:var(--bh,96px);"
       "align-self:start;max-height:calc(100vh - var(--bh,96px));overflow:auto}.bpv{border-left:1px solid var(--oi-line);padding:14px;"
       "background:var(--oi-bg)}.bpv h3{margin:0;font-size:15px}.bpvh{display:flex;justify-content:space-between;align-items:center;gap:8px}"
       ".bpv input{width:100%;background:var(--oi-bg);border:1px solid var(--oi-line2);color:var(--oi-text);border-radius:9px;padding:7px 9px;"
       "font:inherit;margin:8px 0}.bres{border-top:1px solid var(--oi-line);padding:8px 0}.bres b{display:flex;justify-content:space-between}"
       ".bres small{color:var(--oi-sub);display:block}.pass{color:var(--oi-up)}.fail{color:var(--oi-down)}.undecidable{color:var(--oi-amber)}"
       ".incomplete{color:var(--oi-sub)}.bstale{background:rgba(233,180,76,.12);color:var(--oi-amber);border-radius:9px;padding:7px 9px;"
       "font-size:12.5px;margin:8px 0}.bsheetbtn{display:none}#bpvclose{display:none}@media(max-width:800px){#bpvclose{display:inline-flex}.bpv{display:none}.bpv.open{display:block;"
       "position:fixed;inset:auto 0 0 0;max-height:78vh;overflow:auto;border:0;border-top:1px solid var(--oi-line2);border-radius:18px 18px 0 0;"
       "z-index:20;padding-bottom:calc(14px + env(safe-area-inset-bottom,0px))}.bsheetbtn{display:flex;position:sticky;bottom:0;"
       "width:100%;justify-content:space-between;border:0;border-top:1px solid var(--oi-line);background:var(--oi-bg);color:var(--oi-text);"
       "padding:13px 16px;font:inherit;font-weight:500}}"
       ".brail{padding:14px 8px;border-right:1px solid var(--oi-line)}"
       ".brail button,.btabs button{border:0;background:none;color:var(--oi-sub);font:inherit;font-weight:500;cursor:pointer}"
       ".brail button{display:block;width:100%;text-align:left;padding:10px 12px;border-radius:10px}.brail button[aria-current=true]"
       "{background:var(--oi-raise);color:var(--oi-text)}.btabs{display:none;overflow-x:auto;white-space:nowrap;border-bottom:1px solid var(--oi-line)}"
       ".btabs button{padding:12px 10px;border-bottom:2px solid transparent}.btabs button[aria-current=true]{color:var(--oi-text);"
       "border-color:var(--oi-text)}@media(max-width:800px){.bbody{display:block}.brail{display:none}.btabs{display:flex}}"
       ".bmain{padding:14px 16px 40px;min-width:0}.bmain h2{font-size:18px;margin:4px 0}.bsub{color:var(--oi-sub);font-size:13.5px;margin:0 0 12px}"
       ".bchips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}.bchip{border:1px solid var(--oi-line2);border-radius:999px;"
       "padding:4px 6px 4px 11px;font-size:13px;display:inline-flex;gap:6px;align-items:center}.bchip.nc{border-style:dashed;color:var(--oi-sub)}"
       ".bchip button{border:0;background:var(--oi-chip);color:var(--oi-sub);border-radius:50%;width:20px;height:20px;cursor:pointer}"
       ".bfam{border-top:1px solid var(--oi-line)}.bfamh{display:flex;width:100%;gap:8px;border:0;background:none;color:var(--oi-text);"
       "font:inherit;font-weight:600;padding:13px 2px;cursor:pointer;text-align:left}.bfamh span{margin-left:auto;color:var(--oi-sub);"
       "font-weight:400;font-size:13px}.bmet{border:1px solid var(--oi-line);border-radius:12px;margin:0 0 8px;padding:11px 13px;background:var(--oi-panel)}"
       ".bmet label{display:flex;gap:10px;cursor:pointer}.bmet input[type=checkbox]{width:18px;height:18px;accent-color:#58A6FF}"
       ".bstatus{margin:4px 0 0;font-size:12.5px;color:var(--oi-sub);min-height:1.2em}"
       ".bstatus.no{color:var(--oi-down)}.bsum .sb.against{border-color:var(--oi-down)}.sv .bad{color:var(--oi-down)}.sv s{color:var(--oi-sub)}"
       ".btitle{font-size:14px;margin:12px 0 6px}.bchart{height:300px;border:1px solid var(--oi-line);border-radius:12px;overflow:hidden}"
       ".bfig{width:100%;border-collapse:collapse;margin:10px 0;font-size:13px}.bfig td{padding:5px 6px;border-top:1px solid var(--oi-line);vertical-align:top}"
       ".bfig td:nth-child(2){font-variant-numeric:tabular-nums;white-space:nowrap}.bfig td:nth-child(3){color:var(--oi-sub)}"
       ".bchange{margin-top:14px}.bchange summary{cursor:pointer;color:#58A6FF;padding:6px 0}"
       ".bnow{margin:6px 0 0;font-size:12.5px;color:var(--oi-soft)}"
       ".bhow summary{cursor:pointer;color:var(--oi-sub);font-size:12px;margin-top:4px}"
       ".bdet summary{cursor:pointer;color:var(--oi-sub);font-size:12.5px;padding:4px 0}.bfig2{width:100%;border-collapse:collapse;font-size:12.5px;color:var(--oi-sub)}"
       ".bfig2 td{padding:4px 6px;border-top:1px solid var(--oi-line);vertical-align:top}"
       ".klist,#bcrit{display:flex;flex-direction:column;gap:8px;margin-bottom:12px}"
       ".kcard{display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-line);"
       "border-left:3px solid var(--oi-up);cursor:pointer}.kcard.off{border-left-color:var(--oi-line2)}.kcard.off .kmid{opacity:.5}"
       ".kmid{flex:1;min-width:0}.knm{font-weight:600;font-size:16px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}"
       ".kval{color:var(--oi-sub);font-size:13.5px;font-variant-numeric:tabular-nums}"
       ".kstate{flex:none;font-size:12.5px;font-weight:600;width:52px;text-align:right}.kstate.on{color:var(--oi-up)}.kstate.off{color:var(--oi-dim)}"
       ".dir{font-size:11px;font-weight:600;letter-spacing:.05em;text-transform:uppercase;padding:1px 6px;border-radius:5px;white-space:nowrap}"
       ".d-long{background:#13241A;color:var(--oi-up)}.d-short{background:#2A1418;color:var(--oi-down)}.d-both{background:var(--oi-chip);color:var(--oi-sub)}"
       ".d-wait{background:#2A2210;color:var(--oi-amber)}"
       ".kwide{width:100%;min-height:48px}.kadd{border-style:dashed;color:#58A6FF;border-color:#24364D;background:transparent}"
       ".seg{display:flex;gap:4px;padding:4px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-line)}"
       ".seg button{flex:1;min-height:38px;border:0;border-radius:9px;background:transparent;color:var(--oi-sub);font:inherit;font-weight:500;padding:4px 8px;"
       "white-space:nowrap;line-height:1.15;cursor:pointer}.seg button small{display:block;font-size:11px;color:var(--oi-dim);font-weight:400}"
       ".seg button[aria-pressed=true]{background:var(--oi-chip);color:var(--oi-text)}.seg.many{flex-wrap:wrap}.seg.many button{flex:1 1 45%}"
       ".seg button:disabled{opacity:.3;cursor:default}"                 # never looks choosable (Vincent, 2026-10-12)
       ".field{display:flex;flex-direction:column;gap:6px;margin-bottom:16px}.field>label{font-size:12.5px;color:var(--oi-sub)}"
       ".bnum{width:110px;min-height:42px;border-radius:10px;border:1px solid var(--oi-line2);background:var(--oi-bg);color:var(--oi-text);padding:0 10px;font:inherit}"
       ".vals{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.yr,.rng{color:var(--oi-sub);font-size:13px}"
       ".ex{display:flex;gap:10px;margin-bottom:16px}.ex figure{flex:1;margin:0;padding:10px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-line);text-align:center}"
       ".ex figure.yes{border-color:#24432F}.ex figure.no{opacity:.6}.ex figcaption{font-size:13px;font-weight:600}.ex .yes figcaption{color:var(--oi-up)}"
       ".scrim{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:55}"
       ".sheet{position:fixed;z-index:60;background:var(--oi-panel);border:1px solid var(--oi-line2);display:flex;flex-direction:column;right:0;top:0;bottom:0;width:420px;max-width:100%}"
       ".sheeth{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--oi-line)}.sheeth h3{margin:0;flex:1;font-size:17px}"
       ".sheeth .icon{width:40px;height:40px;border-radius:12px;border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-text);font-size:20px;cursor:pointer}"
       ".sheetb{flex:1;overflow:auto;padding:16px}.sheetf{display:flex;gap:8px;padding:12px 16px calc(12px + env(safe-area-inset-bottom,0px));border-top:1px solid var(--oi-line)}"
       ".sheetf .bbtn{flex:1;min-height:46px}"
       ".search{width:100%;min-height:44px;border-radius:10px;border:1px solid var(--oi-line2);background:var(--oi-bg);color:var(--oi-text);padding:0 12px;font:inherit;margin-bottom:12px}"
       ".grp{font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--oi-sub);margin:14px 0 6px}"
       ".pick{display:flex;align-items:center;gap:10px;width:100%;padding:12px;border:1px solid var(--oi-line);border-radius:10px;background:var(--oi-panel);margin-bottom:6px;"
       "text-align:left;color:var(--oi-text);font:inherit;cursor:pointer}.pick .knm{flex:1;font-weight:500;font-size:15px}.pick.na{cursor:default}.pick.na .knm{color:var(--oi-sub)}"
       ".pick .chev{color:var(--oi-dim)}.pick[hidden],#blayer [hidden]{display:none}"
       "@media(max-width:800px){.sheet{top:auto;left:0;width:100%;max-height:88vh;border-radius:18px 18px 0 0}}"
       ".btitlebox{flex:1;min-width:0;display:flex;align-items:center;gap:8px;flex-wrap:wrap}.btitlebox h1{flex:0 1 auto;font-size:18px;white-space:normal;cursor:pointer}"
       ".btitlebox .bst{margin:0;display:flex;gap:6px;flex-wrap:wrap}"
       ".bsum{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}.bsum .sb{display:block;padding:8px 10px;border-radius:10px;background:var(--oi-panel);border:1px solid var(--oi-line);min-width:0}"
       ".sk{font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--oi-dim)}.sv{font-size:13.5px;font-weight:500}"
       "@media(max-width:800px){.bsum{grid-template-columns:repeat(2,minmax(0,1fr))}}"
       "#btrade .card{margin:0}.kcardlist,.card{border-radius:14px;background:var(--oi-panel);border:1px solid var(--oi-line);overflow:hidden}"
       ".cardh{display:flex;align-items:center;justify-content:space-between;padding:12px 14px;border-bottom:1px solid var(--oi-line);font-weight:600}"
       ".cardh button.dir{border:0;cursor:pointer}"
       ".prow{display:flex;align-items:center;gap:12px;width:100%;padding:14px;border:0;border-bottom:1px solid var(--oi-line);background:none;text-align:left;color:var(--oi-text);font:inherit;cursor:pointer}"
       ".prow:last-child{border-bottom:0}.prow:hover{background:#141418}.pk{width:110px;flex:none;color:var(--oi-sub)}.pv{flex:1;min-width:0;font-weight:500}"
       ".btf{display:inline-flex;align-items:center;margin:8px 0 2px;padding:5px 12px;border-radius:8px;background:var(--oi-text);color:var(--oi-bg);"
       "font-weight:600;font-size:15px;letter-spacing:.01em}.btf[hidden]{display:none}"
       "#bchart{position:relative}.bnamed{position:absolute;left:8px;z-index:3;pointer-events:none;font-size:11px;line-height:15px;color:var(--oi-soft);"
       "background:rgba(11,14,19,.78);padding:0 5px;border-radius:4px}"
       ".bempty.slim{height:52px}.pv.bad{color:var(--oi-amber)}.bwarn{border:1px solid rgba(233,180,76,.45);background:rgba(233,180,76,.08);border-radius:12px;"
       "padding:12px 14px;margin-bottom:14px}.bwarn ul{margin:6px 0 10px;padding-left:18px}.bwarnb{display:flex;gap:8px;justify-content:flex-end}"
       ".srule{padding:0}.srule .pv{background:none;border:0;color:inherit;font:inherit;font-weight:500;text-align:left;padding:12px 14px;cursor:pointer}"
       ".srule .icon{margin-right:10px}.inv.bad{color:var(--oi-amber)}"
       ".pv small{display:block;color:var(--oi-sub);font-weight:400;font-size:12.5px;margin-top:2px}.bres .waiting{color:var(--oi-amber)}"
       ".bres small+small{display:block}.inv{color:var(--oi-sub);padding:4px 0 2px}"
       ".figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:12px 0 16px}.fig{padding:10px 12px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-line)}"
       ".fk{font-size:12px;color:var(--oi-sub)}.fv{font-size:17px;font-weight:600;font-variant-numeric:tabular-nums}"
       "@media(max-width:800px){.figs{grid-template-columns:repeat(2,minmax(0,1fr))}}"
       ".bempty{height:160px;display:flex;align-items:center;justify-content:center;color:var(--oi-dim);border:1px dashed var(--oi-line2);border-radius:14px;margin-bottom:16px}"
       ".mkt{margin-bottom:10px;max-width:420px}.why{margin:0;padding-left:18px;display:flex;flex-direction:column;gap:8px}"
       ".brh{display:flex;justify-content:space-between;align-items:center}.bres{cursor:pointer}"
       ".barea{width:100%;border-radius:10px;border:1px solid var(--oi-line2);background:var(--oi-bg);color:var(--oi-text);padding:10px;font:inherit}"
       ".spin{display:inline-block;width:14px;height:14px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;"
       "margin-right:8px;vertical-align:-2px;animation:spin .8s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}"
       ".bbtn.busy{opacity:1;cursor:progress}#bpv.busy .bres{opacity:.35}"
       "#bpv.flash .bres{animation:pvflash 1.2s ease-out}@keyframes pvflash{0%{background:#14281C}100%{background:transparent}}"
       "@media(prefers-reduced-motion:reduce){.spin,#bpv.flash .bres{animation:none}}"
       ".bsentence{margin:6px 0 0;font-size:13px;line-height:1.45;color:var(--oi-soft)}"
       ".bmet small{display:block;color:var(--oi-sub)}.bbadge{display:inline-block;margin:6px 0 0;padding:2px 8px;border:1px solid var(--oi-line2);"
       "border-radius:999px;font-size:12px;color:var(--oi-soft)}.bdraw{display:block;color:var(--oi-sub);margin-top:6px}"
       ".bcfg{position:relative;margin:10px 0 0 28px;padding:10px 34px 0 0;border-top:1px solid var(--oi-line)}"
       ".bx{position:absolute;top:6px;right:0;width:28px;height:28px;border:1px solid var(--oi-line2);border-radius:8px;background:var(--oi-raise);"
       "color:var(--oi-sub);font-size:16px;line-height:1;cursor:pointer}.bx:hover{color:var(--oi-down);border-color:var(--oi-down)}"
       ".badd{display:block;margin:10px 0 0 28px;width:calc(100% - 28px);border:1px dashed var(--oi-field);background:none;color:#58A6FF;"
       "border-radius:10px;padding:9px 12px;font:inherit;text-align:left;cursor:pointer}"
       ".bplab{display:inline-flex;gap:6px;align-items:center;color:var(--oi-sub);font-size:13px}.btag{font-size:12.5px;margin-top:6px}.btag.ap{color:#58A6FF}.btag.al{color:var(--oi-sub)}.bnote{color:var(--oi-sub);font-size:12.5px;margin-top:4px}.bcfg.off>*:not(.bx):not(.boff){opacity:.45}.boff{color:var(--oi-sub);font-size:12.5px;margin:0 0 6px}.bmod{border-top:1px solid var(--oi-line);padding:10px 0}.bmod b{display:inline-block;margin-right:8px}.bdef{color:var(--oi-amber);font-size:12px}.bmod select,.bmod input{max-width:100%;min-width:0}.bflash{margin:6px 0 0;color:var(--oi-up);font-size:13px}.bflash.no{color:var(--oi-down)}"
       ".bwin{display:flex;flex-wrap:wrap;gap:6px}.bwin button{border:1px solid var(--oi-line2);background:var(--oi-bg);color:var(--oi-text);"
       "border-radius:9px;padding:5px 10px;font:inherit;font-size:13px;cursor:pointer}.bwin button[aria-pressed=true]"
       "{background:var(--oi-text);color:var(--oi-bg)}.bwin .configurable,.bwin .signal{border-style:dashed}.bwin button:disabled"
       "{opacity:.4;text-decoration:line-through;cursor:not-allowed}.bsay{font-size:12.5px;color:var(--oi-sub);margin:6px 0}"
       ".bsay.nc{color:var(--oi-amber)}.bset{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px}.bset select,"
       ".bset input{background:var(--oi-bg);border:1px solid var(--oi-line2);color:var(--oi-text);border-radius:9px;padding:7px 9px;font:inherit}"
       ".bset input{width:96px}.bpre{border:0;background:var(--oi-chip);color:var(--oi-text);border-radius:8px;padding:4px 9px;font:inherit;"
       "font-size:12.5px;cursor:pointer}.bcond{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--oi-panel);"
       "border:1px solid var(--oi-line);border-radius:12px;padding:11px 13px;margin-bottom:8px}.bcond select,.bcond input{background:var(--oi-bg);"
       "border:1px solid var(--oi-line2);color:var(--oi-text);border-radius:9px;padding:6px 8px;font:inherit}.bcond input{width:70px}"
       ".brisk{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px}.brf{background:var(--oi-panel);"
       "border:1px solid var(--oi-line);border-radius:12px;padding:11px 13px}.brf label{font-weight:500}.brf .in{display:flex;gap:8px;"
       "align-items:center;margin-top:6px}.brf input,.brf select{width:100%;background:var(--oi-bg);border:1px solid var(--oi-line2);color:var(--oi-text);"
       "border-radius:9px;padding:7px 9px;font:inherit}.bamber{margin-top:7px;font-size:12.5px;color:var(--oi-amber);"
       "background:rgba(233,180,76,.12);border-radius:8px;padding:5px 8px}.bout{display:flex;gap:10px;background:var(--oi-panel);"
       "border:1px solid var(--oi-line);border-radius:12px;padding:13px;margin-bottom:8px;cursor:pointer}.bout[aria-disabled=true]"
       "{opacity:.5;cursor:not-allowed}.bout small{display:block;color:var(--oi-sub)}.bnote{color:var(--oi-sub);font-size:13px;"
       "border-left:2px solid var(--oi-line2);padding-left:10px;margin-top:12px}.bsearch{width:100%;background:var(--oi-panel);border:1px solid var(--oi-line2);"
       "color:var(--oi-text);border-radius:10px;padding:9px 11px;font:inherit;margin-bottom:6px}.bmx{border-collapse:collapse;font-size:12.5px;"
       "font-variant-numeric:tabular-nums}.bmx th,.bmx td{padding:5px 8px;border-top:1px solid var(--oi-line);text-align:left}.bmx th"
       "{color:var(--oi-sub);font-weight:500}.bmx small{display:block;color:var(--oi-dim);font-size:11px}"
       "button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid #58A6FF;outline-offset:2px}"
       #: RULES (the Playbook mock-ups v11, 2026-10-27): a role by its section and its colour, never a tag
       ".rtf{display:flex;align-items:center;gap:16px;margin:0 0 22px}.rtf .rk{font-size:13px;color:var(--oi-sub);width:84px}"
       ".rseg button{min-width:84px}.rsec{margin:0 0 26px}.rsech{display:flex;align-items:center;gap:10px;margin:0 0 10px}"
       ".rsech h3{margin:0;font-size:17px;font-weight:600;display:flex;align-items:center;gap:9px}"
       ".rsech h3 i{width:10px;height:10px;border-radius:3px;display:inline-block}.rn{font-size:13px;font-weight:500;color:var(--oi-sub);"
       "background:var(--oi-raise);border-radius:999px;padding:1px 8px}.ru{font-size:13px;color:var(--oi-sub)}"
       ".radd{margin-left:auto;border:1px dashed;border-radius:10px;padding:6px 12px;font:inherit;font-weight:500;font-size:14px;"
       "background:transparent;cursor:pointer}.rsub{font-size:12.5px;color:var(--oi-sub);margin:14px 0 6px}"
       "#bsummary[hidden]{display:none}.rrows{border-left:3px solid;margin-bottom:8px}.rsec>.seg{max-width:420px;margin-bottom:10px}"
       ".kcard.r-setup,.rrows.r-setup{border-left-color:#58A6FF}.rrows.r-entry,.kcard.r-entry{border-left-color:#A78BFA}"
       ".kcard.r-context{border-left-color:#2DD4BF}.kcard.r-abstain{border-left-color:#FB923C}"
       ".pick .kuse{display:block;color:var(--oi-sub);font-size:12.5px;font-weight:400}.fixed{display:inline-flex;padding:8px 12px;"
       "border-radius:10px;border:1px solid var(--oi-line)}@media(max-width:520px){.rtf{flex-direction:column;align-items:stretch;gap:8px}"
       ".rseg button{min-width:0}}"
       "#bschemawrap{padding:14px 16px 0}.bschema{border:1px solid var(--oi-line);border-radius:14px;background:var(--oi-bg);padding:8px 16px 4px;margin:0 0 6px}"
       ".bschema svg{display:block}.bschema .sch-m{display:none}@media(max-width:520px){.bschema .sch-d{display:none}.bschema .sch-m{display:block}"
       ".bschema{padding:10px 10px 4px}}.rsubh{display:flex;align-items:center;justify-content:space-between}"
       ".radd.rsmall{padding:3px 10px;font-size:13px}.rrows.r-plan{border-left-color:var(--oi-soft)}.rrows.r-context{border-left-color:#2DD4BF}"
       "#btrade .card>.prow{display:none}#btrade .btitle{margin-top:18px}#buni .kcardlist{border-left:3px solid #2DD4BF;margin-bottom:8px}#brisk .kcardlist{margin-top:8px}</style>")

SCRIPT = r"""
(function () {
  var K = JSON.parse(document.getElementById("oicat").textContent);
  if (!K.id) { K.id = new URLSearchParams(location.search).get("id") || ""; }
  var api = "/api/strategies/" + K.id, el = function (x) { return document.getElementById(x); };
  //: THE SWITCH OF THE PLAYBOOK LIST (Builder lot A, 2026-11-01): the list opens this page over itself, only its Activate /
  //: Deactivate sheet shown — the same sheet, endpoint and refusals; closing it tells the list, which re-reads its states
  var EMBED = new URLSearchParams(location.search).get("sheet") === "switch";
  if (EMBED) document.documentElement.classList.add("oiembed");
  var S = {doc: null, words: null, builder: [], draft: false, base: null, running: null, section: "rules", open: {}, menu: false};
  //: RULES · PLAN · RISK · UNIVERSE (Vincent, 2026-10-27): Criteria and Key levels are one page, in the decision's order
  var SECTIONS = [["rules", "Rules"]];
  var USABLE = {computed: 1, configurable: 1, signal: 1};
  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function shift(s, k) {                       // the decimal point moved k places, never a float
    var neg = s[0] === "-", t = neg ? s.slice(1) : s, p = t.split("."), i = p[0], f = p[1] || "";
    if (k > 0) { f = f + "0".repeat(k); i = i + f.slice(0, k); f = f.slice(k); }
    else { i = "0".repeat(-k) + i; f = i.slice(i.length + k) + f; i = i.slice(0, i.length + k); }
    i = i.replace(/^0+(?=\d)/, ""); f = f.replace(/0+$/, "");
    return (neg ? "-" : "") + (i || "0") + (f ? "." + f : "");
  }
  function pct(unit) { return unit === "%" || unit === "%/h"; }
  function say(t) { el("bsay").textContent = t || ""; }
  function post(verb, body) {
    return fetch(api + "/" + verb, {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"},
      body: JSON.stringify(body || {})}).then(function (r) { return r.json().then(function (j) { return [r.status, j]; }); });
  }
  function take(j, isDraft) { S.converts = j.converts || []; S.appliesConverts = j.applies_converts || []; S.doc = j.draft || j.base; S.words = j.words; S.builder = j.builder || []; S.roles = j.roles || []; S.roleWords = j.role_words || {}; S.abstains = j.abstains || []; S.running = j.running; S.live = j.live || null; S.draft = isDraft;
    S.observed = j.observed || null;
    //: CONFIGURATION → ENTRY (timeframe mandate): a version on its units' closes, its configuration and what it lacks
    S.v2 = !!(S.doc && S.doc.clock === "unit-closes"); S.conf = j.configuration || null; S.incomplete = j.incomplete || null;
    //: THE VERSION THE DRAFT WAS MADE FROM, as the page first read it — an edit's answer does not repeat it
    if (j.base) S.baseDoc = j.base;
    if ("archived" in j) S.archived = j.archived; if (j.name) S.name = j.name; if ("scannable" in j) S.scannable = j.scannable; }
  //: ONE EDITING RULE (usability §2.3): every control sends on change; one polite region says what happened
  function status(t, no) { var s = el("bstatus"); s.textContent = t; s.className = "bstatus" + (no ? " no" : "");
    //: OVER THE PLAYBOOK LIST (lot A), the page hidden: what the sheet's action answered is said in the sheet itself
    var b = EMBED && document.querySelector("#blayer .sheetb");
    if (b) { var p = el("bembedsay") || b.appendChild(document.createElement("p")); p.id = "bembedsay"; p.textContent = t; p.className = "bstatus" + (no ? " no" : ""); } }
  function refuse(t) { status("Not saved: " + t, true); }
  //: A VERSION BEFORE, CONVERTED AT ITS FIRST EDIT (the editor's `configuration.upgrade`): what it changes in its
  //: behaviour, from a dry run of the same edit, said before anything is written — Cancel writes nothing
  function guarded(body, go) {
    if (S.v2) return go();
    status("Saving…");
    post("edit", Object.assign({}, body, {dry: true})).then(function (r) {
      if (r[0] !== 200) return refuse(r[1].say || "nothing written.");
      var cv = r[1].converts || []; if (!cv.length) return go();
      status("");
      sheet("Converts to the new rules", convertList(cv, r[1].changed), [["Cancel", function () { closeSheet(); render(); status("Nothing written"); }], ["Convert", function () { closeSheet(); go(); }, true]]); }); }
  function convertList(cv, changed) {
    return '<div class="kcardlist" id="bconverts">' + cv.concat(changed || []).map(function (x) {
      return '<div class="prow"><span class="pv">' + esc(x.replace(/^./, function (y) { return y.toUpperCase(); })) + "</span></div>"; }).join("") + "</div>"; }
  function op(body) { guarded(body, function () { opNow(body); }); }
  function opNow(body) { status("Saving…"); post("edit", body).then(function (r) {
    if (r[0] !== 200) { refuse(r[1].say || "nothing written."); return render(); }
    say(""); take(r[1], !!r[1].draft); render();
    status("Saved · " + paris(Date.now(), true)); }); }
  //: ONE VOCABULARY FOR A TIMEFRAME (UX review 2026-10-09), as the server words it
  var WN = {"1D": "Daily", "1W": "Weekly", "now": "Now"};
  //: a window's status for this version: on its units' closes, the A–B–C on 1h, 4h and Daily (timeframe mandate §6)
  function wst(x) { return S.v2 && x.v2 ? x.v2 : x.status; }
  var U = {"1h": "1H", "4h": "4H", "Daily": "Daily"}, UW = {"1h": "1h", "4h": "4h", "Daily": "1D"};
  var METRICS = {}; K.cat.families.forEach(function (f) { f.metrics.forEach(function (m) { METRICS[m.id] = [m, f.name]; }); });
  // the top bar: the states, never merged; activation is never here
  function top() {
    var d = S.doc, v = d.version, st = "";
    //: THE STATES BY THE NAME, never merged: draft · saved version · in service (Builder v2) — short pills
    if (S.draft) { st += '<span class="dir d-wait">Draft</span>'; }
    //: NO VERSION ON SCREEN (Vincent, 2026-10-09): each Save still freezes its rules underneath, for the plans' record
    //: A NEWER VERSION SAVED THAN THE ONE IN SERVICE (Vincent, 2026-10-12): « Not live », and Apply puts it in service
    //: « SAVED » ONCE (consolidated review of v15): the Save button says it; a pill only for « Not live »
    if (!S.draft && v && S.running && S.live) st += '<span class="dir d-wait">Not live</span>';
    //: ACTIVE / INACTIVE, the strategy's control (activation mandate §2.1): confirmed in a sheet, Builder only
    st += '<button class="actsw' + (S.running ? " on" : "") + '" id="bact" role="switch" aria-checked="' + !!S.running + '"><span class="sw" aria-hidden="true"></span>' +
      (S.running ? "Active" : "Inactive") + "</button>";
    //: SCAN NOW (Vincent, 2026-10-10): an active strategy judged on the last close, at once
    if (S.running && S.live && !S.archived) st += '<button class="bbtn pri" id="bapply">Apply</button>';
    if (S.running && S.scannable && !S.archived) st += '<button class="bbtn" id="bscan"' + (S.scanBusy ? " disabled" : "") + ">" + (S.scanBusy ? "Scanning…" : "Scan") + "</button>";
    if (S.archived) { st += '<span class="dir d-both">Archived</span>'; }
    //: OBSERVED (swing product mandate, lot 3): a state of its own, set and removed from the ⋯ menu
    if (S.observed) st = st.replace('<button class="actsw', '<span class="dir d-obs">Observed</span><button class="actsw');
    if (el("barchive")) { el("barchive").textContent = S.archived ? "Restore to the list" : "Archive"; }
    el("bobserve").textContent = S.observed ? "Stop observing" : "Observe";
    el("bobserve").hidden = !!S.running || !!S.archived;
    el("bstates").innerHTML = st;
    //: THE STRATEGY'S UNITS AT A GLANCE (Vincent, checkpoint A, 2026-10-17): the version or draft shown, never the
    //: chart's timeframe — « Daily · Entry at confirmation », « Setup Daily · Entry 1H »
    //: THE UNITS ARE SET WHERE THEY ARE READ (Vincent, 2026-10-27): the Timeframe heads Rules, the Entry's unit is in Entry
    el("bact").onclick = function () {
      var on = !!S.running, verb = on ? "deactivate" : "activate";
      //: OVER THE LIST (lot A) the page's name is hidden: the sheet names the strategy it acts on
      sheet((on ? "Deactivate" : "Activate") + (EMBED ? " · " + el("bname").textContent : ""), '<div class="bsum">' + el("bsummary").innerHTML + "</div>", [["Cancel", closeSheet], [on ? "Deactivate" : "Activate", function () {
        status(on ? "Deactivating…" : "Activating…");
        post(verb).then(function (r) {
          if (r[0] !== 200) return status((on ? "Not deactivated: " : "Not activated: ") + (r[1].say || "nothing written"), true);
          closeSheet(); take(r[1], !!r[1].draft); render(); status((on ? "Inactive · " : "Active · ") + paris(Date.now(), true)); }); }, true]]); };
    if (el("bscan")) el("bscan").onclick = scanNow;
    if (el("bapply")) el("bapply").onclick = function () {
      var row = function (k, d) { var c = compOfDoc(d); return '<div class="sb"><div class="sk">' + k + '</div><div class="sv">' +
        esc(c ? [modVal(c, "direction"), modVal(c, "stop"), modVal(c, "target")].join(" · ") : "No plan") + "</div></div>"; };
      sheet("Apply", '<div class="bsum">' + row("Live", S.live) + row("New", S.doc) + "</div>" + ((S.appliesConverts || []).length ? convertList(S.appliesConverts) : ""), [["Cancel", closeSheet], ["Apply", function () {
        status("Applying…");
        post("apply").then(function (r) {
          if (r[0] !== 200) return status("Not applied: " + (r[1].say || "nothing written"), true);
          closeSheet(); take(r[1], !!r[1].draft); render(); status("Active · " + paris(Date.now(), true)); }); }, true]]); };
    el("bname").textContent = S.name || d.name;
    //: RENAME (Vincent, 2026-10-10): the name opens its sheet; the id, its pages and its records stay
    el("bname").onclick = function () {
      sheet("Name", field("Name", '<input id="bnamein" maxlength="60" value="' + esc(S.name || d.name) + '">'), [["Cancel", closeSheet], ["Done", function () {
        post("rename", {name: el("bnamein").value}).then(function (r) {
          if (r[0] !== 200) return status("Not renamed: " + (r[1].say || "nothing written"), true);
          closeSheet(); take(r[1], !!r[1].draft); render(); }); }, true]]);
      setTimeout(function () { var i = el("bnamein"); if (i) { i.focus(); i.select(); } }, 0); };
    //: THE SUMMARY IN FOUR LINES (UX review 2026-10-09), the conditions folded — kept open once opened
    //: THE STRATEGY IN FOUR SHORT VALUES (the validated mockup): markets · conditions on · plan · size
    var u = d.selection.universe, on = d.selection.criteria.filter(function (c) { return c.enabled !== false; }).length, comp = compOf();
    //: THE PLAN'S SIDE AGAINST ITS CONDITIONS (Vincent, 2026-10-12): a contradiction is red, and Save refuses it
    var against = comp && d.selection.criteria.some(function (c) {
      var s = c.enabled !== false ? dirOf({id: c.element}, c) : "both"; return s !== "both" && s !== comp.direction; });
    var liveComp = S.running && S.live ? compOfDoc(S.live) : null;
    var sum = [["Markets", (u.allow && u.allow.length ? u.allow.length + " listed" : u.markets === "first" ? "Hyperliquid's own" : "All") + " · > $" + (Number(u.notional_24h_floor) / 1e6) + "M"],
               ["When", on + (on === 1 ? " condition" : " conditions")],
               ["Plan", comp ? [modVal(comp, "direction"), modVal(comp, "stop"), modVal(comp, "target")].join(" · ") : "No plan", true],
               ["Size", modVal(comp || {}, "size")]];
    el("bsummary").innerHTML = sum.map(function (r) {
      var v = esc(r[1]);
      if (r[2] && comp) {
        var side = esc(modVal(comp, "direction")), rest = esc(r[1].slice(modVal(comp, "direction").length));
        side = against ? '<span class="bad">' + side + "</span>" : side;
        v = "<span>" + (liveComp && liveComp.direction !== comp.direction ? "<s>" + esc(modVal(liveComp, "direction")) + "</s> → " : "") + side + rest + "</span>";
      }
      return '<div class="sb' + (r[2] && against ? " against" : "") + '"><div class="sk">' + r[0] + '</div><div class="sv">' + v + "</div></div>"; }).join("");
    el("bsave").disabled = !S.draft; el("bsave").textContent = S.draft ? "Save" : "Saved";
    el("bsave").className = "bbtn" + (S.draft ? " pri" : "");

   pin(); }
  function nav() {
    //: CONTEXT · SETUP · ENTRY · PLAN (Playbook v15): the anchors of one page; Observed, a view of its own
    //: THE CONFIRMATION, ITS OWN PART (Builder cadrage 42, § 1, maquette b1): « Entry » in a version before
    var secs = PARTS.map(function (p) { return p[0] === "entry" && contractForm() ? ["entry", "Confirmation"] : p; })
      .concat(S.observed ? [["observed", "Observed"]] : []);
    if (!S.observed && S.section === "observed") S.section = "rules";
    var cur = S.section === "observed" ? "observed" : (S.part || "context");
    var html = secs.map(function (s) { return '<button data-sec="' + s[0] + '" aria-current="' + (cur === s[0]) + '">' + s[1] + "</button>"; }).join("");
    el("brail").innerHTML = html; el("btabs").innerHTML = html;
    Array.prototype.forEach.call(document.querySelectorAll("[data-sec]"), function (b) { b.onclick = function () {
      var k = b.dataset.sec;
      if (k === "observed") { S.section = "observed"; return render(); }
      var back = S.section === "observed"; S.section = "rules"; S.part = k;
      if (back) render(); else nav();
      var t = el("rsec-" + k); if (t) t.scrollIntoView({block: "start", behavior: back ? "auto" : "smooth"}); }; });
    el("s-rules").hidden = S.section === "observed"; el("s-observed").hidden = S.section !== "observed";
  }
  // ---- CRITERIA (Builder v4, the validated mockup): cards with a switch, + Add criterion, a sheet to set one ----------
  //: no sentence of explanation anywhere (Vincent, 2026-10-09): short labels, values, states
  function holds(id) { var out = []; S.builder.forEach(function (b, i) { if (b && b.element === id) out.push(i); }); return out; }
  function winOf(m, c) { return c.params[m.window_param]; }
  function shown(m, v) { return pct(m.unit) ? shift(String(v), 2) : String(v); }
  function stored(m, v) { var p = (window.oiPlain || String)(v.trim()); v = p === null ? v.trim() : p; return pct(m.unit) ? shift(v, -2) : v; }
  var SHORT = {between: "Between", above: "Above", below: "Below", at_most: "At most", at_least: "At least", closes_above: "Close above",
    closes_below: "Close below", outperforms: "Beats", underperforms: "Trails", confirmed: "Confirmed", rising: "Rising", falling: "Falling",
    bearish: "Bearish", bullish: "Bullish", fast_above: "Fast above slow", fast_below: "Fast below slow"};
  var OPT = {rsi: "RSI", cvd: "CVD", both: "Both", either: "Either"};
  var HIDDEN = {pivot: 1, bound: 1, cvd: 1};                                  // a technical setting, kept at its value, never shown
  function yearly(h) { var x = parseFloat(String(h).replace(",", ".")); return isNaN(x) ? "" : (Math.round(x * 8760 * 10) / 10) + "%/yr"; }
  function dirOf(m, c) {
    if (!m) return "both";
    if (m.id === "divergence") return c.comparison === "bearish" ? "short" : "long";
    //: a sweep reads one side (Vincent, 2026-10-12): swept above Short, swept below Long
    if (m.id === "level.condition") return c.comparison === "swept_above" ? "short" : c.comparison === "swept_below" ? "long" : "both";
    if (m.id === "m.structure_abc" || m.id === "m.breakout_high") return "long";
    if (m.id === "m.breakdown_low" || m.id === "m.structure_abc_short") return "short";
    return "both"; }
  function dirTag(d) { return '<span class="dir ' + (d === "long" ? "d-long" : d === "short" ? "d-short" : "d-both") + '">' +
    (d === "both" ? "Long · Short" : d === "long" ? "Long" : "Short") + "</span>"; }
  function cardVal(m, c, w) {
    if (m && m.id === "divergence") return SHORT[c.comparison] + " · " + (OPT[c.params.indicator] || c.params.indicator) + " · " + (WN[c.params.timeframe] || c.params.timeframe);
    var v = w[1] + " · " + w[2];
    if (m && m.id === "m.structure_abc_short") v = "4H · " + w[2];
    if (m && m.id === "m.funding" && c.values.length) v = w[2].replace(/ \(.*\)$/, "") + " · " + yearly(shift(c.values[0], 2)) + " · " + (WN[winOf(m, c)] || winOf(m, c));
    return v; }
  function invWords(comp) {
    var g = comp.configuration, long_ = comp.direction === "long", u = U[g.timeframe];
    var own = u + " close " + (long_ ? "under " : "above ") + (g.kind === "structure" ? (long_ ? "C" : "C′") : "the signal candle");
    //: IN THE CONTRACT'S FORM (Builder cadrage 42, § 7): the definition's invalidation a choice, none by default
    var out = comp.ends === "contract" ? [] : [own];
    (g.invalidation || []).forEach(function (x) {
      if (x.of === "definition") return out.push(own);
      out.push(u + " close " + x.close + " " + (x.of === "b" ? (long_ ? "B" : "B′") : x.of === "ema" ? "EMA " + x.n : x.period + " " + (K.names[x.level] || x.level))); });
    return out; }
  function span(n, tf) { var h = Number(n) * {"1h": 1, "4h": 4, "Daily": 24}[tf]; return h % 24 === 0 ? (h / 24) + (h === 24 ? " day" : " days") : h + " h"; }
  function waitWords(comp) { var g = comp.configuration;
    return "wait up to " + comp.entry.wait + " " + U[g.timeframe] + " candles · " + span(comp.entry.wait, g.timeframe); }

  // ---- RULES (Vincent, 2026-10-27; the Playbook mock-ups v11 and their independent review): one page in the order of
  //: the decision — the Timeframe, the Setup and what cancels it, the Entry, Context, Abstains when. A criterion's role
  //: is its section and its colour, never a tag; a key level is a criterion like the others
  var ROLE_C = {setup: "#58A6FF", entry: "#A78BFA", context: "#2DD4BF", abstain: "#FB923C"};
  var ROLE_T = {setup: "Setup", entry: "Entry", context: "Context", abstain: "Abstains when"};
  //: the engine's events (`roles.ELEMENTS`) for a version written before the roles
  var EVENTS = {"daily.close_above_20d_high": 1, "daily.body": 1, "daily.upper_wick": 1, "4h.structure_abc": 1, divergence: 1};
  //: THE ENTRY CANDLE (Vincent, 2026-10-27: « une fausse cassure se gère mieux au niveau de l'entry »): a candle's shape,
  //: entered at Confirm, reads the setup's own candle — shown in Entry, judged exactly as before
  var CANDLE = {"m.body": 1, "m.upper_wick": 1, "daily.body": 1, "daily.upper_wick": 1};
  var STEP = {"1h": 1, "4h": 4, "Daily": 24};
  function isEvent(c) {
    if (c.element === "level.condition") return /^(crossed|swept)_/.test(c.comparison);
    var m = METRICS[c.element]; return m ? !!m[0].event : !!EVENTS[c.element]; }
  function cf_step(tf) { return {"1h": 1, "4h": 4, "Daily": 24}[tf]; }
  function contractForm() { var comp = compOf(); return !!(comp && comp.ends === "contract"); }
  function sectionOf(c) {
    if (c.role === "setup" || c.role === "trigger") return "setup";
    if (c.role === "entry" || c.role === "context" || c.role === "abstain") return c.role;
    return isEvent(c) ? "setup" : "context"; }
  //: the configuration and the entry as the version reads them: its own, or the compatibility reader's for one before
  function confOf() { var comp = compOf(); return comp && comp.configuration ? comp.configuration : S.conf ? S.conf.configuration : null; }
  function entryOf() { var comp = compOf(); return comp && comp.configuration ? comp.entry : S.conf ? S.conf.entry : null; }
  function candleIdx() {
    var e = entryOf(), out = []; if (e && e.kind === "trigger") return out;
    S.doc.selection.criteria.forEach(function (c, i) { if (CANDLE[c.element] && sectionOf(c) === "setup") out.push(i); });
    return out; }
  function validityWords(v, tf) { return v.kind === "hours" ? v.hours + " h" : v.n + " " + U[tf] + (String(v.n) === "1" ? " candle" : " candles"); }
  function derivedWords(g, long_) { return U[g.timeframe] + " close " + (long_ ? "under " : "above ") + (g.kind === "structure" ? (long_ ? "C" : "C′") : "the signal candle"); }
  function rrow(key, k, v, sub, tag) {
    return '<button class="prow" data-rr="' + key + '"><span class="pk">' + esc(k) + '</span><span class="pv">' + esc(v) + (sub ? "<small>" + esc(sub) + "</small>" : "") +
      "</span>" + (tag || "") + '<span class="chev">›</span></button>'; }
  function ruleCard(i, sec) {
    var c = S.doc.selection.criteria[i], w = S.words.criteria[i], b = S.builder[i], on = c.enabled !== false, lvl = c.element === "level.condition", name, val, tags = "";
    if (lvl && b) { var sc = SW[b.comparison] ? sweepCard(b) : null;
      //: A CONFIRMATION'S LEVEL NAMED AS ITS LEVEL ROW NAMES IT (« B », « Swing high », « Key level »), never by a period
      //: it has not (lot B11 made it a card: « undefined · undefined »)
      name = sc ? sc[0] : levelName(i, !compOf() || compOf().direction !== "short");
      val = sc ? sc[1] : w[1] + " · " + w[2];
      //: A SWEEP IN THE SETUP (Playbook v15): its card says the movement, the Level row the level it relates to
      if (sc && sec === "setup") { name = b.comparison === "swept_above" ? "Swept above, closed back under" : "Swept below, closed back above";
        val = "valid " + (b.params.life || K.cat.levels.life) + " candles · " + ((b.params.again || "yes") === "yes" ? "fires again" : "fires once"); } }
    else {
      var m = b && METRICS[b.element] ? METRICS[b.element][0] : null, win = m ? m.windows.filter(function (x) { return x.window === winOf(m, b); })[0] : null;
      name = S.v2 && sec === "setup" ? ruleWords(c, i) : w[0];
      val = sec === "setup" ? w[2] : S.abstains[i] ? w[1] + " · " + S.abstains[i] : m ? cardVal(m, b, w) : w[1] + " · " + w[2];
      if (win && wst(win) !== "computed") tags += ' <span class="dir d-wait">Not computed</span>';
      if (!m) tags += ' <span class="dir d-both">Kept</span>'; }
    //: A CONFIRMATION RULE'S UNIT AS THE PAGE WRITES IT (« 1H »), never the criterion's own « 1h »
    if (sec === "entry") val = val.replace(/^(1h|4h)(?= ·)/, function (u) { return U[u]; });
    return '<div class="kcard r-' + sec + (on ? "" : " off") + '" data-' + (lvl ? "li" : "ci") + '="' + i + '" role="button" tabindex="0"><div class="kmid"><div class="knm">' +
      esc(name) + tags + '</div><div class="kval">' + esc(val) + '</div></div><span class="kstate ' + (on ? "on" : "off") + '">' + (on ? "On" : "Paused") +
      '</span><button class="sw" role="switch" aria-checked="' + on + '" aria-label="' + esc(name) + '" data-sw="' + i + '"></button></div>'; }
  //: INVALIDATED IF (review of v10, objections 1 and 2): what cancels the setup before the entry, in one place — its price,
  //: « None » for a version that has none (an old version reads WITHOUT invalidation), an invalidation the upgrade adds said
  //: « Added », never silently; each delay with its origin
  function invRows() {
    var comp = compOf(), g = confOf(), e = entryOf(); if (!comp || !g || !e) return "";
    var long_ = comp.direction === "long", inv = !!(S.conf && S.conf.invalidates), v = comp.validity, tfE = e.kind === "trigger" ? e.timeframe : g.timeframe;
    var price = !inv ? "None" : comp.configuration ? invWords(comp).join(" · ") : derivedWords(g, long_);
    var added = inv && S.draft && S.baseDoc && S.baseDoc.clock !== "unit-closes" ? '<span class="dir d-wait">Added</span>' : "";
    var h = rrow("cfg", "Price", price, "", added);
    //: NO WAIT, NO VALIDITY IN THE CONTRACT'S FORM (§ 2, § 3): its events end it — no row counts candles
    if (comp.ends === "contract") return '<div class="rsub">Invalidated if</div><div class="kcardlist rrows r-setup" id="binv">' + h + "</div>";
    if (e.kind === "trigger") h += rrow("ent-conf", "Trigger", "Within " + e.wait + " " + U[g.timeframe] + " candles", "from the setup close");
    else if (v) h += rrow("validity", "Confirm", "Within " + validityWords(v, tfE), "from the setup close");
    if (e.order && v) h += rrow("ent-order", "Order", "Rests " + validityWords(v, tfE), (e.kind === "trigger" ? "from its placing" : "from Confirm") + " · unfilled part then cancelled");
    return '<div class="rsub">Invalidated if</div><div class="kcardlist rrows r-setup" id="binv">' + h + "</div>"; }
  //: ENTRY (review of v10, objection 1): « At Confirm » — the order leaves or is placed at Confirm — or « After a trigger »;
  //: the Order row says when it leaves
  function entryBlock() {
    var comp = compOf(), g = confOf(), e = entryOf(); if (!comp || !g || !e) return "";
    var long_ = comp.direction === "long", trig = e.kind === "trigger", h = "";
    var seg = '<div class="seg rseg" role="group">' + [["confirmation", "At Confirm"], ["trigger", "After a trigger"]].map(function (o) {
      return '<button type="button" data-ek="' + o[0] + '" aria-pressed="' + ((o[0] === "trigger") === trig) + '">' + o[1] + "</button>"; }).join("") + "</div>";
    //: THE CONFIRMATION IN ONE LINE (Playbook v15): its unit and its rule; a level's close said « the level », named once
    if (trig) { var li = levelIdx(), onLevel = li >= 0 && S.doc.selection.criteria[li].role === "entry";
      h += rrow("ent-conf", "Confirmation", onLevel ? U[e.timeframe] + " close " + (long_ ? "above" : "below") + " the level" : U[e.timeframe] + " · " + triggerWords(comp)); }
    candleIdx().forEach(function (i) { var w = S.words.criteria[i];
      h += '<button class="prow" data-rc="' + i + '"><span class="pk">Candle</span><span class="pv">' + esc(w[0] + " · " + w[2]) + "<small>" +
        esc("the " + U[g.timeframe] + " setup candle") + '</small></span><span class="chev">›</span></button>'; });
    h += e.order ? rrow("ent-order", "Order", "Limit " + priceWords(e.order, long_), trig ? "placed at the trigger close" : "placed at Confirm")
      : rrow("ent-order", "Order", "At once · max " + pctOf(e.max_over || "0.01") + "% " + (long_ ? "above" : "below") + " the close");
    return seg + '<div class="kcardlist rrows r-entry" id="bentry">' + h + "</div>"; }
  //: THE PAGE IN THE TRADER'S REASONING (Playbook v15, Vincent 2026-10-27; SMB Capital's framework as reference, our
  //: words kept): Context → Setup (the movement and the level it relates to) → Entry (the confirmation, then the
  //: order) → Plan (what ends it before the entry, the exits, the risk) — ONE page; the rail and the tabs are its anchors
  ROLE_C.plan = "#ECEDEF"; ROLE_T.plan = "Plan"; ROLE_T.abstain = "Never when";
  var PARTS = [["context", "Context"], ["setup", "Setup"], ["entry", "Entry"], ["plan", "Plan"]];
  //: THE LEVEL THE ENTRY REFERS TO: the entry's own level criterion, else the setup's swept or crossed level
  function levelIdx() {
    var crit = S.doc.selection.criteria, i;
    //: IN THE CONTRACT'S FORM a Confirmation's level is one of its cards: the Setup's Level row, the Setup's alone
    if (!contractForm()) for (i = 0; i < crit.length; i++) if (crit[i].role === "entry" && crit[i].element === "level.condition" && crit[i].enabled !== false) return i;
    for (i = 0; i < crit.length; i++) if (crit[i].element === "level.condition" && crit[i].enabled !== false && sectionOf(crit[i]) === "setup") return i;
    return -1; }
  function levelName(i, long_) {
    var b = S.builder[i] || S.doc.selection.criteria[i], p = b.params || {};
    if (p.kind === "key") return "Key level";
    if (p.kind === "pivot") return "Swing " + (p.side || (long_ ? "high" : "low"));
    if (p.kind === "b") return long_ ? "B" : "B′";
    return (p.period || "") + " · " + (K.names[p.level] || p.level || ""); }
  function levelSub(i) {
    var c = S.doc.selection.criteria[i], b = S.builder[i] || c, p = b.params || {};
    if (p.kind === "key") return "Just crossed, else nearest ahead";
    if (SW[c.comparison] && b && (b.params || {}).kind === "pivot") return "Pivot confirmed by " + b.params.strength;
    return ""; }
  //: THE MOVEMENT A SETUP DRAWS: an A–B–C pullback, a breakout, a sweep of a level, or a signal candle
  function movement() {
    var crit = S.doc.selection.criteria.filter(function (c) { return c.enabled !== false && sectionOf(c) === "setup"; });
    var has = function (f) { return crit.some(f); };
    if (has(function (c) { return /structure_abc/.test(c.element); })) return "pullback";
    if (has(function (c) { return c.element === "level.condition" && SW[c.comparison]; })) return "sweep";
    if (has(function (c) { return /breakout_high|breakdown_low|close_above_20d_high/.test(c.element); })) return "breakout";
    return "signal"; }
  // ---- THE SCHEMATIC (Playbook v15 reviews): the past movement muted, as context; ONE deciding close — the trigger's,
  // ---- or Confirm's —; a limit drawn as an order resting from that close at its price; the fill a hypothetical return to
  // ---- it, ending at the entry; « At once », the entry at the close. Stop and Target secondary, at their real
  // ---- proportions (a Target in R is R times the entry–stop distance); the lines' names in a gutter; never a chart
  function schematic() {
    var comp = compOf(), e = entryOf(); if (!comp || !e) return "";
    var long_ = comp.direction !== "short", trig = e.kind === "trigger", mv = movement(), o = e.order || null;
    var tgt = comp.target || {}, R = tgt.kind === "r_multiple" ? Math.min(Math.max(parseFloat(tgt.r) || 2, 0.5), 4) : 2;
    var li = levelIdx(), lvlName = li >= 0 ? levelName(li, long_) : null, P = long_ ? "" : "′";
    //: THE GEOMETRY IN PRICE UNITS, A LONG'S (a short is its mirror): the movement, the Confirm candle
    //: [x, open, close, high, low], the stop under what its rule names
    var path, marks = [], level = null, cand, stop, CX = 470, cx = 290;
    if (mv === "pullback") {
      path = [[40, 1], [170, 10], [290, 6], [370, 7.4]]; marks = [["B", 170, 10, 1], ["C", 290, 6, -1]]; stop = 5.6;
      cand = o && o.price === "at_b" && !trig ? [CX, 9.4, 10.9, 11.1, 9.2] : [CX, 7.6, 8.8, 9.1, 7.4];
      if (o && o.price === "at_b" && !trig) level = 10;
    } else if (mv === "breakout") {
      level = 6; path = [[40, 2], [110, 5.6], [170, 4.2], [235, 5.8], [300, 4.4], [360, 5.6], [400, 5.2]];
      cand = [CX, 5.5, 7.4, 7.6, 5.3]; stop = 3.9;
    } else if (mv === "sweep") {
      level = 5; path = [[40, 11.5], [160, 5], [270, 8.6], [400, 6.6]];
      cand = [CX, 6.4, 6.9, 7.2, 4.1]; stop = 3.8;
    } else {
      path = [[40, 2], [190, 3.6], [330, 5.2], [400, 5.5]]; cand = [CX, 5.6, 8.0, 8.2, 5.4]; stop = 5.1;
    }
    //: AFTER A TRIGGER, ITS CLOSE IS THE ONE DRAWN: the movement and Confirm's close become the approach to it
    var dc = cand;
    if (trig) { var q = cand[2]; level = mv === "pullback" ? 10.6 : level != null ? Math.max(level, q + 0.8) : q + 0.8;
      path = path.map(function (p) { return [p[0] * 0.8, p[1]]; }).concat([[350, q], [CX - 50, q + 0.4 * (level - q)]]);
      marks = marks.map(function (m) { return [m[0], m[1] * 0.8, m[2], m[3]]; }); cx = 290 * 0.8;
      dc = [CX, level - 0.3, level + 1.6, level + 1.8, level - 0.4]; }
    var closeP = dc[2], words, op = null;
    //: THE ORDER: at once (none — the entry is the close), or a limit at its rule's price — on the level, at B, N % under
    if (!o) words = "At once";
    else if (o.price === "breakout_level" && trig) { op = level; words = "Limit on the level"; }
    else if (o.price === "at_b") { op = level != null ? level : 10; words = "Limit at B" + P; }
    else { op = closeP - (closeP - stop) * 0.3; words = "Limit " + pctOf(o.pct || "0.01") + "% " + (long_ ? "under" : "above") + " the close"; }
    var FX = CX + 190, entry = op == null ? [CX + 20, closeP] : [FX, op];
    var ep = entry[1], tp = ep + R * Math.max(ep - stop, 0.6);
    //: THE FILL, HYPOTHETICAL: from the close, a little further, then back to the order — never a gain drawn
    var fill = op == null ? null : [[CX + 10, closeP], [CX + 55, closeP + 0.35 * (closeP - op)], [FX, op]];
    var all = path.map(function (p) { return p[1]; }).concat([stop, tp, dc[3], dc[4], ep]);
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all);
    var stopW = modVal(comp, "stop"), tgtW = tgt.kind === "r_multiple" ? tgt.r + " R" : (modVal(comp, "target") || "");
    var lvlW = lvlName || (mv === "breakout" ? (long_ ? "Range high" : "Range low") : mv === "pullback" ? "B" + P : "Level");
    var closeW = trig ? U[e.timeframe] + " close " + (long_ ? "above" : "below") : "Confirm";
    function draw(mobile) {
      //: 3 : 1 on a desktop, 3 : 2 on a phone; the drawing left, the lines' names in the gutter right
      var W = mobile ? 360 : 1000, H = mobile ? 250 : 330, top = mobile ? 24 : 28, bot = H - (mobile ? 22 : 26);
      var gut = mobile ? 216 : 760, sz = mobile ? 13 : 15, sx = mobile ? 0.3 : 1;
      var Y = function (v) { var u = (v - lo) / (hi - lo || 1); return Math.round(long_ ? bot - u * (bot - top) : top + u * (bot - top)); };
      var X = function (x) { return Math.round(x * sx) + (mobile ? 6 : 0); };
      function txt(x, y, s, col, a, w, cls) { return '<text' + (cls ? ' class="' + cls + '"' : "") + ' x="' + x + '" y="' + y + '" fill="' + col + '" font-size="' + sz +
        '" font-weight="' + (w || 500) + '" text-anchor="' + (a || "start") + '">' + esc(s) + "</text>"; }
      function line(cls, x1, y1, x2, y2, col, dash, w, op_) { return '<line class="' + cls + '" x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 +
        '" stroke="' + col + '" stroke-width="' + (w || 1.5) + '"' + (dash ? ' stroke-dasharray="' + dash + '"' : "") + (op_ ? ' stroke-opacity="' + op_ + '"' : "") + "/>"; }
      function poly(cls, pts, col, w, dash, op_) { return '<polyline class="' + cls + '" points="' + pts.map(function (p) { return X(p[0]) + "," + Y(p[1]); }).join(" ") +
        '" fill="none" stroke="' + col + '" stroke-width="' + w + '" stroke-linejoin="round" stroke-linecap="round"' + (dash ? ' stroke-dasharray="' + dash + '"' : "") +
        (op_ ? ' stroke-opacity="' + op_ + '"' : "") + "/>"; }
      //: THE GUTTER: each line's name (and its rule, on a second line when it is long), never on the path; names pushed
      //: apart when two lines are close
      var CH = mobile ? 6.8 : 8.2, room = Math.floor((W - gut - 14) / CH);
      //: two balanced lines when the words do not fit one — « under the » / « signal candle », never a word alone
      function wrap(s) { if (s.length <= room) return [s];
        var w = s.split(" "), best = null;
        for (var k = 1; k < w.length; k++) { var l = w.slice(0, k).join(" "), r = w.slice(k).join(" "), m = Math.max(l.length, r.length);
          if (!best || m < best[0]) best = [m, l, r]; }
        return best ? [best[1], best[2]] : [s]; }
      var labs = [];
      function gutter(y, name, wds, col, w) { var one = wds ? name + " · " + wds : name;
        labs.push({y: y, col: col, w: w, one: !wds, lines: one.length <= room ? [one] : wds ? [name].concat(wrap(wds)) : wrap(name)}); }
      var b = "";
      //: SECONDARY: the level, the stop and the Target — thin, muted, named in the gutter
      if (level != null) { var ly = Y(level), at = mv === "pullback" ? (trig ? 300 : 170) : (path[1] || path[0])[0];
        b += line("sch-level", X(at), ly, gut, ly, "#58A6FF", "2 4", 1.2); gutter(ly, lvlW, "", "#58A6FF"); }
      var sy = Y(stop), ty = Y(tp);
      b += line("sch-stop", X(mv === "pullback" ? cx : CX), sy, gut, sy, "#F0616D", "6 5", 1, 0.7) +
        line("sch-target", X(CX), ty, gut, ty, "#3DD68C", "6 5", 1, 0.7);
      gutter(sy, "Stop", stopW.charAt(0).toLowerCase() + stopW.slice(1), "#E8909C", 400);
      gutter(ty, "Target", tgtW, "#7FD9A0", 400);
      //: THE PAST, MUTED: context, not the subject
      b += poly("sch-path", path.concat([[CX - 12, dc[1]]]), "#6E6E74", 1.6);
      marks.forEach(function (m) { var my = Y(m[2]), up = (m[3] > 0) === long_; b += txt(X(m[1]), up ? my - 10 : my + 20, m[0] + P, "#8A8A86", "middle", 400); });
      //: THE DECIDING CLOSE, the one candle drawn, named
      var x = X(CX), w = mobile ? 10 : 16, a = Y(dc[1]), c = Y(dc[2]), col = long_ ? "#3DD68C" : "#F0616D";
      b += '<g class="sch-close">' + line("", x, Y(dc[3]), x, Y(dc[4]), col, "", 2) + '<rect x="' + (x - w / 2) + '" y="' + Math.min(a, c) + '" width="' + w +
        '" height="' + Math.max(Math.abs(a - c), 3) + '" fill="' + col + '" rx="2"/></g>';
      b += txt(x, long_ ? Y(dc[3]) - 10 : Y(dc[3]) + 20, closeW, "#ECEDEF", "middle");
      var ex = X(entry[0]), ey = Y(entry[1]);
      if (op != null) {
        //: THE ORDER, PLACED AT THE CLOSE: a solid bar at its price from the close on, opened by a bracket — never a dotted line
        var oy = Y(op), ox = X(CX + 12);
        b += '<g class="sch-order">' + line("", ox, oy, gut, oy, "#A78BFA", "", 3) + line("", ox, oy - 7, ox, oy + 7, "#A78BFA", "", 3) + "</g>";
        gutter(oy, words, "", "#A78BFA");
        //: THE FILL, IF IT COMES: a dashed, lighter return to the order, the entry where it meets it
        b += poly("sch-fill", fill, "#A78BFA", 2, "4 4", 0.75);
        b += '<circle class="sch-entry" cx="' + ex + '" cy="' + ey + '" r="' + (mobile ? 5 : 6) + '" fill="#A78BFA" stroke="#0B0C0E" stroke-width="2"/>';
        //: « Entry » under the order, on the side the fill does not come from; on a phone left of the marker, clear of the gutter
        b += txt(mobile ? ex + 4 : ex, ey + (long_ ? sz + 10 : -12), "Entry", "#A78BFA", mobile ? "end" : "middle");
      } else {
        b += '<circle class="sch-entry" cx="' + ex + '" cy="' + ey + '" r="' + (mobile ? 5 : 6) + '" fill="#A78BFA" stroke="#0B0C0E" stroke-width="2"/>';
        b += txt(ex + (mobile ? 9 : 12), ey + 5, words, "#A78BFA", "start");
      }
      labs.sort(function (p, q_) { return p.y - q_.y; });
      var gap = sz + 3, last = -1e9;
      labs.forEach(function (l) { var h = l.lines.length * gap, y0 = Math.max(Math.round(l.y - h / 2 + sz / 2 + 1), last + gap, sz + 2);
        last = y0 + h - gap;
        l.lines.forEach(function (s, k) { b += txt(gut + 10, y0 + k * gap, s, l.col, "start", l.w || (k && !l.one ? 400 : 500)); }); });
      return '<svg class="' + (mobile ? "sch-m" : "sch-d") + '" viewBox="0 0 ' + W + " " + H + '" width="100%" role="img" aria-label="' +
        esc([lvlName || "", closeW, words, "stop", "Target"].filter(Boolean).join(", ")) + '">' + b + "</svg>"; }
    return '<div class="bschema" id="bschema">' + draw(false) + draw(true) + "</div>"; }
  function dirSeg(comp) {
    return '<div class="rtf"><span class="rk">Direction</span><div class="seg rseg" role="group" id="bdirseg">' + [["long", "Long"], ["short", "Short"]].map(function (o) {
      return '<button type="button" data-rdir="' + o[0] + '" aria-pressed="' + (comp ? comp.direction === o[0] : o[0] === "long") + '">' + o[1] + "</button>"; }).join("") + "</div></div>"; }
  function setDirection(d) {
    var comp = compOf(); if (!comp || comp.direction === d) return;
    if (d === "short" && comp.entry.kind === "structure" && !holds("m.structure_abc_short").length) return refuse("Structure A-B-C: Long only");
    if (S.doc.result.kind !== "plan:composed") return confirmOp({op: "result", kind: "plan:composed", composition: Object.assign(JSON.parse(JSON.stringify(comp)), {direction: d})});
    confirmOp({op: "compose", modules: {direction: d}}); }
  function rules() {
    var g = confOf(), comp = compOf(), e = entryOf(), groups = {setup: [], entry: [], context: [], abstain: []}, cand = candleIdx(), li = levelIdx(), h = "";
    S.doc.selection.criteria.forEach(function (c, i) { if (cand.indexOf(i) < 0 && !(i === li && c.role === "entry")) groups[sectionOf(c)].push(i); });
    function head(sec, n, unit, add, id) {
      return '<div class="rsech"><h3><i style="background:' + ROLE_C[sec] + '"></i>' + ROLE_T[sec] + (n == null ? "" : ' <span class="rn">' + n + "</span>") + "</h3>" +
        (unit ? '<span class="ru">' + esc(unit) + "</span>" : "") + (add ? '<button class="radd" id="badd-' + (id || sec) + '" style="color:' + ROLE_C[sec] +
        ";border-color:" + ROLE_C[sec] + '66">+ Add</button>' : "") + "</div>"; }
    function sub(t, add) { return '<div class="rsub rsubh"><span>' + esc(t) + "</span>" + (add ? '<button class="radd rsmall" id="badd-' + add + '" style="color:' + ROLE_C[add] +
      ";border-color:" + ROLE_C[add] + '66">+ Add</button>' : "") + "</div>"; }
    function cards(sec) { return groups[sec].map(function (i) { return ruleCard(i, sec); }).join(""); }
    el("bschemawrap").innerHTML = schematic();
    h += dirSeg(comp);
    //: 1 · CONTEXT: the markets, what must be true, when never
    h += '<div class="rsec" data-rsec="context" id="rsec-context">' + head("context", groups.context.length + groups.abstain.length, "", true) +
      '<div id="buni"></div>' + sub("Must be true") + cards("context") + sub("Never when", "abstain") + cards("abstain") + "</div>";
    //: 2 · SETUP: its unit, the movement, the level
    h += '<div class="rsec" data-rsec="setup" id="rsec-setup">' + head("setup", null, "", true);
    if (g) h += '<div class="rtf"><span class="rk">Timeframe</span><div class="seg rseg" role="group" id="btfseg">' + ["1h", "4h", "Daily"].map(function (x) {
      return '<button type="button" data-rtf="' + x + '" aria-pressed="' + (g.timeframe === x) + '">' + U[x] + "</button>"; }).join("") + "</div></div>";
    var mvh = cards("setup"); if (mvh) h += sub("Movement") + mvh;
    if (li >= 0) h += '<div class="kcardlist rrows r-setup" id="blevel"><button class="prow" data-rl="' + li + '"><span class="pk">Level</span><span class="pv">' +
      esc(levelName(li, !comp || comp.direction !== "short")) + (levelSub(li) ? "<small>" + esc(levelSub(li)) + "</small>" : "") + '</span><span class="chev">›</span></button></div>';
    h += "</div>";
    //: 3 · CONFIRMATION (Builder cadrage 42, § 1; maquette b1): optional — its unit, its rules (all true at one close),
    //: each a card with its switch; + Add another. The order is chosen at the trade
    if (contractForm() && g && e) {
      ROLE_T.entry = "Confirmation";
      var tfs = ["1h", "4h", "Daily"].filter(function (x) { return cf_step(x) <= cf_step(g.timeframe); });
      var ctf = e.kind === "trigger" ? e.timeframe : (S.ctf && tfs.indexOf(S.ctf) >= 0 ? S.ctf : tfs[0]);
      h += '<div class="rsec" data-rsec="entry" id="rsec-entry">' + head("entry", null, "", true) +
        '<div class="rtf"><span class="rk">Timeframe</span><div class="seg rseg" role="group" id="bctfseg">' + tfs.map(function (x) {
          return '<button type="button" data-rctf="' + x + '" aria-pressed="' + (ctf === x) + '">' + U[x] + "</button>"; }).join("") + "</div></div>";
      var ec = S.doc.selection.criteria.map(function (c, i) { return c.role === "entry" ? ruleCard(i, "entry") : ""; }).join("");
      h += ec ? '<div class="kcardlist">' + ec + "</div>" : "";
      if (e.order) h += '<div class="kcardlist rrows r-entry" id="bentry">' + rrow("ent-order", "Order", "Limit " + priceWords(e.order, comp.direction === "long"), "placed at Confirm") + "</div>";
      h += "</div>";
    } else {
      ROLE_T.entry = "Entry";
      var eb = entryBlock(); if (eb) h += '<div class="rsec" data-rsec="entry" id="rsec-entry">' + head("entry", null, "", false) + eb + "</div>";
    }
    //: 4 · PLAN: what ends it before the entry, then the exits and the risk
    h += '<div class="rsec" data-rsec="plan" id="rsec-plan">' + head("plan", null, "", false) + invRows();
    if (comp) h += '<div class="rsub">Exits and risk</div><div class="kcardlist rrows r-plan" id="bexits">' +
      [["stop", "Stop"], ["target", "Target"], ["after_fill", "Exit rule"]].map(function (r) { return '<button class="prow" data-rm="' + r[0] + '"><span class="pk">' + r[1] +
        '</span><span class="pv">' + esc(modVal(comp, r[0])) + '</span><span class="chev">›</span></button>'; }).join("") +
      '<button class="prow" id="brisktoggle"><span class="pk">Risk</span><span class="pv">' + esc(modVal(comp, "size")) + '</span><span class="chev">' + (S.riskOpen ? "⌄" : "›") + "</span></button></div>" +
      '<div id="brisk"' + (S.riskOpen ? "" : " hidden") + "></div>";
    else h += '<div class="kcardlist rrows r-plan"><div style="padding:14px"><button class="bbtn pri" id="bcompose2">Compose a plan</button></div></div><div id="brisk"></div>';
    //: THE PLAN ON ONE MARKET OF THE PREVIEW (Vincent, 2026-10-13, kept): its chart and its figures, its rows above
    h += '<div id="btrade"></div></div>';
    el("bcrit").innerHTML = h;
    wireRules(); }
  function wireRules() {
    var box = el("bcrit"), each = function (q, f) { Array.prototype.forEach.call(box.querySelectorAll(q), f); };
    each("[data-sw]", function (b) { b.onclick = function (ev) { ev.stopPropagation();
      op({op: "toggle", index: +b.dataset.sw, enabled: b.getAttribute("aria-checked") !== "true"}); }; });
    each(".kcard[data-ci]", function (r) { r.onclick = function () { editCriterion(+r.dataset.ci); };
      r.onkeydown = function (e) { if (e.key === "Enter") editCriterion(+r.dataset.ci); }; });
    each(".kcard[data-li]", function (r) { r.onclick = function () { editLevel(+r.dataset.li); }; });
    each("[data-rc]", function (r) { r.onclick = function () { editCriterion(+r.dataset.rc); }; });
    each("[data-rr]", function (r) { r.onclick = function () { var k = r.dataset.rr;
      if (k === "validity") return editModule("validity");
      asV2(k === "cfg" ? function () { editConfiguration("inv"); } : function () { editEntry(null, k === "ent-conf" ? "confirmation" : "order"); }); }; });
    each("[data-ek]", function (b) { b.onclick = function () { var want = b.dataset.ek;
      asV2(function () { editEntry(want, want === "trigger" ? "confirmation" : "order"); }); }; });
    each("[data-rtf]", function (b) { b.onclick = function () { if (b.getAttribute("aria-pressed") !== "true") askTimeframe(b.dataset.rtf); }; });
    ["setup", "context", "abstain"].forEach(function (s) { var b = el("badd-" + s); if (b) b.onclick = function () { addTo(s, ""); }; });
    if (el("badd-entry")) el("badd-entry").onclick = function () { editEntry("trigger", "confirmation", {add: true}); };
    each("[data-rctf]", function (b) { b.onclick = function () {
      if (b.getAttribute("aria-pressed") === "true") return;
      var ent = entryOf(); S.ctf = b.dataset.rctf;
      //: ITS RULES MOVED TO THE UNIT CHOSEN; none yet, the unit the next rule is added on
      if (ent && ent.kind === "trigger") return confirmOp({op: "enter", entry: {kind: "trigger", timeframe: S.ctf, max_over: ent.max_over}, criterion: null});
      render(); }; });
    each("[data-rl]", function (r) { r.onclick = function () { var i = +r.dataset.rl;
      if (S.doc.selection.criteria[i].role === "entry") asV2(function () { editEntry(null, "level"); }); else editLevel(i); }; });
    each("[data-rm]", function (r) { r.onclick = function () { editModule(r.dataset.rm); }; });
    each("[data-rdir]", function (b) { b.onclick = function () { if (b.getAttribute("aria-pressed") !== "true") setDirection(b.dataset.rdir); }; });
    if (el("brisktoggle")) el("brisktoggle").onclick = function () { S.riskOpen = !S.riskOpen; render(); };
    if (el("bcompose2")) el("bcompose2").onclick = function () { op(S.v2 ? {op: "result", kind: "plan:composed"} : {op: "result", kind: "plan:composed", composition: K.cat.composer.defaults}); };
  }
  //: A VERSION BEFORE THE TIMEFRAME MANDATE, ITS SETUP OR ENTRY OPENED: its draft upgraded first, as the editor does at any
  //: first edit (`configuration.upgrade`) — its configuration as it reads, no invalidation written
  function asV2(fn) {
    var comp = compOf(); if (S.v2 && comp && comp.configuration) return fn();
    if (!(S.conf && S.conf.configuration)) return;
    //: OPENING WRITES NOTHING (Playbook v15 review): the sheet reads the version in the new form; its Done converts it,
    //: the conversion's behaviour said first (`guarded`)
    S.virt = true; fn(); }
  //: THE TIMEFRAME, SAID BEFORE IT CHANGES (Vincent, 2026-10-27): what moves with it, old → new, from a dry run of the
  //: editor's own operation — then Change
  function askTimeframe(tf) {
    var g = confOf(), comp = compOf(), e = entryOf(); if (!g || !comp) return;
    var long_ = comp.direction === "long", from = U[g.timeframe], to = U[tf], was = function (a, b) { return "<s>" + esc(a) + "</s> → " + esc(b); };
    var conf = {kind: g.kind, timeframe: tf, invalidation: (comp.configuration && comp.configuration.invalidation) || []};
    post("edit", {op: "configure", configuration: conf, dry: true}).then(function (r) {
      if (r[0] !== 200) return refuse(r[1].say || "nothing written.");
      var rows = [["Timeframe", was(from, to)]];
      S.doc.selection.criteria.forEach(function (c, i) { if (sectionOf(c) === "setup" && c.enabled !== false) rows.push([S.words.criteria[i][0], was(from, to)]); });
      if (e && e.kind === "trigger" && STEP[e.timeframe] > STEP[tf]) rows.push(["Trigger", was(U[e.timeframe], to)]);
      var v = comp.validity;
      if (v && v.kind === "candles" && e && e.kind !== "trigger") rows.push(["Confirm", esc(v.n + " candles · ") + was(span(v.n, g.timeframe), span(v.n, tf))]);
      if (!(S.conf && S.conf.invalidates)) rows.push(["Price", was("None", derivedWords({kind: g.kind, timeframe: tf}, long_))]);
      //: A VERSION BEFORE CONVERTED BY THIS CHANGE: its behaviour's changes said here, once (the Price row says its invalidation)
      var said = (r[1].changed || []).concat((r[1].converts || []).filter(function (x) { return !/^invalidated by/.test(x) || (S.conf && S.conf.invalidates); }));
      said.forEach(function (x) { rows.push(["", esc(x.replace(/^./, function (y) { return y.toUpperCase(); }))]); });
      sheet("Timeframe · " + from + " → " + to, '<div class="kcardlist" id="btfchg">' + rows.map(function (x) {
        return '<div class="prow"><span class="pk">' + esc(x[0]) + '</span><span class="pv">' + x[1] + "</span></div>"; }).join("") + "</div>",
        [["Cancel", closeSheet], ["Change", function () { confirmNow({op: "configure", configuration: conf}, "Timeframe " + to); }, true]]); }); }
  //: + ADD IN ITS SECTION (Vincent, 2026-10-27): what fits it — an event in the Setup, on its unit; a condition in Context
  //: and Abstains when — by its type, Location · Mechanism · Shape · Behavior, each with what it is for, in one line, never
  //: a promise (independent review of v11)
  var TYPES = [["Location", ["level:swept", "level:crossed", "level:key", "m.breakout_high", "m.breakdown_low", "m.close_vs_ema"]],
               ["Mechanism", ["m.structure_abc", "m.structure_abc_short", "m.adx", "m.ema_vs_ema", "m.change"]],
               ["Shape", ["m.range_width"]],
               ["Behavior", ["m.body", "m.upper_wick", "m.volume", "m.volume_change", "m.spot_volume_change", "m.spot_cvd", "m.oi_change", "m.funding", "m.rsi", "m.relative_strength", "divergence"]]];
  var USE = {"level:swept": "A false break: price pierces a level and closes back", "level:crossed": "A level taken by a close",
    "level:key": "Where the price stands against a level", "m.breakout_high": "The price leaves its range by the top",
    "m.breakdown_low": "The price leaves its range by the bottom", "m.close_vs_ema": "Above or below the trend's average",
    "m.structure_abc": "Impulse, pullback, then the trend resumes", "m.structure_abc_short": "Impulse, pullback, then the trend resumes",
    "m.adx": "Is the market trending or ranging?", "m.ema_vs_ema": "The trend, read by two averages", "m.change": "How far the last impulse went",
    "m.range_width": "How tight the compression is before the break", "m.body": "A candle with a large body",
    "m.upper_wick": "The close sits at the top of the candle", "m.volume": "Traded over a window, in $", "m.volume_change": "Interest rising behind the move",
    "m.spot_volume_change": "Spot interest rising behind the move", "m.spot_cvd": "Spot buyers or sellers taking the offer",
    "m.oi_change": "New positions entering", "m.funding": "How crowded one side is", "m.rsi": "Buyers or sellers already exhausted",
    "m.relative_strength": "Stronger or weaker than BTC or ETH", divergence: "The move is losing strength"};
  var LVL = {"level:swept": "Swept", "level:crossed": "Crossed", "level:key": "Key level"};
  function addTo(sec, q) {
    var comp = compOf(), g = confOf(), dir = comp ? comp.direction : null, setup = sec === "setup", win = setup && g ? UW[g.timeframe] : null;
    //: A DIVERGENCE NAMES ITS TIMEFRAME « Daily », never « 1D » (Vincent, 2026-10-31): the Setup's unit in its own words
    var winOf = function (id) { var m = METRICS[id] && METRICS[id][0]; return win && m && m.window_param === "timeframe" ? g.timeframe : win; };
    var listed = {}; TYPES.forEach(function (t) { t[1].forEach(function (x) { listed[x] = 1; }); });
    var extra = Object.keys(METRICS).filter(function (id) { return !listed[id]; });
    function fits(id) {
      if (LVL[id]) return setup ? id !== "level:key" : sec === "context" && id === "level:key";
      var m = METRICS[id] && METRICS[id][0]; if (!m || !!m.event !== setup) return false;
      if (win && !m.windows.some(function (w) { return w.window === winOf(id) && USABLE[wst(w)]; })) return false;
      //: an abstention is above, below, at most or at least a value (`editor._as_stored`)
      return sec !== "abstain" || m.comparisons.some(function (x) { return FLIP[x[0]]; }); }
    var groups = TYPES.map(function (t) { return [t[0], t[1].concat(t[0] === "Behavior" ? extra : []).filter(fits)]; }).filter(function (t) { return t[1].length; });
    var body = '<input class="search" id="bq" placeholder="Search" aria-label="Search criteria" value="' + esc(q || "") + '">' + groups.map(function (t) {
      return '<div class="grp">' + t[0] + "</div>" + t[1].map(function (id) {
        var name = LVL[id] || METRICS[id][0].label;
        return '<button class="pick" data-add="' + id + '" data-name="' + esc((name + " " + t[0] + " " + (USE[id] || "") + " " + (METRICS[id] ? METRICS[id][0].search || "" : "")).toLowerCase()) +
          '"><span class="kmid"><span class="knm">' + esc(name) + '</span><small class="kuse">' + esc(USE[id] || "") + "</small></span>" +
          //: ONE SIDE ONLY, SAID (Vincent, 2026-10-12): a short's structure is added before the plan turns short
          (METRICS[id] && dirOf(METRICS[id][0], METRICS[id][0].defaults) !== "both" ? dirTag(dirOf(METRICS[id][0], METRICS[id][0].defaults)) : "") +
          '<span class="chev">›</span></button>'; }).join(""); }).join("");
    if (!setup) body += '<div class="grp">Not available</div>' + K.cat.unavailable.map(function (u) {
      var pending = u.windows.some(function (x) { return x.status === "signal"; });
      return '<button class="pick na" disabled data-name="' + esc(u.name.toLowerCase()) + '"><span class="knm">' + esc(u.name) + '</span><span class="dir ' +
        (pending ? "d-wait" : "d-both") + '">' + (pending ? "Definition pending" : "No data") + "</span></button>"; }).join("");
    sheet("Add to " + ROLE_T[sec] + (setup && g ? " · " + U[g.timeframe] : ""), body, null);
    var filter = function () { var v = el("bq").value.toLowerCase();
      Array.prototype.forEach.call(document.querySelectorAll("#blayer .pick"), function (p) { p.hidden = !!v && p.dataset.name.indexOf(v) < 0; }); };
    el("bq").oninput = filter; filter();
    Array.prototype.forEach.call(document.querySelectorAll("#blayer .pick[data-add]"), function (p) { p.onclick = function () {
      var id = p.dataset.add, long_ = dir !== "short", qv = el("bq").value, back = function () { addTo(sec, qv); };
      if (LVL[id]) return editLevel(-1, {role: sec, candle: g ? {"1h": "1H", "4h": "4H", "Daily": "1D"}[g.timeframe] : "4H",
        comparison: id === "level:swept" ? (long_ ? "swept_below" : "swept_above") : id === "level:crossed" ? (long_ ? "crossed_up" : "crossed_down") : "closes_above"});
      addCriterion(id, qv, {role: sec, window: winOf(id), tf: g && g.timeframe, back: back}); }; });
  }
  //: SCAN NOW (Vincent, 2026-10-10): an admin's test, on the markets chosen — never everything
  function scanNow() {
    sheet("Scan", field("Markets", '<input id="bscanin" class="search" value="' + esc(coins()) + '">') +
      field("Telegram", segH("tg", [["on", "Send"], ["off", "Don't send"]], S.scanTg === false ? "off" : "on")), [["Cancel", closeSheet], ["Scan", function () {
      var list = el("bscanin").value.split(/[\s,]+/).filter(Boolean);
      S.scanTg = segVal("tg") !== "off"; closeSheet(); scanRun(list, S.scanTg); }, true]]);
    wireSegs(); }
  function scanRun(list, tg) {
    S.scanBusy = true; top(); status("Scanning…");
    post("scan", {coins: list, telegram: tg}).then(function (r) {
      if (r[0] !== 200) { S.scanBusy = false; top(); return status("Not scanned: " + (r[1].say || "nothing requested"), true); }
      var asked = r[1].pending && r[1].pending.requested_at, tries = 0;
      (function poll() {
        fetch(api + "/scan", {cache: "no-store"}).then(function (x) { return x.json(); }).then(function (j) {
          var l = j.last;
          if (l && (!asked || (l.requested_at || "") >= asked) && !j.pending) {
            S.scanBusy = false; top();
            if (l.refused) return status("Not scanned: " + l.refused, true);
            return status((l.issued ? l.issued + (l.issued === 1 ? " recommendation" : " recommendations") : "No recommendation") +
              (l.outside && l.outside.length ? " · not in its markets: " + l.outside.join(", ") : "") + " · " + paris(Date.parse(l.at), true));
          }
          if (++tries > 180) { S.scanBusy = false; top(); return status("Scan still running", true); }
          setTimeout(poll, 5000);
        }).catch(function () { setTimeout(poll, 5000); }); })();
    }); }
  // the sheet: one panel for every setting, a back arrow when it came from the catalogue
  function sheet(title, body, actions, back) {
    el("blayer").innerHTML = '<div class="scrim" id="bscrim"></div><div class="sheet" role="dialog" aria-modal="true" aria-label="' + esc(title) + '">' +
      '<div class="sheeth">' + (back ? '<button class="icon" id="bsback" aria-label="Back">‹</button>' : "") + "<h3>" + esc(title) +
      '</h3><button class="icon" id="bsx" aria-label="Close">×</button></div><div class="sheetb">' + body + "</div>" +
      (actions ? '<div class="sheetf">' + actions.map(function (a, i) { return '<button class="bbtn' + (a[2] ? " pri" : "") + '" data-sa="' + i + '">' + a[0] + "</button>"; }).join("") + "</div>" : "") + "</div>";
    el("bscrim").onclick = closeSheet; el("bsx").onclick = closeSheet; if (back) el("bsback").onclick = back;
    if (actions) Array.prototype.forEach.call(document.querySelectorAll("[data-sa]"), function (b) { b.onclick = actions[+b.dataset.sa][1]; });
  }
  function closeSheet() { el("blayer").innerHTML = ""; S.virt = false;
    if (EMBED && window.parent !== window) window.parent.postMessage("oi-sheet-closed", location.origin); }
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeSheet(); });
  function segH(name, opts, cur) {
    return '<div class="seg' + (opts.length > 3 ? " many" : "") + '" role="group" data-seg="' + name + '">' + opts.map(function (o) {
      return '<button type="button" data-v="' + esc(o[0]) + '" aria-pressed="' + (String(o[0]) === String(cur)) + '"' + (o[3] ? " disabled" : "") + ">" + esc(o[1]) +
        (o[2] ? "<small>" + esc(o[2]) + "</small>" : "") + "</button>"; }).join("") + "</div>"; }
  function field(label, inner, id) { return '<div class="field"' + (id ? ' id="' + id + '"' : "") + "><label>" + esc(label) + "</label>" + inner + "</div>"; }
  function segVal(name) { var g = document.querySelector('#blayer [data-seg="' + name + '"] [aria-pressed="true"]'); return g ? g.dataset.v : null; }
  //: presets lead when they carry a value or a free number; choices (a comparison, an indicator) have their own buttons
  function usePresets(m) { return m.presets.some(function (p) { return p.values.length ||
    Object.keys(p.params || {}).some(function (k) { return m.free && m.free[k]; }); }); }
  function presetOf(m, c) {
    for (var k = 0; k < m.presets.length; k++) { var p = m.presets[k];
      if (p.comparison === c.comparison && JSON.stringify(p.values) === JSON.stringify(c.values) &&
          Object.keys(p.params || {}).every(function (x) { return String(c.params[x]) === String(p.params[x]); })) return k; }
    return -1; }
  var EX = {
    "m.body": [["Body 91%", 1, [22, 74], [18, 78]], ["Body 14%", 0, [44, 52], [10, 92]]],
    "m.upper_wick": [["Wick 5%", 1, [14, 60], [12, 86]], ["Wick 60%", 0, [56, 80], [10, 86]]]};
  function example(id) {
    return EX[id] ? '<div class="ex">' + EX[id].map(function (e) { var col = e[1] ? "#3DD68C" : "#9299A3";
      return '<figure class="' + (e[1] ? "yes" : "no") + '"><svg viewBox="0 0 60 100" width="60" height="100" aria-hidden="true"><line x1="30" x2="30" y1="' + e[3][0] +
        '" y2="' + e[3][1] + '" stroke="' + col + '" stroke-width="2"/><rect x="18" y="' + e[2][0] + '" width="24" height="' + (e[2][1] - e[2][0]) + '" fill="' + col +
        '"/></svg><figcaption>' + e[0] + "</figcaption></figure>"; }).join("") + "</div>" : ""; }
  function arity(m, cmp) { return (m.comparisons.filter(function (x) { return x[0] === cmp; })[0] || [0, 0])[1]; }
  function valuesH(m, c) {
    var n = arity(m, c.comparison), h = "";
    for (var j = 0; j < n; j++) h += '<input class="bnum" data-val="' + j + '" inputmode="decimal" aria-label="Value ' + (j + 1) + '" value="' +
      esc(c.values[j] == null ? (m.defaults.values[j] == null ? "" : shown(m, m.defaults.values[j])) : shown(m, c.values[j])) + '"> ';
    if (!n) return "";
    return field("Value", '<div class="vals">' + h + "<span>" + esc(m.unit) + "</span>" + (m.id === "m.funding" ? '<span class="yr" data-yr></span>' : "") + "</div>");
  }
  function paramsH(m, c) {
    return Object.keys(m.params).filter(function (k) { return !HIDDEN[k] && m.params[k].length > 1; }).map(function (k) {
      var label = (m.param_labels[k] || k).replace(/^./, function (x) { return x.toUpperCase(); });
      if (m.free && m.free[k]) return field(label, '<input class="bnum" data-p="' + k + '" inputmode="numeric" value="' + esc(c.params[k] || m.defaults.params[k] || "") +
        '"> <small class="rng">' + m.free[k][0] + "–" + m.free[k][1] + "</small>");
      return field(label, segH("p:" + k, m.params[k].map(function (o) { return [o, OPT[o] || o]; }), c.params[k]));
    }).join(""); }
  function form(m, c) {
    var wins = m.windows.filter(function (x) { return USABLE[wst(x)]; }), h = example(m.id);
    if (wins.length > 1) h += field("Timeframe", segH("w", wins.map(function (x) { return [x.window, WN[x.window] || x.window]; }), winOf(m, c)));
    var custom = (m.comparisons.length > 1 ? field(m.id === "divergence" ? "Type" : "Condition", segH("cmp", m.comparisons.map(function (x) {
      return [x[0], SHORT[x[0]] || K.cmp[x[0]] || x[0]]; }), c.comparison)) : "") + '<div id="bvals">' + valuesH(m, c) + "</div>";
    if (usePresets(m)) {
      var k = presetOf(m, c);
      h += field("Value", segH("pre", m.presets.map(function (p, i) {
        return [String(i), p.label, m.id === "m.funding" && p.values.length ? yearly(shift(p.values[0], 2)) : ""]; }).concat([["custom", "Custom"]]), k < 0 ? "custom" : String(k)));
      h += '<div id="bcustom"' + (k < 0 ? "" : " hidden") + ">" + custom + paramsH(m, c) + "</div>";
    } else { h += custom + paramsH(m, c); }
    return h; }
  function wireForm(m, c) {
    Array.prototype.forEach.call(document.querySelectorAll("#blayer [data-seg] button"), function (b) { b.onclick = function () {
      Array.prototype.forEach.call(b.parentNode.querySelectorAll("button"), function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      var g = b.parentNode.dataset.seg;
      if (g === "pre" && el("bcustom")) el("bcustom").hidden = b.dataset.v !== "custom";
      if (g === "cmp") { c.comparison = b.dataset.v; el("bvals").innerHTML = valuesH(m, c); yr(); } }; });
    function yr() { var i = document.querySelector('#blayer [data-val="0"]'), y = document.querySelector("#blayer [data-yr]");
      if (i && y) { y.textContent = yearly(i.value); i.oninput = function () { y.textContent = yearly(i.value); }; } }
    yr();
  }
  function collect(m, c) {
    var out = JSON.parse(JSON.stringify(c)), w = segVal("w"), pre = segVal("pre");
    if (w) out.params[m.window_param] = w;
    if (pre && pre !== "custom") { var p = m.presets[+pre]; out.comparison = p.comparison; out.values = p.values.slice(); Object.assign(out.params, p.params || {}); return out; }
    out.comparison = segVal("cmp") || out.comparison;
    var n = arity(m, out.comparison), vals = [];
    for (var j = 0; j < n; j++) { var x = document.querySelector('#blayer [data-val="' + j + '"]'); vals.push(x && x.value.trim() ? stored(m, x.value) : (m.defaults.values[j] || "0")); }
    out.values = vals;
    Object.keys(m.params).forEach(function (k) { var s = segVal("p:" + k), t = document.querySelector('#blayer [data-p="' + k + '"]');
      if (s) out.params[k] = s; else if (t) out.params[k] = t.value.trim(); });
    return {element: out.element, comparison: out.comparison, values: out.values, params: out.params}; }
  //: a change made in a sheet is confirmed by its button; the sheet stays open when the editor refuses it
  function confirmOp(body, done, then) { guarded(body, function () { confirmNow(body, done, then); }); }
  function confirmNow(body, done, then) { status("Saving…"); post("edit", body).then(function (r) {
    if (r[0] !== 200) return refuse(r[1].say || "nothing written.");
    closeSheet(); take(r[1], !!r[1].draft); render(); if (then) then();
    //: WHAT CHANGED WITH IT, never silently (Vincent, checkpoint A): « A-B-C no longer in the setup · the stop now … »
    status((done || "Saved") + ((r[1].changed || []).length ? " · " + r[1].changed.join(" · ") : "") + " · " + paris(Date.now(), true)); }); }
  function editCriterion(i) {
    var b = S.builder[i], w = S.words.criteria[i];
    if (!b || !METRICS[b.element]) return sheet(w[0], '<div class="kval">' + esc(w[1] + " · " + w[2]) + "</div>", [["Remove", function () {
      confirmOp({op: "remove", index: i}, "Removed"); }]]);
    var m0 = METRICS[b.element][0], c = JSON.parse(JSON.stringify(b));
    //: ITS ROLE (lot 6a): the roles it may take, none pressed until the version has roles. UNDER « ABSTAINS WHEN » THE
    //: AUTHOR SETS THE ABSTENTION ITSELF (Vincent, 2026-10-14): the comparisons are the complements of the catalogue's,
    //: the editor stores the complement; switching the role keeps the rule, said the other way
    var roles = (S.roles[i] || []).map(function (r) { return [r, S.roleWords[r] || r]; });
    function as(r) { return asRole(m0, r); }
    function open(r) {
      var m = as(r);
      sheet(m0.label, '<div id="bconfirm"></div>' + (roles.length ? field("Role", segH("role", roles, r)) : "") + form(m, c),
        [["Remove", function () { askRemove(i, el("bconfirm")); }],
        ["Done", function () { var out = collect(m, c); if (r) out.role = r;
          confirmOp({op: "replace", index: i, criterion: out}); }, true]]);
      wireForm(m, c);
      Array.prototype.forEach.call(document.querySelectorAll('#blayer [data-seg="role"] button'), function (x) { x.onclick = function () {
        var to = x.dataset.v; c = collect(m, c);
        if ((to === "abstain") !== (r === "abstain")) c.comparison = FLIP[c.comparison] || as(to).comparisons[0][0];
        open(to); }; });
    }
    open(S.doc.selection.criteria[i].role || null);
  }
  var FLIP = {above: "at_most", at_most: "above", below: "at_least", at_least: "below"};
  function asRole(m0, r) { if (r !== "abstain") return m0; var o = JSON.parse(JSON.stringify(m0));
    o.comparisons = m0.comparisons.filter(function (x) { return FLIP[x[0]]; }).map(function (x) { return [FLIP[x[0]], x[1]]; });
    o.presets = []; return o; }
  function catalogue(q, ctx) {
    var body = '<input class="search" id="bq" placeholder="Search" aria-label="Search criteria" value="' + esc(q || "") + '">' + K.cat.families.map(function (f) {
      var ms = f.metrics.filter(function (m) { return !ctx || (m.event && m.windows.some(function (w) { return w.window === ctx.window; })); });
      if (!ms.length) return "";
      return '<div class="grp">' + esc(f.name) + "</div>" + ms.map(function (m) {
        return '<button class="pick" data-pick="' + m.id + '" data-name="' + esc((m.label + " " + f.name + " " + (m.search || "")).toLowerCase()) + '"><span class="knm">' +
          esc(m.label) + "</span>" + dirTag(dirOf(m, m.defaults)) + '<span class="chev">›</span></button>'; }).join(""); }).join("") +
      (ctx ? "" : '<div class="grp">Not available</div>') + (ctx ? [] : K.cat.unavailable).map(function (u) {
        var pending = u.windows.some(function (x) { return x.status === "signal"; });
        return '<button class="pick na" disabled data-name="' + esc(u.name.toLowerCase()) + '"><span class="knm">' + esc(u.name) + '</span><span class="dir ' +
          (pending ? "d-wait" : "d-both") + '">' + (pending ? "Definition pending" : "No data") + "</span></button>"; }).join("");
    sheet(ctx ? "Add a setup rule · " + U[ctx.tf] : "Add criterion", body, null, ctx ? editConfiguration : null);
    var filter = function () { var v = el("bq").value.toLowerCase();
      Array.prototype.forEach.call(document.querySelectorAll("#blayer .pick"), function (p) { p.hidden = !!v && p.dataset.name.indexOf(v) < 0; }); };
    el("bq").oninput = filter; filter();
    Array.prototype.forEach.call(document.querySelectorAll("#blayer .pick:not(.na)"), function (p) { p.onclick = function () { addCriterion(p.dataset.pick, el("bq").value, ctx); }; });
  }
  function addCriterion(id, q, ctx) {
    var m = METRICS[id][0], c = {element: id, comparison: m.defaults.comparison, values: m.defaults.values.slice(), params: JSON.parse(JSON.stringify(m.defaults.params))};
    //: FROM THE SETUP SHEET: on the setup's unit, as a Setup rule — no timeframe to choose
    if (ctx && ctx.window) { c.params[m.window_param] = ctx.window; m = Object.assign({}, m, {windows: m.windows.filter(function (w) { return w.window === ctx.window; })}); }
    //: UNDER « ABSTAINS WHEN » THE AUTHOR SETS THE ABSTENTION ITSELF (Vincent, 2026-10-14), as on its card
    if (ctx && ctx.role === "abstain") { m = asRole(m, "abstain"); c.comparison = m.comparisons[0][0]; }
    var setup = ctx && ctx.role === "setup";
    sheet(setup ? "Setup rule · " + m.label : m.label, form(m, c), [["Cancel", closeSheet], ["Add", function () { var out = collect(m, c); if (ctx) out.role = ctx.role;
      confirmOp({op: "add", criterion: out}, ctx ? "Added to " + ROLE_T[ctx.role] : "Added"); }, true]],
      ctx && ctx.back ? ctx.back : function () { catalogue(q, ctx); });
    wireForm(m, c);
  }
  // ---- shared pieces of the v4 sheets -----------------------------------------------------------------------------
  function rowH(key, label, value, tag, sub, cls) { return '<button class="prow" data-row="' + key + '"><span class="pk">' + esc(label) + '</span><span class="pv' + (cls ? " " + cls : "") + '">' +
    esc(value) + (sub ? "<small>" + esc(sub) + "</small>" : "") + "</span>" + (tag || "") + '<span class="chev">›</span></button>'; }
  function numH(name, val, unit) { return '<div class="vals"><input class="bnum" data-num="' + name + '" inputmode="decimal" value="' + esc(val) + '"><span>' +
    esc(unit || "") + "</span></div>"; }
  function numVal(name) { var x = document.querySelector('#blayer [data-num="' + name + '"]'); return x ? x.value.trim() : null; }
  function wireSegs(after) { Array.prototype.forEach.call(document.querySelectorAll("#blayer [data-seg] button"), function (b) { b.onclick = function () {
    Array.prototype.forEach.call(b.parentNode.querySelectorAll("button"), function (x) { x.setAttribute("aria-pressed", String(x === b)); });
    if (after) after(b.parentNode.dataset.seg, b.dataset.v); }; }); }
  function pctOf(x) { return shift(String(x), 2); }

  // ---- KEY LEVELS: cards with a switch, + Add level ---------------------------------------------------------------
  //: THE SWING FAILURE'S BLOCK (Vincent, 2026-10-12): a period level or a swing pivot, swept above or below
  var SW = {swept_above: 1, swept_below: 1};
  function swept() { return S.doc.selection.criteria.some(function (c) { return c.enabled !== false && c.element === "level.condition" && SW[c.comparison]; }); }
  function sweepCard(b) {
    var p = b.params, cn = WN[p.candle] || p.candle, how = b.comparison === "swept_above" ? "swept above" : "swept below";
    var tail = "valid " + (p.life || K.cat.levels.life) + " candles · " + ((p.again || "yes") === "yes" ? "fires again" : "fires once");
    if (p.kind === "pivot") return ["Swing " + p.side + " " + cn + " · " + how, "Pivot confirmed by " + p.strength + " · " + tail];
    return [(K.names[p.level] || p.level) + " · " + p.period + " · " + how, cn + " · " + tail]; }
  function lifeH(p) { var L = K.cat.levels; return "candles · " + (parseInt(p.life, 10) || 0) * L.hours[p.candle] + " h"; }
  function levelForm(c) {
    var L = K.cat.levels, p = c.params, pivot = p.kind === "pivot", sw = !!SW[c.comparison], sec = c._sec;
    //: A LEVEL IN ITS SECTION (Vincent, 2026-10-27): in the Setup an event — swept or crossed — on the Timeframe's candle,
    //: never chosen apart; in Context a condition — close above, below or within — on a period level
    var fits = function (x) { return !sec ? true : sec === "setup" ? /^(crossed|swept)_/.test(x) : !/^(crossed|swept)_/.test(x); };
    var h = (sec && sec !== "setup" ? "" : field("Kind", segH("kind", [["period", "Period level"], ["pivot", "Swing pivot"]], pivot ? "pivot" : "period"))) +
      //: the engine passes at the 4h close: a sweep is read on 4H or Daily candles, never 1H
      (sec === "setup" && S.conf ? field("Candle", '<span class="fixed">' + esc(WN[p.candle] || p.candle) + "</span>") :
       field("Candle", segH("candle", L.candles.filter(function (x) { return USABLE[x.status]; }).map(function (x) { return [x.window, WN[x.window] || x.window, "", sw && x.window === "1H"]; }), p.candle))) +
      field("Condition", segH("cmp", L.comparisons.filter(fits).map(function (x) { return [x, x === "within_pct" ? "Within %" : (SHORT[x] || K.cmp[x] || x).replace(/^./, function (y) { return y.toUpperCase(); }), "", pivot && !SW[x]]; }), c.comparison)) +
      '<div id="bwithin"' + (c.comparison === "within_pct" ? "" : " hidden") + ">" + field("Within", numH("pct", c.values[0] || "1", "%")) + "</div>";
    if (pivot) h += field("Pivot", segH("side", [["high", "Swing high"], ["low", "Swing low"]], p.side)) +
      field("Confirmed by", segH("strength", L.strengths.map(function (x) { return [x, x]; }), p.strength));
    else h += field("Level", segH("level", L.levels.map(function (x) { return [x, K.names[x] || x]; }), p.level)) +
      field("Period", segH("period", L.periods.map(function (x) { return [x, x]; }), p.period));
    if (sw) h += field("Valid", '<div class="vals"><input class="bnum" data-num="life" inputmode="numeric" value="' + esc(p.life) + '"><span data-hrs>' + esc(lifeH(p)) + "</span></div>") +
      field("Fires again", segH("again", [["yes", "Yes"], ["no", "No"]], p.again));
    return '<div id="blvlf">' + h + "</div>"; }
  function lvlRead(c) {
    ["kind", "candle", "cmp", "side", "strength", "level", "period", "again"].forEach(function (g) { var v = segVal(g);
      if (v != null) { if (g === "cmp") c.comparison = v; else c.params[g] = v; } });
    var life = numVal("life"), pct = numVal("pct"); if (life != null) c.params.life = life; if (pct != null) c.values = [pct]; }
  function levelOf(c) {
    lvlRead(c);
    var p = c.params, out = {element: "level.condition", comparison: c.comparison, values: [], params: {candle: p.candle}};
    if (p.kind === "pivot") { out.params.kind = "pivot"; out.params.side = p.side; out.params.strength = p.strength; }
    else { out.params.level = p.level; out.params.period = p.period; }
    if (SW[c.comparison]) { out.params.life = String(p.life).trim(); out.params.again = p.again; }
    if (out.comparison === "within_pct") out.values = [numVal("pct") || "1"];
    return out; }
  function wireLevel(c) {
    wireSegs(function (g, v) {
      lvlRead(c); var p = c.params;
      if (g === "kind" && v === "pivot" && !SW[c.comparison]) c.comparison = p.side === "low" ? "swept_below" : "swept_above";
      if (g === "side") c.comparison = v === "low" ? "swept_below" : "swept_above";
      if (SW[c.comparison] && p.candle === "1H") p.candle = "4H";
      if (SW[c.comparison]) p.side = c.comparison === "swept_below" ? "low" : "high";
      el("blvlf").outerHTML = levelForm(c); wireLevel(c); });
    var life = document.querySelector('#blayer [data-num="life"]');
    if (life) life.oninput = function () { c.params.life = life.value.trim(); document.querySelector("#blayer [data-hrs]").textContent = lifeH(c.params); }; }
  function editLevel(i, preset) {
    var L = K.cat.levels, add = i < 0, pre = preset || {}, c = add ? {element: "level.condition", comparison: pre.comparison || "closes_above", values: [],
      params: {candle: pre.candle || "4H", level: "prev_high", period: "Weekly"}} : JSON.parse(JSON.stringify(S.builder[i]));
    var role = add ? pre.role : S.doc.selection.criteria[i].role;
    //: A LEVEL THIS FORM CANNOT WRITE — B, the key level, a Confirmation's pivot — has no setting here: its words and
    //: Remove, never a period level's form whose Done would rewrite it silently (a Confirmation card since lot B11)
    var k0 = add ? null : (c.params || {}).kind;
    if (k0 === "b" || k0 === "key" || (k0 === "pivot" && role === "entry")) { var w = S.words.criteria[i];
      return sheet(levelName(i, !compOf() || compOf().direction !== "short"), '<div class="kval">' + esc(w[1] + " · " + w[2]) + "</div>",
                   [["Remove", function () { confirmOp({op: "remove", index: i}, "Removed"); }]]); }
    c._sec = add ? pre.role : sectionOf(S.doc.selection.criteria[i]);
    //: the defaults a kind or a sweep shows when first chosen — written only for the kind and the comparison that use them
    c.params = Object.assign({level: "prev_high", period: "Weekly", side: "high", strength: "2", life: L.life, again: "yes"}, c.params);
    sheet(add ? "Add level" : "Level", levelForm(c), [[add ? "Cancel" : "Remove", add ? closeSheet : function () { confirmOp({op: "remove", index: i}, "Removed"); }],
      [add ? "Add" : "Done", function () { var n = levelOf(c); if (add && role) n.role = role;
        confirmOp(add ? {op: "add", criterion: n} : {op: "replace", index: i, criterion: n}, add ? "Added" : "Saved"); }, true]]);
    wireLevel(c);
  }

  // ---- UNIVERSE and RISK: rows that open a sheet -------------------------------------------------------------------
  function universe() {
    var u = S.doc.selection.universe, only = !!(u.allow && u.allow.length);
    var markets = only ? u.allow.slice(0, 6).join(", ") + (u.allow.length > 6 ? " +" + (u.allow.length - 6) : "") : u.markets === "first" ? "Hyperliquid's own" : "All Hyperliquid";
    el("buni").innerHTML = '<div class="kcardlist">' + rowH("markets", "Markets", markets) + rowH("floor", "24h volume", "> $" + (Number(u.notional_24h_floor) / 1e6) + "M") + "</div>";
    Array.prototype.forEach.call(el("buni").querySelectorAll("[data-row]"), function (b) { b.onclick = function () {
      if (b.dataset.row === "floor") {
        sheet("24h volume", field("Over, $M", numH("floor", String(Number(u.notional_24h_floor) / 1e6), "$M")), [["Cancel", closeSheet], ["Done", function () {
          var x = numVal("floor"); if (!/^\d+(\.\d+)?$/.test(x)) return refuse("24h volume: enter a number");
          confirmOp({op: "universe", field: "notional_24h_floor", value: String(Math.round(parseFloat(x) * 1e6))}); }, true]]);
        return wireSegs(); }
      var cur = only ? "list" : u.markets;
      sheet("Markets", field("Markets", segH("scope", [["all", "All Hyperliquid"], ["first", "Hyperliquid's own"], ["list", "List"]], cur)) +
        '<div id="blist"' + (cur === "list" ? "" : " hidden") + ">" + field("Markets", '<textarea id="ballow" rows="3" class="barea">' + esc((u.allow || []).join(", ")) + "</textarea>") + "</div>",
        [["Cancel", closeSheet], ["Done", function () {
          var s = segVal("scope");
          if (s === "list") { var list = el("ballow").value.split(/[\s,]+/).filter(Boolean);
            if (!list.length) return refuse("Markets: enter at least one");
            return confirmOp({op: "universe", field: "allow", value: list}); }
          post("edit", {op: "universe", field: "allow", value: null}).then(function () { confirmOp({op: "universe", field: "markets", value: s}); }); }, true]]);
      wireSegs(function (g, v) { if (g === "scope") el("blist").hidden = v !== "list"; }); }; });
  }
  function riskVal(f) { var r = S.doc.risk, parts = f[0].split("."); return parts.length === 2 ? r[parts[0]][parts[1]] : r[f[0]]; }
  //: AN OPTIONAL RULE NOT SET (minimum RR at entry, Vincent 2026-10-16): « Off », typed empty
  function riskShown(f, v) { if (v == null) return "Off"; return f[2] === "choice" ? (f[5].filter(function (o) { return o[0] === v; })[0] || [v, v])[1] : f[2] === "pct" ? pctOf(v) + "%" : f[2] === "hours" ? v + " h" : String(v); }
  function risk() {
    el("brisk").innerHTML = '<div class="kcardlist">' + K.risk.map(function (f) {
      var v = riskVal(f), lim = K.cat.limits[f[0]], tag = "";
      if (lim && v != null && parseFloat(v) > parseFloat(lim[0])) tag = '<span class="dir d-wait">' + (lim[2] === "trader" ? "Above " : "Alert ") + esc(riskShown(f, lim[0])) + "</span>";
      var name = S.doc.risk.exposure && S.doc.risk.exposure.mode === "alert" ? f[1].replace(/^Cap /, "Alert ") : f[1];
      return rowH(f[0], name, riskShown(f, v), tag); }).join("") + "</div>";
    Array.prototype.forEach.call(el("brisk").querySelectorAll("[data-row]"), function (b) { b.onclick = function () {
      var f = K.risk.filter(function (y) { return y[0] === b.dataset.row; })[0], v = riskVal(f), name = b.querySelector(".pk").textContent;
      var body = f[2] === "choice" ? field(name, segH("choice", f[5], v)) : field(name, numH("v", v == null ? "" : f[2] === "pct" ? pctOf(v) : String(v), f[2] === "pct" ? "%" : f[2] === "hours" ? "h" : ""));
      sheet(name, body, [["Cancel", closeSheet], ["Done", function () {
        var raw = f[2] === "choice" ? segVal("choice") : numVal("v");
        var value = f[2] === "pct" ? shift(raw, -2) : (f[2] === "hours" || f[2] === "count") && /^\d+$/.test(raw) ? +raw : raw;
        confirmOp({op: "risk", field: f[0].split(".").pop(), value: value}); }, true]]);
      wireSegs(); }; });
  }

  // ---- PLAN: the chart, four figures, the Trade card of six rows ----------------------------------------------------
  function compOf() {
    var c = compOfDoc(S.doc);
    //: A VERSION BEFORE, ITS SHEET OPENED (Playbook v15 review): read in the new form from the reader, written by nothing
    if (S.virt && c && !c.configuration && S.conf) { c = JSON.parse(JSON.stringify(c));
      c.configuration = {kind: S.conf.configuration.kind, timeframe: S.conf.configuration.timeframe};
      c.entry = {kind: "confirmation", max_over: (c.entry && c.entry.max_over) || "0.01"}; }
    return c; }
  function compOfDoc(d) {
    var k = d.result.kind, C = K.cat.composer;
    if (k === "plan:composed") return d.result.composition;
    if (k === "plan:4h-structure-long") return Object.assign({}, C.momentum, {validity: {kind: "hours", hours: String(d.risk.validity_hours)}});
    return null; }
  function isStructure(comp) { return comp.configuration ? comp.configuration.kind === "structure" : comp.entry.kind === "structure"; }
  function isSignal(comp) { return comp.configuration ? comp.configuration.kind === "signal" : comp.entry.kind === "signal_candle"; }
  //: CONFIGURATION → ENTRY: each row's value and its second line, every number of candles with its unit and duration
  function v2Row(comp, m) {
    var g = comp.configuration, e = comp.entry, long_ = comp.direction === "long", u = U[g.timeframe], v = comp.validity;
    //: « Setup · Daily » and « Entry · 1H », the rule as the value (Vincent, checkpoint A)
    if (m === "configuration") {
      var rules = setupWords();
      return rules.length ? [rules.join(" + "), "invalidation · " + invWords(comp).join(" · "), "Setup · " + u]
        : ["Incomplete · no setup rule", "", "Setup · " + u, "bad"]; }
    if (m === "entry") {
      var mx = (long_ ? "+" : "−") + pctOf(e.max_over) + "% max", lim = e.order ? "limit " + priceWords(e.order, long_) : "";
      if (e.kind === "confirmation") return ["At Confirm · " + (lim || mx), "", "Entry · " + u];
      return [triggerWords(comp), waitWords(comp) + " · " + (lim || mx), "Entry · " + U[e.timeframe]]; }
    if (m === "stop" && ["c", "signal_extreme", "extreme_n"].indexOf(comp.stop.kind) >= 0) return [modVal(comp, "stop").replace(" candles", "") + " · " + u, ""];
    if (m === "validity" && v.kind === "candles") { var tf = e.kind === "trigger" ? e.timeframe : g.timeframe;
      return [v.n + " candles · " + U[tf], span(v.n, tf)]; }
    return [modVal(comp, m), ""]; }
  //: A SETUP RULE IN THE TRADER'S WORDS (Vincent, checkpoint A): « Breakout · 20-candle high », « Pullback A-B-C »
  //: one name, written once (`words.rule_name`): the Builder's and the Telegram card's
  function ruleWords(c, i) { return S.words.rules[i]; }
  //: a criterion's unit, as the engine reads it (`configuration.unit`, in `words.of`): a divergence's too
  function unitOf(c, i) { return S.words.units[i]; }
  function setupIdx() { var out = []; S.doc.selection.criteria.forEach(function (c, i) {
    if (c.enabled !== false && (c.role === "setup" || (!S.v2 && sectionOf(c) === "setup"))) out.push(i); }); return out; }
  function setupWords() { return setupIdx().map(function (i) { return ruleWords(S.doc.selection.criteria[i], i); }); }
  function triggerWords(comp) {
    var i = S.doc.selection.criteria.map(function (c) { return c.role; }).indexOf("entry");
    return i < 0 ? "no trigger" : ruleWords(S.doc.selection.criteria[i], i); }
  function modVal(comp, m) {
    var long_ = comp.direction === "long", e = comp.entry, s = comp.stop, t = comp.target, v = comp.validity;
    if (m === "direction") return long_ ? "Long" : "Short";
    if (m === "entry") return e.kind === "structure" ? (long_ ? "Structure A-B-C" : "Structure A′-B′-C′") : "Signal close " + (WN[e.timeframe] || e.timeframe) + " · " + (long_ ? "+" : "−") + pctOf(e.max_over) + "% max";
    if (m === "stop" && s.kind === "signal_extreme" && swept()) return long_ ? "Under the wick" : "Above the wick";
    if (m === "stop") return {c: long_ ? "Under C" : "Above C′", signal_extreme: long_ ? "Under the signal candle" : "Above the signal candle", extreme_n: (long_ ? "Low" : "High") + " of last " + s.n + " candles",
      level: s.period + " " + (K.names[s.level] || s.level), share: pctOf(s.share) + "% from entry"}[s.kind];
    if (m === "target") return {key_level: "Key level", r_multiple: t.r + " R", level: t.period + " " + (K.names[t.level] || t.level)}[t.kind];
    if (m === "validity") return v.kind === "hours" ? v.hours + " h" : v.n + " candles";
    if (m === "after_fill") return exitVal(comp);
    return pctOf(S.doc.risk.risk_per_plan) + "% · " + (S.doc.risk.capital_base === "reference" ? "allocated capital" : "account"); }
  //: THE RULE AFTER THE FILL (lot 6b): « Stop · Target », « 12 × 4h », « 4h close < C »
  function exitTf(comp) { if (comp.configuration) return U[comp.configuration.timeframe];
    return comp.entry.kind === "structure" ? "4h" : (comp.entry.timeframe || "4h"); }
  function exitLevel(a, long_) {
    return {signal_candle: long_ ? "signal low" : "signal high", c: long_ ? "C" : "C′", swept: "swept level",
            broken: long_ ? "broken high" : "broken low", matrix: a.period + " " + (K.names[a.name] || a.name)}[a.level]; }
  function exitVal(comp) {
    var a = comp.after_fill || {kind: "hold"}, long_ = comp.direction === "long", tf = exitTf(comp);
    if (a.kind === "time_exit") return a.n + " × " + (U[tf] || WN[tf] || tf);
    //: IN WORDS (Playbook v15 review): « 4H close under the broken high », never « 4h close < broken high »
    if (a.kind === "structural_exit") return (U[tf] || WN[tf] || tf) + " close " + (long_ ? "under " : "above ") + ({c: "", matrix: "the "}[a.level] !== undefined ? {c: "", matrix: "the "}[a.level] : "the ") + exitLevel(a, long_);
    return "Stop · Target"; }
  function planRow() {
    var P = S.preview; if (!P || !P.preview) return {planned: [], row: null};
    var planned = (P.preview.result.instruments || []).filter(function (r) { return r.plan_rows && !r.plan_rows.some(function (x) { return x[0] === "No plan"; }); });
    var charted = planned.filter(function (r) { return r.chart; });
    return {planned: planned, row: charted.filter(function (r) { return r.coin === S.chartCoin; })[0] || charted[0] || null}; }
  function trade() {
    var comp = compOf(), pr = planRow(), row = pr.row, h = "", by = {}, T = row && row.trade;
    if (row) row.plan_rows.forEach(function (x) { by[x[0]] = x; });
    if (pr.planned.length > 1) h += '<div class="mkt">' + segH("coin", pr.planned.map(function (r) { return [r.coin, r.coin]; }), row && row.coin) + "</div>";
    //: THE PLAN AS THE TRADE PAGE'S VALIDATED « TRADE » BLOCK SAYS IT (#746; Vincent, 2026-10-29): the chart, then its rows —
    //: Entry · Stop · Target · RR · Risk · Size —, then its status line; no tiles, no card, nothing folded
    if (row) {
      h += '<h3 class="btitle">' + esc(row.chart.title) + '</h3><div id="bchart" class="bchart"></div>';
      if (T) h += '<div class="v6"><div class="sec">Trade</div><div class="tb">' + T.rows.map(function (x) {
          return '<div class="hr"><span>' + esc(x[0]) + '</span><b class="">' + esc(x[1]) + "</b></div>"; }).join("") +
        '<div class="bact"><div class="ost"><b class="no" id="bpstatus">' + esc(T.status) + "</b></div></div></div></div>";
    } else if (S.v2 && S.incomplete) { h += '<div class="bempty slim inc">' + esc("Not takeable · " + S.incomplete) + "</div>"; }
    else { h += '<div class="bempty slim">' + (S.preview && S.preview.preview ? "No plan in this sample" : "No preview") + "</div>"; }
    if (!comp) h += '<div style="padding:14px 0"><button class="bbtn pri" id="bcompose">Compose a plan</button></div>';
    el("btrade").innerHTML = h; planCard();
    Array.prototype.forEach.call(el("btrade").querySelectorAll(".mkt [data-seg] button"), function (b) { b.onclick = function () { S.chartCoin = b.dataset.v; trade(); }; });
    if (el("bcompose")) el("bcompose").onclick = function () { op(S.v2 ? {op: "result", kind: "plan:composed"} : {op: "result", kind: "plan:composed", composition: K.cat.composer.defaults}); };
    if (row && window.oiDrawChart) {
      var n = row.chart.bars.length, cp = Object.assign({}, row.chart, {frame: {from: Math.max(0, n - 45), to: n + 12}});
      var c = oiDrawChart(el("bchart"), cp, {web: true});
      if (row.chart.signal) LightweightCharts.createSeriesMarkers(c.oiSeries, [{time: row.chart.signal, position: "belowBar", color: "#58A6FF", shape: "arrowUp"}]);
      c.oiSeries.applyOptions({priceLineVisible: false, lastValueVisible: false});
      var last = cp.bars.length ? cp.bars[cp.bars.length - 1].close : null, host = el("bchart");
      //: ON A PHONE THE PLAN'S PRICES ARE NAMED IN THE CHART, never over the price column — its graduations stay read
      //: (consolidated review of the Playbook preview, 2026-10-28); on a desktop, beside their axis labels as before
      var phone = window.innerWidth < 520, said = (cp.named || []).slice();
      //: each price written as the plan's figures write it (« Stop 8.9999 », never the axis's « 9.000 »)
      var plan = (last !== null ? [[last, "#8b98a7", "Signal close", 3, "$" + String(last)]] : []).concat([[cp.target, "#3DD68C", "Target", 2, T && T.target],
        [cp.entry, "#58a6ff", cp.entry_label, 2, T && T.entry], [cp.stop, "#F0616D", "Stop", 2, T && T.stop]]);
      plan.forEach(function (x) {
        c.oiSeries.createPriceLine({price: x[0], color: x[1], lineWidth: 1, lineStyle: x[3], lineVisible: true, axisLabelVisible: !phone, title: phone ? "" : x[2]});
        if (phone) said.push({price: x[0], title: x[2] + " " + (x[4] || String(x[0])), color: x[1]}); });
      //: A CONFIGURATION'S LEVELS AND ITS TRIGGER'S, NAMED IN THE CHART — never a new label in the price column
      (cp.named || []).forEach(function (x) {
        c.oiSeries.createPriceLine({price: x.price, color: "#8b98a7", lineWidth: 1, lineStyle: 2, lineVisible: true, axisLabelVisible: false, title: ""}); });
      //: THEIR NAMES IN THE CHART, at their prices on the left (a price line's title shows only beside its axis label);
      //: two names close in price pushed apart, never over one another
      var tags = said.map(function (x) {
        var n = document.createElement("span"); n.className = "bnamed"; n.textContent = x.title; n.hidden = true;
        if (x.color) n.style.color = x.color; host.appendChild(n); return n; });
      function place() {
        var at = said.map(function (x, k) { return {k: k, y: c.oiSeries.priceToCoordinate(x.price)}; }).filter(function (q) {
          tags[q.k].hidden = q.y === null; return q.y !== null; }).sort(function (p_, q) { return p_.y - q.y; });
        var low = -1e9; at.forEach(function (q) { var top = Math.max(Math.round(q.y - 17), low + 16); low = top; tags[q.k].style.top = top + "px"; }); }
      requestAnimationFrame(function () { requestAnimationFrame(place); });
      setTimeout(place, 400);                              // once the price scale has settled
      if (window.ResizeObserver) new ResizeObserver(function () { requestAnimationFrame(place); }).observe(host);
      c.timeScale().subscribeVisibleLogicalRangeChange(function () { requestAnimationFrame(place); });
      window.__oiTrade = row.chart;
    }
  }
  //: A MODULE'S SHEET: its kind as buttons, its numbers typed; a change that needs another module carries it
  var PARAMS = {entry: {signal_candle: {timeframe: "4h", max_over: "0.01"}, structure: {}},
                stop: {c: {}, signal_extreme: {}, extreme_n: {n: "10"}, level: {level: "prev_low", period: "Weekly"}, share: {share: "0.05"}},
                target: {key_level: {}, r_multiple: {r: "2"}, level: {level: "prev_high", period: "Weekly"}},
                validity: {hours: {hours: "48"}, candles: {n: "6"}},
                after_fill: {hold: {}, time_exit: {n: "12"}, structural_exit: {level: "signal_candle"}}};
  var KINDS = {entry: [["signal_candle", "Signal close"], ["structure", "Structure A-B-C"]],
               stop: [["signal_extreme", "Signal candle"], ["extreme_n", "Last N candles"], ["level", "Level"], ["share", "Fixed %"], ["c", "Under C"]],
               target: [["r_multiple", "R multiple"], ["key_level", "Key level"], ["level", "Level"]], validity: [["candles", "Candles"], ["hours", "Hours"]],
               after_fill: [["hold", "Hold"], ["time_exit", "Time"], ["structural_exit", "Close beyond"]]};
  //: the levels a structural exit can name, those the composition can resolve
  function exitLevels(comp) {
    var long_ = comp.direction === "long";
    return [["signal_candle", long_ ? "Signal low" : "Signal high"], ["c", long_ ? "C" : "C′"], ["swept", "Swept level"],
            ["broken", long_ ? "Broken high" : "Broken low"], ["matrix", "Level"]].filter(function (x) {
      return !(x[0] === "c" && !isStructure(comp)) && !(x[0] === "signal_candle" && !isSignal(comp)) &&
        !(x[0] === "swept" && !swept()) && !(x[0] === "broken" && !holds(long_ ? "m.breakout_high" : "m.breakdown_low").length); }); }
  function exitForm(cur, comp) {
    //: 4h or Daily closes only: the engine runs at 4h closes (revision 2) — on a 1h entry, Hold alone
    var onCandles = !!comp.configuration || ["4h", "Daily"].indexOf(exitTf(comp)) >= 0;
    //: NO EXIT AFTER N CANDLES IN THE CONTRACT'S FORM (R2): not offered — one saved before stays shown as saved
    var kinds = KINDS.after_fill.filter(function (k) { return !(k[0] === "time_exit" && comp.ends === "contract" && cur.kind !== "time_exit"); });
    var h = field("Exit rule", segH("kind", kinds.map(function (k) { return k[0] === "hold" || onCandles ? k : [k[0], k[1], "", true]; }), cur.kind)),
        C = K.cat.composer;
    if (cur.kind === "time_exit") h += field(WN[exitTf(comp)] || exitTf(comp), numH("n", cur.n || "12", "candles"));
    if (cur.kind === "structural_exit") {
      h += field("Close beyond", segH("xlevel", exitLevels(comp), cur.level || "signal_candle"));
      if (cur.level === "matrix") h += field("Period", segH("period", C.periods.map(function (x) { return [x, x]; }), cur.period || "Weekly")) +
        field("Level", segH("xname", Object.keys(C.levels).map(function (x) { return [x, C.levels[x]]; }), cur.name || (comp.direction === "long" ? "prev_low" : "prev_high"))); }
    return '<div id="bmodp">' + h + "</div>"; }
  function moduleForm(m, cur, comp) {
    if (m === "direction") return field("Direction", segH("dir", [["long", "Long"], ["short", "Short"]], comp.direction));
    if (m === "after_fill") return exitForm(cur.kind ? cur : {kind: "hold"}, comp);
    var kinds = KINDS[m].filter(function (k) { return !(m === "stop" && k[0] === "c" && !isStructure(comp)) &&
      !(m === "stop" && k[0] === "signal_extreme" && isStructure(comp)) && !(m === "entry" && k[0] === "structure" && comp.direction === "short" && !holds("m.structure_abc_short").length); });
    //: a short's structure is A′–B′–C′, its stop above C′
    if (comp.direction === "short") kinds = kinds.map(function (k) { return k[0] === "structure" ? [k[0], "Structure A′-B′-C′"] : m === "stop" && k[0] === "c" ? [k[0], "Above C′"] : k; });
    //: with a sweep, the signal candle's stop is beyond the rejection's wick
    if (m === "stop" && swept()) kinds = kinds.map(function (k) { return k[0] === "signal_extreme" ? [k[0], comp.direction === "long" ? "Under the wick" : "Above the wick"] : k; });
    var h = field(m === "entry" ? "Entry" : m === "stop" ? "Stop" : m === "target" ? "Target" : "Unit", segH("kind", kinds, cur.kind));
    var p = Object.assign({}, PARAMS[m][cur.kind], cur), C = K.cat.composer;
    var parts = {timeframe: function () { return field("Timeframe", segH("timeframe", C.timeframes.map(function (x) { return [x, WN[x] || x]; }), p.timeframe)); },
      max_over: function () { return field("Max " + (comp.direction === "long" ? "above" : "below") + " the close", numH("max_over", pctOf(p.max_over), "%")); },
      n: function () { return field(m === "validity" ? "Candles" : "Candles", numH("n", p.n, "")); },
      share: function () { return field("From entry", numH("share", pctOf(p.share), "%")); },
      r: function () { return field("R", numH("r", p.r, "R")); }, hours: function () { return field("Hours", numH("hours", p.hours, "h")); },
      period: function () { return field("Period", segH("period", C.periods.map(function (x) { return [x, x]; }), p.period)); },
      level: function () { return field("Level", segH("level", Object.keys(C.levels).map(function (x) { return [x, C.levels[x]]; }), p.level)); }};
    return h + '<div id="bmodp">' + Object.keys(PARAMS[m][cur.kind]).map(function (k) { return parts[k] ? parts[k]() : ""; }).join("") + "</div>"; }
  function editModule(m) {
    if (m === "size") { S.riskOpen = true; render(); var r = el("brisk"); if (r) r.scrollIntoView({block: "nearest"}); return; }
    if (m === "configuration") return editConfiguration();
    if (m === "entry" && S.v2 && compOf() && compOf().configuration) return editEntry();
    var comp0 = compOf(); if (!comp0) return;
    var comp = JSON.parse(JSON.stringify(comp0)), cur = m === "direction" ? null : JSON.parse(JSON.stringify(comp[m] || {kind: "hold"}));
    var title = {direction: "Direction", entry: "Entry", stop: "Stop", target: "Target", validity: "Validity", after_fill: "Exit rule"}[m];
    sheet(title, moduleForm(m, cur || {}, comp), [["Cancel", closeSheet], ["Done", function () {
      var mods = {};
      if (m === "direction") { mods.direction = segVal("dir"); if (mods.direction === "short" && comp.entry.kind === "structure" && !holds("m.structure_abc_short").length) return refuse("Structure A-B-C: Long only"); }
      else if (m === "after_fill") {
        var xk = segVal("kind"), xv = {kind: xk};
        if (xk === "time_exit") xv.n = numVal("n");
        if (xk === "structural_exit") { xv.level = segVal("xlevel");
          if (xv.level === "matrix") { xv.period = segVal("period"); xv.name = segVal("xname"); } }
        mods.after_fill = xv; }
      else {
        var kind = segVal("kind"), v = {kind: kind};
        Object.keys(PARAMS[m][kind]).forEach(function (k) {
          var s = segVal(k), x = numVal(k);
          v[k] = s != null ? s : (k === "max_over" || k === "share") ? shift(x, -2) : x; });
        mods[m] = v;
        if (m === "entry" && kind === "signal_candle" && comp.stop.kind === "c") mods.stop = {kind: "signal_extreme"};
        if (m === "entry" && kind === "structure") { if (comp.stop.kind === "signal_extreme") mods.stop = {kind: "c"};
          if (comp.validity.kind === "candles") mods.validity = {kind: "hours", hours: "48"}; }
      }
      //: Momentum's own plan becomes a composed one at its first change, its other modules kept
      if (S.doc.result.kind !== "plan:composed") return confirmOp({op: "result", kind: "plan:composed", composition: Object.assign(comp, mods)});
      confirmOp({op: "compose", modules: mods}); }, true]]);
    function onSeg(g, v) {
      if (m === "after_fill") { if (g !== "kind" && g !== "xlevel") return;
        var cur2 = {kind: segVal("kind"), level: segVal("xlevel"), n: numVal("n")};
        el("bmodp").outerHTML = exitForm(cur2, comp); wireSegs(onSeg); return; }
      if (g !== "kind") return;
      var full = moduleForm(m, Object.assign({kind: v}, PARAMS[m][v]), comp); el("bmodp").outerHTML = full.slice(full.indexOf('<div id="bmodp">')); wireSegs(onSeg); }
    wireSegs(onSeg);
  }

  // ---- CONFIGURATION → ENTRY: the two sheets of the validated boards -------------------------------------------------
  var INV = [["none", "None"], ["b", "B"], ["ema", "EMA"], ["level", "Level"]];
  //: « inv » (Playbook v15 review): the Price row opens its invalidation alone; none — the whole Setup sheet
  function editConfiguration(part) {
    var comp = compOf(), g = JSON.parse(JSON.stringify(comp.configuration)), long_ = comp.direction === "long";
    var x = (g.invalidation || [])[0] || {of: "none", close: long_ ? "above" : "below"};
    //: IN THE CONTRACT'S FORM (Builder cadrage 42, § 7; maquette b4): one choice — None, the definition (C, the signal
    //: candle), an EMA, a level —, its sense the direction's: a Long invalidated by a close below
    var contract = comp.ends === "contract";
    function body() {
      var abc = g.kind === "structure", idx = setupIdx();
      var rules = idx.length ? '<div class="kcardlist">' + idx.map(function (i) { var c = S.doc.selection.criteria[i];
          return '<div class="prow srule"><button class="pv" data-rule="' + i + '">' + esc(ruleWords(c, i)) + '<small>' + esc(U[g.timeframe]) +
            '</small></button><button class="icon" data-unrule="' + i + '" aria-label="Remove ' + esc(ruleWords(c, i)) + '">×</button></div>'; }).join("") + "</div>"
        : '<div class="inv bad">Incomplete · no Setup rule</div>';
      var h = part === "inv" ? "" : field("Timeframe", segH("ctf", [["1h", "1H"], ["4h", "4H"], ["Daily", "Daily"]], g.timeframe)) +
        field("Setup rules", rules + '<button class="bbtn kwide kadd" id="baddsetup">+ Add a setup rule</button>');
      if (idx.length && contract) h += field("Invalidated by", segH("cinv", [["none", "None"], ["definition", abc ? (long_ ? "C" : "C′") : "Signal candle"],
        ["ema", "EMA"], ["level", "Level"]].concat(x.of === "b" ? [["b", "B"]] : []), x.of));
      else if (idx.length) h += field("Invalidation", '<div class="inv">' + esc(invWords({configuration: {kind: g.kind, timeframe: g.timeframe}, direction: comp.direction})[0]) + "</div>") +
        field("Also invalidated by", segH("cinv", INV.filter(function (o) { return o[0] !== "b" || abc; }), x.of));
      if (idx.length && x.of !== "none" && !contract) h += field("Close", segH("cclose", [["above", "Above"], ["below", "Below"]], x.close));
      if (idx.length && x.of === "ema") h += field("EMA", numH("cn", x.n || "50", ""));
      if (idx.length && x.of === "level") { var C = K.cat.composer;
        h += field("Period", segH("cper", C.periods.map(function (y) { return [y, y]; }), x.period || "Weekly")) +
             field("Level", segH("clvl", Object.keys(C.levels).map(function (y) { return [y, C.levels[y]]; }), x.level || (long_ ? "prev_low" : "prev_high"))); }
      return '<div id="bcfg"><div id="bconfirm"></div>' + h + "</div>"; }
    function read() { g.timeframe = segVal("ctf") || g.timeframe;
      x.of = segVal("cinv") || x.of; x.close = segVal("cclose") || x.close;
      if (numVal("cn")) x.n = numVal("cn"); if (segVal("cper")) x.period = segVal("cper"); if (segVal("clvl")) x.level = segVal("clvl"); }
    function wire() {
      wireSegs(again);
      if (el("baddsetup")) el("baddsetup").onclick = function () { read(); catalogue("", {role: "setup", window: UW[g.timeframe], tf: g.timeframe}); };
      Array.prototype.forEach.call(document.querySelectorAll("#blayer [data-rule]"), function (b) { b.onclick = function () { editCriterion(+b.dataset.rule); }; });
      Array.prototype.forEach.call(document.querySelectorAll("#blayer [data-unrule]"), function (b) { b.onclick = function () {
        askRemove(+b.dataset.unrule, el("bconfirm")); }; }); }
    function again() { read(); el("bcfg").outerHTML = body(); wire(); }
    sheet(part === "inv" ? "Invalidated if" : "Setup", body(), [["Cancel", closeSheet], ["Done", function () { read();
      if (contract && x.of !== "b") x.close = long_ ? "below" : "above";
      var inv = x.of === "none" ? [] : [x.of === "definition" ? {close: x.close, of: "definition"} : x.of === "b" ? {close: x.close, of: "b"}
        : x.of === "ema" ? {close: x.close, of: "ema", n: String(x.n)} : {close: x.close, of: "level", level: x.level, period: x.period}];
      confirmOp({op: "configure", configuration: {kind: g.kind, timeframe: g.timeframe, invalidation: inv}}); }, true]]);
    wire(); }
  //: BEFORE A RULE LEAVES (Vincent, checkpoint A): a dry run of its removal; what it would change — the setup's kind, the
  //: stop, the exit rule, an incomplete setup — said in the sheet, Remove or Keep; nothing changed: removed at once
  function askRemove(i, box) {
    var name = ruleWords(S.doc.selection.criteria[i], i);
    post("edit", {op: "remove", index: i, dry: true}).then(function (r) {
      var said = r[0] === 200 ? (r[1].changed || []).concat(r[1].incomplete ? ["the setup incomplete"] : []) : [];
      if (!said.length || !box) return confirmOp({op: "remove", index: i}, "Removed");
      box.innerHTML = '<div class="bwarn"><b>Remove ' + esc(name) + "?</b><ul>" + said.map(function (x) { return "<li>" + esc(x.replace(/^./, function (y) { return y.toUpperCase(); })) + "</li>"; }).join("") +
        '</ul><div class="bwarnb"><button class="bbtn" id="bkeep">Keep</button><button class="bbtn pri" id="bdoremove">Remove</button></div></div>';
      el("bkeep").onclick = function () { box.innerHTML = ""; };
      el("bdoremove").onclick = function () { confirmOp({op: "remove", index: i}, "Removed"); };
      box.scrollIntoView({block: "nearest"}); }); }
  //: A LIMIT'S PRICE IN THE TRADER'S WORDS (M3, lot P4): « at B », « at the breakout level », « 1% under the close »
  function priceWords(o, long_) {
    if (o.price === "at_b") return long_ ? "at B" : "at B′";
    if (o.price === "breakout_level") return "on the level";
    return pctOf(o.pct || "0.01") + "% " + (long_ ? "under" : "above") + " the close"; }
  //: A ROW OPENS ITS OWN SETTINGS (Playbook v15 review): « confirmation » — its unit, trigger and wait; « level » — the
  //: level; « order » — the order, its price rule and how long it rests; none — the whole sheet
  function editEntry(want, part, how) {
    var comp = compOf(), e = JSON.parse(JSON.stringify(comp.entry)), g = comp.configuration, long_ = comp.direction === "long";
    var crit = S.doc.selection.criteria, i = crit.map(function (c) { return c.role; }).indexOf("entry"), cur = crit[i];
    //: ANOTHER RULE OF THE CONFIRMATION (Builder cadrage 42, § 1): a new rule on the Confirmation's unit, the others kept
    var adding = !!(how && how.add);
    if (adding) { cur = null; i = -1; }
    //: THE TRIGGER'S KINDS (M3, revision 4): the mobile families, and the identifiable levels — B, a period's fixed
    //: level, the last confirmed pivot —, each read by a close beyond it
    function kindOf(c) {
      if (c.element === "m.close_vs_ema") return "ema";
      if (c.element === "m.breakout_high" || c.element === "m.breakdown_low") return "breakout";
      if (c.element !== "level.condition" || !/^closes_/.test(c.comparison)) return null;
      var k = c.params.kind || "period";
      return k === "key" ? "key" : k === "b" ? "b" : k === "pivot" ? "pivot" : FIXED.indexOf(c.params.level) < 0 ? null : "level"; }
    var FIXED = ["open", long_ ? "prev_high" : "prev_low", long_ ? "prev_low" : "prev_high", "prev_mid"];
    var own = cur && !kindOf(cur);
    var t = {kind: !cur ? "breakout" : kindOf(cur) || "keep",
             //: THE RECOGNISED LENGTHS (Builder cadrage 42, § 3): EMA 20 · 50 · 200, the 20- and 55-candle breakout
             n: cur && cur.params.n || "20",
             period: cur && cur.params.period || "Weekly", level: cur && cur.params.level || FIXED[1],
             strength: cur && cur.params.strength || "2",
             //: ITS SIDE (maquette b2): a close above or below — the version's side unless the rule says another
             dir: how && how.dir ? how.dir : cur ? (/below|breakdown/.test(cur.comparison + cur.element) ? "below" : "above") : long_ ? "above" : "below"};
    if (how && how.pick) t.kind = how.pick;
    if (e.kind !== "trigger") { e = {kind: "confirmation", timeframe: adding && S.ctf ? S.ctf : g.timeframe === "Daily" ? "1h" : g.timeframe, wait: K.cat.composer.waits[g.kind], max_over: e.max_over, order: e.order}; }
    //: OPENED FROM THE RULES' SEGMENT (Vincent, 2026-10-27): the way pressed, ready to set
    if (want) e.kind = want;
    //: HOW TO ENTER, THE SECOND DECISION (M3, lot P4; restitution 35 §3ter): at once, or a limit at its rule's price
    var o = e.order ? JSON.parse(JSON.stringify(e.order)) : null, pct = o && o.pct ? pctOf(o.pct) : "1";
    var order = ["1h", "4h", "Daily"];
    function prices() {
      var out = [];
      if (g.kind === "structure") out.push(["at_b", long_ ? "At B" : "At B′"]);
      //: ON THE TRIGGER'S LEVEL (Playbook v13 review): « the breakout level » read as the Setup's too — one level, named once
      if (e.kind === "trigger") out.push(["breakout_level", "On the level"]);
      out.push(["under_close", long_ ? "Under the close" : "Above the close"]);
      return out; }
    var v0 = comp.validity ? JSON.parse(JSON.stringify(comp.validity)) : null, vn = v0 && v0.kind === "candles" ? v0.n : null;
    var LEVELS = {key: 1, level: 1, pivot: 1, b: 1};
    function body() {
      var h = part ? "" : field("Send", segH("ekind", [["confirmation", "At Confirm"], ["trigger", "After a trigger"]], e.kind));
      if (part === "level" && e.kind === "trigger") {
        h += field("Level", segH("etrig", (g.kind === "structure" ? [["b", long_ ? "B" : "B′"]] : []).concat([["key", "Key level · automatic"],
          ["level", "A period level"], ["pivot", long_ ? "The last swing high" : "The last swing low"]]), LEVELS[t.kind] ? t.kind : "key"));
        if (t.kind === "level") h += field("Period", segH("eper", K.cat.levels.periods.map(function (x) { return [x, x]; }), t.period)) +
          field("Which", segH("elev", FIXED.map(function (x) { return [x, {open: "Open", prev_high: "Previous high", prev_low: "Previous low", prev_mid: "Previous mid"}[x]]; }), t.level));
        return '<div id="bent">' + h + "</div>"; }
      if (e.kind === "trigger" && part !== "order") {
        //: ITS UNIT IS THE SECTION'S IN THE CONTRACT'S FORM: set once for all its rules, never per rule
        h += (contractForm() ? "" : field("Timeframe", segH("etf", order.map(function (x) { return [x, U[x], "", order.indexOf(x) > order.indexOf(g.timeframe)]; }), e.timeframe))) +
          //: A RULE PICKED FROM ITS GROUP (maquette b2) has its kind and its side: its settings alone
          (how && how.pick ? "" : field("Trigger", segH("etrig", (own ? [["keep", S.words.criteria[i][0]]] : []).concat([["breakout", long_ ? "Breakout · N-candle high" : "Breakdown · N-candle low"],
            ["ema", long_ ? "Close above EMA" : "Close below EMA"]]).concat(g.kind === "structure" ? [["b", long_ ? "Close above B" : "Close below B′"]] : [])
            .concat([["key", long_ ? "Close above a key level · automatic" : "Close below a key level · automatic"],
                     ["level", long_ ? "Close above a period level" : "Close below a period level"],
                     ["pivot", long_ ? "Close above the last pivot" : "Close below the last pivot"]]), t.kind)));
        //: NAMED, NEVER A NUMBER TO TYPE (Builder cadrage 42, § 3): a saved length outside them stays as saved
        if (t.kind === "ema") h += field("EMA", segH("en", [["20", "EMA 20"], ["50", "EMA 50"], ["200", "EMA 200"]], t.n));
        if (t.kind === "breakout") h += field(long_ ? "High" : "Low", segH("en", [["20", "20 candles"], ["55", "55 candles"]], t.n));
        //: ITS SETTINGS ONLY FOR THE CHOICE THAT NEEDS THEM: a period and a fixed level; a pivot's strength
        if (t.kind === "level") h += field("Period", segH("eper", K.cat.levels.periods.map(function (x) { return [x, x]; }), t.period)) +
          field("Level", segH("elev", FIXED.map(function (x) { return [x, {open: "Open", prev_high: "Previous high", prev_low: "Previous low", prev_mid: "Previous mid"}[x]]; }), t.level));
        //: NO WAIT COUNTED IN THE CONTRACT'S FORM (§ 3): its Setup's failure, a newer Setup, its invalidation, Dismiss
        if (compOf().ends !== "contract") h += field("Wait up to", numH("ewait", e.wait, U[g.timeframe] + " candles · " + span(e.wait || 0, g.timeframe)));
      }
      if (part === "confirmation") return '<div id="bent">' + h + "</div>";
      h += field("Order", segH("eorder", [["once", "At once"], ["limit", "Limit"]], o ? "limit" : "once"));
      if (o) {
        var ps = prices(); if (!ps.some(function (x) { return x[0] === o.price; })) o.price = ps[0][0];
        h += field("Price", segH("eprice", ps, o.price));
        if (o.price === "under_close") h += field(long_ ? "Under the close" : "Above the close", numH("epct", pct, "%"));
      }
      //: THE CAP ABOVE THE CLOSE DECIDES AN ENTRY AT ONCE; a limit's price is its rule's (independent review, 2026-10-20)
      if (!o) h += field("Max " + (long_ ? "above" : "below") + " the close", numH("emax", pctOf(e.max_over), "%"));
      //: HOW LONG A LIMIT RESTS: the plan's validity, from its placing — set with the order it bounds
      //: NO REST COUNTED IN THE CONTRACT'S FORM (§ 2): a limit is GTC, its events end it
      if (part === "order" && o && vn != null && compOf().ends !== "contract") h += field("Rests", numH("evalid", vn, U[e.kind === "trigger" ? e.timeframe : g.timeframe] + " candles"));
      return '<div id="bent">' + h + "</div>"; }
    //: ANOTHER TRIGGER STARTS FROM ITS CONVENTION (Builder cadrage 42, § 3): never the former kind's length carried over
    var NAMED_N = {ema: ["20", "50", "200"], breakout: ["20", "55"]};
    function read() { e.kind = segVal("ekind") || e.kind; e.timeframe = segVal("etf") || e.timeframe; var k0 = t.kind; t.kind = segVal("etrig") || t.kind;
      if (t.kind !== k0 && NAMED_N[t.kind] && NAMED_N[t.kind].indexOf(String(t.n)) < 0) t.n = "20";
      t.period = segVal("eper") || t.period; t.level = segVal("elev") || t.level; t.strength = segVal("estr") || t.strength;
      if (segVal("en")) t.n = segVal("en"); if (numVal("ewait")) e.wait = numVal("ewait"); if (numVal("emax")) e.max_over = shift(numVal("emax"), -2);
      var k = segVal("eorder"); if (k === "once") o = null; else if (k === "limit" && !o) o = {kind: "limit", price: prices()[0][0]};
      if (o) { o.price = segVal("eprice") || o.price; if (numVal("epct")) pct = numVal("epct"); }
      if (numVal("evalid")) vn = numVal("evalid"); }
    function again() { read(); el("bent").outerHTML = body(); wireSegs(again); }
    //: ADD TO CONFIRMATION, TWO GROUPS (maquette b2): « Close above », « Close below », each rule then its own settings
    if (adding && contractForm() && !how.pick) {
      var PICK = [["ema", "EMA", "EMA 20 · 50 · 200", "EMA 20 · 50 · 200"], ["level", "Period level", "Open, previous high, low or mid", "Open, previous high, low or mid"],
                  ["key", "Key level · automatic", "The nearest level of a longer period", "The nearest level of a longer period"],
                  ["pivot", "Last pivot", "The last swing high", "The last swing low"], ["breakout", "Breakout", "The 20- or 55-candle high", "The 20- or 55-candle low"]];
      var grp = function (d, title) { return '<div class="grp">' + title + "</div>" + PICK.map(function (x) {
        var name = d === "below" && x[0] === "breakout" ? "Breakdown" : x[1], use = d === "above" ? x[2] : x[3];
        return '<button class="pick" data-pick="' + x[0] + '" data-dir="' + d + '" data-name="' + esc((title + " " + name + " " + use).toLowerCase()) +
          '"><span class="kmid"><span class="knm">' + esc(name) + '</span><small class="kuse">' + esc(use) + '</small></span><span class="chev">›</span></button>'; }).join(""); };
      sheet("Add to Confirmation · " + U[e.timeframe], '<input class="search" id="bq" placeholder="Search" aria-label="Search">' +
        grp("above", "Close above") + grp("below", "Close below"), null);
      el("bq").oninput = function () { var v = el("bq").value.toLowerCase();
        Array.prototype.forEach.call(document.querySelectorAll("#blayer .pick"), function (p) { p.hidden = !!v && p.dataset.name.indexOf(v) < 0; }); };
      Array.prototype.forEach.call(document.querySelectorAll("#blayer .pick[data-pick]"), function (p) { p.onclick = function () {
        editEntry(want, part, {add: true, pick: p.dataset.pick, dir: p.dataset.dir}); }; });
      return; }
    sheet(adding ? "Add to Confirmation · " + U[e.timeframe] : {confirmation: "Confirmation", level: "Level", order: "Order"}[part] || "Entry", body(), [["Cancel", closeSheet], ["Done", function () { read();
      var entry = e.kind === "confirmation" ? {kind: "confirmation", max_over: e.max_over} : {kind: "trigger", timeframe: e.timeframe, wait: e.wait, max_over: e.max_over};
      if (o) entry.order = o.price === "under_close" ? {kind: "limit", price: o.price, pct: shift(pct, -2)} : {kind: "limit", price: o.price};
      var w = UW[e.timeframe], up = t.dir === "above", cmp = up ? "closes_above" : "closes_below", candle = {"1h": "1H", "4h": "4H", "Daily": "1D"}[e.timeframe];
      //: THE AUTOMATIC KEY LEVEL (Vincent, 2026-10-27): the engine chooses the reference — nothing else to name
      var lc = {b: {kind: "b"}, key: {kind: "key"}, level: {kind: "period", period: t.period, level: t.level},
                pivot: {kind: "pivot", side: up ? "high" : "low", strength: t.strength}}[t.kind];
      var c = e.kind !== "trigger" || t.kind === "keep" ? null : lc
        ? {element: "level.condition", params: Object.assign({candle: candle}, lc), comparison: cmp, values: []} : t.kind === "ema"
        ? {element: "m.close_vs_ema", params: {n: String(t.n), window: w}, comparison: cmp, values: []}
        : {element: up ? "m.breakout_high" : "m.breakdown_low", params: {n: String(t.n), window: w}, comparison: cmp, values: []};
      var rests = v0 && v0.kind === "candles" && String(vn) !== String(v0.n) ? {op: "compose", modules: {validity: {kind: "candles", n: String(vn)}}} : null;
      if (adding && c && entryOf().kind === "trigger") return confirmOp({op: "add", criterion: Object.assign(c, {role: "entry"})});
      confirmOp({op: "enter", entry: entry, criterion: c}, null, rests ? function () { opNow(rests); } : null); }, true]]);
    wireSegs(again); }
  // ---- PREVIEW: one Run, its time, outdated after a change; each market's first blocking criterion -------------------
  //: THE SAMPLE: the strategy's own list when it has one (its first ten), else the last one typed
  function coins() {
    var allow = S.doc && S.doc.selection.universe.allow;
    if (allow && allow.length) return allow.slice(0, 10).join(", ");
    try { return localStorage.getItem("oi-preview-coins") || "BTC, ETH, SOL, AVAX"; } catch (e) { return "BTC, ETH, SOL, AVAX"; } }
  function paris(ms, secs) { var o = {hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris"}; if (secs) o.second = "2-digit";
    return new Date(ms).toLocaleTimeString("en-GB", o); }
  function panel() {
    var P = S.preview, has = P && P.preview;
    //: THE VERSION THE PREVIEW READS (Playbook v15): the draft, the version in service, or the one saved
    var tag = S.draft ? "Draft" : S.running && !S.live ? "Live" : "Saved";
    var h = '<div class="bpvh"><h3>Preview</h3><span class="dir d-both" id="bpvtag">' + tag + "</span>" + (has ? '<span class="dir ' + (P.fresh ? "d-both" : "d-wait") + '" id="bpvstate">' + (P.fresh ? "" : "Outdated · ") +
      paris(P.preview.at_ms) + "</span>" : "") + '<button class="bbtn' + (has && P.fresh && !S.pvBusy ? "" : " pri") + (S.pvBusy ? " busy" : "") + '" id="brun"' +
      (S.pvBusy ? " disabled aria-busy=\"true\"" : "") + ">" + (S.pvBusy ? '<span class="spin" aria-hidden="true"></span>Running…' : "Run") + "</button>" +
      '<button class="bbtn" id="bpvclose" aria-label="Close the preview">×</button></div>' +
      //: THE FIELD HEADS THE ROWS (consolidated review of v15): the markets of the preview shown, until a list is typed
      '<input id="bcoins" class="search" aria-label="Markets" value="' + esc(S.coinsTyped && el("bcoins") ? el("bcoins").value :
        has && (P.preview.coins || []).length ? P.preview.coins.join(", ") : coins()) + '">';
    if (has) (P.preview.result.instruments || []).forEach(function (r, i) {
      if (r.armed) { h += armedRow(r, i); return; }
      var st = r.selected ? "pass" : r.incomplete ? "incomplete" : r.verdicts.some(function (v) { return v.state === "fail"; }) ? "fail" : "undecidable";
      var bad = r.verdicts.filter(function (v) { return v.state !== "pass" && v.state !== "off"; });
      var first = bad[0] ? bad[0].label + (bad[0].reason ? " · " + bad[0].reason : bad[0].state === "not_computed" ? " · not computed" : "") : "";
      h += '<div class="bres" data-coin="' + esc(r.coin) + '" data-ri="' + i + '"><div class="brh"><b>' + esc(r.coin) + '</b><span class="' + st + '">' +
        {pass: "Pass", fail: "Fail", undecidable: "Unknown", incomplete: "Incomplete"}[st] + "</span></div>" + (first ? "<small>" + esc(first) + "</small>" : "") + "</div>"; });
    el("bpv").innerHTML = h;
    el("bpv").classList.toggle("busy", !!S.pvBusy);
    if (S.pvFlash) { S.pvFlash = false; el("bpv").classList.add("flash"); setTimeout(function () { el("bpv").classList.remove("flash"); }, 1300); }
    el("brun").onclick = run;
    el("bcoins").oninput = function () { S.coinsTyped = true; };
    el("bpvclose").onclick = function () { el("bpv").classList.remove("open"); };
    //: every reason of a market, short, on a tap — never hidden
    Array.prototype.forEach.call(el("bpv").querySelectorAll(".bres"), function (b) { b.onclick = function () {
      var r = P.preview.result.instruments[+b.dataset.ri], bad = r.verdicts.filter(function (v) { return v.state !== "pass" && v.state !== "off"; });
      sheet(r.coin, bad.length ? '<ul class="why">' + bad.map(function (v) { return "<li><b>" + esc(v.label) + "</b> " + esc(v.reason || v.state.replace("_", " ")) + "</li>"; }).join("") + "</ul>"
        : '<ul class="why"><li>Pass</li></ul>', null); }; });
    el("bsheetlbl").textContent = S.pvBusy ? "Preview · Running…" : has ? "Preview · " + paris(P.preview.at_ms) + (P.fresh ? "" : " · outdated") : "Preview";
  }
  //: A MARKET OF A VERSION ON ITS UNITS' CLOSES (the validated boards): Entry, Waiting or Not selected, its
  //: configuration on one line, what its entry read — or its plan's figures — on the next
  function utc(ms) { return new Date(ms).toLocaleString("en-GB", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
    timeZone: "UTC"}).replace(",", "") + " UTC"; }
  function armedRow(r, i) {
    var a = r.armed, comp = compOf(), g = a.configuration, long_ = comp.direction === "long";
    //: ITS TRIGGER CLOSED, ANOTHER RULE HOLDS IT BACK (a market's volume…): « Not selected », as a market Context refuses
    var held = a.state === "waiting" && a.entry && a.entry.length && a.entry[0].state === "pass" && a.reasons.length;
    var lab = held ? ["fail", "Not selected"] : {entry: ["pass", "Entry"], waiting: ["waiting", "Waiting"], none: ["fail", "Not selected"], invalidated: ["fail", "Invalidated"],
               undecidable: ["undecidable", "Unknown"]}[a.state];
    var one = g ? "Setup · " + U[g.timeframe] + " · " + setupWords().join(" + ") + " · confirmed " + utc(g.confirmed_ms) +
      (a.state === "waiting" && a.candles_left ? " · expires in " + span(a.candles_left, g.timeframe) : "") : (a.reasons[0] || "");
    var two = "";
    if (a.state === "entry" && r.plan_rows) { var by = {}; r.plan_rows.forEach(function (x) { by[x[0]] = x[1]; });
      //: A LIMIT'S PRICE, OR AT ONCE THE WORST ALLOWED ONE: the price the RR is read at — never « undefined »
      var w = by.Limit || by["Maximum buy price"] || by["Minimum sell price"];
      two = [w && (by.Limit ? "limit " : long_ ? "max buy " : "min sell ") + w, by.Stop && "stop " + by.Stop, by.Target && "Target " + by.Target,
             by["Risk-reward"] && "RR " + by["Risk-reward"].replace(" R", "") + " at the limit " + w,
             //: what the Trade card says, said here too: a plan the trader would refuse is not read as an entry to take
             by.Execution && by.Execution !== "Within the trader's limits today" && "not executable"].filter(Boolean).join(" · ") ||
            (by["No plan"] !== undefined ? r.plan_rows[0][2] : ""); }
    //: THE TRIGGER IN A TRADER'S WORDS (consolidated review of v15): the close it needs and the level's price and name, or
    //: the close that made it — never « pass », never the engine's reason as it is written
    else if (a.entry && a.entry.length && comp.entry.kind === "trigger") { var v = a.entry[0], side = long_ ? "above " : "under ";
      var lv = function (x) { var m = /(?:next )?(\w+) · ([^·]+?) (-?[\d.]+)$/.exec(x || ""); return m ? m[3] + " (" + m[1] + " " + m[2].toLowerCase() + ")" :
        /^-?[\d.]+$/.test(x || "") ? x : null; };
      var at = lv(v.value) || lv(v.reason), u = U[comp.entry.timeframe];
      //: the reason in the settings' own words: « 24h volume ≤ $5M », never broken across two lines
      var hold = held ? " · " + a.reasons[0].replace(/^[\w.]+: /, "").replace(/(\d+) h\b/g, "$1h").replace(/\$(\d+(?:\.\d+)?) ([KMB])\b/g, "$$$1$2") : "";
      two = !at ? (v.state === "pass" ? u + " closed " + a.entry_close + " · " + triggerWords(comp) : "Waits for " + u + " · " + triggerWords(comp) +
        " · last " + a.entry_close) : v.state === "pass" ? u + " closed " + a.entry_close + " " + side + at
        : "Waits for a " + u + " close " + side + at + " · last " + a.entry_close; two += hold; }
    else if (a.state === "waiting" && a.reasons[0]) two = a.reasons[0];
    else if (a.state !== "none" && g && a.reasons[0]) two = a.reasons[0];
    return '<div class="bres" data-coin="' + esc(r.coin) + '" data-ri="' + i + '"><div class="brh"><b>' + esc(r.coin) + '</b><span class="' + lab[0] + '">' + lab[1] +
      "</span></div><small>" + esc(one) + "</small>" + (two ? "<small>" + esc(two) + "</small>" : "") + "</div>"; }
  function loadPreview() { return fetch(api + "/preview").then(function (r) { return r.json(); }).then(function (j) { S.preview = j; top(); panel(); trade(); }); }
  function run() {
    var list = el("bcoins").value.split(/[\s,]+/).filter(Boolean);
    try { localStorage.setItem("oi-preview-coins", list.join(", ")); } catch (e) {}
    //: RUNNING IS SEEN (Vincent, 2026-10-09: « on ne sait pas ce qu'il se passe »): the button turns, the old results fade
    S.pvBusy = true; panel(); status("Running · " + list.length + " markets");
    var body = {id: K.id, coins: list}; if (S.draft) { body.draft = true; } else { body.version = S.doc.version; }
    var done = function (r) { S.pvBusy = false;
      if (!r || r[0] !== 200) { panel(); return status("Not run: " + ((r && r[1].say) || "the strategy editor did not answer"), true); }
      S.pvFlash = true; status("Preview · " + paris(Date.now(), true) + " · " + list.length + " markets"); loadPreview(); };
    fetch("/api/strategies/preview", {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"}, body: JSON.stringify(body)})
      .then(function (r) { return r.json().then(function (j) { return [r.status, j]; }); }).then(done, function () { done(null); });
  }
  //: THE HEADER PINNED UNDER THE SITE'S OWN STICKY BAR, never behind it (consolidated review of v15: its controls half hidden
  //: once scrolled); the rail, the preview and the scroll padding under both
  function pin() { var t = document.querySelector(".top"), st = t && getComputedStyle(t).position === "sticky" ? t.offsetHeight : 0;
    document.documentElement.style.setProperty("--st", st + "px");
    document.documentElement.style.setProperty("--bh", st + document.querySelector(".btop").offsetHeight + "px"); }
  window.addEventListener("resize", pin);
  //: WHAT THE OBSERVED VERSION PRODUCED since its observation started: read, never acted on
  function observedList() {
    if (!S.observed) return;
    fetch(api + "/observed", {cache: "no-store"}).then(function (r) { return r.json(); }).then(function (j) {
      //: BY MARKET (UX-1, Vincent 2026-10-14): one card a market, its newest line first; the markets by their newest line
      var gs = j.markets || [], h = '<div class="bst"><span class="dir d-obs">Since ' + esc(day(Date.parse(j.observed.since))) + "</span></div>";
      h += gs.length ? '<div class="klist">' + gs.map(function (g) {
        return '<div class="kcard obsr"><div class="kmid"><div class="knm">' + esc(g.instrument) + "</div>" + g.records.map(function (r) {
          var plan = r.kind === "plan", side = plan ? '<span class="dir ' + (r.direction === "short" ? "d-short" : "d-long") + '">' +
            (r.direction === "short" ? "Short" : "Long") + "</span>" : '<span class="dir d-both">No plan</span>';
          return '<div class="obsl"><div class="kmid"><div class="kval">' + side + (plan ? " " + esc(["Entry " + r.entry, "Stop " + r.stop, "Target " + r.target].join(" · ")) : "") +
            "</div>" + r.reasons.map(function (x) { return '<div class="ksub">' + esc(x) + "</div>"; }).join("") +
            '</div><span class="kstate off">' + esc(day(Date.parse(r.close))) + "</span></div>"; }).join("") + "</div></div>"; }).join("") + "</div>"
        : '<div class="bempty">Nothing yet</div>';
      el("bobs").innerHTML = h; }); }
  function day(ms) { return new Date(ms).toLocaleString("en-GB", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris"}).replace(",", ""); }
  function render() { top(); nav(); rules(); universe(); risk(); trade(); planCard(); observedList(); loadPreview(); }
  //: THE PLAN ON A MARKET ONLY WHEN THERE IS ONE TO SHOW (Playbook v15): its chart, or a state its header says
  //: (incomplete, not executable) — never an empty card nor « No preview » under the rows
  function planCard() { var t = el("btrade"); if (t) t.hidden = !el("bchart") && !t.querySelector(".inc, #bcompose"); }
  //: ARCHIVE AND RESTORE (§8.1): never erased; the strategy in service is refused by the editor
  el("barchive").onclick = function () {
    var verb = S.archived ? "restore" : "archive";
    fetch(api + "/" + verb, {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"}, body: "{}"})
      .then(function (r) { return r.json().then(function (j) { return [r.status, j]; }); }).then(function (r) {
        if (r[0] !== 200) return refuse(r[1].say || "nothing written.");
        S.archived = verb === "archive"; status(S.archived ? "Archived: out of the list, its versions and pages kept." : "Restored to the list."); top(); }); };
  el("bsheet").onclick = function () { el("bpv").classList.toggle("open"); };
  function saveNow() { post("save").then(function (r) {
    if (r[0] !== 200) return refuse(r[1].say);
    status("Saved · " + paris(Date.now(), true)); fetch(api + "/draft").then(function (x) { return x.json(); }).then(function (j) { take(j, false); render(); }); }); }
  //: SAVE ADOPTS A CONVERSION: its behaviour said again before the version is written (Playbook v15 review)
  el("bsave").onclick = function () {
    if (!(S.converts || []).length) return saveNow();
    sheet("Save", convertList(S.converts), [["Cancel", closeSheet], ["Save", function () { closeSheet(); saveNow(); }, true]]); };
  el("bmore").onclick = function (ev) { ev.stopPropagation(); el("bmenu").hidden = !el("bmenu").hidden; };
  document.addEventListener("click", function () { el("bmenu").hidden = true; });
  el("bobserve").onclick = function () {
    var on = !!S.observed, verb = on ? "unobserve" : "observe", t = on ? "Stop observing" : "Observe";
    sheet(t, '<div class="bsum">' + el("bsummary").innerHTML + "</div>", [["Cancel", closeSheet], [t, function () {
      post(verb).then(function (r) {
        if (r[0] !== 200) return status((on ? "Still observed: " : "Not observed: ") + (r[1].say || "nothing written"), true);
        closeSheet(); take(r[1], !!r[1].draft); render(); status((on ? "Inactive · " : "Observed · ") + paris(Date.now(), true)); }); }, true]]); };
  el("bdiscard").onclick = function () { post("discard").then(function () { location.reload(); }); };
  //: RENAME FROM THE ⋯ MENU (Builder lot A, 2026-11-01): the name's own sheet
  el("brename").onclick = function () { el("bmenu").hidden = true; el("bname").click(); };
  fetch(api + "/draft").then(function (r) { return r.json(); }).then(function (j) {
    if (!j.words) return say(j.say || "The strategy editor is not running.");
    take(j, !!j.draft); render();
    if (EMBED) el("bact").click();
  }).catch(function () { say("The strategy editor is not running."); });
})();
"""
#: What a strategy would produce once activated — choosing one activates nothing.
OUTPUTS = [["watch", "Watchlist", "The markets that pass appear in Markets under this strategy. No order, no notification.", False],
           ["plan:4h-structure-long", "Trade plan", "For a market that passes: entry, stop and Target computed under the risk "
            "below, sent to Telegram for your approval.", False],
           ["alert", "Alert", "A message when the strategy fires. Not available yet — no runtime sends it.", True]]


#: The marker the site's script reads: this page is not reloaded every minute.
STILL = '<i data-still hidden></i>'

def builder_page(ident: str, name: str) -> str:
    """The builder of strategy `ident` (or, with an empty id, of the one named in the address)."""
    from openinterests.ideas.strategies import levels as lv
    k = {"id": ident, "cat": catalogue.payload(), "cmp": edit_page.CMP, "names": lv.NAMES, "outputs": OUTPUTS,
         "risk": [list(f) for f in edit_page.RISK]}
    from openinterests.app import trade_view
    #: THE TRADE PAGE'S OWN BLOCK STYLE (#746), aligned on the Builder's column
    body = (pages.CSS + CSS + EMBED_CSS + "<style>" + trade_view.CSS + "#btrade .v6 .tb,#btrade .v6 .sec{margin-left:0;margin-right:0}</style>" + '<div class="btop"><div class="brow">'
            f'<a class="backbtn" href="watchlist/library/" aria-label="Back">{market.BACK}</a><div class="btitlebox"><h1 id="bname">{h(name)}</h1><div class="bst" id="bstates"></div></div>'
            '<button class="bbtn pri" id="bsave">Save</button>'
            '<button class="bbtn" id="bmore" aria-label="More actions">⋯</button></div>'
            '<p class="bstatus" id="bstatus" role="status" aria-live="polite"></p>'
            '<div class="bmenu" id="bmenu" hidden><button id="brename">Rename</button><button id="bdiscard">Discard changes</button>'
            ''
            '<button id="bobserve">Observe</button><button id="barchive">Archive</button></div></div>'
            #: NO TILES (Vincent, 2026-10-27): the sections say it; the four values stay for the Activate and Observe sheets
            '<div class="bsum" id="bsummary" hidden></div>'
            '<div id="bschemawrap"></div><nav class="btabs" id="btabs"></nav><div class="bbody"><nav class="brail" id="brail"></nav><main class="bmain">'
            '<p class="say" id="bsay"></p>'
            '<section id="s-rules"><div id="bcrit"></div></section>'

            '<section id="s-observed" hidden><h2>Observed</h2><div id="bobs"></div></section>'
            '</main><aside class="bpv" id="bpv"></aside></div>'
            '<div id="blayer"></div><button class="bsheetbtn" id="bsheet"><span id="bsheetlbl">Preview</span><span>⌃</span></button>'
            f'<script type="application/json" id="oicat">{json.dumps(k).replace("</", "<\\/")}</script>'
            f'<script src="{chart.LIBRARY_FILE}"></script><script>{SCRIPT}</script>')
    return ui.shell(f"{name} · builder", "Portfolio", STILL + body, tabs=False)

