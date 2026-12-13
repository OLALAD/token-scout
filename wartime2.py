"""wartime2.py (read-only): the CA the user gave: market, GoPlus, creator holding, and creator trades in the main pool."""
import requests, time
CA = "0xc39F6805bAEc6907A436f34CACD8c143EB702D60"
H = {"Accept": "application/json;version=20230302"}
d = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{CA}", timeout=25).json().get("pairs") or []
print("pairs:", len(d))
for p in sorted(d, key=lambda x: -float((x.get("liquidity") or {}).get("usd") or 0))[:3]:
    pc = p.get("priceChange") or {}; tx = (p.get("txns") or {}).get("h1") or {}
    print(f"  {p['chainId']} {p['dexId']} {p['baseToken']['symbol']} ({p['baseToken']['name']}) pair {p['pairAddress']} | price ${p.get('priceUsd')} | mcap ${float(p.get('fdv') or 0):,.0f} | liq ${float((p.get('liquidity') or {}).get('usd') or 0):,.0f} | vol24 ${float((p.get('volume') or {}).get('h24') or 0):,.0f} | 1h {pc.get('h1')}% 6h {pc.get('h6')}% 24h {pc.get('h24')}% | h1 buys/sells {tx.get('buys')}/{tx.get('sells')} | created {time.strftime('%d %H:%M', time.gmtime((p.get('pairCreatedAt') or 0)/1000 + 3600))} Lagos")
r = (requests.get("https://api.gopluslabs.io/api/v1/token_security/1", params={"contract_addresses": CA}, timeout=25).json().get("result") or {}).get(CA.lower()) or {}
if not r: print("no GoPlus data"); raise SystemExit
cr = (r.get("creator_address") or "").lower(); ow = (r.get("owner_address") or "").lower()
print(f"GoPlus: {r.get('token_name')} | honeypot {r.get('is_honeypot')} | tax {r.get('buy_tax')}/{r.get('sell_tax')} | open source {r.get('is_open_source')} | mintable {r.get('is_mintable')} | owner {ow or None} | holders {r.get('holder_count')} | supply {r.get('total_supply')}")
print(f"  creator {cr} holds {float(r.get('creator_percent') or 0)*100:.2f}% (balance {r.get('creator_balance')}) | owner holds {float(r.get('owner_percent') or 0)*100:.2f}%")
for i, h in enumerate((r.get("holders") or [])[:10], 1): print(f"  {i:2}. {h.get('address')} {float(h.get('percent') or 0)*100:6.2f}% contract {h.get('is_contract')} locked {h.get('is_locked')} tag {h.get('tag') or '-'}")
for h in (r.get("lp_holders") or [])[:4]: print(f"  LP {h.get('address')} {float(h.get('percent') or 0)*100:.1f}% locked {h.get('is_locked')} tag {h.get('tag') or '-'}")
if d:
    pool = max(d, key=lambda x: float((x.get("liquidity") or {}).get("usd") or 0))["pairAddress"]
    tr = requests.get(f"https://api.geckoterminal.com/api/v2/networks/eth/pools/{pool}/trades", headers=H, timeout=25).json().get("data") or []
    wl = {cr, ow} - {""}
    mine = [t["attributes"] for t in tr if (t["attributes"].get("tx_from_address") or "").lower() in wl]
    print(f"recent trades checked {len(tr)}; by creator/owner wallets: {len(mine)}")
    for t in mine[:8]: print("  ", t.get("kind"), t.get("block_timestamp"), "usd", t.get("volume_in_usd"))
