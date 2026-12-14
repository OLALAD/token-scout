"""txlook.py (read-only): decode one Ethereum transaction from a public RPC."""
import requests, json
H = "0xb3f3212aed127d600684655e1f01971a634ecc47fdf3be4dfa936851340e4f27"
RPCS = ["https://ethereum-rpc.publicnode.com", "https://eth.llamarpc.com", "https://cloudflare-eth.com"]
def rpc(m, p):
    for u in RPCS:
        try:
            r = requests.post(u, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=25)
            j = r.json()
            if "result" in j: return j["result"]
        except Exception as e: pass
    return None
tx = rpc("eth_getTransactionByHash", [H]); rc = rpc("eth_getTransactionReceipt", [H])
if not tx: print("tx not found via RPC"); raise SystemExit
print("tx from  :", tx["from"]); print("tx to    :", tx["to"]); print("value    :", int(tx["value"], 16))
inp = tx["input"]; print("input len:", (len(inp) - 2) // 2, "bytes | selector:", inp[:10])
body = inp[10:]
for i in range(0, min(len(body), 64 * 8), 64): print("  arg", i // 64, body[i:i + 64])
SEL = {"0x79cc6790": "burnFrom(address,uint256)", "0x23b872dd": "transferFrom(address,address,uint256)", "0xd505accf": "permit(...)", "0x42966c68": "burn(uint256)", "0xa9059cbb": "transfer(address,uint256)", "0x095ea7b3": "approve(address,uint256)"}
print("known selector:", SEL.get(inp[:10], "not in my small list"))
print("status:", rc and rc["status"], "| block:", rc and int(rc["blockNumber"], 16), "| gas used:", rc and int(rc["gasUsed"], 16))
for lg in (rc or {}).get("logs", []):
    print("log address (token):", lg["address"]); print("  topics:", lg["topics"]); print("  data:", lg["data"])
for name, a in (("tx sender", tx["from"]), ("tx to", tx["to"])):
    code = rpc("eth_getCode", [a, "latest"]) or "0x"
    print(name, a, "is a CONTRACT" if len(code) > 2 else "is a normal wallet (EOA)", "| tx count:", int(rpc("eth_getTransactionCount", [a, "latest"]) or "0x0", 16))
for lg in (rc or {}).get("logs", []):
    tok = lg["address"]
    nm = rpc("eth_call", [{"to": tok, "data": "0x06fdde03"}, "latest"]) or ""
    try: print("token name:", bytes.fromhex(nm[2:])[64:].rstrip(b"\x00").decode(errors="ignore"))
    except Exception: print("token name raw:", nm[:80])
    ow = rpc("eth_call", [{"to": tok, "data": "0x8da5cb5b"}, "latest"])
    print("token owner():", ow)
    w = "0xC9C2BF63" 
