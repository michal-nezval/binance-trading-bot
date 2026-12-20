import unittest

try:
    import numpy as np
except ImportError:
    np=None
else:
    from daily_policy import SYMBOLS
    from exits import Order,Exit
    from market import STEP
    from midnight_choice import RULES,features,rank,orders,choose
    from midnight_choice_audit import compare,per100
    from midnight_pullback import stats


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class MidnightChoiceTests(unittest.TestCase):
    def setUp(self):
        self.data=np.full((6,4,96),100.)
        self.data[4]=120000.
        self.data[5]=60000.
        self.data[5,3,-16:]=84000.
        self.data[3,:,-17]=[100.,102.,99.,100.]
        self.data[3,:,-1]=[100.,101.,94.,103.]
        self.inputs=features(self.data)
        self.vol=np.full(4,120000.)
        self.op=np.full(4,100.)

    def test_selects_prior_gain_followed_by_pullback(self):
        self.assertEqual(rank(self.inputs,"original"),[(2,1.)])
        self.assertEqual(rank(self.inputs,"pullback"),[(1,1.)])
        self.assertEqual(rank(self.inputs,"leader"),[(3,1.)])
        self.assertEqual(rank(self.inputs,"buyers"),[(3,1.)])
        self.assertEqual(rank(self.inputs,"quiet"),[(0,1.)])
        self.data[3,1,-17]=100.
        self.assertEqual(rank(features(self.data),"pullback"),[(2,1.)])

    def test_budget_and_stable_ranking(self):
        for key in RULES:
            batch=list(orders(STEP,self.inputs,key,self.vol,self.op))
            self.assertLessEqual(sum(o.weight*.5 for o in batch),.0125+1e-12)
            self.assertEqual(len(set(o.pair for o in batch)),len(batch))
        self.assertAlmostEqual(rank(self.inputs,"inverse")[0][1],.02/self.inputs[2][2])
        self.vol[1]=0.
        self.op[1]=500.
        o,=orders(STEP,self.inputs,"pullback",self.vol,self.op)
        self.assertEqual(o.pair,SYMBOLS[1]+"USDT")
        self.assertEqual(o.capacity,0.)
        with self.assertRaises(ValueError):
            features(self.data[:,:,:95])

    def test_preserves_primary_orders_and_switch(self):
        main=(STEP*9,[Order("BTCUSDT",STEP*9,100.,100.,.2)],None)
        extra=Exit("extra",lead=30,hold=1440,target=.006,switch_signal=105)
        result=choose([[(STEP,[],extra),main]],{STEP:(self.inputs,self.vol,self.op)},"four")
        self.assertEqual(result[0][1],main)
        self.assertEqual(result[0][0][2],extra)
        self.assertEqual(len(result[0][0][1]),4)

    def test_normalization_after_scaling_and_unequal_calendar(self):
        base={"a":(50.,2.),"b":(100.,-3.),"c":(100.,-.5)}
        scaled={k:(x*.5,y*.5) for k,(x,y) in base.items()}
        self.assertAlmostEqual(per100(base),-.6)
        self.assertEqual(compare(base,scaled)[:6],[3,0,0,0,0.,0.])
        del scaled["a"]
        self.assertEqual(compare(base,scaled)[:4],[2,1,0,0])

    def test_fixed_comparison_counts_skips(self):
        rows=[["full","normal","d",0,"ETH",125.,"time",-2.,"SOL",0.,"skip",0.,2.],
              ["full","normal","e",0,"ETH",125.,"target",1.,"SOL",125.,"time",-3.,-4.]]
        self.assertEqual(stats(rows),[2,1,1,1,-1.,-3.,-2.,None])
