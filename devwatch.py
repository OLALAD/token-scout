"""Dev watch: message me when a watched wallet launches a new Pump.fun coin. Public on-chain data, research only."""
import os, sqlite3, time, requests

KEY = os.getenv("HELIUS_API_KEY")
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT = os.getenv("TELEGRAM_CHAT_ID")
db = sqlite3.connect("tokens.db", timeout=60)
db.execute("CREATE TABLE IF NOT EXISTS dev_watch_seen (sig TEXT PRIMARY KEY, wallet TEXT, ts REAL)")
db.execute("CREATE TABLE IF NOT EXISTS dev_watch_started (wallet TEXT PRIMARY KEY, ts REAL)")


def send(text):
    for attempt in range(3):
        try:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                              data={"chat_id": CHAT, "text": text, "disable_web_page_preview": "true"}, timeout=20)
            if r.status_code == 200:
                return True
        except Exception as e:
            print("telegram failed:", type(e).__name__)
        time.sleep(4)
    return False


def watched():
    out = []
    for line in open("watched_wallets.txt"):
        line = line.strip()
        if line and not line.startswith("#"):
            p = line.split(None, 1)
            out.append((p[0], p[1] if len(p) > 1 else p[0][:6]))
    return out


def mint_of(tx):
    mints = []
    for t in tx.get("tokenTransfers") or []:
        mints.append(t.get("mint"))
    for ad in tx.get("accountData") or []:
        for b in ad.get("tokenBalanceChanges") or []:
            mints.append(b.get("mint"))
    mints = [m for m in mints if m]
    pump = [m for m in mints if m.endswith("pump")]
    return (pump or mints or [None])[0]


for wallet, label in watched():
    try:
        r = requests.get(f"https://api.helius.xyz/v0/addresses/{wallet}/transactions",
                         params={"api-key": KEY, "limit": 40}, timeout=30)
        if r.status_code != 200:
            print("devwatch status", r.status_code, label)
            continue
        txs = r.json()
    except Exception as e:
        print("devwatch failed:", type(e).__name__, label)
        continue
    creates = [t for t in txs if t.get("source") == "PUMP_FUN" and t.get("type") == "CREATE"]
    started = db.execute("SELECT 1 FROM dev_watch_started WHERE wallet=?", (wallet,)).fetchone()
    for t in sorted(creates, key=lambda x: x.get("timestamp", 0)):
        sig = t.get("signature")
        if db.execute("SELECT 1 FROM dev_watch_seen WHERE sig=?", (sig,)).fetchone():
            continue
        db.execute("INSERT INTO dev_watch_seen VALUES (?,?,?)", (sig, wallet, time.time()))
        if not started:
            continue          # first run: remember old launches, do not alert on them
        mint = mint_of(t)
        link = f"https://dexscreener.com/solana/{mint}" if mint else f"https://solscan.io/tx/{sig}"
        send(f"DEV WATCH: {label} just launched a new coin.\n"
             f"Coin: {mint or 'see the transaction'}\n{link}\n"
             f"Wallet: {wallet}\nResearch only. A new launch is not a buy signal.")
        print("devwatch alert sent for", label, mint)
    if not started:
        db.execute("INSERT OR IGNORE INTO dev_watch_started VALUES (?,?)", (wallet, time.time()))
        send(f"DEV WATCH started for {label}.\nWallet: {wallet}\n"
             f"I will message you when it launches a new coin ({len(creates)} older launches noted, not alerted).")
    db.commit()
