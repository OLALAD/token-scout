"""lanemiss.py (read-only): coins seen since the lanes went live that fit the EARLY RUNNER / YOUNG SOLANA profile, and what happened to them."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
start = now - 6 * 3600
n = 0; seen = set()
print("candidates since", T(start), ":", db.execute("select count(*) from candidates where first_seen>?", (start,)).fetchone()[0])
for ch, pool, sym, t, age, fdv, liq, h1, b1, reason in db.execute("select chain,pool,symbol,first_seen,age_h,fdv0,liq0,h1,buyers1,reason from candidates where first_seen>? order by first_seen", (start,)):
    if (ch, pool) in seen or age is None or not fdv: continue
    lm = liq / fdv if liq else 9; h1 = h1 or 0; b1 = b1 or 0
    a = 2 <= age < 24 and 100e3 <= fdv < 1e6 and lm < .35 and 40 <= h1 < 250 and 30 <= b1 < 250
    b = ch.startswith("sol") and 0.25 <= age < 1 and 600e3 <= fdv < 2e6 and 100 <= h1 < 250
    if a or b:
        seen.add((ch, pool)); n += 1
        print(f"  {T(t)} {sym} {ch} {'EARLY RUNNER' if a else 'YOUNG SOLANA'} | ${fdv/1e3:,.0f}k age {age:.1f}h liq/mcap {lm:.2f} 1h {h1:+.0f}% buyers {b1} | scanner: {reason}")
print("matching coins:", n)
print("near-miss on profile (one condition off), by age 2-24h, mcap 100k-1M, 1h>=40:")
for ch, pool, sym, t, age, fdv, liq, h1, b1, reason in db.execute("select chain,pool,symbol,first_seen,age_h,fdv0,liq0,h1,buyers1,reason from candidates where first_seen>? and age_h>=2 and age_h<24 and fdv0>=100000 and fdv0<1000000 and h1>=40 order by first_seen", (start,)):
    if (ch, pool) in seen: continue
    seen.add((ch, pool))
    lm = liq / fdv if liq else 9
    print(f"  {T(t)} {sym} {ch} ${fdv/1e3:,.0f}k age {age:.1f}h liq/mcap {lm:.2f} 1h {h1:+.0f}% buyers {b1 or 0} | scanner: {reason}")
