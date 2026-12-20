import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from blind import ASSETS, BLIND, CONTROL, HOLDOUT, DAY, STEP
    from blind import daily_window, reconcile
    import blind_audit
    from exits import Order, MINUTE
    from market import stamp


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class BlindTests(unittest.TestCase):
    def setUp(self):
        day=stamp("2025-02-01")
        start=day+DAY-STEP*2
        self.order=Order("ICPUSDT",start,100,1000,.2)
        self.rows=[[t,100,101,99,100,3,t+MINUTE-1,300,10,1,100]
                   for t in range(start,day+DAY-STEP+MINUTE,MINUTE)]

    def test_disjoint_baskets(self):
        self.assertEqual(len(set(BLIND)),8)
        self.assertFalse(set(BLIND)&set(ASSETS+CONTROL+HOLDOUT))

    def test_leading_empty_minute_is_not_a_trade(self):
        self.rows[0][1:6]=[90,90,90,90,0]
        self.rows[0][7:11]=[0,0,0,0]
        bars=daily_window(self.order,self.rows)
        self.assertEqual(bars[0][6],0)
        reconcile(bars,np.array([[100,101,99,100,4200,1400]],dtype=float).T)
        self.rows[1][1]=99
        with self.assertRaises(ValueError):
            daily_window(self.order,self.rows)

    def test_reconstruct_bars_including_turnover_and_taker_amounts(self):
        bars=daily_window(self.order,self.rows)
        self.assertEqual(len(bars),16)
        expected=np.array([[100,101,99,100,4500,1500]],dtype=float).T
        reconcile(bars,expected)
        for i in range(6):
            wrong=expected.copy()
            wrong[i,0]+=1.
            with self.assertRaises(ValueError):
                reconcile(bars,wrong)

    def test_precision_and_missing_minutes(self):
        expected=daily_window(self.order,self.rows)
        for r in self.rows:
            r[0]*=1000
            r[6]=r[6]*1000+999
        self.assertEqual(daily_window(self.order,self.rows),expected)
        with self.assertRaises(ValueError):
            daily_window(self.order,self.rows[1:])
        self.rows[0][6]-=1
        with self.assertRaises(ValueError):
            daily_window(self.order,self.rows)

    def test_accounting_uses_shared_opening_cash_and_all_costs(self):
        a=dict(pair="ICPUSDT",trend="1",planned_utc="2025-01-01 00:15",
               after_stop=.2,basis=2000,pnl=100,reason="time",proceeds=2100)
        b=dict(a,pair="CHZUSDT",basis=1000,pnl=-50,proceeds=950)
        totals=blind_audit.totals(blind_audit.reconcile([a,b],.005))
        self.assertEqual(totals[3:8],[4000,3000,.75,1500.,50])
        self.assertAlmostEqual(totals[9],3050/(.999*.9995)-3000/(1.001*1.0005))
        with self.assertRaises(ValueError):
            blind_audit.reconcile([a,a],.02)
        with self.assertRaises(ValueError):
            blind_audit.reconcile([a,dict(b,proceeds=975)],.005)
        with self.assertRaises(ValueError):
            blind_audit.reconcile([a,b],.01)
