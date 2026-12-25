"""thesistest.py (read-only): print the thesis lines for the JELLYT contract and for the latest alert on each chain."""
import sqlite3, thesis
print("== JELLYT (solana)"); print("\n".join(thesis.lines("solana", "FYgaJcuqXyL7RWdpgUHcxc2Lx74hDUyhuvEAAMv8pump", "JELLYT", 946000)) or "(none)")
db = sqlite3.connect("tokens.db")
for ch in ("eth", "solana", "bsc"):
    r = db.execute("select token,symbol,fdv from momentum_alerts where chain=? and token is not null order by sent_at desc limit 2", (ch,)).fetchall()
    for tok, sym, fdv in r:
        print(f"== {sym} ({ch})"); print("\n".join(thesis.lines(ch, tok, sym, fdv)) or "(none)")
