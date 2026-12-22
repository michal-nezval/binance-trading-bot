import unittest
import numpy as np
from test_fills93 import market
import delay147 as d
from delay147 import e,MIN,SEC


class Delay(unittest.TestCase):
    key=("2026-08-22",20,"SOL")
    rule=e.RULES["normal"]

    def replay(self,book,latency):
        return d.checked(book,self.key,500,self.rule,"ten",{},None,latency)

    def test_partial_buy_stop_cancels(self):
        book=market((21.25,101,100,0),(21.5,100,100,0),(22.25,70,10000,0),(23.5,98,5000,1),risk=21)
        tx=self.replay(book,(90,90))
        self.assertEqual((tx.trigger,tx.reason,tx.qty),(22,"risk",1.))
        self.assertEqual(tx.buy_first,21*MIN+30*SEC)
        self.assertEqual(tx.sell_first,23*MIN+30*SEC)
        self.assertAlmostEqual(tx.gross,-2.)

    def test_sale_after_delay_and_partial_marks(self):
        book=market((21.5,100,100,0),(22.25,98,100,0),(22.5,100,10000,0),
                    (31,120,500,1),(31.5,101,100,1),(32.5,102,100,1))
        tx=self.replay(book,(90,90))
        self.assertEqual((tx.trigger,tx.qty,tx.last),(30,2.,32))
        self.assertEqual(tx.sell_first,31*MIN+30*SEC)
        self.assertAlmostEqual(tx.gross,5.)
        self.assertAlmostEqual(tx.marks[0],100*(1-d.FEE)*(1-self.rule.slip)-100*(1+d.FEE)*(1+self.rule.slip))

    def test_no_phantom_risk_before_first_fill(self):
        book=market((22.25,100,500,0),(31,101,1000,1),risk=21)
        self.assertEqual(self.replay(book,(90,60)).trigger,30)
        self.assertIsNone(self.replay(book,(60,60)))

    def test_balanced_clocks(self):
        days=["b","a"]
        paths=d.clocks(days)
        self.assertEqual(paths,d.clocks(days[::-1]))
        self.assertNotEqual(paths["a"],paths["b"])
        for runs in paths.values():
            for series in zip(*runs):
                self.assertEqual(tuple(sorted(series)),d.LAGS)
        self.assertEqual(d.delays("buy",20,paths["a"]),(80,60))
        self.assertEqual(d.delays("sell",20,paths["a"]),(60,80))

    def test_endpoints(self):
        book=market((21,100,500,0),(23,98,500,0),(31,103,200,1),(33,101,500,1))
        for lag,sc in ((60,"normal"),(180,"late")):
            tx=self.replay(book,(lag,lag))
            old=e.checked(book,500,e.RULES[sc],"ten",self.key,{},None)
            self.assertEqual((tx.trigger,tx.buy_last,tx.sell_last),(old.trigger,old.buy_last,old.sell_last))
            np.testing.assert_allclose(tx.marks,old.marks,atol=1e-8)
