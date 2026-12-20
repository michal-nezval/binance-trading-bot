import unittest
import sqlite3
from liquidity import paper_gaps


class CoverageTests(unittest.TestCase):
    def test_only_large_gaps_on_requested_account(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE paper_equity(account,t)")
        db.executemany("INSERT INTO paper_equity VALUES(?,?)",[(11,420000),(11,0),(11,180000),(10,240000)])
        self.assertEqual(paper_gaps(db,11),[["1970-01-01 00:03","1970-01-01 00:07",4.]])
        self.assertEqual(paper_gaps(db,10),[])

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from daily_frequency import merge,pick,Order,STEP
    from waiting_time import wait,summary,HORIZON,DAY,MINUTE
    from second_replay import Trial,can_buy,fill,MARKETS
    from test_seconds import candle


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class FrequencyTests(unittest.TestCase):
    def test_decision_is_before_waiting_candle(self):
        x=np.ones((6,4,192))
        x[3,:,173]=[1,.9,1.1,1.2]
        self.assertEqual(pick(x,96,"leader"),(174,3))
        self.assertEqual(pick(x,96,"laggard"),(174,1))
        x[3,:,174:]=100
        self.assertEqual(pick(x,96,"leader"),(174,3))

    def test_last_slot_keeps_last_reversal_and_ignores_future_prices(self):
        x=np.ones((6,4,192))
        x[3,1,185]=.93
        x[3,2,186:]=.7
        self.assertEqual(pick(x,96,"laggard",90),(186,1))
        with self.assertRaises(ValueError):
            pick(x,96,"laggard",91)
        o=Order("BTCUSDT",91*STEP,100,100,.2)
        later=Order("XRPUSDT",91*STEP,1,100,.025)
        self.assertEqual(merge({o.time:[o]},[later]),({o.time:[o]},set()))

    def test_first_drop_uses_prior_turnover(self):
        x=np.ones((6,4,192))
        x[3,1,99]=.965
        x[4,1,99]=2
        self.assertEqual(pick(x,96,"dip3"),(100,1))
        self.assertIsNone(pick(x,96,"dip4"))
        x[4,1,99]=1.99
        self.assertIsNone(pick(x,96,"dip3"))

    def test_earlier_order_wins_and_tie_keeps_original(self):
        o=Order("BTCUSDT",20*STEP,1,100,.2)
        base={o.time:[o]}
        for i in (20,21,19):
            extra=Order("ETHUSDT",i*STEP,1,100,.1)
            expected=({extra.time:[extra]},{extra.time}) if i<20 else (base,set())
            self.assertEqual(merge(base,[extra]),expected)

    def test_start_requires_entire_observation_and_wait(self):
        t=2*STEP+MINUTE
        self.assertEqual(wait([t],0),t/DAY)
        self.assertIsNone(wait([t],1))
        self.assertEqual(wait([HORIZON*DAY],0),HORIZON)
        self.assertIsNone(wait([HORIZON*DAY+1],0))
        self.assertEqual(summary([1,2,None,None])[1:4],[1,2,None])

    def test_turn_only_checks_completed_seconds(self):
        ticks=[candle()]*180
        trial=Trial(12,60,False,True,"turn")
        ticks[12]=candle(130)
        self.assertFalse(can_buy(ticks,12,trial,False))
        self.assertTrue(can_buy(ticks,13,trial,False))
        self.assertTrue(can_buy(ticks,12,trial,True))
        self.assertFalse(can_buy(ticks,72,trial,True))

    def test_staged_sales_limit_uses_closed_quarter(self):
        ticks=[candle()]*180
        bars=[candle(qty=6000)]*241
        bars[195:210]=[candle(qty=0)]*15
        _,trade=fill(ticks,bars,Trial(10,60,False,True),2000.,MARKETS[0],False)
        self.assertEqual(trade[2],225*60)
        self.assertEqual(trade[-2],0)
