import unittest
import numpy as np
from intraday40 import execute, rates, DAY, TICKET, LAST, ASSETS
from split42 import targets,score
from panel43 import history,outcome,sample,STEP
from review43 import compare,required
from attribution44 import daily,intervals,SPAN,METRICS


class Labels(unittest.TestCase):
    def test_fill_movement_and_slippage(self):
        day = np.tile([100.,1e6,1e6,100.],(1,1440,len(ASSETS),1))
        day[0,1,0,1] = 1000.
        day[0,1,1,1] = 0.
        day[0,1411,0,0] = 102.
        day[0,:,2,2] = 0.
        y = np.zeros((1,LAST,len(ASSETS)))
        for a in (0,2):
            y[0,0,a] = execute(day[0],a,0,TICKET)[7]/TICKET*1e4
        f,g = targets(day,y)
        self.assertAlmostEqual(f[0,0,0],10*rates("normal")[2]/125)
        self.assertAlmostEqual(g[0,0,0],200.)
        self.assertEqual(f[0,0,1],0.)
        self.assertAlmostEqual(g[0,0,2],-10000.)
        y[0,0,1] = 10
        with self.assertRaises(ValueError):
            targets(day,y)

    def test_expected_pnl_preserves_covariance(self):
        sizes = np.array([0.,.1,1.])
        gross = np.array([0.,150.,-50.])
        weighted = np.average(gross,weights=sizes)
        self.assertAlmostEqual(score(sizes.mean(),weighted),score(sizes,gross).mean())
        self.assertEqual(score(-1.,500.),0.)
        self.assertEqual(score(2.,500.),score(1.,500.))


class Books(unittest.TestCase):
    def book(self,qty=5.,mid=100.):
        return dict(state="ok",bids=[(mid-.01,qty)],asks=[(mid+.01,qty)],floor=90.,ceiling=110.,
                    age=0,spread=2.,mid=mid)

    def test_partial_and_stale(self):
        self.assertEqual(sample(self.book(.02))["state"],"partial")
        stale = sample(dict(state="stale"))
        start = sample(self.book())
        self.assertIsNone(outcome(start,stale)[-1])
        self.assertIsNone(history(start,stale)[-1])
        self.assertEqual(history(start,start)[-3:],[0.,0.,0.])
        self.assertIsNone(sample(dict(self.book(),floor=99.99))["imbalance"])

    def test_implied_break_even(self):
        start = sample(self.book())
        _,_,cost,gross,net = outcome(start,start)
        self.assertEqual(gross,0)
        self.assertAlmostEqual(required(gross,net),cost)
        self.assertAlmostEqual(net,(99.99/100.01*.999/1.001-1)*10000)

    def test_rolling_cost_excludes_present_and_other_pairs(self):
        keys = [("BTC",0),("ETH",0),("BTC",STEP),("BTC",DAY+STEP*2)]
        x = {k:dict(state="ok",cost_bp=22.) for k in keys}
        costs = dict(zip(keys,[21.,50.,32.,24.]))
        y = {k:dict(entry_state="ok",net15_bp="-20",gross15_bp="0",cost60_bp=v) for k,v in costs.items()}
        rows,n = compare(x,y,costs)
        self.assertEqual(n,4)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][-2],21.)
        with self.assertRaises(ValueError):
            compare(x,y,{})


class Attribution(unittest.TestCase):
    def test_separation_and_past_only(self):
        p = np.zeros((2,LAST,len(ASSETS)))
        p[:,0,0] = 1
        f = np.ones_like(p)
        f[:,0,0] = .5
        g = np.zeros_like(p)
        g[1,0,0] = 100
        returns = np.concatenate((np.full((SPAN,LAST,len(ASSETS)),2.),score(f,g)))
        result = daily(p,returns,f,g)
        values = {k:result[:,i+1] for i,k in enumerate(METRICS)}
        self.assertEqual(values["prior_market"][0],2.)
        self.assertAlmostEqual(values["equal_size_price"][0],0.)
        self.assertGreater(values["quantity_effect"][0],0.)
        self.assertGreater(values["equal_size_price"][1],0.)
        np.testing.assert_allclose(values["pair_advantage"],values["equal_size_price"]+values["quantity_effect"])
        self.assertAlmostEqual(values["no_slip"][0],-10/rates("normal")[2])

    def test_blocks_retain_no_signal_dates(self):
        rows = np.tile([1.,2.,3.],(61,1))
        rows[::2]=0
        mean,limits,n = intervals(rows)
        self.assertEqual(n,5000)
        np.testing.assert_array_equal(mean,[2,3])
        np.testing.assert_array_equal(limits,[[2,3],[2,3]])


if __name__=="__main__":
    unittest.main()
