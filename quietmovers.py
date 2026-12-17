"""quietmovers.py (read-only): coins gaining momentum right now that are NOT on the trending lists, from the radar tables (last 30 min)."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db"); now = time.time()
def lag(ts): return time.strftime("%H:%M", time.localtime(ts + 3600))
for tb, chain in (("sol_radar", "solana"), ("eth_radar", "eth")):
    try:
        cols = [c[1] for c in db.execute(f"PRAGMA table_info({tb})")]
        last = db.execute(f"SELECT MAX(ts) FROM {tb}").fetchone()[0]
        print(f"== {tb}: newest snapshot {lag(last)} Lagos" + ("  (STALE)" if now - last > 1800 else ""))
        rows = db.execute(f"SELECT pool,symbol,age_h,fdv,liq,h1,h6,buys,sells,buyers,vol1,price FROM {tb} WHERE ts>? ORDER BY ts DESC", (now - 1800,)).fetchall()
        seen = {}
        for r in rows: seen.setdefault(r[0], r)
        good = [r for r in seen.values() if (r[5] or 0) >= 10 and (r[9] or 0) >= 30 and (r[4] or 0) >= 15000 and 0 < (r[3] or 0) <= 5e6 and (r[7] or 0) > (r[8] or 0) and (r[4] or 0) < (r[3] or 1) and (r[2] or 0) >= 1]
        print("   candidates:", len(good), "of", len(seen))
        for r in sorted(good, key=lambda x: -(x[9] or 0))[:8]:
            print(f"   {r[1][:16]:16} {chain:6} age {r[2]:.1f}h mcap ${r[3]/1e3:,.0f}k liq ${r[4]/1e3:,.0f}k 1h {r[5]:+.0f}% 6h {r[6]:+.0f}% buyers {r[9]} buys/sells {r[7]}/{r[8]} | {r[0]}")
    except Exception as e: print(tb, "err", e)
