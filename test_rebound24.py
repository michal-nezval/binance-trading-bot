import json
import sqlite3
import unittest
from unittest.mock import patch, Mock

from contest24 import DAY, FEATURES, METHODS
from contest24_live import Observer, Rebounds
from market import stamp
from paper24 import Service
from rebound24 import walk, load_seed, extended


class ReboundTest(unittest.TestCase):
    def setUp(self):
        self.day = stamp("2026-01-02")
        self.x = [0.] * len(FEATURES)
        self.seed = [(self.day - 300*DAY + i, self.x, .002) for i in range(32)]

    def test_seed_integrity_and_cutoffs(self):
        path = Mock()
        path.read_bytes.return_value = b"[]"
        with self.assertRaises(ValueError):
            load_seed(path)
        for t in (self.day, self.day - 730*DAY - 1):
            with self.assertRaises(ValueError):
                extended(self.seed + [(t,self.x,1.)], self.day)

    def test_walk_only_sees_prior_settled_rebounds(self):
        def event(kind, day, pnl, status="done"):
            return dict(kind=kind, closed=day+100, features=json.dumps(self.x),
                        allowed=0, cost=100, pnl=pnl, status=status)
        rows = [event("pressure", self.day-DAY, 1)] * 32 + [
            event("sample", self.day-DAY, -100), event("bounce", self.day-DAY, 10, "gap")]
        test = [event("bounce", self.day, -100), event("sample", self.day, 0)]
        result = list(walk([("2026-01-01",rows),("2026-01-02",test)]))
        _, sizes, entries = result[0]
        self.assertEqual(sizes, [33,33,32])
        self.assertEqual(len(entries),1)
        for method in METHODS:
            self.assertAlmostEqual(entries[0][1]["focus_"+method], .01)

    def test_versions_and_matched_predictions(self):
        src, db = sqlite3.connect(":memory:"), sqlite3.connect(":memory:")
        self.addCleanup(src.close)
        self.addCleanup(db.close)
        Service(src,src)
        t = self.day+10000
        def add(kind,at,end=None):
            src.execute("""INSERT INTO opportunities
                (asset,processed,decision,kind,features,context,status,closed,cost,pnl)
                VALUES('ADA',?,?,?,?,?,?,?,?,?)""",
                (at,at,kind,json.dumps(self.x),'{"reference":true}',
                 "done" if end else "holding",end,125,1))
        for i in range(32):
            add("sample",self.day-500+i,self.day-300+i)
        add("pressure",self.day-150,self.day-50)
        add("bounce",t-1,t+300)
        add("sample",t,t+300)
        add("bounce",t+1,t+300)
        add("pressure",t+2,t+300)
        src.commit()
        seed = self.seed+[(self.day-1,self.x,-1.),(self.day+50,self.x,-1.)]
        with patch("contest24_live.clock",return_value=t):
            old, focus = Observer(src,db), Rebounds(src,db,seed)
        with patch("contest24_live.clock",return_value=t+10):
            for obs in (old,focus):
                obs.tick(t+5)
        self.assertEqual((old.n,focus.n),(33,33))
        self.assertEqual(old.report(t+400)[0]["count"],3)
        db.execute("UPDATE forecasts SET saved=? WHERE version=? AND processed=?",
                   (t+300,old.version,t+1))
        db.commit()
        again = Rebounds(src,db,seed)
        again.tick(t+400)
        data, rows = again.report(t+400)
        self.assertEqual([r[2] for r in rows],[t+1,t+2])
        self.assertEqual((data["archive"],data["available"],data["matched"]),(32,36,1))
        self.assertEqual(data["pairs"][1]["n"],1)
        again.tick(self.day+DAY)
        self.assertEqual(again.n,36)
