"""lastwatch.py (read-only): newest watch coins with live facts; ETH ones get GoPlus checks."""
import sqlite3, requests, time
db = sqlite3.connect("tokens.db")
rows = db.execute("SELECT chain,pool,symbol,reason,first_seen,fdv,liq,score,risk FROM shadow WHERE reason LIKE '%watch%' OR reason LIKE '%risk%' OR reason LIKE '%overext%' ORDER BY first_seen DESC LIMIT 6").fetchall()
if not rows: rows = db.execute("SELECT chain,pool,symbol,reason,first_seen,fdv,liq,score,risk FROM shadow ORDER BY first_seen DESC LIMIT 6").fetchall()
for ch,pool,sym,reason,fs,fdv,liq,score,risk in rows:
    print("==", sym, ch, "| seen", time.strftime("%H:%M", time.localtime(fs+3600)) if fs else "?", "| reason:", reason, "| score", score, "risk", risk)
    try:
        j = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{'ethereum' if ch=='eth' else ch}/{pool}", timeout=20).json()
        p = (j.get("pairs") or [None])[0]
        if not p: print("   no live pair data"); continue
        b = p["baseToken"]["address"]; print("   token:", b, "| liq now $%s | mcap $%s | h1 %s%% | buys/sells 1h %s/%s" % (p.get("liquidity",{}).get("usd"), p.get("fdv"), p.get("priceChange",{}).get("h1"), p["txns"]["h1"]["buys"], p["txns"]["h1"]["sells"]))
        if ch == "eth":
            d = ((requests.get("https://api.gopluslabs.io/api/v1/token_security/1", params={"contract_addresses": b}, timeout=25).json().get("result") or {}).get(b.lower()) or {})
            print("   GoPlus: creator", d.get("creator_address"), "| creator%", d.get("creator_percent"), "| honeypot", d.get("is_honeypot"), "| hidden_owner", d.get("hidden_owner"), "| mintable", d.get("is_mintable"), "| proxy", d.get("is_proxy"), "| holders", d.get("holder_count"), "| tax b/s", d.get("buy_tax"), d.get("sell_tax"))
            print("   top LP holders:", [(x.get("address","")[:10], x.get("percent"), x.get("is_locked")) for x in (d.get("lp_holders") or [])[:3]])
    except Exception as e: print("   err", type(e).__name__)
