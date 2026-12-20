import unittest

from exits import Exit
from midnight_wave_risk import configure


class RiskTests(unittest.TestCase):
    def setUp(self):
        self.policy=Exit("extra",hold=1440,lead=30,target=.006,switch_signal=45)

    def test_isolated_changes_preserve_priority(self):
        for rule,expected in [("repeat",(.08,.006)),("stop",(.009,.006)),
                              ("target",(.08,.027)),("both",(.009,.027))]:
            weight,p=configure(rule)(.0125,self.policy,10000,.5)
            self.assertEqual((p.stop,p.target),expected)
            self.assertEqual((weight,p.switch_signal,p.hold),(.0125,45,1440))
        self.assertEqual((self.policy.stop,self.policy.target),(.08,.006))

    def test_risk_includes_fees_and_slippage(self):
        weight,p=configure("budget")(.0125,self.policy,10000,.5)
        cost=weight*10000
        gross=cost/1.001/1.002
        at_stop=gross*(1-p.stop)*.999*.998
        self.assertAlmostEqual(cost-at_stop,.5)
        self.assertLess(cost,125)
        self.assertGreater(cost,10)

    def test_cap_and_small_wins(self):
        plan=configure("budget")
        self.assertEqual(plan(.00625,self.policy,10000,5)[0],.00625)
        self.assertLess(plan(.0125,self.policy,10000,.05)[0]*10000,10)
        with self.assertRaises(ValueError):
            plan(.0125,self.policy,10000,0)
