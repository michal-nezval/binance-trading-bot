import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from test_fills93 import market
import forward105 as f
from forward105 import w,s,START,MINUTE,STEP,OPEN,DAY,SLOTS


class Observer(unittest.TestCase):
    def setUp(self):
        self.db=w.database(":memory:")
        self.addCleanup(self.db.close)
        self.at=START+OPEN
        self.raw=np.full((1440,8,8),100.)
        self.raw[19:,:4,3]=97
        self.raw[19:,1,3]=95

    def record(self,i):
        at=self.at+i*STEP
        a=i*5
        return w.record(self.db,at,at+5000,at+6000,"v",*w.features(self.raw[a:a+20]))

    def rows(self):
        return self.db.execute("select * from observations order by at").fetchall()

    def test_closed_clock_and_preview(self):
        t=self.at
        self.assertFalse(w.due(t+4999,None))
        self.assertTrue(w.due(t+5000,None))
        self.assertFalse(w.due(t+5000,t))
        self.assertFalse(w.due(t+MINUTE,None))
        self.assertFalse(w.due(t+STEP*SLOTS+5000,None))
        with patch.object(w.feed,"server_time",side_effect=[t-DAY+6000,t-DAY+7000,t+5000,t+MINUTE]), \
             patch.object(w.feed,"latest",side_effect=lambda k,*args:self.raw[:20,w.ASSETS.index(k)]), \
             patch.object(w,"millis",return_value=t-DAY+8000):
            self.assertTrue(w.observe(self.db,"v")["preview"])
            with self.assertRaises(ValueError):
                w.observe(self.db,"v")
        self.assertEqual(self.rows(),[])

    def test_first_signal_only_and_revisions(self):
        self.assertEqual(self.record(0),"ETH")
        with self.assertRaises(sqlite3.IntegrityError):
            self.record(0)
        self.assertEqual(self.record(1),"")
        self.assertEqual(f.last_observation(self.db,"v")["shock"],"ETH")
        with self.assertRaises(ValueError):
            f.last_observation(self.db,"other")
        check=s.reconcile(START,self.rows(),self.raw,"v")
        self.assertEqual(check["archive"],dict(asset="ETH",minute=20))
        self.assertEqual(check["changes"],[])
        self.raw[:,:,3]=100
        amended=s.reconcile(START,self.rows(),self.raw,"v")
        self.assertIsNone(amended["archive"])
        self.assertEqual(amended["selected"],check["selected"])
        self.assertEqual(len(amended["changes"]),2)

    def test_gaps_and_restart(self):
        self.assertEqual(self.record(1),"")
        with self.assertRaises(ValueError):
            self.record(0)
        result=s.reconcile(START,self.rows(),self.raw,"v")
        self.assertIsNone(result["selected"])
        self.assertEqual(len(result["gaps"]),SLOTS-1)
        with tempfile.TemporaryDirectory() as d,patch.object(f,"OUT",Path(d)),patch.object(f,"STATUS",Path(d)/"status.json"):
            for t,n in [(self.at+30000,0),(self.at+STEP+9000,1),(START+DAY,SLOTS-1)]:
                self.assertEqual(f.report(self.db,t,None,"","","v")["gaps"],n)

    def test_account_and_halt(self):
        pick=dict(asset="ETH",minute=20)
        book=market((21,100,300,0),(81,102,300,1))
        first=s.account(START,"normal",pick,book,None)
        self.assertGreater(first["net"],0)
        self.assertEqual(first["trade"]["trigger"],80)
        self.assertIsNone(s.account(START,"late",pick,book,None)["trade"])
        first["halt"]="drawdown"
        after=s.account(START+DAY,"normal",pick,None,first)
        self.assertEqual(after["cash"],first["cash"])
        self.assertEqual(after["submitted"],0)

    def test_settle_once(self):
        create=w.database
        with tempfile.TemporaryDirectory() as d,patch.object(s,"OUT",Path(d)), \
             patch.object(w,"database",side_effect=lambda:create(Path(d)/"test.db")), \
             patch.object(s,"candles",side_effect=lambda day,k,h:self.raw[:,w.ASSETS.index(k)]):
            self.assertFalse(s.settle(START,"v"))
            self.assertTrue(s.settle(START+DAY,"v"))
            self.assertFalse(s.settle(START+DAY,"v"))
            self.assertEqual(len((Path(d)/"days.csv").read_text().splitlines()),4)
            self.assertEqual(len((Path(d)/"trades.csv").read_text().splitlines()),1)
            with self.assertRaises(ValueError):
                s.settle(START+DAY,"other")
