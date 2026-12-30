"""emojimovers.py (read-only): coins with an emoji in the name or symbol that are moving right now (GeckoTerminal trending + new + most active pools)."""
import re, sqlite3, time
import requests
import gtlimit
EMO = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50\u2B06\u2705\u274C\u2764\uFE0F]")
H = {"accept": "application/json", "user-agent": "Mozilla/5.0"}
GT = "https://api.geckoterminal.com/api/v2"
db = sqlite3.connect("tokens.db")
def get(url, params=None):
    for i in range(3):
        gtlimit.wait()
        r = requests.get(url, params=params, headers=H, timeout=25)
        if r.status_code == 200: return r.json()
        time.sleep(4)
    return {}
seen = {}; scanned = 0; names_seen = []
for net in ("solana", "eth", "bsc", "base"):
    for kind, url, prm in (("trending 1h", f"{GT}/networks/{net}/trending_pools", {"duration": "1h"}),
                           ("trending 6h", f"{GT}/networks/{net}/trending_pools", {"duration": "6h"}),
                           ("most active p1", f"{GT}/networks/{net}/pools", {"sort": "h24_tx_count_desc", "page": 1}),
                           ("most active p2", f"{GT}/networks/{net}/pools", {"sort": "h24_tx_count_desc", "page": 2}),
                           ("most active p3", f"{GT}/networks/{net}/pools", {"sort": "h24_tx_count_desc", "page": 3}),
                           ("new p1", f"{GT}/networks/{net}/new_pools", {"page": 1}),
                           ("new p2", f"{GT}/networks/{net}/new_pools", {"page": 2}),
                           ("new p3", f"{GT}/networks/{net}/new_pools", {"page": 3})):
        scanned += 1
        for p in (get(url, prm).get("data") or []):
            a = p.get("attributes") or {}
            nm = a.get("name") or ""
            names_seen.append(nm)
            if not EMO.search(nm): continue
            key = (net, a.get("address"))
            if key in seen: continue
            pc = a.get("price_change_percentage") or {}; tx = (a.get("transactions") or {}).get("h1") or {}
            base = ((p.get("relationships") or {}).get("base_token") or {}).get("data", {}).get("id", "").split("_", 1)[-1]
            seen[key] = dict(net=net, name=nm, fdv=float(a.get("fdv_usd") or a.get("market_cap_usd") or 0), liq=float(a.get("reserve_in_usd") or 0),
                             created=a.get("pool_created_at"), h1=float(pc.get("h1") or 0), h6=float(pc.get("h6") or 0), h24=float(pc.get("h24") or 0),
                             buys=tx.get("buys"), sells=tx.get("sells"), buyers=tx.get("buyers"), token=base, pool=a.get("address"), src=kind)
print(f"pool lists scanned: {scanned} | pools checked: {len(names_seen)} | coins with an emoji in the name: {len(seen)}")
print("sample of non-ASCII names:", [n for n in names_seen if any(ord(ch) > 127 for ch in n)][:12])
def age_h(c):
    try: return (time.time() - time.mktime(time.strptime(c[:19], "%Y-%m-%dT%H:%M:%S")) + time.timezone) / 3600
    except Exception: return None
rows = sorted(seen.values(), key=lambda x: -x["h1"])
for c in rows[:20]:
    a = age_h(c["created"]) if c["created"] else None
    sc = db.execute("select 1 from candidates where pool=?", (c["pool"],)).fetchone()
    print(f"{c['net']:6} {c['name'][:34]:34} mcap ${c['fdv']:>11,.0f} liq ${c['liq']:>9,.0f} age {('%.1fh' % a) if a is not None else '?':>6} | 1h {c['h1']:+7.0f}% 6h {c['h6']:+7.0f}% 24h {c['h24']:+8.0f}% | trades1h {c['buys']}/{c['sells']} buyers {c['buyers']} | scanner {'saw' if sc else 'never saw'} | {c['src']}")
    print(f"       token {c['token']}")
