import csv
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import bot
import engine
import market
import report
from engine import (CAPITAL, RISK, TRAIN, WARMUP, Account, Costs, Signal,
                    fit, required_start, signal, simulate)
from market import STEP, Bar, stamp


def series(start, n):
    return [Bar(start + i * STEP, 100, 100.1, 99.9, 100) for i in range(n)]


class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.account = Account(Costs())
        self.entry = Signal(105, 99, 100, .6, .015, True, True)
        self.model = "Odraz"

    def test_round_trip_costs_and_risk(self):
        a = self.account
        a.process(Bar(0, 100, 102, 99, 100), self.entry, self.model)
        self.assertLessEqual(a.basis, CAPITAL * engine.CAP)
        self.assertAlmostEqual(a.value(a.stop), CAPITAL * (1 - RISK))
        self.assertAlmostEqual(a.trades[0].price, 100.05)
        qty, mark = a.qty, a.value(100)
        a.process(Bar(12*STEP, 100, 100, 100, 100), self.entry, self.model)
        self.assertEqual(a.qty, 0)
        self.assertAlmostEqual(a.cash, mark)
        self.assertAlmostEqual(a.trades[-1].pnl, -qty * .1 - sum(x.fee for x in a.trades))
        self.assertAlmostEqual(a.trades[-1].pnl, a.cash - CAPITAL)
        _, gross, fees, slip, net = report.breakdown("Bot", a)
        self.assertAlmostEqual(gross, 0)
        self.assertAlmostEqual(slip + fees, -net)

    def test_stop_on_entry_candle(self):
        self.account.process(Bar(0, 100, 103, 90, 101), self.entry, self.model)
        self.assertEqual(self.account.qty, 0)
        self.assertAlmostEqual(self.account.cash, CAPITAL * (1 - RISK))
        self.assertEqual(self.account.trades[-1].reason, "Stop-loss")

    def test_gap_below_stop(self):
        a = self.account
        a.buy(0, 100, 0.1, self.model)
        a.process(Bar(STEP, 80, 105, 78, 105), self.entry, self.model)
        self.assertAlmostEqual(a.trades[-1].price, 80 * (1 - a.costs.slip))
        self.assertLess(a.cash, CAPITAL * (1 - RISK))
        self.assertEqual(len(a.trades), 2)

    def test_future_close_cannot_change_entry(self):
        start = stamp("2025-01-01")
        bars = series(required_start(start), TRAIN + WARMUP + 1)
        bars[-4] = Bar(start - 3*STEP, 100, 100, 96, 96.5)
        bars[-3] = Bar(start - 2*STEP, 96.5, 97, 96.3, 96.8)
        bars[-2] = Bar(start - STEP, 96.8, 97.5, 96.6, 97.4)
        bars[-1] = Bar(start, 110, 150, 110, 150)
        first = simulate(bars, start, fixed=self.model)
        self.assertAlmostEqual(first.account.trades[0].price, 110 * 1.0005)
        bars[-1] = Bar(start, 110, 110, 110, 110)
        self.assertEqual(first.account.trades, simulate(bars, start, fixed=self.model).account.trades)
        bars[-2] = Bar(start - STEP, 100, 104, 100, 101)
        self.assertFalse(signal(bars, len(bars)-1, self.model).enter)

    def test_fit_never_reads_test_period(self):
        n = TRAIN + WARMUP
        bars = series(0, n)
        baseline = fit(bars, n, Costs())
        bars.extend([Bar(n * STEP, 100, 100000, 99, 90000), Bar((n+1)*STEP, 90000, 91000, 2, 3)])
        self.assertEqual(fit(bars, n, Costs()), baseline)

    def test_daily_cutoff(self):
        a = self.account
        for i in range(91, 96):
            a.process(Bar(i * STEP, 100, 100, 100, 100), self.entry, self.model)
        self.assertEqual(a.qty, 0)
        self.assertEqual(a.trades[-1].reason, "Konec dne")
        self.assertEqual(a.trades[-1].t, 95 * STEP)
        late = Account(Costs())
        late.process(Bar(92*STEP, 100, 100, 100, 100), self.entry, self.model)
        self.assertFalse(late.trades)

    def test_daily_limit_cooldown_and_reset(self):
        a = self.account
        for i in range(20):
            a.process(Bar(i * STEP, 100, 106, 90, 104), self.entry, self.model)
        self.assertEqual([x.t for x in a.trades if x.side == "BUY"], [0, 4*STEP, 8*STEP])
        a.process(Bar(engine.DAY, 100, 100, 100, 100), self.entry, self.model)
        self.assertEqual(a.entries, 1)
        self.assertGreater(a.qty, 0)

    def test_fast_timeout_and_confirmed_target(self):
        a = self.account
        for i in range(5):
            a.process(Bar(i*STEP, 100, 105, 100, 100), self.entry, engine.FAST)
        self.assertEqual(a.trades[-1].reason, "Časový limit")
        b = Account(Costs())
        b.process(Bar(0, 100, 105, 100, 103), self.entry, self.model)
        self.assertGreater(b.qty, 0)
        b.process(Bar(STEP, 102, 102, 100, 101), Signal(105, 99, 103, 1, .01, True, True), self.model)
        self.assertEqual(b.trades[-1].reason, "Dosažení cíle")
        self.assertAlmostEqual(b.trades[-1].price, 102 * (1 - b.costs.slip))

class DataTests(unittest.TestCase):
    def test_worker_stop_and_replacement(self):
        with tempfile.TemporaryDirectory() as tmp, closing(market.connect(Path(tmp)/"db")) as db:
            bot.set_worker(db, "first")
            bot.set_worker(db, "second")
            self.assertFalse(bot.active_worker(db, "first"))
            self.assertTrue(bot.active_worker(db, "second"))
            bot.set_worker(db, "")
            self.assertFalse(bot.active_worker(db, "second"))

    def test_reject_gap_duplicate_and_invalid_prices(self):
        row = [0, "100", "103", "99", "101", 1, STEP-1]
        self.assertEqual(market.parse([row], 0), [Bar(0, 100, 103, 99, 101)])
        for rows, t in (([row], STEP), ([row, row], 0), ([], 0)):
            with self.assertRaises(ValueError):
                market.parse(rows, t)
        for low in (0, 102, float("nan")):
            with self.assertRaises(ValueError):
                Bar(0, 100, 103, low, 101)

    def test_only_market_reads(self):
        with patch("market.urlopen") as request:
            with self.assertRaises(ValueError):
                market.get("order")
            request.assert_not_called()

    def test_offline_never_connects(self):
        with tempfile.TemporaryDirectory() as tmp, closing(market.connect(Path(tmp)/"db")) as db:
            with patch("market.get") as request, self.assertRaises(ValueError):
                market.history(db, 0, STEP, offline=True)
            request.assert_not_called()

    def test_restart_same_candle_and_catchup(self):
        first = stamp("2025-02-01") + 10 * STEP
        def fake_history(db, start, end):
            bars = series(start, (end - start) // STEP)
            for i, bar in enumerate(bars):
                if bar.t == first - 2*STEP:
                    bars[i] = Bar(bar.t, 100, 100, 96, 96.5)
                elif bar.t == first - STEP:
                    bars[i] = Bar(bar.t, 96.5, 97, 96.3, 96.8)
                elif bar.t == first:
                    bars[i] = Bar(first, 96.8, 97.5, 96.6, 97.4)
                elif bar.t > first:
                    bars[i] = Bar(bar.t, 97.4, 97.5, 97.3, 97.4)
            return bars

        with tempfile.TemporaryDirectory() as tmp, patch("engine.fit", return_value=("Odraz", {})), patch("market.history", fake_history), \
                patch("market.current_time") as clock, patch("market.ticker") as tick:
            folder = Path(tmp)
            path = folder / "test.db"
            for t, count in [(first, 0), (first+STEP, 1), (first+STEP, 1), (first+4*STEP, 1)]:
                tick.return_value = fake_history(None, t, t+STEP)[0]
                clock.return_value = t + 2000
                with closing(market.connect(path)) as db:
                    bot.paper(db, folder)
                    self.assertEqual(db.execute("SELECT start FROM paper").fetchone()[0], first+STEP)
                with (folder / "paper-trades.csv").open(encoding="utf-8") as f:
                    trades = list(csv.DictReader(f))
                    self.assertEqual(len(trades), count)
                    if count:
                        self.assertEqual(trades[0]["side"], "BUY")
                        self.assertEqual(trades[0]["bar_utc"], market.utc(first+STEP))


if __name__ == "__main__":
    unittest.main()
