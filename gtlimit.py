"""Shared GeckoTerminal request limiter (Dec 10).
The scanner, follower, shadow tracker and wallet collector all call GeckoTerminal from the same machine and used to
each keep their own timer, so together they went over the free limit and sat out 30-second waits. Every process now takes
turns through one file lock so calls are spaced at least GAP seconds apart across ALL of them."""
import fcntl, time
GAP = 2.1   # about 28 calls a minute across all processes (free limit is about 30)
PATH = "/tmp/gt_limit.lock"

def wait():
    try:
        with open(PATH, "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            s = f.read().strip()
            last = float(s) if s else 0.0
            d = last + GAP - time.time()
            if d > 0:
                time.sleep(d)
            f.seek(0); f.truncate(); f.write(str(time.time())); f.flush()
    except Exception:
        pass
