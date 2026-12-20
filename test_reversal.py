import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import basket
import market
import minute_audit
from engine import CAPITAL
from market import STEP, Bar, stamp
from reversal import Portfolio, Plan
from spot_archive import ASSETS, DAY


def candles(t, price=100., assets=ASSETS):
    return {a: Bar(t, price, price, price, price) for a in assets}


def signal_book(n=1, start=0):
    p = Portfolio()
    for i in range(4):
        p.step(candles(start+i*STEP))
    bars = candles(start+4*STEP)
    bars.update(candles(start+4*STEP,90.,ASSETS[:n]))
    p.step(bars)
    return p


class PortfolioTests(unittest.TestCase):
    def test_signal_wait_exposure_and_fill(self):
        for n in (1,2,3,8):
            p = signal_book(n)
            self.assertEqual(p.pending, ASSETS[:n])
            p.step(candles(5*STEP, 95))
            self.assertEqual(p.cash,CAPITAL)
            state = p.step(candles(6*STEP, 94))
            self.assertEqual(len(state.positions), n)
            self.assertAlmostEqual(p.cash,CAPITAL*(1-min(.2*n,.6)))
            self.assertAlmostEqual(state.positions[0].buy, 94*1.0005)
            self.assertAlmostEqual(state.positions[0].stop,94*.92)
            for i in range(7,23):
                p.step(candles(i*STEP,96))
            self.assertEqual(len(p.trades),n)
            self.assertAlmostEqual(p.cash,CAPITAL*(1+min(.2*n,.6)*(96*.9985005/(94*1.0015005)-1)))
            p.reconcile()

    def test_no_signal_from_partial_bar_or_wick(self):
        for closed in [False,True]:
            p = Portfolio()
            for i in range(4):
                p.step(candles(i*STEP))
            bars = candles(4*STEP)
            bars["BTC"] = Bar(4*STEP,100,100,50,100 if closed else 50)
            self.assertFalse(p.step(bars,closed=closed).pending)

    def test_slow_decline(self):
        p = Portfolio()
        for i in range(17):
            p.step(candles(i*STEP,100-i*.7))
        self.assertEqual(p.pending,ASSETS)
        self.assertEqual(p.due,18*STEP)

    def test_stop_on_entry_and_gap_on_next_bar(self):
        p = signal_book(2)
        p.step(candles(5*STEP))
        bars = candles(6*STEP)
        bars["BTC"] = Bar(6*STEP,100,110,85,110)
        p.step(bars)
        self.assertAlmostEqual(p.trades[0].sell,92*.9995)
        p.step(candles(7*STEP,80))
        self.assertAlmostEqual(p.trades[1].sell,80*.9995)
        p.reconcile()
        self.assertFalse(p.pending)

    def test_midnight_and_late_signals(self):
        p = signal_book(start=85*STEP)
        for i in range(90,96):
            p.step(candles(i*STEP))
        self.assertEqual(p.trades[0].exit,95*STEP)
        p.step(candles(DAY))
        self.assertFalse(p.triggered)
        self.assertFalse(signal_book(start=86*STEP).pending)

    def test_input_integrity(self):
        p = Portfolio()
        with self.assertRaises(ValueError):
            p.step(candles(0, assets=ASSETS[1:]))
        with self.assertRaises(ValueError):
            p.step({**candles(0),"SOL":Bar(STEP,1,1,1,1)})
        p.step(candles(0))
        with self.assertRaises(ValueError):
            p.step(candles(2*STEP))
        with self.assertRaises(ValueError):
            Plan(cap=1.5)


class MinuteTests(unittest.TestCase):
    def test_gap_stop_is_not_filled_at_the_better_stop_price(self):
        bars = [(100,100,100,100,1000), (80,90,75,80,900), (110,110,110,110,1000)]
        self.assertEqual(minute_audit.execute(bars,0),(100,80,1))

    def test_late_entry_cannot_use_earlier_low(self):
        bars = [(100,100,50,100,1000), (93,98,93,96,900),
                (97,99,96,98,900), (101,102,100,101,900)]
        self.assertEqual(minute_audit.execute(bars,1),(93,97,2))

    def test_no_incomplete_series(self):
        with self.assertRaises(ValueError):
            minute_audit.validate([],0)


class BasketTests(unittest.TestCase):
    def test_alignment_does_not_accumulate_download_time(self):
        self.assertAlmostEqual(basket.seconds_to_poll(70_500),50.5)
        self.assertAlmostEqual(basket.seconds_to_poll(119_900),1.1)
        for i in (0,100,31000,59999):
            t=10*STEP+i
            self.assertAlmostEqual(t+1000*basket.seconds_to_poll(t),10*STEP+61000)

    def test_worker_stops_during_wait(self):
        with patch("basket.active_worker",return_value=False),patch("basket.time.sleep") as sleep:
            self.assertFalse(basket.wait_for_poll(None,"old",60))
            sleep.assert_called_once_with(1.)

    def test_preannounced_vs_backfilled(self):
        start = stamp("2026-02-01") + 12*STEP

        def feed(asset, first, last):
            return [candles(t,90. if asset=="BTC" and t==start else 100.)[asset]
                    for t in range(first,last+STEP,STEP)]

        with tempfile.TemporaryDirectory() as tmp, patch("market.current_time") as clock, \
                patch("basket.fetch_series",feed):
            for witnessed in (True,False):
                path = Path(tmp)/str(witnessed)
                for i in ([-1,0,1,2,2,20] if witnessed else [-1,20]):
                    clock.return_value = start+i*STEP+5000
                    with closing(market.connect(path)) as db:
                        result = basket.update(db)
                        p,state,prices,_,_,seen = result
                        self.assertEqual(len(prices),8)
                        if i==1:
                            self.assertEqual(state.pending,("BTC",))
                        if i==2:
                            self.assertEqual(len(state.positions),1)
                self.assertEqual(len(p.trades),1)
                self.assertEqual(("BTC",start+2*STEP) in seen,witnessed)
                p.reconcile()
                basket.publish(*result,folder=Path(tmp)/"reports")
                content = (Path(tmp)/"reports"/"paper.csv").read_text(encoding="utf-8")
                self.assertEqual("replay" in content, not witnessed)
