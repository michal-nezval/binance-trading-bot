import unittest
import numpy as np
import audit157 as a
from audit157 import s,f,g


class Regime(unittest.TestCase):
    def test_feature_clock(self):
        x=np.ones((g.HISTORY,8,8))
        x[-15:,:4,:4]=.96
        x[-1,0,:4]=.94
        row=dict(zip(g.FIELDS,g.features(x,0),strict=True))
        self.assertAlmostEqual(row["selected"],.06)
        self.assertAlmostEqual(row["fourth"],.04)
        self.assertAlmostEqual(row["trend1h"],0)
        self.assertAlmostEqual(row["trend7d"],0)
        self.assertAlmostEqual(row["last1m"],0)
        self.assertEqual(len(set(g.FIELDS+["day","minute","asset"])),len(g.FIELDS)+3)
        x[0,0,3]=np.nan
        with self.assertRaises(ValueError):
            g.features(x,0)

    def test_week_and_day(self):
        x=np.ones((g.HISTORY,8,8))
        x[0,:,3]=2.
        x[-1456: -1455,:,3]=4.
        y=g.features(x,2)
        self.assertAlmostEqual(y[g.FIELDS.index("trend7d")],-np.log(2))
        self.assertAlmostEqual(y[g.FIELDS.index("trend1d")],-np.log(4))

    def test_embargo(self):
        with self.assertRaises(ValueError):
            f.fit([dict(day="2024-03-31")],"2024-03-31")
        with self.assertRaises(ValueError):
            f.fit([dict(day="2023-01-01")],"2022-12-31")

    def test_entry(self):
        days={"a":dict(signal=dict(immediate=40,asset="ETH")),"b":dict(signal=None)}
        preds={("a","regime"):dict(take="0",minute="40",asset="ETH")}
        self.assertIsNone(s.screened(days,preds,"regime")["a"]["signal"])
        self.assertIsNotNone(s.screened(days,preds,"all")["a"]["signal"])
        preds["a","regime"]["minute"]="45"
        with self.assertRaises(ValueError):
            s.screened(days,preds,"regime")

    def test_pair_brier(self):
        metric=f.metrics(dict(win=np.array([.8]),value=np.array([1.])),
                         np.array([.1]),np.array([-.1]),np.ones(1))
        self.assertAlmostEqual(metric["normal_brier"],.04)
        self.assertAlmostEqual(metric["mixture_brier"],.34)
        self.assertAlmostEqual(metric["taken_mean"],0.)

    def test_permutation(self):
        y=np.array([-5.,5.,4.,4.,3.])
        pred=np.array([False,True,True,True,False])
        result=a.random_subsets(y,pred,[0,0,1,1,2],5000)
        self.assertEqual(result["observed"],13.)
        self.assertEqual(result["interval"],[3.,13.])
        self.assertTrue(2300<result["exceed"]<2700)
