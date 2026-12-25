# Trading bot safety checklist

I'm NDC4, a manual stock trader learning to use automated trading systems, built around clear rules and market techniques, to develop alpha (returns that beat the market). My first repo, [trading-strategies-tested](https://github.com/NotDerekCarr4/trading-strategies-tested), is about whether a strategy works. This one is about what goes wrong after you let a bot run by itself: the computer sleeps, an update restarts it, the clock drifts, prices stop updating, or the bot wakes up late and acts on an old signal.

It is a checklist, a short note on each item (what it prevents and how to test it), and a few small Python examples with tests. The examples are generic and newly written for this repo. They don't connect to any broker.

Following this list does not make a bot safe or profitable. It only covers some of the ways an unattended bot can fail.

## Checklist

Copy this and tick it off.

**Before the first run**

- [ ] Start in dry run (orders are only simulated) or on paper trading, and keep a deliberate step between that and live trading.
- [ ] Add a kill switch: a file you can create that stops new orders, and that a restart does not clear.
- [ ] Set a daily loss limit, a limit on total open risk, and a cap on positions open at once.
- [ ] Make the bot write a heartbeat file, and have something **outside** that computer raise an alarm when the heartbeat goes quiet.
- [ ] Make sure only one copy of the bot can run at a time, on only one computer.
- [ ] Lock each bot to its own broker account, so it refuses to trade any other.
- [ ] Keep API keys outside the repo, readable only by the user the bot runs as.
- [ ] Back up code, settings and trade logs, and test that you can restore them.

**Before each session**

- [ ] The bot is running, and the heartbeat is fresh.
- [ ] The kill switch is off, on purpose.
- [ ] The clock is in sync.
- [ ] Sleep is off, and no update is waiting to restart the computer.
- [ ] The bot's record of positions and orders matches the broker's.
- [ ] Market data came back complete. An empty or partial download is a data failure, not a quiet market.
- [ ] Each symbol has a bar for the previous trading day, or is skipped.

**While it is running**

- [ ] The outside alarm is actually watching.
- [ ] Late or replayed signals are skipped or logged as replayed, not traded as if on time.
- [ ] A price that stopped updating is treated as missing.

**Before real money**

- [ ] It has run in dry run or on paper through restarts, a forced stop, and at least one missed or late bar.
- [ ] You know which stops sit at the broker and which exist only inside the program.
- [ ] Switching to live takes a deliberate change that you make yourself.
- [ ] You have tested the kill switch with positions open.

## What each item prevents

| Item | Failure it prevents | How to test it |
|---|---|---|
| Dry run or paper first | A bug in new code sends real orders. | Run in dry run and confirm in the log that no order reached the broker. Try to start in live mode without the deliberate step and confirm it refuses. |
| Kill switch file | You can't stop a bot that is misbehaving, or it starts trading again after a restart. | Create the file while it runs and check that no new orders go out. Restart the bot and check the switch is still on. |
| Daily loss, open risk, position caps | One bad day, or too many positions at once, loses more than you planned. | Feed it a loss past the limit and check new entries stop. Propose an entry past the position cap or the open-risk limit and check it is refused. |
| Heartbeat plus an outside alarm | The bot dies, freezes or loses power and nobody notices. | Stop the bot, or pause it, and time how long the outside alarm takes to tell you. An alarm that runs on the same computer can't report that computer going down. |
| Auto-start after a reboot | After a restart or power cut, the bot stays off until someone signs in. | Restart and leave the computer at the sign-in screen. Check from another device that the bot is running before anyone signs in. See the lesson below. |
| Sleep, updates, clock, power | The computer sleeps, an update restarts it, the clock drifts, or it stays off after a power cut. | Check the sleep setting. Check when updates may restart it. Compare the clock with a time server. Check the BIOS setting for what happens when power returns. |
| Late or missed bars | The bot wakes up late and takes a signal at a worse price, or a replay makes results look better than live trading. | Pause the bot across a signal, let it catch up, and check the log: the late signal is skipped, and replayed decisions are marked as replayed. |
| Stale prices | The bot acts on a price that stopped updating. | Stop the feed for one symbol in a test and check the bot treats that price as missing. |
| Single-instance lock | Two copies of the bot send the same order twice. | Start a second copy and check it refuses. Kill the first copy and check the next start works. |
| Stops at the broker vs in the program | A stop that only the program checks does nothing while the program, or its computer, is down. | With a paper position open, stop the program and see whether a protective order is still resting at the broker. |
| Idempotent orders and reconciliation | After a restart or a lost reply, the bot sends an order it already sent, or forgets a position. | Restart the bot with a paper position open and an order working, and check it picks both up instead of sending them again. |
| One bot per account | Two bots share one account, and one spends cash or sells positions the other is counting on. | Point the bot at a different account ID in a test and check it refuses to place any order. |
| Empty data is a failure | A blank data download looks like "no setups today", so the bot sits out a session and the log says all is well. | Hand the scanner an empty or partly empty download and check it retries and logs a data failure, not "no candidates". |
| Missing previous-day bar | A data source skips a day, the bot measures from the wrong prior close, and a stock passes a filter it should fail. | Remove the previous day's bar for one symbol in a test and check the bot uses a second source or rejects the symbol. |
| Keys, backups, restore | Keys end up in a public repo, or logs and settings are lost with the computer. | Search the repo and its history for keys. Restore the backup to an empty folder and check the bot starts from it in dry run. |

More on each item, with links to the documentation I checked: [docs/details.md](docs/details.md).

## Things I learned the hard way

**A restart test can look like a pass when it isn't.** I restarted a Windows PC from the Start menu to check that my bots would start by themselves. They did come back, less than a minute after Windows booted. But Windows had automatically signed me back in behind the lock screen, and that sign-in is what started the bots. Microsoft documents this as [automatic restart sign-on](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/component-updates/winlogon-automatic-restart-sign-on--arso-): on an unmanaged PC it can sign in and lock the last user after a user-initiated restart. After a power cut, nobody may be signed in. I ran the test again with a plain restart command, which left the PC at the sign-in screen. The bots were up 46 seconds after Windows booted, and nobody signed in for more than 5 minutes after that. That was the test I needed.

**A computer that sleeps takes the bot with it.** One of my bots ran on a computer that went to sleep during the trading day. The bot froze whenever the computer slept. In one session it was awake for 101.1 of 390.0 minutes, and it missed 19 signals. When it woke up, it replayed the bars it had missed as if they had arrived on time, which can make simulated results look better than live trading would have been.

**Two bots ended up in one account.** I started a new bot on paper and pointed it at a paper account I thought was spare. It was the account set aside for a different program's first trades. The new bot bought five positions and left about $123 in cash before I noticed. Moving the positions to their own account the next morning cost about $76.50 in price movement. Nothing was real money, but in a live account the other program would have found no cash on its first trading day. Now each bot checks the account ID before every order and refuses any account but its own.

**An empty download looked like a quiet market.** One morning the pre-market data download came back blank. The scanner reported "no good setups" and the bot sat out the session as if nothing qualified. A blank download should have been recorded as a data failure and retried. It is now.

**A missing day of data let a stock through a filter.** My data source had no bar for the previous trading day, so the scanner measured the morning gap from a close two days old. A stock with a real gap of about 1% made a watchlist that requires at least 4%. The fix: use a second data source as a fallback, and reject any symbol with no bar for the previous trading day.

## Code

Standard library only, Python 3.9 or later:

- `bot_safety/heartbeat.py`: write a heartbeat file atomically, and check its age (missing, unreadable, stale or from the future all count as not OK).
- `bot_safety/kill_switch.py`: check for the kill-switch file.
- `bot_safety/single_instance.py`: a lock held by the operating system, released even if the bot crashes.
- `bot_safety/late_entry.py`: skip an entry that is too late or where the price has run past the planned entry, and label each decision live or replayed. **Its thresholds are made up for illustration.**
- `bot_safety/daily_loss.py`: daily loss limit, open-risk limit and position cap.
- `bot_safety/stale_price.py`: treat an old, missing or future-dated price as stale.
- `examples/demo.py`: a fake bot with a made-up clock and made-up prices that runs through each guard. No broker, no network.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt   # only pytest, for the tests
python -m pytest -q               # or: python -m unittest discover -s tests -v
python examples/demo.py
```

The demo prints:

```text
[t+   0s] first copy started and holds the lock
[t+   0s] second copy refused to start: lock is held
[t+   0s] would buy [live]: on time and price still close to the planned entry (positions 1, open risk 100)
[t+  30s] signal skipped [replayed]: too late: 150s after the signal
[t+  60s] signal skipped [live]: price ran 1.13% past the planned entry
[t+  90s] signal skipped: price is 45s old
[t+ 120s] equity now 9,780: daily loss 220, limit hit: True
[t+ 150s] signal skipped [live]: daily loss limit hit: no new entries today
[t+ 180s] someone created the STOP file (kill switch)
[t+ 210s] signal ignored: kill switch is on
[t+ 215s] outside checker: ok=True, ok
[t+ 330s] outside checker: ok=False, heartbeat is 120s old (limit 60s)
[t+ 330s] first copy stopped and released the lock
```

## Not financial advice

This is my own checklist, shared as-is. It is not financial advice, and following it does not make a bot safe or profitable.

If you spot a mistake, open an issue and tell me.

## License

The code is under the [MIT License](LICENSE).
