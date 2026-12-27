"""review24.py (read-only): Dec 24 review. 6h rule since reset; ETH mcap buckets (all history); alerts vs watch since reset."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
START = float(open("page_start.txt").read().strip())
T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600))
def sim(prices, p0):
    ps = [(t, p, l or 0) for t, p, l in prices if p]
    if not ps: return None
    out = None
    for t, p, l in ps:
        if l < 3000: out = 0.0 if p / p0 < 0.7 else out; continue
        if p >= 1.5 * p0: out = 1.5; break
        if p <= 0.7 * p0: out = 0.7; break
    if out is None: out = min(ps[-1][1] / p0, 1.5)
    peak = max((p for t, p, l in ps if l >= 3000), default=p0) / p0
    return out, peak, ps[-1][2] < 1000
def load(kind):
    q = f"select a.chain,a.pool,a.symbol,a.sent_at,a.price_usd,a.fdv,c.age_h,c.first_seen from {'momentum_alerts' if kind=='alert' else 'watch_alerts'} a left join candidates c on c.chain=a.chain and c.pool=a.pool where a.price_usd>0 and a.sent_at<?"
    out = []
    for ch, pool, sym, sent, p0, fdv, age0, fs in db.execute(q, (now - 3*3600,)):
        age = (age0 + max(0, sent - fs) / 3600) if (age0 is not None and fs) else None
        tb = "alert_prices" if kind == "alert" else "shadow_prices"
        pr = db.execute(f"select ts,price_usd,liquidity from {tb} where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)).fetchall()
        r = sim(pr, p0)
        if r: out.append(dict(kind=kind, ch=ch, pool=pool, sym=sym, sent=sent, fdv=fdv or 0, age=age, paper=r[0], peak=r[1], dead=r[2]))
    return out
def line(name, g):
    n = len(g)
    if not n: print(f"  {name:28} n=0"); return
    print(f"  {name:28} n={n:3d} | paper {sum(x['paper'] for x in g)/n:.2f}x | 1.5x {100*sum(x['peak']>=1.5 for x in g)//n:3d}% | dead {100*sum(x['dead'] for x in g)//n:3d}%")
A, W = load("alert"), load("watch")
Ar = [x for x in A if x["sent"] >= START]; Wr = [x for x in W if x["sent"] >= START]
print("=== SINCE RESET (Dec 18 12:41) ===")
days = max(1, (now - START) / 86400)
print(f"alerts {len(Ar)} settled ({len(Ar)/days:.1f}/day) | watch {len(Wr)}")
line("alerts", Ar); line("watch", Wr)
for ch in ("solana", "eth", "bsc"):
    line(f"alerts {ch}", [x for x in Ar if x["ch"] == ch]); line(f"watch {ch}", [x for x in Wr if x["ch"] == ch])
ages = [x["age"] for x in Ar if x["age"] is not None]
print(f"alerts with age known {len(ages)}/{len(Ar)} | youngest at alert {min(ages):.1f}h" if ages else "no age data", "| any alert under 6h:", [ (x['sym'], round(x['age'],1)) for x in Ar if x['age'] is not None and x['age'] < 5.9])
print("\nby mcap at alert (since reset, alerts):")
for lo, hi in ((0,250e3),(250e3,1e6),(1e6,2e6),(2e6,5e6),(5e6,1e12)):
    line(f"${lo/1e3:,.0f}k-${hi/1e3:,.0f}k" if hi < 1e12 else f">${lo/1e6:.0f}M", [x for x in Ar if lo <= x["fdv"] < hi])
print("\n=== ETH, ALL HISTORY, by mcap at send ===")
for kind, S in (("alerts", A), ("watch", W)):
    e = [x for x in S if x["ch"] == "eth"]
    print(f" {kind}: {len(e)}")
    for lo, hi, nm in ((0,1e6,"<$1M"),(1e6,2e6,"$1M-2M"),(2e6,3e6,"$2M-3M"),(3e6,5e6,"$3M-5M"),(5e6,1e12,">$5M")): line(nm, [x for x in e if lo <= x["fdv"] < hi])
print("\nETH alerts list:")
for x in sorted([x for x in A if x["ch"] == "eth"], key=lambda x: x["sent"]): print(f"  {T(x['sent'])} {x['sym']:10} mcap ${x['fdv']/1e6:5.2f}M paper {x['paper']:.2f} peak {x['peak']:.2f}x dead {int(x['dead'])}")
print("\nALERTS vs WATCH since reset:")
line("alerts", Ar); line("watch", Wr)
