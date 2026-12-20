import sqlite3
import unittest
import tempfile
from pathlib import Path

from ws_paper import Trial,STEP,MIN,DAY,BUY,SELL,publish


def quote(t,price=100.,qty=100.,a="SOL",demand=.65):
    return dict(asset=a,t=t,id=t,received=t+5,bid=price,ask=price+.01,
                buyers=demand*100000,sellers=(1-demand)*100000,
                bids=[[price,qty]],asks=[[price+.01,qty]])


class StreamTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.trial=Trial(self.db)
        self.t=DAY+STEP

    def tick(self,t,*args,**kwargs):
        self.trial.tick(quote(t,*args,**kwargs),t+10)

    def warm(self,share=.65):
        for i in range(-900,1):
            self.tick(self.t+i*1000,101. if i<-120 else 100. if i<0 else 100.25,demand=share)

    def enter(self):
        self.warm()
        self.assertTrue(self.trial.state["pending"])
        self.assertFalse(self.trial.state["pos"])
        self.tick(self.t+1000,100.3)
        self.assertAlmostEqual(self.trial.state["cash"],9875.)
        return self.trial.state["pos"]

    def test_fill_on_new_book_and_sweep_partial_after_restart(self):
        p=self.enter()
        self.assertAlmostEqual(p["qty"],125/BUY/100.31)
        self.tick(self.t+2000,103)
        self.assertEqual(p["reason"],"Cíl")
        self.assertEqual(self.trial.state["exits"],0)
        self.trial=Trial(self.db)
        self.tick(self.t+3000,102,.2)
        self.tick(self.t+3000,102,.2)
        self.assertAlmostEqual(self.trial.state["pos"]["qty"],p["qty"]-.2)
        self.tick(self.t+4000,102.)
        self.assertAlmostEqual(self.trial.state["cash"],9875+102*p["qty"]*SELL)
        self.assertEqual(self.trial.state["wins"],1)
        self.assertFalse(self.trial.state["pos"])
        self.assertAlmostEqual(self.db.execute("SELECT sum(pnl) FROM journal").fetchone()[0],
                               self.trial.state["cash"]-10000)

    def test_signal_cancelled_on_gap_and_restart(self):
        self.warm()
        self.trial.gap("SOL",self.t+300,"test")
        self.tick(self.t+1000,100.3)
        self.assertFalse(self.trial.state["pos"])
        self.assertIsNone(self.trial.metrics.get("SOL"))
        self.t+=2*STEP
        self.warm()
        self.assertTrue(self.trial.state["pending"])
        self.trial=Trial(self.db)
        self.assertIsNone(self.trial.state["pending"])

    def test_no_buy_on_weak_pressure(self):
        self.warm(.50)
        self.assertFalse(self.trial.state["pending"])

    def test_no_buy_on_delayed_book(self):
        self.warm()
        self.trial.tick(quote(self.t+1000),self.t+6000)
        self.tick(self.t+7000,100.4)
        self.assertIsNone(self.trial.state["pos"])
        self.assertIsNone(self.trial.state["pending"])

    def test_stop_after_disconnect_and_unknown_mark(self):
        self.enter()
        self.trial.gap(None,self.t+1500,"test")
        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(publish(self.trial,self.t+1600,Path(folder)))
        self.tick(self.t+4000,97.)
        self.assertEqual(self.trial.state["pos"]["reason"],"Stop-loss")
        self.tick(self.t+5000,96.)
        self.assertLess(self.trial.state["cash"],10000.)
        self.assertEqual(self.trial.state["exits"],1)

    def test_time_exit_keeps_deadline_across_gap(self):
        self.enter()
        self.tick(self.t+60*MIN+1000,100.4)
        self.assertEqual(self.trial.state["pos"]["reason"],"Časový limit")

    def test_daily_limit(self):
        self.trial.state.update(day=1,buys=3)
        self.warm()
        self.assertFalse(self.trial.state["pending"])
