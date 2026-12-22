import unittest
import numpy as np
from test_fills93 import market
import ladder128 as x
import audit128


class LadderTests(unittest.TestCase):
    def test_past_only(self):
        prior=np.full(61,100.)
        now=np.full(1440,101.)
        self.assertAlmostEqual(x.volatility(prior,now,10),.01)
        now[10:]=300
        self.assertAlmostEqual(x.volatility(prior,now,10),.01)

    def test_size_and_width(self):
        for vol in (0.,.03,.04,.5):
            spec=x.policy("thirds",vol)
            self.assertLessEqual(spec.cap,125.)
            self.assertAlmostEqual(spec.cap*np.mean(spec.drops),3.75)
            self.assertLessEqual(spec.drops[-1],.06)

    def test_cross_and_recover(self):
        times,risk=x.schedule(np.array([100.,97.5,101.,96.5,99.]),0,5,100.,(.02,.03,.04))
        self.assertTrue(risk)
        self.assertEqual(times,[(2,1),(4,2),(5,3)])

    def test_gap_and_expiry(self):
        drops=(.02,.03,.04)
        self.assertEqual(x.schedule(np.array([95.,103.]),0,2,100.,drops),([(1,3)],True))
        self.assertEqual(x.schedule(np.array([100.,98.]),0,2,100.,drops),([(2,3)],True))

    def test_shared_turnover(self):
        book=market((11,100,90,0),(13,98,1,1),(14,97,10,1),(66,105,100,1))
        book.close[11:13]=[97.5,96.5]
        rule=x.SCENARIOS["normal"]
        spec=x.policy("thirds",0.)
        tx,orders=x.execute(book,5,6*x.UNIT,rule,spec)
        self.assertEqual(len(orders),3)
        np.testing.assert_allclose([r[4] for r in orders],[.01,.1,.79])
        audit128.verify(book,5,rule,spec,tx,orders)

    def test_resized_full_is_not_partial(self):
        book=market((11,100,500,0),(66,101,500,1))
        spec=x.policy("thirds",.06)
        tx,_=x.execute(book,5,6*x.UNIT,x.SCENARIOS["normal"],spec)
        self.assertLess(tx.paid,125.)
        stats,_,_=x.account(["day"],{"day":[("BTC",5,tx)]})
        self.assertEqual(stats["partial"],0)
