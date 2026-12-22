import json
import unittest
from unittest.mock import patch
import numpy as np
import forward160 as f
from forward160 import o,ctx,w,MINUTE,STEP,START,settle


class Screen(unittest.TestCase):
    def setUp(self):
        self.src=w.database(":memory:")
        self.db=o.database(":memory:")
        self.addCleanup(self.src.close)
        self.addCleanup(self.db.close)
        self.at=at=START+w.OPEN
        raw=np.full((20,8,8),100.)
        raw[-1,:4,3]=96
        raw[-1,1,3]=95
        w.record(self.src,at,at+5000,at+6000,"up",*w.features(raw))
        self.row=self.src.execute("select * from observations").fetchone()
        self.panel=np.full((ctx.HISTORY,8,8),100.)
        self.panel[-20:]=raw
        self.model=o.LOAD(o.MODEL)["models"]["regime"]

    def write(self,clock):
        return o.record(self.db,self.row,self.panel,self.model,"v","up",self.at+10000,clock)

    def test_expired_and_rollback(self):
        for delay in (58500,60000):
            with self.assertRaises(ValueError):
                self.write(lambda:self.at+delay)
        clock=iter((self.at+50000,self.at+60001))
        with self.assertRaises(ValueError):
            self.write(lambda:next(clock))
        self.assertIsNone(o.check(self.db,self.row,self.model,"v","up"))
        self.assertEqual(f.missing(self.at+60000,{self.at:"ETH"},{}),1)
        self.assertEqual(f.missing(self.at+59999,{self.at:"ETH"},{}),0)

    def test_one_record_and_pin(self):
        item=self.write(lambda:self.at+20000)
        self.assertEqual(item,o.check(self.db,self.row,self.model,"v","up"))
        with self.assertRaises(ValueError):
            self.write(lambda:self.at+21000)
        with self.assertRaises(ValueError):
            o.check(self.db,self.row,self.model,"other","up")
        self.db.execute("update screen set sha='wrong'")
        with self.assertRaises(ValueError):
            o.check(self.db,self.row,self.model,"v","up")

    def test_observer_timing(self):
        model=self.model
        def call(dt):
            return o.observe(self.src,self.db,model,"v","up",self.at+dt)
        with patch.object(ctx,"read",return_value=(self.at-STEP,self.panel)), \
             patch.object(ctx,"panel",return_value=self.panel), \
             patch.object(w.feed,"server_time",side_effect=[self.at+9000,self.at+10000]), \
             patch.object(o,"record",return_value="recorded") as rec:
            self.assertIsNone(call(-5000))
            self.assertIsNone(call(60000))
            self.assertEqual(call(9000),"recorded")
            rec.assert_called_once()

    def test_rolling_window(self):
        at=self.at
        def get(endpoint,**params):
            self.assertEqual(endpoint,"klines")
            self.assertTrue(params["symbol"].endswith("USDT"))
            self.assertEqual(params["endTime"],at-1)
            self.assertEqual(params["limit"],5)
            return [[t,11,11,11,11,1,t+MINUTE-1,11,1,1,11,0]
                    for t in range(at-STEP,at,MINUTE)]
        out=ctx.panel(at,(at-STEP,self.panel),get)
        np.testing.assert_array_equal(out[:-5],self.panel[5:])
        self.assertTrue((out[-5:,:,3]==11).all())
        with self.assertRaises(ValueError):
            ctx.panel(at,(at+STEP,self.panel),get)

    def test_no_backfill(self):
        self.db.execute("insert into results values(?,?,?)",(START,"{}","x"))
        self.db.commit()
        with self.assertRaises(ValueError):
            self.write(lambda:self.at+15000)

    def test_controls(self):
        key=("2026-12-22",20,"ETH")
        for accepted in (False,True,None):
            item=None if accepted is None else dict(asset="ETH",at=self.at,take=accepted)
            with patch.object(settle.base,"step",side_effect=lambda p,c,n,sc,k,*args:bool(k)):
                results=settle.simulate({},key,None,{},None,item)
            self.assertTrue(results["all_normal"])
            self.assertEqual(results["timely_normal"],accepted is not None)
            self.assertEqual(results["filtered_normal"],bool(accepted))

    def test_settlement_restart_and_revision(self):
        self.write(lambda:self.at+15000)
        key=("2026-12-22",20,"ETH")
        src=dict(day=START,version="up",selected=dict(minute=20,asset="ETH",saved=self.row[2]),
                 changes=[],gaps=[])
        self.src.execute("insert into settlements values(?,?,?)",(START,"up",json.dumps(src)))
        def replay():
            return settle.settle(self.src,self.db,self.model,"v","up",START+w.DAY)
        with patch.object(settle.base,"inputs",return_value=(key,None,{})), \
             patch.object(settle.base,"step",side_effect=lambda p,c,n,sc,k,*args:dict(trade=bool(k))):
            history=replay()
        self.assertTrue(history[0]["clean"])
        self.assertEqual(replay(),history)
        self.src.execute("update settlements set payload=?",(json.dumps(dict(src,gaps=["miss"])),))
        with self.assertRaises(ValueError):
            replay()
