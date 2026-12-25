"""cleanprices.py: remove bad price ticks from reports. When a pool's liquidity collapses, its price reading can jump to absurd values
(+400,000%). A reading with under $3,000 liquidity may never be HIGHER than the last reading that had real liquidity; falls are kept (that is how a rug shows).
The saved chart high is only used if it is within 5x of the best real reading."""
MIN_LIQ = 3000

def clean_series(rows, entry):
    """rows: [(ts, price, liquidity)] -> [(ts, price)]"""
    last_ok = entry; out = []
    for ts, p, liq in sorted(rows, key=lambda r: r[0]):
        if p is None: continue
        if liq is not None and liq < MIN_LIQ:
            p = min(p, last_ok)
        else:
            last_ok = p
        out.append((ts, p))
    return out

def best_peak(clean, entry, chart_high):
    """Highest believable price: best cleaned reading, plus the chart high when it is within 5x of that."""
    best = max([p for _, p in clean if p] + [entry])
    if chart_high and chart_high <= 5 * best: best = max(best, chart_high)
    return best
