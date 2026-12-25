# Details: what each guard prevents and how to test it

This page goes through the checklist one item at a time. Links go to the documentation I checked. Settings differ between Windows versions, Linux distributions and computer makers, so treat the links as a starting point for your own machine.

## 1. Dry run or paper first, and a deliberate switch to live

**Prevents:** a bug in new or changed code sending real orders.

Keep the mode in one setting, default it to dry run, and make live mode need a second, deliberate step, such as a confirmation phrase that only you type. The bot should refuse to start in live mode if that step is missing. A scheduled job or another program should never be able to flip it.

**Test:** run in dry run and read the log to confirm no order reached the broker. Then remove the confirmation and try to start in live mode. It should refuse.

## 2. Kill switch file

**Prevents:** not being able to stop a bot that is doing something wrong, and a bot that starts trading again after a restart because the stop was forgotten.

A plain file is easy to create from anywhere you can reach the computer, and easy to check. The bot checks for it before every new order. Decide in advance what the switch does with open positions: leave them with their stops, or close the ones the bot opened. The bot should never delete the file itself.

**Test:** create the file while the bot runs and confirm no new orders go out. Restart the bot and confirm the switch is still on.

## 3. Daily loss limit, open-risk limit and position cap

**Prevents:** one bad day, or too many positions at once, losing more than you planned.

- **Daily loss limit:** count realized and open losses. Once hit, no new entries for the rest of the day. Write down in advance what happens to open positions.
- **Open-risk limit:** add up what every open position would lose if its stop were hit, and refuse an entry that would push the total past the limit.
- **Position cap:** a hard maximum on positions open at once.

**Test:** in a unit test or dry run, feed a loss past the daily limit and check that new entries stop, including after the loss recovers. Propose entries past the cap and the open-risk limit and check they are refused. `tests/test_safety.py` has examples.

## 4. Heartbeat file and an outside alarm (dead-man's switch)

**Prevents:** the bot dying, freezing or losing power without anyone noticing.

The bot writes the current time to a heartbeat file on every loop. Something checks how old it is. The important part is **where** the check runs. If it runs on the same computer as the bot, it goes down with the computer and tells nobody. A dead-man's switch runs somewhere else: the bot (or a job next to it) sends a ping to an outside service on a schedule, and the service raises an alarm when the pings stop. Several monitoring services offer this; pick one and test it.

Write the heartbeat atomically (write a temporary file, then rename it), so the checker never reads a half-written file. `bot_safety/heartbeat.py` does this.

**Test:** stop the bot during a test and time how long the outside alarm takes to reach you. Also check that a frozen bot, one that is running but stuck, makes its heartbeat go stale.

## 5. Auto-start, and proving it from a cold boot with nobody signed in

**Prevents:** the bot staying off after a restart or power cut until someone signs in.

On Windows, a scheduled task set to "run only when the user is logged on" runs only in an existing signed-in session ([TASK_LOGON_INTERACTIVE_TOKEN](https://learn.microsoft.com/en-us/windows/win32/api/taskschd/ne-taskschd-task_logon_type)). A task that should start at boot without anyone signed in has to be set up to run whether or not the user is logged on. On Linux, a systemd service enabled at boot starts without a login, and `Restart=` can bring it back if it crashes ([systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)).

Watch out for Windows automatic restart sign-on. Microsoft documents that it can sign in and lock the last user after a restart, and on unmanaged PCs that includes user-initiated restarts ([ARSO](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/component-updates/winlogon-automatic-restart-sign-on--arso-)). The PC then looks like it is waiting at the lock screen, but the user is signed in behind it. A test done that way shows that the bot starts at sign-in, not that it starts at boot.

**Test:** restart in a way that leaves the PC at the sign-in screen, don't sign in, and check from another device (or from the outside alarm and the bot's own logs afterwards) that the bot started. Compare the bot's start time with the time you signed in.

## 6. Sleep, updates, clock and power

**Prevents:** the computer sleeping mid-session, an update restarting it, decisions made on a wrong clock, and the computer staying off after a power cut.

- **Sleep:** on Windows 11, sleep timers are under Settings > System > Power & battery ([Microsoft Support](https://support.microsoft.com/en-us/windows/experience/power-battery/power-settings-in-windows-11)). On Linux, check your distribution's power settings.
- **Updates:** Windows can restart on its own to finish updates, and active hours limit when it does that before a deadline ([Manage device restarts after updates](https://learn.microsoft.com/en-us/windows/deployment/update/waas-restart)). A restart outside trading hours can still matter if the bot has to be up before the open, or holds positions overnight.
- **Clock:** Windows syncs time with the Windows Time service ([W32Time](https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/windows-time-service-top)). On Linux, `timedatectl` shows whether the clock is synchronized. A clock that is off can make fresh bars look late, or late bars look fresh.
- **Power cuts:** many PCs stay off when power comes back unless a BIOS setting says otherwise. On ASUS motherboards, for example, "Restore AC Power Loss" defaults to Power Off ([ASUS](https://www.asus.com/support/faq/1049855/)). Other makers use other names. A small battery backup can ride out short cuts, but the outside alarm is what tells you if the computer or internet stays down.

**Test:** check each setting and write down what you found. After any unplanned restart, read the logs to see when the bot came back.

## 7. Late or missed bars

**Prevents:** the bot acting on a signal long after it happened, at a worse price, and replayed decisions being counted as live ones.

If the bot was asleep, frozen or restarting, it may catch up on bars it missed. A signal from those bars may be too late to take, or the price may already have moved past the planned entry. A simple guard skips the entry in either case. Log every decision as **live** or **replayed**, and keep replayed ones out of live results.

The thresholds in `bot_safety/late_entry.py` are made up for illustration.

**Test:** pause the bot across a signal in dry run, let it catch up, and check the log shows the late signal skipped and marked replayed.

## 8. Stale prices

**Prevents:** acting on a price that stopped updating, for example when a feed goes quiet for one symbol while others keep updating.

Check the timestamp of each price, not just that a price came back. Treat an old, missing or future-dated price as missing, and don't open or close on it without deciding what to do instead.

**Test:** in a test, hand the bot an old timestamp and check it refuses to act.

## 9. Single-instance lock

**Prevents:** two copies of the bot running at once and sending the same orders twice. The same applies to the same bot running on two computers.

Use a lock held by the operating system, such as `flock` on Unix ([flock(2)](https://manpages.debian.org/flock(2))). It is released when the process exits, even if it crashes, so a leftover lock file does not block the next start. A lock file that just records "running" can be left behind by a crash and block restarts, or be ignored and let two copies run.

**Test:** start a second copy and check it refuses. Kill the first copy hard and check the next start works.

## 10. Stops held by the program vs stops at the broker

**Prevents:** a position sitting with no working stop while the program, or its computer, is down.

If the bot checks stops itself, those checks stop when the bot stops. A protective stop order resting at the broker stays there. Broker-held stops have their own details (order types, gaps through the stop price, what happens outside regular hours), so check how your broker handles them. Know which kind you have.

**Test:** on paper, open a position, stop the bot, and look at the broker's open orders. If nothing is resting there, the position has no stop until the bot is back.

## 11. Idempotent orders and reconciliation after a restart

**Prevents:** sending an order twice after a restart or a lost reply, and the bot's record drifting away from the broker's.

Give each order a unique client ID and save it before sending, so a retry can be recognized as the same order instead of a new one. On start-up, read open orders and positions from the broker and compare them with the bot's own records before trading. If they disagree, stop and alert rather than guess.

**Test:** on paper, restart the bot with a position open and an order working. Check it adopts both and sends nothing twice. Change the bot's saved state by hand in a copy and check it notices the mismatch.

## 12. Keys outside the repo, backups and restore testing

**Prevents:** API keys ending up in a repository, and losing code, settings or trade logs with the computer.

Keep keys in a file outside the repo, readable only by the user the bot runs as, or in environment variables. Add key files to `.gitignore`, and scan the repo and its history before sharing it. Back up code, settings and logs somewhere else, and leave keys out of any backup you share. A backup you have never restored is untested.

**Test:** restore the backup into an empty folder on a clean setup and start the bot from it in dry run.

## 13. One bot per account

**Prevents:** two programs trading in the same account, so one spends cash, or sells positions, that the other is counting on. This is easy to do on paper, where accounts look alike and nothing seems at stake.

Store the account ID each bot is allowed to use in its settings, and have the bot check it before every order, not just at start-up. Refuse to trade, and alert, if the account doesn't match. If a bot ever has to move to a new account, make that a one-time, logged exception that closes itself afterwards.

**Test:** in a test, point the bot at a different account ID and check that no order is placed and the refusal is logged.

## 14. Empty data is a failure, not a quiet market

**Prevents:** a blank or partial data download being read as "nothing to trade", so the bot sits out a session and its log looks normal.

Check that a download returned what you asked for: the number of symbols, recent timestamps, no columns full of blanks. If it didn't, retry, and if it still fails, log it as a data failure and alert. Keep "no candidates" for days when the data was complete and nothing qualified.

**Test:** hand the scanner an empty download, then one with a third of the symbols missing, and check both are logged as data failures.

## 15. A missing previous-day bar

**Prevents:** measuring a gap or a trend from the wrong prior close because a data source skipped a day.

Before using a symbol, check that its latest daily bar is from the previous trading day, using an exchange calendar so weekends and holidays are handled. If it isn't, fill it from a second source or skip the symbol, and log which.

**Test:** remove the previous day's bar for one symbol in a test and check the bot either fills it from the second source or skips the symbol, and never measures from an older close.

