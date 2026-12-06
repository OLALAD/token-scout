"""One-off and repeatable: mark old rows of dead pools (liquidity under $100) as dead."""
import sqlite3
db = sqlite3.connect("tokens.db", timeout=120)
db.execute("PRAGMA busy_timeout=120000")
n = 0
for t in ("alert_prices", "shadow_prices", "candidate_prices"):
    try:
        c = db.execute(f"UPDATE {t} SET price_usd=1e-15, fdv=0 WHERE price_usd>1e-14 AND "
                       f"((liquidity>0 AND liquidity<100) OR (liquidity=0 AND fdv>100000000)) AND "
                       f"EXISTS (SELECT 1 FROM {t} o WHERE o.chain={t}.chain AND o.pool={t}.pool AND o.liquidity>=1000)")
        n += c.rowcount
    except sqlite3.OperationalError:
        pass
db.commit()
print("dead-pool rows fixed:", n)
