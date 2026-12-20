import unittest
from unittest.mock import patch
import numpy as np
from branches74 import paired,ASSETS,PLAN,DATES
from history75 import cutoff,DAY,NAMES
from dataset75 import context,execute_old
from continuation75 import fit,predict,walk,decide,utc
from random76 import sample_day
from intraday40 import execute


class DayValueTests(unittest.TestCase):
    def test_skip_removes_one_and_frees_the_position(self):
        scores = np.zeros((94,len(ASSETS)))
        scores[[0,1,6],0] = 1.
        def fake(cache,day,method,a,i,budget,scenario):
            change = {0:2.,1:5.,6:-1.}[i]
            return 15*i+1,15*i+45,"decline",budget,1.,0.,budget+change,change,[change]
        with patch("branches74.fill",fake):
            yes,no = paired(int(DATES[0]),scores,None,"market","normal",0,(9900.,10000.,.01))
        self.assertEqual((yes.cash,no.cash),(9901.,9904.))
        self.assertEqual((len(yes.trades),len(no.trades)),(2,2))
        self.assertEqual(no.trades[0][2],utc(int(DATES[0])+900000))
        self.assertEqual(yes.trades[0][8],9900.*PLAN["limit"])
        self.assertEqual(scores[0,0],1.)

    def test_previous_signal_cannot_reenter_and_risk_halt_applies(self):
        scores = np.zeros((94,len(ASSETS)))
        scores[[0,1,7],0] = 1.
        def fake(cache,day,method,a,i,budget,scenario):
            return i*15+1,i*15+45,"risk",budget,1.,0.,budget-3.,-3.,[-3.]
        with patch("branches74.fill",fake):
            yes,no = paired(int(DATES[0]),scores,None,"market","normal",1,(9801.,10000.,.0199))
        self.assertEqual((len(yes.trades),len(no.trades)),(1,1))
        self.assertTrue(yes.halt.startswith("drawdown"))
        self.assertEqual(no.trades[0][2],utc(int(DATES[0])+7*900000))

    def test_old_minute_reference(self):
        day = np.full((1440,len(ASSETS),4),100.)
        day[:,0,1:3] = 20000.
        day[[14,29],0,3] = [102.,101.]
        expected = execute(day,0,0,125,"normal",mark=True)
        actual = execute_old(day,0,0,125,"normal",True,when=0)
        self.assertEqual(actual,expected)
        with self.assertRaises(ValueError):
            execute_old(day,0,0,125,"normal",True,when=14)

    def test_context_ignores_later_proposals(self):
        p = np.zeros((94,len(ASSETS)))
        p[[0,1,3,5],0] = 1.
        x = np.zeros(p.shape+(len(NAMES),))
        a = context(p,x,5,0,80)
        p[6:] = 999.
        x[6:] = np.nan
        self.assertEqual(a[-2:],[2,5])
        self.assertEqual(context(p,x,5,0,80),a)


class TrainingTests(unittest.TestCase):
    def test_day_weight_and_constant_column(self):
        x = np.array([[1.,0.],[1.,2.],[1.,2.]])
        y = np.array([[1.,4.],[3.,-2.],[3.,-2.]])
        a = fit(np.array([1,2,2]),x,y)
        b = fit(np.array([1,2]),x[:2],y[:2])
        np.testing.assert_allclose(predict(a,x),predict(b,x))
        np.testing.assert_allclose(predict(a,np.array([1.,1.])),[2.,1.])

    def test_embargo_and_future_label_invariance(self):
        t = np.arange(int(DATES[0])-365*DAY,int(DATES[0])+100*DAY,DAY,dtype=np.int64)
        self.assertEqual(cutoff(t,int(DATES[0])),364)
        x = np.arange(len(t),dtype=float)[:,None]
        y = np.column_stack((x,x**2))
        base,_ = walk(t,x,y)
        y[t>=DATES[0]-DAY] = -999.
        changed,_ = walk(t,x,y)
        np.testing.assert_array_equal(base[365:455],changed[365:455])
        self.assertFalse(np.allclose(base[455:],changed[455:]))

    def test_no_fallback_or_zero_score(self):
        scores = np.zeros((1,94,len(ASSETS)))
        scores[0,0,0] = 7.
        policy = decide(scores,{(utc(int(DATES[0])),ASSETS[0]):[0.,2.]})
        self.assertEqual(policy["single"].sum(),0.)
        self.assertEqual(policy["advantage"].sum(),7.)

    def test_day_counts_do_not_change(self):
        mask = sample_day(np.random.default_rng(42),[(np.arange(5),2),(np.arange(5,9),1)],11)
        self.assertEqual((mask[:5].sum(),mask[5:9].sum(),mask[9:].sum()),(2,1,0))
