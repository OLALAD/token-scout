"""ethlive.py (read-only): live rug check on NIO and the eth MIAOMIAO."""
import sqlite3, requests, time
db = sqlite3.connect("tokens.db")
pools = [(s, r[0]) for s in ("NIO", "MIAOMIAO") for r in db.execute("SELECT pool FROM candidates WHERE symbol=? AND chain IN ('eth','ethereum')", (s,))]
for sym, pool in pools:
    print("=====", sym, pool)
    js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/ethereum/{pool}", timeout=25).json().get("pairs") or []
    if not js: print("  DexScreener: pair not found"); continue
    p = js[0]; tok = p["baseToken"]["address"]
    print("  token", tok, "| price", p.get("priceUsd"), "| liq $", (p.get("liquidity") or {}).get("usd"), "| fdv", p.get("fdv"))
    print("  change m5/h1/h6/h24:", [p.get("priceChange", {}).get(k) for k in ("m5", "h1", "h6", "h24")])
    print("  txns h1:", p.get("txns", {}).get("h1"), "h24:", p.get("txns", {}).get("h24"), "| vol h1/h24:", p.get("volume", {}).get("h1"), p.get("volume", {}).get("h24"))
    try:
        g = requests.get(f"https://api.gopluslabs.io/api/v1/token_security/1?contract_addresses={tok}", timeout=25).json()["result"][tok.lower()]
        keys = ["is_honeypot", "cannot_sell_all", "buy_tax", "sell_tax", "is_open_source", "is_proxy", "owner_address", "can_take_back_ownership", "hidden_owner", "is_mintable", "transfer_pausable", "slippage_modifiable", "is_blacklisted", "is_whitelisted", "holder_count", "creator_percent", "owner_percent", "lp_holder_count"]
        print("  GoPlus:", {k: g.get(k) for k in keys})
        lp = g.get("lp_holders") or []
        print("  LP holders:", [(h.get("tag") or h.get("address", "")[:8], h.get("percent", "")[:6], "locked" if h.get("is_locked") else "") for h in lp[:5]])
        top = g.get("holders") or []
        print("  top holders %:", [h.get("percent", "")[:5] for h in top[:6]])
    except Exception as e: print("  GoPlus failed:", type(e).__name__, e)
    try:
        h = requests.get(f"https://api.honeypot.is/v2/IsHoneypot?address={tok}", timeout=25).json()
        print("  honeypot.is:", h.get("honeypotResult"), "| sim:", {k: h.get("simulationResult", {}).get(k) for k in ("buyTax", "sellTax")})
    except Exception as e: print("  honeypot.is failed:", type(e).__name__)
