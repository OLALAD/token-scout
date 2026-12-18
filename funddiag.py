"""funddiag.py (read-only): why can't we find funders? Prints, per top holder of one coin, the status or the reason."""
import os, time, requests, holders
KEY = os.getenv("HELIUS_API_KEY")
mint = "ACb7gZZvc73phDQfaLxUffHcdBymyiJsGCqioFQrpump"
bal = holders.get_balances(mint); tot = sum(bal.values())
top = sorted(bal.items(), key=lambda kv: -kv[1])[1:13]
for w, amt in top:
    pages, why = 0, ""
    before = None
    try:
        while pages < 4:
            p = {"api-key": KEY, "limit": 100}
            if before: p["before"] = before
            r = requests.get(f"https://api.helius.xyz/v0/addresses/{w}/transactions", params=p, timeout=20)
            if r.status_code != 200: why = f"http {r.status_code}"; break
            txs = r.json() or []; pages += 1
            if len(txs) < 100: why = f"reached start after {pages} page(s), {len(txs)} on last"; break
            before = txs[-1]["signature"]
        else: why = "busy wallet (400+ txs)"
    except Exception as e: why = type(e).__name__
    print(f"{w[:6]}.. {amt/tot*100:5.1f}% | {why}")
    time.sleep(0.4)
