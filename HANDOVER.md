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
- Every coin, on every chain, must be 6 hours to 30 days old to become an alert or a watch (changed from 1 hour on Dec 18).
- Market cap $20k-$50M, liquidity at least $15k, enough trades and buyers, buys at least 50%, 1h change at least +5%, score at least 60, risk at most 60 (61-85 only a watch).
- Blocks: honeypot, high tax, liquidity above market cap, bot-like buying, repeat wallets, creator rugged before, ETH/BSC owner can change holder balances, plus the Solana holder checks.
- Radars: ETH and BSC new-pool recorders (data only), plus an ETH feed of the most active older pools that goes through the checks as watch-only. Pass/fail review on Dec 22: at least 2 coins that were tradeable, seen 30+ minutes before the scanner, and grew 2x or more; otherwise they are removed. The Solana radar was switched off on Dec 18.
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
The daily backup arrives in Telegram as one or more files named `backup-YYYY-MM-DD.db.xz.part1`, `.part2`, ... (each under 15 MB because the bot can only download files up to 20 MB). Keep all parts of the latest day.
1. In the Telegram chat with the bot, send (forward) all parts of ONE backup day to the bot. The bot only sees files sent within the last 24 hours.
2. On GitHub open Actions -> `restore-database` -> Run workflow. Type `auto` as `file_ids`. Leave `apply` as `false` first: this is a dry run that downloads, joins, unpacks and checks the backup, and prints row counts.
3. If the check says `integrity: ok` and the counts look right, run it again with `apply` set to `true`. That replaces the live database. The next scanner run uses it.
4. Or give the files to Claude and say "restore this backup" and Claude does the steps with you.
The download, unpack and check path was tested on Dec 18 and matched the live database row for row. The final apply step was not run, because it would overwrite the live database.

## Safety habits for trading
Use a separate wallet and money you can afford to lose. Check the contract address on GoPlus or RugCheck. Never share a seed phrase. Review approvals on revoke.cash. A clean checklist is not proof of safety: a creator can still rug, mint or burn holders' tokens.

## Reset on Dec 18, 2026 (12:41 Lagos)
The public page and the daily report counts were reset: `page_start.txt` holds the start time, and everything counted before it is hidden from the page and reports. The database still holds all history, and the test routes (radartest, risktest, agecheck, ...) can still read it. To undo, put an earlier time in `page_start.txt`.
Numbers just before the reset, for comparison (Dec 16 20:00 report): last 7 days 31 alerts, 77% reached 1.5x, 35% reached 2x, 70% dead, paper average 1.04x; all time 63 alerts, 63% reached 1.5x, 71% dead. Rules then: 1h minimum age. From the reset on: 6h minimum age on every chain.


## Dec 24 changes
- Alerts above $5M market cap (all chains) are sent as HIGH RISK WATCH only (reason: market cap above $5M).
- ETH new-pool radar (Dec 22) and BSC radar (Dec 24) removed after failing tests; ETH active-older-pools feed kept.

- Dec 25: alert and watch messages now include "Thesis check" lines (website/X/Telegram links from DexScreener, description, same-name bigger token or name flood). Display only, never blocks. Code: thesis.py.
- Dec 24: address checker (cacheck.py, paste a contract address to the bot), wallet watch test (walletwatch.py, wwreport route), both after the scan step.
- Dec 28: alert/watch messages include an "Example exit plan" line (take profit +50%, wrong if -30% or liquidity -30%). Display only. Wallet watch now logs creator only. ROADMAP.md holds the owner roadmap with status.
