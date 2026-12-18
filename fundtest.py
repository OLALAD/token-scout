"""fundtest.py (read-only): does Helius answer the 'funded-by' question with our key? Prints status codes only, never the key."""
import os, requests, holders
KEY = os.getenv("HELIUS_API_KEY")
mint = "ACb7gZZvc73phDQfaLxUffHcdBymyiJsGCqioFQrpump"
w = [k for k, v in sorted(holders.get_balances(mint).items(), key=lambda kv: -kv[1])][1:4]
print("holders found for test token:", len(w))
for wallet in w[:2]:
    for url in (f"https://api.helius.xyz/v1/wallet/{wallet}/funded-by", f"https://api.helius.xyz/v0/addresses/{wallet}/transactions"):
        try:
            r = requests.get(url, params={"api-key": KEY, **({"limit": 1, "type": "TRANSFER"} if "v0" in url else {})}, timeout=20)
            print(url.split("helius.xyz")[1].replace(wallet, "<wallet>"), "->", r.status_code, r.text[:140].replace(KEY or "x", "***"))
        except Exception as e: print("err", type(e).__name__)
