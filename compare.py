"""
Compare what we recorded with what DexScreener shows right now.
  python compare.py             the 8 most recent alerts
  python compare.py ADDRESS     one token or pool address (any chain), looked up in our data and on DexScreener
"""
import sqlite3
import sys
import time

import requests

db = sqlite3.connect("tokens.db")
slug = {"solana": "solana", "eth": "ethereum", "base": "base", "bsc": "bsc"}


def ds_pairs(addr):
    for url in (f"https://api.dexscreener.com/latest/dex/tokens/{addr}",
                f"https://api.dexscreener.com/latest/dex/search?q={addr}"):
        try:
            r = requests.get(url, timeout=20)
            pairs = (r.json().get("pairs") or []) if r.status_code == 200 else []
        except Exception as e:
            print("  dexscreener failed:", type(e).__name__)
            return []
        if pairs:
            pairs.sort(key=lambda p: -((p.get("liquidity") or {}).get("usd") or 0))
            return pairs
    return []


def show_pairs(pairs, our_pool=None):
    print("  DexScreener pairs:", len(pairs))
    for p in pairs[:5]:
        mark = "  <== OUR POOL" if our_pool and p.get("pairAddress", "").lower() == our_pool.lower() else ""
        print(f"   {p.get('chainId'):8} {p.get('dexId'):12} fdv {p.get('fdv')} mcap {p.get('marketCap')} "
              f"liq {(p.get('liquidity') or {}).get('usd')} price {p.get('priceUsd')} "
              f"{p.get('baseToken', {}).get('symbol')} pair {p.get('pairAddress')}{mark}")


def last_record(chain, pool):
    r = db.execute("SELECT ts, price_usd, fdv, liquidity FROM alert_prices WHERE chain=? AND pool=? "
                   "ORDER BY ts DESC LIMIT 1", (chain, pool)).fetchone()
    if not r:
        r = db.execute("SELECT ts, price_usd, fdv, liquidity FROM shadow_prices WHERE chain=? AND pool=? "
                       "ORDER BY ts DESC LIMIT 1", (chain, pool)).fetchone()
    if not r:
        r = db.execute("SELECT ts, price_usd, fdv, liquidity FROM candidate_prices WHERE chain=? AND pool=? "
                       "ORDER BY ts DESC LIMIT 1", (chain, pool)).fetchone()
    return r


if len(sys.argv) > 1:
    addr = sys.argv[1].strip()
    print("looking for", addr)
    found = []
    for table, cols in (("momentum_alerts", "symbol, chain, pool, token, sent_at, fdv"),
                        ("shadow", "symbol, chain, pool, '', first_seen, fdv"),
                        ("candidates", "symbol, chain, pool, '', first_seen, fdv0")):
        try:
            found += [(table,) + r for r in db.execute(
                f"SELECT {cols} FROM {table} WHERE lower(pool)=lower(?) OR lower(token_col)=lower(?)"
                .replace("token_col", "token" if table == "momentum_alerts" else "pool"), (addr, addr))]
        except Exception as e:
            print("  (lookup in", table, "failed:", type(e).__name__, ")")
    if not found:
        print("NOT in our database: the scanner has never alerted on, skipped, or logged this address.")
    for table, symbol, chain, pool, token, ts, fdv0 in found[:3]:
        print(f"IN OUR DATA ({table}): {symbol} on {chain}, first seen {time.strftime('%d %b %H:%M', time.localtime(ts))}, mcap then {round(fdv0 or 0)}")
        print("  tracked pool:", pool)
        last = last_record(chain, pool)
        if last:
            print(f"  our last price record: {round((time.time()-last[0])/60)} min ago, price {last[1]}, mcap {round(last[2] or 0)}, liquidity {round(last[3] or 0)}")
        else:
            print("  our last price record: none yet")
        show_pairs(ds_pairs(token or pool), pool)
    if not found:
        show_pairs(ds_pairs(addr))
    raise SystemExit

rows = db.execute("SELECT symbol, chain, pool, token, sent_at, price_usd, fdv FROM momentum_alerts "
                  "ORDER BY sent_at DESC LIMIT 8").fetchall()
for symbol, chain, pool, token, sent_at, entry, fdv0 in rows:
    last = last_record(chain, pool)
    print("=====", symbol, chain, "| alerted", time.strftime("%d %b %H:%M UTC", time.gmtime(sent_at)), "| alerted mcap", round(fdv0 or 0))
    print("  tracked pool:", pool)
    if last:
        print(f"  our last record: {round((time.time()-last[0])/60)} min ago, mcap {round(last[2] or 0)}, liq {round(last[3] or 0)}")
    show_pairs(ds_pairs(token), pool)
