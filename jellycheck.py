"""jellycheck.py (read-only): full check of one Solana contract + which scanner pools belong to it."""
import sqlite3, requests, time
CA = "FYgaJcuqXyL7RWdpgUHcxc2Lx74hDUyhuvEAAMv8pump"
import cacheck
print(cacheck.report(CA))
T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600)) + " Lagos"
pairs = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{CA}", timeout=25).json().get("pairs") or []
print("\nPAIRS for this token:")
db = sqlite3.connect("tokens.db")
for p in pairs:
    pa = p["pairAddress"]; c = p.get("pairCreatedAt")
    seen = db.execute("select symbol,first_seen,reason from candidates where pool=?", (pa,)).fetchone()
    w = db.execute("select sent_at,fdv,reason from watch_alerts where pool=?", (pa,)).fetchone()
    print(f"  {p['dexId']:14} {pa[:12]} created {T(c/1000) if c else '?'} | liq ${(p.get('liquidity') or {}).get('usd')} mcap ${p.get('fdv')} | scanner: " + (f"first scanned {T(seen[1])} ({seen[2]})" if seen else "never scanned") + (f" | watch sent {T(w[0])} at ${w[1]:,.0f} ({w[2]})" if w else ""))
