import unittest
import numpy as np

from intraday40 import DAY, LAST, TICKET, ASSETS, features, execute, rates
from walk40 import train_rows
from replay40 import Account
from exit38 import exit_labels, STEP, edge


class Intraday(unittest.TestCase):
    def setUp(self):
        self.p = np.zeros((LAST,len(ASSETS)))
        self.market = np.tile([100.,1e6,1e6,100.],(1440,len(ASSETS),1))

    def test_feature_clock(self):
        bars = np.tile([100.,101.,99.,100.,1e6,5e5,1000.],(192,len(ASSETS),1))
        original = features(bars)
        bars[96+20:,:,:4] *= 1.1
        after = features(bars)
        np.testing.assert_array_equal(original[:,:21],after[:,:21])
        self.assertFalse(np.array_equal(original[:,21],after[:,21]))
        self.assertAlmostEqual(after[0,93,0,-1],3/96)

    def test_no_training_on_same_month_or_last_day(self):
        days = np.arange(500,dtype=np.int64)*DAY
        chosen = train_rows(days,400*DAY)
        np.testing.assert_array_equal(days[chosen],days[35:399])
        with self.assertRaises(ValueError):
            train_rows(days,250*DAY)
        with self.assertRaises(ValueError):
            train_rows(np.delete(days,50),400*DAY)

    def test_partial_and_multiple_sales(self):
        _,_,buy,sell = rates("normal")
        self.market[1,0,1] = 1000.
        self.market[[14,29,44],0,3] = [102.,101.,100.]
        self.market[46:49,0,2] = [0.,500.,1000.]
        self.market[48,0,0] = 110.
        first,last,reason,paid,qty,left,value,net,path = execute(self.market,0,0,TICKET,mark=True)
        self.assertEqual((first,last,reason),(1,48,"decline"))
        self.assertAlmostEqual(paid,10*buy)
        self.assertAlmostEqual(qty,.1)
        self.assertEqual(left,0)
        self.assertAlmostEqual(value,10.5)
        self.assertAlmostEqual(net,10.5*sell-paid)
        self.assertAlmostEqual(path[-1],net)
        self.assertEqual(len(path),last-first+1)

    def test_end_of_day_and_no_fill(self):
        self.assertEqual(execute(self.market,0,93,TICKET,"late")[:3],(1398,1413,"close"))
        with self.assertRaises(ValueError):
            execute(self.market,0,94,TICKET)
        self.market[1,0,1] = 0
        self.assertIsNone(execute(self.market,0,0,TICKET))
        self.assertIsNone(execute(self.market,1,0,9.99))

    def test_risk_first_then_wait_for_last_fill(self):
        self.market[14,0,3] = 97.
        self.market[16:30,0,2] = 0
        self.p[:4,0] = 1
        account = Account("USDC","normal")
        account.day(0,self.p,self.market)
        self.assertEqual([r[2][-5:] for r in account.trades],["00:00","00:45"])
        self.assertEqual(account.trades[0][7],"risk")
        self.assertEqual(account.trades[0][4][-5:],"00:30")

    def test_failed_liquidation_blocks_following_days(self):
        self.market[:,:,2] = 0
        self.p[:,0] = 1
        account = Account("USDC","normal")
        account.day(0,self.p,self.market)
        account.day(DAY,self.p,self.market)
        self.assertEqual(account.unfinished,1)
        self.assertEqual(len(account.trades),1)
        self.assertTrue(account.halt.startswith("inventory"))
        self.assertAlmostEqual(account.cash,10000-TICKET)

    def test_stop_after_drawdown(self):
        self.p[0,0] = 1
        self.market[14,0,3] = 10
        self.market[16,0,0] = 10
        account = Account("USDC","normal")
        for day in range(3):
            account.day(day*DAY,self.p,self.market)
        self.assertEqual(len(account.trades),2)
        self.assertTrue(account.halt.startswith("drawdown"))

    def test_broader_examples_leave_original_selection_intact(self):
        t = np.arange(5,dtype=np.int64)*STEP
        p = np.zeros((5,len(ASSETS)))
        p[:,0] = [edge()/2,0,2*edge(),0,-1]
        m = np.full_like(p,100.)
        f = np.tile([100.,1e5,1e5],(5,len(ASSETS),2,1))
        args = t,p,m,f,20*DAY
        old = exit_labels(*args)
        new = exit_labels(*args,positive_only=True)
        np.testing.assert_array_equal(old[0],t[[2]])
        np.testing.assert_array_equal(new[0],t[[0,2]])
        for x,y in zip(old,new):
            np.testing.assert_array_equal(x,y[1:])


if __name__=="__main__":
    unittest.main()
