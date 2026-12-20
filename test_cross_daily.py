import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from cross_daily import features,fit,labels,select_day,SLOTS,POOL,DAY,STEP,HORIZON
    from cross_breadth import choose


@unittest.skipIf(np is None,"Cross-sectional research uses NumPy")
class CrossTests(unittest.TestCase):
    def test_primary_before_breadth_before_evening(self):
        from cross_priority import combine
        from exits import Order
        morning=Order("BTCUSDT",STEP,100,100,.10)
        evening=Order("SOLUSDT",79*STEP,100,100,.025)
        initial=Order("XRPUSDT",STEP,100,100,.20)
        late=Order("ETHUSDT",40*STEP,100,100,.20)
        book=combine({STEP:[initial]},[evening],{STEP:[morning]})
        self.assertEqual(book,[[(STEP,[initial],None)]])
        first,second=combine({late.time:[late]},[evening],{STEP:[morning]})[0]
        self.assertEqual(first[1],[morning])
        self.assertEqual(first[2].name,"breadth")
        self.assertEqual(first[2].switch_signal,38*15)
        self.assertEqual(second,(late.time,[late],None))

    def test_separate_risk_does_not_halve_unrelated_strategy(self):
        from daily_switch import evaluate
        from exits import Order,Exit,MARKETS
        from regime_test import FIRST
        from engine import CAPITAL
        a=FIRST+STEP
        t=a+DAY
        o=Order("ETHUSDT",a,100,1e6,.025)
        main=Order(o.pair,t,100,1e6,.10)
        plan=[[(a,[o],Exit("extra",stop=.01,lead=30))],[(t,[main],None)]]
        same=[(100,100,100,100,1e6,100,1e4,5e5)]*241
        drop=list(same)
        drop[2]=(100,100,98,99,1e6,99,1e4,5e5)
        bars={(o.pair,a):drop,(o.pair,t):same}
        for separate,ratio in ((True,.10),(False,.05)):
            _,ledger=evaluate(plan,{},bars,MARKETS[0],FIRST,separate=separate)
            self.assertEqual(ledger[0][6],"stop")
            self.assertAlmostEqual(ledger[1][5],ratio*(CAPITAL+ledger[0][-1]))

    def test_select_day_does_not_wait_for_better_later_score(self):
        x=np.zeros((len(SLOTS),4))
        allow=np.ones_like(x,dtype=bool)
        self.assertIsNone(select_day(x,x,allow,"signal"))
        self.assertEqual(select_day(x,x,allow,"daily"),(len(SLOTS)-1,0))
        x[0,0]=.01
        allow[0,0]=False
        x[1,2]=.005
        x[-1,3]=.1
        self.assertEqual(select_day(x,x,allow,"daily"),(1,2))
        self.assertEqual(select_day(x,x,allow,"signal"),(1,2))

    def test_month_cutoff_prevents_future_labels(self):
        times=np.array([0,DAY,2*DAY],dtype=np.int64)
        x=np.ones((3,4,2))
        m=np.ones((3,2))
        y=np.zeros((3,4))
        obs=(times,x,m,y,None)
        before=fit(obs,2*DAY)
        y[-1]=.5
        x[-1]=.5
        m[-1]=.5
        after=fit(obs,2*DAY)
        self.assertEqual(before[-1],2)
        for i in range(2):
            np.testing.assert_array_equal(before[i],after[i])
        times[1]=2*DAY-STEP
        with self.assertRaises(ValueError):
            fit(obs,2*DAY)

    def test_wait_candle_does_not_affect_outcome(self):
        a=np.full((7,len(POOL),HORIZON+2),100.)
        a[:,0,0]=10.
        a[0,0,-1]=115.
        a[2,1,1]=91.
        a[0,2,6]=a[2,2,6]=85.
        np.testing.assert_allclose(labels(a)[:3],[.15,-.08,-.15])

    def test_features_use_complete_data_and_are_centered(self):
        hist=np.full((7,len(POOL),97),100.)
        hist[3,0,-1]=101.
        x,m,reserve=features(hist,0)
        np.testing.assert_allclose(x.mean(0),0,atol=1e-14)
        self.assertEqual(x[:,24].argmax(),0)
        np.testing.assert_array_equal(reserve,np.ones(len(POOL)))
        hist[4,1,-1]=np.nan
        with self.assertRaises(ValueError):
            features(hist,0)

    def test_breadth_and_momentum_are_distinct(self):
        data=np.full((len(POOL),3),100.)
        data[8,0]=115.
        self.assertIsNone(choose(data,32))
        data[:,0]+=3
        self.assertEqual(choose(data,32)[0],8)
        self.assertEqual(choose(data,8)[0],0)
        data[:,2]=130
        self.assertIsNone(choose(data,32))
        data[4,1]=np.nan
        self.assertIsNone(choose(data,4))
