/* THE RULE AND THE OUTCOME ENGINE, in the page — a port of the product's
   Range Reclaim family (Git, v1) and of its outcome engine, run on the real
   BTC hours embedded above. PRODUCT's choices reproduce the product's
   replay exactly; every other choice is a variant of this prototype. */
const fmt = x => Math.round(x).toLocaleString("en-US");
const H = 3600, B4 = 4 * H, DAY = 86400;
const C = new Map(CANDLES.map(r => [r[0], r]));           // t -> [t,o,h,l,c,v]
const FUND = new Map(FUNDING.map(r => [r[0], r[1]]));
const FIRST = CANDLES[0][0], LAST = CANDLES[CANDLES.length - 1][0];
const ENTRY_SLIP = 0.0004, STOP_SLIP = 0.001, RISK = 10, FEE = 0.00045;
const px = x => Math.round(x * 100) / 100, usd = x => Math.round(x * 1e4) / 1e4;
const size = x => Math.floor(x * 1e5 + 1e-9) / 1e5, rOf = n => Math.round(n / RISK * 1e4) / 1e4;

/* THE PRODUCT'S RANGE RECLAIM v1: yesterday's range judged on 4-hour candles. */
const PRODUCT = {ref: "day", tf: 4, firstOnly: true, depth: 1, buffer: 0.1, stopRange: "1-5",
                 target: "other", minRatio: 1.5, invalidation: "close", hours: 48};
/* THE QUANT'S FIRST PROPOSAL (Vincent, 2026-09-28): a failed auction at the
   previous day's range is judged on 1-hour candles; 4-hour candles fit the
   previous week's range. */
const DEF = {...PRODUCT, tf: 1, stopRange: "0.3-3"};

function block(start) {
  const hs = [0, 1, 2, 3].map(k => C.get(start + k * H));
  if (hs.some(x => !x)) return null;
  return [hs[0][1], Math.max(...hs.map(x => x[2])), Math.min(...hs.map(x => x[3])), hs[3][4]];
}
function atr4(T) {
  const bl = []; for (let k = 15; k >= 1; k--) bl.push(block(T - B4 * k));
  if (bl.some(b => !b)) return null;
  let s = 0; for (let k = 1; k < bl.length; k++) { const [, h, l] = bl[k], pc = bl[k - 1][3];
    s += Math.max(h - l, Math.abs(h - pc), Math.abs(l - pc)); }
  return s / 14;
}
function atr1(T) {
  const cs = []; for (let k = 15; k >= 1; k--) cs.push(C.get(T - H * k));
  if (cs.some(c => !c)) return null;
  let s = 0; for (let k = 1; k < cs.length; k++) { const [, , h, l] = cs[k], pc = cs[k - 1][4];
    s += Math.max(h - l, Math.abs(h - pc), Math.abs(l - pc)); }
  return s / 14;
}
/* A PERIOD'S VALUE, ESTIMATED from its hourly candles: each candle's volume
   spread evenly over its range in 50 $ bins; the heaviest bin is the centre,
   and the value area holds 70 % of the volume around it. */
const VCACHE = new Map();
function value(start, n = 24) {
  const ck = start + ":" + n; if (VCACHE.has(ck)) return VCACHE.get(ck);
  const bins = new Map(); let ok = true;
  for (let k = 0; k < n; k++) { const c = C.get(start + k * H); if (!c) { ok = false; break; }
    const lo = Math.floor(c[3] / 50), hi = Math.floor(c[2] / 50), m = hi - lo + 1;
    for (let b = lo; b <= hi; b++) bins.set(b, (bins.get(b) || 0) + c[5] / m); }
  let out = null;
  if (ok) {
    let poc = null; for (const [b, v] of bins) if (poc === null || v > bins.get(poc) || (v === bins.get(poc) && b < poc)) poc = b;
    const tot = [...bins.values()].reduce((a, b) => a + b, 0); let inside = bins.get(poc), a = poc, z = poc;
    while (inside < 0.7 * tot) { const up = bins.get(z + 1) || 0, dn = bins.get(a - 1) || 0;
      if (up >= dn) { z++; inside += up; } else { a--; inside += dn; } }
    out = {poc: (poc + 0.5) * 50, val: a * 50, vah: (z + 1) * 50};
  }
  VCACHE.set(ck, out); return out;
}

const WHY = {missing: "a candle needed by the rule is missing", no_attempt: "no attempt beyond the watched levels",
  both: "it traded beyond both levels", accepted: "it closed beyond the level: the market accepted the price",
  accepted_earlier: "an earlier hourly close was already beyond the level",
  not_first: "that side was already attempted earlier", too_deep: "the attempt went deeper than allowed",
  stop_range: "the stop distance is outside the allowed range", target_side: "the market target is not on the trade's side",
  ratio: "the market target does not pay enough for the risk"};
const weekStart = t => t - t % DAY - ((Math.floor(t / DAY) + 3) % 7) * DAY;   // Monday 00:00 UTC
const refName = {day: "yesterday's high / low", week: "last week's high / low", dayValue: "yesterday's value area edges (est.)"};
const periodWord = ch => ch.ref === "week" ? "this week" : "today";

/* One decision at a boundary T of its timeframe, on candles closed at T
   only. Returns the verdict and the trace of its conditions, in order, with
   the values seen. With PRODUCT's choices it is the product's family. */
function decide(T, ch) {
  const tr = [], out = (status, why, extra = {}) => ({T, status, why, text: WHY[why], trace: tr, ...extra});
  const TF = ch.tf * H, debut = T - TF;
  const one = C.get(T - H), judged = ch.tf === 4 ? block(debut) : (one ? one.slice(1, 5) : null);
  const pStart = ch.ref === "week" ? weekStart(debut) : debut - debut % DAY;
  const prevStart = ch.ref === "week" ? pStart - 7 * DAY : pStart - DAY, n = ch.ref === "week" ? 168 : 24;
  const prev = []; for (let k = 0; k < n; k++) prev.push(C.get(prevStart + k * H));
  if (!judged || prev.some(x => !x)) { tr.push({k: null, label: "The candles it needs are there", seen: "missing", pass: false}); return out("silent", "missing"); }
  let hi = Math.max(...prev.map(x => x[2])), lo = Math.min(...prev.map(x => x[3]));
  const v = value(prevStart, n);
  if (ch.ref === "dayValue") { if (!v) return out("silent", "missing"); hi = v.vah; lo = v.val; }
  const [o, h, l, c] = judged, below = l < lo, above = h > hi, base = {hi, lo, prevStart, pStart};
  tr.push({k: "ref", label: `Watched: ${refName[ch.ref]}, on ${ch.tf}-hour candles`, seen: `${fmt(hi)} / ${fmt(lo)}`, pass: true});
  if (!(below || above)) { tr.push({k: "ref", label: "Traded beyond one of them", seen: `high ${fmt(h)}, low ${fmt(l)}`, pass: false}); return out("silent", "no_attempt", base); }
  if (below && above) { tr.push({k: "ref", label: "Traded beyond one side only", seen: "both sides", pass: false}); return out("silent", "both", base); }
  const side = below ? 1 : -1, level = below ? lo : hi, extreme = below ? l : h;
  Object.assign(base, {side, level});
  tr.push({k: "ref", label: `Traded beyond ${below ? "the low" : "the high"}`, seen: `${below ? "low" : "high"} ${fmt(extreme)} vs ${fmt(level)}`, pass: true});
  const beyond = x => side === 1 ? x < level : x > level;
  if (beyond(c)) { tr.push({k: "tf", label: "Closed back inside: the attempt failed", seen: `close ${fmt(c)}`, pass: false}); return out("silent", "accepted", base); }
  tr.push({k: "tf", label: "Closed back inside: the attempt failed", seen: `close ${fmt(c)}`, pass: true});
  const avant = []; for (let t = pStart; t < debut; t += H) avant.push(C.get(t));
  if (avant.some(x => !x)) return out("silent", "missing");
  const closeBeyond = avant.some(x => beyond(x[4]));
  tr.push({k: null, label: `No earlier hourly close ${periodWord(ch)} beyond it`, seen: avant.length ? `${avant.length} earlier candle(s)` : "first candles", pass: !closeBeyond});
  if (closeBeyond) return out("silent", "accepted_earlier", base);
  const earlier = avant.some(x => side === 1 ? x[3] < level : x[2] > level);
  if (ch.firstOnly) { tr.push({k: "firstOnly", label: `First attempt on that side ${periodWord(ch)}`, seen: earlier ? "an earlier attempt" : "yes", pass: !earlier});
    if (earlier) return out("silent", "not_first", base); }
  const atr = ch.tf === 4 ? atr4(T) : atr1(T); if (atr === null) return out("silent", "missing");
  const depth = Math.abs(level - extreme);
  tr.push({k: "depth", label: `Attempt no deeper than ${ch.depth} ATR (14, ${ch.tf}h)`, seen: `${fmt(depth)} vs ${fmt(ch.depth * atr)}`, pass: depth <= ch.depth * atr});
  if (depth > ch.depth * atr) return out("silent", "too_deep", {...base, atr});
  const [sMin, sMax] = ch.stopRange.split("-").map(Number);
  const stop = extreme - side * ch.buffer * atr, entry = px(c * (1 + side * ENTRY_SLIP)), riskPct = Math.abs(entry - stop) / entry * 100;
  tr.push({k: "stopRange", label: `Stop ${ch.buffer} ATR beyond the attempt, ${sMin}–${sMax} % away`, seen: `${fmt(stop)} · ${riskPct.toFixed(2)} %`, pass: riskPct >= sMin && riskPct <= sMax});
  if (riskPct < sMin || riskPct > sMax) return out("silent", "stop_range", {...base, atr});
  let target, targetName;
  if (ch.target === "poc") { if (!v) return out("silent", "missing"); target = v.poc; targetName = `${ch.ref === "week" ? "last week's" : "yesterday's"} value centre (est.)`; }
  else { target = side === 1 ? hi : lo; targetName = "the other side of the watched range"; }
  const ratio = (target - entry) * (target >= stop ? 1 : -1) / Math.abs(entry - stop);
  const onSide = (target - entry) * side > 0;
  tr.push({k: "target", label: `Market target: ${targetName}`, seen: fmt(target), pass: onSide});
  if (!onSide) return out("silent", "target_side", {...base, atr, target});
  tr.push({k: "minRatio", label: `Target pays at least ${ch.minRatio}× the risk`, seen: `${ratio.toFixed(2)}×`, pass: ratio >= ch.minRatio});
  if (ratio < ch.minRatio) return out("silent", "ratio", {...base, atr, target, ratio, entry, stop});
  const plan = {side, close_ref: c, stop, target, level, entry, ratio, time_stop: T + ch.hours * H,
                invalidation: ch.invalidation, riskPct};
  return out("setup", null, {...base, atr, target, ratio, entry, stop, plan, extreme});
}

/* The product's outcome engine for a plan in levels, from the setup close. */
function simulate(T, plan, horizon) {
  const side = plan.side, fill = px(plan.close_ref * (1 + side * ENTRY_SLIP)), stop = px(plan.stop), tgt = px(plan.target);
  const qty = size(RISK / Math.abs(fill - stop)), notional = usd(qty * fill);
  let t = T, exit = null, kind = null, at = null, decision = null;
  while (t + H <= horizon) {
    const k = C.get(t); if (!k) break; const [, , h, l, cl] = k;
    if (side === 1 ? l <= stop : h >= stop) { exit = px(stop * (1 - side * STOP_SLIP)); kind = "stop"; at = t + H; break; }
    if (side === 1 ? h >= tgt : l <= tgt) { exit = tgt; kind = "target"; at = t + H; break; }
    const crossed = plan.invalidation === "close" && (side === 1 ? cl < plan.level : cl > plan.level);
    if (crossed || t + H >= plan.time_stop) { decision = t + H; kind = crossed ? "invalidation" : "time limit"; }
    if (decision !== null && t + H === decision) { const nx = C.get(decision); if (!nx) break;
      exit = px(nx[1] * (1 - side * ENTRY_SLIP)); at = decision; break; }
    t += H;
  }
  if (exit === null) return {status: "open", side, fill, stop, target: tgt, qty, notional};
  let fund = 0; for (let x = T - T % H + H; x <= at; x += H) if (FUND.has(x)) fund += side * FUND.get(x) * notional;
  fund = usd(fund);
  const gross = usd(side * (exit - fill) * qty), fees = usd(FEE * notional + FEE * exit * qty), net = usd(gross - fees - fund);
  return {status: "closed", side, fill, stop, target: tgt, qty, notional, exit, kind, at, gross, fees, funding: fund, net, r: rOf(net)};
}

/* The replay: every decision of its timeframe, one position at a time. */
const RCACHE = new Map();
function replay(ch) {
  const key = JSON.stringify(ch); if (RCACHE.has(key)) return RCACHE.get(key);
  const horizon = LAST + H, decisions = new Map(), trades = [], TF = ch.tf * H;
  let T = FIRST + H; T += (TF - T % TF) % TF; let free = null;
  for (; T <= horizon; T += TF) {
    const d = decide(T, ch); decisions.set(T, d);
    if (d.status === "setup" && (free === null || T >= free)) {
      const s = simulate(T, d.plan, horizon); trades.push({T, d, s});
      free = s.status === "closed" ? s.at : Infinity;
    }
  }
  const closed = trades.filter(x => x.s.status === "closed");
  let cum = 0, peak = 0, dd = 0; for (const x of closed) { cum += x.s.r; peak = Math.max(peak, cum); dd = Math.max(dd, peak - cum); }
  const res = {trades, closed: closed.length, wins: closed.filter(x => x.s.net > 0).length,
               net: Math.round(cum * 100) / 100, dd: Math.round(dd * 100) / 100, decisions};
  RCACHE.set(key, res); return res;
}
