"""One-time recovery (Dec 10): merge the history from the last good database cache (db-48473716082) back into the current database."""
import sqlite3, os, sys, time
KEY = "db-48473716082"
db = sqlite3.connect("tokens.db", timeout=120)
db.execute("CREATE TABLE IF NOT EXISTS recovered_marker (k TEXT PRIMARY KEY, ts REAL)")
db.commit()
done = db.execute("SELECT 1 FROM recovered_marker WHERE k=?", (KEY,)).fetchone()
if sys.argv[1:] == ["check"]:
    print("need=" + ("true" if (os.path.exists("recover.flag") and not done) else "false"))
    sys.exit(0)
if done: print("already merged"); sys.exit(0)
if not os.path.exists("old/tokens.db"): print("old database not available (cache missing)"); sys.exit(0)
db.execute("ATTACH DATABASE 'old/tokens.db' AS o")
for (t,) in db.execute("SELECT name FROM o.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
    if not db.execute("SELECT 1 FROM main.sqlite_master WHERE type='table' AND name=?", (t,)).fetchone():
        db.execute(db.execute("SELECT sql FROM o.sqlite_master WHERE name=?", (t,)).fetchone()[0])
    cm = [r[1] for r in db.execute(f"PRAGMA main.table_info({t})")]
    cols = [r[1] for r in db.execute(f"PRAGMA o.table_info({t})") if r[1] in cm]
    if not cols: continue
    cl = ",".join(cols)
    n0 = db.execute(f"SELECT COUNT(*) FROM main.{t}").fetchone()[0]
    db.execute(f"INSERT OR IGNORE INTO main.{t} ({cl}) SELECT {cl} FROM o.{t}")
    print(f"  {t}: {n0} -> {db.execute(f'SELECT COUNT(*) FROM main.{t}').fetchone()[0]} rows")
db.execute("INSERT OR REPLACE INTO recovered_marker VALUES (?,?)", (KEY, time.time()))
db.commit()
print("merge done")
