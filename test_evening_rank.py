import unittest
from unittest.mock import patch

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from evening_rank import describe,fit,choose,labels,Order,FIRST,DAY,FEATURES
    from evening_check import december,BOUNDARY,WARM,STEP,EVENING,ASSETS


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class EveningTests(unittest.TestCase):
    def test_only_the_last_365_closed_days_train(self):
        x=np.arange(12.).reshape(4,3)
        history=[(FIRST-d*DAY,x,x) for d in range(1,181)]
        future=[(FIRST,x,-x),(FIRST+DAY,x,-x),(FIRST-366*DAY,x,-x)]
        a=fit(history,FIRST)
        b=fit(history+future,FIRST)
        self.assertEqual(a[0],180)
        np.testing.assert_array_equal(a[2],b[2])
        self.assertEqual(fit(history+[(FIRST-365*DAY,x,-x)],FIRST)[0],181)
        with self.assertRaises(ValueError):
            fit(history[:-1]+future,FIRST)
        with self.assertRaises(ValueError):
            fit(history,FIRST+DAY)

    def test_choice_precedes_waiting_candle_and_all_trades(self):
        a=np.ones((6,len(ASSETS),192))
        k=(BOUNDARY+EVENING-WARM)//STEP
        a[2:4,ASSETS.index("XRP"),k-1]=.9
        models=[dict(feature=f,scale=1,net=-1,win=1,stable=.5,days=200,
                     cutoff_utc="2026-12-01 00:00") for f in FEATURES]
        with patch("evening_check.read",return_value=models):
            result=next(december(a))
            self.assertEqual(result[2],"XRP")
            a[:,:,k:]=np.nan
            self.assertEqual(result,next(december(a)))

    def test_costs_and_nonfills_enter_training(self):
        bars=np.ones((241,8))
        bars[:,4]=bars[:,6]=100000
        orders=[Order("A",0,1,200,.025),Order("B",0,1,1,.025)]
        y=labels(orders,{("A",0):bars,("B",0):bars})
        self.assertLess(y[0,0],0.)
        self.assertAlmostEqual(y[1,0]-y[0,0],.003,places=5)
        np.testing.assert_array_equal(y[:,1],0)
        np.testing.assert_allclose(y.mean(0),0)

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            describe(np.ones((6,4,96)))
        bad=np.ones((6,4,97))
        bad[5,0,0]=2
        with self.assertRaises(ValueError):
            describe(bad)
        with self.assertRaises(ValueError):
            choose(np.ones((4,1)),2,(200,np.ones(1),np.full((1,3),np.nan)))
