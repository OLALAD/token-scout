"""covercheck.py (read-only): independent market sweep. Take the most active pools GeckoTerminal lists by volume (not the trending list the scanner uses),
keep those that fit our rules, and check whether the scanner ever scored them. Shows if the scanner is blind to coins that fit."""
import sqlite3, time, calendar, requests, gtlimit
db = sqlite3.connect("tokens.db"); now = time.time()
GT = "https://api.geckoterminal.com/api/v2"; H = {"Accept": "application/json;version=20230302"}
num = lambda x: float(x) if x not in (None, "") else 0.0
def get(url, params):
    for i in range(3):
        gtlimit.wait()
        r = requests.get(url, headers=H, params=params, timeout=20)
        if r.status_code == 200: return r.json()
        if r.status_code == 429: gtlimit.penalize(gtlimit.backoff(r, i))
    return None
def seen(ch, pool, since):
    for tb, col in (("momentum_log", "ts"), ("candidates", "first_seen"), ("shadow", "first_seen")):
        if db.execute(f"select 1 from {tb} where chain=? and pool=? and {col}>? limit 1", (ch, pool, since)).fetchone(): return True
    return False
tot = {}
for ch in ("solana", "bsc", "eth"):
    fit = []; n = 0
    for sort in ("h24_volume_usd_desc", "h24_tx_count_desc"):
        for page in (1, 2, 3):
            d = get(f"{GT}/networks/{ch}/pools", {"sort": sort, "page": page})
            if not d: continue
            for p in d.get("data", []):
                a = p["attributes"]; n += 1
                try: age = (now - calendar.timegm(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 3600
                except Exception: continue
                m = num(a.get("fdv_usd")) or num(a.get("market_cap_usd")); liq = num(a.get("reserve_in_usd"))
                h1 = num((a.get("price_change_percentage") or {}).get("h1")); t = (a.get("transactions") or {}).get("h1") or {}
                if 6 <= age <= 720 and 20000 <= m <= 5e6 and liq >= 15000 and h1 >= 10 and num(t.get("buyers")) >= 25 and num(t.get("buys")) + num(t.get("sells")) >= 40:
                    fit.append((a["address"], (a.get("name") or "")[:22], m, liq, h1, age))
    uniq = {f[0]: f for f in fit}.values()
    miss = [f for f in uniq if not seen(ch, f[0], now - 6 * 3600)]
    print(f"{ch}: pools checked {n} | fit our rules right now {len(uniq)} | NOT scored by us in last 6h: {len(miss)}")
    for ad, nm, m, liq, h1, age in list(miss)[:8]: print(f"   {nm:22} mcap ${m:>9,.0f} liq ${liq:>8,.0f} 1h {h1:+.0f}% age {age:.0f}h  {ad[:10]}")
