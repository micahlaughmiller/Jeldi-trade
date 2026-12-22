# Schwab bots: one folder per person

| Folder | Bot | Schwab login | Token file it uses | Account |
|---|---|---|---|---|
| `Micah\0dte` | 0DTE (B + F) | A | its own `token.json` (this IS login A) | chosen with `schwab_select_account.py` **Not run since 21 Dec 2026** (Dawson is the live 0DTE bot); the folder stays: it is the code primary and where login A is renewed. |
| `Micah\45DTE` | 45DTE | A | the newest login-A token (same app key as `Micah\0dte`) | `SCHWAB_ACCOUNT_LAST4` in `.env`, written by `schwab_select_account.py` |
| `Dawson\0dte` | 0DTE (B + F) | A | the newest login-A token (same app key) | chosen with `schwab_select_account.py` **Started by `run_daily.cmd`** (21 Dec 2026): every weekday 08:25, restarts itself. |
| `Ronnie\45DTE` | 45DTE | B | its own `token.json` (its own app key) | `SCHWAB_ACCOUNT_LAST4` in `.env`, written by `schwab_select_account.py` |
| `45DTE` | 45DTE **paper** (sim) | A | the newest login-A token (same app key) | reads only; `SCHWAB_ACCOUNT_INDEX` in `.env` |

`schwab\45DTE` is the original paper-trading 45DTE bot, kept where it always was (`SCHWAB_MODE=sim`); `Micah\45DTE` is the one that
can go live. They are the same code.

## The rules

- **One developer app per login; bots on the same app key share the newest login.** Every bot folder whose `.env` holds login A's
  `SCHWAB_APP_KEY` / `SCHWAB_APP_SECRET` (`Micah\0dte`, `Micah\45DTE`, `Dawson\0dte`, the paper `45DTE`) uses whichever of their
  `token.json` files is the newest login -- exactly what `schwab\0dte` and `schwab\45DTE` did before, now across the person folders. No
  `SCHWAB_TOKEN_PATH` line is needed (an explicit one still works and wins). Renew login A from any of those folders
  (`python schwab_login.py --force`; from a 0DTE folder it also asks for the account). ASTRA (`Alpaca\0DTE`) reads `Micah\0dte\token.json`
  read-only, so renew from `Micah\0dte` when you can. `tools\schwab_login_both.py` is retired (it now only logs in from `Micah\0dte`).
- **Login B is separate.** `Ronnie\45DTE` keeps its own `token.json` and has no sibling folder, so it never borrows login A. Log in for B
  only from that folder. Use a SEPARATE developer app (key + secret) for login B: a new login cancels an older login made with the same app
  for the same user, and whether one app can hold two users' logins at once has NOT been tested. If it cannot, every Ronnie login would stop
  Micah's and Dawson's bots, and every login-A renewal would stop Ronnie's.
- **One bot per account.** `Micah\0dte` and `Dawson\0dte` must select DIFFERENT accounts (login A lists both). The selector refuses an
  account another person folder already trades, and a live bot on a shared account keeps managing what it holds but refuses NEW orders
  (`SCHWAB_ALLOW_SHARED_ACCOUNT=true` in `.env` overrides). Never copy `selected_account.json`, `.env` or `logs\` between person folders.
- **The 45DTE bots trade by the last 4 digits.** The bot trades the account whose number ends in `SCHWAB_ACCOUNT_LAST4` and only warns
  when `SCHWAB_ACCOUNT_INDEX` (a position in Schwab's list, counted from 0) disagrees. Since 1 Dec 2026 the 45DTE folders have their
  own selector: `python schwab_select_account.py` (run in the bot's folder) lists the accounts that folder's login can see, asks which
  one, makes you type its last 4 digits, and writes both lines into that folder's `.env` in place. It refuses an account another
  person's folder already trades (a 45DTE `.env` or a 0DTE `selected_account.json`); the same person's 0DTE and 45DTE on one account is
  the normal layout. `--list` only shows the table, `--show` what `.env` names now. Restart the bot after choosing.
- **No quotes around paths in `.env`.** `"..\0dte\token.json"` turns `\t` into a hidden TAB and the path silently breaks.
- **Code is identical.** `Dawson\0dte` is a byte-for-byte clone of `Micah\0dte`; `Ronnie\45DTE` and the paper `45DTE` of `Micah\45DTE`. Edit Micah's copy (or the
  Alpaca copy for shared strategy files, then copy it to Micah's), then run `python tools\check_sync.py --apply-clones` to push the change to
  the clones (git must be on PATH; it refuses to touch anything otherwise). `python tools\check_sync.py` alone only reports drift.
- **Daily check.** `python tools\schwab_token_check.py` reports both logins' ages and whether each folder's `.env` (ASTRA's included) leads
  to the right login.

## First time after `git pull` on the bot machine (`C:\Users\Micah\Trading-Automation`)

`git pull` moves the code but leaves each old folder's runtime files behind. Do NOT start any bot from the new folders before step 1
(a start creates a `logs` folder there, and then the `move` of the old `logs` folder fails with only `Access is denied.`). With every Schwab
bot stopped (Ctrl+C), in order:

1. Move the 0DTE runtime files into Micah's folder (move, do not copy):
   `move schwab\0dte\.env schwab\Micah\0dte\`, then the same for `token.json`, `selected_account.json` and `logs`.
   If the `logs` move says `Access is denied.`, the new `logs` folder already exists: rename it away first (`ren schwab\Micah\0dte\logs logs-empty`)
   and move again. Check afterwards that `schwab\0dte` holds nothing but caches.
   The paper bot's folder `schwab\45DTE` STAYS exactly as it is (`.env`, `token.json`, `logs`): it shares login A by app key, as before.
2. Open `schwab\Micah\0dte\.env` and `schwab\45DTE\.env`: remove any `SCHWAB_TOKEN_PATH` line that names the old `schwab\0dte` folder
   (a blank or missing line is right: the bots share login A by app key).
   Create `schwab\Micah\45DTE\.env` from `schwab\Micah\45DTE\.env.example` (login A's app key and secret), and set `SCHWAB_ACCOUNT_LAST4`
   (and `SCHWAB_ACCOUNT_INDEX`) for MICAH'S account (see "The 45DTE bots have no selector"). It starts in `SCHWAB_MODE=sim`; switch it to live
   only when you mean it.
3. Create `schwab\Dawson\0dte\.env` by copying `schwab\Dawson\0dte\.env.example` (never Micah's `.env`); paste login A's app key and secret
   (that key is what makes it share login A).
   Create `schwab\Ronnie\45DTE\.env` from `schwab\Ronnie\45DTE\.env.example` with login B's own app key and secret; leave
   `SCHWAB_ACCOUNT_INDEX=0` and `SCHWAB_ACCOUNT_LAST4` blank for now (login B does not exist yet; step 7 fills them in).
4. Open `Alpaca\0DTE\.env` (ASTRA) and set `SCHWAB_TOKEN_PATH=C:\Users\Micah\Trading-Automation\schwab\Micah\0dte\token.json`
   (or remove the line: that path is now the default). Without this ASTRA's live /ES feed silently drops to delayed data.
5. Move the old folder `schwab\0dte` out of the way (for example into `C:\Users\Micah\_archive-for-review`) so nothing can be started
   from it by habit; `schwab\45DTE` stays. Repoint any Task Scheduler entry or shortcut that launched `schwab\0dte\scheduler.py`.
6. Run `python tools\schwab_token_check.py`. Every routing line (the `schwab\...` and `Alpaca\0DTE` lines) must read `[  ok  ]`. The
   `login B` token line reads `[MISSING]` and the command exits 1 until step 7 is done -- expected at this point.
7. Log in once from `schwab\Micah\0dte` (`python schwab_login.py --force`) and pick Micah's account; then in `schwab\Dawson\0dte` run
   `python schwab_select_account.py` and pick Dawson's (it refuses Micah's). Log in for B from `schwab\Ronnie\45DTE`, then in that
   folder run `python schwab_select_account.py` and pick Ronnie's account (it writes `SCHWAB_ACCOUNT_LAST4` and `SCHWAB_ACCOUNT_INDEX`
   into `schwab\Ronnie\45DTE\.env`). Run the token check again: everything `[  ok  ]`, exit code 0.
8. Start each bot once and read its start-of-day report. A 0DTE bot prints `Schwab token: OK -- token is N days old ...` and, in dry_run or
   live, `Account: ...1234 (TYPE) [selected] -- ...`; a 45DTE bot prints `account ...1234 | token <file> | equity ...`. The last 4 digits and
   the token file must be the folder's own, as in the table above.

## Resting exits at Schwab (6 Nov 2026)

Right after an entry fills, the 0DTE bot places the close at Schwab so it sits there ready to execute even if the script is
slow or down:

- `RESTING_EXIT_MODE = "oco"` (the default): the bot first asks Schwab's order preview whether it accepts an OCO made of a
  profit-target limit (buy to close at the target) and a stop-limit on the spread (stop at the stop price, limit a buffer above
  it, `RESTING_STOP_LIMIT_PCT_OF_WIDTH`). If Schwab takes it, that OCO rests at Schwab. If Schwab refuses the form (likely: its
  API has not accepted stop orders on two-leg spreads), the bot remembers that for the session and rests the profit-target limit
  alone; the stop stays with the script, as before. `"target"` skips the OCO attempt and always rests the target alone.
- The script's own exit rules keep running. Before any close of its own (stop, momentum reversal, trail, floor, end of day) it
  cancels the resting order first and waits for Schwab to confirm; a resting order that filled in the meantime is booked at its
  fill and no second close is sent.
- A resting order that fills is booked as `OCO_TARGET` or `OCO_STOP` at Schwab's fill price. A resting order that dies without a
  fill is placed again once, then the exits are script-managed for that spread. Every step is in the journal:
  `RESTING_EXIT_PLACED` (with `mode`), `RESTING_EXIT_LOST`, `RESTING_EXIT_FAILED`, `RESTING_EXIT_CANCELLED`,
  `RESTING_EXIT_CANCEL_FAILED`.
- Strategy F (stock spreads) keeps script-managed exits unless `RESTING_EXITS_FOR_STOCKS = True`: its targets sit inside the
  quote noise and some names refuse penny prices.
- At the hard stop the bot books a resting exit that filled at the bell before closing, leaves a tracked spread's resting
  order to that spread's own close, and never cancels orders on legs it does not manage.
- The simulator and the Alpaca paper bots never rest anything (`RESTING_EXITS = False` on Alpaca; the simulator has no OCO).
- `EXIT_PNL_BASIS = "fill"`: on Schwab the official P/L is the fill price, not the tick before the trigger.

## Schwab data for everything, 15-minute opening range (10 Nov 2026)

- `SPX_CANDLE_SOURCE = "schwab"`: the Schwab bots read the SPX candles, the opening range, the spot used by the data layer and
  the SPX-ES basis from Schwab's own `$SPX` one-minute price history, through the same read-only client the live ES feed uses
  (the folder's token). If Schwab cannot be read for a moment the series falls back to Yahoo `^GSPC` and the log says so
  ("SPX data: ..."). The overnight ES levels and the basis use the live ES bars when they are there.
- `OPENING_RANGE_MINUTES = 15` and `OVERNIGHT_ENTRY_END_MIN = 15`: the opening range is 09:30-09:45 ET (08:30-08:45 Central)
  and range breaks are tradable from 09:45 ET (08:45 Central) until `LAST_ENTRY_TIME`. The ON_BREAK overnight-level setup only
  runs in those first 15 minutes now; Strategy C (on Schwab since 12 Nov 2026) keeps its own window, `C_ENTRY_END_MIN` minutes after
  the open. The start-of-day report prints the window ("SPX data: ... opening range 09:30-09:45 ET, ORB entries from 09:45 to
  12:00 ET"). The Schwab series holds one day of regular-hours bars: Strategies D/E (multi-day windows) are not supported on
  the Schwab source and stay on Yahoo if ever enabled there. A Schwab request that fails, or a series that stops advancing,
  switches to Yahoo for `SPX_SCHWAB_RETRY_SEC` before Schwab is asked again.
- A breakout signal found on a candle that arrived late (several candles at once after a data stall) is taken while it is at
  most `ORB_LATE_SIGNAL_MAX_MIN` old and the newest candle has not closed back inside the range; it used to be dropped as stale.
- The Alpaca paper bots keep Yahoo data and the 30-minute range (`tools/check_sync.py` lists the three settings as intentional).

## Opening range from candle bodies, Strategy C on, tighter day limits (12 Nov 2026, edited on GitHub)

- `market_data.get_opening_range` builds the range from the completed 5-minute candles of the opening window (09:30-09:45 ET
  on Schwab, three candles; 09:30-10:00 on Alpaca, six) using each candle's OPEN and CLOSE only: the wicks are ignored. The
  range still waits for its last candle (the 09:40 one) and accepts a gap only `CANDLE_GAP_TOLERANCE_SEC` after the window.
  The candle lookback always reaches back to the open, so a restart late in the day rebuilds the same range. Shared by all
  three 0DTE folders.
- Schwab config (Micah and Dawson, identical): `STRATEGIES = ("B", "C", "F")` (C = the ES overnight-level break, its own
  `C_ENTRY_END_MIN` window), `MAX_TRADES_PER_DAY = 3`, `MAX_TRADES_TOTAL_PER_DAY = 3`, `MAX_CONSECUTIVE_LOSSES = 2`, A's own
  limits 3 / 2 / 10 min, `DAILY_LOSS_LIMIT_PCT = 0.025`, `DAILY_PROFIT_TARGET_PCT = 0.05`, `STOP_LOSS = 0.30`. `STOP_LOSS` is
  Strategy A's stop: B, C, D and E read `B_STOP_LOSS` (0.50) and F scales its own per position, so the live stop did not
  change. Alpaca keeps its values (`tools/check_sync.py` lists every difference as intentional).
- `MAX_TRADES_PER_DAY_SHARED = {("B", "C"): 3}` (Micah, 12 Nov: "all B and C strategies to be a total of 1-3 trades a day"): B and
  C together take at most 3 trades a day -- closed trades plus open positions, any mix (2 + 1, 3 + 0 ...). Each strategy's own
  `MAX_TRADES_PER_DAY` (3) and `MAX_TRADES_TOTAL_PER_DAY` (3 across B, C and F together, set on GitHub the same morning) still
  apply. The total cap is checked first and its count is never smaller, so today it is the one that refuses (journaled as
  SIGNAL_SKIPPED `TOTAL_MAX_TRADES_PER_DAY`) and F's trades use up the same 3; the shared cap holds B + C at 3 on its own the
  day the total cap is raised or turned off (e.g. to give F its own 3), journaled as `SHARED_MAX_TRADES_PER_DAY`. The
  start-of-day report prints the caps ("Trade caps today: per strategy B 3, C 3, F 3; 3 across every strategy together; B+C
  share 3; 1 open at a time; losses in a row that stop a strategy: B 2, C 2, F 7"), and the first refusal with a given set of
  reasons reaches the console and the log file ("No new entries: ..."). The lower end of "1-3" is not a limit the bot can
  promise: it takes what its setups signal. Alpaca paper: `{}` (off).

## Closes start at the mid + 5 cents (16 Nov 2026)

Three 16 Nov B/C trades entered at 1.00, showed +0.20 on the mid, and were bought back at 1.00 on the first pullback. Exits decide
on the spread MID while a close paid the ask side (short ask minus long bid + 0.03 on the $0.05 grid, climbing every 2 s), 0.10 to
0.25 worse on a 5-wide SPX 0DTE spread. Micah's call after a replay of the eight logged live trades (4-11 Nov: old rules +$45, the
same exits bought back at the mid + 0.05 about +$85, the alternative exit rules worse): keep the exit rules as they are and change
only the price a close is worked at.

- `CLOSE_PRICE_BASIS = "mid"`, `CLOSE_MID_OFFSET = 0.05`, `CLOSE_MID_ATTEMPTS = 2`: a profit exit (trail, floor, target, lock) starts
  at the spread mid + 0.05 snapped down to the $0.05 grid, so the mid or up to 5 cents above it. If it does not fill in 2 s it is
  re-quoted and sent again at the new mid + 0.05 (never below the previous order + a tick); after those two orders every retry is
  marketable: the ask side + 0.03 re-quoted at that moment, climbing a tick a retry as before, up to the usual 6 retries.
- `CLOSE_URGENT_REASON_KEYWORDS = ("STOP", "FORCE", "FLATTEN", "INTERRUPT")`: a stop, the 13:00 hard stop, the stale-data flatten and
  Ctrl-C skip the mid phase and are marketable from their first order, exactly as every close was before. The review found that a
  stop waiting at the mid in a fast market could sit under the market for 18 s; this is why.
- Log lines: "close_spread_at_market retry n/6 at x.xx (mid)" or "(marketable)". `"natural"` restores the old start for every close.
  Same rule in the Alpaca paper broker. The resting profit target at Schwab is unchanged (it fills at its own price).
- Nothing else changed: stage 1 still arms at +$0.20 and exits on the trail or a reversal read, stage 2 at +$0.30 with the floor.

## The runner package (18 Nov 2026)

Micah: "how do i make sure a runner actually keeps running and not exited early" -> "build it and test it as recommended". What
used to cut a winner, in order, on a 1.00 credit: the RSI-swing and Bollinger-edge reads after +0.20 (both 11 Nov exits fired on
them inside a rising trend; the log shows neither was a red candle), the 0.15 trail (inside the quote noise of a 0.20-wide market),
the +0.25 floor the moment +0.30 printed, and the resting target at 0.70 (filled near a mid of 0.60). Now, identical in both 0DTE
configs:

- Nothing until the mid shows +0.20 (`STAGE1_ARM_PCT` unchanged). Then the trade closes only when the mid gives back to entry
  minus `STAGE1_FLOOR_PCT` ($0.10, the floor) or the structure breaks; the `STAGE1_TRAIL_PCT` ($0.25) trail off the best is a
  backstop that binds only where the floor is skipped (a floor applies only where it sits below the arm level, so a $1-wide F
  spread, where both clamp to $0.05, trails instead). The floor and the structure read stay on above +0.30 too (the review
  found the stage-2 branch used to drop them).
- `EXIT_REVERSAL_MODE = "structure"`: the reversal read is one test, `strategy.structure_break`: a completed 2-minute SPX candle
  (`EXIT_STRUCTURE_INTERVAL`, built from the same 1-minute series by the scheduler each tick) closes below the lowest low of the
  previous `EXIT_STRUCTURE_LOOKBACK` (3) candles for a bullish trade, above the highest high for a bearish one. Reason
  STAGE1_STRUCTURE_BREAK. No RSI, no Bollinger, no single red candle. `"indicators"` restores the 29 Sep read, `"off"` removes it.
  A stock (F) position reads the structure on its own ticker frame. A tick without a structure frame does not fire it (no
  fallback to another frame). The shared frame is 2-minute as well (`CANDLE_INTERVAL`), so the 29 Sep read already ran on
  2-minute candles; what changed is the test, not the bar size.
- `STAGE2_FLOOR_ENABLED = False`: +0.30 no longer sets the +0.25 floor. The stage-3 trail is `STAGE3_TRAIL_PCT` $0.25 off a best
  that has held `STAGE3_CONFIRM_SECONDS` (30 s) with momentum continuing, ratcheting only on new bests.
- `B_PROFIT_TARGET = 0.60` (C inherits): the resting buy-to-close at Schwab rests at credit minus 0.60, 0.40 on a 1.00 credit,
  never below 0.05. It is the safety net if the bot is down, not the exit.
- The stop stays at +0.40 and still goes straight to the market. Closes are still worked at the mid + 0.05.
- Unchanged: a trade that never shows +0.20 still rides to the stop or the hard stop, as before. What changed below +0.30 is that
  a reversal after arming now costs down to +0.10 (the floor) instead of being cut by the first indicator read.

## ORB break/confirm on 2-minute candles (24 Nov 2026)

Micah: "need to use a 15 ORB, I have missed the only moves of the day waiting for 30 minutes, and sometimes right after 30
minutes there is a reversal and I lose." The opening range was already 15 minutes (`OPENING_RANGE_MINUTES`, 10 Nov). The wait was
the break/confirm machine (`strategy.OrbSetup`) running on 5-minute candles: the first candle after the range closed at 09:50,
the momentum confirm at 09:55, and a pullback entry at 10:00 or later.

- `ORB_CANDLE_INTERVAL` 5m -> 2m in the Schwab configs (Micah and Dawson; Alpaca paper keeps 5m). The 09:46-09:48 candle can
  break the range, the 09:48-09:50 candle confirms it (MOMENTUM), so the earliest entry is about 09:50 ET (08:50 Central); a
  pullback entry can come at 09:52. The rules of the machine are unchanged: a close beyond the range arms it, the next candle
  must close beyond the break close (momentum) or wick back to the level and then close in the breakout direction (pullback);
  a close back through the level resets it.
- `ORB_SETUP_TIMEOUT_CANDLES` 6 -> 15: the same 30-minute window to confirm a break, now counted in 2-minute candles.
- The 2-minute grid runs 09:44, 09:46, ...: the 09:44-09:46 candle straddles the end of the range and is not fed to the machine
  (only candles from 09:46 on are), so the minute 09:45-09:46 is not read. The late-signal rule (`ORB_LATE_SIGNAL_MAX_MIN`) now
  allows a replayed signal up to 10 minutes + one 2-minute candle old.
- Known cost: 2-minute closes are noisier than 5-minute ones, so a false break that would have been filtered by the 5-minute
  close can now arm and confirm. The reversal protection is the exit side: the 2-minute structure break (18 Nov) and the +0.10
  floor once +0.20 has shown.
- Guard test: `tests/test_schwab_adoption_rules.py` fires a MOMENTUM signal at 09:50 on the real config. The shared suite pins
  5m / 6 (`tests/conftest.py`).

## 10 minutes after any close before the next entry (3 Dec 2026)

Micah: "after the close of any trade I want to wait 10 min before opening another. This is for 0DTE."

- `POST_CLOSE_COOLDOWN_MIN = 10` in the Schwab 0DTE configs (Micah and Dawson; Alpaca paper: 0 = off). After ANY position closes,
  whatever strategy closed it (B, C or F) and however it closed (target, trail, stop, hard stop, by hand), NO strategy opens a new
  position until 10 minutes after the booked exit time. It is bot-wide: unlike `COOLDOWN_MIN` in `LIMITS_BY_STRATEGY`, which only
  holds the same setup of the same strategy.
- The skip reason in the log and the day's skip summary is `POST_CLOSE_COOLDOWN until HH:MM:SS (<strategy> closed HH:MM:SS)`.
- The exit times live in the saved day state, so the pause survives a restart. F does not keep a signal waiting through it (it
  re-signals on its own rules), and a continuation re-entry for B waits like any other entry.
- Guard test: `tests/test_schwab_adoption_rules.py`; the shared rule test is `tests/test_risk.py` (the shared suite pins the knob off).

## B waits for the 30-minute opening range, then trades its breakout (4 Dec 2026)

Micah: "change B strategy to wait for 30 min after open for the opening range to form and wait for breakout after that."

- `OPENING_RANGE_MINUTES = 30` and `OVERNIGHT_ENTRY_END_MIN = 30` again in the Schwab 0DTE configs (Micah and Dawson): the
  opening range is 09:30-10:00 ET (08:30-09:00 Central) and range breaks are tradable from 10:00 ET. On the 2-minute ORB
  machine (24 Nov) the 10:00-10:02 candle can break the range and the 10:02-10:04 candle confirms it, so the earliest B entry is
  about 10:04 ET (09:04 Central); a pullback entry from 10:06. The 15 / 15 values of 10 Nov are gone; the sync check no longer
  lists them (both folders hold 30 / 30 now).
- `SETUPS_BY_STRATEGY["B"] = ("ORB",)` on Schwab: B no longer takes ON_BREAK (overnight-level) entries while the range forms.
  Alpaca paper keeps B's ON_BREAK (listed as an intentional divergence). Strategy C keeps its own ES_BREAK window
  (`C_ENTRY_END_MIN`, 30 minutes) and F its own per-ticker range; neither changed.
- The start-of-day report prints the window ("opening range 09:30-10:00 ET, ORB entries from 10:00 to 12:00 ET").
- Guard tests: `tests/test_schwab_adoption_rules.py` (30 / 30, B = ORB only, phase flips at 10:00, MOMENTUM signal at 10:04).

## The stop must hold 30 seconds; Schwab's net moves back to 40 cents (22 Dec 2026)

Micah: "the exit is too sensitive. Trend is going up but getting out for small losses instead of holding" -> "add the confirmation.
Move the Schwab stop back to 40 cents." The only exits that book a loss were the bot's +0.30 stop (on a single tick for B and C) and
the stop-limit resting at Schwab at the same +0.30: on a 0.10-0.20-wide market one wide print took the trade out.

- `STOP_CONFIRM_TIME_SEC = 30` in the Schwab 0DTE configs (Micah and Dawson): the mid must sit at or past entry + 0.30 for 30 real
  seconds before the bot closes (log line `STAGE0 STOP candidate for Ns/30s`); a dip back under the stop resets the clock. A collapse
  to 3x the distance (entry + 0.90, `STOP_HOLD_EMERGENCY_MULT`) still exits on the tick. F already confirmed 30 s (7 Oct).
- `B_STOP_LOSS = 0.40` (C inherits): the stop-limit resting at Schwab triggers at entry + 0.40, limit + 0.55 -- the safety net if the
  bot is down. At +0.30 Schwab would have fired on the very print the bot is now waiting out.
- Worst case per contract: about $30-35 on a confirmed stop, $40-45 if the bot is down and Schwab's net catches it. Everything else
  in the 17 Dec ladder is unchanged. Alpaca paper keeps 0 / 0.50 (both listed in `tools/check_sync.py`).
- Guard test: `tests/test_schwab_adoption_rules.py` (1.00 credit rests 0.40 / 1.40 / 1.55; 1.30 held 30 s closes, a dip resets the
  clock, 1.90 closes at once).

## Dawson restarts himself at 08:25; Micah runs 45DTE only (21 Dec 2026)

Micah: "I want Dawson to restart at 8:25 am every day so I don't have to start him, like Ronnie does, so they can just keep going
and I just have to check in and restart for updates. I then want to set up Micah to run ONLY 45DTE like Ronnie and select the
account to run from."

### `run_daily.cmd` (the 0DTE folders)

The 0DTE bot ends its own day at the hard stop (13:00 ET) and exits; `run_daily.py` is the window that stays up and starts it again.
In `schwab\Dawson\0dte` (Command Prompt), once:

    run_daily.cmd

- Every weekday at **08:25 by the PC's clock** it runs `python scheduler.py` and waits for it. Started later than 08:25 on a weekday
  with the day still on, it starts the bot at once (the bot handles a late start). `run_daily.cmd --at 08:20` moves the time.
- Exit 0 (the bot ended its day: hard stop, the 2.5% goal, a weekend start) -> waits for the next weekday. Exit 2 (another copy of the
  bot already runs) -> the same, and says so. Any other exit before 13:00 ET (a crash, a broker error, the clock check) -> starts it
  again 60 s later, at most 3 times a day; the bot re-adopts its positions from its state file.
- **Ctrl+C once** in that window: the bot closes what it holds and exits as it always did on Ctrl+C, then the wrapper stops without
  restarting anything. Wait for both. To update: Ctrl+C, `git pull origin main`, `run_daily.cmd`.
- One wrapper per folder (`logs\run_daily_dawson.lock`); every start and exit is appended to `logs\run_daily.log`. Weekends are
  skipped by the wrapper; on a market holiday the bot itself finds nothing to do.
- To survive a reboot without a hand start, a Task Scheduler entry that runs the file at log on (Command Prompt, as Micah):
  `schtasks /create /tn "Dawson 0DTE" /tr "C:\Users\Micah\Trading-Automation\schwab\Dawson\0dte\run_daily.cmd" /sc onlogon /rl limited`
  (`schtasks /delete /tn "Dawson 0DTE"` removes it). The entry opens the window at log on; the wrapper then waits for 08:25.
- Tests: `tests/test_run_daily.py` (the schedule, the late start, the restart rules, Ctrl+C) with a fake clock and a fake process.

### Micah's folder: 45DTE only

- `schwab\Micah\0dte` is **not started any more**: Dawson is the live 0DTE bot. The folder stays in the repo -- it is the primary copy
  of the shared 0DTE code (Dawson is its byte clone) and the place login A is renewed (`python schwab_login.py --force` there, which
  Micah's 45DTE and Dawson's 0DTE both pick up). Do not delete it.
- `schwab\Micah\45DTE` runs like Ronnie's: one window, `python run_45dte.py`, left up for weeks. To go live, in that folder:
  1. `.env`: `SCHWAB_MODE=live` and `SCHWAB_LIVE_ORDERS=true` (same app key / secret as `..\0dte\.env`; no `SCHWAB_TOKEN_PATH` line).
  2. `python schwab_select_account.py` and pick Micah's account (type its last 4 digits to confirm). It refuses an account another
     person's bot is on (Dawson's); Micah's own 0DTE selection does not count against it. `--show` prints what `.env` holds now.
  3. `python run_45dte.py`. The START OF DAY report must read `account ...<Micah's digits> | token ...\Micah\0dte\token.json`.
- No code changed for this: the folder already holds only the 45DTE bot and the selector (1 Dec). Still true and still unbuilt for
  45DTE: no capital or contract cap (the tiers start at 3 contracts, 4% of equity per trade), and the official P/L is booked on the
  tick before the exit (`EXIT_PNL_BASIS = "prev_tick"`), not the fill.

## 45DTE: nothing closes a position but the 50% target or a hand close (17 Dec 2026)

Micah: "Ronnie also: no closing losing trades. Once open they stay open until 50% max profit is hit or I close them manually."
The Schwab 45DTE bots already had no DTE force-close and no max-loss stop (2 Oct); what could still sell was the profit-floor
trail (armed 20% of the way to max profit, out on a 5-cent give-back).

- `PROFIT_FLOOR_ENABLED = False` in `schwab\Micah\45DTE\config_45dte.py`, cloned byte for byte to `schwab\Ronnie\45DTE` and the paper
  `schwab\45DTE` -- so Micah's own 45DTE bot gets it too (the three folders share one config by design). The only exit left is the
  GTC buy-to-close resting at Schwab at 50% of max profit; a hand close in thinkorswim is picked up by the external sync as before.
  Under-water positions ride to the target or to expiration (the circuit breaker still counts realized max losses).
- Alpaca 45DTE paper keeps its floor (listed in `tools/check_sync.py`). Guard test: `tests/test_schwab_exit_rules.py` (a 5-cent
  give-back and a reversal through entry sell nothing).

## The exit ladder (17 Dec 2026)

Micah, after one day on the 16 Dec "target 0.30 / floor at 0.20" setup: "target 60 cent profit. 30 cent loss. once 20 cent profit
is hit if retraces to 15 get out at 15. then once 30 cent profit is hit get out at 30 cent profit IF it's been more than 5 minutes
since opening the trade, otherwise let it run. if running either hit 60 cent target or wait for 5 cent profit retrace and get out
there." On a $5 spread, in the Schwab 0DTE configs (Micah and Dawson):

| level | what happens | knob |
|---|---|---|
| -0.30 | stop, marketable the tick it prints; the stop-limit resting at Schwab sits there too | `STAGE0_STOP_PCT 0.06`, `B_STOP_LOSS 0.30` |
| +0.20 | arms a floor at +0.15: a retrace to +0.15 closes (`STAGE1_FLOOR`) | `STAGE1_ARM_PCT 0.04`, `STAGE1_FLOOR_PCT 0.03` |
| +0.30 | decided once, the tick it first prints: trade older than 5 minutes -> closed at once (`STAGE2_TAKE_PROFIT`); younger -> a runner | `STAGE2_TARGET_PCT 0.06`, `STAGE2_TAKE_PROFIT_AFTER_MIN 5` |
| runner | out at the buy-to-close resting at Schwab at credit - 0.60, or on a 5-cent give-back from the best mid (`STAGE3_TRAIL`); the +0.15 floor stays underneath | `B_PROFIT_TARGET 0.60`, `STAGE3_TRAIL_PCT 0.01`, `STAGE3_TRAIL_RAW True` |

- Nothing else closes a trade: no 2-minute structure read, no indicator read (`EXIT_REVERSAL_MODE "off"`), no stage-2 floor. The
  0.25 stage-1 trail stays in the file but sits above the floor and never fires first. F runs the same ladder on its own width.
- A runner stays a runner: the 5-minute test is made once, when +0.30 first prints. The +0.30 close and the trail close work two
  orders at the mid + 0.05, then go marketable, so expect a few cents of slippage on them; the resting target fills at exactly
  credit - 0.60.
- Shared code: `position_manager.py` gained `STAGE2_TAKE_PROFIT_AFTER_MIN` (the timer; the runner flag `stage2_runner` is saved
  with the position, so a restart keeps a runner running) and `STAGE3_TRAIL_RAW` (a plain trail off the raw best instead of the
  held-best ratchet). Alpaca paper keeps the 18 Nov package (both knobs off there; the five differences are listed in
  `tools/check_sync.py`). The 16 Dec `STAGE1_FLOOR_AT_ARM` switch stays in the code, off everywhere.
- Tests: `Alpaca/0DTE/tests/test_staged_exit.py` (the ladder on the knobs, and the 18 Nov behaviour with them off),
  `tests/test_schwab_adoption_rules.py` (the shipped ladder end to end: floor at 0.85, runner at 10:04 out at 0.65, +0.30 at
  10:10 taken; a 1.00 credit rests 0.40 / 1.30 at Schwab).

## One stop at 30 cents (8 Dec 2026); opening range 30 minutes

Micah: "I lost $45 today on 1 trade, that stop needs to be tighter" -> "1 stop loss: the stop loss is 30 cents loss and then get
out. Make opening range 15 minutes after open." The bot's stop was $0.40 on a $5 spread (`STAGE0_STOP_PCT` 0.08) and the resting
stop-limit at Schwab sat another 10 cents behind it (`B_STOP_LOSS` 0.50); the $0.40 stop plus the marketable close's slippage was
the $45.

- `STAGE0_STOP_PCT = 0.06` in the Schwab 0DTE configs (Micah and Dawson): the bot's stop is entry + $0.30 on a $5 spread, straight
  to the market the tick it prints (B and C confirm nothing; F keeps its 60-second entry hold and 30-second confirm). F's stop
  scales with its own width (0.06 x width, floor $0.05), so its entry gate (`F_MAX_QUOTE_SPREAD_STOP_RATIO`) is tighter too.
- `B_STOP_LOSS = 0.30` (C, D, E inherit it; `STOP_LOSS` for A was 0.30 already): the stop-limit resting at Schwab triggers at the
  SAME entry + $0.30, its limit 15 cents above (0.45 over entry). One stop level, whichever side fires first; the bot cancels the
  resting order before its own close, and books the broker's fill if the resting stop went first.
- Expect the booked loss to land a few cents past $0.30 (a marketable close pays the spread), so about $30-35 on one contract. The
  2.5% daily loss limit ($25 on the $1,000 cap) is on the realized P/L, so one stop-out still ends the day.
- Opening range: 15 minutes for part of 8 Dec, then Micah: "make the opening range 30 minutes" -- `OPENING_RANGE_MINUTES = 30` and
  `OVERNIGHT_ENTRY_END_MIN = 30`, the 4 Dec window again (09:30-10:00 ET, breaks from 10:00, 2-minute confirm at 10:04, earliest B
  entry about 10:04 ET / 09:04 Central). Same values as Alpaca paper. B still trades the ORB only. Alpaca paper keeps the $0.40 /
  0.50 stops (both listed in `tools/check_sync.py`).
- Guard tests: `tests/test_schwab_adoption_rules.py` (30 / 30, phase flips at 10:00, MOMENTUM signal at 10:04; one stop: a 1.00
  credit rests 0.40 / 1.30 / 1.45 at Schwab and the bot stops at 1.30, not 1.29).

## 2.5% daily goal, then the day ends (7 Dec 2026)

Micah: "change 0DTE to target 2.5% a day and then end. I had $25 on 1000 and then lost it to a negative $15 before fees. I need
to keep that from happening again." The 5% target of 12 Nov only stopped NEW entries once $50 was banked, so +$25 was never a stop
and the open trade rode its own exits back down.

- `DAILY_PROFIT_TARGET_PCT = 0.025` in the Schwab 0DTE configs (Micah and Dawson): $25 on the $1,000 capital cap (2.5% of the day's
  start equity, which is the capital cap when it is on).
- `DAILY_PROFIT_TARGET_CLOSES_DAY = True`: every tick, after the open trades are marked, the bot adds its banked P/L and its open
  trades' marks. The moment the sum reaches the goal it runs the hard-stop routine -- cancel its orders, close everything
  marketable (reason `PROFIT_TARGET_FORCE_CLOSE`), write the end-of-day report -- and stops for the day. The log line is
  `DAILY PROFIT TARGET reached: banked ... + open ... >= goal ...`, the journal event `DAILY_PROFIT_TARGET_HIT`.
- The goal is latched in the day state (`goal_hit`): the day stays over after a restart, and even when the close fills a little
  under the goal (the marks are mids; the close pays the spread). The skip reason is then `DAILY_PROFIT_TARGET reached at HH:MM:SS:
  the day is over`.
- The start-of-day report says so: `profit target $25.00 (2.5%): everything is closed and the day ends once banked + open P/L
  reaches it`. Alpaca paper keeps no target (the knob is off there; both listed in `tools/check_sync.py`).
- Tests: `tests/test_scheduler.py` (closes and ends at the goal; without the knob only new entries stop), `tests/test_risk.py`
  (the latch), `tests/test_schwab_adoption_rules.py` (the shipped 2.5% / True).
