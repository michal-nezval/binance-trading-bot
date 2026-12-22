import unittest
import numpy as np
from test_fills93 import market
import allocate159 as a


class Allocation(unittest.TestCase):
    def test_exact_bounds(self):
        self.assertEqual(a.allocate("liquidity",2000,0),(500,)*4)
        self.assertEqual(a.allocate("liquidity",2000,1625),(1625,125,125,125))
        self.assertEqual(a.allocate("liquidity",2000,1625.01),(2000,))
        self.assertEqual(a.allocate("liquidity",2000,10000),(2000,))
        self.assertEqual(a.allocate("liquidity",1800,900),(900,300,300,300))
        with self.assertRaises(ValueError):
            a.allocate("liquidity",2000,float("nan"))

    def test_flow(self):
        x=np.zeros((5,8))
        x[:,5]=1e7
        x[:,7]=[1,2,90000,1e7,1e7]
        self.assertEqual(a.forecast(x),900)
        with self.assertRaises(ValueError):
            a.forecast(x[:-1])

    def replay(self,exit_price):
        days=["2025-03-01","2025-03-02","2025-03-03"]
        ev=dict(rank=a.m.ASSETS[:4],minute=20,estimate=1100.,flow=[110000]*5,take=1)
        events={d:dict(ev,take=int(i>0)) for i,d in enumerate(days)}
        book=market((21,100,3000,0),(81,exit_price,3000,1))
        def fetch(d,k,cap,sc,name):
            if k not in ("ETH","BTC"):
                return None
            return a.data.simulator.checked(book,cap,a.e.RULES[sc],"hour",(d,20,k),{},None)
        return a.runs(days,events,fetch,"regime_liquidity","normal")["standard"]

    def test_preallocated_and_reduced(self):
        acc=self.replay(98)
        self.assertEqual(acc.daily["2025-03-01"],0.)
        self.assertEqual([r[6] for r in acc.orders[:4]],[1100.,300.,300.,300.])
        self.assertEqual(len(acc.ledger),4)
        self.assertLess(acc.orders[5][6],300.)
        self.assertEqual(acc.orders[4][6],1100.)

    def test_stop(self):
        acc=self.replay(80)
        self.assertEqual(acc.halt,"drawdown 2025-03-02")
        self.assertEqual(len(acc.orders),4)
