"""Schwab-only: this folder's real (un-pinned) ADOPT_UNTRACKED_SPXW. The shared tests pin it to the Alpaca
default; this guards the value each broker folder actually ships with."""

import config


def test_schwab_adoption_default():
    assert config.ADOPT_UNTRACKED_SPXW is False
    assert config.ADOPT_UNTRACKED_STOCK is False                 # 2026-10-15: F never adopts a stock leg it did not open on the shared account


def test_the_shipped_strategies_and_open_cap():
    """2026-10-15: Schwab 0DTE trades B and F, one trade open at a time (live go-live); 2026-11-12: C as well. Run with SCHWAB_MODE=sim,
    the shipped default."""
    assert config.STRATEGIES == ("B", "C", "F") and "F" in config.STOCK_STRATEGIES
    assert config.MAX_OPEN_POSITIONS_TOTAL == 1


def test_the_shipped_daily_limits():
    """2026-10-15: F follows the loss limit like B (nothing exempt); 2026-11-12: acceptable daily loss 2.5%, daily goal 5%;
    2026-12-07: daily goal 2.5% and reaching it ends the day."""
    assert config.DAILY_LOSS_LIMIT_PCT == 0.025
    assert config.DAILY_LOSS_LIMIT_EXEMPT == ()
    assert config.DAILY_PROFIT_TARGET_PCT == 0.025
    assert config.DAILY_LOSS_BASIS == "bot"                       # not the account's value: it also holds hand trades and the 45DTE bot


def test_the_shipped_trade_limits():
    """2026-11-12 (edited on GitHub): 3 trades a day per strategy and across all of them, 2 consecutive losses, A's own 3 / 2 / 10-minute
    limits, STOP_LOSS 0.30 -- Strategy A's stop: B, C and F still read B_STOP_LOSS."""
    assert config.MAX_TRADES_PER_DAY == 3 and config.MAX_TRADES_TOTAL_PER_DAY == 3 and config.MAX_CONSECUTIVE_LOSSES == 2
    assert config.LIMITS_BY_STRATEGY["A"] == {"MAX_TRADES_PER_DAY": 3, "MAX_CONSECUTIVE_LOSSES": 2, "COOLDOWN_MIN": 10}
    assert config.STOP_LOSS == 0.30 and config.B_STOP_LOSS == 0.40 and config.C_STOP_LOSS == config.B_STOP_LOSS   # 2026-12-22: Schwab's net at +0.40
    assert config.MAX_TRADES_PER_DAY_SHARED == {("B", "C"): 3}                       # B and C: at most 3 trades a day between them


def test_the_shipped_close_pricing():
    """2026-11-16 (Micah: "buy the mid or plus 5 cents of mid"): a profit exit works two orders at the mid + 0.05 on the grid, then goes
    marketable; a stop / hard stop / flatten is marketable at once. The exit rules themselves are unchanged (arm at $0.20)."""
    assert config.CLOSE_PRICE_BASIS == "mid" and config.CLOSE_MID_OFFSET == 0.05 and config.CLOSE_MID_ATTEMPTS == 2
    assert config.CLOSE_SLIPPAGE == 0.03 and config.CLOSE_URGENT_REASON_KEYWORDS == ("STOP", "FORCE", "FLATTEN", "INTERRUPT")


def test_the_shipped_exit_ladder(tmp_path):
    """2026-12-17 (Micah): "target 60 cent profit. 30 cent loss. once 20 cent profit is hit if retraces to 15 get out at 15. then once
    30 cent profit is hit get out at 30 cent profit IF it's been more than 5 minutes since opening the trade, otherwise let it run. if
    running either hit 60 cent target or wait for 5 cent profit retrace and get out there." On the shipped Schwab config, a 1.00
    credit on a $5 width entered at 10:00 rests 0.40 / 1.40 at the broker; no structure read. The 18 Nov runner package stays on
    Alpaca paper."""
    import pytest
    from conftest import et
    from fake_broker import FakeBroker
    from journal import Journal
    from position_manager import PositionManager
    from test_staged_exit import TODAY, flat, open_spread, rising, tick, two_min
    assert config.B_PROFIT_TARGET == 0.60 and config.C_PROFIT_TARGET == 0.60 and config.B_STOP_LOSS == 0.40
    assert config.STAGE0_STOP_PCT == 0.06 and config.STAGE1_ARM_PCT == 0.04 and config.STAGE1_FLOOR_PCT == 0.03
    assert config.STAGE1_FLOOR_AT_ARM is False and config.STAGE2_TARGET_PCT == 0.06 and config.STAGE2_FLOOR_ENABLED is False
    assert config.STAGE2_TAKE_PROFIT_AFTER_MIN == 5 and config.STAGE3_TRAIL_PCT == 0.01 and config.STAGE3_TRAIL_RAW is True
    assert config.EXIT_REVERSAL_MODE == "off" and config.STAGED_EXIT_ENABLED is True
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "RESTING_EXIT_POLL_SEC", 0, raising=False)
    mp.setattr(config, "RESTING_EXIT_CANCEL_WAIT_SEC", 0, raising=False)
    mp.setattr(config, "QUOTE_JUMP_SANITY_PCT", None, raising=False)
    try:
        broker = FakeBroker(equity=10_000, today=TODAY)
        broker.supports_resting_exits = True
        broker.set_chain("P", {7450.0: (2.4, 2.6), 7445.0: (1.4, 1.6)})
        pm = PositionManager(broker, Journal(tmp_path, "TEST"))
        p = open_spread(pm, broker, strategy="B", qty=1, credit=1.00, width=5.0)
        assert (p.target_price, p.stop_price) == (0.40, 1.40)                                   # resting at Schwab: +0.60 target, -0.40 net
        assert tick(pm, et(10, 1), 0.80, flat()) == [] and p.stage1_armed                      # +0.20: floor at +0.15
        broken = two_min([(100, 101, 99.5, 100.8), (100.8, 101.5, 100.2, 101.2), (101.2, 101.8, 100.9, 101.5), (101.5, 101.9, 99.0, 99.3)])
        assert pm.on_tick(et(10, 2), {"B": 0.84}, rising(), None, broken) == []                 # +0.16 and a broken structure: holds
        floor = tick(pm, et(10, 3), 0.85, flat())                                              # +0.15: out
        p = open_spread(pm, broker, strategy="B", qty=1, credit=1.00, width=5.0)
        assert tick(pm, et(10, 4), 0.70, flat()) == [] and p.stage2_runner                     # +0.30 at 4 min: runs
        assert tick(pm, et(10, 7), 0.60, flat()) == [] and tick(pm, et(10, 8), 0.64, flat()) == []
        trail = tick(pm, et(10, 9), 0.65, flat())                                              # 5 cents off the +0.40 best: out
        p = open_spread(pm, broker, strategy="B", qty=1, credit=1.00, width=5.0)
        taken = tick(pm, et(10, 10), 0.70, flat())                                             # +0.30 at 10 min: taken
    finally:
        mp.undo()
    assert floor and floor[0]["exit_reason"] == "STAGE1_FLOOR"
    assert trail and trail[0]["exit_reason"] == "STAGE3_TRAIL"
    assert taken and taken[0]["exit_reason"] == "STAGE2_TAKE_PROFIT"


def test_the_shipped_exit_booking_and_resting_exits():
    """2026-11-06: a real account's result is the fill, and the exit rests at Schwab as an OCO right after the entry fills."""
    assert config.EXIT_PNL_BASIS == "fill"
    assert config.RESTING_EXITS is True
    assert config.RESTING_STOP_LIMIT_PCT_OF_WIDTH == 0.03 and config.RESTING_EXIT_MAX_ATTEMPTS == 2


def test_the_shipped_data_source_and_opening_range():
    """2026-11-10: live Schwab data for everything. 2026-12-08 (Micah: "make the opening range 30 minutes", after 15 minutes earlier
    that day): the 30-minute opening range, breaks tradable from 10:00 ET (09:00 Central); B still trades the opening-range
    breakout only -- no ON_BREAK entries while the range forms."""
    assert config.SPX_CANDLE_SOURCE == "schwab" and config.SPX_SCHWAB_SYMBOL == "$SPX"
    assert config.OPENING_RANGE_MINUTES == 30 and config.OVERNIGHT_ENTRY_END_MIN == 30
    assert config.SETUPS_BY_STRATEGY["B"] == ("ORB",) and config.SETUPS_BY_STRATEGY["C"] == ("ES_BREAK",)
    from datetime import datetime
    import strategy
    t = lambda h, m: datetime(2026, 12, 8, h, m, tzinfo=config.ET)
    assert strategy.phase(t(9, 59)) == strategy.Phase.OVERNIGHT_ONLY and strategy.phase(t(10, 0)) == strategy.Phase.ORB_ONLY


def test_schwab_runs_the_orb_machine_on_2_minute_candles_and_confirms_a_break_by_1004():
    """2026-11-24: the ORB machine runs on 2-minute candles. 2026-12-08: with the 30-minute range the 10:00-10:02 candle breaks the
    range and the 10:02-10:04 candle confirms it: the signal fires at 10:04 (09:50 with a 15-minute range)."""
    from datetime import datetime, timedelta
    import pandas as pd
    import market_data
    import scheduler
    import strategy
    assert config.ORB_CANDLE_INTERVAL == "2m" and config.ORB_SETUP_TIMEOUT_CANDLES == 15
    assert config.OPENING_RANGE_MINUTES == 30
    ET = config.ET

    def t(h, m):
        return datetime(2026, 11, 24, h, m, tzinfo=ET)

    bot = scheduler.Bot.__new__(scheduler.Bot)
    bot.orb = strategy.Levels(6700.0, 6690.0, t(10, 0))
    bot.orb_setup = strategy.OrbSetup(6700.0, 6690.0)
    bot.last_orb_candle = None
    rows = [(t(9, 30 + 2 * i), 6695.0, 6699.0, 6691.0, 6695.0) for i in range(15)]         # 09:30..09:58 inside the range
    rows += [(t(10, 0), 6698.0, 6704.0, 6697.0, 6703.0)]                                     # 10:00-10:02 closes above 6700: armed
    frame = lambda rows: pd.DataFrame([{"open": o, "high": h, "low": l, "close": c, "volume": 1.0} for _, o, h, l, c in rows],
                                      index=pd.DatetimeIndex([r[0] for r in rows]))
    data = {"f": frame(rows)}
    import pytest
    mp = pytest.MonkeyPatch()
    mp.setattr(market_data, "get_candles", lambda *a, **k: data["f"])
    try:
        assert bot.orb_signal(t(10, 2) + timedelta(seconds=5)) is None and bot.orb_setup.state == strategy.OrbSetup.BROKEN
        data["f"] = frame(rows + [(t(10, 2), 6703.0, 6709.0, 6702.0, 6708.0)])               # 10:02-10:04 closes beyond the break close
        signal = bot.orb_signal(t(10, 4) + timedelta(seconds=5))
    finally:
        mp.undo()
    assert signal == (strategy.BULLISH, t(10, 2), strategy.MOMENTUM)


def test_schwab_stops_at_30_cents_after_30_seconds_with_schwabs_net_at_40(tmp_path):
    """2026-12-08 (Micah: "1 stop loss: 30 cents loss and then get out") + 2026-12-22 ("the exit is too sensitive ... add the
    confirmation. move the Schwab stop back to 40 cents"): on the shipped Schwab config a B spread sold at 1.00 on a $5 width
    rests target 0.40 (credit - 0.60) / stop 1.40 (limit 1.55) at the broker; the bot's own stop is 1.30 but a print there must
    hold 30 real seconds (a dip back below resets the clock); a collapse to 1.90 (3x the distance) exits on the tick."""
    import pytest
    from conftest import et
    from fake_broker import FakeBroker
    from journal import Journal
    from position_manager import PositionManager
    from test_staged_exit import TODAY, flat, open_spread, tick
    assert config.STAGED_EXIT_ENABLED is True and config.STAGE0_STOP_PCT == 0.06 and config.STAGE_EXIT_FLOOR == 0.05
    assert config.STOP_LOSS == 0.30 and config.B_STOP_LOSS == 0.40 and config.C_STOP_LOSS == 0.40
    assert config.STOP_CONFIRM_TIME_SEC == 30 and config.STOP_MIN_HOLD_SEC == 0 and config.STOP_HOLD_EMERGENCY_MULT == 3.0
    assert config.RESTING_EXITS is True and config.RESTING_STOP_LIMIT_PCT_OF_WIDTH == 0.03
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "RESTING_EXIT_POLL_SEC", 0, raising=False)
    mp.setattr(config, "RESTING_EXIT_CANCEL_WAIT_SEC", 0, raising=False)
    mp.setattr(config, "QUOTE_JUMP_SANITY_PCT", None, raising=False)
    try:
        broker = FakeBroker(equity=10_000, today=TODAY)
        broker.supports_resting_exits = True
        broker.set_chain("P", {7450.0: (2.4, 2.6), 7445.0: (1.4, 1.6)})
        pm = PositionManager(broker, Journal(tmp_path, "TEST"))
        p = open_spread(pm, broker, strategy="B", qty=1, credit=1.00, width=5.0)
        assert (p.target_price, p.stop_price, pm.resting_stop_limit(p)) == (0.40, 1.40, 1.55)
        assert broker.oco_calls and (broker.oco_calls[0]["target"], broker.oco_calls[0]["stop"], broker.oco_calls[0]["limit"]) == (0.40, 1.40, 1.55)
        assert tick(pm, et(10, 5, 0), 1.30, flat()) == []                                     # at the stop: the 30 s clock starts
        assert tick(pm, et(10, 5, 20), 1.35, flat()) == []
        assert tick(pm, et(10, 5, 25), 1.29, flat()) == []                                    # back under: the clock resets
        assert tick(pm, et(10, 5, 30), 1.30, flat()) == []                                    # a new 30 s starts
        assert tick(pm, et(10, 5, 59), 1.32, flat()) == []
        held = tick(pm, et(10, 6, 0), 1.31, flat())                                           # 30 s at/over the stop: closed
        p = open_spread(pm, broker, strategy="B", qty=1, credit=1.00, width=5.0)
        collapse = tick(pm, et(10, 7, 0), 1.90, flat())                                       # 3x the distance: no waiting
    finally:
        mp.undo()
    assert held and held[0]["exit_reason"] == "STOP_LOSS"
    assert collapse and collapse[0]["exit_reason"] == "STOP_LOSS"


def test_schwab_waits_10_minutes_after_any_close_before_any_strategy_opens_again():
    """2026-12-03 (Micah: "after the close of any trade i want to wait 10 min before opening another"): on the shipped Schwab config an F
    close at 10:30 holds B (and F) until 10:40; the Alpaca paper config keeps the knob off."""
    from datetime import datetime
    from risk_manager import RiskManager
    assert config.POST_CLOSE_COOLDOWN_MIN == 10
    rm = RiskManager(10_000)
    t = lambda h, m, s=0: datetime(2026, 12, 3, h, m, s, tzinfo=config.ET)
    rm.record_trade("F", 40.0, {"strategy": "F", "pnl": 40.0, "exit_time": t(10, 30), "setup": "ORB", "root": "AAPL"})
    assert rm.trading_allowed("B", now=t(10, 35), setup="ORB") == (False, "POST_CLOSE_COOLDOWN until 10:40:00 (F closed 10:30:00)")
    assert rm.trading_allowed("F", now=t(10, 39, 59), setup="ORB")[0] is False
    assert rm.trading_allowed("B", now=t(10, 40), setup="ORB") == (True, "OK")


def test_schwab_ends_the_day_at_a_2_5_percent_goal():
    """2026-12-07 (Micah: "target 2.5% a day and then end"): $25 on the $1,000 capital cap, measured on banked + open marks, and reaching
    it closes everything and ends the day (not only new entries)."""
    assert config.DAILY_PROFIT_TARGET_PCT == 0.025 and config.DAILY_PROFIT_TARGET_CLOSES_DAY is True
    assert config.DAILY_LOSS_LIMIT_PCT == 0.025 and config.LIVE_CAPITAL_FLOOR_USD == 1000.0
