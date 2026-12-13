"""clawdewhy.py (read-only): why has the main scanner not looked at ETH CLAWDE? Is it in the trending lists the scanner reads?"""
import sqlite3, time, requests
P = "0x4e87eac9fe8f2ae6867b7d9713d29161f2df94c50cf80896b59e95679b517289"
db = sqlite3.connect("tokens.db"); T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
for tb in ("candidates", "shadow", "momentum_log", "near_miss"):
    try: print(tb, "rows for this pool:", db.execute(f"select count(*) from {tb} where pool=?", (P,)).fetchone()[0])
    except Exception as e: print(tb, "n/a")
for dur in ("1h", "6h"):
    for page in (1, 2, 3):
        try:
            d = requests.get(f"https://api.geckoterminal.com/api/v2/networks/eth/trending_pools", params={"duration": dur, "page": page}, timeout=25, headers={"Accept": "application/json"})
            ds = d.json().get("data", []) if d.status_code == 200 else []
        except Exception as e: ds = []; print("err", e)
        names = [x["attributes"]["name"] for x in ds]
        pos = [i + 1 for i, n in enumerate(names) if "CLAWDE" in n.upper()]
        print(f"trending {dur} page {page}: {len(ds)} pools, CLAWDE at {pos or 'not present'}", "| first:", names[:3])
        time.sleep(3)
a = (requests.get(f"https://api.geckoterminal.com/api/v2/networks/eth/pools/{P}", timeout=25).json().get("data") or {}).get("attributes") or {}
print("pool created:", a.get("pool_created_at"), "| fdv", a.get("fdv_usd"), "| liq", a.get("reserve_in_usd"), "| 1h tx", (a.get("transactions") or {}).get("h1"), "| vol24", (a.get("volume_usd") or {}).get("h24"))
