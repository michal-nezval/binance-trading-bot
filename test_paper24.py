import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import numpy as np

from learner24 import FEATURES,MIN_TRAIN,TEST_DAYS,dump,fit,volume,predict,evaluate_path
from market import stamp
from paper24 import DAY,STEP,Service
from paper24_replay import forward,volume_rows
from paper24_view import publish
from test_ws_paper import quote


class Account24(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.tape=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.addCleanup(self.tape.close)
        self.tape.execute("CREATE TABLE tape(asset,t,turnover,buy_ratio,trades)")
        self.service=Service(self.db,self.tape)
        self.t=DAY*20000+STEP

    def emit(self,t,p,share=.65):
        self.service.apply(dict(quote(t,p,demand=share),type="book"),t+10)

    def warm(self,share=.65,flow=True):
        if flow:
            self.tape.execute("INSERT INTO tape VALUES('SOL',?,300000,.57,3200)",(self.t-1000,))
        for i in range(-900,1):
            self.emit(self.t+i*1000,101 if i<-120 else 100 if i<0 else 100.25,share)

    def test_virtual_account_trade_and_label_survive(self):
        self.warm()
        self.assertIsNotNone(self.service.main.state["pending"])
        for i,price in enumerate([100.3,100.3,103.,103.,103.],1):
            self.emit(self.t+i*1000,price)
        s=self.service.main.state
        self.assertEqual((s["exits"],s["wins"]),(1,1))
        self.assertGreater(s["cash"],10000)
        amount,=self.db.execute("SELECT pnl FROM opportunities WHERE requested=1 AND status='done'").fetchone()
        self.assertAlmostEqual(amount,s["cash"]-10000)
        self.service=Service(self.db,self.tape)
        self.assertEqual(self.service.main.state,s)
        self.assertEqual(self.db.execute("SELECT id FROM account").fetchall(),[(24,)])
        self.assertEqual(self.db.execute("SELECT count(*) FROM opportunities WHERE status='done'").fetchone()[0],1)
        with tempfile.TemporaryDirectory() as d:
            self.assertAlmostEqual(publish(self.service.main,self.t+5100,Path(d)),s["cash"])
            self.assertNotIn("__DATA__",(Path(d)/"paper.html").read_text(encoding="utf-8"))

    def test_rejection_collects_result_without_trade(self):
        self.warm(.35)
        for i,p in enumerate([100.3,100.3,97.,97.,97.],1):
            self.emit(self.t+i*1000,p,.35)
        labels=self.db.execute("SELECT requested,status,pnl,features FROM opportunities").fetchall()
        self.assertTrue(labels)
        for req,status,net,features in labels:
            self.assertEqual((req,status),(0,"done"))
            self.assertLess(net,0)
            self.assertEqual(len(json.loads(features)),len(FEATURES))
        self.assertEqual(self.service.main.state["cash"],10000)
        self.assertFalse(self.db.execute("SELECT * FROM journal").fetchall())

    def test_disconnect_invalidates_labels_and_retains_open_trade(self):
        self.warm()
        self.emit(self.t+2000,100.3)
        self.service.apply(dict(type="gap",reason="test"),self.t+2500)
        self.assertTrue(self.service.main.state["pos"])
        self.assertEqual(self.db.execute("SELECT DISTINCT status,pnl FROM opportunities").fetchall(),[("gap",None)])
        self.service=Service(self.db,self.tape)
        self.emit(self.t+4000,96.)
        self.emit(self.t+6000,96.)
        self.assertEqual(self.service.main.state["exits"],1)
        self.assertLess(self.service.main.state["cash"],10000)

    def test_restart_blocks_pending(self):
        self.warm()
        self.service=Service(self.db,self.tape)
        self.assertIsNone(self.service.main.state["pending"])
        self.assertEqual(self.db.execute("SELECT DISTINCT status FROM opportunities").fetchall(),[("restart",)])

    def test_volume_is_never_borrowed_from_future(self):
        self.warm(flow=False)
        self.tape.execute("INSERT INTO tape VALUES('SOL',?,300000,.57,3200)",(self.t+10000,))
        self.assertIsNone(volume(self.tape,"SOL",self.t))
        self.assertIsNone(volume(self.tape,"SOL",self.t+131000))
        self.assertEqual(self.db.execute("SELECT count(*) FROM opportunities").fetchone()[0],0)
        self.assertFalse(self.service.main.state["pending"])

    def test_strict_training_cutoff(self):
        v=[0.]*len(FEATURES)
        examples=[(DAY-1,v,.005)]*MIN_TRAIN
        self.assertIsNone(fit(examples[:-1],DAY))
        self.assertAlmostEqual(predict(fit(examples,DAY),v),.005)
        with self.assertRaises(ValueError):
            fit([*examples,(DAY,v,.01)],DAY)

    def path(self,profit,days=TEST_DAYS):
        v=[0.]*len(FEATURES)
        model=self.service.main.models
        start=self.t-STEP
        def append(t,pnl,forecasts):
            self.db.execute("""INSERT INTO opportunities
                (decision,asset,features,allowed,status,predictions,closed,pnl,cost)
                VALUES(?,?,?,0,'done',?,?,?,125)""",
                (t,"SOL",dump(v),dump(forecasts),t+10000,pnl))
        for i in range(MIN_TRAIN):
            append(start-DAY+i*60000,1.,{})
        self.assertTrue(model.nightly(start+1000))
        self.assertFalse(model.nightly(start+2000))
        for day in range(1,days+1):
            model.nightly(start+day*DAY)
            forecasts,allowed=model.forecast(v,False)
            self.assertFalse(allowed)
            self.assertGreater(forecasts[start],0)
            append(start+day*DAY+STEP,profit,forecasts)
        model.nightly(start+(TEST_DAYS+1)*DAY)
        self.service.save()
        self.service=Service(self.db,self.tape)
        return self.db.execute("SELECT verdict FROM models WHERE day=?",(start,)).fetchone()[0]

    def test_challenger_only_after_fresh_week(self):
        self.assertEqual(self.path(1.),"active")
        self.assertEqual(self.service.main.models.active,self.t-STEP)
        self.t+=(TEST_DAYS+1)*DAY
        self.warm(.35)
        self.assertTrue(self.service.main.state["pending"])

    def test_losing_model_rejected(self):
        self.assertEqual(self.path(-1.),"rejected")
        self.assertEqual(self.service.main.models.active,0)

    def test_incomplete_forward_days_do_not_promote(self):
        self.assertEqual(self.path(1.,days=4),"insufficient")
        self.assertEqual(self.service.main.models.active,0)

    def test_path_excludes_overlap_and_enforces_limit(self):
        rows=[(self.t+i*STEP,self.t+(i+1)*STEP,1.,125.,True) for i in range(12)]
        self.assertEqual(evaluate_path(rows,4),(3,3.))

    def test_replay_volume_uses_previous_quarter(self):
        bars=np.ones((1440,8))
        bars[15:,5]=100.
        rows=list(volume_rows(self.t,"SOL",bars))
        self.assertEqual(rows[0],("SOL",self.t+16*60000,15.,1.,15))
        self.assertEqual(rows[14][2],15.)
        self.assertEqual(rows[15][2],1500.)

    def test_replay_model_only_trains_on_earlier_days(self):
        def batch(day,pnl):
            start=stamp(day)
            x=dump([0.]*len(FEATURES))
            return [day],[(start+i*10000,start+i*10000+2000,pnl,125,False,x) for i in range(MIN_TRAIN)]
        first=batch("2026-06-01",1.)
        second=batch("2026-07-01",-1.)
        last=batch("2026-12-01",1.)
        result=list(forward([first,second,last]))
        self.assertEqual(result,[["2026-07-01",MIN_TRAIN,MIN_TRAIN,0,0.,1,-1.]])
        with self.assertRaises(ValueError):
            list(forward([second,first]))
