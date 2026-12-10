"""dbsize.py (read-only): row counts and oldest/newest times of the main tables, to see whether history was lost."""
import sqlite3, time, os
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600)) if t else "-"
print("now (Lagos):", T(now), "| file size", os.path.getsize("tokens.db"))
cols = {"momentum_alerts": "sent_at", "watch_alerts": "sent_at", "candidates": "first_seen", "candidate_prices": "ts", "shadow": "ts", "shadow_prices": "ts",
        "alert_prices": "ts", "exit_warnings": None, "profit_alerts": None, "momentum_log": "ts", "repeat_block": "ts", "alert_lag": "scan_start", "alert_peaks": None}
for t, c in cols.items():
    try:
        n = db.execute(f"select count(*) from {t}").fetchone()[0]
        lo, hi = db.execute(f"select min({c}), max({c}) from {t}").fetchone() if c else (None, None)
        print(f"  {t:18} rows {n:7d} | oldest {T(lo)} | newest {T(hi)}")
    except Exception as e: print(f"  {t:18} {e}")
