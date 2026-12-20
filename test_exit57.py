import unittest
import numpy as np
from exit57 import ASSETS,DAY,TICKET,LAST,alert,buy,execute,features,order
from wait58 import released,Gated
from train57 import split
from audit57 import triggers


class FirstDip(unittest.TestCase):
    def setUp(self):
        self.day = np.tile([100.,1e6,1e6,100.],(1440,len(ASSETS),1))

    def test_decision_prefix_and_delayed_sale(self):
        day = self.day
        day[4,0,3] = 99.
        t = alert(day,0,0,100.)
        self.assertEqual(t,5)
        entry = buy(day,0,0,TICKET,"late")
        x = features(day[:t],0,0,entry,True)
        day[5:,:,3] = 150.
        day[5:8,0,0] = 110.
        self.assertEqual(t,alert(day,0,0,100.))
        self.assertEqual(features(day[:t],0,0,entry,True),x)
        day[8,0,2] = 0.
        day[9,0,0] = 101.
        r = order(day,0,0,TICKET,"late",True,usdc=True)
        self.assertEqual(r[:3],(3,9,"early"))
        self.assertAlmostEqual(r[6],101*r[4])
        self.assertEqual(r[8][-1],r[7])
        self.assertEqual(len(r[8]),7)

    def test_decline_risk_and_close_have_priority(self):
        for reason,idx,i,prices in [("decline",[14,29,44],0,[102.,101.,99.]),
                                    ("risk",[14],0,[96.]),("close",[1409],93,[99.])]:
            self.setUp()
            self.day[idx,0,3] = prices
            self.assertIsNone(alert(self.day,0,i,100.))
            self.assertEqual(order(self.day,0,i,TICKET,usdc=True)[2],reason)

    def test_only_one_choice_per_position(self):
        class Hold:
            calls = 0
            def predict(self,x,num_threads):
                self.calls += 1
                return [0.]
        h = Hold()
        self.day[[4,9,14],0,3] = [99.,98.,96.]
        r = order(self.day,0,0,TICKET,model=h,usdc=False)
        self.assertEqual(r,execute(self.day,0,0,TICKET))
        self.assertEqual(h.calls,1)
        self.assertEqual(r[2],"risk")

    def test_unsettled_inventory_is_not_discarded(self):
        self.day[4,0,3] = 99.
        self.day[6:,0,2] = 0.
        r = order(self.day,0,0,TICKET,usdc=True)
        self.assertEqual(r[1],1439)
        self.assertEqual(r[4],r[5])
        self.assertEqual(r[7],-TICKET)

    def test_shadow_only_observes_completed_quarters(self):
        self.day[[4,14,29,44],0,3] = [99.,102.,101.,100.]
        self.assertFalse(released(self.day[:45],(0,0,100.)))
        self.assertTrue(released(self.day[:60],(0,0,100.)))
        p = np.zeros((LAST,len(ASSETS)))
        p[0,0] = 1.
        p[1:5,1] = 1.
        account = Gated("USDC","normal")
        account.simulate(0,p,self.day,None)
        self.assertEqual(len(account.skipped),3)
        self.assertEqual(len(account.trades),2)
        self.assertEqual(account.missed,0)
        self.assertEqual(account.trades[-1][2][-5:],"01:00")
        account.simulate(DAY,p,self.day,None)
        self.assertEqual(len(account.trades),4)

    def test_independent_trigger_calculation(self):
        rng = np.random.default_rng(576)
        for i in range(LAST):
            close = 100+np.cumsum(rng.normal(0,.1,1440))
            self.day[:,0,3] = close
            px = close[i*15+1]
            _,event = triggers(close,i*15,px)
            self.assertEqual(alert(self.day,0,i,px),event)

    def test_training_embargo(self):
        t = np.arange(1200,dtype=np.int64)*DAY
        fit,test = split(t,1100*DAY,1190*DAY)
        self.assertEqual(np.flatnonzero(fit)[-1],1098)
        self.assertEqual(np.flatnonzero(test)[0],1100)
        self.assertEqual(np.flatnonzero(test)[-1],1189)


if __name__=="__main__":
    unittest.main()
