import unittest
import numpy as np

import cnn26
import long26
import partial26
import pretrain26
import wide26


class InterimMinutes(unittest.TestCase):
    def setUp(self):
        self.trades = np.array([[10,20,2,30,31,60_000_000,0],
                                [11,21,3,32,32,60_100_000,1],
                                [12,19,1,33,33,180_000_000,0]],float)

    def test_minutes_volume_counts_and_empty_slots(self):
        result = partial26.bars(self.trades,0,18)
        np.testing.assert_array_equal(result[:4],[
            [18,18,18,18,0,0,0,0],[20,21,20,21,5,103,3,40],
            [21,21,21,21,0,0,0,0],[19,19,19,19,1,19,1,19]])

    def test_corrupt_prints_are_rejected(self):
        for column,val in [(0,13),(3,31),(1,0),(2,-1),(5,30_000_000),(6,2)]:
            data = self.trades.copy()
            data[1,column] = val
            with self.assertRaises(ValueError):
                partial26.bars(data,0,18)


class Training(unittest.TestCase):
    def test_only_closed_bars_and_btc(self):
        data = np.arange(32*5,dtype=float).reshape(-1,5)
        btc = data+7
        x = pretrain26.clips(data,btc,np.array([240,247]))
        data[30:] += 100
        btc[30:] -= 100
        np.testing.assert_array_equal(x,pretrain26.clips(data,btc,np.array([240,247])))
        np.testing.assert_array_equal(x[0],x[1])
        self.assertEqual(x[0,-1,-1],btc[29,0])
        with self.assertRaises(ValueError):
            pretrain26.clips(data,btc,np.array([239]))

    def test_checkpoints_match_original_training_and_reload(self):
        rng = np.random.default_rng(26)
        a = rng.normal(size=(11,30,8))
        a[1,2,:] = np.nan
        y = rng.normal(size=9)
        preds,w = long26.learn("short",1701,a[:9],y,a[9:],(12,48,96),True)
        x = cnn26.windows(cnn26.normalize(a,w["center"],w["scale"]))
        original = cnn26.fit(x[:9],(y-y.mean())/y.std(),1701)
        np.testing.assert_allclose(preds[48],y.mean()+y.std()*cnn26.forward(x[9:],original)[0])
        for j,p in enumerate(original):
            np.testing.assert_allclose(w[f"48_1701_{j}"],p)
        _,other = long26.learn("short",1701,a[:9],y,a[9:]*99,(12,48,96),True)
        for k in w:
            np.testing.assert_array_equal(other[k],w[k])

    def test_validation_never_reads_check_rows(self):
        keys = [(cnn26.stamp(d),5) for d in ("2026-11-01",*long26.DATES_DEV)]
        folds = list(long26.folds(keys[:-1]))
        self.assertEqual([len(a) for _,a,b in folds],[1,2,3])
        for _,a,b in folds:
            self.assertLess(a.max(),b.min())
        with self.assertRaises(ValueError):
            list(long26.folds(keys))

    def test_matched_original_requires_same_execution_and_features(self):
        x = np.arange(4).reshape(4,1,1)
        y = np.array([4.,7.])
        past = [(1,0),(2,6)]
        later = [(5,7),(6,2)]
        rows = (dict(net=1),dict(net=2))
        ref = (x[1:2],y[1:],x[2:3],past[1:],later[:1])
        a,b = wide26.matched(x,y,past,later,rows,ref,rows[:1])
        np.testing.assert_array_equal(a,[1])
        np.testing.assert_array_equal(b,[0])
        with self.assertRaises(ValueError):
            wide26.matched(x,y,past,later,rows,ref,rows[1:])
        with self.assertRaises(AssertionError):
            wide26.matched(x+1,y,past,later,rows,ref,rows[:1])

    def test_fixed_ridge_training_ignores_test_distribution(self):
        x = np.array([[1.,2.],[1.,4.],[1.,6.]])
        y = np.array([3.,7.,8.])
        p,w = wide26.linear(x,y,x)
        q,z = wide26.linear(x,y,np.vstack([x,[1.,1e8]]))
        for key in w:
            np.testing.assert_array_equal(w[key],z[key])
        np.testing.assert_allclose(q[:3],p)
        self.assertAlmostEqual(p.mean(),y.mean())
