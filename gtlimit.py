"""Shared GeckoTerminal request limiter (Dec 10, v2).
All four jobs (scanner, follower, shadow tracker, wallet collector) take turns through one file lock, so calls are at
least GAP seconds apart across ALL of them. When any job is told 'too many requests' (429) it calls penalize(): every job
then pauses until the penalty ends, instead of the other three carrying on and extending the block."""
import fcntl, time
GAP = 2.6   # about 23 calls a minute across all processes (v1 used 2.1 and still got 7-11 stalls per run)
PATH = "/tmp/gt_limit.lock"
_N = 0

def _state(f):
    f.seek(0)
    parts = f.read().split()
    last = float(parts[0]) if parts else 0.0
    until = float(parts[1]) if len(parts) > 1 else 0.0
    return last, until

def _save(f, last, until):
    f.seek(0); f.truncate(); f.write(f"{last} {until}"); f.flush()

def wait():
    global _N
    _N += 1
    if _N % 5 == 0:
        print(f"[gt calls so far in this job: {_N}]", flush=True)
    try:
        with open(PATH, "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            last, until = _state(f)
            d = max(last + GAP, until) - time.time()
            if d > 0:
                time.sleep(d)
            _save(f, time.time(), until)
    except Exception:
        pass

def penalize(seconds=30):
    try:
        with open(PATH, "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            last, until = _state(f)
            _save(f, last, max(until, time.time() + seconds))
    except Exception:
        time.sleep(seconds)


def backoff(resp, attempt):
    """How long to pause after a 429. Uses the server's Retry-After when it sends one, otherwise 8s, 16s, 24s (never more than 30s).
    The old fixed 30s pause cost up to a third of each scan."""
    try:
        h = resp.headers
        ra = h.get("Retry-After") or h.get("x-ratelimit-reset") or ""
        print(f"(429 headers: retry-after={h.get('Retry-After')}, reset={h.get('x-ratelimit-reset')}, remaining={h.get('x-ratelimit-remaining')})", flush=True)
        if str(ra).replace(".", "", 1).isdigit():
            # the server often says 0 and then rejects the very next call, so wait longer on each further attempt (4s, 8s, 12s...)
            return min(30, max(float(ra), 4 * (attempt + 1)))
    except Exception:
        pass
    return min(30, 8 * (attempt + 1))
