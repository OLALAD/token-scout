"""robuxcheck.py (read-only): ROBUX ETH pool: compare GeckoTerminal vs DexScreener and the radar history."""
import requests, sqlite3, time
P = "0xc35db47b58fdb711a6e4cbb95255d40fac418324"
db = sqlite3.connect("tokens.db"); T = lambda t: time.strftime("%H:%M", time.gmtime(t + 3600))
a = (requests.get(f"https://api.geckoterminal.com/api/v2/networks/eth/pools/{P}", timeout=25).json().get("data") or {}).get("attributes") or {}
print("GeckoTerminal now:", {k: a.get(k) for k in ("name", "base_token_price_usd", "fdv_usd", "reserve_in_usd")}, "1h", (a.get("price_change_percentage") or {}).get("h1"), "txns1h", (a.get("transactions") or {}).get("h1"))
for pr in requests.get(f"https://api.dexscreener.com/latest/dex/tokens/0x3da0de08eb79Bae721CE0CdD4B27362Eac837559", timeout=25).json().get("pairs") or []:
    print("DexScreener pair:", pr["chainId"], pr["dexId"], pr["pairAddress"][:12], "price", pr.get("priceUsd"), "fdv", pr.get("fdv"), "liq", (pr.get("liquidity") or {}).get("usd"), "1h", pr["priceChange"].get("h1"))
print("radar history (time, price, mcap, liq):")
for r in db.execute("select ts,price,fdv,liq,buyers from eth_radar where pool=? order by ts", (P,)): print("  ", T(r[0]), f"{r[1]:.3e}", f"${r[2]/1e3:,.0f}k", f"${r[3]/1e3:,.0f}k", r[4])
