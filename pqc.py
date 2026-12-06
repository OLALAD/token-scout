import sqlite3, sys, time
sym = sys.argv[1]
db = sqlite3.connect("tokens.db")
f = lambda t: time.strftime('%m-%d %H:%M UTC', time.gmtime(t))
print("== alerts for", sym)
for r in db.execute("SELECT symbol, chain, pool, sent_at, score, risk, fdv FROM momentum_alerts WHERE lower(symbol)=lower(?) ORDER BY sent_at", (sym,)): print("  ", r[0], r[1], f(r[3]), "score", r[4], "risk", r[5], "mcap", round(r[6] or 0))
print("== skipped (shadow) rows")
for r in db.execute("SELECT symbol, chain, pool, reason, first_seen, fdv, liq, score, risk FROM shadow WHERE lower(symbol)=lower(?) ORDER BY first_seen", (sym,)): print("  ", r[0], r[1], r[3], f(r[4]), "mcap", round(r[5] or 0), "liq", round(r[6] or 0), "score", r[7], "risk", r[8], "| pool", r[2][:10])
print("== candidate rows")
for r in db.execute("SELECT symbol, chain, pool, reason, first_seen, fdv0, liq0, age_h, h1, score, risk FROM candidates WHERE lower(symbol)=lower(?) ORDER BY first_seen", (sym,)): print("  ", r)
print("== creator checks")
for r in db.execute("SELECT * FROM creator_checks WHERE lower(symbol)=lower(?)", (sym,)): print("  ", r)
for r in db.execute("SELECT chain, pool FROM shadow WHERE lower(symbol)=lower(?) LIMIT 1", (sym,)):
    px = [(t, p, fd, l) for t, p, fd, l in db.execute("SELECT ts, price_usd, fdv, liquidity FROM shadow_prices WHERE chain=? AND pool=? ORDER BY ts", r)]
    print("== price records:", len(px))
    for t, p, fd, l in px[:: max(1, len(px)//12)]: print("  ", f(t), p, round(fd or 0), round(l or 0))
