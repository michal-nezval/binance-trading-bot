import unittest
import numpy as np
from test_fills93 import market
import audit127 as audit
import seconds127 as z
import score127 as s


class SecondsTests(unittest.TestCase):
    def test_only_future_prints_and_end_exclusive(self):
        tick=6*z.UNIT
        book=market((6.2,90,100,0),(6.25,100,10,0),(7.25,120,100,0),(66,105,100,1))
        rule=z.ARMS[z.PRIMARY]
        out=z.execute(book,5,tick,rule)
        tx,times=out
        self.assertAlmostEqual(tx.qty,.1)
        self.assertEqual(tx.price,100.)
        self.assertEqual(times[0],tick+15*z.SEC)
        self.assertEqual(times[0],times[1])
        audit.verify(book,5,tick,rule,out)

    def test_stop_before_second_fill(self):
        tick=6*z.UNIT
        book=market((6.5,100,10,0),(7.1,80,100,0),(8,95,100,1))
        book.close[6]=96
        rule=z.ARMS[z.PRIMARY]
        out=z.execute(book,5,tick,rule)
        tx=out[0]
        self.assertEqual(tx.trigger,7)
        self.assertEqual(tx.reason,"risk")
        self.assertAlmostEqual(tx.qty,.1)
        audit.verify(book,5,tick,rule,out)

    def test_no_future_average_in_early_mark(self):
        book=market((6.5,100,10,0),(7.1,120,100,0),(9,100,100,1))
        rule=z.ARMS[z.PRIMARY]
        out=z.execute(book,5,6*z.UNIT,rule)
        trade=out[0]
        self.assertEqual(trade.trigger,8)
        _,_,buy,sell=rule.rates()
        self.assertAlmostEqual(trade.marks[0],10*sell-10*buy)
        audit.verify(book,5,6*z.UNIT,rule,out)

    def test_grid_and_tick_do_not_share_anchor(self):
        tick=6*z.UNIT+1
        self.assertEqual(z.start(5,tick,z.ARMS["grid_60_60"]),11*z.UNIT)
        self.assertEqual(z.start(5,tick,z.ARMS["tick_60_60"]),7*z.UNIT+1)
        self.assertIsNone(z.execute(market(),5,tick,z.ARMS[z.PRIMARY]))

    def test_exit_delay_and_partial_sale(self):
        book=market((6.5,100,10,0),(65.125,110,100,1),(65.5,103,5,1),(66,105,40,1))
        out=z.execute(book,5,6*z.UNIT,z.ARMS["tick_15_15"])
        tx,times=out
        self.assertEqual(times[2],65*z.UNIT+15*z.SEC)
        self.assertEqual(times[3],65*z.UNIT+30*z.SEC)
        self.assertAlmostEqual(tx.gross,.4)
        audit.verify(book,5,6*z.UNIT,z.ARMS["tick_15_15"],out)

    def test_factorial(self):
        values={k:np.zeros(30) for k in z.ARMS}
        values["grid_180_180"][0]=10.
        values["grid_180_60"][0]=3.
        values["grid_60_180"][0]=2.
        self.assertEqual(s.decompose(values)["late_interaction"]["net"],5.)
