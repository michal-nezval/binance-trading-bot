import unittest
import numpy as np
from test_fills93 import market
import score150 as s
from score150 import c,u


class Timing150(unittest.TestCase):
    def test_micro_window_excludes_second_ten(self):
        time=lambda sec:20+sec/60
        tape=market((19,90,1,1),(20,100,2,0),(time(5),99,1,1),
                    (time(10),150,999,1),(time(15),400,999,0))
        v=c.flow(tape,20,100,.05,6000)
        np.testing.assert_allclose(v,[0.,200/201,np.log1p(2),1.,-.2,-99/100,np.log1p(.99),1.],atol=1e-10)

    def test_no_trades_not_forward_filled(self):
        tape=market((20.5,50,100,1))
        self.assertEqual(c.flow(tape,20,100,.05,6000),[0.]*8)

    def test_embargo_excludes_previous_day(self):
        rows=[dict(day=d) for d in c.b.OLD[-61:]+s.DAYS[:4]]
        a,b=u.split(rows,s.DAYS[:2])
        self.assertEqual(a.tolist(),list(range(60)))
        self.assertEqual(b.tolist(),[61,62])

    def test_each_day_equal(self):
        np.testing.assert_allclose(u.weights(["a","a","b"]),[.5,.5,1.])

    def test_exact_miss_included(self):
        rows=[dict(early=0.,wait=-2.5,drop=.05,proxy_early=-2.5,proxy_wait=0.)]
        self.assertAlmostEqual(u.targets(rows,"")[0],.1)
        self.assertAlmostEqual(u.targets(rows,"proxy_")[0],-.1)

    def test_no_target_in_choice(self):
        row=dict(approx=0.,exact=-.001,flow=.001)
        self.assertEqual([s.choose(k,row) for k in u.METHODS],["standard","standard","early"])
        with self.assertRaises(ValueError):
            s.choose("target",row)
