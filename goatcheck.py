"""goatcheck.py (read-only): what did the scanner log for Goatcoin, plus GoPlus facts."""
import sqlite3, requests, glob, time
CA = "0xef58ece0f5077714ab3a64162796b2ec532757d4"
for f in glob.glob("tokens.db"):
    db = sqlite3.connect(f)
    for t in ("shadow", "alerts", "onchain_log", "eth_radar"):
        try:
            cols = [c[1] for c in db.execute(f"PRAGMA table_info({t})")]
            q = None
            for key in ("token", "symbol", "pool"):
                if key in cols: q = key; break
            if t in ("shadow", "alerts"):
                rows = db.execute(f"SELECT * FROM {t} WHERE lower(symbol) LIKE '%goat%' OR lower(token)=? ORDER BY rowid DESC LIMIT 6", (CA,)).fetchall() if "symbol" in cols and "token" in cols else []
            elif t == "onchain_log":
                rows = db.execute("SELECT * FROM onchain_log WHERE lower(token)=? ORDER BY ts DESC LIMIT 4", (CA,)).fetchall()
            else:
                rows = db.execute("SELECT * FROM eth_radar WHERE lower(symbol) LIKE '%goat%' ORDER BY ts DESC LIMIT 4").fetchall()
            print("==", t, cols); [print("  ", r) for r in rows]
        except Exception as e: print("==", t, "err", e)
r = requests.get("https://api.gopluslabs.io/api/v1/token_security/1", params={"contract_addresses": CA}, timeout=25).json()
d = (r.get("result") or {}).get(CA) or {}
for k in ("token_name","owner_address","creator_address","creator_percent","owner_percent","is_honeypot","cannot_sell_all","transfer_pausable","can_take_back_ownership","hidden_owner","is_blacklisted","is_whitelisted","is_anti_whale","slippage_modifiable","is_proxy","is_mintable","external_call","personal_slippage_modifiable","holder_count","buy_tax","sell_tax","trading_cooldown","selfdestruct","other_potential_risks","note"):
    print(f"{k}: {d.get(k)}")
