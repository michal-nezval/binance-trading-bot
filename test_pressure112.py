import unittest
import numpy as np
from test_fills93 import market
import simulate112 as v
import pressure112 as p
import matched112


class SpotPressure(unittest.TestCase):
    def setUp(self):
        self.offset=p.LOOKBACK+1
        self.x=np.tile([100.,200.,100.,200.,100.],(self.offset+1300,1))
        self.end=self.offset-1
        self.x[self.end-15:self.end,1:]=[400,220,200,99]
        self.x[self.end-1,0]=101

    def test_strict_clock_and_first_daily(self):
        first,_,_=p.select(self.x,self.offset)
        self.assertEqual(first["opposing"],0)
        self.assertEqual(first["spot"],0)
        self.x[self.end:]=[80,200,0,200,200]
        changed,_,_=p.select(self.x,self.offset)
        self.assertEqual(changed["opposing"],0)
        self.assertEqual(changed["spot"],0)

    def test_futures_tie_and_missing_volume(self):
        self.x[:,4]=100
        self.assertEqual(p.direct(self.x[:self.end]),("spot","aligned"))
        self.x[self.end-61,3:]=0
        self.assertFalse(p.direct(self.x[:self.end]))
        found,_,missing=p.select(self.x,self.offset)
        self.assertGreater(missing,0)
        self.assertNotEqual(found.get("spot"),0)

    def test_no_turnover_or_price_impulse(self):
        self.x[:self.end,1]=400
        self.assertFalse(p.direct(self.x[:self.end]))
        self.x[:self.end-15,1]=200
        self.x[self.end-1,0]=100.2
        self.assertFalse(p.direct(self.x[:self.end]))

    def test_four_hours_and_risk(self):
        day="2026-03-04"
        account=v.q.Account("opposing","normal",diagnostics=False)
        tape=market((1171,100,500,0),(1411,104,500,1))
        self.assertEqual(v.run_account(account,day,1170,tape,True),1)
        self.assertEqual(account.ledger[-1][-1].trigger,1410)
        tape=market((1,100,500,0),(3,95,500,1),risk=1)
        self.assertEqual(v.run_account(account,"2026-03-05",0,tape,True),1)
        self.assertEqual(account.ledger[-1][-1].trigger,2)

    def test_omitted_days_stay_in_account(self):
        day="2026-01-03"
        account=v.q.Account("opposing","normal",excluded=(day,),diagnostics=False)
        self.assertEqual(v.run_account(account,day,0,None,True),0)
        self.assertEqual(account.daily,{day:0.})

    def test_equal_frequency_control(self):
        x=matched112.compare({"a":[(1,1,False),(2,3,True)],"b":[(7,None,True)]})
        self.assertEqual(x["n"],2)
        self.assertEqual(x["random_interval"],[3.,3.])
        self.assertEqual(x["earlier_spot_same_days"],3.)
        self.assertEqual(x["net"],4.)

    def test_period_and_splits_follow_this_grid(self):
        days=p.s.dates("2026-03-15","2026-04-15")
        tape=market((1,100,300,0),(241,102,300,1))
        runs={}
        for sc in p.o.SCENARIOS:
            for arm in p.ARMS:
                acc=v.q.Account(arm,sc,diagnostics=False)
                for d in days:
                    v.run_account(acc,d,0 if d=="2026-04-01" else None,tape,False)
                runs[arm,sc,"standard"]=acc
        summary=v.describe(runs,days)["normal"]["arms"]["spot"]["standard"]
        self.assertEqual(summary["early"],0.)
        self.assertGreater(summary["recent"],0.)
        self.assertEqual(summary["days"],31)
