import unittest

try:
    import numpy as np
except ImportError:
    np=None
else:
    from entry_learn import describe,monthly,choose,START,INPUTS
    from entry_learn_audit import random_sums
    from daily_switch import evaluate
    from exits import Order,Exit,MARKETS
    from market import STEP
    from spot_archive import DAY


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class ClockLearningTests(unittest.TestCase):
    def test_primary_cannot_lose_protection_after_second_stop(self):
        pair="XRPUSDT"
        def purchase(t):
            return Order(pair,t,100.,5000.,.10)
        first=START+STEP
        repeat=first+7*DAY
        main=repeat+3*STEP
        plan=[[(first,[purchase(first)],None)],
              [(repeat,[purchase(repeat)],Exit("extra",lead=30,target=.006,switch_signal=30)),
               (main,[purchase(main)],None)]]
        bars={}
        for t in (first,repeat,main):
            b=bars[pair,t]=np.tile([100.,100.,100.,100.,500000.,100.,5000.,250000.],(241,1))
            if t!=main:
                b[2,2]=90.
        _,log=evaluate(plan,{},bars,MARKETS[0],START)
        self.assertEqual([r[6] for r in log],["stop","stop","time"])
        self.assertAlmostEqual(log[-1][5],.05*(10000+sum(r[-1] for r in log[:2])))

    def test_features_use_only_closed_candles(self):
        data=np.ones((6,5,120))*100
        data[5]*=.5
        data[2:4,2,95]=90.
        pair,obs=describe(data,96)
        self.assertEqual(pair,"SOLUSDT")
        self.assertAlmostEqual(obs[1],-.1)
        data[:,:,96:]=np.nan
        self.assertEqual(describe(data,96),(pair,obs))
        data[3,1,95]=np.nan
        with self.assertRaises(ValueError):
            describe(data,96)

    def test_monthly_fit_ignores_future_cash_and_decision_stops_early(self):
        days=START+np.arange(-160,8,dtype=np.int64)*DAY
        x=np.ones((len(days),6,len(INPUTS)))
        y=np.zeros((len(days),6))
        y[:,1]=.003
        y[:,4]=.002
        y[days>=START]=np.nan
        x[days>=START]=np.nan
        model,last,count=monthly(days,x,y,START,"adaptive")
        self.assertEqual((last,count),(START-DAY,160))
        decision,seen=choose(model,x[0,:2])
        self.assertEqual((decision,len(seen)),(1,2))
        self.assertLess(seen[0],0.)
        self.assertGreater(seen[1],0.)
        with self.assertRaises(ValueError):
            monthly(days,x,y,START+DAY,"adaptive")

    def test_fallback_is_last_and_shuffling_preserves_months(self):
        days=START+np.arange(-160,0,dtype=np.int64)*DAY
        x=np.ones((len(days),6,len(INPUTS)))
        y=np.zeros((len(days),6))
        model,_,_=monthly(days,x,y,START,"guard")
        self.assertEqual(choose(model,x[0])[0],5)
        marks=np.arange(6)[None,:]*np.array([[1],[1],[100],[100]])
        samples=random_sums(marks,np.array(["A","A","B","B"]),np.array([0,2,3,5]),100)
        np.testing.assert_array_equal(samples,np.full(100,802))
