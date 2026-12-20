import json
import sqlite3
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import find_spec
import numpy as np
import observe86 as o
import settle86 as s
import forward86 as w


class Observation(unittest.TestCase):
    def test_deadlines_and_halt(self):
        t = o.START
        self.assertFalse(w.due(t+100,None))
        self.assertTrue(w.due(t+4000,None))
        self.assertFalse(w.due(t+4000,dict(at=t)))
        self.assertFalse(w.due(t+60000,None))
        self.assertFalse(w.due(t+94*o.STEP+5000,None))
        p = np.ones((o.LAST,8))
        old = dict(cash=9780.,peak=10000.,dd=.022,halt="drawdown")
        account = s.simulate(t,p,{},"normal",old)
        self.assertEqual(account["cash"],old["cash"])
        self.assertEqual(account["trades"],[])

    def test_report_counts_expired_only(self):
        db = o.database(":memory:")
        self.addCleanup(db.close)
        o.record(db,o.START,o.START+1,o.START+2,np.zeros(8),"sig")
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"status.json"
            with patch.multiple(w,OUT=Path(tmp),STATUS=path,history=lambda:[]):
                w.report(db,o.START+o.STEP+5000,w.last_observation(db),"","")
                self.assertEqual(json.loads(path.read_text())["gaps"],0)
                w.report(db,o.START+o.DAY,None,"","")
                row = json.loads(path.read_text())
                self.assertEqual(row["gaps"],93)
                self.assertEqual(row["pending_days"],1)

    def test_strict_cut_and_no_rewrite(self):
        x = np.full(8,30.)
        self.assertEqual(o.pick(x),"")
        x[1] += .01
        self.assertEqual(o.pick(x),"ETH")
        db = o.database(":memory:")
        self.addCleanup(db.close)
        t = o.START
        with self.assertRaises((ValueError,RuntimeError)):
            o.record(db,t,t,t+60000,x,"features")
        o.record(db,t,t+1,t+2,x,"features")
        with self.assertRaises(sqlite3.IntegrityError):
            o.record(db,t,t+1,t+3,x,"features")
        self.assertEqual(db.execute("select candidate from decisions").fetchall(),[("ETH",)])

    def test_clock_and_cache(self):
        m = o.MINUTE
        def fake(name,**args):
            self.assertLessEqual(args["limit"],1000)
            return [[t,10,10,10,10,1,t+m-1,10,1,1,10,0]
                    for t in range(args["startTime"],args["endTime"]+1,m)]
        t = o.START
        with patch.object(o,"get",side_effect=fake) as get:
            raw = o.latest("BTC",t-1500*m,t,{})
            self.assertEqual(get.call_count,2)
            newer = o.latest("BTC",t-1485*m,t+15*m,{"BTC":(t,raw)})
            self.assertEqual(get.call_args.kwargs["limit"],15)
            np.testing.assert_array_equal(raw,newer)
        with self.assertRaises(ValueError):
            o.minute_rows(fake("klines",startTime=t,endTime=t+m-1,limit=1),t-m,t)

    def test_missing_and_revised_forecasts(self):
        raw = np.full((8,2880,8),10.)
        scores = np.zeros((1,o.LAST,8))
        scores[0,0,0] = 100
        recorded = [0.,45.]+[0.]*6
        at = o.START+o.STEP
        record = (at,at+1,at+2,o.FROZEN,"revised",json.dumps(recorded),"ETH")
        with patch.object(s,"score",return_value=scores):
            live,log,gaps = s.reconcile(o.START,[record],raw,())
        self.assertEqual(len(gaps),93)
        self.assertFalse(log[0]["forecasts"])
        self.assertEqual(live[0].sum(),0.)
        self.assertEqual(live[1,1],45.)


class Integration(unittest.TestCase):
    @unittest.skipUnless(find_spec("lightgbm") and (Path("reports")/"prints81"/"archives.csv").exists(),
                         "Requires the local frozen research environment and archive")
    def test_known_days_against_original_prints(self):
        from intraday40 import circle
        from prints81 import read,OUT
        models = o.load()
        monthly = np.stack([circle(a,"2026-11") for a in o.ASSETS])
        archives = {(r["asset"],r["day"]):r for r in read("archives.csv",OUT)}
        trades = read("trades.csv",OUT)
        def source(day,asset,kind):
            self.assertEqual(kind,"trades")
            return archives[asset,day]
        def candle(t,a,hashes):
            start = (t-o.stamp("2026-11-01"))//o.MINUTE
            return monthly[o.ASSETS.index(a),start:start+1440]
        for date in ("2026-11-15","2026-11-21"):
            day = o.stamp(date)
            raw = np.stack([np.concatenate([candle(t,a,{}) for t in (day-o.DAY,day)]) for a in o.ASSETS])
            records = []
            for i in range(o.LAST):
                pred,h = o.decision(raw[:,max(0,i-4)*15:(96+i)*15],i,models)
                at = day+i*o.STEP
                records.append((at,at+1,at+2,o.FROZEN,h,json.dumps(pred.tolist()),o.pick(pred)))
            with patch.object(s,"archive",side_effect=source),patch.object(s,"candles",side_effect=candle):
                settled = s.settlement(day,{},records,models)
            json.dumps(settled,allow_nan=False)
            self.assertFalse(settled["gaps"])
            self.assertEqual(settled["mismatch"],0)
            for name,account in settled["accounts"].items():
                expected, = [r for r in trades if r["arm"]=="single" and r["scenario"]==name and r["decision"][:10]==date]
                actual, = account["trades"]
                for k,v in actual.items():
                    if k=="budget":
                        self.assertAlmostEqual(float(expected[k]),v,places=7)
                    elif isinstance(v,str):
                        self.assertEqual(expected[k],v)
                    else:
                        self.assertAlmostEqual(float(expected[k]),v,places=7)
