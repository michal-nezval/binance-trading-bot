import sqlite3
import unittest

from test_ws_paper import quote
from ws_latency import Latency
from ws_paper import DAY,STEP,Forward


class ProcessingClockTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.pair=Forward(self.db,local_wait=True)
        self.t=DAY+STEP
        for i in range(-900,1):
            self.send(i*1000,101 if i<-120 else 100 if i<0 else 100.25,lag=1500 if i==0 else 10)

    def send(self,dt,price,lag=10):
        t=self.t+dt
        self.pair.apply(dict(quote(t,price),type="book"),t+lag)

    def test_queue_does_not_count_toward_wait(self):
        self.send(1000,100.25,lag=550)
        self.send(2000,100.25)
        for trial in (self.pair.main,self.pair.control):
            self.assertEqual(trial.state["pending"]["processed"],self.t+1500)
            self.assertIsNone(trial.state["pos"])
        self.send(3000,100.25)
        self.send(4000,98.,lag=1600)
        self.pair=Forward(self.db,local_wait=True)
        self.send(5000,98.,lag=700)
        self.send(6000,98.)
        for trial in (self.pair.main,self.pair.control):
            self.assertEqual(trial.state["pos"]["sell_after"],self.t+6600)
            self.assertEqual(trial.state["exits"],0)
        self.send(7000,98.)
        for trial in (self.pair.main,self.pair.control):
            self.assertEqual(trial.state["exits"],1)

    def test_expiry_by_local_time_even_if_exchange_still_allows(self):
        self.send(5000,100.25,lag=1501)
        for trial in (self.pair.main,self.pair.control):
            self.assertIsNone(trial.state["pending"])
            self.assertEqual(trial.state["buys"],0)

    def test_exact_processing_boundary(self):
        self.send(2494,100.25)
        self.assertIsNone(self.pair.main.state["pos"])
        self.send(2495,100.25)
        self.assertEqual(self.pair.main.state["pos"]["entry"],self.t+2495)


class LatencyTest(unittest.TestCase):
    def setup_trial(self,name):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        trial=Latency(db,True,name)
        self.t=DAY+STEP
        for i in range(-900,1):
            t=self.t+i*1000
            r=quote(t,101 if i<-120 else 100 if i<0 else 100.25)
            r["received"]=t+300
            trial.tick(r,t+300)
        self.assertIsNotNone(trial.state["pending"])
        return trial

    def test_receipt_and_exchange_differ(self):
        for name in ("base","receipt","buy3"):
            trial=self.setup_trial(name)
            for i in range(1,5):
                r=quote(self.t+i*1000,100.3)
                trial.tick(r,r["received"])
            expected={"base":1000,"receipt":2000,"buy3":4000}[name]
            self.assertEqual(trial.state["pos"]["entry"],self.t+expected)

    def test_sell_delay_follows_exit_decision(self):
        trial=self.setup_trial("sell3")
        for i in range(2,7):
            r=quote(self.t+i*1000,100.3 if i==2 else 98.)
            trial.tick(r,r["received"])
            self.assertEqual(trial.state["exits"],int(i==6))

    def test_delay_cannot_extend_expired_order(self):
        trial=self.setup_trial("both3")
        r=quote(self.t+6000,100.2)
        trial.tick(r,r["received"])
        self.assertEqual(trial.state["buys"],0)
        self.assertIsNone(trial.state["pending"])
