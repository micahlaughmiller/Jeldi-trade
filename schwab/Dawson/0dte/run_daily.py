"""Start the 0DTE bot every trading morning at a set time, and start it again if it dies mid-day.

2026-12-21 (Micah: "I want Dawson to restart at 8:25 am every day so I don't have to start him, like Ronnie does, so they can just
keep going and I just have to check in and restart for updates"). The 45DTE bot runs for weeks in one window; the 0DTE bot ends
its own day at the hard stop (13:00 ET) and exits, so somebody had to start it every morning. This wrapper is the window that stays
up. Start it once, in this folder:

    python run_daily.py              # the bot now if the day is still on, then every weekday at 08:25 by this PC's clock
    python run_daily.py --at 08:20   # a different start time (HH:MM, this PC's clock)
    run_daily.cmd                    # the same, for a shortcut or a Task Scheduler "at log on" entry

What it does, forever:
  1. waits for the next weekday START time (today's, if it has not passed; a weekday start after it, with the day still on, starts
     the bot at once -- the bot handles a late start itself),
  2. runs `python scheduler.py` here and waits for it to exit,
  3. then, by the bot's exit code:
       0           the bot ended its day (hard stop, daily goal, weekend start)  -> wait for the next weekday
       2           another copy of the bot is already running                     -> wait for the next weekday, and say so
       anything else, before 13:00 ET (a crash, a broker error, the clock check) -> start it again RESTART_DELAY_SEC later,
                   at most MAX_RESTARTS_PER_DAY times a day (the bot re-adopts its positions from its state file);
                   after that, or after 13:00 ET                                 -> wait for the next weekday
Ctrl+C in this window reaches the bot too: it closes what it holds and exits (its normal Ctrl+C path), then this wrapper stops
without restarting anything. Press it ONCE and wait for both to finish. To update: Ctrl+C, `git pull origin main`, `run_daily.cmd`.
One wrapper per folder (logs/run_daily_<name>.lock, like the bot's own lock). Every start and exit is appended to logs/run_daily.log.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time as _time
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
DEFAULT_AT = time(8, 25)
HARD_STOP_ET = time(13, 0)         # the bot's own FORCE_CLOSE_TIME; after it a dead bot is not restarted
RESTART_DELAY_SEC = 60
MAX_RESTARTS_PER_DAY = 3
WAIT_CHUNK_SEC = 30                # how often the waiting loop wakes up (Ctrl+C stays responsive)
EXIT_ENDED_DAY = 0
EXIT_ALREADY_RUNNING = 2


def parse_at(text: str) -> time:
    try:
        hh, mm = text.strip().split(":")
        at = time(int(hh), int(mm))
    except (ValueError, AttributeError):
        raise SystemExit(f"--at must be HH:MM on a 24-hour clock, not {text!r}")
    return at


def is_weekday(d: datetime) -> bool:
    return d.weekday() < 5


def next_start(now_local: datetime, at: time) -> datetime:
    """The next weekday START time strictly after now_local (today's if it is still ahead)."""
    candidate = now_local.replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)
    if candidate <= now_local or not is_weekday(candidate):
        candidate = (candidate + timedelta(days=1)).replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)
        while not is_weekday(candidate):
            candidate += timedelta(days=1)
    return candidate


def day_is_on(now_et: datetime) -> bool:
    """A weekday before the bot's hard stop: a bot started now still has a day to run (or positions to manage)."""
    return is_weekday(now_et) and now_et.time() < HARD_STOP_ET


def start_now(now_local: datetime, now_et: datetime, at: time) -> bool:
    """Started after today's START time on a weekday whose day is still on: run the bot at once instead of waiting a day."""
    return is_weekday(now_local) and now_local.time() >= at and day_is_on(now_et)


def after_exit(code: int, now_et: datetime, restarts_today: int) -> tuple[str, str]:
    """('restart' | 'wait', reason) for a bot that just exited with `code`."""
    if code == EXIT_ENDED_DAY:
        return "wait", "the bot ended its day (exit 0)"
    if code == EXIT_ALREADY_RUNNING:
        return "wait", "another copy of the bot is already running (exit 2): this wrapper did not start it and will not restart it"
    if not day_is_on(now_et):
        return "wait", f"exit {code} after the hard stop ({HARD_STOP_ET.strftime('%H:%M')} ET): nothing left to run today"
    if restarts_today >= MAX_RESTARTS_PER_DAY:
        return "wait", f"exit {code}, and it has already been restarted {restarts_today} times today (MAX_RESTARTS_PER_DAY): giving up for today"
    return "restart", f"exit {code} before the hard stop: starting it again in {RESTART_DELAY_SEC} s"


class Runner:
    """The loop, with the clock, the sleep, the launch and the log injectable (tests drive it without processes or waiting)."""

    def __init__(self, at: time, et, launch: Callable[[], "subprocess.Popen"], log: Callable[[str], None],
                 clock_local: Callable[[], datetime] = datetime.now, clock_et: Callable[[], datetime] | None = None,
                 sleep: Callable[[float], None] = _time.sleep):
        self.at = at
        self.et = et
        self.launch = launch
        self.log = log
        self.clock_local = clock_local
        self.clock_et = clock_et or (lambda: datetime.now(et))
        self.sleep = sleep
        self.proc: subprocess.Popen | None = None
        self.restarts: dict = {}        # date -> restarts made that day

    def wait_until(self, when: datetime) -> None:
        self.log(f"waiting until {when.strftime('%a %Y-%m-%d %H:%M')} (this PC's clock) to start the bot")
        while True:
            remaining = (when - self.clock_local()).total_seconds()
            if remaining <= 0:
                return
            self.sleep(min(WAIT_CHUNK_SEC, remaining))

    def run_bot_once(self) -> int:
        self.log("starting the bot: python scheduler.py")
        self.proc = self.launch()
        try:
            code = self.proc.wait()
        except KeyboardInterrupt:
            self.log("Ctrl+C: the bot is closing what it holds and exiting -- waiting for it; nothing will be restarted")
            code = self.proc.wait()
            self.log(f"the bot exited ({code}); this wrapper stops now")
            raise
        self.log(f"the bot exited with code {code}")
        return code

    def cycle(self, first: bool) -> None:
        """One start of the bot: wait for its time (or start now on the first cycle, if the day is on), run it, decide what is next."""
        now_local, now_et = self.clock_local(), self.clock_et()
        if not (first and start_now(now_local, now_et, self.at)):
            self.wait_until(next_start(now_local, self.at))
        code = self.run_bot_once()
        today = self.clock_et().date()
        action, reason = after_exit(code, self.clock_et(), self.restarts.get(today, 0))
        self.log(reason)
        while action == "restart":
            self.restarts[today] = self.restarts.get(today, 0) + 1
            self.sleep(RESTART_DELAY_SEC)
            code = self.run_bot_once()
            action, reason = after_exit(code, self.clock_et(), self.restarts.get(today, 0))
            self.log(reason)

    def run_forever(self, max_cycles: int | None = None) -> None:
        cycles = 0
        try:
            while max_cycles is None or cycles < max_cycles:
                self.cycle(first=(cycles == 0))
                cycles += 1
        except KeyboardInterrupt:
            self.log("stopped by Ctrl+C")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start the 0DTE bot every weekday morning; restart it if it dies before the hard stop.")
    parser.add_argument("--at", default=DEFAULT_AT.strftime("%H:%M"), help="start time, HH:MM on this PC's clock (default 08:25)")
    args = parser.parse_args(argv)
    at = parse_at(args.at)

    sys.path.insert(0, str(HERE))
    import config                    # noqa: E402  -- the folder's own config: its time zone and trader name
    import instance_lock             # noqa: E402

    log_dir = HERE / getattr(config, "LOG_DIR", "logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "run_daily.log"

    def log(msg: str) -> None:
        line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} run_daily [{config.TRADER_NAME}] {msg}"
        print(line, flush=True)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    ok, holder = instance_lock.acquire(log_dir, f"run_daily_{config.TRADER_NAME.lower()}")
    if not ok:
        log(f"another run_daily already watches this folder ({holder}); not starting a second one")
        return 2
    if holder:
        log(f"wrapper lock not enforced: {holder}")

    def launch() -> subprocess.Popen:
        return subprocess.Popen([sys.executable, "scheduler.py"], cwd=str(HERE))

    log(f"up: the bot starts every weekday at {at.strftime('%H:%M')} (this PC's clock); Ctrl+C ONCE stops the bot and this wrapper")
    Runner(at, config.ET, launch, log).run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
