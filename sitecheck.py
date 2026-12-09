"""Build the page like the real run does, then check it: size, cards, and JavaScript errors."""
import os, re, subprocess, sys, shutil
r = subprocess.run([sys.executable, "build_site.py"], capture_output=True, text=True)
print("build exit:", r.returncode); print((r.stdout + r.stderr)[-600:])
for f in ("site/index.html",):
    h = open(f, encoding="utf-8").read()
    print(f, len(h), "bytes | cards:", h.count('class="card"'), "| 'No alerts yet':", "No alerts yet" in h,
          "| noindex:", "noindex" in h, "| title:", re.findall(r"<title>([^<]*)", h)[:1])
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", h, re.S)
    print("inline scripts:", len(scripts))
    for i, s in enumerate(scripts):
        open(f"/tmp/s{i}.js", "w").write(s)
        if shutil.which("node"):
            c = subprocess.run(["node", "--check", f"/tmp/s{i}.js"], capture_output=True, text=True)
            print(f"  script {i}: {len(s)} chars,", "OK" if c.returncode == 0 else "SYNTAX ERROR: " + c.stderr[:300])
        else:
            print(f"  script {i}: {len(s)} chars (node not available)")
print("files:", sorted(os.listdir("site"))[:10], "coin pages:", len(os.listdir("site/coin")) if os.path.isdir("site/coin") else 0)
print("page_start.txt:", open("page_start.txt").read().strip() if os.path.exists("page_start.txt") else "missing")
print("---- first 700 chars of body text ----")
t = re.sub(r"<style.*?</style>|<script.*?</script>", "", h, flags=re.S); t = re.sub(r"<[^>]+>", " ", t); t = re.sub(r"\s+", " ", t)
print(t[:700])
i = t.find("Daily results")
print("---- daily results ----")
print(t[i:i+900] if i >= 0 else "NOT FOUND")
j = t.find("High-risk watch")
print("---- high-risk watch table ----")
print(t[j:j+1100] if j >= 0 else "NOT FOUND")
