"""signaltest.py: do the guide's signals (volume/mcap, top holder) separate coins that faded from coins that held?"""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db")
def outcome(ch, pool, t0, p0):
    ps = [r for r in db.execute("SELECT ts, price_usd, liquidity FROM candidate_prices WHERE chain=? AND pool=? AND ts>? ORDER BY ts", (ch, pool, t0))]
    if len(ps) < 3 or ps[-1][0] - t0 < 20*60: return None
    def val(r): return 0.0 if (r[1] is None or r[1] <= 1e-12 or (r[2] is not None and r[2] < 100)) else r[1]/p0
    vals = [val(r) for r in ps]
    return vals[-1], max(vals)
def table(title, rows, buckets):
    print("\n" + title)
    print("%-14s %5s %10s %10s %10s %10s" % ("bucket", "n", "median end", "dead<0.3x", "end>1.0x", "peak>=1.5x"))
    for name, f in buckets:
        v = [r for r in rows if f(r[0])]
        if not v: print("%-14s %5d" % (name, 0)); continue
        ends = [r[1] for r in v]; pk = [r[2] for r in v]
        print("%-14s %5d %9.2fx %9.0f%% %9.0f%% %9.0f%%" % (name, len(v), st.median(ends), 100*sum(e<0.3 for e in ends)/len(v), 100*sum(e>1 for e in ends)/len(v), 100*sum(p>=1.5 for p in pk)/len(v)))
# --- signal 1: 1h volume / market cap, all coins that passed the filters
rows = []
for ch, pool, sym, t0, p0, fdv, vol in db.execute("SELECT chain,pool,symbol,first_seen,price0,fdv0,vol1 FROM candidates WHERE reason='passed' AND price0>0 AND fdv0>0 AND vol1>0 AND first_seen>?", (time.time()-5*86400,)):
    o = outcome(ch, pool, t0, p0)
    if o: rows.append((vol/fdv, o[0], o[1]))
print("coins that passed the filters with a measurable outcome:", len(rows))
table("1h volume / market cap at the moment the coin passed", rows, [("under 0.5", lambda x: x<0.5), ("0.5 to 1", lambda x: 0.5<=x<1), ("1 to 2", lambda x: 1<=x<2), ("2 and above", lambda x: x>=2)])
# --- signal 2: top holder share, alerted coins only (holder stats are saved by token, alerts are the only ones we can link)
rows2 = []
for ch, pool, sym, tok, sent, p0 in db.execute("SELECT chain,pool,symbol,token,sent_at,price_usd FROM momentum_alerts WHERE price_usd>0"):
    h = db.execute("SELECT top1, top10 FROM holder_stats WHERE mint=? ORDER BY ts LIMIT 1", (tok,)).fetchone()
    o = outcome(ch, pool, sent, p0) if h else None
    if not o:
        ps = [r for r in db.execute("SELECT ts, price_usd, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>? ORDER BY ts", (ch, pool, sent))] if h else []
        if len(ps) >= 3:
            vals = [0.0 if (r[1] is None or r[1] <= 1e-12 or (r[2] is not None and r[2] < 100)) else r[1]/p0 for r in ps]
            o = (vals[-1], max(vals))
    if o and h and h[0] is not None: rows2.append((h[0], o[0], o[1]))
print("\nalerted coins with holder data and a measurable outcome:", len(rows2))
table("top single holder share (%) at alert", rows2, [("under 3.5%", lambda x: x<3.5), ("3.5% to 6%", lambda x: 3.5<=x<6), ("6% and above", lambda x: x>=6)])
print("\nfresh-wallet count: not stored anywhere in our data, so it can't be tested without collecting it first.")
