from unittest import TestCase
from unittest.mock import patch
import numpy as np
from test_fills93 import market
import flow109 as b
import evaluate109 as ev


class Pressure(TestCase):
    def test_end_exclusive_and_price(self):
        at=35
        def exact(*extra):
            trades=[(-30,100,2,1),(0,101,1,1),(5,102,3,0),*extra]
            return b.o.f.Market(np.array([[p,q,p*q,at*b.MIN+t*b.SEC,k] for t,p,q,k in trades],
                                         dtype=float),np.full(1440,100.))
        tape=exact((10,90,600,1))
        bins=b.flows(tape,at)
        np.testing.assert_array_equal(bins,[[0,200,2],[0,101,1],[306,0,3]])
        np.testing.assert_array_equal(bins,b.flows(exact(),at))
        values=b.pressure(bins,100)
        self.assertAlmostEqual(values[0],407/400-1)
        self.assertAlmostEqual(values[1],102/101-1)
        self.assertAlmostEqual(values[2],205/407)
        self.assertAlmostEqual(values[3],205/407+1)
        self.assertEqual(values[4],2.)

    def test_missing_does_not_accelerate(self):
        vec=b.pressure(np.zeros((3,3)),100)
        np.testing.assert_array_equal(vec,[0,0,0,0,0,0,1,1,1])
        row=("2026-10-10",300,"SOL",np.r_[np.zeros(6),vec],None)
        with patch.object(b.f,"predict",return_value=([1.],[.6])):
            results=b.predict([row],{"bars":{},"flow":{}})
        self.assertFalse(results["flow"][0][-1])
        self.assertTrue(results["bars"][0][-1])

    def test_timing_target_keeps_misses(self):
        tape=market((35.5,100,500,0),(96,106,800,1))
        early,normal=b.labels(tape,35)
        self.assertGreater(early,0.)
        self.assertEqual(normal,0.)
        self.assertEqual(b.labels(market(),35),[0.,0.])

    def test_fit_embargo(self):
        rows=[("2025-06-27",20,"ETH",np.ones(15),1.),("2025-06-28",20,"ETH",np.zeros(15),-1.)]
        with self.assertRaises(ValueError):
            b.fit(rows)

    def test_decisions_are_fixed_in_stress(self):
        decision=dict(flow=(.2,.3,True),bars=(-.1,.7,False))
        for scenario,start,wait in (("normal",15,60),("thin",15,60),("late",30,180)):
            self.assertEqual(ev.rule(decision,"flow",scenario).start,start)
            self.assertEqual(ev.rule(decision,"bars",scenario).start,wait)
            self.assertEqual(ev.rule(decision,"normal",scenario).start,wait)
            self.assertEqual(ev.rule(decision,"early",scenario).start,start)

    def test_model_and_comparator_use_separate_cash(self):
        day="2026-03-08"
        evt=dict(immediate=35,asset="SOL")
        book=market((35.5,100,300,0),(36,110,300,0),(96,106,800,1))
        cache={}
        accounts=[b.x.q.Account(k,"normal",diagnostics=False) for k in ("flow","normal")]
        for acc,timing in zip(accounts,("early","normal")):
            ev.update(acc,day,evt,b.WINDOWS[timing],book,cache)
        self.assertGreater(accounts[0].cash,10000)
        self.assertLess(accounts[1].cash,10000)
        for acc in accounts:
            self.assertEqual(acc.orders[0][6],125)
