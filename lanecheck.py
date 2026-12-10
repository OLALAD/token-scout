"""lanecheck.py (read-only): any EARLY RUNNER / YOUNG SOLANA messages sent, and all watch messages since the lanes went live."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
print("watch messages (newest first):")
for sym, ch, reason, t, fdv in db.execute("select symbol,chain,reason,sent_at,fdv from watch_alerts order by sent_at desc limit 15"):
    print(f"  {T(t)} {sym} {ch} ${fdv/1e3:,.0f}k | {reason}")
print("lane messages:", db.execute("select count(*) from watch_alerts where reason like 'EARLY RUNNER%' or reason like 'YOUNG SOLANA%'").fetchone()[0])
print("normal alerts since 05:48 Lagos Dec 10:")
for sym, ch, t in db.execute("select symbol,chain,sent_at from momentum_alerts where sent_at>? order by sent_at", (now - 6 * 3600,)): print("  ", T(t), sym, ch)
