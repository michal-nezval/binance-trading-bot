import unittest
import numpy as np
from test_fills93 import market
import audit126 as audit
import through126 as data
import rest126 as r


def event():
    return [5,6,97.,1,6*r.UNIT,6*r.UNIT,int(10*1e8)]


class RestingTests(unittest.TestCase):
    def test_strict_limit_and_closed_reference(self):
        raw=np.full((1440,7),100.)
        raw[6,2]=97.
        raw[7,2]=96.99
        raw[7,3]=95.
        raw[10,2]=90.
        _,jobs=data.schedule(raw)
        self.assertEqual(jobs,[(5,7,97.)])
        raw[:5,6]=0
        self.assertFalse(data.schedule(raw)[1])

    def test_guard_delay_and_full_stress(self):
        marks=np.full(1440,100.)
        a=event()
        b=[5,9,97.,1,9*r.UNIT,9*r.UNIT,100000000]
        self.assertIs(r.choose([a,b],marks,"normal"),a)
        self.assertIs(r.choose([a,b],marks,"late"),b)
        marks[5]=97.
        self.assertIsNone(r.choose([a,b],marks,"normal"))
        self.assertIs(r.choose([a,b],marks,"full"),a)

    def test_partial_uses_limit_not_price_under_it(self):
        book=market((6,96.,10,1),(11,97.,1000,0),(66,101.,1000,1))
        tx=r.execute(book,event(),"normal","limit")
        self.assertAlmostEqual(tx.qty,.1)
        self.assertAlmostEqual(tx.gross,.4)
        self.assertEqual(tx.trigger,65)
        audit.verify(book,event(),"normal","limit",tx)
        rx=r.execute(book,event(),"normal","react")
        self.assertEqual(rx.start,11)
        audit.verify(book,event(),"normal","react",rx)
        self.assertAlmostEqual(r.execute(book,event(),"full","limit").paid,125.)

    def test_exit_stop_and_concurrent_equity(self):
        book=market((6,96.,10,1),(8,94.,1000,1))
        book.close[6]=94.
        tx=r.execute(book,event(),"normal","limit")
        self.assertEqual((tx.trigger,tx.sale,tx.reason),(7,8,"risk"))
        trades=[("BTC",5,tx),("ETH",5,tx)]
        y=r.path(trades)
        np.testing.assert_array_equal(y[:6],0.)
        np.testing.assert_allclose(y[8:],2*tx.net)
        self.assertIsNone(r.execute(book,event(),"normal","react"))
        with self.assertRaises(ValueError):
            r.path([trades[0],trades[0]])

    def test_residual_halts_later_days(self):
        book=market((6,96.,10,1))
        tx=r.execute(book,event(),"normal","limit")
        self.assertAlmostEqual(tx.left,.1)
        events={day:[("BTC",5,tx)] for day in r.DAYS[:2]}
        stats,daily,ledger=r.account(r.DAYS[:2],events)
        self.assertEqual(stats["residual"],1)
        self.assertEqual(len(ledger),1)
        self.assertEqual(daily[r.DAYS[1]],0.)
