"""run_daily.py (2026-12-21, Micah: "I want Dawson to restart at 8:25 am every day so I don't have to start him"): the wrapper that
starts the 0DTE bot every weekday at a set time and starts it again if it dies before the hard stop. Driven here with a fake clock,
a fake process and a recording log -- no sleeping, no subprocess."""

from datetime import datetime, time, timedelta

import pytest

import config
import run_daily

ET = config.ET
AT = time(8, 25)


def local(d, hh, mm, ss=0):
    """This PC's clock (naive); 21 Dec 2026 is a Monday."""
    return datetime(2026, 12, d, hh, mm, ss)


def et(d, hh, mm, ss=0):
    return datetime(2026, 12, d, hh, mm, ss, tzinfo=ET)


def test_the_start_time_is_parsed_and_checked():
    assert run_daily.parse_at("8:25") == time(8, 25) and run_daily.parse_at("08:20") == time(8, 20)
    with pytest.raises(SystemExit):
        run_daily.parse_at("825")


def test_next_start_is_today_when_still_ahead_else_the_next_weekday():
    assert run_daily.next_start(local(21, 7, 0), AT) == local(21, 8, 25)           # Monday morning: today
    assert run_daily.next_start(local(21, 8, 25), AT) == local(22, 8, 25)          # exactly at the time: tomorrow
    assert run_daily.next_start(local(21, 10, 0), AT) == local(22, 8, 25)
    assert run_daily.next_start(local(25, 9, 0), AT) == local(28, 8, 25)           # Friday after the time: Monday
    assert run_daily.next_start(local(26, 9, 0), AT) == local(28, 8, 25)           # Saturday
    assert run_daily.next_start(local(27, 6, 0), AT) == local(28, 8, 25)           # Sunday before 08:25: still Monday


def test_a_late_start_runs_the_bot_at_once_only_on_a_weekday_with_the_day_still_on():
    assert run_daily.start_now(local(21, 10, 0), et(21, 11, 0), AT)
    assert not run_daily.start_now(local(21, 8, 0), et(21, 9, 0), AT)              # before 08:25: wait for it
    assert not run_daily.start_now(local(21, 12, 30), et(21, 13, 30), AT)          # after the 13:00 ET hard stop
    assert not run_daily.start_now(local(26, 10, 0), et(26, 11, 0), AT)            # Saturday


def test_what_happens_after_the_bot_exits():
    on, off = et(21, 10, 30), et(21, 13, 5)
    assert run_daily.after_exit(0, on, 0)[0] == "wait"                              # ended its day (hard stop, daily goal, weekend)
    assert run_daily.after_exit(2, on, 0)[0] == "wait"                              # another copy runs
    assert run_daily.after_exit(1, on, 0)[0] == "restart"                           # crashed / broker error with the day still on
    assert run_daily.after_exit(3, on, 2)[0] == "restart"
    assert run_daily.after_exit(1, on, 3)[0] == "wait"                              # the third restart was the last
    assert run_daily.after_exit(1, off, 0)[0] == "wait"                             # after the hard stop: tomorrow


class FakeProc:
    """A bot run: exits with `code` after `seconds` of fake time; `interrupt` makes the first wait raise KeyboardInterrupt."""

    def __init__(self, code, seconds, advance, interrupt=False):
        self.code, self.seconds, self.advance, self.interrupt = code, seconds, advance, interrupt

    def wait(self):
        self.advance(self.seconds)
        if self.interrupt:
            self.interrupt = False
            raise KeyboardInterrupt
        return self.code


def make_runner(runs, start_local, start_et):
    """runs: list of (exit code, seconds the bot ran[, interrupt]). The local and ET clocks move together."""
    clock = {"local": start_local, "et": start_et}
    lines, launches = [], []

    def advance(sec):
        clock["local"] += timedelta(seconds=sec)
        clock["et"] += timedelta(seconds=sec)

    def launch():
        launches.append(clock["et"])
        spec = runs.pop(0)
        return FakeProc(spec[0], spec[1], advance, *(spec[2:]))

    runner = run_daily.Runner(AT, ET, launch, lines.append, clock_local=lambda: clock["local"],
                              clock_et=lambda: clock["et"], sleep=advance)
    return runner, lines, launches, clock


def test_a_morning_start_waits_for_0825_and_a_normal_end_waits_for_the_next_weekday():
    # this PC on Central time: 08:25 local is 09:25 ET
    runner, lines, launches, clock = make_runner([(0, 3.5 * 3600), (0, 3.5 * 3600)], local(21, 7, 0), et(21, 8, 0))
    runner.run_forever(max_cycles=2)
    assert launches == [et(21, 9, 25), et(22, 9, 25)]                               # Monday 08:25, then Tuesday 08:25
    assert runner.restarts == {}
    assert any("waiting until Mon 2026-12-21 08:25" in l for l in lines) and any("ended its day" in l for l in lines)


def test_friday_rolls_to_monday():
    runner, lines, launches, clock = make_runner([(0, 3600)], local(25, 10, 0), et(25, 11, 0))   # Friday, day still on
    runner.run_forever(max_cycles=1)
    assert launches == [et(25, 11, 0)]                                              # started at once
    assert run_daily.next_start(clock["local"], AT) == local(28, 8, 25)             # and the next one is Monday


def test_a_crash_before_the_hard_stop_is_restarted_a_minute_later_at_most_three_times():
    runner, lines, launches, clock = make_runner([(1, 600), (1, 10), (1, 10), (1, 10), (1, 10)], local(21, 10, 0), et(21, 11, 0))
    runner.run_forever(max_cycles=1)
    assert len(launches) == 4 and launches[1] == et(21, 11, 11)                      # 10 min run + 60 s delay
    assert runner.restarts == {et(21, 0, 0).date(): 3}
    assert any("giving up for today" in l for l in lines)


def test_a_crash_after_the_hard_stop_or_a_second_copy_is_not_restarted():
    runner, lines, launches, clock = make_runner([(1, 2.5 * 3600)], local(21, 10, 0), et(21, 11, 0))   # dies at 13:30 ET
    runner.run_forever(max_cycles=1)
    assert len(launches) == 1 and runner.restarts == {} and any("after the hard stop" in l for l in lines)
    runner, lines, launches, clock = make_runner([(2, 5)], local(21, 10, 0), et(21, 11, 0))
    runner.run_forever(max_cycles=1)
    assert len(launches) == 1 and any("already running" in l for l in lines)


def test_ctrl_c_waits_for_the_bot_to_finish_and_restarts_nothing():
    runner, lines, launches, clock = make_runner([(0, 20, True)], local(21, 10, 0), et(21, 11, 0))
    runner.run_forever()                                                            # would loop forever without the Ctrl+C
    assert len(launches) == 1
    assert any("Ctrl+C: the bot is closing" in l for l in lines) and lines[-1].endswith("stopped by Ctrl+C")
