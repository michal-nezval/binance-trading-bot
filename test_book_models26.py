import unittest
import numpy as np

from book26 import dynamics, DAY
from book_models26 import EXTRA, FEATURES, SETS, paired_days, splits, vector, stamp, account
from test_book26 import quote


class BookModels(unittest.TestCase):
    def test_depth_and_pressure_changes(self):
        events = [quote(i,pressure=.35 if i<0 else .60) for i in range(-31,1)]
        events[0]["buyers"] = 1e9
        data = dynamics(events)
        self.assertAlmostEqual(data["pressure_change"],.25)
        self.assertAlmostEqual(data["depth_change"],0)
        self.assertAlmostEqual(data["pressure_mean"],(30*.35+.6)/31)
        self.assertNotIn("pressure_change",dynamics(events[-19:]))
        self.assertNotIn("pressure_change",dynamics(events[-25:]))

    def test_no_outcome_features(self):
        minute = np.arange(len(FEATURES))
        row = dict.fromkeys(EXTRA,0.)
        row.update(signal=1000,quote_ms=1100,received_ms=1250,support="held")
        x = vector(row,minute)
        self.assertEqual(len(x),SETS["dynamic"])
        np.testing.assert_array_equal(x[:SETS["minute"]],minute)
        row.update(weak=1,bid5=5,pressure5=.99,net=-1,cost=125,exit=1000000,entry_price=18)
        np.testing.assert_array_equal(x,vector(row,minute))
        row["spread_change"] = ""
        self.assertIsNone(vector(row,minute))
        row["received_ms"] = 6200
        with self.assertRaises(ValueError):
            vector(row,minute)

    def test_day_boundaries_and_frozen_final_set(self):
        start = stamp("2026-11-01")
        rows = [dict(day=f"2026-11-0{i}",exit=start+i*DAY-1) for i in range(1,6)]
        rows[1]["exit"]+=1
        folds = list(splits(rows,start+DAY,start+3*DAY))
        self.assertEqual([f[0] for f in folds],["dev","dev","check"])
        self.assertEqual(folds[1][1].tolist(),[True,False,False,False,False])
        self.assertEqual(folds[-1][1].tolist(),[True,True,True,False,False])
        self.assertEqual(folds[-1][2].tolist(),[False,False,False,True,True])

    def test_paired_resampling_keeps_same_day_together(self):
        actual = np.zeros(4)
        p = np.array([3,4,0,5])
        q = np.array([5,0,3,4])
        np.testing.assert_allclose(paired_days(actual,p,q,[1,1,2,2]),[0.,0.])

    def test_selected_gap_never_counts_as_zero_profit(self):
        gap = dict(day="2026-11-22",signal=100,status="gap")
        status, _ = account([gap],[1])
        self.assertEqual(status[0],"unresolved")
        self.assertIsNone(status[3])
        self.assertEqual(account([gap],[-1])[0][0],"complete")

    def test_concurrent_signals_cooldown_and_best_day(self):
        rows = [dict(day=d,signal=t,asset="ADA",cost=125,exit=t+60000,net=p,status="done")
                for d,t,p in (("A",1,2),("A",1,100),("A",120001,100),("B",DAY,-1))]
        status, trades = account(rows,[1]*4)
        self.assertEqual(len(trades),2)
        self.assertEqual(status[:5],["complete",2,1,1.,-1.])
