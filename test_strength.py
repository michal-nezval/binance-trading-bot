import math
import unittest

from btc_strength import strength,Strength
from regime import Regime

try:
    import numpy as np
except ImportError:
    np=None


class StrengthTests(unittest.TestCase):
    def test_scale_invariance_and_daily_volatility(self):
        x=[math.exp(i*.01) for i in range(31)]
        for scale in (1,53000):
            s=strength([scale*p for p in x])
            self.assertAlmostEqual(s.week,math.sqrt(7))
            self.assertAlmostEqual(s.month,math.sqrt(30))
            self.assertTrue(s.allow("both"))
        x[10]*=2
        self.assertTrue(strength(x).fixed)
        self.assertFalse(strength(x).allow("both"))

    def test_fixed_threshold_and_unavailable_history(self):
        self.assertFalse(strength([100]*30+[110]).allow("fixed"))
        self.assertFalse(strength([100]*31).allow("scaled"))
        x=[100]*30+[112]
        x[14]=math.nan
        self.assertIsNone(strength(x).scaled)
        self.assertTrue(strength(x).allow("both"))
        x[0]=0
        with self.assertRaises(ValueError):
            strength(x)
        with self.assertRaises(ValueError):
            strength(x[:-1])

    def test_strict_gate_and_separate_rules(self):
        self.assertTrue(Strength(False,True).allow("either"))
        self.assertFalse(Strength(False,True).allow("both"))
        self.assertFalse(Regime(.07,.20,("BTC",),(),1.,1.5).strong)
        self.assertFalse(Regime(.07,.10,("BTC",),(),2.,2.).strong)
        self.assertTrue(Regime(.07,.20,("BTC",),(),1.1,1.5).strong)


@unittest.skipIf(np is None,"Minute simulation requires NumPy")
class StrengthOrders(unittest.TestCase):
    def test_quarantined_day_supplies_only_a_verified_final_close(self):
        from unittest.mock import patch
        from strength_plan import btc_closes,DAY,STEP
        raw=np.full(192,np.nan)
        row=[DAY-STEP,100,104,97,102,5,DAY-1]
        with patch("strength_plan.HALTS",(0,)),patch("strength_plan.checked_month",return_value=(0,DAY,None,[row])):
            copy=btc_closes(raw,0)
            self.assertTrue(np.isnan(raw).all())
            self.assertEqual(np.isfinite(copy).sum(),1)
            self.assertEqual(copy[95],102)
            row[-1]-=1
            with self.assertRaises(ValueError):
                btc_closes(raw,0)

    def test_reversal_only_when_growth_filtered(self):
        from strength_plan import assemble
        from exits import Order,STEP
        rev={0:[Order("BTCUSDT",STEP*3,1,1000,.2)]}
        growth={0:[Order("ETHUSDT",STEP,1,1000,.2)]}
        states={0:Strength(True,False)}
        self.assertEqual(list(assemble(states,rev,growth,"fixed")[0]),[STEP])
        self.assertEqual(assemble(states,rev,growth,"both"),({STEP*3:rev[0]},{}))
        self.assertEqual(assemble(states,rev,{0:[]},"fixed"),({},{}))

    def test_alternate_weights_cap_and_immutable_baseline(self):
        from strength_size import resize
        from exits import Order,STEP
        batch=[Order("A",STEP,1,20,.30),Order("B",STEP,1,20,.10)]
        raised=resize(batch,True,"tilt")
        self.assertAlmostEqual(raised[0].weight,.30)
        self.assertAlmostEqual(raised[1].weight,.15)
        self.assertAlmostEqual(resize(batch,False,"half")[0].weight,.15)
        self.assertEqual(batch[1].weight,.10)
