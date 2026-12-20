import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from wider_reversal import combine,plan_for,Order,EVENING,STEP,size,exit_cap,POOL,ORIGIN
    from wider_check import warning
    from wider_skip import random_omissions


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class WiderTests(unittest.TestCase):
    def setUp(self):
        self.t=12*STEP
        self.early=Order("XLMUSDT",self.t,1,1,.35)
        self.tie=Order("LTCUSDT",self.t,1,100,.10)
        self.later=Order("FILUSDT",self.t+STEP,1,300,.35)
        self.evening=Order("DOGEUSDT",EVENING+STEP,1,500,.025)
        self.main=Order("ETHUSDT",self.t+4*STEP,1,200,.20)

    def test_select_before_capacity_even_if_order_cannot_fill(self):
        first=combine([{0:[self.later]},{0:[self.early]},{0:[self.tie]}])
        self.assertEqual(first[0],[self.early,self.tie])
        self.assertEqual(list(plan_for({},[self.evening],{self.t:[self.early]}))[0][0][1],[self.early])
        with self.assertRaises(ValueError):
            combine([{0:[self.early,self.later]}])

    def test_switch_and_limited_allocation(self):
        batch=[self.early,self.tie]
        plan=list(plan_for({self.main.time:[self.main]},[self.evening],{self.t:batch},small=True))
        (t,orders,policy),(when,primary,rule)=plan[0]
        self.assertEqual((t,when,primary,rule),(self.t,self.main.time,[self.main],None))
        self.assertEqual(policy.switch_signal,45)
        self.assertAlmostEqual(sum(size(o,True,2) for o in orders),.0125)
        self.assertEqual(size(self.main,False,1),.2)
        self.assertEqual(size(self.evening,True,1),.0125)

    def test_quiet_limit_uses_adjacent_quarters_before_signal_only(self):
        x=np.full((5,len(POOL),103),100000.)
        o=Order("XLMUSDT",ORIGIN+101*STEP,1,600,.35)
        volumes=x[4,POOL.index("XLM")]
        volumes[4:6]=[5000,7000]
        volumes[3]=0
        volumes[100:]=np.nan
        self.assertAlmostEqual(exit_cap(x,o,"quiet"),60.)
        self.assertAlmostEqual(exit_cap(x,o,"five"),100.)
        volumes[99]=np.nan
        with self.assertRaises(ValueError):
            exit_cap(x,o,"quiet")

    def test_main_priority_at_entry_and_no_retroactive_switch(self):
        for offset in (0,STEP):
            base={self.t+offset:[Order("BTCUSDT",self.t+offset,1,300,.20)]}
            plan=list(plan_for(base,[self.evening],{self.t:[self.early]}))
            self.assertEqual(plan,[[(self.t+offset,base[self.t+offset],None)]])
        o=Order("LTCUSDT",self.evening.time,1,300,.1)
        self.assertEqual(list(plan_for({},[self.evening],{o.time:[o]}))[0][0][1],[o])

    def test_warning_at_last_complete_quarter(self):
        x=np.ones((6,8,174))
        x[2:4,3,-1]=.90
        x[4,3,-1]=4
        self.assertIsNone(warning(x[:,:,:-1]))
        self.assertEqual(warning(x),(78,3))
        x[4,3,-1]=3.99
        self.assertIsNone(warning(x))
        with self.assertRaises(ValueError):
            warning(np.ones((6,8,175)))

    def test_matched_warning_uses_same_month_and_asset(self):
        returns={"2022-01-02":.2,"2022-01-03":-.1,"2022-02-01":-.3}
        test=random_omissions(returns,{"2022-01-03"},strata={
            "2022-01-02":"ETH","2022-01-03":"SOL","2022-02-01":"SOL"})
        self.assertEqual(test[0],1)
        for gain in test[1:5]:
            self.assertAlmostEqual(gain,1/.9-1)
        self.assertEqual(test[5],1.)
