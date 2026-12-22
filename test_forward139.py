import json
import sqlite3
import unittest
from unittest.mock import patch
import numpy as np
from test_fills93 import market
import forward139 as f
from forward139 import s,w,START,DAY,upstream


class Forward(unittest.TestCase):
    key=("2026-12-22",20,"BTC")

    def test_control_and_halt(self):
        book=market((21,100,1000,0),(81,105,1000,1))
        control=upstream.account(START,"normal",dict(minute=20,asset="BTC"),book,None)
        res=s.step(None,125,"hour","normal",self.key,book,{},None)
        s.compare(res,control)
        with self.assertRaises(ValueError):
            s.compare(dict(res,submitted=0),control)
        noexit=market((21,100,1000,0),(81,105,1,1))
        halted=s.step(None,500,"hour","normal",self.key,noexit,{},None)
        self.assertIn("inventory",halted["halt"])
        after=s.step(halted,500,"hour","normal",self.key,book,{},None)
        self.assertEqual((after["submitted"],after["cash"]),(0,halted["cash"]))

    def test_prefix(self):
        raw=np.full((1440,8,8),100.)
        raw[19:,0,3]=95
        x=s.features(raw,self.key)
        raw[25:,0,3]=130
        y=s.features(raw,self.key)
        np.testing.assert_array_equal(x[(*self.key,5)],y[(*self.key,5)])
        self.assertFalse(np.array_equal(x[(*self.key,10)],y[(*self.key,10)]))

    def test_recorded_gap_never_bought_and_chain_locked(self):
        db=w.database(":memory:")
        ledger=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.addCleanup(ledger.close)
        raw=np.full((1440,8,8),100.)
        raw[19:,:4,3]=95
        with patch.object(upstream,"candles",side_effect=lambda day,k,h:raw[:,w.ASSETS.index(k)]):
            source=upstream.settlement(START,[],{},"v")
        self.assertTrue(source["archive"])
        db.execute("insert into settlements values(?,?,?)",(START,"v",json.dumps(source)))
        db.commit()
        def run():
            db.commit()
            return f.refresh(db,ledger,"pin","v",START+DAY,{})
        with patch.object(s,"inputs",return_value=(None,None,{})):
            history=run()
        self.assertEqual(history,run())
        self.assertEqual(history[0]["gaps"],w.SLOTS)
        self.assertEqual(history[0]["accounts"][s.MAIN]["submitted"],0)
        source["btc"]+=1
        db.execute("update settlements set payload=?",(json.dumps(source),))
        with self.assertRaises(ValueError):
            run()
        self.assertEqual(ledger.execute("select count(*) from days").fetchone()[0],1)

    def test_review_excludes_incomplete_days(self):
        states={k:dict(trade=True,net=0.) for k in s.CASES}
        days=[dict(accounts=states,gaps=g,changes=c) for g,c in [(0,0),(0,1),(1,0)]]
        clean,res=f.summarize(days)
        self.assertEqual(clean,1)
        self.assertEqual(res[s.MAIN]["fills"],3)
