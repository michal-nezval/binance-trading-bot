import unittest

from trend_shape import scores,select

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from exits import Order
    from shape_minute import combine
    from shape_screen import values_at
    from shape_tilt import shift


class TrendTests(unittest.TestCase):
    def test_smooth_and_one_jump(self):
        slow=scores([100,101,102,103,104,105,106,107])
        fast=scores([100]*7+[120])
        self.assertAlmostEqual(slow["straight"],1.)
        self.assertAlmostEqual(fast["ex_jump"],0.)
        pool=dict(BTC=slow,SOL=fast,ETH=scores([102]*8))
        self.assertEqual(select(pool,"weekly"),("SOL","BTC"))
        self.assertEqual(select(pool,"ex_jump"),("BTC","SOL"))
        self.assertEqual(select(pool,"recent"),("SOL","BTC"))

    def test_two_days_still_require_a_positive_week(self):
        pool=dict(XRP=scores([110]*5+[80,90,100]),
                  ETH=scores([90]*6+[100,99]),BTC=scores([90]*6+[100,99]))
        self.assertEqual(select(pool,"recent"),("BTC","ETH"))
        with self.assertRaises(ValueError):
            scores([100]*7+[float("nan")])

    @unittest.skipIf(np is None,"Offline replay uses NumPy")
    def test_midnight_cutoff_and_gap(self):
        a=np.full((4,2,9*96),100.)
        k=8*96
        assets=("BTC","SOL")
        a[3,0,k-1]=110.
        original=values_at(a,assets,assets,k)
        a[:,:,k:]=1.
        self.assertEqual(values_at(a,assets,assets,k),original)
        a[3,1,k-97]=np.nan
        self.assertIsNone(values_at(a,assets,assets,k))

    @unittest.skipIf(np is None,"Offline replay uses NumPy")
    def test_common_position_is_never_double_counted(self):
        def slot(pair,w=.2):
            return (Order(pair,0,100,5000,w),[])
        a=[slot("ETH"),slot("BTC",.1)]
        b=[slot("SOL"),slot("BTC",.1)]
        blend=combine(a,b,"blend")
        self.assertEqual([o.pair for o,_ in blend],["BTC","ETH","SOL"])
        self.assertEqual([o.weight for o,_ in blend],[.1,.1,.1])
        self.assertEqual(combine(a,b,"agree"),[a[1]])
        self.assertEqual(combine(a,b,"unique_week"),[a[0]])
        self.assertEqual(combine(a,b,"unique_recent"),[b[0]])
        with self.assertRaises(ValueError):
            combine(a,[slot("BTC")],"blend")

    @unittest.skipIf(np is None,"Offline replay uses NumPy")
    def test_tilt_preserves_budget_and_skips_missing_days(self):
        batch=[(Order("ETHUSDT",0,100,5000,.2),[]),(Order("BTCUSDT",0,100,5000,.1),[])]
        values={"ETH":{"weekly":.05},"BTC":{"weekly":.09}}
        result=shift(batch,values,"weekly")
        for o,_ in result:
            self.assertAlmostEqual(o.weight,.15)
        self.assertEqual(shift(batch,None,"weekly"),batch)
        values["ETH"]["weekly"]=.09
        self.assertEqual(shift(batch,values,"weekly"),batch)
        self.assertEqual(shift(batch[:1],values,"weekly"),batch[:1])

    @unittest.skipIf(np is None,"Offline replay uses NumPy")
    def test_priority_for_a_single_shared_leader(self):
        x,y,z=[(Order(p,0,100,5000,.2),[]) for p in ("BTC","ETH","XRP")]
        a=[x,y]
        b=[z,y]
        selected=combine(a,b,"favor")
        self.assertAlmostEqual(sum(o.weight for o,_ in selected),.4)
        self.assertAlmostEqual(selected[1][0].weight,.30)
        self.assertEqual(combine(a,b,"only_shared"),selected[1:])
        self.assertEqual(combine(a,[z],"only_shared"),[])
        self.assertEqual(combine(a,[z],"favor"),a)
        self.assertEqual(combine(a,a,"only_shared"),a)
