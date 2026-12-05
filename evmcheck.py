"""
Investigate one alerted token on an EVM chain (Ethereum, Base, BNB Chain).
  python evmcheck.py SYMBOL     (looks the token up in tokens.db)
"""
import json
import sqlite3
import sys
import time

import requests

CHAIN_ID = {"eth": "1", "bsc": "56", "base": "8453"}
SLUG = {"eth": "ethereum", "bsc": "bsc", "base": "base"}
sym = sys.argv[1]
db = sqlite3.connect("tokens.db")
row = db.execute("SELECT symbol, chain, pool, token, sent_at, price_usd, fdv, score, risk FROM momentum_alerts "
                 "WHERE lower(symbol)=lower(?) ORDER BY sent_at DESC LIMIT 1", (sym,)).fetchone()
if not row:
    raise SystemExit("not found in our alerts")
symbol, chain, pool, token, sent_at, entry, fdv0, score, risk = row
print(f"{symbol} on {chain}: alerted {time.strftime('%H:%M UTC', time.gmtime(sent_at))}, mcap then {round(fdv0 or 0)}, score {score}, risk {risk}")
print("token:", token)
print("pool: ", pool)

print("\n--- our price records since the alert ---")
for ts, p, f, l in db.execute("SELECT ts, price_usd, fdv, liquidity FROM alert_prices WHERE chain=? AND pool=? "
                              "AND ts>=? ORDER BY ts", (chain, pool, sent_at)):
    print(f"  {time.strftime('%H:%M', time.gmtime(ts))} UTC  price {p:.8g}  mcap {round(f or 0)}  liq {round(l or 0)}  ({(p/entry-1)*100:+.0f}%)" if entry else "")

print("\n--- GoPlus contract security ---")
try:
    r = requests.get(f"https://api.gopluslabs.io/api/v1/token_security/{CHAIN_ID[chain]}",
                     params={"contract_addresses": token}, timeout=25).json()
    d = (r.get("result") or {}).get(token.lower()) or {}
    keys = ["is_honeypot", "honeypot_with_same_creator", "buy_tax", "sell_tax", "cannot_sell_all",
            "is_open_source", "is_proxy", "is_mintable", "can_take_back_ownership", "owner_change_balance",
            "hidden_owner", "selfdestruct", "external_call", "transfer_pausable", "is_blacklisted",
            "is_whitelisted", "is_anti_whale", "trading_cooldown", "slippage_modifiable",
            "personal_slippage_modifiable", "owner_address", "creator_address", "creator_percent",
            "owner_percent", "holder_count", "total_supply", "lp_holder_count", "lp_total_supply"]
    for k in keys:
        if k in d:
            print(f"  {k}: {d[k]}")
    holders = d.get("holders") or []
    print("  top holders:")
    for h in holders[:8]:
        print(f"    {h.get('address')}  {float(h.get('percent') or 0)*100:.2f}%  contract={h.get('is_contract')}  locked={h.get('is_locked')}  tag={h.get('tag')}")
    lps = d.get("lp_holders") or []
    print("  liquidity holders:")
    for h in lps[:5]:
        print(f"    {h.get('address')}  {float(h.get('percent') or 0)*100:.2f}%  locked={h.get('is_locked')}  tag={h.get('tag')}")
    if not d:
        print("  (GoPlus returned nothing for this token)")
except Exception as e:
    print("  GoPlus failed:", type(e).__name__)

print("\n--- recent trades (wallet pattern) ---")
try:
    t = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{chain}/pools/{pool}/trades",
                     headers={"Accept": "application/json;version=20230302"}, timeout=25).json().get("data", [])
    buys = [x["attributes"] for x in t if x["attributes"].get("kind") == "buy"]
    sells = [x["attributes"] for x in t if x["attributes"].get("kind") == "sell"]
    from collections import Counter
    bw = Counter(a["tx_from_address"] for a in buys)
    sw = Counter(a["tx_from_address"] for a in sells)
    bv = sum(float(a.get("volume_in_usd") or 0) for a in buys)
    sv = sum(float(a.get("volume_in_usd") or 0) for a in sells)
    print(f"  last {len(t)} trades: {len(buys)} buys (${bv:,.0f}) from {len(bw)} wallets, {len(sells)} sells (${sv:,.0f}) from {len(sw)} wallets")
    print("  top buyers:", [(w[:8], n) for w, n in bw.most_common(5)])
    print("  top sellers:", [(w[:8], n) for w, n in sw.most_common(5)])
    big = sorted(sells, key=lambda a: -float(a.get("volume_in_usd") or 0))[:3]
    print("  largest sells:", [(a["tx_from_address"][:8], round(float(a.get('volume_in_usd') or 0))) for a in big])
except Exception as e:
    print("  trades failed:", type(e).__name__)

print("\n--- DexScreener now ---")
try:
    p = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{token}", timeout=25).json().get("pairs") or []
    p.sort(key=lambda x: -((x.get("liquidity") or {}).get("usd") or 0))
    for x in p[:4]:
        print(f"  {x.get('dexId')} fdv {x.get('fdv')} liq {(x.get('liquidity') or {}).get('usd')} price {x.get('priceUsd')} "
              f"5m {x.get('priceChange',{}).get('m5')}% 1h {x.get('priceChange',{}).get('h1')}% 24h {x.get('priceChange',{}).get('h24')}% "
              f"txns1h {x.get('txns',{}).get('h1')}")
except Exception as e:
    print("  dexscreener failed:", type(e).__name__)

print("\n--- exit warnings sent ---")
try:
    for r in db.execute("SELECT * FROM exit_warnings WHERE chain=? AND pool=?", (chain, pool)):
        print(r[2:], time.strftime('%H:%M UTC', time.gmtime(r[3])) if len(r) > 3 and isinstance(r[3], (int, float)) else "")
except Exception as e:
    print("none", e)
print("--- liquidity timeline (every ~10th record) ---")
rows = db.execute("SELECT ts, price_usd, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts",
                  (chain, pool, sent_at)).fetchall()
for ts, p, l in rows[::max(1, len(rows)//25)]:
    print(time.strftime('%H:%M', time.gmtime(ts)), "price", p, "liq", round(l or 0))
