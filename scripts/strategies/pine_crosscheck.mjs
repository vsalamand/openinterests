// TradingView's ta.rsi, ta.ema and ta.dmi run by PineTS on the candles given — the
// independent implementation the builder's candle indicators are checked against
// (Strategy Builder v2 mandate §7.2). Run by scripts/strategies/pine_crosscheck.py.
import { PineTS } from 'pinets';
import fs from 'fs';
const src = JSON.parse(fs.readFileSync(process.argv[2]));
const out = {};
for (const [key, rows] of Object.entries(src)) {
  const candles = rows.map(r => ({ openTime: r[0], open: +r[1], high: +r[2], low: +r[3], close: +r[4], volume: +r[5] }));
  const { plots } = await new PineTS(candles).run(`
//@version=6
indicator("crosscheck")
[dp, dm, adx] = ta.dmi(14, 14)
plot(ta.rsi(close, 14), "rsi")
plot(ta.ema(close, 21), "ema21")
plot(ta.ema(close, 50), "ema50")
plot(ta.ema(close, 200), "ema200")
plot(adx, "adx")
`);
  const last = name => { const d = plots[name].data; return d[d.length - 1].value; };
  out[key] = { rsi: last("rsi"), ema21: last("ema21"), ema50: last("ema50"), ema200: last("ema200"), adx: last("adx") };
}
fs.writeFileSync(process.argv[3], JSON.stringify(out));
