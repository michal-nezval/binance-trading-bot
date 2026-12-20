import unittest
from dataclasses import replace

try:
    import numpy as np
except ImportError:
    np=None
else:
    from evening_bounds import bounds
    from exit_learning import Observation,describe,fit,learn,score,NAMES
    from exit_learning_replay import choose
    from exits import Exit
    from market import stamp
    from spot_archive import DAY


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class ExitLearningTests(unittest.TestCase):
    def setUp(self):
        self.b=np.tile([100.,100.,100.,100.,10000.,100.,100.,5200.],(241,1))
        self.p=Exit("extra",lead=30,target=.006)
        self.t=stamp("2022-01-01")
        self.x=describe(self.b,60,self.p)
        self.rows=[Observation(self.t-i*DAY,"ETHUSDT",60,self.x,.002,125.) for i in range(1,81)]

    def test_decision_is_invariant_to_future_market_changes(self):
        model=fit(self.rows,"2022-01",60)
        choices=choose(self.t,self.b,self.p,{("2022-01",60):model})
        self.b[60:]=0.
        self.assertEqual(self.x,describe(self.b,60,self.p))
        self.assertEqual(choices,dict(hour=60,mean=60,model=60,guard=60))
        self.assertEqual(len(self.x),len(NAMES))
        self.assertIsNone(describe(self.b,60,replace(self.p,switch_signal=60)))
        self.b[59,1:4]=102.,99.,101.
        self.assertIsNone(describe(self.b,60,self.p))
        self.b[59,1:4]=102.,91.,100.
        self.assertIsNone(describe(self.b,60,self.p))

    def test_fit_requires_settled_earlier_month_and_enough_observations(self):
        extra=[replace(self.rows[0],time=self.t+DAY,benefit=-1.),
               replace(self.rows[0],time=self.t-731*DAY,benefit=-1.),
               replace(self.rows[0],age=120,benefit=-1.)]
        self.assertIsNone(fit(self.rows[:-1]+extra,"2022-01",60))
        model=fit(self.rows+extra,"2022-01",60)
        self.assertEqual(model[0],80)
        self.assertAlmostEqual(score(model,self.x),.002)

    def test_current_label_cannot_affect_first_exit(self):
        current=replace(self.rows[0],time=self.t)
        base=self.rows+[replace(r,age=120) for r in self.rows]
        plans,_,_=learn(base+[current,replace(current,age=120)])
        other,_,_=learn(base+[replace(current,benefit=-.3),replace(current,age=120)])
        self.assertEqual(plans,other)
        self.assertEqual(plans["model"],{self.t:60})
        self.assertFalse(plans["original"])

    def test_bound_disallows_avoiding_bad_days(self):
        rows=[["normal","2022-01-01",s+"USDT",int(s=="SOL"),125.,-4.,-2.,-3.,-4.]
              for s in ("ETH","SOL","XRP","DOGE")]
        rows[0][4:]=[0.,0.,0.,0.,0.]
        one,=bounds(rows)
        self.assertEqual(one[1:],[3,False,-4.,-2.,-4.,-2.])
        with self.assertRaises(ValueError):
            list(bounds(rows[:-1]))
