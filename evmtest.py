"""Test: does honeypot.is (free, no key) say anything useful about our EVM alerts?"""
import sqlite3, time, json, requests
CHAIN = {"eth": 1, "bsc": 56, "base": 8453}
for label, tok, cid in (("CAKE (sanity check)", "0x0E09FaBB73Bd3Ade0a17ECC321fD13a19e81cE82", 56),):
    for url in ("https://api.honeypot.is/v2/IsHoneypot", "https://api.honeypot.is/v1/IsHoneypot"):
        try:
            r = requests.get(url, params={"address": tok, "chainID": cid}, timeout=30)
            print(label, url.split("/")[-2], "status", r.status_code, r.text[:200].replace("\n", " "))
        except Exception as e:
            print(label, url, "failed", type(e).__name__)
db = sqlite3.connect("tokens.db")
for sym, ch, pool, token, t0, entry in db.execute("SELECT symbol, chain, pool, token, sent_at, price_usd FROM momentum_alerts WHERE chain IN ('eth','bsc','base') ORDER BY sent_at").fetchall():
    px = [r[0] for r in db.execute("SELECT price_usd FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t0)) if r[0]]
    now = (px[-1] / entry - 1) * 100 if px and entry else 0
    print(f"=== {sym} {ch} now {now:+.0f}% token {token}")
    try:
        r = requests.get("https://api.honeypot.is/v2/IsHoneypot", params={"address": token, "chainID": CHAIN[ch]}, timeout=30)
        print("  status", r.status_code)
        if r.status_code == 200:
            d = r.json()
            hp = d.get("honeypotResult") or {}
            sim = d.get("simulationResult") or {}
            ca = d.get("contractCode") or {}
            pair = d.get("pair") or {}
            ha = d.get("holderAnalysis") or {}
            fl = d.get("flags") or d.get("summary") or {}
            print("  honeypot:", hp.get("isHoneypot"), hp.get("honeypotReason"), "| buyTax", sim.get("buyTax"), "sellTax", sim.get("sellTax"), "| transferTax", sim.get("transferTax"))
            print("  contract: open source", ca.get("openSource"), "proxy", ca.get("isProxy"), "| pair liq", (pair.get("liquidity")), "| holders", ha.get("holders"), "failed", ha.get("failed"), "siphoned", ha.get("siphoned"), "avgTax", ha.get("averageTax"))
            print("  summary:", json.dumps(d.get("summary"))[:300])
    except Exception as e:
        print("  failed", type(e).__name__, str(e)[:100])
    time.sleep(3)
