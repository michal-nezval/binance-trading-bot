import unittest

try:
    import numpy as np
except ImportError:
    np=None
else:
    from evening_time import target_bar
    from exits import MARKETS,Exit,fill
    from dataclasses import replace


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class EveningTimeTests(unittest.TestCase):
    def setUp(self):
        self.b=np.tile([100.,100.,100.,100.,100000.,100.,1000.,50000.],(241,1))
        self.rule=Exit("extra",lead=30,target=.006)

    def sale(self,**params):
        return fill(self.b,125.,500.,replace(self.rule,**params),MARKETS[0])[1]

    def test_sell_only_after_completed_target_minute(self):
        self.b[8,1]=102.
        self.assertIsNone(target_bar(self.b,100.,self.rule,1))
        self.b[8,3]=101.
        self.assertEqual(target_bar(self.b,100.,self.rule,1),9)
        for count in (5,2,1):
            self.assertEqual(self.sale(profit_slices=count)[4:7],(8+count,"target",0.))
        self.b[9,6]=1.
        self.assertEqual(self.sale(profit_slices=1)[4:7],(10,"target",0.))

    def test_exit_clock_and_red_position(self):
        self.assertEqual(self.sale(close_age=60)[4:6],(65,"age"))
        self.assertEqual(self.sale(stale=60)[4:6],(214,"time"))
        self.b[80,2:4]=99.
        self.assertEqual(self.sale(stale=60)[4:6],(85,"stale"))
        self.assertEqual(self.sale(stale=120)[4:6],(214,"time"))

    def test_switch_and_stop_override(self):
        self.b[19,1:4]=101.,99.,101.
        self.assertIsNone(target_bar(self.b,100.,replace(self.rule,switch_signal=15),1))
        self.assertEqual(self.sale(profit_slices=1,switch_signal=15)[4:6],(20,"switch"))
        self.b[19,2]=91.
        self.assertIsNone(target_bar(self.b,100.,self.rule,1))
        self.assertEqual(self.sale(profit_slices=1)[4:6],(20,"stop"))
        for params in ({"profit_slices":0},{"close_age":-5},{"close_age":500}):
            with self.assertRaises(ValueError):
                self.sale(**params)
