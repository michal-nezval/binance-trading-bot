import unittest
import numpy as np
from test_fills93 import market
import session163 as s
import matched163 as paired


class Session(unittest.TestCase):
    def test_equalized_amount(self):
        rows=[dict(cap=1000,paid=400),dict(cap=1000,paid=200)]
        self.assertEqual(paired.sizes(rows,300),[200,100])
        self.assertEqual(paired.sizes(rows,600),[1000,1000])
        self.assertEqual(paired.sizes(rows,0),[0,0])
        with self.assertRaises(ValueError):
            paired.sizes(rows,700)

    def test_strength_and_rank(self):
        x=np.ones((31,8))
        self.assertEqual(s.a.select(x),[])
        x[:,0]=np.exp(np.arange(31)*.01)
        x[-1,3]=x[-1,5]=1.2
        self.assertEqual(s.a.select(x),["ADA","SOL"])
        with self.assertRaises(ValueError):
            s.a.select(x[1:])

    def test_same_day(self):
        book=market((15,95,10000,0),(16,100,10000,0),(1395,102,10000,1),(1396,103,10000,1))
        tx=s.trade(book,2000,s.e.RULES["normal"])
        self.assertEqual((tx.first,tx.trigger,tx.last),(16,1395,1396))
        self.assertEqual(tx.price,100.)
        self.assertGreater(tx.net,0.)
        self.assertIsNone(s.trade(book,2000,s.e.RULES["late"]))

    def test_stop_and_unfilled(self):
        book=market((16,100,10000,0),(19,95,10000,1))
        book.close[17]=96
        tx=s.trade(book,2000,s.e.RULES["normal"])
        self.assertEqual((tx.trigger,tx.last,tx.reason),(18,19,"risk"))
        tx=s.trade(market((16,100,10000,0)),2000,s.e.RULES["normal"])
        self.assertEqual(tx.last,1439)
        self.assertEqual(tx.net,-tx.paid)
        self.assertGreater(tx.left,0)

    def test_portfolio(self):
        account=s.e.q.Account("leaders","normal",diagnostics=False)
        signals={"a":["ETH","SOL"],"b":["BTC"]}
        book=market((16,100,10000,0),(1396,85,10000,1))
        def fetch(d,k,cap,sc):
            return s.trade(book,cap,s.e.RULES[sc])
        for day in signals:
            s.apply(account,day,signals,fetch)
        self.assertEqual([r[6] for r in account.orders],[1000,1000])
        self.assertEqual(account.halt,"drawdown a")
        self.assertEqual(account.daily["b"],0)
