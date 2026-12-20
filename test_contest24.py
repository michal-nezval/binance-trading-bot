import json
import sqlite3
import unittest
from unittest.mock import patch

from contest24 import Contest,METHODS,FEATURES,DAY
from contest24_review import ledger,walk
from contest24_live import Observer,WINDOW
from learner24 import fit,predict,MIN_TRAIN,MIN
from paper24 import Service


class ModelsTest(unittest.TestCase):
    def setUp(self):
        self.day=20000*DAY
        self.x=[0.]*len(FEATURES)
        self.samples=[(self.day-i-1,[i%2]*len(self.x),.02 if i%2 else -.01) for i in range(128)]

    def test_forecast(self):
        m=Contest(self.samples,self.day)
        self.assertEqual(m.scores(self.x),Contest(self.samples,self.day).scores(self.x))
        self.assertEqual(m.scores(self.x)["ridge"],predict(fit(self.samples,self.day),self.x))
        self.assertAlmostEqual(m.scores(self.x)["neighbors"],-.01)
        self.assertLess(m.scores(self.x)["trees"],0)
        self.assertGreater(m.scores([1]*len(self.x))["trees"],0)
        with self.assertRaises(ValueError):
            m.scores([float("nan")]*len(self.x))
        for t in (self.day,self.day-90*DAY-1):
            with self.assertRaises(ValueError):
                Contest(self.samples+[(t,self.x,1)],self.day)
        with self.assertRaises(ValueError):
            Contest(self.samples[:MIN_TRAIN-1],self.day)

    def test_training_cannot_see_day_being_scored(self):
        from market import stamp
        t=stamp("2026-01-01")
        items=[dict(status="done",closed=t+i,features=json.dumps(self.x),cost=125,pnl=1,allowed=0)
               for i in range(1,MIN_TRAIN+1)]
        future=dict(items[0],closed=t+DAY+1,pnl=-900)
        outputs=list(walk([("2026-01-01",items),("2026-01-02",[future])]))
        self.assertEqual(len(outputs),1)
        for k in METHODS:
            self.assertAlmostEqual(outputs[0][2][0][1][k],1/125)

    def test_limits_and_incomplete(self):
        entries=[]
        for i,t in enumerate((0,1,2,3,4,43,83,123)):
            r=dict(id=i,decision=t*MIN,closed=(t+10)*MIN,kind="sample",asset="ADA",
                   status={0:"gap",1:"skip",2:"holding"}.get(i,"done"),pnl=1,cost=125)
            entries.append((r,dict(base=True)))
        trades,v=ledger(entries,"base")
        self.assertEqual([r[1] for r in trades],[3,5,6])
        self.assertEqual((v["net"],v["missing"],v["skipped"],v["pending"]),(3,1,1,1))

    def test_live_forecast_must_precede_close_and_survive_restart(self):
        def memory():
            db=sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            return db
        source,db=memory(),memory()
        Service(source,memory())
        t=self.day+10000
        def add(i,processed,end=None):
            source.execute("""INSERT INTO opportunities
                (id,asset,processed,decision,kind,features,context,status,closed,cost,pnl)
                VALUES(?,'ADA',?,?,'sample',?,?,?,?,125,1)""",
                (i,processed,processed,json.dumps(self.x),'{"reference":true}',"done" if end else "holding",end))
        for i in range(1,MIN_TRAIN+1):
            add(i,self.day-i-500,self.day-i)
        for i in range(4):
            add(100+i,t+i)
        source.commit()
        with patch("contest24_live.clock",return_value=t-1):
            obs=Observer(source,db)
        with self.assertRaises(sqlite3.OperationalError):
            source.execute("DELETE FROM opportunities")
        with patch("contest24_live.clock",side_effect=[t+10,t+11,t+WINDOW+3,t+14]):
            obs.tick(t+5)
        self.assertEqual(obs.report(t+WINDOW+10)[0]["count"],3)
        source.execute("PRAGMA query_only=OFF")
        source.execute("""UPDATE opportunities SET status='done',closed=CASE WHEN id=101 THEN ? ELSE ? END
                       WHERE id>=100""",(t+11,t+15000))
        source.commit()
        db.execute("UPDATE forecasts SET saved=NULL WHERE uid=103")
        db.commit()
        again=Observer(source,db)
        again.tick(t+20000)
        data,rows=again.report(t+20000)
        self.assertEqual((data["count"],data["late"],data["done"]),(1,3,1))
        self.assertEqual(rows[0][0],100)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM forecasts").fetchone()[0],4)

    def test_live_no_midday_fit(self):
        m=sqlite3.connect(":memory:")
        o=sqlite3.connect(":memory:")
        self.addCleanup(m.close)
        self.addCleanup(o.close)
        Service(m,m)
        obs=Observer(m,o)
        obs.tick(self.day)
        self.assertIsNone(obs.model)
        self.assertEqual(obs.n,0)
