import tempfile
import unittest
from pathlib import Path
import numpy as np

import account95 as q
import tape95 as tape
from test_fills93 import market


def sell(t,state):
    return 1.,.75,.5


def inputs():
    x=np.zeros((q.o.N,8))
    return x,np.full_like(x,.6),np.full_like(x,.4)


class Replay(unittest.TestCase):
    def test_orders_do_not_overlap(self):
        x,p,b=inputs()
        x[:5,0]=1.
        x[:5,1]=.9
        book=market((1,100,100,0),(6,105,20,1),(10,95,90,1),(16,100,50,0),(21,102,100,1))
        account=q.Account("price","normal")
        account.day("2026-04-01",x,p,b,lambda k:book,lambda a,t,s:sell(t,s))
        self.assertEqual([r[1] for r in account.orders],[0,15])
        self.assertEqual(account.ledger[0][-1].last,10)
        self.assertLess(account.ledger[1][3],125.)
        self.assertEqual(account.summary()["partial"],2)
        self.assertAlmostEqual(account.summary()["gross"],-2.)
        self.assertEqual(len(account.sales),2)

    def test_missed_order_no_second_choice(self):
        x,p,b=inputs()
        x[0,:2]=[1,2]
        called=[]
        def lookup(k):
            called.append(k)
            return market()
        acc=q.Account("book","normal")
        acc.day("2026-05-01",x,p,b,lookup,None)
        self.assertEqual(called,[1])
        self.assertEqual(acc.summary()["missed"],1)
        self.assertEqual(acc.cash,q.INITIAL)

    def test_drawdown_inside_position(self):
        x,p,b=inputs()
        x[0,0]=x[4,0]=1.
        book=market((1,100,200,0),(6,102,200,1))
        book.close[2]=300
        acc=q.Account("price","normal")
        acc.day("2026-04-01",x,p,b,lambda k:book,lambda a,t,s:sell(t,s))
        self.assertGreater(acc.cash,q.INITIAL)
        self.assertGreater(acc.drawdown,.02)
        self.assertEqual(acc.halt,"drawdown 2026-04-01")
        self.assertEqual(len(acc.orders),1)
        acc.day("2026-04-02",x,p,b,None,None)
        self.assertEqual(acc.daily["2026-04-02"],0)
        with self.assertRaises(ValueError):
            acc.day("2026-04-04",x,p,b,None,None)

    def test_partial_liquidation_marks_and_sale_target(self):
        book=market((1,100,100,0),(6,110,30,1),(9,105,100,1),(11,111,200,1))
        trade=q.order(book,0,125,"normal",sell)
        _,_,buy,rate=q.f.rates("normal")
        self.assertEqual((trade.first,trade.trigger,trade.sale,trade.last),(1,5,6,9))
        self.assertAlmostEqual(trade.marks[6-1],(33+.7*100)*rate-100*buy)
        self.assertAlmostEqual(trade.net,(33+.7*105)*rate-100*buy)
        self.assertAlmostEqual(trade.forecasts[0][-1],(33+.7*105-111)*rate)
        self.assertAlmostEqual(trade.gross-trade.fees-trade.slip,trade.net)

    def test_forced_sale_preempts_predictor(self):
        book=market((1,100,100,0),(4,95,200,1),risk=2)
        result=q.order(book,0,125,"normal",None)
        self.assertEqual((result.reason,result.trigger,result.last),("risk",3,4))
        self.assertEqual(result.forecasts,[])
        late=market((1406,100,100,0),(1411,100,100,1))
        self.assertEqual(q.order(late,q.o.N-1,125,"normal",None).reason,"close")

    def test_unprotected_also_halts_on_residual(self):
        x,p,b=inputs()
        x[0,0]=1
        acc=q.Account("book","normal",protected=False)
        book=market((1,100,100,0),(6,100,10,1))
        acc.day("2026-04-01",x,p,b,lambda k:book,lambda a,t,s:sell(t,s))
        self.assertEqual(acc.halt,"inventory 2026-04-01")
        self.assertAlmostEqual(acc.ledger[0][-1].left,.9)
        self.assertEqual(acc.summary()["residual"],1)
        self.assertLess(acc.cash,q.INITIAL-90)

    def test_cumulative_roundtrip(self):
        book=market((1,100,20,0),(1,102,200,0),(6,101,300,1))
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"tape.npz"
            args=("2026-04-01","SOL")
            tape.save(path,book,"raw","ref",*args)
            record=("raw","ref",3,q.m.digest(path))
            second=tape.read(path,*args,record)
            self.assertEqual(q.order(book,0,125,"normal",sell).net,q.order(second,0,125,"normal",sell).net)
            with self.assertRaises(ValueError):
                tape.read(path,args[0],"XRP",record)
