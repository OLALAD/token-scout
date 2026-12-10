"""quiet.py (read-only): what the scanner saw in the last 2.5h, and why nothing was sent."""
import sqlite3, time
from collections import Counter
db = sqlite3.connect("tokens.db"); now = time.time(); s = now - 2.5 * 3600
T = lambda t: time.strftime("%H:%M", time.gmtime(t + 3600))
rows = db.execute("select reason,count(*) from candidates where first_seen>? group by reason order by 2 desc", (s,)).fetchall()
print("first rejection reason, all coins seen:", dict(rows))
print("\ncoins that passed the first filters, with what stopped them later:")
sh = {}
tc = [r[1] for r in db.execute("pragma table_info(shadow)") if r[1] in ("ts","seen","logged","at","time","first_seen","sent_at","created")] or [None]
print("shadow columns:", [r[1] for r in db.execute("pragma table_info(shadow)")])
for ch, pool, reason, t in db.execute(f"select chain,pool,reason,{tc[0] or 0} from shadow" + (f" where {tc[0]}>?" if tc[0] else " where ?>0"), (s,)): sh.setdefault((ch, pool), []).append(reason)
for ch, pool, sym, fdv, liq, h1, h6, h24, age, b1 in db.execute("select chain,pool,symbol,fdv0,liq0,h1,h6,h24,age_h,buyers1 from candidates where first_seen>? and reason='passed'", (s,)):
    alerted = db.execute("select 1 from momentum_alerts where chain=? and pool=? and sent_at>?", (ch, pool, s)).fetchone() or db.execute("select 1 from watch_alerts where chain=? and pool=? and sent_at>?", (ch, pool, s)).fetchone()
    print(f"  {sym:10} {ch[:3]} ${fdv/1e3:,.0f}k liq ${liq/1e3:,.0f}k age {age:.1f}h 1h {h1:+.0f}% 6h {h6:+.0f}% 24h {h24:+.0f}% buyers {b1} | {'SENT' if alerted else ', '.join(Counter(sh.get((ch,pool), ['below score 60 or already sent'])).keys())}")
print("\nlast-hour repeat/skip memory entries:", db.execute("select count(*) from repeat_block where ts>?", (s,)).fetchone()[0])
