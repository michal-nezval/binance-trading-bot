import unittest

import numpy as np

from cross26 import N, TAIL, market_features, volume_features, rolling_totals
from cross_models26 import select


class CrossFeatures(unittest.TestCase):
    def test_reference_excludes_asset_and_btc(self):
        rng = np.random.default_rng(16)
        r = rng.normal(0,.001,120)
        changes = np.column_stack((r,r,*([-r]*6)))
        levels = np.exp(np.vstack([np.zeros(8),np.cumsum(changes,axis=0)]))
        x = market_features(levels,np.array([121]),np.array([1]))[0]
        self.assertAlmostEqual(x[0],1)
        self.assertAlmostEqual(x[1],-1)
        self.assertAlmostEqual(x[2],-100*r[-15:].sum())
        self.assertAlmostEqual(x[4],200*r[-15:].sum())

    def test_missing_early_return_not_a_zero_correlation(self):
        closes = np.ones((130,8))
        closes[4,6] = np.nan
        x = market_features(closes,np.array([121]),np.array([3]))
        self.assertTrue(np.isnan(x).all())

    def test_seasonality_and_no_future(self):
        amounts = np.ones((TAIL+4,2,3))
        amounts[TAIL-15:TAIL,1] = [3.,2.,1.]
        amounts[TAIL:] = 1e8
        total = rolling_totals(amounts)
        x = volume_features(total,np.array([TAIL]),np.array([1]))[0]
        self.assertAlmostEqual(x[0],np.log(3))
        self.assertAlmostEqual(x[1],np.log(2))
        self.assertAlmostEqual(x[4],1/3-1)
        for day in range(1,10):
            amounts[TAIL-day*N-5,0] = np.nan
        y = volume_features(rolling_totals(amounts),np.array([TAIL]),np.array([1]))
        self.assertTrue(np.isnan(y).all())

    def test_market_inputs_end_before_signal(self):
        x = np.exp(np.random.default_rng(6).normal(0,.1,(140,8)))
        args = np.array([123,124]),np.array([3,5])
        a = market_features(x,*args)
        x[124:] *= 10000
        np.testing.assert_array_equal(a,market_features(x,*args))

    def test_disjoint_feature_sets(self):
        x = np.arange(31).reshape(1,-1)
        np.testing.assert_array_equal(select(x,"base"),x[:,:21])
        np.testing.assert_array_equal(select(x,"corr"),x[:,:26])
        np.testing.assert_array_equal(select(x,"volume")[:,21:],x[:,26:])
        np.testing.assert_array_equal(select(x,"both"),x)
