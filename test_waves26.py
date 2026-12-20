import unittest
import numpy as np

from market import stamp
from waves26 import ASSETS,N,CAPITAL,BUFFER,FEE,FRICTION,detect,swing,choose
from grid26_data import describe,SLOTS
from grid26 import rank,splits
from grid26_review import retracement
from grid26_selection import controls


def bars():
    return np.tile(np.array([100.,100.,100.,100.,1000.,100000.,125.,50000.]),
                   (len(ASSETS),N,1))


class OpportunityStudy(unittest.TestCase):
    def test_completed_inputs(self):
        x = bars()
        x[:6,120:125,1] = 100.8
        x[:6,120:125,3] = 100.6
        x[:6,120:125,5] *= 3
        x[:6,120:125,7] *= 4
        known = detect(x)
        self.assertIn((124,0),known["compression"])
        features = describe(x,np.array([125]))
        x[:,125:,:] *= 3
        np.testing.assert_array_equal(features,describe(x,np.array([125])))
        changed = detect(x)
        for key in known:
            self.assertEqual([r for r in known[key] if r[0]<125],
                             [r for r in changed[key] if r[0]<125])

    def test_fees_and_one_position(self):
        orders,end,_ = swing(bars(),[(119,3),(119,1),(150,4)],FRICTION["base"],CAPITAL,0)
        self.assertEqual(len(orders),1)
        trade = orders[0]
        self.assertEqual(trade[:6],[ASSETS[3],120,121,361,362,"time"])
        self.assertAlmostEqual(trade[-3],0)
        self.assertAlmostEqual(end-CAPITAL,trade[6]*((1-FEE)*(1-BUFFER)/((1+FEE)*(1+BUFFER))-1))

    def test_stop_and_delayed_exit(self):
        raw = bars()
        raw[0,121,2] = 95
        raw[0,121,3] = 105
        raw[0,123,5] = 0
        raw[0,124,0] = 96
        orders,_,_ = swing(raw,[(119,0)],FRICTION["base"],CAPITAL,0)
        self.assertEqual(orders[0][3:6],[122,124,"stop"])
        self.assertLess(orders[0][-2],0)

    def test_no_assumed_limit_execution(self):
        raw = bars()
        raw[3,121,2] = 90
        self.assertEqual(retracement(raw,[(119,3)]),[])
        raw[3,122,3] = 99
        raw[3,124,0] = 101
        triggers = retracement(raw,[(119,3),(119,1)])
        self.assertEqual(triggers,[(122,3)])
        orders,_,_ = swing(raw,triggers,FRICTION["base"],CAPITAL,0)
        self.assertEqual(orders[0][2],124)
        self.assertLess(orders[0][-3],0)

    def test_best_day_cannot_qualify_strategy(self):
        days = [[year,"compression","hour","base",1,1,1.] for year in ("2022","2023")]
        summary = [["compression","hour",k,60,55,60,40,9,8,7,5] for k in FRICTION]
        self.assertEqual(choose(days,summary)[0],"compression_hour")
        summary[-1][-1] = -1
        self.assertEqual(choose(days,summary)[0],"cash")

    def test_simultaneous_candidates_and_year_boundary(self):
        a = np.array([[1,120,0],[1,120,1],[1,135,2],[1,150,3]])
        self.assertEqual(rank(a,np.array([1.,2.,0.,-1.])),{1:[(119,1),(119,0)]})
        labels = np.array([[stamp(f"{yr}-12-31"),120,1,1439] for yr in (2022,2023,2024)])
        self.assertEqual([int(ids[0]) for ids in splits(labels,2024)],[0,1,2])
        labels[1,-1] = 1440
        with self.assertRaises(ValueError):
            splits(labels,2024)

    def test_equal_weight_control_is_contemporaneous(self):
        labels = np.array([[stamp("2025-01-01"),t,a,0,0,0,0,0,t+a]
                           for t in SLOTS for a in range(len(ASSETS))])
        slot,day,_ = controls(labels)["2025-01-01",120]
        self.assertEqual(slot,123.5)
        self.assertAlmostEqual(day,SLOTS.mean()+3.5)
        with self.assertRaises(ValueError):
            controls(labels[::-1])
