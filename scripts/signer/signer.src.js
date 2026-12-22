// THE SIGNER (trading plan, lot L1; beta Mainnet mandate rev. 3 §5) — source of src/openinterests/orders/signer/signer.js,
// bundled once by build.sh. It runs on its own origin (OI_SIGNER_ORIGIN), in an invisible iframe of our pages, and keeps
// each account's agent keys, by network, in ITS OWN localStorage, under a mark of both (the network named, the account's
// SHA-256 truncated — security review 2026-11-18, M1: a Testnet « renew » never replaces a Mainnet key), never the address.
// No message returns the key. Four messages, from the app's origin only (any other: silence):
//   address {account, agent}   `agent` if this browser holds its key for the account, else null; no `agent` named, the
//                              last key made — never a key made
//   renew {account}            at « Enable trading »: a NEW key for the account BESIDE those held — the one in use stays
//                              until our server records the new one as the account's agent (`held`); its address
//                              REGISTERED WITH OUR SERVER BY THIS ORIGIN ITSELF, with the session's cookie (security
//                              review 2026-11-18, I3: never carried by the page, which could swap in its own) — then
//                              told to the page (trading plan rev. 2 §3: the approval replaces the former agent under
//                              the same name — an agent's address is never approved again once replaced)
//   sign {account, prep, shown} fetches THE ACTION OUR SERVER PREPARED under `prep` (given once, 30 s, the live
//                              session's, its checks passed), checks it, computes its hash itself and signs with the
//                              key of THE AGENT OUR SERVER NAMES in it: {r, s, v}
//   erase {account}            at « Disable trading » (lot L6), once the agent is replaced: this browser's keys forgotten
// What it signs, nothing else: an order, a cancel, a modify, a leverage, a noop (Hyperliquid's « Invalidate Pending
// Nonce »: the nonce of an exit whose outcome is unknown marked used, `orders/relay.py` `_settle`) — of exactly the shape built by
// `orders/actions.py`, on a perpetual market — Hyperliquid's own or a builder dex's (HIP-3) — never spot (M2); for this
// account and its agent; on the network it is served for; expiring at most 30 s after ITS OWN clock, with a nonce of
// now. WHAT `shown` PROVES (security review 2026-11-18, I2): the market, side, size, prices and reduce-only of the action
// fetched are those our server summarised to the page when it prepared it — a substitution of the action between its
// preparation and its signature is refused; it is NOT a comparison with figures the page computed from its ticket, and
// a script in the page, which writes `shown` too, is bounded by what our server accepts to prepare, not by this check.
import { secp256k1 } from "@noble/curves/secp256k1.js";
import { keccak_256 } from "@noble/hashes/sha3.js";
import { sha256 } from "@noble/hashes/sha2.js";
import { bytesToHex, hexToBytes, concatBytes, utf8ToBytes } from "@noble/hashes/utils.js";
import { encode } from "@msgpack/msgpack";

const APP = document.documentElement.dataset.app;              // written by our server, never by a page
const MAINNET = document.documentElement.dataset.mainnet === "true";
const MAX_LIFE_MS = 30000, NONCE_SLACK_MS = 60000, KEPT_MS = 3600000;
const ADDRESS = /^0x[0-9a-f]{40}$/, ID = /^[0-9a-f]{32}$/;

const NETWORK = MAINNET ? "mainnet" : "testnet";
const slot = (account) => "oi.agent." + NETWORK + "." + bytesToHex(sha256(utf8ToBytes(account))).slice(0, 16);
// THE KEYS HELD FOR THE ACCOUNT, OLDEST FIRST (2026-12-22: « Renew » wrote the new key over the one in use, lost if the
// wallet, our server or Hyperliquid then refused): each in a slot of its own, `<slot>.<when made>.<its address, cut>` —
// written once, never over another, so two tabs never lose each other's. THE PLAIN SLOT, the only one the
// releases before that day read: a key made then, or a copy of the last one that signed (`keep`).
// WHICH ONE SIGNS IS NEVER DECIDED HERE NOR BY THE PAGE: the agent our server records — approved by the main wallet and
// accepted by Hyperliquid — named in each action it prepares (`sign`). A key never approved can do nothing
const names = (account) => Object.keys(localStorage).filter((k) => k === slot(account) || k.startsWith(slot(account) + "."));
function held(account) {
  const mark = slot(account);
  return names(account)
    .map((name) => ({ name, born: Number(name.slice(mark.length + 1).split(".")[0]), hex: localStorage.getItem(name) }))
    .filter((k, i, all) => k.hex && (k.name !== mark || !all.some((x) => x !== k && x.hex === k.hex)))
    .map((k) => ({ ...k, sk: hexToBytes(k.hex), agent: addressOf(hexToBytes(k.hex)) }))
    .sort((a, b) => a.born - b.born);
}
function renew(account) {
  const sk = secp256k1.utils.randomSecretKey(), last = held(account).pop();
  const born = Math.max(Date.now(), last ? last.born + 1 : 0);
  localStorage.setItem([slot(account), born, addressOf(sk).slice(2, 10)].join("."), bytesToHex(sk));
  return sk;
}
// THE KEY THAT SIGNS, NAMED BY OUR SERVER, COPIED IN THE PLAIN SLOT: a release put back finds it there. THE KEYS MADE
// BEFORE IT ARE FORGOTTEN — Hyperliquid replaced the agent before it, never approved again — but one less than an hour
// old kept in its own slot, its approval perhaps under way in another tab (ten minutes at most, `relay.py`)
function keep(account, used) {
  if (localStorage.getItem(slot(account)) !== used.hex) localStorage.setItem(slot(account), used.hex);
  for (const k of held(account)) if (k.born < used.born && k.born < Date.now() - KEPT_MS) localStorage.removeItem(k.name);
}
const addressOf = (sk) => "0x" + bytesToHex(keccak_256(secp256k1.getPublicKey(sk, false).slice(1)).slice(-20));
// « ENABLE TRADING »: a new key, its address registered by THIS origin with the session's cookie (I3) — refused or
// unanswered, nothing told to the page, which then asks no approval
async function enroll(account) {
  const address = addressOf(renew(account));
  // A REFUSAL CARRIES NO CORS HEADER: the fetch itself rejects — refused or unanswered alike
  const res = await fetch(APP + "/api/orders/agent/register", { method: "POST", credentials: "include", cache: "no-store",
    headers: { "Content-Type": "text/plain;charset=UTF-8" }, body: JSON.stringify({ account, agent: address }) })
    .catch(() => null);
  if (!res || !res.ok) throw new Error("not registered");
  return address;
}

// THE SHAPES SIGNED, KEY BY KEY (no other field — a builder's fee, a vault — can ride along)
const keys = (o, ks) => o !== null && typeof o === "object" && !Array.isArray(o) &&
  Object.keys(o).every((k) => ks.includes(k)) && ks.filter((k) => k !== "c").every((k) => k in o);
const isInt = (n) => Number.isSafeInteger(n) && n >= 0;
// PERPETUALS ONLY (M2; HIP-3 kept in the beta, Vincent 2026-11-18), as the official SDK 0.24.0 numbers markets
// (`Info.__init__`): Hyperliquid's own, their index in `meta`'s universe (under 10000); a builder dex's (HIP-3), 110000
// + 10000 × its rank among the builder dexes + its index (110000 and above). Refused: a spot pair (10000 + its index)
// and the ids between, which no market has
const OWN_PERPS = 10000, BUILDER_PERPS = 110000;
function perp(n) {
  if (!isInt(n) || (n >= OWN_PERPS && n < BUILDER_PERPS)) throw new Error("not a perpetual market");
  return n;
}
const isNum = (s) => typeof s === "string" && /^[0-9]+(\.[0-9]+)?$/.test(s);
function wire(w) {
  const t = w && w.t;
  const kind = keys(t, ["limit"]) ? keys(t.limit, ["tif"]) && ["Gtc", "Ioc", "Alo"].includes(t.limit.tif)
    : keys(t, ["trigger"]) && keys(t.trigger, ["isMarket", "triggerPx", "tpsl"]) && isNum(t.trigger.triggerPx) &&
      typeof t.trigger.isMarket === "boolean" && ["sl", "tp"].includes(t.trigger.tpsl);
  if (w && isInt(w.a)) perp(w.a);
  if (!keys(w, ["a", "b", "p", "s", "r", "t", "c"]) || !kind || !isInt(w.a) || typeof w.b !== "boolean" ||
      !isNum(w.p) || !isNum(w.s) || typeof w.r !== "boolean" || ("c" in w && !/^0x[0-9a-f]{32}$/.test(w.c)))
    throw new Error("bad order");
  return [w.a, w.b, w.p, w.s, w.r, t.trigger ? t.trigger.triggerPx : null];
}
const each = (list, f) => { if (!Array.isArray(list) || !list.length) throw new Error("bad list"); return list.map(f); };
// What the page compares: market, side, price, size, reduce-only and trigger of every order; the rest of each shape fixed
function summary(a) {
  if (a.type === "order" && keys(a, ["type", "orders", "grouping"]) && ["na", "normalTpsl", "positionTpsl"].includes(a.grouping))
    return [a.type, a.grouping, each(a.orders, wire)];
  if (a.type === "batchModify" && keys(a, ["type", "modifies"]))
    return [a.type, each(a.modifies, (m) => { if (!keys(m, ["oid", "order"]) || !(isInt(m.oid) || /^0x[0-9a-f]{32}$/.test(m.oid)))
      throw new Error("bad modify"); return [m.oid, ...wire(m.order)]; })];
  if (a.type === "cancel" && keys(a, ["type", "cancels"]))
    return [a.type, each(a.cancels, (c) => { if (!keys(c, ["a", "o"]) || !isInt(c.a) || !isInt(c.o)) throw new Error("bad cancel");
      return [perp(c.a), c.o]; })];
  if (a.type === "cancelByCloid" && keys(a, ["type", "cancels"]))
    return [a.type, each(a.cancels, (c) => { if (!keys(c, ["asset", "cloid"]) || !isInt(c.asset) || !/^0x[0-9a-f]{32}$/.test(c.cloid))
      throw new Error("bad cancel"); return [perp(c.asset), c.cloid]; })];
  if (a.type === "updateLeverage" && keys(a, ["type", "asset", "isCross", "leverage"]) && isInt(a.asset) &&
      typeof a.isCross === "boolean" && isInt(a.leverage) && a.leverage >= 1)
    return [a.type, perp(a.asset), a.leverage, a.isCross];
  if (a.type === "noop" && keys(a, ["type"])) return [a.type];
  throw new Error("action type not allowed");
}

const u64 = (n) => { const out = new Uint8Array(8); new DataView(out.buffer).setBigUint64(0, BigInt(n)); return out; };
// hyperliquid.utils.signing.action_hash (official SDK 0.24.0), no vault: msgpack, nonce, 0, 0, expiresAfter
const actionHash = (action, nonce, expires) =>
  keccak_256(concatBytes(encode(action), u64(nonce), Uint8Array.of(0), Uint8Array.of(0), u64(expires)));
// EIP-712 digest of Agent{source, connectionId} under the fixed « Exchange » domain (the SDK's phantom agent)
const khash = (text) => keccak_256(utf8ToBytes(text));
const word = (n) => hexToBytes(BigInt(n).toString(16).padStart(64, "0"));
const DOMAIN = keccak_256(concatBytes(khash("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"),
  khash("Exchange"), khash("1"), word(1337), word(0)));
const AGENT = khash("Agent(string source,bytes32 connectionId)");
const digest = (hash) => keccak_256(concatBytes(Uint8Array.of(0x19, 0x01), DOMAIN,
  keccak_256(concatBytes(AGENT, khash(MAINNET ? "a" : "b"), hash))));

async function sign(msg) {
  if (!ADDRESS.test(msg.account) || typeof msg.prep !== "string" || !ID.test(msg.prep)) throw new Error("bad request");
  if (!held(msg.account).length) throw new Error("no key");
  const res = await fetch(APP + "/api/orders/prepared?id=" + msg.prep, { credentials: "omit", cache: "no-store" });
  // OUR ROUTE SAYS ITS AGENT WAS REPLACED SINCE (409): another browser enabled trading
  if (res.status === 409) throw new Error("another agent");
  if (!res.ok) throw new Error("not prepared");
  const p = await res.json(), now = Date.now();
  // THE KEYS READ NOW, AFTER THE FETCH (Codex adversarial review of 4024ae92): one erased meanwhile never signs. The key
  // signing is the action's agent's, the one our server records at this fetch and again at the relay — replaced: refused
  const mine = held(msg.account);
  if (!mine.length) throw new Error("no key");
  if (p.account !== msg.account) throw new Error("another account");
  const used = mine.find((k) => k.agent === p.agent);
  if (!used) throw new Error("another agent");
  if (p.isMainnet !== MAINNET) throw new Error("another network");
  // A SIGNATURE DIES BY ITSELF: its deadline at most 30 s ahead of THIS clock, its nonce of now
  if (!isInt(p.expiresAfter) || p.expiresAfter <= now || p.expiresAfter - now > MAX_LIFE_MS) throw new Error("expiresAfter out of bounds");
  if (!isInt(p.nonce) || Math.abs(p.nonce - now) > NONCE_SLACK_MS) throw new Error("nonce out of bounds");
  if (JSON.stringify(summary(p.action)) !== JSON.stringify(msg.shown)) throw new Error("not what the page shows");
  // RFC 6979 deterministic, low-s; « recovered » = recovery byte || r || s; r and s as the SDK writes them
  const sig = secp256k1.sign(digest(actionHash(p.action, p.nonce, p.expiresAfter)), used.sk, { prehash: false, format: "recovered" });
  try { keep(msg.account, used); } catch (e) { /* the storage full: the signature given all the same */ }
  const hexInt = (b) => "0x" + BigInt("0x" + bytesToHex(b)).toString(16);
  return { r: hexInt(sig.slice(1, 33)), s: hexInt(sig.slice(33, 65)), v: 27 + sig[0] };
}

window.addEventListener("message", async (event) => {
  if (event.origin !== APP || !event.source) return;
  const msg = event.data;
  if (msg === null || typeof msg !== "object") return;
  const reply = { id: msg.id, ok: false };
  try {
    if (msg.type === "address" || msg.type === "renew" || msg.type === "erase") {
      if (!ADDRESS.test(msg.account)) throw new Error("bad account");
      if (msg.type === "renew") reply.result = await enroll(msg.account);
      else if (msg.type === "erase") names(msg.account).forEach((k) => localStorage.removeItem(k));
      else {
        const mine = held(msg.account), k = "agent" in msg ? mine.find((x) => x.agent === msg.agent) : mine.pop();
        reply.result = k ? k.agent : null;
      }
    } else if (msg.type === "sign") reply.result = await sign(msg);
    else throw new Error("unknown message type");
    reply.ok = true;
  } catch (e) {
    reply.error = String(e && e.message);
  }
  event.source.postMessage(reply, APP);
});
