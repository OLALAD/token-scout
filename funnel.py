"""funnel.py (read-only): where do coins that PASS the first filters get stopped? score, risk, repeat alert, safety, watch."""
import sqlite3, time
from collections import Counter, defaultdict
db = sqlite3.connect("tokens.db"); now = time.time()
D = lambda t: time.strftime("%m-%d", time.gmtime(t + 3600))
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
rows = db.execute("select chain,pool,symbol,ts,score,risk,fdv from momentum_log where ts>?", (now - 6 * 86400,)).fetchall()
per = defaultdict(lambda: dict(sym="", first=9e18, last=0, maxscore=0, minrisk=999, fdv=0, n=0))
for ch, pool, sym, ts, sc, rk, fdv in rows:
    p = per[(ch, pool)]; p["sym"] = sym; p["first"] = min(p["first"], ts); p["last"] = max(p["last"], ts); p["n"] += 1
    p["maxscore"] = max(p["maxscore"], sc or 0); p["minrisk"] = min(p["minrisk"], rk if rk is not None else 999); p["fdv"] = fdv
alerts = {(c, p): t for c, p, t in db.execute("select chain,pool,min(sent_at) from momentum_alerts group by chain,pool")}
watch = {(c, p): t for c, p, t in db.execute("select chain,pool,min(sent_at) from watch_alerts group by chain,pool")}
shadow = defaultdict(list)
for c, p, r in db.execute("select chain,pool,reason from shadow"): shadow[(c, p)].append(r)
blocked = {(c, p) for c, p in db.execute("select chain,pool from repeat_block")} if True else set()
def stage(k, p):
    if k in alerts: return "ALERTED"
    if k in watch: return "sent as watch"
    if k in shadow: return "blocked later: " + ", ".join(sorted(set(shadow[k])))[:60]
    if p["maxscore"] < 60: return "score below 60 (silent)"
    if p["minrisk"] > 60: return "risk above 60 (silent or watch-only)"
    return "score+risk fine but not sent (silent)"
print("PER DAY (Lagos): distinct coins that passed the first filters / how many got a normal alert / watch")
byday = defaultdict(lambda: [0, 0, 0])
for k, p in per.items():
    d = D(p["first"]); byday[d][0] += 1; byday[d][1] += k in alerts; byday[d][2] += k in watch
for d in sorted(byday): print(f"  {d}: passed {byday[d][0]:3d} | alerts {byday[d][1]:2d} | watch {byday[d][2]:2d}")
for label, since in (("LAST 24H", now - 86400), ("LAST 6H", now - 6 * 3600)):
    c = Counter(); ex = defaultdict(list)
    for k, p in per.items():
        if p["last"] > since:
            s = stage(k, p); c[s] += 1; ex[s].append(f"{p['sym'][:9]}(s{p['maxscore']}/r{p['minrisk']})")
    print(f"\n{label}: {sum(c.values())} distinct coins passed the first filters")
    for s, n in c.most_common(): print(f"  {n:3d}  {s}   e.g. {', '.join(ex[s][:6])}")
print("\nscore/risk of passed coins in last 24h (max score, min risk):")
for k, p in sorted(per.items(), key=lambda kv: -kv[1]["last"]):
    if p["last"] > now - 86400: print(f"  {T(p['first'])} {p['sym'][:10]:10} {k[0][:3]} ${p['fdv']/1e3:,.0f}k score {p['maxscore']} risk {p['minrisk']} seen {p['n']}x | {stage(k, p)}")
