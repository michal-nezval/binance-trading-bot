import unittest
import audit158 as a
from audit158 import c


class Matched(unittest.TestCase):
    def test_saturated(self):
        self.assertAlmostEqual(c.match_cap([40,500,700,2000],1540),500)
        self.assertAlmostEqual(c.match_cap([40,500,700,2000],2540),1300)
        self.assertAlmostEqual(c.match_cap([125,200],325),200)

    def test_impossible(self):
        for values,target in (([100],101),([10],0),([-1,90],80),([2001],500)):
            with self.assertRaises(ValueError):
                c.match_cap(values,target)

    def test_control(self):
        data=dict(ticket=25,selected=8,paid=50,benchmark=5,benchmark_paid=50,difference=3)
        rows={0:dict(chosen="True",paid=50,net=8,matched_paid=25,matched_net=4,ticket=25),
              1:dict(chosen="False",paid=30,net=0,matched_paid=25,matched_net=1,ticket=25)}
        a.check_control(data,rows)
        rows[0]["matched_paid"]=24
        with self.assertRaises(ValueError):
            a.check_control(data,rows)
