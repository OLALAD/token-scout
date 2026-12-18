# Token Scout - handover guide

Research and alert tool for memecoins on Solana, BNB Chain (BSC) and Ethereum. It never trades. Not financial advice. This file holds no secrets.

## What it is
- Runs for free on GitHub Actions (repo `OLALAD/token-scout`). A run lasts about 10 minutes and starts the next one; a watchdog restarts it if the chain breaks.
- Sends alerts to a private Telegram chat and publishes a public page: https://olalad.github.io/token-scout/
- Data sources (all free): GeckoTerminal, DexScreener, GoPlus, RugCheck, honeypot.is, Helius (Solana wallets).

## Messages you receive
- **Momentum alert:** a coin that passed every rule.
- **HIGH RISK WATCH:** a coin that did not pass but looked interesting. Treat as money you may lose entirely.
- **SCANNER ALIVE** every 6 hours (00:00, 06:00, 12:00, 18:00 Lagos). It says "running normally, market is quiet" when no new coins appear.
- **DAILY REPORT** around 20:00 Lagos: results of past alerts and blocked coins.
- **DATABASE BACKUP** once a day after 03:00 Lagos: a compressed copy of the whole database. Keep the latest few.
- **SCANNER HEALTH WARNING:** only when something is really wrong (at most once per 3 hours).

## Current rules (Dec 18)
- Chains: Solana, BSC, Ethereum. Base was dropped on Dec 11.
- Solana coins must be 6 hours to 30 days old. ETH and BSC: 1 hour to 30 days.
- Market cap $20k-$50M, liquidity at least $15k, enough trades and buyers, buys at least 50%, 1h change at least +5%, score at least 60, risk at most 60 (61-85 only a watch).
- Blocks: honeypot, high tax, liquidity above market cap, bot-like buying, repeat wallets, creator rugged before, ETH/BSC owner can change holder balances, plus the Solana holder checks.
- Radars (data only): ETH and BSC new-pool recorders. Pass/fail review on Dec 22. The Solana radar was switched off on Dec 18.
- Any rule change should be tested on past data first.

## Where things live
- `momentum_scout.py` main scanner. `follow_alerts.py` follows alerted coins. `shadow.py` follows blocked coins. `build_site.py` builds the web page. `daily_report.py`, `heartbeat.py`, `health_log.py`, `backup.py` the messages.
- `.github/workflows/scout.yml` the scanner, `watchdog.yml` the restarter, `devcheck.yml` read-only analysis routes (Actions tab -> devcheck -> Run workflow -> type a route name, for example `radartest`).
- The database `tokens.db` is NOT in the repo. It lives in the GitHub Actions cache. GitHub deletes a cache that goes unused for 7 days, so if the scanner is stopped for a week the history is lost. The daily Telegram backup is the protection against that.

## Secrets (never paste them in chat or commit them)
Stored only in GitHub: repo Settings -> Secrets and variables -> Actions. Names: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `HELIUS_API_KEY`. Locally they belong in a `.env` file, which is never uploaded. If a secret ever leaks, revoke it at the provider and add a new one.

## Routine
- Daily: read the 20:00 report. Alerts are fast flips; most coins fall hard within 24 hours.
- Weekly: check the health line (runs, errors, failed scans) and whether each rule group has 20 or more coins before judging it.
- If messages stop for more than a few hours: open the Actions tab on GitHub, check the latest `token-scout` run. A red cross or no new run in 30 minutes means the chain broke; run the workflow by hand (Run workflow).

## Restoring from a backup
1. Download the latest `backup-YYYY-MM-DD.db.gz` from Telegram.
2. Give it to Claude (or a developer) with: "restore this backup into the scanner database".
3. They unpack it and load it into the Actions cache with a one-off workflow, then start the scanner.

## Safety habits for trading
Use a separate wallet and money you can afford to lose. Check the contract address on GoPlus or RugCheck. Never share a seed phrase. Review approvals on revoke.cash. A clean checklist is not proof of safety: a creator can still rug, mint or burn holders' tokens.
