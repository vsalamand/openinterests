// TradingView's ta.ema at free periods, run by PineTS on the candles given (Strategy
// Builder v3 mandate §4.2). Run by scripts/strategies/pine_ema_free.py.
import { PineTS } from 'pinets';
import fs from 'fs';
const src = JSON.parse(fs.readFileSync(process.argv[2]));
const out = {};
for (const [key, rows] of Object.entries(src)) {
  const candles = rows.map(r => ({ openTime: r[0], open: +r[1], high: +r[2], low: +r[3], close: +r[4], volume: +r[5] }));
  const { plots } = await new PineTS(candles).run(`
//@version=6
indicator("ema_free")
plot(ta.ema(close, 7), "ema7")
plot(ta.ema(close, 34), "ema34")
`);
  const last = name => { const d = plots[name].data; return d[d.length - 1].value; };
  out[key] = { ema7: last("ema7"), ema34: last("ema34"), candles: rows.length };
}
fs.writeFileSync(process.argv[3], JSON.stringify(out));
