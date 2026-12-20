import unittest
import numpy as np
from intraday40 import DAY,ASSETS,LAST,stamp
from trail48 import widths,trigger,trailing
from confirm50 import confirm
from examples51 import permitted,classify,episodes
from winners51 import folds,selection,decide,DATES
from review51 import hard_pairs
from contrast52 import groups,veto
from bias52 import ungrouped


class Exit(unittest.TestCase):
    def test_trailing_and_risk_precedence(self):
        self.assertEqual(trigger([101,110,109,108,115],100,.015),(4,"trail"))
        self.assertEqual(trigger([110,97,111],100,.03),(2,"risk"))
        self.assertEqual(trigger([101,102,100],100,.03),(3,"close"))
        with self.assertRaises(ValueError):
            trigger([101],100,.1)

    def test_causal_width(self):
        bars = np.tile([100.,100.2,99.8,100.,1000.,500.,12.],(111,len(ASSETS),1))
        before = widths(bars)
        bars[15+21:,:,1] = 110
        after = widths(bars)
        np.testing.assert_array_equal(before[:,:22],after[:,:22])
        self.assertAlmostEqual(before[0,21,0],.012)
        self.assertGreater(after[0,22,0],before[0,22,0])
        self.assertAlmostEqual(after[0,50,0],.03)

    def test_liquidation(self):
        day = np.tile([100.,1e6,1e6,100.],(1440,len(ASSETS),1))
        w = np.full((LAST,len(ASSETS)),.03)
        day[1411:,0,2] = 0
        trade = trailing(day,0,93,125,mark=True,width=w)
        self.assertEqual(trade[1:3],(1439,"close"))
        self.assertGreater(trade[5],0.)
        self.assertEqual(trade[7],-125.)
        self.assertEqual(trade[8][-1],-125.)

    def test_two_signals_and_non_decreasing_clock(self):
        p = np.zeros((2,LAST))
        p[0,-1] = 7
        p[1,:6] = [1,2,-1,3,4,5]
        prices = np.ones_like(p)
        prices[1,:6] = [10,11,12,13,12,14]
        result = confirm(p,prices)
        np.testing.assert_array_equal(result[1,:6],[0,2,0,0,0,5])
        self.assertEqual(result[0,-1],0)


class Cases(unittest.TestCase):
    def test_label_boundaries_and_partial_failure(self):
        net = np.array([-100,-99,0,99,100,200])
        np.testing.assert_array_equal(classify(net,np.array([False]*5+[True])),[0,1,1,1,2,0])

    def test_episode_gap_same_day_and_asset_only(self):
        labels = np.zeros((2,LAST,len(ASSETS)),int)
        labels[0,[0,4,9,10,93],0] = 2
        labels[0,1,1] = labels[1,0,0] = 2
        start = episodes(labels)
        np.testing.assert_array_equal(np.flatnonzero(start[0,:,0]),[0,9,93])
        self.assertEqual(start.sum(),5)

    def test_embargo_and_quarantine(self):
        dates = np.array([stamp(d) for d in ("2022-01-01","2023-02-14","2023-02-15","2023-02-16",
                                             "2024-04-01","2024-04-02")],dtype=np.int64)
        np.testing.assert_array_equal(permitted(dates),[False,False,False,True,False,True])
        t = np.arange(stamp("2022-01-01"),stamp("2026-12-01"),DAY,dtype=np.int64)
        t = t[permitted(t)]
        observed = []
        for _,start,end in folds():
            used = selection(t,start)
            self.assertEqual(t[used][-1],start-2*DAY)
            observed.extend(t[(t>=start)&(t<end)])
        np.testing.assert_array_equal(observed,DATES)

    def test_expected_net_and_probability(self):
        prob = np.array([[.4,.3,.3],[.2,.5,.3],[.01,.97,.02]])
        actual = decide(prob,np.array([-100.,-20.,200.]))
        np.testing.assert_allclose(actual,[0.,30.,0.])
        with self.assertRaises(ValueError):
            decide(prob*2,np.ones(3))

    def test_no_reused_loser_or_same_day(self):
        c = np.ones((3,4,len(ASSETS)),dtype=int)
        c[0,:2,0]=2
        c[0,2,0]=c[1,0,0]=c[2,0,0]=0
        atr = np.ones_like(c,dtype=float)
        atr[2,0,0] = 1.2
        dates = stamp("2025-01-01")+np.arange(3,dtype=np.int64)*DAY
        for fn in (hard_pairs,ungrouped):
            sample = list(fn(c,atr,dates))
            self.assertEqual(len(sample),1)
            self.assertEqual(sample[0][1],(1,0,0))
            rows,labels = groups(c[...,None],sample)
            np.testing.assert_array_equal(rows[:,0],2*labels)

    def test_veto_does_not_choose_runner_up(self):
        s = np.zeros((1,2,len(ASSETS)))
        s[:,:,:2] = [4,2]
        rank = np.ones_like(s)
        rank[0,0,0]=0
        chosen = veto(s,rank,np.zeros(len(ASSETS)))
        self.assertEqual(chosen[0,0].sum(),0)
        self.assertEqual(chosen[0,1].sum(),4)
