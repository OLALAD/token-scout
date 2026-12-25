"""cacheck.py: paste a contract address in your Telegram chat with the bot and get a research report back (next scanner run, ~10 min).
Read-only research. Only answers messages from TELEGRAM_CHAT_ID. Does NOT consume Telegram updates (restore.py reads the same list).
Usage: python cacheck.py            -> answer new messages
       python cacheck.py --test      -> print two sample reports, send nothing"""
import os, re, sqlite3, sys, time
import requests

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN"); CHAT = str(os.getenv("TELEGRAM_CHAT_ID") or "")
EVM = re.compile(r"0x[a-fA-F0-9]{40}"); SOL = re.compile(r"(?<![1-9A-HJ-NP-Za-km-z])[1-9A-HJ-NP-Za-km-z]{32,44}(?![1-9A-HJ-NP-Za-km-z])")
GP = {"ethereum": 1, "bsc": 56, "base": 8453}
MAX_PER_RUN = 3

def num(x):
    try: return float(x)
    except Exception: return 0.0

def money(x):
    return f"${x/1e6:,.2f}M" if x >= 1e6 else f"${x/1e3:,.0f}k" if x >= 1e3 else f"${x:,.0f}"

def report(ca):
    L = []
    try:
        pairs = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{ca}", timeout=25).json().get("pairs") or []
    except Exception:
        return "Could not reach DexScreener right now. Send the address again later."
    if not pairs:
        return f"No trading pair found for {ca}. It may be wrong, not trading yet, or on a chain we don't cover."
    p = max(pairs, key=lambda x: num((x.get("liquidity") or {}).get("usd")))
    chain = p.get("chainId"); sym = (p.get("baseToken") or {}).get("symbol"); name = (p.get("baseToken") or {}).get("name")
    liq = num((p.get("liquidity") or {}).get("usd")); mcap = num(p.get("fdv") or p.get("marketCap"))
    pc = p.get("priceChange") or {}; tx1 = (p.get("txns") or {}).get("h1") or {}; v24 = num((p.get("volume") or {}).get("h24"))
    created = [x["pairCreatedAt"] for x in pairs if x.get("pairCreatedAt") and num((x.get("liquidity") or {}).get("usd")) >= 1000]
    created = created or [p["pairCreatedAt"]] if p.get("pairCreatedAt") else created
    age = (time.time() - min(created) / 1000) / 3600 if created else None   # coin age = its oldest real pool, not the biggest pool
    L.append(f"CHECK: {sym} ({name}) on {chain}")
    L.append(f"Price ${p.get('priceUsd')} | mcap {money(mcap)} | liquidity {money(liq)} | 24h volume {money(v24)}")
    L.append(f"Change: 1h {pc.get('h1')}% | 6h {pc.get('h6')}% | 24h {pc.get('h24')}%")
    L.append(f"Last hour trades: {tx1.get('buys')} buys / {tx1.get('sells')} sells | pair age {age:.1f}h" if age is not None else "Pair age unknown")
    if len(pairs) > 1: L.append(f"({len(pairs)} pairs found; using the one with most liquidity)")
    blocks, fails, warns = [], [], []
    # our market rules (approximate: DexScreener has no buyer count)
    if age is not None and age < 6: fails.append(f"too young ({age:.1f}h; we need 6h+)")
    if age is not None and age > 30 * 24: fails.append("older than 30 days")
    if mcap < 20e3: fails.append("market cap under $20k")
    elif mcap > 50e6: fails.append("market cap over $50M")
    elif mcap > 5e6: warns.append("market cap above $5M: our scanner only sends these as a watch (alerts above $5M lost in our tests)")
    if liq < 15e3: fails.append(f"liquidity under $15k ({money(liq)})")
    if mcap and liq > mcap: blocks.append("liquidity above market cap")
    b, s = num(tx1.get("buys")), num(tx1.get("sells"))
    if b + s < 40: fails.append("fewer than 40 trades in the last hour")
    elif b / (b + s) < 0.5: fails.append("more sells than buys in the last hour")
    if num(pc.get("h1")) < 5: fails.append("no momentum (1h change under +5%)")
    L.append("")
    if chain in GP:
        try:
            r = (requests.get(f"https://api.gopluslabs.io/api/v1/token_security/{GP[chain]}", params={"contract_addresses": ca}, timeout=25).json().get("result") or {}).get(ca.lower()) or {}
        except Exception: r = {}
        if not r: L.append("Security: no GoPlus data for this token (treat as unknown, not as safe).")
        else:
            f = lambda k: str(r.get(k)) == "1"
            bt, st = num(r.get("buy_tax")), num(r.get("sell_tax")); hc = int(num(r.get("holder_count")))
            if f("is_honeypot"): blocks.append("honeypot")
            if f("cannot_sell_all"): blocks.append("cannot sell all tokens")
            if bt > .10 or st > .10: blocks.append(f"high tax (buy {bt*100:.0f}%, sell {st*100:.0f}%)")
            if f("owner_change_balance"): blocks.append("owner can change holder balances (this is how GOAT was burned)")
            if hc and hc < 100: blocks.append(f"only {hc} holders")
            for k, t in (("is_mintable", "owner can mint new tokens"), ("hidden_owner", "hidden owner"), ("can_take_back_ownership", "owner can take back ownership"),
                         ("transfer_pausable", "transfers can be paused"), ("is_blacklisted", "has a blacklist"), ("is_proxy", "proxy contract (code can be changed)"),
                         ("trading_cooldown", "trading cooldown"), ("slippage_modifiable", "owner can change taxes")):
                if f(k): warns.append(t)
            if not f("is_open_source"): warns.append("contract not verified")
            hl = [h for h in (r.get("holders") or []) if str(h.get("is_contract")) != "1" and str(h.get("is_locked")) != "1"]
            top10 = sum(num(h.get("percent")) for h in hl[:10]) * 100
            lp = sum(num(h.get("percent")) for h in (r.get("lp_holders") or []) if str(h.get("is_locked")) == "1" or (h.get("address") or "").lower() in ("0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead")) * 100
            L.append(f"Security (GoPlus): honeypot {'YES' if f('is_honeypot') else 'no'} | buy tax {bt*100:.0f}% sell tax {st*100:.0f}% | holders {hc} | top 10 wallets {top10:.0f}% | creator holds {num(r.get('creator_percent'))*100:.1f}% | owner holds {num(r.get('owner_percent'))*100:.1f}% | LP locked/burned {lp:.0f}%")
            if top10 > 50: warns.append(f"top 10 wallets hold {top10:.0f}%")
            if lp < 50: warns.append(f"only {lp:.0f}% of liquidity is locked or burned (creator may be able to pull it)")
            L.append("Note: this can't see hidden transfer code inside a contract.")
    elif chain == "solana":
        try:
            d = requests.get(f"https://api.rugcheck.xyz/v1/tokens/{ca}/report", timeout=20).json()
            risks = [str(x.get("name")) + (f" ({x.get('level')})" if x.get("level") else "") for x in (d.get("risks") or [])]
            L.append(f"RugCheck score {d.get('score_normalised')} (higher = riskier). Flags: " + ("; ".join(risks[:6]) if risks else "none"))
            if any("creator" in str(x.get("name")).lower() and "rug" in str(x.get("name")).lower() for x in (d.get("risks") or [])): blocks.append("creator has rugged tokens before")
            for x in (d.get("risks") or []):
                n = str(x.get("name")).lower()
                if "mint" in n and "authority" in n: warns.append("mint authority is not renounced")
                if "freeze" in n: warns.append("freeze authority is not renounced")
        except Exception: L.append("RugCheck unavailable right now.")
        try:
            import cluster
            c = cluster.check(ca); L.append(c.get("summary") or "")
        except Exception as e: L.append("Linked-wallet check unavailable.")
    if blocks: L += ["", "WOULD BLOCK in our scanner: " + "; ".join(blocks)]
    if warns: L += ["", "Warnings: " + "; ".join(warns)]
    if fails: L += ["", "Would not alert yet: " + "; ".join(fails)]
    if not blocks and not fails: L += ["", "Passes our basic market rules. Our scanner also checks buyers, wash trading and score, so this is not a buy signal."]
    L += ["", "Research only, not financial advice. Do your own 6-step check first. Only use money you can afford to lose."]
    return "\n".join(x for x in L if x is not None)

def send(text, reply_to=None):
    for i in range(0, len(text), 3800):
        try: requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", json={"chat_id": CHAT, "text": text[i:i+3800], "reply_to_message_id": reply_to, "disable_web_page_preview": True}, timeout=30)
        except Exception: pass

def main():
    if not TOKEN or not CHAT: print("no telegram env"); return
    db = sqlite3.connect("tokens.db", timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS ca_seen (update_id INTEGER PRIMARY KEY, ts REAL)")
    first = db.execute("SELECT COUNT(*) FROM ca_seen").fetchone()[0] == 0
    ups = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates", params={"limit": 100}, timeout=30).json().get("result", [])
    done = 0
    for u in ups:
        uid = u["update_id"]
        if db.execute("SELECT 1 FROM ca_seen WHERE update_id=?", (uid,)).fetchone(): continue
        m = u.get("message") or {}
        db.execute("INSERT INTO ca_seen VALUES (?,?)", (uid, time.time())); db.commit()   # claim first: never answer twice
        if first or str((m.get("chat") or {}).get("id")) != CHAT: continue
        text = m.get("text") or ""
        cas = EVM.findall(text) or [x for x in SOL.findall(text) if not x.lower().startswith("0x")]
        if not cas or done >= MAX_PER_RUN: continue
        done += 1
        ca = cas[0]
        print("checking", ca[:8] + "...")
        try: send(report(ca), m.get("message_id"))
        except Exception as e:
            print("report failed:", type(e).__name__); send("The check failed for that address. Try again in a few minutes.", m.get("message_id"))
    print(f"cacheck: {len(ups)} updates, answered {done}" + (" (first run: marked old messages as seen)" if first else ""))

if __name__ == "__main__":
    if "--test" in sys.argv:
        db = sqlite3.connect("tokens.db")
        for ch in ("eth", "solana"):
            r = db.execute("select token,symbol from momentum_alerts where chain=? and token is not null order by sent_at desc limit 1", (ch,)).fetchone()
            if r: print("=" * 60, r[1]); print(report(r[0]))
    else: main()
